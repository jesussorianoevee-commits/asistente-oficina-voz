"""Arquitecto con Groq: entiende lo que la persona dijo y lo vuelve operaciones del contrato.

Misma firma que `arquitecto.plan`. Si no hay llave, falla la API o la respuesta no es valida,
usa el planificador por reglas (`arquitecto.plan`). El Constructor valida todo igual que antes:
el modelo solo propone operaciones, nunca escribe en el libro.

Modelo: openai/gpt-oss-120b en Groq, con salida estricta por esquema JSON. Si Groq marca
limite (429), reintenta una vez con openai/gpt-oss-20b. (Los Llama 3.x se dieron de baja
el 16/08/2026 en los planes gratis.) Solo libreria estandar: requirements.txt no cambia.
Llave en la variable de entorno GROQ_API_KEY, nunca en el repo.
"""

import json
import logging
import os
import urllib.error
import urllib.request

from . import arquitecto

log = logging.getLogger(__name__)
ENDPOINT = "https://api.groq.com/openai/v1/chat/completions"
MODEL = os.environ.get("ARQUITECTO_MODEL", "openai/gpt-oss-120b")
FALLBACK_MODEL = os.environ.get("ARQUITECTO_FALLBACK_MODEL", "openai/gpt-oss-20b")
OPS = {
    "go_to": ("sheet", "cell"),
    "set_cell": ("sheet", "cell", "value"),
    "set_formula": ("sheet", "cell", "formula"),
    "add_chart": ("sheet", "type", "data", "title", "anchor"),
    "describe_workbook": (),
    "build_report": (),
    "explain_result": ("branch",),
    "undo": (),
    "add_sheet": ("name",),
    "export": ("format",),
}
REPORT = {"actual_sheet": "Ventas", "budget_sheet": "Presupuesto", "summary_sheet": "Resumen"}

SYSTEM = """Eres el Arquitecto de un asistente de oficina por voz para personas ciegas, en español de México.
Recibes lo que la persona dijo (transcrito por el navegador, puede traer errores) y el libro de Excel actual
(hojas con sus celdas y valores). Devuelves operaciones para modificar o consultar el libro, o UNA pregunta de
aclaración, en JSON. El libro puede ser la demo de ventas (hojas Ventas y Presupuesto) o uno que la persona arma desde cero.

Operaciones (campo op):
- set_cell {sheet, cell, value}: escribe un número o un texto en una celda. Una tabla dictada son varias set_cell,
  en orden, por ejemplo encabezados en la fila 1 y datos abajo. Si no dicen dónde, empieza en A1 de la hoja activa
  o en la primera fila libre debajo de lo que ya hay. Toda tabla nueva lleva encabezados en su primera fila
  (por ejemplo Concepto y Total), aunque la persona no los diga.
- set_formula {sheet, cell, formula}: fórmula de Excel con nombres EN INGLÉS: SUM, AVERAGE, MAX, MIN, COUNT, IF, VLOOKUP
  ("suma" = SUM, "promedio" = AVERAGE, "máximo" = MAX, "mínimo" = MIN, "contar" = COUNT, "si" = IF, "buscarv" = VLOOKUP).
  Empieza con "=" y usa comas, por ejemplo "=SUM(B2:B5)". Ninguna otra función. Si no dicen dónde poner el resultado,
  usa la celda justo debajo del rango (o a la derecha si el rango es una fila).
- add_chart {sheet, type, data, title, anchor}: gráfica. type: "bar" (barras/columnas), "line" (líneas), "pie" (circular/pastel).
  data: rango con la columna de categorías a la izquierda y la fila de encabezados arriba, por ejemplo "A1:B4".
  pie solo con una columna de números (rango de 2 columnas). anchor: en la fila 2, dejando una columna vacía a la derecha de la tabla (tabla en A:B → anchor "D2"). title: texto o null.
- add_sheet {name}: crea una hoja (pestaña) nueva con ese nombre, con mayúscula inicial. En la misma solicitud
  puedes seguir con set_cell, set_formula o add_chart en esa hoja nueva. Para traer datos de otra hoja usa
  fórmulas con el nombre de la hoja, por ejemplo "=SUM(Ventas!B2:B3)" o "='Mis datos'!B2".
- build_report: compara ventas contra presupuesto por sucursal. SOLO si existen las hojas Ventas y Presupuesto.
- explain_result {branch}: explica de dónde sale la desviación de una sucursal y dice su valor (solo en el libro de ventas).
  branch = nombre exacto de la sucursal, o null para todas.
- describe_workbook: describe qué hojas hay.
- go_to {sheet, cell}: mover la celda activa, o leer qué hay en una celda.
- undo: deshace el último cambio. Siempre va sola, sin otras operaciones.
- export {format}: "xlsx" para Excel, "docx" para Word.

En el libro de ventas, la meta o presupuesto de una sucursal está en la hoja Presupuesto, columna B, en la fila donde
la columna A tiene el nombre de la sucursal. Las ventas, igual en la hoja Ventas.

Reglas:
- value es un número JSON cuando es número. Convierte números dichos con palabras ("ciento diez" = 110, "cinco mil" = 5000).
  Ignora palabras de moneda ("pesos", "$"). Los textos van como texto, con mayúscula inicial.
  Si el número es ambiguo o parece mal transcrito, pregunta.
- Usa solo hojas que existen en el libro. Si la persona nombra una sucursal, columna o dato que no existe,
  o falta algo indispensable, pregunta y menciona las opciones que sí existen.
- Nunca adivines: ante la duda, decision="clarify" con una pregunta corta, en español, que se pueda contestar en voz.
- Si hay una solicitud pendiente de aclaración, la frase nueva normalmente la completa: combínalas.
- En "formulas" vienen las celdas que ya tienen fórmula (totales, promedios): no son datos, no las incluyas en los
  rangos de nuevas fórmulas ni de gráficas.
- Varias acciones en una frase ("escribe la tabla y súmala") van en orden en operations.
- Para operaciones sin un argumento, pon ese campo en null."""

_NULLABLE_STR = {"anyOf": [{"type": "string"}, {"type": "null"}]}
SCHEMA = {
    "type": "object",
    "properties": {
        "decision": {"type": "string", "enum": ["execute", "clarify"]},
        "question": _NULLABLE_STR,
        "operations": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "op": {"type": "string", "enum": list(OPS)},
                    "sheet": _NULLABLE_STR,
                    "cell": _NULLABLE_STR,
                    "value": {"anyOf": [{"type": "number"}, {"type": "string"}, {"type": "null"}]},
                    "formula": _NULLABLE_STR,
                    "type": _NULLABLE_STR,
                    "data": _NULLABLE_STR,
                    "title": _NULLABLE_STR,
                    "anchor": _NULLABLE_STR,
                    "name": _NULLABLE_STR,
                    "branch": _NULLABLE_STR,
                    "format": _NULLABLE_STR,
                },
                "required": ["op", "sheet", "cell", "value", "formula", "type", "data", "title", "anchor", "name", "branch",
                             "format"],
                "additionalProperties": False,
            },
        },
    },
    "required": ["decision", "question", "operations"],
    "additionalProperties": False,
}


def _ask_groq(model, user_content):
    """Una llamada a Groq. Devuelve el texto JSON del modelo. Lanza en error HTTP."""
    body = json.dumps({
        "model": model,
        "messages": [
            {"role": "system", "content": SYSTEM},
            {"role": "user", "content": user_content},
        ],
        # Salida estricta: el modelo solo puede devolver JSON con esta forma exacta.
        "response_format": {"type": "json_schema", "json_schema": {"name": "plan", "strict": True, "schema": SCHEMA}},
        "max_completion_tokens": 4000,
    }).encode("utf-8")
    request = urllib.request.Request(
        ENDPOINT,
        data=body,
        headers={
            "Authorization": f"Bearer {os.environ['GROQ_API_KEY']}",
            "Content-Type": "application/json",
            "User-Agent": "asistente-oficina-voz/1.0",  # el de urllib por defecto puede ser bloqueado
        },
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=20) as response:
        payload = json.loads(response.read().decode("utf-8"))
    choice = payload["choices"][0]
    if choice.get("finish_reason") != "stop":
        raise ValueError(f"finish_reason {choice.get('finish_reason')}")
    return choice["message"]["content"]


def _to_contract(data, workbook):
    """Valida la salida del modelo y la convierte a operaciones del contrato. ValueError si algo no cuadra."""
    if data["decision"] == "clarify":
        if not data.get("question"):
            raise ValueError("clarify sin pregunta")
        return [], data["question"].strip()
    operations, created = [], set()
    for item in data["operations"]:
        op = item["op"]
        if op == "build_report":
            if not {"Ventas", "Presupuesto"} <= set(workbook):
                raise ValueError("build_report sin hojas de ventas")
            args = dict(REPORT)
        else:
            args = {key: item.get(key) for key in OPS[op]}
            missing = [key for key, value in args.items()
                       if value is None and op != "explain_result" and key != "title"]
            if missing:
                raise ValueError(f"{op} sin {missing}")
        if op == "add_sheet":
            created.add(str(args["name"]).strip())
        if "sheet" in args and args["sheet"] not in workbook and args["sheet"] not in created:
            raise ValueError(f"hoja inexistente {args['sheet']}")
        if op == "export" and args["format"] not in ("xlsx", "docx"):
            raise ValueError(f"formato {args['format']}")
        value = args.get("value")
        if op == "set_cell" and isinstance(value, str) and value[:1].islower():
            args["value"] = value[0].upper() + value[1:]  # "tornillos" → "Tornillos" (el modelo no siempre lo hace)
        for key in ("cell", "anchor", "data"):
            if key in args:
                args[key] = str(args[key]).upper().replace(" ", "")
        operations.append({"op": op, "args": args})
    if not operations:
        raise ValueError("execute sin operaciones")
    if any(o["op"] == "undo" for o in operations) and len(operations) > 1:
        raise ValueError("undo debe ir solo")
    return operations, None


def plan(transcript, mode, active, workbook, clarification=None, formulas=None):
    # El dictado es texto literal: nunca pasa por el modelo.
    if mode == "dictation" or not os.environ.get("GROQ_API_KEY"):
        return arquitecto.plan(transcript, mode, active, workbook, clarification)
    state = {
        "celda_activa": active,
        "hojas": workbook,
        "formulas": formulas or {},
        "solicitud_pendiente_de_aclaracion": clarification,
    }
    user_content = f"Libro actual:\n{json.dumps(state, ensure_ascii=False)}\n\nLa persona dijo: {transcript}"
    try:
        try:
            text = _ask_groq(MODEL, user_content)
        except urllib.error.HTTPError as error:
            if error.code == 429 and MODEL != FALLBACK_MODEL:
                log.warning("Groq marcó límite con %s, reintento con %s", MODEL, FALLBACK_MODEL)
                text = _ask_groq(FALLBACK_MODEL, user_content)
            else:
                raise
        return _to_contract(json.loads(text), workbook)
    except Exception as error:  # ponytail: cualquier falla del modelo cae a las reglas; la demo no se cae
        log.warning("Arquitecto LLM no disponible, uso reglas: %s", error)
        return arquitecto.plan(transcript, mode, active, workbook, clarification)
