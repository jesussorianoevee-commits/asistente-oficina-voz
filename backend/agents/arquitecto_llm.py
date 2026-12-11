"""Arquitecto con Grok (xAI): entiende lo que la persona dijo y lo vuelve operaciones del contrato.

Misma firma que `arquitecto.plan`. Si no hay llave, falla la API o la respuesta no es valida,
usa el planificador por reglas (`arquitecto.plan`). El Constructor valida todo igual que antes:
el modelo solo propone operaciones, nunca escribe en el libro.
"""

import json
import logging
import os

from . import arquitecto

log = logging.getLogger(__name__)
MODEL = os.environ.get("XAI_MODEL", "grok-4.7")
EFFORT = os.environ.get("XAI_REASONING_EFFORT", "low")  # grok-4.7: low/medium/high/xhigh
OPS = {
    "go_to": ("sheet", "cell"),
    "set_cell": ("sheet", "cell", "value"),
    "describe_workbook": (),
    "build_report": (),
    "explain_result": ("branch",),
    "undo": (),
    "export": ("format",),
}
REPORT = {"actual_sheet": "Ventas", "budget_sheet": "Presupuesto", "summary_sheet": "Resumen"}

SYSTEM = """Eres el Arquitecto de un asistente de oficina por voz para personas ciegas, en español de México.
Recibes lo que la persona dijo (transcrito por el navegador, puede traer errores) y el libro de Excel actual.
Devuelves operaciones para modificar o consultar el libro, o UNA pregunta de aclaración.

Operaciones (campo op):
- build_report: compara ventas contra presupuesto por sucursal (crea o recalcula la hoja Resumen).
- set_cell {sheet, cell, value}: cambia una celda. La meta o presupuesto de una sucursal está en la hoja Presupuesto,
  columna B, en la fila donde la columna A tiene el nombre de la sucursal. Las ventas, igual en la hoja Ventas.
- explain_result {branch}: explica de dónde sale la desviación de una sucursal y dice su valor. Úsala también
  cuando pregunten cuánto es una desviación o un resultado. branch = nombre exacto de la sucursal, o null para todas.
- describe_workbook: describe qué hojas hay.
- go_to {sheet, cell}: mover la celda activa.
- undo: deshace el último cambio. Siempre va sola, sin otras operaciones.
- export {format}: "xlsx" para Excel, "docx" para Word.

Reglas:
- value es un número JSON. Convierte números dichos con palabras ("ciento diez" = 110, "cinco mil" = 5000).
  Ignora palabras de moneda ("pesos", "$"). Si el número es ambiguo o parece mal transcrito, pregunta.
- Usa solo hojas, celdas y sucursales que existen en el libro. Si la persona nombra una sucursal que no existe,
  o falta la sucursal o el valor, pregunta y menciona las opciones que sí existen.
- Nunca adivines: ante la duda, decision="clarify" con una pregunta corta, en español, que se pueda contestar en voz.
- Si hay una solicitud pendiente de aclaración, la frase nueva normalmente la completa: combínalas.
- Varias acciones en una frase ("cámbiala y expórtalo") van en orden en operations.
- Para operaciones sin un argumento, pon ese campo en null."""

SCHEMA = {
    "type": "object",
    "properties": {
        "decision": {"type": "string", "enum": ["execute", "clarify"]},
        "question": {"anyOf": [{"type": "string"}, {"type": "null"}]},
        "operations": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "op": {"type": "string", "enum": list(OPS)},
                    "sheet": {"anyOf": [{"type": "string"}, {"type": "null"}]},
                    "cell": {"anyOf": [{"type": "string"}, {"type": "null"}]},
                    "value": {"anyOf": [{"type": "number"}, {"type": "null"}]},
                    "branch": {"anyOf": [{"type": "string"}, {"type": "null"}]},
                    "format": {"anyOf": [{"type": "string"}, {"type": "null"}]},
                },
                "required": ["op", "sheet", "cell", "value", "branch", "format"],
                "additionalProperties": False,
            },
        },
    },
    "required": ["decision", "question", "operations"],
    "additionalProperties": False,
}

_client = None


def _get_client():
    global _client
    if _client is None:
        from openai import OpenAI  # xAI es compatible con el SDK de OpenAI; sin el paquete, quedan las reglas
        _client = OpenAI(api_key=os.environ["XAI_API_KEY"], base_url="https://api.x.ai/v1", timeout=20.0, max_retries=1)
    return _client


def _to_contract(data, workbook):
    """Valida la salida del modelo y la convierte a operaciones del contrato. ValueError si algo no cuadra."""
    if data["decision"] == "clarify":
        if not data.get("question"):
            raise ValueError("clarify sin pregunta")
        return [], data["question"].strip()
    operations = []
    for item in data["operations"]:
        op = item["op"]
        if op == "build_report":
            args = dict(REPORT)
        else:
            args = {key: item[key] for key in OPS[op]}
            missing = [key for key, value in args.items() if value is None and not (op == "explain_result")]
            if missing:
                raise ValueError(f"{op} sin {missing}")
        if "sheet" in args and args["sheet"] not in workbook:
            raise ValueError(f"hoja inexistente {args['sheet']}")
        if op == "export" and args["format"] not in ("xlsx", "docx"):
            raise ValueError(f"formato {args['format']}")
        if "cell" in args:
            args["cell"] = args["cell"].upper()
        operations.append({"op": op, "args": args})
    if not operations:
        raise ValueError("execute sin operaciones")
    if any(o["op"] == "undo" for o in operations) and len(operations) > 1:
        raise ValueError("undo debe ir solo")
    return operations, None


def plan(transcript, mode, active, workbook, clarification=None):
    # El dictado es texto literal: nunca pasa por el modelo.
    if mode == "dictation" or not os.environ.get("XAI_API_KEY"):
        return arquitecto.plan(transcript, mode, active, workbook, clarification)
    state = {
        "celda_activa": active,
        "hojas": workbook,
        "solicitud_pendiente_de_aclaracion": clarification,
    }
    try:
        response = _get_client().responses.create(
            model=MODEL,
            reasoning={"effort": EFFORT},
            text={"format": {"type": "json_schema", "name": "plan", "schema": SCHEMA, "strict": True}},
            input=[
                {"role": "system", "content": SYSTEM},
                {"role": "user", "content": f"Libro actual:\n{json.dumps(state, ensure_ascii=False)}\n\nLa persona dijo: {transcript}"},
            ],
        )
        if response.status != "completed":
            raise ValueError(f"status {response.status}")
        text = response.output_text
        return _to_contract(json.loads(text), workbook)
    except Exception as error:  # ponytail: cualquier falla del modelo cae a las reglas; la demo no se cae
        log.warning("Arquitecto LLM no disponible, uso reglas: %s", error)
        return arquitecto.plan(transcript, mode, active, workbook, clarification)
