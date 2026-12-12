"""Pruebas de contrato, cálculo, dictado literal, XML y motor de fórmulas."""
import io
import json
import unittest
from xml.etree import ElementTree
from zipfile import ZipFile

from tests.fixtures import (
    DEMO_EXPECTED,
    MALICIOUS_FORMULAS,
    load_contract_examples,
    try_import,
)

constructor_mod = try_import("backend.agents.constructor")
exports_mod = try_import("backend.agents.exports")
formulas_mod = try_import("backend.agents.formulas")
openpyxl_mod = try_import("openpyxl")


class TestConstructorContrato(unittest.TestCase):
    """Invariantes del contrato Arquitecto -> Constructor -> Narrador."""

    def setUp(self):
        self.by_name = {s["name"]: s for s in load_contract_examples()}

    def test_cambio_meta_centro_recalcula_desviacion_a_10(self):
        s = self.by_name["set_cell_ok"]
        cn = s["from_constructor"]
        self.assertEqual(cn["status"], "ok")
        self.assertEqual(cn["revision"], s["revision_before"] + 1)
        self.assertEqual(cn["changes"][0]["before"], DEMO_EXPECTED["centro_meta_inicial"])
        self.assertEqual(cn["changes"][0]["after"], DEMO_EXPECTED["centro_meta_corregida"])
        self.assertEqual(cn["results"][0]["value"], DEMO_EXPECTED["centro_desviacion_corregida"])

    def test_revision_conflict_conserva_estado_y_devuelve_revision_actual(self):
        s = self.by_name["revision_conflict"]
        cn = s["from_constructor"]
        self.assertEqual(cn["status"], "error")
        self.assertEqual(cn["error"]["code"], "REVISION_CONFLICT")
        self.assertEqual(cn["revision"], s["revision_before"])
        self.assertEqual(cn["changes"], [])

    def test_export_no_incrementa_revision_y_artifact_coincide(self):
        s = self.by_name["export_xlsx"]
        cn = s["from_constructor"]
        self.assertEqual(cn["status"], "ok")
        self.assertEqual(cn["changes"], [])
        self.assertEqual(cn["revision"], s["revision_before"])
        self.assertEqual(len(cn["artifacts"]), 1)
        self.assertEqual(cn["artifacts"][0]["revision"], cn["revision"])

    def test_undo_incrementa_revision_y_restaura_desviacion_20(self):
        s = self.by_name["undo"]
        cn = s["from_constructor"]
        self.assertEqual(cn["status"], "ok")
        self.assertEqual(cn["revision"], s["revision_before"] + 1)
        self.assertEqual(cn["results"][0]["value"], DEMO_EXPECTED["centro_desviacion_inicial"])


@unittest.skipUnless(openpyxl_mod is not None, "Pendiente: instalar openpyxl (requirements.txt)")
class TestDictadoLiteralOpenpyxl(unittest.TestCase):
    """Regresión SEG-003: openpyxl debe persistir texto que inicia con '=' como string."""

    def test_data_type_s_evita_formula_al_reabrir_xlsx(self):
        for payload in ("=SUMA(A1:A3)", "=2+2", "=cmd|'/C calc'!A0"):
            with self.subTest(payload=payload):
                wb = openpyxl_mod.Workbook()
                ws = wb.active
                cell = ws["E2"]
                cell.value = str(payload)
                cell.data_type = "s"

                buf = io.BytesIO()
                wb.save(buf)
                buf.seek(0)

                reopened = openpyxl_mod.load_workbook(buf, data_only=False)
                reopened_cell = reopened.active["E2"]
                self.assertEqual(reopened_cell.data_type, "s")
                self.assertEqual(reopened_cell.value, payload)


@unittest.skipUnless(constructor_mod is not None, "Pendiente: backend/agents/constructor.py")
class TestConstructorIntegracion(unittest.TestCase):
    """Pruebas de regresión contra constructor.execute() real."""

    def test_rechaza_formulas_maliciosas_sin_modificar_libro(self):
        for formula in MALICIOUS_FORMULAS:
            book = constructor_mod.demo_workbook()
            before = dict(book.sheets["Ventas"])
            ops = [{"op": "set_formula", "args": {"sheet": "Ventas", "cell": "C2", "formula": formula}}]
            with self.subTest(formula=formula):
                with self.assertRaises(constructor_mod.CommandError):
                    constructor_mod.execute(book, [], ops)
                self.assertEqual(book.sheets["Ventas"], before)

    def test_dictado_literal_en_constructor_no_crea_formula(self):
        book = constructor_mod.demo_workbook()
        ops = [{"op": "set_cell", "args": {"sheet": "Presupuesto", "cell": "E2", "value": "=SUMA(A1:A3)", "literal": True}}]
        candidate, *_ = constructor_mod.execute(book, [], ops)
        self.assertEqual(candidate.sheets["Presupuesto"]["E2"], "=SUMA(A1:A3)")
        self.assertNotIn("E2", candidate.formulas.get("Presupuesto", {}))


@unittest.skipUnless(formulas_mod is not None, "Pendiente: backend/agents/formulas.py")
class TestSeguridadMotorFormulas(unittest.TestCase):
    """Regresiones SEG-010 y SEG-011 en formulas.py."""

    @unittest.expectedFailure
    def test_allowed_rechaza_dde_y_rutas_externas_seg_010(self):
        for bad in ("=cmd|'/C calc'!A0", '=HYPERLINK ("http://evil.test","x")', "='file:///etc/passwd'#$Hoja1.A1"):
            self.assertFalse(formulas_mod.allowed(formulas_mod.normalize(bad)), f"Aceptó vector inseguro: {bad}")

    @unittest.expectedFailure
    def test_exponente_grande_no_rompe_json_seg_011(self):
        value = formulas_mod.evaluate("=10^10000", {"H": {}}, "H")
        json.dumps({"value": value})

    @unittest.expectedFailure
    def test_match_colapsa_asteriscos_sin_backtracking_seg_011(self):
        # Si no colapsa '*', múltiples '*' hacen crecer exponencialmente el tiempo en re.fullmatch
        import time
        t0 = time.perf_counter()
        formulas_mod._match("a" * 20 + "b", "*" * 10 + "!")
        self.assertLess(time.perf_counter() - t0, 0.05)


@unittest.skipUnless(
    exports_mod is not None and openpyxl_mod is not None,
    "Pendiente: backend/agents/exports.py y openpyxl",
)
class TestIntegridadXmlXlsx(unittest.TestCase):
    """Regresión SEG-006: el XML de hojas XLSX no debe emitir prefijos ns0:."""

    @unittest.expectedFailure
    def test_xlsx_con_formulas_no_contiene_prefijo_ns0(self):
        sheets = {
            "Ventas": {"A1": "Sucursal", "B1": "Importe", "A2": "Centro", "B2": 120},
            "Presupuesto": {"A1": "Sucursal", "B1": "Importe", "A2": "Centro", "B2": 110},
            "Resumen": {"A1": "Sucursal", "B1": "Ventas", "C1": "Presupuesto", "D1": "Desviación",
                        "A2": "Centro", "B2": 120, "C2": 110, "D2": 10},
        }
        formulas = {"Resumen": {"D2": "=B2-C2"}}
        raw = exports_mod.export_file("xlsx", sheets, 1, formulas=formulas, summary_sheet="Resumen")
        with ZipFile(io.BytesIO(raw)) as zf:
            for name in zf.namelist():
                if name.startswith("xl/worksheets/sheet") and name.endswith(".xml"):
                    xml_bytes = zf.read(name)
                    ElementTree.fromstring(xml_bytes)
                    self.assertNotIn(b"ns0:", xml_bytes, f"Prefijo ns0: detectado en {name} (SEG-006)")


if __name__ == "__main__":
    unittest.main()
