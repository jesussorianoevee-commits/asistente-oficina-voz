"""Evaluador de fórmulas de la lista blanca del contrato (hueco 4): SUM AVERAGE IF VLOOKUP MAX MIN COUNT.

Solo calcula sobre los valores del libro en memoria; el .xlsx guarda la fórmula real.
ponytail: evaluador limitado a la lista blanca; si se amplía mucho, cambiar a un motor completo (xlrecalc).
"""

import re
import unicodedata

FUNCS = {"SUM", "AVERAGE", "IF", "VLOOKUP", "MAX", "MIN", "COUNT"}
SPANISH = {"SUMA": "SUM", "PROMEDIO": "AVERAGE", "SI": "IF", "BUSCARV": "VLOOKUP",
           "MAXIMO": "MAX", "MINIMO": "MIN", "CONTAR": "COUNT"}
ERROR = "#ERROR"
_TOKEN = re.compile(r"""\s*(?:
    (?P<num>\d+(?:\.\d+)?)
  | (?P<str>"[^"]*")
  | (?P<ref>(?:(?:'[^']+'|[A-Za-z_][\w.]*)!)?\$?[A-Z]{1,2}\$?\d+(?::\$?[A-Z]{1,2}\$?\d+)?)(?!\w|\()
  | (?P<bool>TRUE|FALSE|VERDADERO|FALSO)(?![\w(])
  | (?P<func>[A-Z][A-Z0-9.]*)(?=\()
  | (?P<op><=|>=|<>|[-+*/^&=<>(),;])
)""", re.X)


class FormulaError(Exception):
    pass


def normalize(formula):
    """Mayúsculas fuera de comillas y nombres en español → inglés (SUMA → SUM)."""
    # Textos entre comillas y nombres de hoja ("Ventas!", 'Mis datos'!) se quedan como están.
    parts = re.split(r"""("[^"]*"|'[^']+'!|[^\W\d][\w.]*!)""", formula.strip())
    for i in range(0, len(parts), 2):
        plain = "".join(c for c in unicodedata.normalize("NFD", parts[i].upper()) if not unicodedata.combining(c))
        parts[i] = re.sub(r"[A-Z]+(?=\()", lambda m: SPANISH.get(m[0], m[0]), plain)
    text = "".join(parts)
    return text if text.startswith("=") else "=" + text


def allowed(formula):
    return (len(formula) <= 500 and "[" not in formula
            and set(re.findall(r"([A-Z_][A-Z0-9_.]*)\(", formula)) <= FUNCS)


def _col(letters):
    n = 0
    for c in letters:
        n = n * 26 + ord(c) - 64
    return n


def _letters(n):
    s = ""
    while n:
        n, r = divmod(n - 1, 26)
        s = chr(65 + r) + s
    return s


def cells_in(ref):
    """'A1:B3' → filas de referencias [['A1','B1'],...]."""
    start, _, end = ref.replace("$", "").partition(":")
    end = end or start
    (c1, r1), (c2, r2) = [(_col(m[1]), int(m[2])) for m in (re.fullmatch(r"([A-Z]+)(\d+)", x) for x in (start, end))]
    if c2 < c1 or r2 < r1 or (c2 - c1 + 1) * (r2 - r1 + 1) > 10000:
        raise FormulaError("rango")
    return [[f"{_letters(c)}{r}" for c in range(c1, c2 + 1)] for r in range(r1, r2 + 1)]


class _Parser:
    def __init__(self, formula, sheets, sheet):
        self.tokens, pos, body = [], 0, formula[1:]
        while pos < len(body):
            m = _TOKEN.match(body, pos)
            if not m or m.end() == pos:
                if body[pos:].strip():
                    raise FormulaError("token")
                break
            self.tokens.append((m.lastgroup, m[m.lastgroup]))
            pos = m.end()
        self.i, self.sheets, self.sheet = 0, sheets, sheet

    def peek(self):
        return self.tokens[self.i] if self.i < len(self.tokens) else (None, None)

    def take(self, value=None):
        kind, text = self.peek()
        if kind is None or (value is not None and text != value):
            raise FormulaError("sintaxis")
        self.i += 1
        return kind, text

    def run(self):
        value = self.compare()
        if self.i != len(self.tokens) or isinstance(value, list):
            raise FormulaError("sintaxis")
        return value

    def compare(self):
        left = self.concat()
        if self.peek()[1] in ("=", "<>", "<", ">", "<=", ">="):
            op = self.take()[1]
            a, b = left, self.concat()
            return {"=": a == b, "<>": a != b, "<": _n(a) < _n(b), ">": _n(a) > _n(b),
                    "<=": _n(a) <= _n(b), ">=": _n(a) >= _n(b)}[op]
        return left

    def concat(self):
        value = self.additive()
        while self.peek()[1] == "&":
            self.take()
            value = f"{_text(value)}{_text(self.additive())}"
        return value

    def additive(self):
        value = self.term()
        while self.peek()[1] in ("+", "-"):
            op, right = self.take()[1], self.term()
            value = _n(value) + _n(right) if op == "+" else _n(value) - _n(right)
        return value

    def term(self):
        value = self.power()
        while self.peek()[1] in ("*", "/"):
            op, right = self.take()[1], self.power()
            if op == "/" and _n(right) == 0:
                raise FormulaError("division entre cero")
            value = _n(value) * _n(right) if op == "*" else _n(value) / _n(right)
        return value

    def power(self):
        value = self.unary()
        while self.peek()[1] == "^":
            self.take()
            value = _n(value) ** _n(self.unary())
        return value

    def unary(self):
        if self.peek()[1] in ("-", "+"):
            sign = self.take()[1]
            value = _n(self.unary())
            return -value if sign == "-" else value
        return self.primary()

    def primary(self):
        kind, text = self.take()
        if kind == "num":
            return float(text) if "." in text else int(text)
        if kind == "bool":
            return text in ("TRUE", "VERDADERO")
        if kind == "str":
            return text[1:-1]
        if kind == "ref":
            sheet, _, cell = text.rpartition("!")
            sheet = sheet.strip("'") or self.sheet
            if sheet not in self.sheets:  # Excel no distingue mayúsculas en nombres de hoja
                sheet = next((name for name in self.sheets if name.casefold() == sheet.casefold()), None)
            if sheet is None:
                raise FormulaError("hoja")
            values = self.sheets[sheet]
            rows = [[values.get(c) for c in row] for row in cells_in(cell)]
            return rows if ":" in cell else rows[0][0]
        if kind == "func":
            self.take("(")
            args = []
            if self.peek()[1] != ")":
                args.append(self.compare())
                while self.peek()[1] in (",", ";"):
                    self.take()
                    args.append(self.compare())
            self.take(")")
            return _call(text, args)
        if text == "(":
            value = self.compare()
            self.take(")")
            return value
        raise FormulaError("sintaxis")


def _n(value):
    if isinstance(value, list) or isinstance(value, str) and value:
        raise FormulaError("se esperaba un número")
    return value or 0


def _text(value):
    return "" if value is None else str(value)


def _flat(args):
    for a in args:
        if isinstance(a, list):
            yield from (v for row in a for v in row)
        else:
            yield a


def _call(name, args):
    nums = [v for v in _flat(args) if type(v) in (int, float)]
    if name == "SUM":
        return sum(nums)
    if name == "AVERAGE":
        if not nums:
            raise FormulaError("promedio vacío")
        return sum(nums) / len(nums)
    if name in ("MAX", "MIN"):
        return (max if name == "MAX" else min)(nums) if nums else 0
    if name == "COUNT":
        return len(nums)
    if name == "IF" and len(args) in (2, 3):
        return args[1] if args[0] else (args[2] if len(args) == 3 else False)
    if name == "VLOOKUP" and len(args) in (3, 4) and isinstance(args[1], list):
        key, table, col = args[0], args[1], int(_n(args[2]))
        if not 1 <= col <= len(table[0]):
            raise FormulaError("columna")
        for row in table:
            if row[0] == key or str(row[0]).casefold() == str(key).casefold():
                return row[col - 1]
        raise FormulaError("no encontrado")
    raise FormulaError(f"función {name}")


def evaluate(formula, sheets, sheet):
    value = _Parser(formula, sheets, sheet).run()
    if isinstance(value, float):
        value = round(value, 10)
        if value.is_integer():
            value = int(value)
    return value


def recalc(book):
    """Recalcula todas las fórmulas del libro. Pasadas repetidas hasta que nada cambie (sin orden topológico)."""
    for _ in range(20):  # ponytail: pasadas fijas; ciclos quedan con el último valor, orden topológico si hace falta
        moved = False
        for sheet, formulas in book.formulas.items():
            values = book.sheets.setdefault(sheet, {})
            for cell, formula in formulas.items():
                try:
                    value = evaluate(formula, book.sheets, sheet)
                except (FormulaError, ArithmeticError, TypeError, ValueError):
                    value = ERROR
                if values.get(cell) != value or type(values.get(cell)) is not type(value):
                    values[cell] = value
                    moved = True
        if not moved:
            return


if __name__ == "__main__":
    s = {"Hoja1": {"A1": "Producto", "B1": "Piezas", "A2": "Tornillos", "B2": 40, "A3": "Tuercas", "B3": 25.5},
         "Ventas": {"B2": 120}}
    assert normalize("=suma(b2:b3)") == "=SUM(B2:B3)" and normalize("promedio(B2:B3)") == "=AVERAGE(B2:B3)"
    assert normalize('=si(B2>30;"alto";"bajo")') == '=IF(B2>30;"alto";"bajo")'
    assert evaluate("=SUM(B2:B3)", s, "Hoja1") == 65.5
    assert evaluate("=AVERAGE(B2:B3)*2", s, "Hoja1") == 65.5
    assert evaluate("=MAX(B2:B3)-MIN(B2:B3)", s, "Hoja1") == 14.5
    assert evaluate("=COUNT(A1:B3)", s, "Hoja1") == 2
    assert evaluate('=IF(B2>30,"alto","bajo")', s, "Hoja1") == "alto"
    assert evaluate('=VLOOKUP("tuercas",A2:B3,2,FALSE)', s, "Hoja1") == 25.5
    assert evaluate("='Ventas'!B2-B2", s, "Hoja1") == 80 and evaluate("=Ventas!B2/4", s, "Hoja1") == 30
    for bad in ("=B2/0", "=SUM(", "=NOPE(B2)", "=Otra!A1"):
        try:
            evaluate(bad, s, "Hoja1")
            raise AssertionError(bad)
        except FormulaError:
            pass
    assert normalize("=suma(Ventas!b2:b3)") == "=SUM(Ventas!B2:B3)", normalize("=suma(Ventas!b2:b3)")
    assert normalize("=suma('Mis datos'!b2)") == "=SUM('Mis datos'!B2)"
    assert evaluate(normalize("=suma(ventas!b2)"), s, "Hoja1") == 120
    assert allowed("=SUM(A1:A3)") and not allowed("=HYPERLINK(A1)") and not allowed("=[x]A!A1")
    print("OK formulas")
