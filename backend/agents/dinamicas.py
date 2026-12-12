"""Una dimensión y una medida, con la misma fuente para la vista, la voz y Excel."""

from dataclasses import dataclass
from math import fsum
from openpyxl.pivot import cache, record, table
from openpyxl.utils import get_column_letter as col
from openpyxl.utils.cell import coordinate_to_tuple

from .arquitecto import normalize
from .constructor import CommandError


OPERATIONS = {"sum": "Suma", "average": "Promedio", "count": "Conteo",
              "min": "Mínimo", "max": "Máximo"}
TOTALS = {"total", "totales", "total general", "subtotal"}


@dataclass(frozen=True)
class Pivot:
    source: str
    target: str
    group: int
    measure: int
    operation: str


def invalid(message):
    raise CommandError("INVALID_OPERATION", message)


def dataset(cells):
    """Registros contiguos desde A1. Excluir el total final, nunca sumar subtotales."""
    coords = [coordinate_to_tuple(ref) for ref, value in cells.items() if value not in ("", None)]
    height = max((r for r, _ in coords), default=0)
    width = max((c for _, c in coords), default=0)
    if not 1 <= width <= 50:
        invalid("Necesito una tabla de hasta 50 columnas con títulos en la primera fila.")
    headers = [cells.get(col(i)+"1") for i in range(1, width+1)]
    if any(not isinstance(h, str) or not normalize(h) or len(h) > 100 for h in headers) or (
            len({normalize(h) for h in headers}) != width):
        invalid("Revisa la primera fila. Cada columna necesita un título de texto distinto de hasta 100 caracteres.")
    if normalize(str(cells.get("A"+str(height)))) in TOTALS and height > 1:
        height -= 1
    if height * width > 20000:
        invalid("Selecciona una tabla de hasta veinte mil celdas.")
    rows = [[cells.get(col(i)+str(r)) for i in range(1, width+1)] for r in range(2, height+1)]
    if any(all(v in (None, "") for v in row) or normalize(str(row[0])) in TOTALS for row in rows):
        invalid("Hay filas vacías o subtotales intermedios. Usa una tabla continua con un solo total al final.")
    return headers, rows


def aggregate(values, op):
    if op == "count":
        return len(values)
    if op in ("min", "max"):
        return (min if op == "min" else max)(values)
    total = fsum(values)
    return total / len(values) if op == "average" else total


def summarize(spec, headers, rows):
    if not rows or max(spec.group, spec.measure) >= len(headers):
        invalid("La tabla dinámica necesita sus columnas originales y al menos un registro.")
    groups, labels, values = {}, {}, []
    for i, row in enumerate(rows, 2):
        key, value = row[spec.group], row[spec.measure]
        if key in (None, "") or (isinstance(key, str) and not key.strip()):
            invalid(f"Falta {headers[spec.group]} en la fila {i}. Completa ese dato para agrupar.")
        if spec.operation != "count" and type(value) not in (int, float):
            invalid(f"Necesito un número en {headers[spec.measure]}, fila {i}. Revisa el dato o pide contar registros.")
        if value in (None, ""):
            invalid(f"Completa {headers[spec.measure]} en la fila {i}.")
        token = key.casefold() if isinstance(key, str) else key
        groups.setdefault(token, []).append(value)
        labels.setdefault(token, key)
        values.append(value)
    if len(groups) > 997:
        invalid("Hay demasiados grupos. Prueba otra columna para agrupar.")
    cells = {"A1": headers[spec.group], "B1": f"{OPERATIONS[spec.operation]} de {headers[spec.measure]}"}
    for r, (token, items) in enumerate(groups.items(), 2):
        cells[f"A{r}"], cells[f"B{r}"] = labels[token], aggregate(items, spec.operation)
    end = len(groups) + 2
    cells[f"A{end}"], cells[f"B{end}"] = "Total general", aggregate(values, spec.operation)
    return cells


def refresh(book, new, notes):
    """Ejecutar solo sobre la copia de la revisión. Una edición inválida no se confirma."""
    if new:
        book.pivots.append(new)
    for spec in book.pivots:
        headers, rows = dataset(book.sheets[spec.source])
        cells = summarize(spec, headers, rows)
        old = book.sheets[spec.target]
        if old == cells and spec != new:
            continue
        end = len(cells)//2
        book.sheets[spec.target] = cells
        for chart in book.charts:
            if chart["sheet"] == spec.target and chart["data"] == f"A1:B{len(old)//2-1}":
                chart["data"] = f"A1:B{end-1}"
        action = "Generé la tabla" if spec == new else "Actualicé la tabla"
        total = _spoken_value(cells[f"B{end}"])
        metric = {"sum": "La suma total", "average": "El promedio general", "min": "El mínimo",
                  "max": "El máximo", "count": "El número de registros"}[spec.operation]
        subject = "" if spec.operation == "count" else f" de {headers[spec.measure]}"
        detail = ""
        if 2 <= end - 2 <= 3:
            detail = "".join(f" {cells[f'A{i}']}, {_spoken_value(cells[f'B{i}'])}." for i in range(2, end))
        notes.append(f"{action} {spec.target} con los datos de {spec.source}. "
                     f"Al agrupar por {cells['A1']}, encontré {end-2} {'grupo' if end == 3 else 'grupos'}.{detail} "
                     f"{metric}{subject} es {total}.")
        if spec == new:
            notes.append("Di «lee la tabla», «agrega fila» o «descarga Excel».")


def _spoken_value(number):
    rounded = round(number, 6)
    return int(rounded) if rounded == int(rounded) else rounded


def add_native_pivot(workbook, spec, number, sheets, caches):
    """Escribe definición, campos, caché y registros nativos OOXML en el XLSX."""
    headers, rows = dataset(sheets[spec.source])
    fields, axes = [], []
    records = [[] for _ in rows]
    for index, (header, values) in enumerate(zip(headers, zip(*rows))):
        unique, items = {}, []
        numbers = [v for v in values if type(v) in (int, float)]
        strings = any(isinstance(v, str) and v for v in values)
        blank = any(v in (None, "") for v in values)
        for line, value in zip(records, values):
            token = value.casefold() if isinstance(value, str) else value
            if token not in unique:
                unique[token] = len(items)
                items.append(cache.Missing() if value in ("", None) else
                             cache.Text(v=value) if isinstance(value, str) else cache.Number(v=value))
            line.append(record.Index(v=unique[token]))
        shared = cache.SharedItems(
            _fields=items, containsString=strings, containsNumber=bool(numbers), containsBlank=blank,
            containsMixedTypes=bool(numbers and strings), containsSemiMixedTypes=strings or blank,
            containsInteger=bool(numbers) and all(int(n) == n for n in numbers),
            minValue=min(numbers, default=None), maxValue=max(numbers, default=None),
        )
        fields.append(cache.CacheField(name=header, sharedItems=shared))
        axis = table.PivotField(showAll=False, dataField=index == spec.measure)
        if index == spec.group:
            axis.axis = "axisRow"
            axis.items = [table.FieldItem(x=i) for i in range(len(items))] + [table.FieldItem(t="default")]
            size = len(items)
        axes.append(axis)
    ref = f"A1:{col(len(headers))}{len(rows)+1}"
    source = cache.WorksheetSource(sheet=spec.source, ref=ref)
    definition = cache.CacheDefinition(id="rId1",
        cacheSource=cache.CacheSource(type="worksheet", worksheetSource=source),
        cacheFields=fields, recordCount=len(rows), saveData=True, refreshOnLoad=True,
        createdVersion=6, refreshedVersion=6, minRefreshableVersion=3,
    )
    definition.records = record.RecordList(r=[record.Record(_fields=items) for items in records])
    data = table.DataField(name=sheets[spec.target]["B1"], fld=spec.measure, subtotal=spec.operation)
    # Varias vistas del mismo origen comparten el identificador y la relación de caché.
    cache_id, definition = caches.setdefault(spec.source, (number, definition))
    pivot = table.TableDefinition(
        name=f"Dinamica{number}", cacheId=cache_id, tag="OficinaVoz_v1",
        dataCaption="Valores", grandTotalCaption="Total general",
        createdVersion=6, updatedVersion=6, minRefreshableVersion=3, compact=False, compactData=False,
        location=table.Location(ref=f"A1:B{size+2}", firstHeaderRow=1, firstDataRow=1, firstDataCol=1),
        pivotFields=axes, rowFields=[table.RowColField(x=spec.group)],
        rowItems=[table.RowColItem(x=[table.Index(v=i)]) for i in range(size)]
                 + [table.RowColItem(t="grand", x=[table.Index(v=0)])],
        colItems=[table.RowColItem(t="data", x=[table.Index(v=0)])], dataFields=[data],
        pivotTableStyleInfo=table.PivotTableStyle(name="PivotStyleMedium9", showRowHeaders=True,
                                                  showColHeaders=True, showRowStripes=True),
    )
    pivot.cache = definition
    workbook[spec.target].add_pivot(pivot)
