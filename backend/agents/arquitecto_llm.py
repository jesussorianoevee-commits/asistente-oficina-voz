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
import time
import urllib.error
import urllib.request

from . import arquitecto

log = logging.getLogger(__name__)
ENDPOINT = "https://api.groq.com/openai/v1/chat/completions"
MODEL = os.environ.get("ARQUITECTO_MODEL", "openai/gpt-oss-120b")
# Cada modelo de Groq tiene su propio cupo: Qwen entra al instante cuando el grande está saturado.
BACKUP_MODEL = os.environ.get("ARQUITECTO_BACKUP_MODEL", "qwen/qwen3.8-27b")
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
    "format_cells": ("sheet", "range", "format"),
    "sort_range": ("sheet", "range", "column", "order"),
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
- set_formula {sheet, cell, formula}: fórmula de Excel con nombres EN INGLÉS y comas, empieza con "=".
  Funciones permitidas (lo que dice la persona = lo que escribes): suma = SUM, promedio = AVERAGE, contar = COUNT, contara = COUNTA, contar blanco = COUNTBLANK, mediana = MEDIAN, k esimo mayor = LARGE, k esimo menor = SMALL, si = IF, si conjunto = IFS, si error = IFERROR, y = AND, o = OR, no = NOT, sumar si = SUMIF, sumar si conjunto = SUMIFS, contar si = COUNTIF, contar si conjunto = COUNTIFS, promedio si = AVERAGEIF, promedio si conjunto = AVERAGEIFS, max si conjunto = MAXIFS, min si conjunto = MINIFS, buscarv = VLOOKUP, buscarh = HLOOKUP, buscarx = XLOOKUP, indice = INDEX, coincidir = MATCH, redondear = ROUND, redondear mas = ROUNDUP, redondear menos = ROUNDDOWN, pago = PMT, concatenar = CONCATENATE, izquierda = LEFT, derecha = RIGHT, extrae = MID, largo = LEN, espacios = TRIM, mayusc = UPPER, minusc = LOWER, nompropio = PROPER,
  max, min, abs, concat. Ninguna otra. Ejemplos: "=SUM(B2:B5)", "=SUMIF(A2:A9,\"Norte\",C2:C9)",
  "=COUNTIF(C2:C9,\">1000\")", "=IFERROR(B2/C2,0)", "=ROUND(B2*16%,2)", "=XLOOKUP(\"Centro\",A2:A9,B2:B9)",
  "=PMT(1%,12,-10000)". Para "busca el dato de X" usa XLOOKUP (o INDEX con MATCH) con el nombre, nunca la celda
  directa, para que siga bien si la tabla se ordena. Porcentajes: "el 16 por ciento de B2" = "=B2*16%". Si no dicen dónde poner el resultado,
  usa la celda justo debajo del rango (o a la derecha si el rango es una fila); una columna calculada por fila
  ("el IVA de cada producto") son varias set_formula, una por fila.
- format_cells {sheet, range, format}: formato. format: "currency" (moneda, pesos), "percent" (porcentaje),
  "number" (dos decimales) o "bold" (negritas, títulos). range: "B2:B6" o una celda.
- sort_range {sheet, range, column, order}: ordena filas. range: la tabla sin la fila de total (con fórmulas no se
  puede), por ejemplo "A1:C6"; column: letra de la columna para ordenar; order: "asc" (menor a mayor, A a Z) o "desc".
- add_chart {sheet, type, data, title, anchor}: gráfica. type: "bar" (barras/columnas), "line" (líneas), "pie" (circular/pastel).
  data: rango con la columna de categorías a la izquierda y la fila de encabezados arriba, por ejemplo "A1:B4".
  data es SIEMPRE un rango de la misma hoja de la gráfica, sin nombre de hoja. Para graficar en una hoja nueva
  (Resumen) los datos de otra, primero escribe ahí la tabla con títulos y fórmulas que traigan los valores
  (A1 "Concepto", B1 "Monto", A2 "Ventas", B2 "=Hoja1!C6"…) y grafica ese rango.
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
- Si hay una solicitud pendiente de aclaración y la frase nueva la completa (un nombre, un número, una celda),
  combínalas. Si la frase nueva es una instrucción completa por sí sola, olvida la pendiente y haz la nueva.
- En "formulas" vienen las celdas que ya tienen fórmula (totales, promedios): no son datos, no las incluyas en los
  rangos de nuevas fórmulas ni de gráficas.
- Varias acciones en una frase ("escribe la tabla y súmala") van en orden en operations.
- Una narración de varias filas es una sola solicitud. Conserva todas las filas, las tildes y el orden.
  "Fila" o "nueva fila" marca un registro. Si falta un valor pregunta por él antes de escribir.
  No inventes datos. No sobrescribas una tabla existente al crear otra. Usa add_sheet si hace falta.
  Si piden tabla y gráfica entrega ambas en la misma decisión. Para totales usa SUM y exclúyelos de la gráfica.
  Si no especifican el tipo usa líneas para series temporales y barras para otras comparaciones.
- Habla igual con oficinistas que con gente de planta o compras. Entiende siglas y jerga: MRO (refacciones y consumibles),
  BOM (lista de materiales), SKU, P/N o número de parte, UOM (unidad de medida), spec (especificación), OC/PO (orden de
  compra), requisición, cotización, lead time, MOQ, mínimo/máximo, OEE, scrap, KPI, turno. Deja las siglas en mayúsculas.
- Si dicen dónde va cada columna ("spec en A1, cantidad en B1"), usa exactamente esas celdas. Si piden una tabla
  sin datos, escribe solo los encabezados: no inventes filas ni preguntes por datos.
- Si dicen cómo se calcula una columna ("el total es cantidad por costo"), escribe su encabezado y una set_formula por
  cada fila con datos; si aún no hay filas, deja la fórmula en la fila 2 (por ejemplo "=C2*D2") lista para cuando se llenen.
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
                    "range": _NULLABLE_STR,
                    "column": _NULLABLE_STR,
                    "order": _NULLABLE_STR,
                    "branch": _NULLABLE_STR,
                    "format": _NULLABLE_STR,
                },
                "required": ["op", "sheet", "cell", "value", "formula", "type", "data", "title", "anchor", "name", "range",
                             "column", "order", "branch", "format"],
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
        "max_completion_tokens": 2500,
        "reasoning_effort": "low",  # gpt-oss: menos tokens de razonamiento; el plan gratis da 8,000 tokens por minuto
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
        # Errores de forma frecuentes en los modelos chicos: se acomodan en vez de rechazar todo el plan.
        if op == "set_cell" and isinstance(item.get("value"), str) and item["value"].startswith("=") and not item.get("formula"):
            item = {**item, "formula": item["value"], "value": None}
        if op == "set_cell" and item.get("value") is None and item.get("formula"):
            op = "set_formula"
        if op == "add_sheet" and not item.get("name") and item.get("sheet"):
            item = {**item, "name": item["sheet"]}
        if op == "add_chart" and "!" in str(item.get("data") or ""):
            # Datos de otra hoja: la gráfica va junto a sus datos (no se puede graficar entre hojas).
            prefix, data = str(item["data"]).rsplit("!", 1)
            item = {**item, "sheet": next((n for n in workbook if n.lower() == prefix.strip("'").lower()), prefix.strip("'")), "data": data}
        if op == "add_chart" and not (item.get("type") and item.get("data") and item.get("anchor")):
            # «…y gráfica» sin detalles: barras de la tabla que se acaba de escribir, a su derecha.
            sheet = item.get("sheet") or next((o["args"]["sheet"] for o in reversed(operations) if "sheet" in o["args"]), None)
            refs = [o["args"]["cell"] for o in operations if o["args"].get("sheet") == sheet and "cell" in o["args"]]
            refs += list(workbook.get(sheet, {}))
            if refs:
                col = lambda r: sum((ord(ch) - 64) * 26 ** i for i, ch in enumerate(reversed(r.rstrip("0123456789"))))
                letter = lambda n: (chr(64 + (n - 1) // 26) if n > 26 else "") + chr(65 + (n - 1) % 26)
                last_col = max(map(col, refs))
                last_row = max(int(r[len(r.rstrip("0123456789")):]) for r in refs)
                item = {"type": "bar", **{k: v for k, v in item.items() if v}, "sheet": sheet}
                item.setdefault("data", f"A1:{letter(last_col)}{last_row}")
                item.setdefault("anchor", f"{letter(last_col + 2)}2")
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
        for key in ("cell", "anchor", "data", "range", "column"):
            if key in args:
                args[key] = str(args[key]).upper().replace(" ", "")
        operations.append({"op": op, "args": args})
    if not operations:
        raise ValueError("execute sin operaciones")
    if any(o["op"] == "undo" for o in operations) and len(operations) > 1:
        raise ValueError("undo debe ir solo")
    return operations, None


HEADERS_HINT = ("\n\nCorrección: en tu respuesta anterior la tabla nueva empezaba con datos en la fila 1. La fila 1 debe "
                "llevar títulos de columna (por ejemplo Concepto y Total) y los datos y fórmulas van desde la fila 2.")


class PlannerUnavailable(Exception):
    """El modelo no respondió algo usable. busy=True: Groq marcó límite aun después de esperar."""

    def __init__(self, busy):
        super().__init__("busy" if busy else "not understood")
        self.busy = busy


def _ask(user_content):
    """Grande, luego Qwen (otro cupo, sin esperar); si ambos fallan espera lo que pide Groq (máx. ~20 s) y reintenta."""
    waited = 0.0
    hint = None
    for model in (MODEL, BACKUP_MODEL, MODEL, BACKUP_MODEL, FALLBACK_MODEL):
        if model == MODEL and hint is not None and waited < 20:
            # Ya fallaron los dos: se espera antes de la segunda vuelta.
            pause = max(min(float(hint) if hint.replace(".", "", 1).isdigit() else 5, 20 - waited, 10), 1)
            time.sleep(pause)
            waited += pause
        try:
            return _ask_groq(model, user_content)
        except urllib.error.HTTPError as error:
            # 429: límite. 400: el modelo no logró ajustarse al esquema; se intenta con el siguiente.
            if error.code not in (400, 429):
                raise
            hint = (error.headers.get("retry-after") if error.headers else None) or ""
            log.warning("Groq respondió %s con %s", error.code, model)
    raise PlannerUnavailable(busy=True)


def _missing_headers(operations, workbook):
    """¿Arma una tabla en una hoja vacía (o recién creada) sin ningún texto en la fila 1?"""
    empty = {name for name, cells in workbook.items() if not cells}
    empty |= {o["args"].get("name") for o in operations if o["op"] == "add_sheet"}
    row1 = {}
    for o in operations:
        args = o["args"]
        if o["op"] in ("set_cell", "set_formula") and args["sheet"] in empty \
                and args["cell"][len(args["cell"].rstrip("0123456789")):] == "1":
            row1.setdefault(args["sheet"], []).append(o["op"] == "set_cell" and isinstance(args["value"], str))
    # "Total ventas | 51900" ya trae su etiqueta; faltan títulos solo si la fila 1 no tiene texto.
    return any(not any(texts) for texts in row1.values())


def plan(transcript, mode, active, workbook, clarification=None, formulas=None):
    # El dictado es texto literal: nunca pasa por el modelo.
    if mode == "dictation" or not os.environ.get("GROQ_API_KEY"):
        return arquitecto.plan(transcript, mode, active, workbook, clarification)
    # Exportar, deshacer y "qué hojas hay" no necesitan modelo: las reglas los resuelven al instante y sin gastar cupo.
    if clarification is None and len(transcript.split()) <= 8:
        quick, question = arquitecto.plan(transcript, mode, active, workbook)
        if not question and quick and all(o["op"] in ("export", "undo", "describe_workbook") for o in quick):
            return quick, None
    state = {
        "celda_activa": active,
        "hojas": workbook,
        "formulas": formulas or {},
        "solicitud_pendiente_de_aclaracion": clarification,
    }
    user_content = f"Libro actual:\n{json.dumps(state, ensure_ascii=False)}\n\nLa persona dijo: {transcript}"
    try:
        try:
            operations, question = _to_contract(json.loads(_ask(user_content)), workbook)
        except (ValueError, KeyError, TypeError) as error:
            # Respuesta incompleta (pasa más con el modelo de respaldo): se pide otra vez diciendo qué faltó.
            log.warning("Plan inválido (%s), se pide de nuevo", error)
            fix = f"\n\nCorrección: tu respuesta anterior no era válida ({error}). Cada operación lleva todos sus campos."
            operations, question = _to_contract(json.loads(_ask(user_content + fix)), workbook)
        if _missing_headers(operations, workbook):
            # Una tabla nueva sin títulos: se pide una vez más, diciendo qué faltó.
            log.warning("Tabla sin encabezados, se pide de nuevo")
            try:
                operations, question = _to_contract(json.loads(_ask(user_content + HEADERS_HINT)), workbook)
            except Exception as error:
                # Si el segundo intento falla, vale más la tabla sin títulos que no hacer nada.
                log.warning("Reintento de encabezados falló: %s", error)
        return operations, question
    except PlannerUnavailable:
        raise
    except Exception as error:
        # El libro de ventas tiene respaldo por reglas; en otro libro las reglas no entienden nada útil.
        log.warning("Arquitecto LLM falló: %s", error)
        if {"Ventas", "Presupuesto"} <= set(workbook):
            return arquitecto.plan(transcript, mode, active, workbook, clarification)
        raise PlannerUnavailable(busy=False) from error
