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
    """Regresiones contra backend/agents/narrador.py real."""

    def test_no_expone_session_id_ni_datos_ajenos(self):
        example = load_contract_examples()[0]["from_constructor"]
        speech = narrador_mod.narrate(
            example["changes"],
            example["results"],
            example["artifacts"],
            [],
            example["active"],
            value=110,
            edited=True,
        )
        self.assertIsInstance(speech, str)
        self.assertIn("110", speech)
        self.assertNotIn(example["session_id"], speech)


if __name__ == "__main__":
    unittest.main()
