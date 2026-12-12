"""Convierte archivos de Excel y Word al libro de trabajo de la sesión."""

from datetime import date, datetime, time
from io import BytesIO
from math import isfinite
from pathlib import Path
import re
from zipfile import BadZipFile, ZipFile

from openpyxl import load_workbook
from openpyxl.utils import get_column_letter

from ..agents.constructor import CommandError, Workbook
from ..agents.dinamicas import OPERATIONS, Pivot, dataset, summarize
from ..agents.formulas import allowed, normalize, recalc
from ..agents.word import table_cells, table_value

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
    """Devuelve (Workbook, resumen). Lanza UploadError con mensaje en español."""
    if not isinstance(filename, str):
        raise UploadError("Solo puedo abrir archivos de Excel (.xlsx) o de Word (.docx).")
    filename = re.sub(r"[\x00-\x1f\x7f]", "", Path(filename.replace("\\", "/")).name)[:120]
    if not filename.lower().endswith((".xlsx", ".docx")) or len(filename) <= 5:
        raise UploadError("Solo puedo abrir archivos de Excel (.xlsx) o de Word (.docx).")
    if not data:
        raise UploadError("El archivo está vacío.")
    if len(data) > MAX_BYTES:
        raise UploadError("El archivo es demasiado grande. El máximo es 2 megabytes.")
    try:
        with ZipFile(BytesIO(data)) as archive:
            entries = archive.infolist()
            if len(entries) > 1500 or sum(item.file_size for item in entries) > 32 * 1024 * 1024:
                raise UploadError("El documento descomprimido es demasiado grande. Divide el archivo.")
            if any(item.filename.lower().endswith("vbaproject.bin") for item in entries):
                raise UploadError("Guarda una copia del documento sin macros para abrirla.")
            uncompressed = 0
            for item in entries:
                with archive.open(item) as stream:
                    chunk = stream.read(32 * 1024 * 1024 - uncompressed + 1)
                uncompressed += len(chunk)
                if uncompressed > 32 * 1024 * 1024:
                    raise UploadError("El documento descomprimido es demasiado grande. Divide el archivo.")
                if item.filename.lower().endswith((".xml", ".rels")):
                    lowered = chunk.lower()
                    if b"<!doctype" in lowered or b"<!entity" in lowered:
                        raise UploadError("El documento contiene definiciones XML no permitidas.")
    except BadZipFile:
        raise UploadError("El archivo está dañado. Intenta abrir otra copia.") from None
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
        ordered = sorted(ws._cells.values(), key=lambda c: (c.row, c.column))
        for cell in ordered:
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
    restored, static = _restore_pivots(formulas_wb, book)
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
    if restored:
        speech += " Tablas dinámicas vinculadas. " + ", ".join(restored) + "."
    if static:
        speech += " Algunas tablas dinámicas se importaron solo como valores."
    speech += " Ya puedes pedir que te lo lea o editarlo por voz."
    return book, {"filename": filename, "sheets": names, "rows": rows[first], "columns": cols[first],
                  "headers": headers, "skipped": skipped, "speech": speech}


def _restore_pivots(workbook, book):
    """Vincular únicamente vistas simples de esta app que coinciden con su origen."""
    restored, static = [], False
    for ws in workbook.worksheets[:MAX_SHEETS]:
        for table in ws._pivots:
            try:
                source = table.cache.cacheSource.worksheetSource.sheet
                if (table.tag != "OficinaVoz_v1" or source not in book.sheets or ws.title == source
                        or len(ws._pivots) != 1 or len(table.rowFields) != 1 or len(table.dataFields) != 1
                        or table.colFields or table.pageFields or ws.title in book.formulas
                        or workbook[source]._pivots):
                    static = True
                    continue
                field = table.dataFields[0]
                spec = Pivot(source, ws.title, table.rowFields[0].x, field.fld, field.subtotal)
                if (field.subtotal not in OPERATIONS or min(spec.group, spec.measure) < 0
                        or summarize(spec, *dataset(book.sheets[source])) != book.sheets[ws.title]):
                    static = True
                    continue
                book.pivots.append(spec)
                restored.append(ws.title)
            except (CommandError, AttributeError, IndexError, KeyError, TypeError, ValueError):
                static = True
    return restored, static


def import_docx(filename, data):
    """Conserva el original para aplicar solo los cambios aprobados al exportar."""
    from docx import Document

    try:
        doc = Document(BytesIO(data))
        paragraphs = [p.text.strip() for p in doc.paragraphs if p.text.strip()]
        if len(paragraphs) > MAX_ROWS or len(doc.tables) >= MAX_SHEETS:
            raise UploadError("Este Word supera los 999 párrafos o las 9 tablas. Divide el documento.")
        sheets = {"Documento": {f"A{i}": text for i, text in enumerate(paragraphs, 1)}}
        total = len(paragraphs)
        for n, table in enumerate(doc.tables, 1):
            if len(table.rows) > MAX_ROWS or len(table.columns) > MAX_COLS:
                raise UploadError(f"La tabla {n} tiene más de 999 filas o 702 columnas.")
            cells = {}
            for ref, cell in table_cells(table):
                total += 1
                if total > MAX_CELLS:
                    raise UploadError("El documento supera las veinte mil celdas y párrafos.")
                if cell.text.strip():
                    cells[ref] = table_value(cell.text)
            sheets[f"Tabla {n}"] = cells
    except UploadError:
        raise
    except Exception:  # python-docx lanza varios tipos con archivos dañados
        raise UploadError("No pude abrir el archivo. Parece dañado o no es un Word válido.") from None
    book = Workbook(sheets, {"sheet": "Documento", "cell": "A1"}, word_source=data)
    tables = len(sheets) - 1
    speech = f"Abrí {filename}. Tiene {len(paragraphs)} {'párrafo' if len(paragraphs) == 1 else 'párrafos'}"
    speech += f" y {tables} {'tabla' if tables == 1 else 'tablas'}." if tables else "."
    if paragraphs:
        speech += f" Empieza así: {paragraphs[0][:180]}. Di «Lee el párrafo uno» o «Cambia el párrafo uno por», seguido del texto."
    else:
        speech += " Di «Agrega un párrafo» seguido del texto."
    if tables:
        speech += " Para consultar una tabla di «Lee la celda A1 de la tabla uno»."
    speech += " Para guardar la copia di «Exporta Word»."
    return book, {"filename": filename, "sheets": list(sheets), "rows": len(paragraphs), "columns": 1,
                  "headers": [], "skipped": 0, "speech": speech}
