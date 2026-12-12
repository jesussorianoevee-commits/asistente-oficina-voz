"""Evaluador de fórmulas de la lista blanca del contrato (hueco 4, ampliada en la decisión 19).

Solo calcula sobre los valores del libro en memoria; el .xlsx guarda la fórmula real.
ponytail: evaluador limitado a la lista blanca; si se amplía mucho, cambiar a un motor completo (xlrecalc).
"""

import math
import re
import unicodedata

# Las funciones más usadas en oficina (decisión 19 del contrato). Nombre en inglés → como se dice en Excel es-MX.
SPANISH_NAMES = {
    "SUM": "SUMA", "AVERAGE": "PROMEDIO", "COUNT": "CONTAR", "COUNTA": "CONTARA", "COUNTBLANK": "CONTAR.BLANCO",
    "MAX": "MAX", "MIN": "MIN", "MEDIAN": "MEDIANA", "LARGE": "K.ESIMO.MAYOR", "SMALL": "K.ESIMO.MENOR",
    "IF": "SI", "IFS": "SI.CONJUNTO", "IFERROR": "SI.ERROR", "AND": "Y", "OR": "O", "NOT": "NO",
    "SUMIF": "SUMAR.SI", "SUMIFS": "SUMAR.SI.CONJUNTO", "COUNTIF": "CONTAR.SI", "COUNTIFS": "CONTAR.SI.CONJUNTO",
    "AVERAGEIF": "PROMEDIO.SI", "AVERAGEIFS": "PROMEDIO.SI.CONJUNTO", "MAXIFS": "MAX.SI.CONJUNTO",
    "MINIFS": "MIN.SI.CONJUNTO", "VLOOKUP": "BUSCARV", "HLOOKUP": "BUSCARH", "XLOOKUP": "BUSCARX",
    "INDEX": "INDICE", "MATCH": "COINCIDIR", "ROUND": "REDONDEAR", "ROUNDUP": "REDONDEAR.MAS",
    "ROUNDDOWN": "REDONDEAR.MENOS", "ABS": "ABS", "PMT": "PAGO", "CONCATENATE": "CONCATENAR", "CONCAT": "CONCAT",
    "LEFT": "IZQUIERDA", "RIGHT": "DERECHA", "MID": "EXTRAE", "LEN": "LARGO", "TRIM": "ESPACIOS",
    "UPPER": "MAYUSC", "LOWER": "MINUSC", "PROPER": "NOMPROPIO",
}
FUNCS = set(SPANISH_NAMES)
SPANISH = {es: en for en, es in SPANISH_NAMES.items()} | {"MAXIMO": "MAX", "MINIMO": "MIN"}
# Funciones nuevas que el .xlsx debe guardar con prefijo, si no Excel muestra #¿NOMBRE?
XLFN = {"IFS", "MAXIFS", "MINIFS", "XLOOKUP", "CONCAT"}
ERROR = "#ERROR"
_TOKEN = re.compile(r"""\s*(?:
    (?P<num>\d+(?:\.\d+)?)
  | (?P<str>"[^"]*")
  | (?P<ref>(?:(?:'[^']+'|[A-Za-z_][\w.]*)!)?\$?[A-Z]{1,2}\$?\d+(?::\$?[A-Z]{1,2}\$?\d+)?)(?!\w|\()
  | (?P<bool>TRUE|FALSE|VERDADERO|FALSO)(?![\w(])
  | (?P<func>[A-Z][A-Z0-9.]*)(?=\()
  | (?P<op><=|>=|<>|[-+*/^&=<>(),;%])
)""", re.X)


class FormulaError(Exception):
    pass


def normalize(formula):
    """Mayúsculas fuera de comillas y nombres en español → inglés (SUMA → SUM)."""
    # Textos entre comillas y nombres de hoja ("Ventas!", 'Mis datos'!) se quedan como están.
    parts = re.split(r"""("[^"]*"|'[^']+'!|[^\W\d][\w.]*!)""", formula.strip())
    for i in range(0, len(parts), 2):
        plain = "".join(c for c in unicodedata.normalize("NFD", parts[i].upper()) if not unicodedata.combining(c))
        parts[i] = re.sub(r"[A-Z][A-Z.]*(?=\()", lambda m: SPANISH.get(m[0], m[0]), plain)
    text = "".join(parts)
    return text if text.startswith("=") else "=" + text


def allowed(formula):
    return (isinstance(formula, str) and len(formula) <= 500
            and not any(ch in formula for ch in ("[", "]", "|", "\\", "\r", "\n", "\t", "\x00"))
            and "://" not in formula
            and set(re.findall(r"([A-Z_][A-Z0-9_.]*)\s*\(", formula.upper())) <= FUNCS)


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

    def argument(self, guarded):
        """SI.ERROR: si su primer argumento falla, salta sus tokens y lo marca como error."""
        if not guarded:
            return self.compare()
        start = self.i
        try:
            return self.compare()
        except (FormulaError, ArithmeticError, TypeError, ValueError):
            self.i, depth = start, 0
            while self.i < len(self.tokens):
                text = self.tokens[self.i][1]
                if depth == 0 and text in (",", ";", ")"):
                    break
                depth += {"(": 1, ")": -1}.get(text, 0)
                self.i += 1
            return _Failed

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
        while self.peek()[1] == "%":  # 15% = 0.15
            self.take()
            value = _n(value) / 100
        while self.peek()[1] == "^":
            self.take()
            base, exp = _n(value), _n(self.unary())
            if abs(exp) > 1000 or (abs(base) > 1 and exp > 100):
                raise FormulaError("exponente")
            value = base ** exp
            while self.peek()[1] == "%":
                self.take()
                value = _n(value) / 100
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
                args.append(self.argument(text == "IFERROR"))
                while self.peek()[1] in (",", ";"):
                    self.take()
                    args.append(self.argument(False))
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
    if isinstance(value, bool):
        return "VERDADERO" if value else "FALSO"
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    return "" if value is None else str(value)


def _flat(args):
    for a in args:
        if isinstance(a, list):
            yield from (v for row in a for v in row)
        else:
            yield a


class _Failed:
    pass


def _wildcard_match(pattern, text):
    """Matcher iterativo O(n*m) para '*' y '?' sin backtracking exponencial (anti-ReDoS)."""
    p, t = pattern.casefold(), text.casefold()
    pi = ti = 0
    star = -1
    match = 0
    while ti < len(t):
        if pi < len(p) and (p[pi] == "?" or p[pi] == t[ti]):
            pi += 1
            ti += 1
        elif pi < len(p) and p[pi] == "*":
            star = pi
            match = ti
            pi += 1
        elif star != -1:
            pi = star + 1
            match += 1
            ti = match
        else:
            return False
    while pi < len(p) and p[pi] == "*":
        pi += 1
    return pi == len(p)


def _match(value, criterion):
    """Criterio de SUMAR.SI / CONTAR.SI: ">100", "<>Norte", "Cen*", 5."""
    if type(criterion) in (int, float):
        return type(value) in (int, float) and value == criterion
    m = re.fullmatch(r"(<=|>=|<>|<|>|=)?(.*)", str(criterion), re.S)
    op, target = m[1] or "=", m[2]
    try:
        number = float(target)
    except ValueError:
        number = None
    if number is not None and op != "=" or number is not None and type(value) in (int, float):
        if type(value) not in (int, float):
            return op == "<>"
        return {"=": value == number, "<>": value != number, "<": value < number, ">": value > number,
                "<=": value <= number, ">=": value >= number}[op]
    hit = _wildcard_match(target, "" if value is None else str(value))
    return hit if op == "=" else not hit if op == "<>" else False


def _cells(arg):
    return [v for row in arg for v in row] if isinstance(arg, list) else [arg]


def _pairs(args, start):
    """Pares (rango, criterio) desde args[start] → máscara de filas que cumplen todos."""
    if (len(args) - start) % 2 or len(args) == start:
        raise FormulaError("criterios")
    masks = [[_match(v, args[i + 1]) for v in _cells(args[i])] for i in range(start, len(args), 2)]
    if len({len(m) for m in masks}) != 1:
        raise FormulaError("rangos de distinto tamaño")
    return [all(col) for col in zip(*masks)]


def _pick(values, mask):
    if len(values) != len(mask):
        raise FormulaError("rangos de distinto tamaño")
    return [v for v, keep in zip(values, mask) if keep and type(v) in (int, float)]


def _avg(nums):
    if not nums:
        raise FormulaError("promedio vacío")
    return sum(nums) / len(nums)


def _round(x, digits, mode):
    d = int(digits)
    if not -15 <= d <= 15:
        raise FormulaError("dígitos")
    factor = 10 ** d
    scaled = abs(x) * factor
    whole = {"round": math.floor(scaled + 0.5), "up": math.ceil(scaled - 1e-9), "down": math.floor(scaled + 1e-9)}[mode]
    return math.copysign(whole / factor, x)


def _same(a, b):
    return a == b or isinstance(a, str) and isinstance(b, str) and a.casefold() == b.casefold()


def _call(name, args):
    if name == "IFERROR" and len(args) == 2:
        return args[1] if args[0] is _Failed else args[0]
    nums = [v for v in _flat(args) if type(v) in (int, float)]
    n = len(args)
    if name == "SUM":
        return sum(nums)
    if name == "AVERAGE":
        return _avg(nums)
    if name in ("MAX", "MIN"):
        return (max if name == "MAX" else min)(nums) if nums else 0
    if name == "COUNT":
        return len(nums)
    if name == "COUNTA":
        return sum(v not in (None, "") for v in _flat(args))
    if name == "COUNTBLANK":
        return sum(v in (None, "") for v in _flat(args))
    if name == "MEDIAN" and nums:
        nums.sort()
        mid = len(nums) // 2
        return nums[mid] if len(nums) % 2 else (nums[mid - 1] + nums[mid]) / 2
    if name in ("LARGE", "SMALL") and n == 2:
        values = sorted((v for v in _cells(args[0]) if type(v) in (int, float)), reverse=name == "LARGE")
        k = int(_n(args[1]))
        if not 1 <= k <= len(values):
            raise FormulaError("k fuera de rango")
        return values[k - 1]
    if name == "IF" and n in (2, 3):
        return args[1] if args[0] else (args[2] if n == 3 else False)
    if name == "IFS" and n and n % 2 == 0:
        for i in range(0, n, 2):
            if args[i]:
                return args[i + 1]
        raise FormulaError("ninguna condición")
    if name in ("AND", "OR") and n:
        values = [bool(v) for v in _flat(args) if v is not None]
        return all(values) if name == "AND" else any(values)
    if name == "NOT" and n == 1:
        return not args[0]
    if name in ("SUMIF", "AVERAGEIF") and n in (2, 3):
        mask = _pairs(args[:2], 0)
        values = _pick(_cells(args[2] if n == 3 else args[0]), mask)
        return sum(values) if name == "SUMIF" else _avg(values)
    if name == "COUNTIF" and n == 2:
        return sum(_pairs(args, 0))
    if name == "COUNTIFS":
        return sum(_pairs(args, 0))
    if name in ("SUMIFS", "AVERAGEIFS", "MAXIFS", "MINIFS") and n >= 3:
        values = _pick(_cells(args[0]), _pairs(args, 1))
        if name == "SUMIFS":
            return sum(values)
        if name == "AVERAGEIFS":
            return _avg(values)
        return (max if name == "MAXIFS" else min)(values) if values else 0
    if name in ("VLOOKUP", "HLOOKUP") and n in (3, 4) and isinstance(args[1], list):
        table = args[1] if name == "VLOOKUP" else [list(col) for col in zip(*args[1])]
        key, col = args[0], int(_n(args[2]))
        if not 1 <= col <= len(table[0]):
            raise FormulaError("columna")
        for row in table:
            if _same(row[0], key):
                return row[col - 1]
        raise FormulaError("no encontrado")
    if name == "XLOOKUP" and n in (3, 4):
        keys, results = _cells(args[1]), _cells(args[2])
        for k, r in zip(keys, results):
            if _same(k, args[0]):
                return r
        if n == 4:
            return args[3]
        raise FormulaError("no encontrado")
    if name == "MATCH" and n in (2, 3):
        values, kind = _cells(args[1]), int(_n(args[2])) if n == 3 else 1
        if kind == 0:
            for i, v in enumerate(values, 1):
                if _same(v, args[0]):
                    return i
            raise FormulaError("no encontrado")
        best = [i for i, v in enumerate(values, 1) if type(v) in (int, float) and v <= _n(args[0])]
        if not best:
            raise FormulaError("no encontrado")
        return best[-1]
    if name == "INDEX" and n in (2, 3) and isinstance(args[0], list):
        table, row = args[0], int(_n(args[1]))
        col = int(_n(args[2])) if n == 3 else 1
        if len(table) == 1 and n == 2:  # rango horizontal: INDICE(A1:D1; 3)
            row, col = 1, row
        if not (1 <= row <= len(table) and 1 <= col <= len(table[0])):
            raise FormulaError("fuera de rango")
        return table[row - 1][col - 1]
    if name in ("ROUND", "ROUNDUP", "ROUNDDOWN") and n in (1, 2):
        return _round(_n(args[0]), _n(args[1]) if n == 2 else 0,
                      {"ROUND": "round", "ROUNDUP": "up", "ROUNDDOWN": "down"}[name])
    if name == "ABS" and n == 1:
        return abs(_n(args[0]))
    if name == "PMT" and n in (3, 4, 5):
        rate, periods, present = _n(args[0]), _n(args[1]), _n(args[2])
        future = _n(args[3]) if n > 3 else 0
        when = 1 if n > 4 and args[4] else 0
        if periods == 0:
            raise FormulaError("periodos")
        if rate == 0:
            return -(present + future) / periods
        growth = (1 + rate) ** periods
        return -(rate * (present * growth + future)) / ((1 + rate * when) * (growth - 1))
    if name in ("CONCATENATE", "CONCAT"):
        return "".join(_text(v) for v in _flat(args))
    if name in ("LEFT", "RIGHT") and n in (1, 2):
        text, count = _text(args[0]), int(_n(args[1])) if n == 2 else 1
        return text[:count] if name == "LEFT" else (text[-count:] if count else "")
    if name == "MID" and n == 3:
        start = int(_n(args[1]))
        if start < 1:
            raise FormulaError("inicio")
        return _text(args[0])[start - 1:start - 1 + int(_n(args[2]))]
    if name == "LEN" and n == 1:
        return len(_text(args[0]))
    if name == "TRIM" and n == 1:
        return " ".join(_text(args[0]).split())
    if name in ("UPPER", "LOWER", "PROPER") and n == 1:
        text = _text(args[0])
        return text.upper() if name == "UPPER" else text.lower() if name == "LOWER" else text.title()
    raise FormulaError(f"función {name}")


def evaluate(formula, sheets, sheet):
    value = _Parser(formula, sheets, sheet).run()
    if isinstance(value, float):
        if not math.isfinite(value):
            raise FormulaError("desbordamiento")
        value = round(value, 10)
        if value.is_integer():
            value = int(value)
    if type(value) is int and value.bit_length() > 4000:
        raise FormulaError("desbordamiento")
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
    t = {"H": {"A1": "Sucursal", "B1": "Ventas", "A2": "Centro", "B2": 120, "A3": "Norte", "B3": 90,
               "A4": "Centro", "B4": 30, "C2": " hola  mundo ", "D2": None}}
    e = lambda f: evaluate(normalize(f), t, "H")
    assert e('=SUMAR.SI(A2:A4;"Centro";B2:B4)') == 150 and e('=SUMIF(B2:B4,">50")') == 210
    assert e('=CONTAR.SI(A2:A4,"Cen*")') == 2 and e('=CONTAR.SI.CONJUNTO(A2:A4,"Centro",B2:B4,">100")') == 1
    assert e('=SUMAR.SI.CONJUNTO(B2:B4,A2:A4,"<>Norte")') == 150 and e('=PROMEDIO.SI(A2:A4,"Centro",B2:B4)') == 75
    assert e('=MAX.SI.CONJUNTO(B2:B4,A2:A4,"Centro")') == 120 and e("=CONTARA(A1:B4)") == 8
    assert e("=SI.ERROR(B2/0;0)") == 0 and e('=SI.ERROR(BUSCARV("Sur",A2:B4,2,FALSO),"no hay")') == "no hay"
    assert e('=BUSCARX("Norte",A2:A4,B2:B4)') == 90 and e('=INDICE(B2:B4,COINCIDIR("Norte",A2:A4,0))') == 90
    assert e("=REDONDEAR(2.675*10;0)") == 27 and e("=REDONDEAR.MAS(1.21,1)") == 1.3 and e("=REDONDEAR.MENOS(-1.29,1)") == -1.2
    assert e("=Y(B2>100,B3<100)") is True and e("=O(B2<0,NO(B3>100))") is True
    assert e('=SI.CONJUNTO(B3>100,"alto",B3>50,"medio")') == "medio" and e("=MEDIANA(B2:B4)") == 90
    assert e("=K.ESIMO.MAYOR(B2:B4,2)") == 90 and e('=CONCATENAR(A2," ",B2)') == "Centro 120"
    assert e("=ESPACIOS(C2)") == "hola mundo" and e("=NOMPROPIO(ESPACIOS(C2))") == "Hola Mundo"
    assert e('=IZQUIERDA(A2,3)&DERECHA(A3,2)&EXTRAE(A2,2,2)&LARGO(A2)') == "Centeen6"
    assert round(e("=PAGO(1%,12,-10000)"), 2) == 888.49 and e("=ABS(-5)") == 5
    assert allowed("=SUM(A1:A3)") and not allowed("=HYPERLINK(A1)") and not allowed("=[x]A!A1")
    print("OK formulas")
