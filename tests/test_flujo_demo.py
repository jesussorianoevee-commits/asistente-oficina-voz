"""Pruebas de flujo completo HTTP, aislamiento de cuentas y seguridad web."""
import io
import json
import os
import tempfile
import unittest
from unittest.mock import patch

from tests.fixtures import (
    CONTRACTS_DIR,
    DEMO_EXPECTED,
    DEMO_WORKBOOK_DATA,
    MAX_TEXT_LEN,
    make_command_request,
    try_import,
)

app_mod = try_import("backend.app")
openpyxl_mod = try_import("openpyxl")
docx_mod = try_import("docx")


class TestDatosCasoDemo(unittest.TestCase):
    """Comprueba la consistencia matemática del conjunto de datos ficticios."""

    def test_desviacion_inicial_y_corregida_de_centro(self):
        ventas = dict(DEMO_WORKBOOK_DATA["Ventas"][1:])
        presupuesto = dict(DEMO_WORKBOOK_DATA["Presupuesto"][1:])
        self.assertEqual(ventas["Centro"] - presupuesto["Centro"], DEMO_EXPECTED["centro_desviacion_inicial"])
        self.assertEqual(ventas["Norte"] - presupuesto["Norte"], DEMO_EXPECTED["norte_desviacion"])
        presupuesto["Centro"] = DEMO_EXPECTED["centro_meta_corregida"]
        self.assertEqual(ventas["Centro"] - presupuesto["Centro"], DEMO_EXPECTED["centro_desviacion_corregida"])

    def test_coincide_con_contracts_datos_demo_json(self):
        demo_path = CONTRACTS_DIR / "datos-demo.json"
        if not demo_path.exists():
            self.skipTest("contracts/datos-demo.json aún no existe")
        data = json.loads(demo_path.read_text(encoding="utf-8"))
        self.assertEqual(data["build_report_esperado"]["valores"]["D2"], DEMO_EXPECTED["centro_desviacion_inicial"])
        self.assertEqual(data["build_report_esperado"]["valores"]["D3"], DEMO_EXPECTED["norte_desviacion"])
        self.assertEqual(
            data["build_report_esperado"]["tras_corregir_meta_centro_a_110"]["D2"],
            DEMO_EXPECTED["centro_desviacion_corregida"],
        )


@unittest.skipUnless(app_mod is not None, "Pendiente: backend/app.py y Flask")
class TestFlujoDemoHTTP(unittest.TestCase):
    """Pruebas de integración HTTP de extremo a extremo contra Flask test client."""

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        env = patch.dict(os.environ, GROQ_API_KEY="", OFICINA_DB=os.path.join(temp.name, "test.db"))
        env.start()
        self.addCleanup(env.stop)
        flask_app = app_mod.create_app()
        flask_app.testing = True
        self.app = flask_app
        self.client = flask_app.test_client()

    def _create_session(self, client=None) -> tuple:
        cli = client or self.client
        resp = cli.post("/api/sessions", json={"demo": True})
        self.assertEqual(resp.status_code, 201)
        self.assertEqual(resp.headers.get("Cache-Control"), "no-store")
        data = resp.get_json()
        return data["session_id"], data.get("revision", 0)

    def test_hito_1_demo_xlsx_y_docx_misma_revision_y_aislamiento(self):
        sid, rev = self._create_session()

        r0 = self.client.post("/api/commands", json=make_command_request(
            request_id="demo-0", session_id=sid, expected_revision=rev,
            transcript="Compara ventas contra presupuesto por sucursal",
        ))
        self.assertEqual(r0.status_code, 200)
        b0 = r0.get_json()
        self.assertNotIn("session_id", b0)

        r1 = self.client.post("/api/commands", json=make_command_request(
            request_id="demo-1", session_id=sid, expected_revision=b0["revision"],
            transcript="Cambia la meta de Centro a ciento diez",
        ))
        self.assertEqual(r1.status_code, 200)
        b1 = r1.get_json()
        self.assertEqual(b1["revision"], b0["revision"] + 1)
        self.assertEqual(b1["results"][0]["value"], 10)

        # Idempotencia: repetir request_id devuelve misma respuesta sin subir revisión
        r1_dup = self.client.post("/api/commands", json=make_command_request(
            request_id="demo-1", session_id=sid, expected_revision=b0["revision"],
            transcript="Cambia la meta de Centro a ciento diez",
        ))
        self.assertEqual(r1_dup.get_json()["revision"], b1["revision"])

        # Exportar Excel y Word de la misma revisión
        r2 = self.client.post("/api/commands", json=make_command_request(
            request_id="demo-2", session_id=sid, expected_revision=b1["revision"],
            transcript="Exporta a Excel y Word",
        ))
        self.assertEqual(r2.status_code, 200)
        b2 = r2.get_json()
        self.assertEqual(len(b2["artifacts"]), 2)
        xlsx_art = next(a for a in b2["artifacts"] if a["format"] == "xlsx")
        docx_art = next(a for a in b2["artifacts"] if a["format"] == "docx")
        self.assertEqual(xlsx_art["revision"], docx_art["revision"])

        dl_x = self.client.get(xlsx_art["download_url"])
        dl_w = self.client.get(docx_art["download_url"])
        self.assertEqual(dl_x.status_code, 200)
        self.assertEqual(dl_w.status_code, 200)
        if openpyxl_mod is not None:
            wb = openpyxl_mod.load_workbook(io.BytesIO(dl_x.data), data_only=True)
            self.assertEqual(wb["Resumen"]["D2"].value, 10)
        if docx_mod is not None:
            doc = docx_mod.Document(io.BytesIO(dl_w.data))
            self.assertEqual(doc.tables[0].rows[1].cells[3].text, "+10")

        # Otra sesión no puede descargar ni usar session_id ajeno
        other = self.app.test_client()
        self._create_session(other)
        self.assertIn(other.get(xlsx_art["download_url"]).status_code, (403, 404))
        forbid = other.post("/api/commands", json=make_command_request(
            request_id="hijack", session_id=sid, expected_revision=b1["revision"],
            transcript="Describe el libro",
        ))
        self.assertEqual(forbid.status_code, 403)

    def test_rechaza_transcript_excesivo_con_bad_request(self):
        sid, rev = self._create_session()
        resp = self.client.post("/api/commands", json=make_command_request(
            request_id="demo-oversize", session_id=sid, expected_revision=rev,
            transcript="x" * (MAX_TEXT_LEN + 50),
        ))
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(resp.get_json()["error"]["code"], "BAD_REQUEST")


@unittest.skipUnless(app_mod is not None, "Pendiente: backend/app.py y Flask")
class TestSeguridadHTTP(unittest.TestCase):
    """Regresiones SEG-013 y SEG-015 sobre cookies, proxy y cabeceras HTTP."""

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        env = patch.dict(os.environ, GROQ_API_KEY="", OFICINA_DB=os.path.join(temp.name, "sec.db"))
        env.start()
        self.addCleanup(env.stop)
        self.app = app_mod.create_app()
        self.client = self.app.test_client()

    def test_cookies_llevan_httponly_y_samesite_strict(self):
        r1 = self.client.post("/api/sessions", json={"demo": True})
        r2 = self.client.post("/api/account")
        for resp in (r1, r2):
            cookie = resp.headers.get("Set-Cookie", "")
            self.assertIn("HttpOnly", cookie)
            self.assertIn("SameSite=Strict", cookie)

    def test_cookie_secure_tras_proxy_https_seg_013(self):
        resp = self.client.post("/api/sessions", json={"demo": True}, headers={"X-Forwarded-Proto": "https"})
        self.assertIn("Secure", resp.headers.get("Set-Cookie", ""))

    def test_cabeceras_seguridad_basicas_seg_013(self):
        resp = self.client.get("/")
        resp.close()
        self.assertEqual(resp.headers.get("X-Content-Type-Options"), "nosniff")
        self.assertEqual(resp.headers.get("X-Frame-Options"), "DENY")
        self.assertEqual(resp.headers.get("Referrer-Policy"), "no-referrer")
        self.assertIn("default-src 'self'", resp.headers.get("Content-Security-Policy", ""))

    def test_404_api_devuelve_json_no_html_seg_015(self):
        resp = self.client.get("/api/workbook")
        self.assertEqual(resp.status_code, 404)
        self.assertIn("error", resp.get_json())

    def test_sesiones_evictan_antiguas_sin_bloquear_app_seg_015(self):
        for _ in range(70):
            r = self.app.test_client().post("/api/sessions", json={"demo": False})
            self.assertEqual(r.status_code, 201)

    def test_reintento_idempotente_no_duplica_en_cuenta_ni_olvido_seg_014_y_015(self):
        self.client.post("/api/account")
        sid = self.client.post("/api/sessions", json={"demo": True}).get_json()["session_id"]
        for _ in range(3):
            r = self.client.post("/api/commands", json=make_command_request(
                request_id="idem-1", session_id=sid, expected_revision=0, transcript="Exporta a Excel",
            ))
            self.assertEqual(r.status_code, 200)
        self.assertEqual(len(self.client.get("/api/account/files").get_json()["files"]), 1)

        # Borrar datos de cuenta en equipo compartido
        del_resp = self.client.delete("/api/account")
        self.assertEqual(del_resp.status_code, 200)
        self.assertTrue(del_resp.get_json()["deleted"])
        self.assertEqual(self.client.get("/api/account/files").status_code, 404)


if __name__ == "__main__":
    unittest.main()
