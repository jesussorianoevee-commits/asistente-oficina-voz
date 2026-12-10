"""Pruebas de contrato y validación defensiva para el agente Escucha."""
import unittest

from tests.fixtures import (
    MAX_TEXT_LEN,
    load_contract_examples,
    make_command_request,
    try_import,
)

escucha_mod = try_import("backend.agents.escucha")


class TestEscuchaContrato(unittest.TestCase):
    """Invariantes del contrato Frontend -> Escucha -> Arquitecto."""

    def test_escucha_solo_agrega_locale_es_mx_y_contexto_opcional(self):
        for scenario in load_contract_examples():
            fr = scenario["frontend_request"]
            ar = scenario["to_arquitecto"]
            with self.subTest(scenario=scenario["name"]):
                without_ctx = {k: v for k, v in ar.items() if k != "context"}
                self.assertEqual(without_ctx, {**fr, "locale": "es-MX"})
                if "context" in ar and ar["context"] is not None:
                    self.assertEqual(set(ar["context"]), {"last_question", "last_transcript"})

    def test_escucha_preserva_mode_y_transcript_sin_alterar(self):
        for scenario in load_contract_examples():
            fr = scenario["frontend_request"]
            ar = scenario["to_arquitecto"]
            with self.subTest(scenario=scenario["name"]):
                self.assertEqual(ar["mode"], fr["mode"])
                self.assertEqual(ar["transcript"], fr["transcript"])
                self.assertLessEqual(len(ar["transcript"]), MAX_TEXT_LEN)


@unittest.skipUnless(escucha_mod is not None, "Pendiente: backend/agents/escucha.py")
class TestEscuchaSeguridad(unittest.TestCase):
    """Regresiones defensivas al integrarse backend/agents/escucha.py (SEG-004)."""

    def _call_escucha(self, payload: dict):
        fn = getattr(escucha_mod, "procesar", None) or getattr(escucha_mod, "handle", None)
        if fn is None:
            self.skipTest("Escucha aún no expone procesar() ni handle()")
        return fn(payload)

    def test_agrega_locale_por_defecto(self):
        req = make_command_request(expected_revision=1)
        out = self._call_escucha(req)
        self.assertEqual(out["locale"], "es-MX")
        self.assertEqual(out["request_id"], req["request_id"])
        self.assertEqual(out["session_id"], req["session_id"])

    def test_rechaza_transcript_mayor_al_limite(self):
        req = make_command_request(transcript="a" * (MAX_TEXT_LEN + 1))
        with self.assertRaises((ValueError, KeyError)):
            self._call_escucha(req)

    def test_rechaza_mode_invalido(self):
        req = make_command_request(mode="admin_shell")
        with self.assertRaises((ValueError, KeyError)):
            self._call_escucha(req)


if __name__ == "__main__":
    unittest.main()
