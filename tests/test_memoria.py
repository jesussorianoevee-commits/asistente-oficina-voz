"""Pruebas de aislamiento de sesiones y autorización de descargas (SEG-002)."""
import unittest

from tests.fixtures import load_contract_examples, try_import

memoria_mod = try_import("backend.services.memoria")
archivos_mod = try_import("backend.services.archivos")


class TestArtifactsContrato(unittest.TestCase):
    """Invariantes de contrato para los artifacts exportados."""

    def test_artifacts_tienen_estructura_y_url_relativa_segura(self):
        artifacts = [
            artifact
            for scenario in load_contract_examples()
            for artifact in scenario["from_constructor"]["artifacts"]
        ]
        self.assertTrue(artifacts, "Debe existir al menos un ejemplo con artifacts")
        for art in artifacts:
            with self.subTest(file_id=art["file_id"]):
                self.assertIn(art["format"], ("xlsx", "docx"))
                self.assertTrue(art["download_url"].startswith("/api/files/"))
                self.assertNotIn("..", art["filename"])
                self.assertNotIn("/", art["filename"])
                self.assertNotIn("\\", art["filename"])


@unittest.skipUnless(
    memoria_mod is not None and archivos_mod is not None,
    "Pendiente: backend/services/memoria.py y backend/services/archivos.py",
)
class TestAislamientoSesionesYDescargas(unittest.TestCase):
    """Regresiones SEG-002 al integrarse los servicios de sesión y archivos."""

    def test_file_id_no_es_secuencial_y_exige_dueno(self):
        guardar = getattr(archivos_mod, "guardar_archivo", None)
        obtener = getattr(archivos_mod, "obtener_archivo", None)
        if guardar is None or obtener is None:
            self.skipTest("archivos.py aún no expone guardar_archivo / obtener_archivo")

        a1 = guardar(session_id="ses-a", data=b"demo-a", fmt="xlsx", revision=1)
        a2 = guardar(session_id="ses-b", data=b"demo-b", fmt="xlsx", revision=1)

        self.assertNotEqual(a1["file_id"], a2["file_id"])
        self.assertGreaterEqual(len(a1["file_id"]), 16)

        # La sesión B nunca puede leer un archivo generado por la sesión A
        with self.assertRaises(PermissionError):
            obtener(file_id=a1["file_id"], session_id="ses-b")

    def test_rechaza_path_traversal_en_file_id(self):
        obtener = getattr(archivos_mod, "obtener_archivo", None)
        if obtener is None:
            self.skipTest("archivos.py aún no expone obtener_archivo")

        for bad_id in ("../config.py", "..\\..\\etc\\passwd", "a/b/c"):
            with self.subTest(bad_id=bad_id):
                with self.assertRaises((PermissionError, ValueError, FileNotFoundError)):
                    obtener(file_id=bad_id, session_id="ses-a")


if __name__ == "__main__":
    unittest.main()
