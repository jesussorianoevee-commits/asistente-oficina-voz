"""Caso de prueba principal del Deskathon (Hito 1 y §6 del documento maestro).

Escenario oficial de demo (datos ficticios):
- Ventas: Centro = 120, Norte = 90
- Presupuesto inicial: Centro = 100, Norte = 80  -> Desviación Centro = +20
- Corrección por voz: cambiar meta de Centro a 110 -> Desviación Centro = +10
- Verificación: sesión, XLSX descargado y DOCX (cuando esté integrado) coinciden en +10.
"""
import io
import json
import unittest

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
            self.skipTest("contracts/datos-demo.json aún no existe en esta rama")
        data = json.loads(demo_path.read_text(encoding="utf-8"))
        self.assertEqual(data["build_report_esperado"]["valores"]["D2"], DEMO_EXPECTED["centro_desviacion_inicial"])
        self.assertEqual(data["build_report_esperado"]["valores"]["D3"], DEMO_EXPECTED["norte_desviacion"])
        self.assertEqual(
            data["build_report_esperado"]["tras_corregir_meta_centro_a_110"]["D2"],
            DEMO_EXPECTED["centro_desviacion_corregida"],
        )


@unittest.skipUnless(app_mod is not None, "Pendiente: backend/app.py (Hito 1 HTTP)")
class TestFlujoDemoHTTP(unittest.TestCase):
    """Pruebas de integración HTTP de extremo a extremo contra Flask test client."""

    def setUp(self):
        flask_app = getattr(app_mod, "app", None)
        if flask_app is None and hasattr(app_mod, "create_app"):
            flask_app = app_mod.create_app()
        if flask_app is None:
            self.skipTest("backend/app.py aún no expone app ni create_app()")
        flask_app.testing = True
        self.client = flask_app.test_client()

    def _create_session(self, client=None) -> tuple:
        cli = client or self.client
        resp = cli.post("/api/sessions", json={"demo": True})
        if resp.status_code == 404:
            self.skipTest("Endpoint POST /api/sessions aún no disponible")
        self.assertIn(resp.status_code, (200, 201))
        self.assertEqual(resp.headers.get("Cache-Control"), "no-store")
        data = resp.get_json()
        return data["session_id"], data.get("revision", 0)

    def test_hito_1_comando_cambio_narracion_y_export_xlsx(self):
        sid, rev = self._create_session()

        # 1. Generar análisis por sucursal
        r0 = self.client.post(
            "/api/commands",
            json=make_command_request(
                request_id="demo-hito1-000",
                session_id=sid,
                expected_revision=rev,
                transcript="Compara ventas contra presupuesto por sucursal",
            ),
        )
        self.assertEqual(r0.status_code, 200)
        body0 = r0.get_json()
        self.assertEqual(body0["status"], "ok")
        self.assertNotIn("session_id", body0)

        # 2. Cambiar meta de Centro a 110 -> desviación +10
        r1 = self.client.post(
            "/api/commands",
            json=make_command_request(
                request_id="demo-hito1-001",
                session_id=sid,
                expected_revision=body0["revision"],
                transcript="Cambia la meta de Centro a ciento diez",
            ),
        )
        self.assertEqual(r1.status_code, 200)
        body1 = r1.get_json()
        self.assertEqual(body1["status"], "ok")
        self.assertNotIn("session_id", body1)
        self.assertEqual(body1["revision"], body0["revision"] + 1)
        self.assertTrue(body1["speech"].strip())

        # 3. Idempotencia: repetir request_id no modifica la revisión
        r1_dup = self.client.post(
            "/api/commands",
            json=make_command_request(
                request_id="demo-hito1-001",
                session_id=sid,
                expected_revision=body0["revision"],
                transcript="Cambia la meta de Centro a ciento diez",
            ),
        )
        self.assertEqual(r1_dup.status_code, 200)
        self.assertEqual(r1_dup.get_json()["revision"], body1["revision"])

        # 4. Exportar XLSX y descargar desde la sesión dueña
        r2 = self.client.post(
            "/api/commands",
            json=make_command_request(
                request_id="demo-hito1-002",
                session_id=sid,
                expected_revision=body1["revision"],
                transcript="Expórtame el Excel",
            ),
        )
        self.assertEqual(r2.status_code, 200)
        body2 = r2.get_json()
        self.assertEqual(body2["status"], "ok")
        self.assertEqual(len(body2["artifacts"]), 1)
        download_url = body2["artifacts"][0]["download_url"]

        dl = self.client.get(download_url)
        self.assertEqual(dl.status_code, 200)
        if openpyxl_mod is not None:
            wb = openpyxl_mod.load_workbook(io.BytesIO(dl.data), data_only=False)
            self.assertTrue(wb.sheetnames)

        # 5. Aislamiento: un cliente con otra sesión no puede descargar el archivo (SEG-002)
        other_client = self.client.application.test_client()
        self._create_session(other_client)
        dl_other = other_client.get(download_url)
        self.assertIn(dl_other.status_code, (403, 404))

    def test_rechaza_transcript_excesivo_con_bad_request(self):
        sid, rev = self._create_session()
        resp = self.client.post(
            "/api/commands",
            json=make_command_request(
                request_id="demo-sec-oversize",
                session_id=sid,
                expected_revision=rev,
                transcript="x" * (MAX_TEXT_LEN + 50),
            ),
        )
        self.assertEqual(resp.status_code, 400)
        body = resp.get_json()
        self.assertEqual(body["status"], "error")
        self.assertEqual(body["error"]["code"], "BAD_REQUEST")


if __name__ == "__main__":
    unittest.main()
