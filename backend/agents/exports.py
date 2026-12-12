"""Create editable Office files from a single calculated workbook revision."""

import math
import re
from io import BytesIO
from xml.etree import ElementTree
from zipfile import ZipFile

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor
from openpyxl import Workbook
from openpyxl.chart import BarChart, LineChart, PieChart, Reference
from openpyxl.chart.label import DataLabelList
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils.cell import coordinate_from_string, get_column_letter

from .word import save_word_copy
from .dinamicas import add_native_pivot


XML_NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
ElementTree.register_namespace("", "http://schemas.openxmlformats.org/spreadsheetml/2006/main")
ElementTree.register_namespace("r", "http://schemas.openxmlformats.org/officeDocument/2006/relationships")


def _add_charts(book, charts, workbook):
    for spec in charts:
        sheet = book[spec["sheet"]]
        (c1, r1), (c2, r2) = (coordinate_from_string(ref) for ref in spec["data"].split(":"))
        c1, c2 = (_column_index(c) for c in (c1, c2))
        chart = {"bar": BarChart, "line": LineChart, "pie": PieChart}[spec["type"]]()
        if spec["title"]:
            chart.title = spec["title"]
        # Sin renglón de encabezados (primer renglón ya trae números): todo el rango son datos.
        values = workbook[spec["sheet"]]  # valores calculados: en la hoja ya hay fórmulas
        header = not any(type(values.get(f"{get_column_letter(c)}{r1}")) in (int, float) for c in range(c1 + 1, c2 + 1))
        first = r1 + 1 if header else r1
        chart.add_data(Reference(sheet, min_col=c1 + 1, max_col=c2, min_row=r1 if header else first, max_row=r2),
                       titles_from_data=header)
        chart.set_categories(Reference(sheet, min_col=c1, max_col=c1, min_row=first, max_row=r2))
        if spec["type"] == "pie":
            chart.dataLabels = DataLabelList()
            chart.dataLabels.showCatName = chart.dataLabels.showPercent = True
            chart.dataLabels.showVal = chart.dataLabels.showSerName = chart.dataLabels.showLegendKey = False
        else:
            chart.legend = None if c2 - c1 == 1 else chart.legend  # una sola serie: la leyenda sobra
            if not any(type(values.get(f"{get_column_letter(c)}{r}")) in (int, float)
                       and values[f"{get_column_letter(c)}{r}"] < 0
                       for c in range(c1 + 1, c2 + 1) for r in range(first, r2+1)):
                chart.y_axis.scaling.min = 0
        chart.width, chart.height = 16, 9
        sheet.add_chart(chart, spec["anchor"])


def _column_index(letters):
    n = 0
    for c in letters:
        n = n * 26 + ord(c) - 64
    return n


NUMBER_FORMATS = {"currency": '"$"#,##0.00', "percent": "0.0%", "number": "#,##0.00"}
_XLFN = re.compile(r"(?<![A-Z.])(IFS|MAXIFS|MINIFS|XLOOKUP|CONCAT)\(")


def _apply_formats(book, formats):
    for entry in formats:
        for row in book[entry["sheet"]][entry["range"]] if ":" in entry["range"] else [[book[entry["sheet"]][entry["range"]]]]:
            for cell in row:
                if entry["format"] == "bold":
                    cell.font = Font(name=cell.font.name, size=cell.font.sz, bold=True, color=cell.font.color)
                else:
                    cell.number_format = NUMBER_FORMATS[entry["format"]]


def _save_excel(workbook, revision, output, formulas, summary_sheet, charts=(), formats=(), pivots=()):
    book = Workbook()
    book.remove(book.active)
    book.properties.title = "Ventas frente a presupuesto" if summary_sheet else "Libro por voz"
    book.properties.description = f"Revisión {revision}"
    book.properties.revision = str(revision)
    caches = {}

    for index, (name, values) in enumerate(workbook.items(), start=1):
        sheet = book.create_sheet(name)
        bold_header = Font(name="Arial", bold=True, color="FFFFFF", size=10)
        header_fill = PatternFill("solid", fgColor="245449")
        widths = {}
        # El renglón 1 es encabezado solo si no trae números (una tabla dictada sin títulos empieza con datos).
        header = not any(type(v) in (int, float) for ref, v in values.items() if coordinate_from_string(ref)[1] == 1)
        for reference, value in values.items():
            cell = sheet[reference]
            cell.value = value
            if isinstance(value, str):
                cell.data_type = "s"

            cell.font = bold_header if cell.row == 1 and header else Font(name="Arial", size=10)
            if cell.row == 1 and header:
                cell.fill = header_fill
            cell.alignment = Alignment(vertical="center", wrap_text=True)
            if isinstance(value, int) and not isinstance(value, bool):
                cell.number_format = "#,##0"
            elif isinstance(value, float):
                cell.number_format = "#,##0.00"
            widths[cell.column] = max(widths.get(cell.column, 12), len(str(value)) + 3)

        for column, width in widths.items():
            sheet.column_dimensions[get_column_letter(column)].width = min(width, 36)
        sheet.row_dimensions[1].height = 27
        sheet.freeze_panes = "A2"
        sheet.sheet_view.showGridLines = False

        calculated = formulas.get(name, {})
        for reference, formula in calculated.items():
            sheet[reference] = _XLFN.sub(r"_xlfn.\1(", formula)  # funciones nuevas: Excel las pide con prefijo
            row = sheet[sheet[reference].row]
            # Solo la fila de totales va en negritas: una columna de IVA por renglón no.
            if name != summary_sheet and any(str(cell.value).strip().lower().startswith("total") for cell in row):
                for cell in row:
                    if cell.value is not None and (cell.row > 1 or not header):
                        cell.font = Font(name="Arial", size=10, bold=True)
        if calculated:
            path = f"xl/worksheets/sheet{index}.xml"
            caches[path] = {reference: values.get(reference) for reference in calculated}

    _apply_formats(book, formats)
    _add_charts(book, charts, workbook)
    if summary_sheet in book.sheetnames:
        book.active = book[summary_sheet]
    pivot_caches = {}
    for number, spec in enumerate(pivots, 1):
        add_native_pivot(book, spec, number, workbook, pivot_caches)
        book.active = book[spec.target]
    if not caches:
        book.save(output)
        return

    # openpyxl emits the formulas with empty caches. Store the same calculated
    # values as the Word report so Excel preview and other readers can show them.
    uncached = BytesIO()
    book.save(uncached)
    with ZipFile(uncached) as source, ZipFile(output, "w") as destination:
        for member in source.infolist():
            contents = source.read(member)
            if member.filename in caches:
                contents = _cache_formula_values(contents, caches[member.filename])
            destination.writestr(member, contents)


def _cache_formula_values(contents, cached_values):
    tree = ElementTree.fromstring(contents)
    for cell in tree.iter(f"{XML_NS}c"):
        reference = cell.attrib["r"]
        if reference not in cached_values:
            continue
        value = cached_values[reference]
        entry = cell.find(f"{XML_NS}v")
        if entry is None:
            entry = ElementTree.SubElement(cell, f"{XML_NS}v")
        if isinstance(value, bool):
            cell.set("t", "b")
            entry.text = str(int(value))
        elif isinstance(value, (int, float)) and math.isfinite(value):
            cell.set("t", "n")
            entry.text = str(value)
        elif isinstance(value, str):
            cell.set("t", "str")
            entry.text = value
    return ElementTree.tostring(tree, encoding="utf-8", xml_declaration=True)


def _report_text(value, deviation):
    if value is None:
        return ""
    if deviation and type(value) in (int, float) and value > 0:
        return f"+{value}"
    return str(value)


def _save_sheets_word(report, workbook, charts):
    """Libro sin análisis de ventas: una tabla por hoja con sus valores calculados."""
    for name, values in workbook.items():
        report.add_heading(name, level=1)
        if not values:
            report.add_paragraph("Hoja vacía.")
            continue
        refs = [coordinate_from_string(ref) for ref in values]
        columns = range(1, max(_column_index(c) for c, _ in refs) + 1)
        rows = range(1, max(r for _, r in refs) + 1)
        table = report.add_table(rows=0, cols=len(columns))
        table.style = "Light Shading Accent 1"
        for row in rows:
            cells = table.add_row().cells
            for index, column in enumerate(columns):
                value = values.get(f"{get_column_letter(column)}{row}")
                cells[index].text = "" if value is None else str(value)
        for spec in (c for c in charts if c["sheet"] == name):
            kind = {"bar": "barras", "line": "líneas", "pie": "circular"}[spec["type"]]
            report.add_paragraph(f"Gráfica de {kind}" + (f": {spec['title']}" if spec["title"] else "") + f" ({spec['data']}).")


def _save_word(workbook, revision, output, summary_sheet, charts=()):
    report = Document()
    report.core_properties.title = "Ventas frente a presupuesto"
    report.core_properties.subject = f"Revisión {revision}"
    report.core_properties.revision = max(1, revision)
    report.core_properties.language = "es-MX"
    section = report.sections[0]
    section.top_margin = section.bottom_margin = Inches(1)
    section.left_margin = section.right_margin = Inches(1)

    normal = report.styles["Normal"]
    normal.font.name = "Times New Roman"
    normal.font.size = Pt(12)
    normal.paragraph_format.line_spacing = 1.1
    normal.paragraph_format.space_after = Pt(6)
    title = report.styles["Title"]
    title.font.name = "Times New Roman"
    title.font.size = Pt(18)
    title.font.color.rgb = RGBColor(0, 0, 0)
    for border in title.element.xpath("./w:pPr/w:pBdr/w:bottom"):
        border.set(qn("w:val"), "nil")
    report.add_heading("Ventas frente a presupuesto" if summary_sheet else "Libro por voz", level=0)
    report.add_paragraph(f"Revisión {revision} del libro")
    if not summary_sheet:
        _save_sheets_word(report, workbook, charts)
        report.save(output)
        return

    values = workbook.get(summary_sheet, {})
    if not values:
        report.add_paragraph("Esta revisión todavía no contiene un análisis por sucursal.")
        report.save(output)
        return

    report.add_paragraph(
        f"Fuente: hoja {summary_sheet}. La desviación es la venta real menos el presupuesto."
    )
    table = report.add_table(rows=1, cols=4)
    table.style = "Light Shading Accent 1"
    table.autofit = False
    for column, width in zip(table.columns, (2.15, 1.35, 1.5, 1.5)):
        column.width = Inches(width)
    heading = table.rows[0]
    heading._tr.get_or_add_trPr().append(OxmlElement("w:tblHeader"))
    for index, (cell, label) in enumerate(zip(
        heading.cells, ("Sucursal", "Ventas", "Presupuesto", "Desviación")
    )):
        cell.width = table.columns[index].width
        cell.text = label
        cell.paragraphs[0].paragraph_format.keep_with_next = True

    row_numbers = sorted({
        row for reference in values
        for column, row in [coordinate_from_string(reference)]
        if column == "A" and row > 1 and values[reference] is not None
    })
    for row in row_numbers:
        cells = table.add_row().cells
        for index, column in enumerate("ABCD"):
            cells[index].width = table.columns[index].width
            cells[index].text = _report_text(values.get(f"{column}{row}"), column == "D")
            if index:
                cells[index].paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.RIGHT

    report.save(output)


def export_file(format, workbook, revision, *, formulas=None, summary_sheet="Resumen", charts=(), formats=(), word_source=None, pivots=()):
    """Serialize calculated values, with optional trusted Excel formulas and charts."""
    output = BytesIO()
    if format == "xlsx":
        _save_excel(workbook, revision, output, formulas or {}, summary_sheet, charts, formats, pivots)
    elif format == "docx" and word_source:
        save_word_copy(word_source, workbook, revision, output)
    elif format == "docx":
        _save_word(workbook, revision, output, summary_sheet, charts)
    else:
        raise ValueError(f"Formato de exportación no compatible: {format}")
    return output.getvalue()
