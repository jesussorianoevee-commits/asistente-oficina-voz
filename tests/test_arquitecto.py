"""Pruebas de contrato, casos límite y dictado literal para Arquitecto."""
import unittest

from tests.fixtures import (
    LITERAL_DICTATION_PAYLOADS,
    load_contract_examples,
    make_command_request,
    try_import,
)

arquitecto_mod = try_import("backend.agents.arquitecto")


class TestArquitectoContrato(unittest.TestCase):
    """Invariantes del contrato Escucha -> Arquitecto -> Constructor."""

    def test_clarify_no_emite_operaciones_y_trae_pregunta(self):
        clarifies = [
            s for s in load_contract_examples()
            if s["to_constructor"]["decision"] == "clarify"
        ]
        self.assertTrue(clarifies, "Debe existir al menos un escenario clarify")
        for scenario in clarifies:
            co = scenario["to_constructor"]
            with self.subTest(scenario=scenario["name"]):
                self.assertEqual(co["operations"], [])
                self.assertIsInstance(co["question"], str)
                self.assertTrue(co["question"].strip())

    def test_execute_emite_operaciones_sin_pregunta(self):
        executes = [
            s for s in load_contract_examples()
            if s["to_constructor"]["decision"] == "execute"
        ]
        self.assertTrue(executes)
        for scenario in executes:
            co = scenario["to_constructor"]
            with self.subTest(scenario=scenario["name"]):
                self.assertIsNone(co["question"])
                self.assertTrue(co["operations"])


@unittest.skipUnless(arquitecto_mod is not None, "Pendiente: backend/agents/arquitecto.py")
class TestArquitectoSeguridadYCasosLimite(unittest.TestCase):
    """Regresiones para el planificador al integrarse backend/agents/arquitecto.py."""

    def _call_arquitecto(self, payload: dict):
        fn = getattr(arquitecto_mod, "planear", None) or getattr(arquitecto_mod, "plan", None)
        if fn is None:
            self.skipTest("Arquitecto aún no expone planear() ni plan()")
        return fn(payload)

    def test_dictado_siempre_es_texto_literal_nunca_comando_ni_formula(self):
        for text in LITERAL_DICTATION_PAYLOADS:
            msg = {
                **make_command_request(mode="dictation", transcript=text),
                "locale": "es-MX",
            }
            with self.subTest(transcript=text):
                plan = self._call_arquitecto(msg)
                self.assertEqual(plan["decision"], "execute")
                self.assertEqual(len(plan["operations"]), 1)
                op = plan["operations"][0]
                self.assertEqual(op["op"], "set_cell")
                self.assertTrue(op["args"].get("literal"))
                self.assertEqual(op["args"]["value"], text)

    def test_comando_ambiguo_pide_aclaracion(self):
        msg = {
            **make_command_request(mode="command", transcript="Cambia la meta"),
            "locale": "es-MX",
        }
        plan = self._call_arquitecto(msg)
        self.assertEqual(plan["decision"], "clarify")
        self.assertEqual(plan["operations"], [])
        self.assertTrue(plan["question"])

    def test_transcripcion_vacia_pide_aclaracion(self):
        msg = {
            **make_command_request(mode="command", transcript="   "),
            "locale": "es-MX",
        }
        plan = self._call_arquitecto(msg)
        self.assertEqual(plan["decision"], "clarify")
        self.assertEqual(plan["operations"], [])


if __name__ == "__main__":
    unittest.main()
