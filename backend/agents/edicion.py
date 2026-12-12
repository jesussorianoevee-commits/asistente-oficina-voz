"""Resolve common spoken spreadsheet commands against the actual open sheet."""

import re

from openpyxl.utils import column_index_from_string, get_column_letter

from .arquitecto import _number, _operation, _SEQUENCE, normalize


_LETTERS = dict(zip(
    "a be ce de e efe ge hache i jota ka ele eme ene o pe cu erre ese te u uve dobleuve equis ye zeta".split(),
    "ABCDEFGHIJKLMNOPQRSTUVWXYZ",
))
_LETTERS.update({"ve": "V", "doble u": "W", "i griega": "Y", "ere": "R"})
_COLUMN = "|".join(_LETTERS) + "|[a-z]{1,2}"
_ADDRESS = re.compile(rf"(?:(?:la )?celda )?({_COLUMN})\s*(.+)")
_NAVIGATE = (r"(?:ve|ir|vamos|llevame|muevete|navega|salta|selecciona|abre|cambia de hoja|"
             r"lee|leeme|que hay en|que dice)(?: a| al)? ")
_EDIT = r"(?:cambia|modifica|actualiza|corrige|ajusta|pon|escribe|anota|guarda|edita)(?:me|lo|la|le)? "
_CLEAR = r"(?:borra|elimina|limpia|vacia)(?: el contenido de)? "
_PREPOSITION = re.compile(r" (?:a|por|con|igual a|en) ")


def _coordinate(words):
    typed = re.fullmatch(r"(?:(?:la )?celda )?([a-z]{1,2}[1-9]\d{0,2})", words)
    if typed:
        return typed[1].upper()
    match = _ADDRESS.fullmatch(words)
    if not match:
        return None
    column, spoken_row = match.groups()
    row = _number(spoken_row)
    if type(row) is int and 1 <= row <= 999:
        return f"{_LETTERS.get(column, column.upper())}{row}"
    return None


def _where(words, active, sheets, allow_sheet=False):
    words = re.sub(r"^(?:en )?(?:la hoja |hoja )?", "", words)
    if words in {"aqui", "esta celda", "la celda activa", "la celda actual", "celda actual"}:
        return active
    for name in sorted(sheets, key=len, reverse=True):
        title = normalize(name)
        if allow_sheet and words == title:
            return {"sheet": name, "cell": "A1"}
        if words.startswith(title + " ") or words.startswith(title + ","):
            ref = _coordinate(words[len(title):].lstrip(", "))
        else:
            match = re.fullmatch(rf"(.+?) (?:de|en) (?:la hoja |hoja )?{re.escape(title)}", words)
            ref = _coordinate(match[1]) if match else None
        if ref:
            return {"sheet": name, "cell": ref}
    ref = _coordinate(words)
    if ref:
        return {"sheet": active["sheet"], "cell": ref}
    return None


def _move(words, active):
    step = re.fullmatch(
        r"(?:(?:ve|muevete|avanza) )?(?:(\w+) (?:celdas?|filas?|columnas?) )?"
        r"(?:hacia |a la )?(arriba|abajo|izquierda|derecha)|"
        r"(siguiente|anterior) (fila|columna|celda)|(fila|columna|celda) (siguiente|anterior)",
        words,
    )
    if not step:
        return None
    column, row = re.fullmatch(r"([A-Z]+)(\d+)", active["cell"]).groups()
    x, y = column_index_from_string(column), int(row)
    distance, direction, order, unit, unit_after, order_after = step.groups()
    if direction:
        amount = _number(distance) if distance else 1
        if type(amount) is not int or amount <= 0:
            return [], "Indica cuántas celdas avanzar. Por ejemplo, dos celdas a la derecha."
        dx, dy = {"arriba": (0, -1), "abajo": (0, 1),
                  "izquierda": (-1, 0), "derecha": (1, 0)}[direction]
        dx, dy = dx * amount, dy * amount
    else:
        amount = 1 if (order or order_after) == "siguiente" else -1
        dx, dy = (0, amount) if (unit or unit_after) == "fila" else (amount, 0)
    if not 1 <= x + dx <= 702 or not 1 <= y + dy <= 999:
        return [], f"Estás en el borde de la hoja, en {active['cell']}. ¿A qué celda quieres ir?"
    return [_operation("go_to", sheet=active["sheet"], cell=f"{get_column_letter(x+dx)}{y+dy}")], None


def _by_header(words, sheet, cells, followup=None):
    """Use exact titles and first-column labels. Never choose among duplicate rows."""
    target = re.sub(r"^(?:el |la )?(?:columna )?", "", words)
    headers = {}
    for ref, title in cells.items():
        if isinstance(title, str) and re.fullmatch(r"[A-Z]{1,2}1", ref) and title.strip():
            headers.setdefault(normalize(title), []).append(ref[:-1])
    for title in sorted(headers, key=len, reverse=True):
        if not (target == title or target.startswith(title + " ")):
            continue
        if len(headers[title]) > 1:
            return None, f"Hay varias columnas llamadas {title}. Di el cambio con la celda, por ejemplo, cambia be dos a diez."
        label = re.sub(r"^(?:(?:de|en) |del )?(?:la |el )?", "", target[len(title):].strip())
        reply = normalize(followup).removeprefix("la ").removeprefix("fila ") if followup else ""
        if not label and reply:
            label = f"fila {reply}" if type(_number(reply)) is int else reply
        if not label:
            return None, f"¿En qué fila cambio {title}? Di, por ejemplo, fila dos."
        match = re.fullmatch(r"(?:fila|renglon) (.+)", label)
        if match:
            row = _number(match[1])
            if type(row) is not int or not 1 <= row <= 999:
                return None, "Indica el número de fila, del uno al 999."
        else:
            matches = [ref[1:] for ref, value in cells.items()
                       if re.fullmatch(r"A[1-9]\d*", ref) and ref != "A1" and normalize(str(value)) == label]
            if not matches:
                return None, f"No encontré {label} en la primera columna de {sheet}. ¿En qué fila está?"
            if len(matches) > 1:
                if str(_number(reply)) not in matches:
                    return None, f"{label} aparece en las filas {', '.join(matches[:5])}. ¿Cuál fila quieres?"
                matches = [str(_number(reply))]
            row = matches[0]
        return {"sheet": sheet, "cell": f"{headers[title][0]}{row}"}, None
    return None, None


def _resolve(target, active, sheets, followup=None):
    explicit = _where(target, active, sheets)
    if explicit:
        return explicit, None
    return _by_header(target, active["sheet"], sheets[active["sheet"]], followup)


def _write(location, original):
    text = original.strip()
    plain = normalize(text)
    if not plain:
        return [], f"¿Qué valor pongo en {location['sheet']}, {location['cell']}?"
    if re.match(r"^(?:la |el )?(?:formula\b|(?:suma|promedio|minimo|maximo) de )|^=", plain):
        return None  # Only the formula planner and validator can authorize a formula.
    if plain.startswith(("texto ", "el texto ")):
        literal = text.split(maxsplit=2 if plain.startswith("el ") else 1)[-1]
        return [_operation("set_cell", **location, value=literal, literal=True)], None
    if re.search(r" y (?:la )?(?:celda )?(?:[a-z]{1,2}\d+|(?:" + _COLUMN + r") \w+) (?:a|por|con) ", plain):
        return [], "Para evitar confusiones, indica un cambio a la vez. Por ejemplo, cambia be dos a diez."
    value = _number(plain)
    if value is None:
        if re.match(r"^[-+]?[\d$]|^menos\b", plain) or re.search(r" (?:por ciento|pesos)$", plain):
            return [], "Necesito una cantidad sin separadores de miles. Para texto, di «texto» antes del valor."
        value = text
    return [_operation("set_cell", **location, value=value)], None


def _edit(raw, words, active, sheets, followup):
    target = re.sub(r"^en ", "", words)
    if target.startswith(("a ", "por ", "con ")) and re.match(r"^\w+(?:lo|la) ", normalize(raw)):
        return _write(active, raw.split(maxsplit=2)[-1])
    # "Pon veintidós en be dos" also works for names and other literal text.
    if " en " in target and normalize(raw).startswith(("pon ", "escribe ", "anota ")):
        _, location = target.rsplit(" en ", 1)
        dest = _where(location, active, sheets)
        if dest and _coordinate(location):
            return _write(dest, raw.split(maxsplit=1)[1].rsplit(None, len(location.split())+1)[0])
    candidates = [(target[:m.start()], target[m.end():]) for m in _PREPOSITION.finditer(target)
                  if not target[m.end():].startswith(("la fila ", "fila ", "la hoja ", "hoja "))]
    if words.startswith("en ") or normalize(raw).startswith(("escribe ", "pon ")):
        parts = target.split()
        candidates.extend((" ".join(parts[:i]), " ".join(parts[i:])) for i in range(min(6, len(parts)-1), 0, -1)
                          if _coordinate(" ".join(parts[:i])))
    for address, value in candidates:
        dest, question = _resolve(address, active, sheets, followup)
        if question:
            return [], question
        if dest:
            return _write(dest, " ".join(raw.split()[-len(value.split()):]))
    target = re.sub(r" (?:a|por|con|igual a)$", "", target)
    dest, question = _resolve(target, active, sheets)
    if dest:
        return _write(dest, re.sub(r"^(?:a |por |con )", "", followup or "", flags=re.I))
    if question and followup:
        parts = re.split(r"(?:,\s*(?:(?:a|por|con) )?| (?:a|por|con) )", followup, maxsplit=1, flags=re.I)
        if len(parts) == 2:
            dest, _ = _resolve(target, active, sheets, parts[0])
            if dest:
                return _write(dest, parts[1])
    return ([], question) if question else None


def plan_edit(transcript, active, sheets, clarification=None):
    """Return (operations, question) for a local command, or None for the full planner."""
    raw = re.sub(r"[, ]*\bpor favor[.!?]*$", "", transcript.strip(), flags=re.I)
    words = normalize(raw)
    if _SEQUENCE.search(words):
        return None
    if clarification and words in {"si", "confirmo", "si confirmo", "confirmar", "si borra"}:
        pending = re.fullmatch(_CLEAR + r"(.+)", normalize(clarification).removesuffix(" por favor").rstrip(","))
        if pending:
            dest, _ = _resolve(pending[1], active, sheets)
            if dest:
                return [_operation("set_cell", **dest, value="")], None
    clear = re.fullmatch(_CLEAR + r"(.+)", words)
    if clear:
        dest, question = _resolve(clear[1], active, sheets)
        if not dest:
            return [], question or "¿Qué celda quieres borrar? Di «borra be dos»."
        return [], f"¿Borro el contenido de {dest['sheet']}, {dest['cell']}? Di «confirmo» o «cancelar»."
    move = _move(words, active)
    if move:
        return move
    navigate = re.fullmatch(_NAVIGATE + r"(.+)", words)
    if navigate:
        dest = _where(navigate[1], active, sheets, allow_sheet=True)
        if not dest:
            dest, _ = _by_header(navigate[1], active["sheet"], sheets[active["sheet"]])
        if dest:
            return [_operation("go_to", **dest)], None
    edit = re.fullmatch(_EDIT + r"(.+)", words)
    if edit:
        return _edit(raw, edit[1], active, sheets, None)
    if clarification and not re.match(r"^(?:exporta|descarga|deshaz|deshacer|crea|genera|lee|abre|ve|compara)\b", words):
        previous = re.fullmatch(_EDIT + r"(.+)", normalize(clarification))
        if previous:
            return _edit(clarification, previous[1], active, sheets, raw)
    return None
