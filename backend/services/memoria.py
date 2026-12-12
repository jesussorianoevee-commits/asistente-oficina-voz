"""Session-scoped command execution and export storage for the local demo."""

from dataclasses import dataclass, field
from hmac import compare_digest
from re import search
from secrets import token_urlsafe
from threading import Lock
import time

from ..agents.arquitecto import normalize, upload_hint
from ..agents.edicion import plan_edit
from ..agents.tablas import plan_table
from ..agents.plantillas import CATALOG, Guide, catalog_choice, catalog_text, guide_table
from ..agents.dinamicas import refresh
from ..agents.word import plan_word, validate_word
from ..agents.arquitecto_llm import PlannerUnavailable, plan
from ..agents.constructor import CommandError, blank_workbook, changes_between, demo_workbook, execute
from ..agents.exports import export_file
from ..agents.narrador import narrate
from .importar import UploadError, import_xlsx


@dataclass
class Session:
    book: object = field(default_factory=demo_workbook)
    demo: bool = True
    revision: int = 0
    clarification: str | None = None
    guide: Guide | None = None
    catalog_open: bool = False
    history: list = field(default_factory=list)
    requests: dict = field(default_factory=dict)
    files: dict = field(default_factory=dict)
    account_saved: set = field(default_factory=set)
    last_seen: float = field(default_factory=time.monotonic)
    lock: Lock = field(default_factory=Lock)


def envelope(request_id, revision=0, active=None, **fields):
    return {
        "schema_version": 1, "request_id": request_id, "status": "ok",
        "revision": revision, "active": active, "changes": [], "results": [],
        "artifacts": [], "question": None, "error": None, "speech": "",
        **fields,
    }


def error_response(request_id, code, message, session=None):
    status = {
        "BAD_REQUEST": 400, "FORBIDDEN": 403, "SESSION_NOT_FOUND": 404,
        "REVISION_CONFLICT": 409, "LIMIT_REACHED": 429,
    }.get(code, 422)
    return envelope(
        request_id, session.revision if session else 0, session.book.active if session else None,
        status="error", error={"code": code, "message": message}, speech=message,
    ), status


def valid_request(body):
    if not isinstance(body, dict):
        return False
    version = body.get("schema_version")
    revision = body.get("expected_revision")
    transcript = body.get("transcript")
    return (
        type(version) is int and version == 1 and type(revision) is int
        and 0 <= revision <= 2**53 - 1
        and body.get("mode") in ("command", "dictation")
        and isinstance(body.get("request_id"), str) and 0 < len(body["request_id"]) <= 128
        and isinstance(body.get("session_id"), str) and 0 < len(body["session_id"]) <= 128
        and isinstance(transcript, str) and 0 < len(transcript) <= 2000
        and not search(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff\ufffe\uffff]", transcript)
    )


class Memory:
    def __init__(self):
        self.sessions = {}
        self.lock = Lock()

    def create(self, previous, demo=True):
        with self.lock:
            now = time.monotonic()
            self.sessions.pop(previous, None)
            expired = [sid for sid, s in self.sessions.items() if now - s.last_seen > 7200]
            for sid in expired:
                self.sessions.pop(sid, None)
            if len(self.sessions) >= 64:
                oldest = min(self.sessions, key=lambda sid: self.sessions[sid].last_seen)
                self.sessions.pop(oldest, None)
            session_id = token_urlsafe(32)
            self.sessions[session_id] = Session(book=demo_workbook() if demo else blank_workbook(), demo=demo)
            return session_id

    def mark_saved(self, session_id, file_id):
        """Evita duplicar archivos en cuenta al reintentar un mismo request_id."""
        session = self.sessions.get(session_id)
        if session is None:
            return False
        with session.lock:
            if file_id in session.account_saved:
                return False
            session.account_saved.add(file_id)
            return True

    def upload(self, session_id, filename, data):
        """Reemplaza el libro de la sesión por el .xlsx subido. Devuelve (cuerpo, estado HTTP)."""
        session = self.sessions.get(session_id)
        if session is None:
            return error_response(None, "SESSION_NOT_FOUND", "Inicia una nueva sesión de demostración.")
        try:
            book, summary = import_xlsx(filename, data)
        except UploadError as error:
            return error_response(None, "BAD_REQUEST", str(error), session)
        with session.lock:
            session.last_seen = time.monotonic()
            session.book, session.history, session.clarification = book, [], None
            session.guide = None
            session.catalog_open = False
            session.demo = False
            session.revision += 1
            return {"schema_version": 1, "status": "ok", "revision": session.revision,
                    "active": book.active, "error": None, **summary}, 200

    def download(self, session_id, file_id):
        session = self.sessions.get(session_id)
        if session is None:
            return None
        with session.lock:
            session.last_seen = time.monotonic()
            return session.files.get(file_id)

    def workbook(self, session_id):
        """Vista de solo lectura del libro para pintarlo en vivo en la página."""
        session = self.sessions.get(session_id)
        if session is None:
            return None
        with session.lock:
            session.last_seen = time.monotonic()
            book = session.book
            return {"revision": session.revision, "active": book.active,
                    "kind": "word" if book.word_source else "excel",
                    "sheets": {name: dict(cells) for name, cells in book.sheets.items()},
                    "formulas": {name: dict(f) for name, f in book.formulas.items()},
                    "charts": [dict(c) for c in book.charts],
                    "formats": [dict(f) for f in book.formats]}

    def command(self, body, cookie):
        request_id = body.get("request_id") if isinstance(body, dict) else None
        if not valid_request(body):
            return error_response(
                request_id if isinstance(request_id, str) and len(request_id) <= 128 else None,
                "BAD_REQUEST", "La solicitud no cumple el contrato v1.",
            )
        session_id = body["session_id"]
        if not isinstance(cookie, str) or not compare_digest(session_id, cookie):
            return error_response(request_id, "FORBIDDEN", "La sesión no pertenece a este navegador.")
        session = self.sessions.get(session_id)
        if session is None:
            return error_response(request_id, "SESSION_NOT_FOUND", "Inicia una nueva sesión de demostración.")
        with session.lock:
            session.last_seen = time.monotonic()
            if request_id in session.requests:
                return session.requests[request_id]
            if len(session.requests) >= 256:
                return error_response(request_id, "LIMIT_REACHED", "Inicia una sesión nueva para continuar.", session)
            response = self._process(session, body)
            session.requests[request_id] = response
            return response

    def _process(self, session, body):
        request_id, transcript = body["request_id"], body["transcript"]
        if body["expected_revision"] != session.revision:
            return error_response(request_id, "REVISION_CONFLICT", "El libro cambió. Revisa la versión actual.", session)
        command = body["mode"] == "command"
        words = normalize(transcript).replace(",", " ") if command else ""
        words = " ".join(words.split())
        choice = catalog_choice(words) if command and session.catalog_open else None
        if command and (CATALOG.fullmatch(words) or choice == ""):
            # Leer el catálogo no descarta la pregunta en curso ni cambia el libro.
            session.catalog_open = not session.book.word_source
            message = catalog_text(bool(session.book.word_source))
            if choice == "":
                message = "Ese número no está en la lista. " + message
            if session.guide or session.clarification:
                return envelope(request_id, session.revision, session.book.active, speech=message,
                                status="needs_clarification", question=message), 200
            return envelope(request_id, session.revision, session.book.active, speech=message), 200
        session.catalog_open = False
        if choice:
            transcript = choice if session.guide and session.guide.stage == "area" else "Plantilla de " + choice
        if command and normalize(transcript) in {"cancelar", "cancela", "no", "olvidalo"}:
            session.clarification = None
            session.guide = None
            return envelope(request_id, session.revision, session.book.active,
                            speech="Cancelado. No cambié el archivo."), 200
        hint = upload_hint(transcript) if command and not search(
            r"^(?:cambia|corrige|reemplaza|agrega|escribe|modifica|sustituye)\b", normalize(transcript)
        ) else None
        if hint:  # sin modelo ni cambio de revisión; la persona termina en el diálogo del navegador
            return envelope(request_id, session.revision, session.book.active, speech=hint), 200
        try:
            planned = None
            guided = None
            if command:
                if session.book.word_source:
                    planned = plan_word(transcript, session.book, session.clarification)
                else:
                    guided, session.guide = guide_table(session.book, transcript, session.guide)
                    if guided:
                        planned = guided.operations, guided.question
                    else:
                        planned = plan_table(transcript, session.book, session.clarification)
                # La demo resuelve metas entre dos hojas y conserva sus aclaraciones por sucursal.
                context = normalize(session.clarification or transcript)
                demo_target = (session.demo and search(r"\b(?:metas?|ventas?|presupuesto)\b", context)
                               and not search(r"\b(?:hoja|celda|borra|elimina|ve a|[a-z]{1,2}\d+)\b", context))
                if planned is None and not demo_target:
                    planned = plan_edit(transcript, session.book.active, session.book.sheets, session.clarification)
            operations, question = planned or plan(
                transcript, body["mode"], session.book.active, session.book.sheets, session.clarification,
                formulas=session.book.formulas,
            )
        except CommandError as error:
            return error_response(request_id, error.code, str(error), session)
        except PlannerUnavailable as error:  # no cambia el libro ni guarda aclaración pendiente
            if error.busy:
                return error_response(request_id, "LIMIT_REACHED",
                                      "Estoy saturado un momento. Repíteme la instrucción en unos segundos.", session)
            return error_response(request_id, "INVALID_OPERATION",
                                  "No te entendí bien. ¿Me lo dices de otra forma?", session)
        if question:
            if not session.demo and question.startswith("¿Quieres comparar ventas"):
                question = ("Prueba «lee el documento» o «agrega un párrafo» y tu texto."
                            if session.book.word_source else "Indica la celda y el valor. Por ejemplo, «cambia be dos a veinte».")
            # Acumula: "Cambia la meta" -> "a ciento diez" -> "Centro" no pierde el hilo.
            session.clarification = None if guided else (
                f"{session.clarification} {transcript}" if session.clarification and planned is None else transcript)
            return envelope(
                request_id, session.revision, session.book.active, status="needs_clarification",
                question=question, speech=question,
            ), 200
        try:
            candidate, results, formats, notes, undo = execute(session.book, session.history, operations)
            if guided and guided.note:
                notes.append(guided.note)
            if not undo:
                for pivot in session.book.pivots:
                    if (session.book.sheets[pivot.target] != candidate.sheets[pivot.target]
                            or candidate.formulas.get(pivot.target)):
                        raise CommandError("INVALID_OPERATION", f"Edita los datos en la hoja {pivot.source}. "
                                           f"Di «ve a {pivot.source}». La tabla dinámica se actualiza sola.")
                refresh(candidate, guided.pivot if guided else None, notes)
            if candidate.word_source:
                validate_word(candidate, operations)
            changes = changes_between(session.book, candidate)
            revision = session.revision + bool(changes)
            if len(session.files) + len(formats) > 24:
                return error_response(request_id, "LIMIT_REACHED", "La sesión alcanzó su límite de archivos.", session)
            artifacts, files = self._prepare_exports(candidate, formats, revision)
        except CommandError as error:
            return error_response(request_id, error.code, str(error), session)
        session.clarification = None
        session.guide = None
        if undo:
            session.history.pop()
        elif changes:
            session.history.append(session.book)
        session.book = candidate
        session.revision = revision
        session.files.update(files)
        return envelope(
            request_id, revision, candidate.active, changes=changes, results=results, artifacts=artifacts,
            speech=narrate(changes, results, artifacts, notes, candidate.active,
                           word=bool(candidate.word_source),
                           formula=candidate.active["cell"] in candidate.formulas.get(candidate.active["sheet"], {}),
                           value=candidate.sheets.get(candidate.active["sheet"], {}).get(candidate.active["cell"]),
                           edited=any(o["op"] in ("set_cell", "set_formula") for o in operations)),
        ), 200

    @staticmethod
    def _prepare_exports(book, formats, revision):
        artifacts, files = [], {}
        for fmt in dict.fromkeys(formats):
            file_id = token_urlsafe(24)
            filename = f"{'ventas' if book.report else 'libro'}-revision-{revision}.{fmt}"
            data = export_file(
                fmt, book.sheets, revision, formulas=book.formulas, charts=book.charts, formats=book.formats,
                summary_sheet=book.report[2] if book.report else None,
                word_source=book.word_source, pivots=book.pivots,
            )
            files[file_id] = (filename, data)
            artifacts.append({
                "file_id": file_id, "filename": filename, "format": fmt,
                "revision": revision, "download_url": f"/api/files/{file_id}",
            })
        return artifacts, files
