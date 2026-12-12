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
    "add_chart": {"sheet", "type", "data", "title", "anchor"},  # v1.2, decision 15
    "add_sheet": {"name"},  # v1.2.1, decision 17
    "format_cells": {"sheet", "range", "format"},  # v1.3, decision 20
    "sort_range": {"sheet", "range", "column", "order"},  # v1.3, decision 21
}
CHART_TYPES = {"bar", "line", "pie"}
RANGE = re.compile(r"([A-Z]{1,2})([1-9][0-9]{0,2}):([A-Z]{1,2})([1-9][0-9]{0,2})")
STATUS = {"ok", "needs_clarification", "error"}
# Solo REVISION_CONFLICT viene del documento maestro; el resto es PROPUESTA (README hueco 6).
ERROR_CODES = {"REVISION_CONFLICT", "INVALID_OPERATION", "UNKNOWN_SHEET", "INVALID_CELL",
               "NOTHING_TO_UNDO", "SESSION_NOT_FOUND", "FORBIDDEN", "BAD_REQUEST"}
# Lista blanca de funciones, en INGLES: el .xlsx guarda SUM, no SUMA. (Propuesta v1.1, hueco 1)
FUNCS = {"IFERROR", "LEN", "IF", "ROUNDDOWN", "MEDIAN", "SUMIFS", "SMALL", "MID", "NOT", "UPPER", "COUNTA", "TRIM", "LOWER", "COUNT", "CONCAT", "AVERAGEIF", "COUNTBLANK", "AND", "MATCH", "SUM", "INDEX", "MAX", "MIN", "LARGE", "RIGHT", "PMT", "MINIFS", "VLOOKUP", "IFS", "MAXIFS", "LEFT", "PROPER", "SUMIF", "COUNTIF", "COUNTIFS", "CONCATENATE", "HLOOKUP", "OR", "ABS", "AVERAGEIFS", "AVERAGE", "ROUNDUP", "XLOOKUP", "ROUND"}  # decision 19: misma lista que backend/agents/formulas.py
RESULT_KEYS = ("status", "revision", "active", "changes", "results", "artifacts", "question", "error")
ARTIFACT_KEYS = {"file_id", "filename", "format", "revision", "download_url"}


def formula_ok(f):
    """Referencia para el backend: formula permitida. Sin libros externos, DDE ni funciones fuera de FUNCS."""
    return (isinstance(f, str) and f.startswith("=") and len(f) <= 500
            and not any(ch in f for ch in ("[", "]", "|", "\\", "\r", "\n", "\t", "\x00"))
            and "://" not in f
            and set(re.findall(r"([A-Z_][A-Z0-9_.]*)\s*\(", f.upper())) <= FUNCS)


def _col(letters):
    n = 0
    for c in letters:
        n = n * 26 + ord(c) - 64
    return n


def chart_ok(a):
    """Referencia para el backend: forma de add_chart (decision 15b). Los datos numericos se revisan en el libro."""
    m = RANGE.fullmatch(a.get("data") or "")
    if a.get("type") not in CHART_TYPES or not m or not re.fullmatch(r"[A-Z]{1,2}[1-9][0-9]{0,2}", a.get("anchor") or ""):
        return False
    c1, r1, c2, r2 = _col(m[1]), int(m[2]), _col(m[3]), int(m[4])
    cols, rows = c2 - c1 + 1, r2 - r1 + 1
    if cols < 2 or rows < 2 or cols * rows > 1000:
        return False
    return a["type"] != "pie" or cols == 2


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
        if o["op"] == "add_chart":
            ok = chart_ok(o["args"])
            rejected = s["from_constructor"]["status"] == "error"
            assert ok != rejected, f"{n}: chart_ok={ok} no coincide con el resultado"
        if o["op"] == "format_cells":
            assert o["args"]["format"] in ("currency", "percent", "number", "bold"), n
        if o["op"] == "sort_range":
            assert o["args"]["order"] in ("asc", "desc"), n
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
    for c in cn["changes"]:
        assert {"sheet", "cell", "before", "after"} <= set(c) <= {"sheet", "cell", "before", "after", "chart", "sheet_change", "format"}, f"{n}: change"
        assert c.get("sheet_change") in (None, "added", "removed"), f"{n}: sheet_change"
        if "chart" in c:
            assert set(c["chart"]) == {"type", "data", "title"} and c["before"] is None and c["after"] is None, f"{n}: change de grafica"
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
