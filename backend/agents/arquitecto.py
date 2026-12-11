"""Turn the Spanish demo vocabulary into typed workbook operations."""

import re
from difflib import get_close_matches
import unicodedata


def normalize(value):
    unaccented = "".join(
        char for char in unicodedata.normalize("NFD", value.casefold())
        if not unicodedata.combining(char)
    )
    return " ".join(unaccented.replace("¿", "").replace("¡", "").split()).strip(" .!?")


_SMALL = {
    name: index for index, name in enumerate(
        "cero uno dos tres cuatro cinco seis siete ocho nueve diez once doce trece catorce "
        "quince dieciseis diecisiete dieciocho diecinueve veinte veintiuno veintidos "
        "veintitres veinticuatro veinticinco veintiseis veintisiete veintiocho veintinueve".split()
    )
}
_SMALL.update({"un": 1, "una": 1, "veintiun": 21})
_TENS = dict(zip("treinta cuarenta cincuenta sesenta setenta ochenta noventa".split(), range(30, 100, 10)))
_HUNDREDS = dict(zip(
    "ciento doscientos trescientos cuatrocientos quinientos seiscientos setecientos ochocientos novecientos".split(),
    range(100, 1000, 100),
))
_EDIT = r"cambia(?:me|lo)?|corrige(?:me|lo)?|ajusta(?:me|lo)?|actualiza(?:me|lo)?|modifica(?:me|lo)?|pon(?:me|lo)?|escribe"
_EXPORT = r"export\w*|genera\w*|crea\w*|prepara\w*|dame|descarga\w*"
_SEQUENCE = re.compile(rf"\s+(?:y|luego|despues)\s+(?=(?:{_EDIT}|{_EXPORT}|deshaz|explica)\b)")
_CELL = r"[a-z]{1,3}[1-9][0-9]{0,6}"


def _small_number(words):
    if words in _SMALL:
        return _SMALL[words]
    first, _, rest = words.partition(" ")
    if first in _TENS:
        if not rest:
            return _TENS[first]
        if rest.startswith("y ") and 1 <= _SMALL.get(rest[2:], 0) <= 9:
            return _TENS[first] + _SMALL[rest[2:]]
    if words == "cien":
        return 100
    if first in _HUNDREDS:
        suffix = _small_number(rest) if rest else 0
        if suffix is not None and 0 <= suffix < 100:
            return _HUNDREDS[first] + suffix
    return None


def _whole_number(words):
    match = re.fullmatch(r"(?:(.*?) )?mil(?: (.+))?", words)
    if not match:
        return _small_number(words)
    groups, rest = match.groups()
    multiplier = _small_number(groups) if groups else 1
    suffix = _small_number(rest) if rest else 0
    if multiplier is None or multiplier < 1 or suffix is None:
        return None
    return multiplier * 1000 + suffix


def _number(words):
    words = words.strip()
    if re.fullmatch(r"-?[0-9]{1,12}(?:\.[0-9]{1,6})?", words):
        return float(words) if "." in words else int(words)
    negative = words.startswith("menos ")
    if negative:
        words = words.removeprefix("menos ")
    whole, marker, decimal = words.partition(" punto ")
    value = _whole_number(whole)
    if value is None:
        return None
    if marker:
        digits = [_SMALL.get(word, -1) for word in decimal.split()]
        if digits and all(0 <= digit <= 9 for digit in digits):
            value = float(f"{value}.{''.join(map(str, digits))}")
        else:
            fractional = _small_number(decimal)
            if fractional is None:
                return None
            value = float(f"{value}.{fractional}")
    return -value if negative else value


def _operation(name, **args):
    return {"op": name, "args": args}


def _branches(sheet):
    return {
        str(name): int(cell[1:]) for cell, name in sheet.items()
        if isinstance(name, str) and name.strip() and re.fullmatch(r"A[2-9]|A[1-9][0-9]+", cell)
    }


def _matching_branches(words, branches):
    candidates = []
    for branch in sorted(branches, key=len, reverse=True):
        name = normalize(branch)
        if re.search(rf"(?<!\w){re.escape(name)}(?!\w)", words):
            candidates.append(branch)
            words = re.sub(rf"(?<!\w){re.escape(name)}(?!\w)", " ", words)
    return candidates


def _sheet_cell(words, workbook):
    for sheet in sorted(workbook, key=len, reverse=True):
        name = re.escape(normalize(sheet))
        match = re.search(rf"\b{name}\s*[, ]\s*(?:celda )?({_CELL})\b", words)
        if not match:
            match = re.search(rf"\b({_CELL})\s+(?:de|en)\s+(?:la hoja )?{name}\b", words)
        if match:
            return sheet, match.group(1).upper()
    return None


def _edit_value(words, active, workbook):
    explicit = _sheet_cell(words, workbook)
    if explicit:
        sheet, cell = explicit
        address = re.search(rf"\b{cell.lower()}\b", words)
        tail = words[address.end():]
        tail = re.sub(rf"^\s+(?:de|en)\s+(?:la hoja )?{re.escape(normalize(sheet))}\b", "", tail)
        value = _number(re.sub(r"^[ ,]*(?:a |en |con |igual a )?", "", tail))
        if value is not None:
            return [_operation("set_cell", sheet=sheet, cell=cell, value=value)], None
        return [], f"¿Qué número guardo en {sheet}, {cell}?"

    sheet = "Ventas" if re.search(r"\bventas?\b", words) else "Presupuesto"
    branches = _branches(workbook.get(sheet, {}))
    candidates = _matching_branches(words, branches)
    amount = re.search(r"\b(?:a|en|por)\s+(.+)$", words)
    value = _number(amount[1]) if amount else None
    if len(candidates) == 1 and value is not None:
        return [_operation("set_cell", sheet=sheet, cell=f"B{branches[candidates[0]]}", value=value)], None
    if not candidates and value is not None and re.match(r"^(?:cambialo|corrigelo|ajustalo|actualizalo|modificalo|ponlo)\b", words):
        return [_operation("set_cell", **active, value=value)], None
    if len(candidates) == 1:
        return [], f"¿A qué número cambio el importe de {candidates[0]}?"
    branch_list = ", ".join(branches)
    return [], f"¿De qué sucursal y a qué valor cambio el importe? Sucursales disponibles: {branch_list}."


def _export_formats(words):
    excel = bool(re.search(r"\b(?:excel|xlsx|libro)\b", words))
    word = bool(re.search(r"\b(?:word|docx|documento)\b", words))
    return (["xlsx"] if excel or not word else []) + (["docx"] if word else [])


def _single(words, active, workbook):
    if re.search(r"\b(?:deshaz\w*|deshacer|revierte|revertir)\b", words):
        return [_operation("undo")], None
    if re.search(r"\b(?:explica\w*|salio|sale|origen|procedencia|calculaste)\b", words):
        branches = _branches(workbook.get("Presupuesto", {}))
        candidates = _matching_branches(words, branches)
        if len(candidates) > 1:
            return [], "¿De cuál sucursal quieres conocer el origen del resultado?"
        return [_operation("explain_result", branch=candidates[0] if candidates else None)], None
    if re.search(r"\b(?:ventas)\b.*\b(?:contra|frente|presupuesto|metas?)\b", words) and re.search(
        r"\b(?:compara\w*|anali[sz]\w*|informe|reporte|resumen)\b", words
    ):
        operations = [_operation("build_report", actual_sheet="Ventas", budget_sheet="Presupuesto", summary_sheet="Resumen")]
        if re.search(r"\b(?:excel|xlsx|word|docx)\b", words):
            operations.extend(_operation("export", format=name) for name in _export_formats(words))
        return operations, None
    if re.search(r"\b(?:describe|contenido|hojas|que tiene|que contiene)\b", words):
        return [_operation("describe_workbook")], None
    if re.search(r"\b(?:ve|ir|abre|navega|ubica\w*|selecciona)\b", words):
        target = _sheet_cell(words, workbook)
        if target:
            return [_operation("go_to", sheet=target[0], cell=target[1])], None
        return [], "¿A qué hoja y celda debo ir? Por ejemplo, Presupuesto B2."
    if re.search(rf"\b(?:{_EDIT})\b", words):
        return _edit_value(words, active, workbook)
    if re.search(rf"\b(?:{_EXPORT})\b", words):
        if re.search(r"\b(?:pdf|powerpoint|pptx|csv)\b", words):
            return [], "Puedo exportar Excel o Word. ¿Cuál formato prefieres?"
        return [_operation("export", format=name) for name in _export_formats(words)], None
    return [], "¿Quieres comparar ventas, cambiar una cifra, revisar su origen o exportar un archivo?"


UPLOAD_HINT = "Para trabajar con tu Excel di «Sube un archivo», o pulsa el botón Subir archivo, y elige el archivo."


def upload_hint(transcript):
    """Pide subir o abrir un archivo (aunque el reconocimiento diga «archibo»): eso lo hace el navegador, no el modelo."""
    words = re.findall(r"\w+", normalize(transcript))
    verb = any(w.startswith(("sub", "carg", "abr", "import")) for w in words)
    return UPLOAD_HINT if verb and any(get_close_matches(w, ["archivo", "documento", "excel"], cutoff=0.7) for w in words) else None


def plan(transcript, mode, active, workbook, clarification=None):
    """Return ordered operations, or a question and no operations."""
    if mode == "dictation":
        return [_operation("set_cell", **active, value=transcript, literal=True)], None

    words = re.sub(r"[, ]*\bpor favor$", "", normalize(transcript))
    if clarification and not re.search(rf"\b(?:{_EDIT}|{_EXPORT}|compara\w*|deshaz|explica\w*)\b", words):
        words = f"{normalize(clarification)} {words.replace(',', ' ')}"
    operations = []
    for clause in _SEQUENCE.split(words):
        planned, question = _single(clause, active, workbook)
        if question:
            return [], question
        operations.extend(planned)
    return operations, None
