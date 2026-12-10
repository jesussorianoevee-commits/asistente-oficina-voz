"""Valida ejemplos-v1.json contra las reglas del contrato v1. Solo stdlib.

Uso: python contracts/check_examples.py
Humberto (backend) y Codex (frontend) pueden importar `check` o leer ejemplos-v1.json
como fixtures. Si una regla del documento maestro cambia, cambia aqui primero.
"""
import json
import pathlib
import re

OPS = {  # op -> argumentos obligatorios (opcionales extra: set_cell.literal)
    "go_to": {"sheet", "cell"},
    "set_cell": {"sheet", "cell", "value"},
    "set_formula": {"sheet", "cell", "formula"},
    "describe_workbook": set(),
    "build_report": {"actual_sheet", "budget_sheet", "summary_sheet"},
    "undo": set(),
    "export": {"format"},
}
STATUS = {"ok", "needs_clarification", "error"}
# Solo REVISION_CONFLICT viene del documento maestro; el resto es PROPUESTA (README hueco 6).
ERROR_CODES = {"REVISION_CONFLICT", "INVALID_OPERATION", "UNKNOWN_SHEET", "INVALID_CELL",
               "NOTHING_TO_UNDO", "SESSION_NOT_FOUND", "FORBIDDEN", "BAD_REQUEST"}
# Lista blanca de funciones, en INGLES: el .xlsx guarda SUM, no SUMA. (Propuesta v1.1, hueco 1)
FUNCS = {"SUM", "AVERAGE", "IF", "VLOOKUP", "MAX", "MIN", "COUNT"}
RESULT_KEYS = ("status", "revision", "active", "changes", "results", "artifacts", "question", "error")
ARTIFACT_KEYS = {"file_id", "filename", "format", "revision", "download_url"}


def formula_ok(f):
    """Referencia para el backend: formula permitida. Sin libros externos ni funciones fuera de FUNCS."""
    return (isinstance(f, str) and f.startswith("=") and len(f) <= 500 and "[" not in f
            and set(re.findall(r"([A-Z_][A-Z0-9_.]*)\(", f.upper())) <= FUNCS)


def check(s):
    n, fr, ar, co, cn, fe = (s[k] for k in ("name", "frontend_request", "to_arquitecto",
                                          "to_constructor", "from_constructor", "to_frontend"))
    before = s["revision_before"]
    rid, sid = fr["request_id"], fr["session_id"]
    for m in (fr, ar, co, cn, fe):
        assert m["schema_version"] == 1, n
        assert m["request_id"] == rid, f"{n}: request_id distinto"
    assert fr["mode"] in ("command", "dictation") and fr["expected_revision"] == co["expected_revision"], n
    ctx = ar.get("context")  # v1.1: solo tras una aclaracion pendiente (hueco 11)
    assert {k: v for k, v in ar.items() if k != "context"} == {**fr, "locale": "es-MX"}, f"{n}: Escucha solo agrega locale (y context)"
    assert ctx is None or set(ctx) == {"last_question", "last_transcript"}, f"{n}: context"
    for m in (ar, co, cn):
        assert m["session_id"] == sid, n

    # Arquitecto -> Constructor
    assert co["decision"] in ("execute", "clarify"), n
    if co["decision"] == "clarify":
        assert co["operations"] == [] and co["question"], f"{n}: clarify = sin operaciones + pregunta"
    else:
        assert co["question"] is None and co["operations"], f"{n}: execute = operaciones + sin pregunta"
    for o in co["operations"]:
        req = OPS[o["op"]]
        assert req <= set(o["args"]) <= req | {"literal"}, f"{n}: args de {o['op']}"
        if o["op"] == "set_formula":
            ok = formula_ok(o["args"]["formula"])
            rejected = s["from_constructor"]["status"] == "error"
            assert ok != rejected, f"{n}: formula_ok={ok} no coincide con el resultado"
        if o["op"] == "export":
            assert o["args"]["format"] in ("xlsx", "docx"), n

    # Constructor -> Narrador
    for k in RESULT_KEYS:
        assert k in cn, f"{n}: falta {k} (usar null / [])"
    assert cn["status"] in STATUS, n
    for k in ("changes", "results", "artifacts"):
        assert isinstance(cn[k], list), f"{n}: {k} debe ser lista"
    assert (cn["error"] is not None) == (cn["status"] == "error"), n
    assert (cn["question"] is not None) == (cn["status"] == "needs_clarification"), n
    if cn["error"]:
        assert cn["error"]["code"] in ERROR_CODES and cn["error"]["message"], n
    if cn["status"] != "ok":
        assert cn["changes"] == [], f"{n}: rechazo/aclaracion no cambia el libro"
    # La revision sube 1 solo si hubo cambios; nunca baja.
    assert cn["revision"] == before + (1 if cn["changes"] else 0), f"{n}: revision"
    for a in cn["artifacts"]:
        assert set(a) == ARTIFACT_KEYS and a["revision"] == cn["revision"], f"{n}: artifact"

    # Narrador -> Frontend: igual que Constructor, sin session_id, con speech.
    exp = {k: v for k, v in cn.items() if k != "session_id"}
    got = {k: v for k, v in fe.items() if k != "speech"}
    assert got == exp, f"{n}: Narrador solo agrega speech"
    assert isinstance(fe["speech"], str) and fe["speech"].strip(), f"{n}: speech vacio"
    if cn["status"] == "needs_clarification":
        assert cn["question"] in fe["speech"], f"{n}: debe leer la pregunta"


if __name__ == "__main__":
    data = json.loads((pathlib.Path(__file__).parent / "ejemplos-v1.json").read_text(encoding="utf-8"))
    for s in data:
        check(s)
    # Los datos demo deben dar los mismos numeros que los ejemplos (120 vs 100, 90 vs 80).
    demo = json.loads((pathlib.Path(__file__).parent / "datos-demo.json").read_text(encoding="utf-8"))
    pres, ven = dict(demo["sheets"]["Presupuesto"][1:]), dict(demo["sheets"]["Ventas"][1:])
    dev = {"D2": ven["Centro"] - pres["Centro"], "D3": ven["Norte"] - pres["Norte"]}
    assert dev == demo["build_report_esperado"]["valores"] == {"D2": 20, "D3": 10}, "datos-demo vs ejemplos"
    assert demo["build_report_esperado"]["tras_corregir_meta_centro_a_110"]["D2"] == ven["Centro"] - 110
    assert sum(ven.values()) == 210, "datos-demo: total de ventas del ejemplo set_formula_ok"
    print(f"OK: {len(data)} escenarios validos + datos demo coherentes")
