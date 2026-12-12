"""Pruebas de aislamiento de sesiones, cuentas SQLite y descargas (SEG-002)."""
import os
import tempfile
import unittest

from tests.fixtures import load_contract_examples, try_import

memoria_mod = try_import("backend.services.memoria")
cuentas_mod = try_import("backend.services.cuentas")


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


@unittest.skipUnless(memoria_mod is not None, "Pendiente: backend/services/memoria.py")
class TestAislamientoSesionesYDescargas(unittest.TestCase):
    """Regresiones SEG-002 contra Memory real."""

    def test_download_exige_sesion_duena_y_rechaza_traversal(self):
        mem = memoria_mod.Memory()
        sid_a = mem.create(None, demo=True)
        sid_b = mem.create(None, demo=True)
        self.assertNotEqual(sid_a, sid_b)
        self.assertGreaterEqual(len(sid_a), 32)

        body, status = mem.command({
            "schema_version": 1, "request_id": "exp-1", "session_id": sid_a,
            "expected_revision": 0, "mode": "command", "transcript": "Exporta a Excel",
        }, sid_a)
        self.assertEqual(status, 200)
        file_id = body["artifacts"][0]["file_id"]
        self.assertGreaterEqual(len(file_id), 24)

        self.assertIsNotNone(mem.download(sid_a, file_id))
        self.assertIsNone(mem.download(sid_b, file_id))
        for bad_id in ("../config.py", "..\\..\\etc\\passwd", "a/b/c"):
            self.assertIsNone(mem.download(sid_a, bad_id))


@unittest.skipUnless(cuentas_mod is not None, "Pendiente: backend/services/cuentas.py")
class TestAislamientoCuentasSQLite(unittest.TestCase):
    """Verifica aislamiento de archivos entre cuentas y almacenamiento con hash."""

    def test_token_guardado_como_hash_y_archivos_aislados_por_cuenta(self):
        with tempfile.TemporaryDirectory() as tmp:
            db_path = os.path.join(tmp, "cuentas.db")
            acc = cuentas_mod.Accounts(path=db_path)
            tok_a = acc.create()
            tok_b = acc.create()
            self.assertIsNotNone(tok_a)
            self.assertIsNotNone(tok_b)
            self.assertNotEqual(tok_a, tok_b)

            acc.save_file(tok_a, "secreto.xlsx", b"PK-A")
            files_a = acc.files(tok_a)
            self.assertEqual(len(files_a), 1)
            fid = files_a[0]["id"]

            # La cuenta B no puede listar ni leer el archivo de la cuenta A
            self.assertEqual(acc.files(tok_b), [])
            self.assertIsNone(acc.file(tok_b, fid))
            self.assertEqual(acc.file(tok_a, fid), ("secreto.xlsx", b"PK-A"))

            # El token en claro nunca aparece guardado en SQLite
            with open(db_path, "rb") as fh:
                raw_db = fh.read()
            self.assertNotIn(tok_a.encode(), raw_db)
            self.assertNotIn(tok_b.encode(), raw_db)


if __name__ == "__main__":
    unittest.main()
