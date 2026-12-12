"""Pruebas de contrato, casos límite y dictado literal para Arquitecto."""
import unittest

from tests.fixtures import (
    LITERAL_DICTATION_PAYLOADS,
    load_contract_examples,
    try_import,
)

arquitecto_mod = try_import("backend.agents.arquitecto")
constructor_mod = try_import("backend.agents.constructor")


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


@unittest.skipUnless(
    arquitecto_mod is not None and constructor_mod is not None,
    "Pendiente: backend/agents/arquitecto.py y constructor.py",
)
class TestArquitectoSeguridadYCasosLimite(unittest.TestCase):
    """Regresiones para el planificador real (arquitecto.plan)."""

    def setUp(self):
        self.book = constructor_mod.demo_workbook()

    def test_dictado_siempre_es_texto_literal_nunca_comando_ni_formula(self):
        for text in LITERAL_DICTATION_PAYLOADS:
            with self.subTest(transcript=text):
                operations, question = arquitecto_mod.plan(
                    text, "dictation", self.book.active, self.book.sheets
                )
                self.assertIsNone(question)
                self.assertEqual(len(operations), 1)
                op = operations[0]
                self.assertEqual(op["op"], "set_cell")
                self.assertTrue(op["args"].get("literal"))
                self.assertEqual(op["args"]["value"], text)

    def test_comando_ambiguo_pide_aclaracion(self):
        operations, question = arquitecto_mod.plan(
            "Cambia la meta", "command", self.book.active, self.book.sheets
        )
        self.assertEqual(operations, [])
        self.assertIsInstance(question, str)
        self.assertTrue(question.strip())

    def test_transcripcion_vacia_pide_aclaracion(self):
        operations, question = arquitecto_mod.plan(
            "   ", "command", self.book.active, self.book.sheets
        )
        self.assertEqual(operations, [])
        self.assertIsInstance(question, str)
        self.assertTrue(question.strip())


if __name__ == "__main__":
    unittest.main()
