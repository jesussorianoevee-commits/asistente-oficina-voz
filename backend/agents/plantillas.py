"""Perfiles de trabajo y preguntas cortas. Los ejemplos requieren petición explícita."""

from dataclasses import dataclass, field
import re

from openpyxl.utils import get_column_letter as col

from .arquitecto import _number, _operation as op, normalize
from .constructor import CommandError
from .dinamicas import Pivot, dataset, summarize
from .tablas import _START, _chart_kind, _chart

# Área, términos habituales, columnas y registros ficticios para practicar por voz.
PROFILES = [
    ("MRO", r"mro|eme erre o|m r o|refacciones|repuestos|consumibles",
     "Refacción,Almacén,Existencia,Mínimo,Costo", [
         ["Filtro", "Norte", 12, 5, 400], ["Banda", "Sur", 3, 6, 300], ["Rodamiento", "Norte", 8, 4, 250]]),
    ("Mantenimiento", r"mantenimiento|orden(?:es)? de trabajo|paros|correctivo|preventivo",
     "Equipo,Tipo,Técnico,Horas,Costo", [
         ["Bomba", "Preventivo", "Ana", 2, 500], ["Motor", "Correctivo", "Luis", 4, 800],
         ["Bomba", "Correctivo", "Ana", 3, 600]]),
    ("Contabilidad", r"contabilidad|contable|polizas|libro diario",
     "Mes,Cuenta,Concepto,Debe,Haber", [
         ["Enero", "Bancos", "Cobro", 300, 0], ["Enero", "Clientes", "Cobro", 0, 300],
         ["Febrero", "Bancos", "Cobro", 450, 0], ["Febrero", "Clientes", "Cobro", 0, 450]]),
    ("Finanzas", r"finanzas|financier[ao]s?|flujo de (?:caja|efectivo)|presupuesto|gastos",
     "Mes,Categoría,Presupuesto,Importe", [
         ["Enero", "Renta", 900, 850], ["Enero", "Servicios", 300, 250], ["Febrero", "Renta", 900, 900]]),
    ("Leads", r"leads?|lids?|prospectos?",
     "Prospecto,Origen,Etapa,Responsable,Valor", [
         ["Sol", "Web", "Nuevo", "Ana", 300], ["Luna", "Feria", "Contacto", "Luis", 500],
         ["Mar", "Web", "Nuevo", "Ana", 700]]),
    ("CRM", r"crm|ce erre eme|c r m|clientes|oportunidades",
     "Cliente,Etapa,Vendedor,Importe", [
         ["Sol", "Ganada", "Ana", 300], ["Luna", "Propuesta", "Luis", 500], ["Mar", "Ganada", "Luis", 250]]),
    ("Inventario", r"inventarios?|almac[eé]n|stock|existencias",
     "Producto,Almacén,Existencia,Mínimo", [
         ["Papel", "Centro", 50, 15], ["Cinta", "Norte", 8, 10], ["Papel", "Norte", 20, 15]]),
    ("Compras", r"compras?|proveedores|abastecimiento|cotizaciones",
     "Proveedor,Producto,Cantidad,Importe", [
         ["Sol", "Papel", 5, 200], ["Mar", "Cinta", 3, 30], ["Sol", "Tinta", 2, 500]]),
    ("Ventas", r"ventas?|facturacion",
     "Mes,Sucursal,Vendedor,Ventas", [
         ["Enero", "Centro", "Ana", 300], ["Enero", "Sur", "Luis", 400], ["Febrero", "Sur", "Luis", 500]]),
    ("Cobranza", r"cobranza|cuentas por cobrar|facturas",
     "Cliente,Factura,Estado,Saldo", [
         ["Mar", "F01", "Pendiente", 250], ["Sol", "F02", "Pagada", 0], ["Mar", "F03", "Vencida", 400]]),
    ("Producción", r"produccion|manufactura|calidad",
     "Línea,Turno,Piezas,Defectos", [
         ["A", "Día", 120, 3], ["B", "Noche", 90, 2], ["A", "Noche", 100, 1]]),
    ("Proyectos", r"proyectos?|tareas|actividades",
     "Proyecto,Responsable,Estado,Horas", [
         ["Norte", "Ana", "Activo", 8], ["Sur", "Luis", "Listo", 2], ["Norte", "Luis", "Activo", 4]]),
    ("Personal", r"recursos humanos|personal|nomina|asistencia",
     "Empleado,Área,Horas,Importe", [
         ["Ana", "Ventas", 8, 500], ["Luis", "Taller", 6, 450], ["Rosa", "Taller", 8, 600]]),
]
AREA = ("¿Qué necesitas organizar? Di, por ejemplo, «MRO», «ventas» o «¿qué plantillas hay?». "
        "También puedes decir «columnas» y tus títulos separados por la palabra coma.")
CATALOG = re.compile(
    r"(?:por favor )?(?:(?:dime|muestrame|ensename|lee(?:me)?|lista(?:me)?|enumera(?:me)?|"
    r"quiero (?:ver|conocer|escuchar)|ver) )?(?:(?:que|cuales son|cuantas|que tipos de) )?"
    r"(?:(?:la |el )?(?:lista|catalogo|listado) de )?(?:todas )?(?:las |tus )?plantillas"
    r"(?: de excel)?(?: (?:hay|tienes|tienen|manejas|puedo usar|estan disponibles|disponibles))?"
    r"(?: disponibles)?(?: por favor)?"
)


def catalog_text(word=False):
    names = ". ".join(f"{i}, {p[0]}" for i, p in enumerate(PROFILES, 1))
    hint = ("Para usar una, guarda tu Word y abre una hoja en blanco." if word else
            "Elige por nombre o número. Por ejemplo, di «MRO» o «la uno».")
    return f"Tengo {len(PROFILES)} plantillas de Excel. {names}. {hint}"


def catalog_choice(words):
    """Después de oír la lista, un número o un nombre breve selecciona un perfil."""
    choice = re.sub(r"^(?:quiero |elijo |prefiero |usa |dame )?(?:la |el )?(?:plantilla |opcion )?"
                    r"(?:numero |de )?", "", words.removesuffix(" por favor"))
    ordinals = ("primera", "segunda", "tercera", "cuarta", "quinta", "sexta", "septima",
                "octava", "novena", "decima", "undecima", "duodecima", "decimotercera")
    number = ordinals.index(choice) + 1 if choice in ordinals else _number(choice)
    if type(number) is int:
        return PROFILES[number - 1][0] if 1 <= number <= len(PROFILES) else ""
    return next((name for name, aliases, *_ in PROFILES
                 if re.fullmatch(rf"(?:{aliases})(?: industrial)?", choice)), None)
AGGREGATES = {"sum": r"suma(?:r|me|tor[ií]a)?|total(?:es)?", "average": r"promedi[oa]r?|media",
              "count": r"cuenta(?:me)?|contar|conteo|cuantos?|numero de|recuento",
              "min": r"minimo|menor", "max": r"maximo|mayor"}
ROW = r"(?:fila|rengl[oó]n|registro)"
ADD = rf"^(?:agrega|agregar|anade|inserta|nueva|captura)(?: una?| otra?)? {ROW}s?\b"
EXAMPLE = r"\b(?:de ejemplo|con ejemplos?|ejemplos?|ficticios?|de prueba|demostracion)\b"


@dataclass
class Guide:
    dynamic: bool
    area: str = ""
    source: str = ""
    headers: list = field(default_factory=list)
    rows: list = field(default_factory=list)
    group: int | None = None
    measure: int | None = None
    operation: str = ""
    chart: str = ""
    example: bool = False
    stage: str = ""


@dataclass
class Answer:
    operations: list = field(default_factory=list)
    question: str = ""
    pivot: Pivot | None = None
    note: str = ""


def _fields(raw):
    return [part.strip(" .:") for part in re.split(r"\s*(?:,|\bcoma\b)\s*", raw, flags=re.I)]


def _records(text, headers):
    parts = re.split(rf"\s*(?:;|\b(?:nueva |siguiente )?{ROW}\b)\s*", text, flags=re.I)
    rows = []
    for part in parts:
        if not part.strip(" ,.:"):
            continue
        fields = _fields(part.strip(" ,.:"))
        if len(fields) != len(headers) or not all(fields):
            return []
        row = []
        for value in fields:
            amount = _number(normalize(value).removesuffix(" pesos").lstrip("$"))
            row.append(amount if amount is not None and not re.match(r"^0\d", value) else value)
        rows.append(row)
    return rows


def _available(book, base, extra=""):
    taken = {s.casefold() for s in [*book.sheets, extra]}
    return next(s for s in [base]+[f"{base} {i}" for i in range(2, 24)] if s.casefold() not in taken)


def _write(sheet, rows, start=1):
    return [op("set_cell", sheet=sheet, cell=f"{col(j)}{i}", value=value)
            for i, row in enumerate(rows, start) for j, value in enumerate(row, 1)]


def _append(book, raw, source):
    headers, rows = dataset(book.sheets[source])
    line = len(rows)+2
    if f"A{line}" in book.sheets[source]:
        raise CommandError("INVALID_OPERATION", "La hoja termina en un total. Inserta los datos antes del total en Excel.")
    new = _records(re.sub(ADD, "", raw, flags=re.I).strip(" ,:"), headers)
    if not new:
        return Answer(question=f"Di «agrega fila» y los {len(headers)} valores separados por la palabra coma. "
                               + ", ".join(headers) + ".")
    return Answer(_write(source, new, line) + [op("go_to", sheet=source, cell=f"A{line}")],
                  note=f"Agregué {len(new)} {'registro' if len(new) == 1 else 'registros'} en {source}.")


def _matches(text, headers):
    found = []
    for i, title in enumerate(headers):
        key = normalize(title)
        match = re.search(r"(?<!\w)" + re.escape(key) + r"(?:s|es)?(?!\w)", text)
        if match:
            found.append((match.start(), -len(key), i))
    return [i for _, _, i in sorted(found)]


def _options(g, words):
    if re.search(r"\bgrafic[ao]\b", words) or g.stage == "chart":
        g.chart = _chart_kind(words)
    if re.search(r"\bsin grafica\b", words):
        g.chart = ""
    if not g.headers:
        return
    group = re.search(r"\b(?:por|segun|agrupa(?:do)? en|filas? de)\s+(.+)", words)
    if group or g.stage == "group":
        matches = _matches(group[1] if group else words, g.headers)
        if matches:
            g.group = matches[0]
    # «por cuenta» identifica la dimensión contable. Solo «cuenta registros» es un conteo.
    action = re.sub(r"\bpor (?:la )?cuenta\b", "", words)
    if normalize(words) == "cuenta" and "cuenta" in map(normalize, g.headers):
        action = ""
    operation = next((key for key, pattern in AGGREGATES.items() if re.search(rf"\b(?:{pattern})\b", action)), "")
    if operation:
        g.operation = operation
    if operation or g.stage == "measure" or group:
        measures = [i for i in _matches(words, g.headers) if i != g.group]
        if len(measures) == 1:
            g.measure = measures[0]
    if g.operation == "count":
        g.measure = g.group


def _numeric_columns(g):
    sample = g.rows or next((p[3] for p in PROFILES if p[0] == g.area), [])
    return [i for i in range(len(g.headers)) if i != g.group and
            (not sample or all(type(r[i]) in (int, float) for r in sample))]


def guide_table(book, transcript, pending):
    """Devuelve el plan y, solo cuando falten datos, el contexto del próximo turno."""
    raw = " ".join(transcript.split()).strip(" .!?¿¡")
    words = normalize(raw)
    active = book.active["sheet"]
    source = next((p.source for p in book.pivots if p.target == active), active)
    if re.match(ADD, words) and book.sheets[source] and not pending:
        return _append(book, raw, source), None
    start = re.match(_START + r"(tabla dinamica|tabla pivote|pivot table|dinamica|plantilla|formato|tabla|excel)\b", words)
    subject = re.split(r"\b(?:por|segun|con grafica|de la hoja|fila)\b", words.removeprefix("por favor"), maxsplit=1)[0]
    profile = next((p for p in PROFILES if re.search(rf"\b(?:{p[1]})\b", subject)), None)
    if pending is None and not start and profile and re.fullmatch(_START + rf"(?:{profile[1]})(?: industrial)?", words):
        return guide_table(book, "Plantilla de " + profile[0], None)
    if pending is None or start and start[1] in ("tabla dinamica", "plantilla"):
        if not start:
            return None, None
        dynamic = start[1] in ("tabla dinamica", "tabla pivote", "pivot table", "dinamica")
        if not dynamic and start[1] != "plantilla":
            # «Tabla de MRO con número de parte, descripción y costo»: la persona ya dio sus columnas.
            if not profile or re.search(r"\b(?:fila|datos|columnas|encabezados|con)\b|\d", words):
                return None, None
            if start[1] == "tabla" and profile[0] in ("Ventas", "Finanzas", "Inventario") and not re.fullmatch(
                    rf"(?:de |para )?(?:{profile[1]})", words[start.end():].strip()):
                return None, None
        g = Guide(dynamic)
        requested = re.search(r"\bde (?:la )?hoja (.+)$", words)
        if dynamic and requested:
            source = next((s for s in book.sheets if normalize(s) == requested[1]), None)
            if not source:
                raise CommandError("UNKNOWN_SHEET", "No encontré la hoja. Di «qué hojas hay» y prueba de nuevo.")
            source = next((p.source for p in book.pivots if p.target == source), source)
            words = words[:requested.start()].strip()
    else:
        g = pending

    def ask(stage, message):
        g.stage = stage
        return Answer(question=message), g

    if not re.search(rf"\b{ROW}\b|\b(?:sin|no quiero) (?:datos de )?ejemplo", words):
        g.example |= bool(re.search(EXAMPLE, words))
    if not g.headers:
        # Una petición explícita de otra área no debe terminar agrupando los datos de la demo.
        different_area = (profile and re.search(r"\b(?:dinamica|pivote) (?:para |de )", words)
                          and not re.search(rf"\b(?:{profile[1]})\b", normalize(source))
                          and not any(normalize(str(value)) in map(normalize, profile[2].split(","))
                                      for ref, value in book.sheets[source].items() if re.fullmatch(r"[A-Z]+1", ref)))
        if (g.dynamic and book.sheets[source] and not g.example and not different_area
                and not re.search(r"\b(?:nueva|desde cero)\b", words)):
            g.source = source
            g.headers, g.rows = dataset(book.sheets[source])
            if not g.rows:
                raise CommandError("INVALID_OPERATION", "La hoja solo tiene títulos. Di «agrega fila» y los valores, y pide la tabla dinámica otra vez.")
        elif profile:
            g.area, g.headers = profile[0], profile[2].split(",")
    custom = re.search(r"\b(?:columnas|encabezados|titulos)\b[ :]*", words)
    if custom and not g.source:
        titles = _fields(raw[custom.end():])
        if not 2 <= len(titles) <= 20 or not all(titles) or len(set(map(normalize, titles))) != len(titles):
            return ask("area", "Di de dos a veinte títulos diferentes. Por ejemplo «columnas equipo coma costo».")
        g.headers, g.area, g.example, g.rows = titles, "Datos", False, []
        g.group = g.measure = None
    if not g.headers:
        return ask("area", AREA)
    if g.example and not g.source and g.area != "Datos":
        g.rows = next(p[3] for p in PROFILES if p[0] == g.area)
    headings = ", ".join(g.headers)
    empty = bool(re.search(r"\b(?:vacia|en blanco|solo (?:la )?plantilla|sin datos|solo encabezados)\b", words))
    row_marker = re.search(rf"\b{ROW}\b", words, re.I)
    if not g.source and (row_marker or (not custom and g.stage == "rows" and ("," in raw or " coma " in words))):
        new = _records(raw[row_marker.end():] if row_marker else raw, g.headers)
        if not new:
            return ask("rows", f"Repite los registros. Cada fila necesita {len(g.headers)} valores. "
                               f"Di «fila» y separa con la palabra coma. El orden es {headings}.")
        g.rows, g.example = new, False
    _options(g, words[:row_marker.start()] if row_marker else words)
    if g.dynamic and not empty:
        if g.group is None:
            return ask("group", f"Para organizar los datos de {g.source or g.area}, tengo estas columnas. "
                                f"{headings}. ¿Cómo quieres agruparlos? Por ejemplo, «por {g.headers[0]}».")
        columns = _numeric_columns(g)
        if g.stage == "suggest_sum" and words in ("si", "si por favor", "claro", "adelante", "correcto"):
            g.operation, g.measure = "sum", columns[0]
        if len(columns) == 1 and g.operation and g.measure is None:
            # «Suma» basta con una sola cifra posible. No sustituir un nombre desconocido.
            if re.fullmatch(rf"(?:(?:la|el) )?(?:{AGGREGATES[g.operation]})(?: por favor)?", words):
                g.measure = columns[0]
        if not g.operation or g.measure is None:
            numeric = [g.headers[i] for i in columns]
            if len(numeric) == 1 and not g.operation and g.measure in (None, columns[0]):
                return ask("suggest_sum", f"¿Quieres que sume {numeric[0]} por {g.headers[g.group]}? "
                           "Di «sí» o pide otro cálculo, como «promedio» o «cuenta registros».")
            if numeric:
                fields = ", ".join(numeric[:-1]) + " o " + numeric[-1] if len(numeric) > 1 else numeric[0]
                return ask("measure", f"De acuerdo, por {g.headers[g.group]}. ¿Qué quieres calcular? "
                           f"Puedo contar registros o calcular la suma, el promedio, el mínimo o el máximo de {fields}. "
                           f"Por ejemplo, «suma {numeric[0]}».")
            return ask("measure", f"Voy a agrupar por {g.headers[g.group]}. ¿Quieres saber cuántos hay en cada grupo? "
                       "Dime «cuenta registros».")
        if not g.rows:
            return ask("rows", f"Ahora dime los datos. Empieza con «fila» y sigue este orden. {headings}. "
                               "Separa los valores diciendo «coma». Si prefieres practicar, di «ejemplo», "
                               "o pide «solo plantilla» para dejarla vacía.")
    elif not g.rows and not empty and not (g.stage == "confirm" and words in ("si", "acepto", "correcto", "confirmar", "asi esta bien")):
        return ask("confirm", f"Para {g.area} propongo {headings}. ¿Te sirven? Di «sí» para crearla vacía, "
                              "«ejemplo» para usar datos ficticios o «columnas» y tus títulos separados por coma.")

    ops = []
    source = g.source or _available(book, g.area)
    if not g.source:
        ops = [op("add_sheet", name=source)] + _write(source, [g.headers, *g.rows])
        ops.append(op("go_to", sheet=source, cell="A1"))
    note = "Usé datos ficticios de ejemplo." if g.example else ""
    if not g.dynamic or empty:
        details = "" if g.rows else f"Columnas de {source}. {headings}. "
        return Answer(ops, note=(note + " " + details + "Di «agrega fila» y separa los valores con la palabra coma.").strip()), None
    target = _available(book, "Dinámica", source)
    spec = Pivot(source, target, g.group, g.measure, g.operation)
    try:
        cells = summarize(spec, g.headers, g.rows)
    except CommandError as exc:
        if not g.source and not g.example:
            g.rows = []
            return ask("rows", f"{exc} Repite las filas en este orden. {headings}.")
        g.measure, g.operation = None, ""
        return ask("measure", f"{exc} ¿Qué calculo? Di «cuenta registros» o elige una columna numérica.")
    ops.append(op("add_sheet", name=target))
    if g.chart:
        # El constructor valida la gráfica contra las celdas antes de registrar la dinámica.
        rows = [[cells[f"A{i}"], cells[f"B{i}"]] for i in range(1, len(cells)//2)]
        chart, question = _chart(target, g.chart, rows[0], rows[1:], (1, 1), book.charts)
        if question:
            return ask("chart", question + " Puedes decir «sin gráfica».")
        ops.extend(_write(target, rows) + chart)
    ops.append(op("go_to", sheet=target, cell="A1"))
    return Answer(ops, pivot=spec, note=note), None
