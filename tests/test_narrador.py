"""Pruebas de contrato y privacidad para el agente Narrador."""
import unittest

from tests.fixtures import load_contract_examples, try_import

narrador_mod = try_import("backend.agents.narrador")


class TestNarradorContrato(unittest.TestCase):
    """Invariantes del contrato Constructor -> Narrador -> Frontend."""

    def test_narrador_elimina_session_id_y_solo_agrega_speech(self):
        for scenario in load_contract_examples():
            cn = scenario["from_constructor"]
            fe = scenario["to_frontend"]
            with self.subTest(scenario=scenario["name"]):
                self.assertNotIn("session_id", fe)
                self.assertIsInstance(fe["speech"], str)
                self.assertTrue(fe["speech"].strip())
                expected = {k: v for k, v in cn.items() if k != "session_id"}
                actual = {k: v for k, v in fe.items() if k != "speech"}
                self.assertEqual(actual, expected)

    def test_narrador_lee_la_pregunta_en_needs_clarification(self):
        for scenario in load_contract_examples():
            cn = scenario["from_constructor"]
            fe = scenario["to_frontend"]
            if cn["status"] == "needs_clarification":
                with self.subTest(scenario=scenario["name"]):
                    self.assertIn(cn["question"], fe["speech"])

    def test_narrador_no_filtra_session_id_dentro_de_speech(self):
        for scenario in load_contract_examples():
            sid = scenario["from_constructor"]["session_id"]
            with self.subTest(scenario=scenario["name"]):
                self.assertNotIn(sid, scenario["to_frontend"]["speech"])


@unittest.skipUnless(narrador_mod is not None, "Pendiente: backend/agents/narrador.py")
class TestNarradorPrivacidad(unittest.TestCase):
    """Regresiones al integrarse backend/agents/narrador.py."""

    def _call_narrador(self, payload: dict):
        fn = getattr(narrador_mod, "narrar", None) or getattr(narrador_mod, "narrate", None)
        if fn is None:
            self.skipTest("Narrador aún no expone narrar() ni narrate()")
        return fn(payload)

    def test_no_expone_session_id_ni_datos_de_otra_sesion(self):
        example = load_contract_examples()[0]["from_constructor"]
        secret_session = "ses-privada-999"
        payload = {**example, "session_id": secret_session}
        out = self._call_narrador(payload)
        self.assertNotIn("session_id", out)
        self.assertNotIn(secret_session, out["speech"])
        self.assertIn("110", out["speech"])


if __name__ == "__main__":
    unittest.main()
