"""Mapeo entre párrafos/tablas de Word y operaciones del libro de sesión."""

from io import BytesIO
from math import isfinite
import re
import unicodedata

from docx import Document
from openpyxl.utils import get_column_letter

from .arquitecto import _number, _whole_number, normalize
from .constructor import CommandError
from .edicion import _coordinate


def table_cells(table):
    for row_number, row in enumerate(table.rows, 1):
        offset = getattr(row, "grid_cols_before", 0)
        for column, cell in enumerate(row.cells, offset + 1):
            yield f"{get_column_letter(column)}{row_number}", cell


def table_value(text):
    """Permite sumar importes sin perder el texto y formato originales en Word."""
    text = text.strip()
    if not re.fullmatch(r"\$?-?(?:0|[1-9]\d{0,11}|[1-9]\d{0,2}(?:,\d{3}){1,3})(?:\.\d+)?", text):
        return text
    number = float(text.replace(",", "").lstrip("$"))
    if not isfinite(number) or abs(number) > 10**12:
        return text
    return int(number) if number.is_integer() else number


_ORDINALS = "primero segundo tercero cuarto quinto sexto séptimo octavo noveno décimo"
_INDEX = {normalize(word): i for i, word in enumerate(_ORDINALS.split(), 1)}
_INDEX.update(primer=1, tercer=3)
_CLEAR = r"(?:borra|vacia|elimina|limpia)(?: el contenido del?)?"
_READ = r"lee(?:me)?|dime|ve a|ve al|selecciona"
_EDIT = r"cambia|modifica|corrige|reemplaza|sustituye|escribe en|edita|actualiza"
_VERB = rf"{_READ}|{_EDIT}|{_CLEAR}"
_ADD = r"(?:agrega|anade|inserta|escribe)(?: un| otro)?(?: nuevo)? parrafo(?: que diga)?"


def _index(words):
    words = words.removeprefix("numero ")
    if words in _INDEX:
        return _INDEX[words]
    if re.fullmatch(r"\d{1,3}", words):
        return int(words)
    return _whole_number(words)


def _target(words, book):
    paragraph = re.fullmatch(r"(?:el )?(?:parrafo (.+)|(\w+) parrafo)", words)
    if paragraph:
        label = paragraph[1] or paragraph[2]
        row = _index(label)
        if label in ("actual", "siguiente", "anterior") and book.active["sheet"] == "Documento":
            row = int(book.active["cell"][1:]) + {"actual": 0, "siguiente": 1, "anterior": -1}[label]
        if label == "ultimo":
            row = len(book.sheets["Documento"])
        if row and f"A{row}" in book.sheets["Documento"]:
            return {"sheet": "Documento", "cell": f"A{row}"}
        return None
    table = re.fullmatch(r"(.+?) (?:de|en) (?:la )?tabla (.+)", words)
    if table:
        cell = _coordinate(table[1])
        name = f"Tabla {_index(table[2])}"
        if cell and name in book.sheets:
            return {"sheet": name, "cell": cell}
    return None


def _write(target, text):
    number = _number(normalize(text)) if target["sheet"] != "Documento" else None
    return [{"op": "set_cell", "args": {**target, "value": number if number is not None else text}}], None


def _replace_phrase(original, book):
    match = re.fullmatch(
        r"(?:reemplaza|sustituye|cambia) (.+?) por (.+) en ((?:el )?(?:p[aá]rrafo .+|\w+ p[aá]rrafo))[.!?]*",
        original, re.I,
    )
    if not match or not (target := _target(normalize(match[3]), book)):
        return None
    old, new = (s.strip(' «»"“”') for s in match.groups()[:2])
    text = str(book.sheets["Documento"][target["cell"]])
    matches = list(re.finditer(rf"(?<!\w){re.escape(old)}(?!\w)", text, re.I))
    if not old or not new or len(matches) != 1:
        return [], "Necesito una frase que aparezca una sola vez en ese párrafo. También puedes cambiar el párrafo completo."
    found = matches[0]
    return _write(target, text[:found.start()] + new + text[found.end():])


def plan_word(transcript, book, clarification=None):
    """Resuelve direcciones y conserva tildes, mayúsculas y signos del texto dictado."""
    raw = unicodedata.normalize("NFC", " ".join(transcript.split()))
    original = raw.lstrip("¿¡")
    words = normalize(original)
    if re.fullmatch(r"(?:anterior|siguiente|primer|ultimo) parrafo|parrafo (?:anterior|siguiente|actual)", words):
        words = "lee " + words
    if clarification and words in {"si", "confirmo", "si confirmo", "confirmar", "si borra"}:
        pending = re.fullmatch(rf"{_CLEAR} (.+)", normalize(clarification))
        if pending and (target := _target(pending[1], book)):
            return _write(target, "")
    parts = re.fullmatch(rf"({_VERB}) (.+)", words)
    add = re.match(rf"^{_ADD}\b", words)
    if add:
        target = {"sheet": "Documento", "cell": f"A{len(book.sheets['Documento']) + 1}"}
        text = original[add.end():].lstrip(" ,:")
        return _write(target, text) if text.strip(".!?") else ([], "¿Qué texto agrego al final?")
    if not parts:
        if clarification and not re.match(r"^(?:exporta|descarga|deshaz|deshacer|cancela|abre)\b", words):
            previous = normalize(clarification)
            if re.fullmatch(_ADD, previous):
                return _write({"sheet": "Documento", "cell": f"A{len(book.sheets['Documento']) + 1}"}, raw)
            pending = re.fullmatch(rf"(?:{_EDIT}) (.+?)(?: por| a| con|:)?", previous)
            if pending and (target := _target(pending[1], book)):
                return _write(target, raw)
        return None
    verb, address = parts.groups()
    if not re.search(r"\b(?:parrafo|tabla)\b", address):
        return None
    if re.fullmatch(_READ, verb) and (table := re.fullmatch(r"(?:la )?tabla (.+)", address)):
        name = f"Tabla {_index(table[1])}"
        if name in book.sheets:
            return [{"op": "go_to", "args": {"sheet": name, "cell": "A1"}}], None
    if " por " in address and " en " in address and not _target(address.split(" por ", 1)[0], book):
        replacement = _replace_phrase(original, book)
        if replacement:
            return replacement
    target = _target(address, book)
    if not target and re.fullmatch(_EDIT, verb):
        for separator in re.finditer(r" (?:por|a|con|para que diga)(?: |$)|:\s*", address):
            target = _target(address[:separator.start()], book)
            if target:
                text = original[parts.start(2) + separator.end():].strip()
                return _write(target, text) if text.strip(".!?") else ([], "¿Qué texto escribo en su lugar?")
    if not target:
        count, tables = len(book.sheets["Documento"]), len(book.sheets) - 1
        summary = f"Hay {count} {'párrafo' if count == 1 else 'párrafos'} y {tables} {'tabla' if tables == 1 else 'tablas'}."
        return [], summary + " Indica el número de párrafo o la celda y la tabla."
    if re.fullmatch(_READ, verb):
        return [{"op": "go_to", "args": target}], None
    if re.fullmatch(_CLEAR, verb):
        label = (f"del párrafo {target['cell'][1:]}" if target["sheet"] == "Documento"
                 else f"de la celda {target['cell']} de la {target['sheet']}")
        return [], f"¿Borro el contenido {label}? Di «confirmo» o «cancelar»."
    return [], "¿Qué texto escribo en su lugar?"


def validate_word(book, operations):
    """Rechaza cambios que el archivo original no pueda representar."""
    for operation in operations:
        if operation["op"] not in {"go_to", "set_cell", "describe_workbook", "undo", "export"}:
            raise CommandError("INVALID_OPERATION", "En Word puedes editar párrafos y celdas de tablas. Para otras operaciones, exporta como Excel.")
    if not any(operation["op"] in ("go_to", "set_cell") for operation in operations):
        return
    paragraphs = book.sheets["Documento"]
    if set(paragraphs) != {f"A{row}" for row in range(1, len(paragraphs) + 1)}:
        raise CommandError("INVALID_CELL", "Indica un párrafo existente o di «Agrega un párrafo» seguido del texto.")
    if book.active["sheet"] == "Documento" and book.active["cell"] not in paragraphs:
        raise CommandError("INVALID_CELL", "Ese párrafo no existe. Di «Agrega un párrafo» seguido del texto.")
    targets = [op["args"] for op in operations if op["op"] in ("go_to", "set_cell") and op["args"]["sheet"] != "Documento"]
    if not targets:
        return
    tables = Document(BytesIO(book.word_source)).tables
    for sheet in {target["sheet"] for target in targets}:
        cells = dict(table_cells(tables[int(sheet.split()[1]) - 1]))
        for target in targets:
            if target["sheet"] != sheet:
                continue
            cell = cells.get(target["cell"])
            if cell is None:
                raise CommandError("INVALID_CELL", f"Esa celda queda fuera de {sheet}.")
            if "value" in target and sum(other._tc is cell._tc for other in cells.values()) > 1:
                raise CommandError("INVALID_CELL", "Es una celda combinada. Elige una celda individual para editar.")


def _replace_text(paragraph, text):
    """Conserva el formato de párrafo y del primer tramo de texto que se sustituye."""
    runs = [run for run in paragraph.runs if run.text]
    old = paragraph.text
    if old == text:
        return
    # Si la corrección cabe en un solo tramo, deja intactos los demás estilos.
    if old == "".join(run.text for run in runs):
        start = 0
        for run in runs:
            end = start + len(run.text)
            if len(text) >= start + len(old) - end and text.startswith(old[:start]) and text.endswith(old[end:]):
                run.text = text[start:len(text) + end - len(old)]
                return
            start = end
    for link in paragraph._p.xpath("./w:hyperlink"):
        paragraph._p.remove(link)
    if not runs:
        paragraph.add_run(text)
        return
    runs[0].text = text
    for run in runs[1:]:
        run.text = ""


def save_word_copy(source, sheets, revision, output):
    document = Document(BytesIO(source))
    paragraphs = [p for p in document.paragraphs if p.text.strip()]
    for row in range(1, len(sheets["Documento"]) + 1):
        text = str(sheets["Documento"][f"A{row}"])
        if row > len(paragraphs):
            document.add_paragraph(text)
        elif text != paragraphs[row - 1].text.strip():
            _replace_text(paragraphs[row - 1], text)
    for index, table in enumerate(document.tables, 1):
        values = sheets[f"Tabla {index}"]
        for ref, cell in table_cells(table):
            if ref not in values or values[ref] == table_value(cell.text):
                continue
            _replace_text(cell.paragraphs[0], str(values[ref]))
            for paragraph in cell.paragraphs[1:]:
                _replace_text(paragraph, "")
    document.core_properties.revision = max(1, revision)
    document.save(output)
