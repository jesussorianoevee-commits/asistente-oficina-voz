"""Apply planned operations to the workbook and calculate the demo report."""

from copy import deepcopy
from dataclasses import dataclass, field
from math import isfinite
from re import fullmatch

from .formulas import FormulaError, allowed, cells_in, evaluate, normalize, recalc


class CommandError(Exception):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code


@dataclass
class Workbook:
    sheets: dict
    active: dict
    report: tuple | None = None
    formulas: dict = field(default_factory=dict)
    charts: list = field(default_factory=list)


def demo_workbook():
    return Workbook(
        {
            "Ventas": {"A1": "Sucursal", "B1": "Ventas", "A2": "Centro", "B2": 120,
                       "A3": "Norte", "B3": 90},
            "Presupuesto": {"A1": "Sucursal", "B1": "Meta", "A2": "Centro", "B2": 100,
                            "A3": "Norte", "B3": 80},
        },
        {"sheet": "Ventas", "cell": "A1"},
    )


def blank_workbook():
    return Workbook({"Hoja1": {}}, {"sheet": "Hoja1", "cell": "A1"})


CHART_NAMES = {"bar": "de barras", "line": "de líneas", "pie": "circular"}


def add_chart(book, sheet, kind, data, title, anchor):
    """Decisión 15 del contrato: valida y agrega la gráfica. Primera columna = categorías, primera fila = encabezados."""
    if sheet not in book.sheets:
        raise CommandError("UNKNOWN_SHEET", "No encontré esa hoja.")
    select_cell(book, sheet, anchor)
    try:
        rows = cells_in(data) if isinstance(data, str) and fullmatch(r"[A-Z]{1,2}[1-9]\d{0,2}:[A-Z]{1,2}[1-9]\d{0,2}", data) else None
    except FormulaError:
        rows = None
    if kind not in CHART_NAMES or not rows or len(rows) < 2 or len(rows[0]) < 2 or len(rows) * len(rows[0]) > 1000:
        raise CommandError("INVALID_OPERATION", "Dime el tipo de gráfica (barras, líneas o circular) y un rango con categorías y números, por ejemplo A1 a B4.")
    if kind == "pie" and len(rows[0]) != 2:
        raise CommandError("INVALID_OPERATION", "Una gráfica circular usa una sola columna de números. Dime cuál columna quieres.")
    values = book.sheets[sheet]
    first = int(rows[0][0][len(rows[0][0].rstrip("0123456789")):])
    if first > 1 and any(type(values.get(cell)) in (int, float) for cell in rows[0][1:]):
        # Rango sin encabezados ("A2:B6"): incluye la fila de arriba, si no el primer dato se vuelve título.
        start, end = data.split(":")
        data = f"{start.rstrip('0123456789')}{first - 1}:{end}"
        rows = cells_in(data)
    if not any(type(values.get(cell)) in (int, float) for row in rows for cell in row[1:]):
        raise CommandError("INVALID_OPERATION", "Ese rango no tiene números para graficar.")
    if len(book.charts) >= 10:
        raise CommandError("INVALID_OPERATION", "El libro ya tiene 10 gráficas.")
    book.charts.append({"sheet": sheet, "type": kind, "data": data,
                        "title": title if isinstance(title, str) and title.strip() else None, "anchor": anchor})


def select_cell(book, sheet, cell):
    if sheet not in book.sheets:
        raise CommandError("UNKNOWN_SHEET", "No encontré esa hoja.")
    if not isinstance(cell, str) or not fullmatch(r"[A-Z]{1,2}[1-9][0-9]{0,2}", cell):
        raise CommandError("INVALID_CELL", "Indica una celda entre A1 y ZZ999.")
    book.active = {"sheet": sheet, "cell": cell}


def branch_rows(sheet):
    return {
        value: int(cell[1:]) for cell, value in sheet.items()
        if cell.startswith("A") and cell[1:].isdigit() and cell != "A1"
        and isinstance(value, str) and value
    }


def report_tables(book):
    actual, budget, summary = book.report
    sales = book.sheets[actual]
    targets = book.sheets[budget]
    budget_rows = branch_rows(targets)
    cells = {"A1": "Sucursal", "B1": "Ventas", "C1": "Presupuesto", "D1": "Desviación"}
    formulas = {}
    for row, (branch, source_row) in enumerate(branch_rows(sales).items(), 2):
        target_row = budget_rows.get(branch)
        sales_value = sales.get(f"B{source_row}")
        target_value = targets.get(f"B{target_row}") if target_row else None
        cells.update({f"A{row}": branch, f"B{row}": sales_value, f"C{row}": target_value})
        if type(sales_value) in (int, float):
            formulas[f"B{row}"] = f"='{actual}'!B{source_row}"
        if type(target_value) in (int, float):
            formulas[f"C{row}"] = f"='{budget}'!B{target_row}"
        if type(sales_value) in (int, float) and type(target_value) in (int, float):
            cells[f"D{row}"] = sales_value - target_value
            formulas[f"D{row}"] = f"=B{row}-C{row}"
    book.sheets[summary] = cells
    book.formulas[summary] = formulas


def report_results(book, branch=None):
    if not book.report:
        return []
    table = book.report[2]
    cells = book.sheets[table]
    return [
        {"label": f"Desviación de {name}", "sheet": table, "cell": f"D{row}",
         "value": cells[f"D{row}"]}
        for name, row in branch_rows(cells).items()
        if (branch is None or name == branch) and f"D{row}" in book.formulas.get(table, {})
    ]


def explain(book, branch):
    results = report_results(book, branch)
    if not results:
        raise CommandError("INVALID_OPERATION", "Genera primero un resumen con ventas y metas numéricas.")
    actual, budget, summary = book.report
    sales = branch_rows(book.sheets[actual])
    targets = branch_rows(book.sheets[budget])
    rows = branch_rows(book.sheets[summary])
    return results, " ".join(
        f"{name}: {summary} D{rows[name]} resta el presupuesto a las ventas. "
        f"Las cifras vienen de {actual} B{sales[name]} y {budget} B{targets[name]}."
        for name in rows if (branch is None or name == branch)
        and name in sales and name in targets
        and f"D{rows[name]}" in book.formulas.get(summary, {})
    )


def changes_between(before, after):
    changes = [
        {"sheet": sheet, "cell": "A1", "before": None, "after": None,
         "sheet_change": "added" if sheet in after.sheets else "removed"}
        for sheet in dict.fromkeys([*before.sheets, *after.sheets])
        if (sheet in before.sheets) != (sheet in after.sheets)
    ]
    for sheet in dict.fromkeys([*before.sheets, *after.sheets]):
        old = before.sheets.get(sheet, {})
        new = after.sheets.get(sheet, {})
        old_formulas = before.formulas.get(sheet, {})
        new_formulas = after.formulas.get(sheet, {})
        for cell in dict.fromkeys([*old, *new]):
            previous = old_formulas.get(cell, old.get(cell))
            current = new_formulas.get(cell, new.get(cell))
            if (previous != current or type(previous) is not type(current)
                    or (cell in old_formulas) != (cell in new_formulas)):
                changes.append({"sheet": sheet, "cell": cell, "before": previous, "after": current})
    for chart in [c for c in after.charts if c not in before.charts] + [c for c in before.charts if c not in after.charts]:
        changes.append({"sheet": chart["sheet"], "cell": chart["anchor"], "before": None, "after": None,
                        "chart": {key: chart[key] for key in ("type", "data", "title")}})
    return changes


def execute(book, history, operations):
    candidate = deepcopy(book)
    results, exports, narration = [], [], []
    undo = False
    for operation in operations:
        op, args = operation["op"], operation["args"]
        if op == "go_to":
            select_cell(candidate, args["sheet"], args["cell"])
        elif op == "set_cell":
            sheet, cell, value = args["sheet"], args["cell"], args["value"]
            select_cell(candidate, sheet, cell)
            if not (type(value) is str and len(value) <= 2000 or
                    type(value) in (int, float) and abs(value) <= 10**12 and isfinite(value)):
                raise CommandError("INVALID_OPERATION", "El dato excede el límite permitido.")
            cells = candidate.sheets[sheet]
            if (cell not in cells or cells[cell] != value or type(cells[cell]) is not type(value)
                    or cell in candidate.formulas.get(sheet, {})):
                cells[cell] = value
                candidate.formulas.get(sheet, {}).pop(cell, None)
                if candidate.report and sheet in candidate.report[:2]:
                    report_tables(candidate)
            if candidate.report:
                results = report_results(candidate)
        elif op == "set_formula":
            sheet, cell = args["sheet"], args["cell"]
            select_cell(candidate, sheet, cell)
            formula = normalize(args["formula"]) if isinstance(args["formula"], str) else ""
            if not allowed(formula):
                raise CommandError("INVALID_OPERATION", "Puedo usar suma, promedio, máximo, mínimo, contar, si y buscarv.")
            try:
                value = evaluate(formula, candidate.sheets, sheet)
            except (FormulaError, ArithmeticError, TypeError, ValueError):
                raise CommandError("INVALID_OPERATION", "No pude calcular esa fórmula. Revisa el rango.")
            candidate.formulas.setdefault(sheet, {})[cell] = formula
            candidate.sheets[sheet][cell] = value
            results = [*results, {"label": f"Resultado de {cell}", "sheet": sheet, "cell": cell, "value": value}]
        elif op == "add_sheet":
            name = args["name"].strip() if isinstance(args["name"], str) else ""
            if not fullmatch(r"[^\[\]:*?/\\']{1,31}", name) or any(n.casefold() == name.casefold() for n in candidate.sheets):
                raise CommandError("INVALID_OPERATION", "Dime otro nombre para la hoja: hasta 31 letras, sin repetir uno que ya existe.")
            if len(candidate.sheets) >= 20:
                raise CommandError("INVALID_OPERATION", "El libro ya tiene 20 hojas.")
            candidate.sheets[name] = {}
            select_cell(candidate, name, "A1")
            narration.append(f"Creé la hoja {name}.")
        elif op == "add_chart":
            add_chart(candidate, args["sheet"], args["type"], args["data"], args.get("title"), args["anchor"])
            chart = candidate.charts[-1]
            narration.append(f"Agregué una gráfica {CHART_NAMES[chart['type']]}"
                             + (f", {chart['title']}," if chart["title"] else "")
                             + f" con los datos de {chart['data']} en {chart['sheet']}, {chart['anchor']}.")
        elif op == "build_report":
            actual, budget, summary = (args[key] for key in ("actual_sheet", "budget_sheet", "summary_sheet"))
            if actual not in candidate.sheets or budget not in candidate.sheets:
                raise CommandError("UNKNOWN_SHEET", "Falta una hoja de ventas o de presupuesto.")
            if summary in (actual, budget):
                raise CommandError("INVALID_OPERATION", "El resumen requiere su propia hoja.")
            candidate.report = (actual, budget, summary)
            report_tables(candidate)
            select_cell(candidate, summary, "A1")
            results = report_results(candidate)
            narration.append("Generé el resumen de ventas y presupuesto.")
        elif op == "describe_workbook":
            results = [
                {"label": f"Hoja {sheet}", "sheet": sheet, "cell": "A1", "value": None}
                for sheet in candidate.sheets
            ]
        elif op == "explain_result":
            results, explanation = explain(candidate, args.get("branch"))
            narration.append(explanation)
        elif op == "undo":
            if not history or len(operations) != 1:
                raise CommandError("NOTHING_TO_UNDO", "No hay un cambio disponible para deshacer.")
            candidate = deepcopy(history[-1])
            results = report_results(candidate)
            narration.append("Deshice el último cambio.")
            undo = True
        elif op == "export" and args["format"] in ("xlsx", "docx"):
            exports.append(args["format"])
        else:
            raise CommandError("INVALID_OPERATION", "Esa operación no está disponible.")
    if not undo:
        recalc(candidate)
        # Totales que cambiaron por un dato nuevo: la voz los dice ("Resultado de B5: 200").
        summary = candidate.report[2] if candidate.report else None
        said = {(row["sheet"], row["cell"]) for row in results}
        for sheet, formulas in book.formulas.items():
            for cell, formula in formulas.items():
                new = candidate.sheets.get(sheet, {}).get(cell)
                if (sheet != summary and (sheet, cell) not in said
                        and candidate.formulas.get(sheet, {}).get(cell) == formula
                        and new != book.sheets.get(sheet, {}).get(cell)):
                    results.append({"label": f"Resultado de {cell}", "sheet": sheet, "cell": cell, "value": new})
    return candidate, results, exports, narration, undo
