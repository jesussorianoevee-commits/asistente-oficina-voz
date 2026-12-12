"""Convierte una narración en un plan atómico. Solo genera operaciones del contrato."""

import re
import unicodedata

from openpyxl.utils import column_index_from_string, get_column_letter as col

from .arquitecto import _number, _operation, normalize
from .formulas import cells_in, FormulaError

_START = (r"^(?:por favor[, ]+)?(?:(?:quiero|necesito|puedes|podrias)(?: que)? )?(?:me )?"
          r"(?:(?:haz|hagas|hacer|crea|crear|crees|genera|generar|arma|prepara|construye|dibuja|inserta|agrega|pon|dame|dicta)(?:me)? )?"
          r"(?:(?:una?|la|el) )?")
_GRAPH = r"(?:grafic[ao]s?|graficar|grafical[ao]|diagrama)\b"
_KIND = r"(?:de )?(?:barras?|columnas?|lineas?|lineal|pastel|circular|torta|sectores)\b"
_ACTION = r"(?:(?:y |con |mas |luego |despues )*(?:(?:haz|crea|agrega|incluye|genera|pon|dibuja)(?:me)? )?(?:(?:una?|la|el|su) )?)"
_MONTHS = "enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre".split()
_DAYS = "lunes martes miercoles jueves viernes sabado domingo".split()
_TOPIC = r"ventas|gastos|ingresos|costos|compras|sueldos|inventario|precios|presupuesto|produccion|calificaciones|pedidos|ahorros|ganancias|utilidades"
_EXAMPLE = "Di, por ejemplo, «tabla de ventas, enero cien, febrero doscientos y gráfica de barras»."
_ROW = r"\s*(?:;|\b(?:nueva |siguiente )?(?:fila|renglon)\b)\s*"
_NUMBER = (int, float)


def _text(value):
    text = value.strip(" ,:;.")
    return text[:1].upper() + text[1:]


def _tokens(text):
    """Números de varias palabras, sin juntar valores separados con coma o pausa."""
    words = re.findall(r"-?\d+(?:\.\d+)?|[^\s,:;$]+|[,;:]", text)
    i = 0
    while i < len(words):
        for end in range(min(i + 10, len(words)), i, -1):
            amount = _number(normalize(" ".join(words[i:end])))
            if amount is not None:
                yield amount
                i = end
                break
        else:
            if words[i] not in (",", ":", ";"):
                yield words[i]
            i += 1


def _rows(text, width):
    # «fila Nuevo León coma Norte coma 40» admite campos de texto y nombres compuestos.
    for section in re.split(_ROW, text, flags=re.I):
        section = section.strip(" ,.:")
        if not section:
            continue
        fields = [v.strip() for v in section.split(",")]
        if width and len(fields) == width and all(fields):
            values = [_number(normalize(f).removesuffix(" pesos").lstrip("$")) for f in fields]
            if not any(any(type(t) in _NUMBER for t in _tokens(v))
                       for v, amount in zip(fields, values) if amount is None):
                yield [amount if amount is not None else _text(f) for f, amount in zip(fields, values)]
                continue
        label, values = [], []
        for token in _tokens(section):
            if type(token) in _NUMBER:
                values.append(token)
            elif normalize(token) in {"pesos", "peso", "unidades", "piezas", "y"} and values:
                continue
            else:
                if values:
                    yield ([_text(" ".join(label))] if label else []) + values
                    label, values = [], []
                if label or normalize(token) not in {"y", "en"}:
                    label.append(token)
        if label or values:
            yield ([_text(" ".join(label))] if label else []) + values


def _header(text):
    text = re.sub(r"^(?:con |de )?(?:las? |los )?(?:siguientes )?(?:\d+ |dos |tres |cuatro )?(?:columnas?|encabezados?|t[ií]tulos?)\b[ :]*",
                  "", text.strip(" :,."), flags=re.I)
    if not text:
        return []
    parts = re.split(r"\s*,\s*(?:y )?|\s+y\s+|\s+columna\s+", text, flags=re.I)
    if len(parts) == 1 or ("," not in text and all(normalize(t) in
            "mes dia producto precio cantidad unidades ventas gastos ingresos costos nombre edad monto vendedor sucursal".split()
            for part in parts for t in part.split())):
        parts = [t for part in parts for t in part.split()]
    return [_text(t) for t in parts if t.strip()]


def _split_table(raw):
    text = raw.strip(" ,:;.")
    words = normalize(text)
    topic = None
    subject = re.match(rf"^(?:de )?(?:las? |los )?({_TOPIC})(?: mensuales| semanales| diari[ao]s| por (?:mes|dia|producto|sucursal))?(?=[ ,:;.]|$)", words)
    if subject and not words[subject.end():].lstrip(" ,").startswith("y "):
        topic = _text(text[subject.start(1):subject.end(1)])
        text = text[subject.end():].lstrip(" ,:;.")
    elif not subject:
        text = re.sub(r"^de [^,:;]+? con (?:las |los )?(?=columnas\b|encabezados\b)", "", text, flags=re.I)
    text = re.sub(r"^(?:con |de )?(?:(?:los |estos |los siguientes )?datos\b[ :,]*)?", "", text, flags=re.I)
    text = re.sub(r"^(?:los )?meses(?: de)?\b[ ,:]*", "", text, flags=re.I)
    months = "|".join(_MONTHS)
    text = re.sub(rf"^(?:{months}) a (?:{months})[ ,:]+(?=(?:{months})\b)", "", text, flags=re.I)
    text = re.sub(r"\b(?:primer[ao]?|segund[ao]|tercer[ao]?|cuart[ao]|quint[ao]) (fila|rengl[oó]n)\b",
                  r"\1", text, flags=re.I)
    # El reconocedor puede insertar un punto entre los encabezados y el primer dato.
    text = re.sub(r"\.(?!\d)\s*", "; ", text)
    text = re.sub(r";\s*(?=fila\b)", " ", text, flags=re.I)
    words = normalize(text)
    marker = re.search(r"\b(?:(?:con |y )?(?:los siguientes |estos |los )?datos|(?:primera |nueva )?(?:fila|renglon))\b|;", words)
    if marker and marker[0] == ";" and any(type(v) in _NUMBER for v in _tokens(text[:marker.start()])):
        marker = None
    headers = []
    if marker:
        headers = _header(text[:marker.start()].strip(" ,:;"))
        text = text[marker.end():].strip(" ,:;")
    else:
        # Detecta «columnas producto, cantidad y precio, manzana 3 15, pera 4 18».
        keys = re.match(r"^(?:las |los )?(?:siguientes )?(?:\d+ |dos |tres |cuatro )?(?:columnas|encabezados|titulos)\b[ :]*", words)
        prefix = text[keys.end():] if keys else text
        first = next((m.start() for m in re.finditer(r"\S+", prefix)
                      if _number(normalize(m[0].strip(",;:$"))) is not None), None)
        if first is not None:
            intro = prefix[:first].strip()
            boundary = max(intro.rfind(":"), intro.rstrip(",").rfind(","))
            known = re.match(r"^(?:mes|dia|producto|nombre|concepto|sucursal|vendedor|categoria)\b", normalize(intro))
            if boundary > 0 and (keys or known or " y " in intro.lower()):
                headers = _header(intro[:boundary])
                text = prefix[boundary+1:]
            elif (keys or known) and len(intro.split()) >= 3:
                # Sin puntuación el primer campo del primer registro es la última palabra.
                title, _, _ = intro.rpartition(" ")
                headers = _header(title)
                text = prefix[len(title):]
            elif keys:
                return [], [], topic
        elif keys or " y " in words:
            return _header(prefix), [], topic
    return headers, list(_rows(text, len(headers))), topic


def _chart_kind(words):
    if re.search(r"\b(?:pastel|circular|torta|sectores)\b", words):
        return "pie"
    if re.search(r"\b(?:lineas?|lineal|tendencia|evolucion)\b", words):
        return "line"
    if re.search(r"\b(?:barras?|columnas?)\b", words):
        return "bar"
    return "auto"


def _chart(sheet, kind, headers, rows, start, charts):
    if len(headers) < 2 or not rows:
        return [], "Necesito categorías y al menos una columna de números. " + _EXAMPLE
    if any(type(v) not in _NUMBER for row in rows for v in row[1:]):
        return [], "Hay valores vacíos o de texto en la serie. Indica un rango con categorías y cifras, como A1 a B4."
    if kind == "pie":
        if len(headers) != 2:
            return [], "El pastel requiere una sola serie. Di «barras» o «líneas» para comparar todas."
        if any(r[1] < 0 for r in rows) or not any(r[1] > 0 for r in rows):
            return [], "El pastel necesita valores positivos y sin negativos. Di «barras» para comparar esos datos."
    if kind == "auto":
        kind = "line" if normalize(str(headers[0])) in {"mes", "fecha", "dia", "ano", "semana"} else "bar"
    c, r = start
    end = c + len(headers) - 1
    data = f"{col(c)}{r}:{col(end)}{r+len(rows)}"
    if len(headers) * (len(rows)+1) > 1000:
        return [], "La gráfica admite hasta mil celdas. Indica un rango más pequeño."
    previous = sum(chart["sheet"] == sheet for chart in charts)
    anchor = f"{col(end+2)}{2+previous*20}" if end <= 700 else f"A{2+previous*20}"
    title = f"{' y '.join(str(t) for t in headers[1:])} por {str(headers[0]).lower()}"
    return [_operation("add_chart", sheet=sheet, type=kind, data=data, title=title[:120], anchor=anchor)], None


def _existing_chart(words, sheet, book, kind):
    cells = book.sheets[sheet]
    explicit = re.search(r"\b([a-z]{1,2}) ?(\d{1,3})\s*(?:a|hasta|:|al)\s*([a-z]{1,2}) ?(\d{1,3})\b", words)
    if explicit:
        left, top, right, bottom = explicit.groups()
        try:
            refs = cells_in(f"{left.upper()}{top}:{right.upper()}{bottom}")
        except FormulaError:
            return [], "Revisa las esquinas del rango, por ejemplo A1 a B4."
        if not int(top) or len(refs) < 2:
            return [], "Incluye la fila de encabezados y al menos una fila de datos."
        rows = [[cells.get(ref) for ref in row] for row in refs]
        start = column_index_from_string(left.upper()), int(top)
    else:
        width = 0
        while width < 702 and cells.get(col(width+1)+"1") not in (None, ""):
            width += 1
        rows = []
        for r in range(1, 1000):
            label = cells.get(f"A{r}")
            if not width or label in (None, "") or normalize(str(label)) in {"total", "totales", "total general", "promedio"}:
                break
            rows.append([cells.get(f"{col(i)}{r}") for i in range(1, width+1)])
        start = (1, 1)
    if len(rows) < 2 or len(rows[0]) < 2:
        return [], "No encontré una tabla con títulos y cifras. " + _EXAMPLE
    if not all(isinstance(h, str) and h.strip() for h in rows[0]):
        return [], "Incluye encabezados de texto en la primera fila de la gráfica."
    return _chart(sheet, kind, rows[0], rows[1:], start, book.charts)


def _new_table(book, headers, rows, topic, kind, total):
    if not rows and len(headers) >= 2:
        return [], f"Entendí {', '.join(headers)}. Dime los datos. Di «fila» al empezar cada registro."
    if not rows or len(rows[0]) < 2:
        return [], "Faltan datos para la tabla. " + _EXAMPLE
    width = len(headers) or len(rows[0])
    for n, row in enumerate(rows, 1):
        if len(row) != width:
            count = "un campo" if len(row) == 1 else f"{len(row)} campos"
            return [], f"La fila {n} tiene {count} y esperaba {width}. Repite la tabla con «fila» antes de cada registro."
    if width > 702 or len(rows) + 1 + total > 999:
        return [], "La tabla supera las 702 columnas o 999 filas. Divídela en partes."
    if not headers:
        labels = [normalize(str(r[0])) for r in rows]
        label = ("Mes" if all(v in _MONTHS for v in labels) else "Día" if all(v in _DAYS for v in labels)
                 else "Producto" if normalize(topic or "") in {"inventario", "precios"} else "Concepto")
        headers = [label, topic or "Monto"] if width == 2 else [label] + [f"Valor {i}" for i in range(1, width)]
    if len({normalize(h) for h in headers}) != width:
        return [], "Hay encabezados repetidos. Dime un nombre distinto para cada columna."
    sheet = book.active["sheet"]
    ops = []
    if book.sheets[sheet] or book.formulas.get(sheet) or any(ch["sheet"] == sheet for ch in book.charts):
        # Nunca sustituir celdas existentes al crear una tabla.
        base = topic or "Tabla"
        names = {s.casefold() for s in book.sheets}
        sheet = next(f"{base} {n}" for n in range(1, len(names)+2) if f"{base} {n}".casefold() not in names)
        ops.append(_operation("add_sheet", name=sheet))
    for i, row in enumerate([headers] + rows, 1):
        for j, value in enumerate(row, 1):
            ops.append(_operation("set_cell", sheet=sheet, cell=f"{col(j)}{i}", value=value))
    end = len(rows) + 1
    if total:
        numeric = [j for j in range(2, width+1) if all(type(row[j-1]) in _NUMBER for row in rows)]
        if not numeric:
            return [], "No encontré columnas numéricas para sumar. Revisa las cantidades."
        ops.append(_operation("set_cell", sheet=sheet, cell=f"A{end+1}", value="Total"))
        for j in numeric:
            letter = col(j)
            ops.append(_operation("set_formula", sheet=sheet, cell=f"{letter}{end+1}", formula=f"=SUM({letter}2:{letter}{end})"))
    if kind:
        chart, question = _chart(sheet, kind, headers, rows, (1, 1), book.charts)
        if question:
            return [], question
        ops.extend(chart)
    ops.append(_operation("go_to", sheet=sheet, cell="A1"))
    return ops, None


_CELL = r"\b[a-z]{1,2}[1-9]\d{0,2}\b"
_RELATION = (r"\b(?:es|sea|seria|son|igual a|calculad[oa] como|sale de)\b[^,;.]*?"
             r"\b(?:por|entre|mas|menos|multiplicad[oa]|dividid[oa]|porcentaje de|sumad[oa])\b")


def needs_model(transcript):
    """Una tabla que dice dónde va cada columna («spec en A1, cantidad en B1») o cómo se calcula una
    («el total es cantidad por costo») la entiende el modelo; las reglas la leerían como títulos literales."""
    words = normalize(transcript)
    if not re.search(r"\b(?:tabla|formato|plantilla|columnas?|encabezados?|titulos?|registro|control|lista|bom|mro)\b", words):
        return False
    return bool(re.search(_CELL, words) or re.search(_RELATION, words))


def plan_table(transcript, book, clarification=None):
    if book.word_source:
        return None
    raw = unicodedata.normalize("NFC", " ".join(transcript.split())).strip(" ¿¡!.")
    words = normalize(raw)
    if clarification and re.match(_START + r"(tabla\b|" + _GRAPH + r")", normalize(clarification)):
        if re.fullmatch(_KIND, words) and re.search(_GRAPH, normalize(clarification)):
            old = re.sub(r"\b(?:de )?(?:pastel|circular|torta|sectores)\b", "", clarification, flags=re.I)
            return plan_table(old + " " + words, book)
        if re.match(r"^(?:fila|renglon|datos)\b", words) and len(clarification) + len(raw) < 2000:
            return plan_table(clarification + " " + raw, book)
    start = re.match(_START + r"(tabla\b|" + _GRAPH + r")", words)
    if not start:
        return None
    table = start[1] == "tabla"
    raw = re.sub(r"[, ]*\bpor favor$", "", raw[start.end():], flags=re.I).strip(" ,:")
    raw = re.sub(r"\bpunto y coma\b", ";", raw, flags=re.I)
    raw = re.sub(r"\bcoma\b", ",", raw, flags=re.I)
    raw = re.sub(r"(?<!\d)\d{1,3}(?:,\d{3})+(?!\d)", lambda m: m[0].replace(",", ""), raw)
    words = normalize(raw)
    export = re.search(r"\b(?:y |luego )?exporta(?:la|lo)? (?:a |en |como )?(excel|word)$", words)
    if export:
        raw = raw[:export.start()].rstrip(" ,;.")
        words = normalize(raw)
    kind = None
    total = False
    if not table:
        kind = _chart_kind(words)
        rest = re.sub(r"^(?:me )?(?:" + _KIND + r")?[ ,:]*(?:de |con )?", "", words)
        if (re.search(r"\bhoja\b", rest) or not any(type(t) in _NUMBER for t in _tokens(rest))
                or re.search(r"\b[a-z]{1,2} ?\d+\s*(?:a|:|al|hasta)", rest)):
            selected = book.active["sheet"]
            requested = re.search(r"\b(?:en|de) (?:la )?hoja (.+)$", words)
            if requested:
                selected = next((name for name in book.sheets if normalize(name) == requested[1]), None)
                if not selected:
                    return [], "No encontré esa hoja. Di «qué hojas hay» y repite la orden con el nombre."
            ops, question = _existing_chart(words, selected, book, kind)
            if export and not question:
                ops.append(_operation("export", format="xlsx" if export[1] == "excel" else "docx"))
            return ops, question
        raw = raw[len(words)-len(rest):]
    else:
        chart = re.search(r"\b" + _ACTION + _GRAPH, words)
        if chart:
            suffix = words[chart.end():].strip()
            kind = _chart_kind(suffix)
            if chart.start() == 0:
                raw = re.sub(r"^(?:de )?(?:barras?|columnas?|l[ií]neas?|lineal|pastel|circular|torta|sectores)\b",
                             "", raw[chart.end():].strip(), flags=re.I)
            elif any(type(t) in _NUMBER for t in _tokens(suffix)):
                return None  # solicitud compleja: no descartar cifras después de «gráfica»
            else:
                total = bool(re.search(r"\b(?:totales|total|suma|sumala)\b", suffix))
                raw = raw[:chart.start()].rstrip(" ,;.")
    tail = re.search(r"\b" + _ACTION + r"(?:(?:suma|calcula|agrega|saca|dame) (?:el |los )?)?(?:total(?:es)?|suma|sumala|sumalo|suma todo|suma al final)(?: general| al final)?$", normalize(raw))
    if tail:
        total = True
        raw = raw[:tail.start()].rstrip(" ,;.")
    headers, rows, topic = _split_table(raw)
    if not headers and rows and len(rows[0]) == 2:
        group = re.search(r"\bpor (sucursal|producto|dia|mes)\b", normalize(raw))
        if group and topic:
            headers = ["Día" if group[1] == "dia" else _text(group[1]), topic]
    ops, question = _new_table(book, headers, rows, topic, kind, total)
    if export and not question:
        ops.append(_operation("export", format="xlsx" if export[1] == "excel" else "docx"))
    return ops, question
