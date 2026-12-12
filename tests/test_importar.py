"""Pruebas de seguridad para importación de .xlsx y .docx (SEG-010, SEG-012, SEG-017)."""
from io import BytesIO
import unittest
from zipfile import ZipFile

from tests.fixtures import try_import

importar_mod = try_import("backend.services.importar")
openpyxl_mod = try_import("openpyxl")
docx_mod = try_import("docx")


@unittest.skipUnless(
    importar_mod is not None and openpyxl_mod is not None,
    "Pendiente: backend/services/importar.py y openpyxl",
)
class TestSeguridadImportacion(unittest.TestCase):
    """Valida protecciones contra archivos malformados, macros, DDE y XML bombs."""

    def _make_xlsx(self, setup_fn) -> bytes:
        wb = openpyxl_mod.Workbook()
        setup_fn(wb.active)
        buf = BytesIO()
        wb.save(buf)
        return buf.getvalue()

    def test_rechaza_macros_vbaproject_bin(self):
        raw = self._make_xlsx(lambda ws: ws.append(["A", 1]))
        injected = BytesIO()
        with ZipFile(BytesIO(raw)) as zin, ZipFile(injected, "w") as zout:
            for item in zin.infolist():
                zout.writestr(item, zin.read(item.filename))
            zout.writestr("xl/vbaProject.bin", b"fake-macro")
        with self.assertRaises(importar_mod.UploadError):
            importar_mod.import_xlsx("con_macros.xlsx", injected.getvalue())

    def test_rechaza_extension_invalida_archivo_vacio_y_zip_corrupto(self):
        for name, data in (("datos.csv", b"a,b"), ("vacio.xlsx", b""), ("roto.xlsx", b"no-zip")):
            with self.subTest(name=name):
                with self.assertRaises(importar_mod.UploadError):
                    importar_mod.import_xlsx(name, data)

    def test_rechaza_zip_con_tamano_descomprimido_excesivo(self):
        raw = self._make_xlsx(lambda ws: ws.append(["A", 1]))
        bomb = BytesIO()
        with ZipFile(BytesIO(raw)) as zin, ZipFile(bomb, "w") as zout:
            for item in zin.infolist():
                zout.writestr(item, zin.read(item.filename))
            zout.writestr("xl/extra.xml", b"x" * (33 * 1024 * 1024))
        with self.assertRaises(importar_mod.UploadError):
            importar_mod.import_xlsx("grande.xlsx", bomb.getvalue())

    def test_import_xlsx_no_guarda_formula_dde_seg_010(self):
        raw = self._make_xlsx(lambda ws: ws.__setitem__("A2", "=cmd|'/C calc'!A0"))
        book, _ = importar_mod.import_xlsx("dde.xlsx", raw)
        self.assertEqual(book.formulas.get("Sheet", {}), {})

    def test_import_xlsx_rechaza_doctype_entity_xml_seg_012(self):
        raw = self._make_xlsx(lambda ws: ws.__setitem__("A1", "hola"))
        xxe_zip = BytesIO()
        with ZipFile(BytesIO(raw)) as zin, ZipFile(xxe_zip, "w") as zout:
            for item in zin.infolist():
                content = zin.read(item.filename)
                if item.filename == "xl/worksheets/sheet1.xml":
                    content = (
                        b'<?xml version="1.0"?>'
                        b'<!DOCTYPE x [<!ENTITY test "EXPANDED">]>'
                        b'<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
                        b'<sheetData><row r="1"><c r="A1" t="inlineStr"><is><t>&test;</t></is></c></row></sheetData>'
                        b'</worksheet>'
                    )
                zout.writestr(item, content)
        with self.assertRaises(importar_mod.UploadError):
            importar_mod.import_xlsx("entidad.xlsx", xxe_zip.getvalue())

    def test_import_xlsx_sanitiza_ruta_en_nombre_archivo_seg_017(self):
        raw = self._make_xlsx(lambda ws: ws.__setitem__("A1", "ok"))
        _, summary = importar_mod.import_xlsx("../../secreto.xlsx", raw)
        self.assertEqual(summary["filename"], "secreto.xlsx")
        self.assertNotIn("..", summary["speech"])

    def test_import_xlsx_hoja_dispersa_rapida_seg_012(self):
        import time
        raw = self._make_xlsx(lambda ws: ws.__setitem__("Z9999", 1))
        t0 = time.perf_counter()
        _, summary = importar_mod.import_xlsx("dispersa.xlsx", raw)
        self.assertLess(time.perf_counter() - t0, 0.5)
        self.assertEqual(summary["skipped"], 1)


if __name__ == "__main__":
    unittest.main()
