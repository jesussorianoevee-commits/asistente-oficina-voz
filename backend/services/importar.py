"""Importa un .xlsx subido al libro interno de la sesión (valores, fórmulas, pestañas)."""

from datetime import date, datetime, time
from io import BytesIO
from math import isfinite

from openpyxl import load_workbook
from openpyxl.utils import get_column_letter

from ..agents.constructor import Workbook
from ..agents.formulas import allowed, normalize, recalc

MAX_BYTES = 2 * 1024 * 1024
MAX_SHEETS, MAX_ROWS, MAX_COLS, MAX_CELLS = 10, 999, 702, 20000  # A1:ZZ999 es el límite del contrato


class UploadError(Exception):
    pass


def _value(v):
    if isinstance(v, bool):
        return "Sí" if v else "No"
    if isinstance(v, (int, float)):
        return v if isfinite(v) and abs(v) <= 10**12 else None
    if isinstance(v, (datetime, date, time)):
        return v.isoformat(sep=" ") if isinstance(v, datetime) else v.isoformat()
    return v[:2000] if isinstance(v, str) and v else None


def import_xlsx(filename, data):
    """Devuelve (Workbook, resumen). Lanza UploadError con mensaje en español. Un .docx se abre para leerlo."""
    if not isinstance(filename, str) or not filename.lower().endswith((".xlsx", ".docx")):
        raise UploadError("Solo puedo abrir archivos de Excel (.xlsx) o de Word (.docx).")
    if not data:
        raise UploadError("El archivo está vacío.")
    if len(data) > MAX_BYTES:
        raise UploadError("El archivo es demasiado grande. El máximo es 2 megabytes.")
    if filename.lower().endswith(".docx"):
        return import_docx(filename, data)
    try:
        formulas_wb = load_workbook(BytesIO(data))
        values_wb = load_workbook(BytesIO(data), data_only=True)
    except Exception:  # openpyxl lanza muchos tipos distintos con archivos dañados
        raise UploadError("No pude abrir el archivo. Parece dañado o no es un Excel válido.")
    sheets, formulas, skipped, total = {}, {}, 0, 0
    for ws in formulas_wb.worksheets[:MAX_SHEETS]:
        cached = values_wb[ws.title]
        cells, found = {}, {}
        for row in ws.iter_rows():
            for cell in row:
                if cell.value is None:
                    continue
                if cell.row > MAX_ROWS or cell.column > MAX_COLS or total >= MAX_CELLS:
                    skipped += 1
                    continue
                ref = f"{get_column_letter(cell.column)}{cell.row}"
                if isinstance(cell.value, str) and cell.value.startswith("="):
                    formula = normalize(cell.value)
                    if allowed(formula):
                        found[ref] = formula
                    value = _value(cached[ref].value)  # si la fórmula no se soporta se queda su último valor
                    if value is not None:
                        cells[ref] = value
                else:
                    value = _value(cell.value)
                    if value is None:
                        continue
                    cells[ref] = value
                total += 1
        sheets[ws.title[:31]] = cells
        if found:
            formulas[ws.title[:31]] = found
    if not sheets:
        raise UploadError("El archivo no tiene hojas.")
    first = next(iter(sheets))
    book = Workbook(sheets, {"sheet": first, "cell": "A1"}, formulas=formulas)
    recalc(book)
    names = list(sheets)
    rows = {n: max((int("".join(c for c in k if c.isdigit())) for k in s), default=0) for n, s in sheets.items()}
    cols = {n: max((sum((ord(ch) - 64) * 26 ** i for i, ch in enumerate(reversed("".join(c for c in k if c.isalpha())))) for k in s), default=0)
            for n, s in sheets.items()}
    headers = [str(sheets[first][f"{get_column_letter(i)}1"]) for i in range(1, cols[first] + 1)
               if f"{get_column_letter(i)}1" in sheets[first]]
    speech = f"Abrí {filename}. Tiene {len(names)} {'hoja' if len(names) == 1 else 'hojas'}: {', '.join(names)}. "
    speech += f"La hoja {first} tiene {rows[first]} filas y {cols[first]} columnas"
    speech += f", con los encabezados {', '.join(headers)}." if headers else "."
    if skipped:
        speech += f" Dejé fuera {skipped} celdas por exceder los límites."
    speech += " Ya puedes pedir que te lo lea o editarlo por voz."
    return book, {"filename": filename, "sheets": names, "rows": rows[first], "columns": cols[first],
                  "headers": headers, "skipped": skipped, "speech": speech}


def import_docx(filename, data):
    """Word solo para leerlo en voz alta: párrafo N en la fila N de la hoja Documento,
    y cada tabla en su propia hoja. Editar el Word por voz es otro flujo (no entra)."""
    from docx import Document

    try:
        doc = Document(BytesIO(data))
    except Exception:  # python-docx lanza varios tipos con archivos dañados
        raise UploadError("No pude abrir el archivo. Parece dañado o no es un Word válido.")
    paragraphs = [p.text.strip()[:2000] for p in doc.paragraphs if p.text.strip()]
    paragraphs = paragraphs[:MAX_ROWS]
    sheets = {"Documento": {f"A{i}": t for i, t in enumerate(paragraphs, 1)}}
    for n, table in enumerate(doc.tables[:MAX_SHEETS - 1], 1):
        cells = {}
        for r, row in enumerate(table.rows[:MAX_ROWS], 1):
            for c, cell in enumerate(row.cells[:MAX_COLS], 1):
                text = cell.text.strip()[:2000]
                if text:
                    cells[f"{get_column_letter(c)}{r}"] = _number(text)
        sheets[f"Tabla {n}"] = cells
    book = Workbook(sheets, {"sheet": "Documento", "cell": "A1"})
    tables = len(sheets) - 1
    speech = f"Abrí {filename}. Tiene {len(paragraphs)} {'párrafo' if len(paragraphs) == 1 else 'párrafos'}"
    speech += f" y {tables} {'tabla' if tables == 1 else 'tablas'}." if tables else "."
    if paragraphs:
        speech += f" Empieza así: {paragraphs[0][:300]}. Di «Léeme la fila 2» para el segundo párrafo, o «Léeme la tabla» para todo."
    return book, {"filename": filename, "sheets": list(sheets), "rows": len(paragraphs), "columns": 1,
                  "headers": [], "skipped": 0, "speech": speech}


def _number(text):
    """Las cifras de una tabla de Word llegan como texto: «1,250.50» -> 1250.5 para poder sumarlas."""
    try:
        value = float(text.replace(",", "").replace("$", "").strip())
    except ValueError:
        return text
    return int(value) if value.is_integer() else value
