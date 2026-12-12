"""Pruebas de contrato JSON v1, seguridad de fórmulas y escaneo de secretos.

Estas pruebas no dependen de que backend/ o frontend/ existan todavía: validan
desde el Día 1 las invariantes del contrato, los controles defensivos de
docs/seguridad.md y la ausencia de credenciales en el repositorio.
"""
import re
import unittest

from tests.fixtures import (
    MALICIOUS_FORMULAS,
    REPO_ROOT,
    is_safe_formula,
    is_valid_cell,
    load_contract_checker,
    load_contract_examples,
)

# Patrones de credenciales reales que jamás deben aparecer en el repositorio
SECRET_PATTERNS = [
    ("OpenAI/Anthropic key", re.compile(r"\bsk-(?:proj-|ant-)?[A-Za-z0-9_-]{20,}\b")),
    ("Google API key", re.compile(r"\bAIza[0-9A-Za-z_-]{35}\b")),
    ("GitHub token", re.compile(r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{36}\b")),
    ("AWS Access Key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("Private Key block", re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----")),
]

IGNORED_DIRS = {".git", "__pycache__", ".pytest_cache", "node_modules", ".venv", "venv"}


class TestContratoEjemplos(unittest.TestCase):
    """Valida los escenarios oficiales del contrato y sus invariantes defensivas."""

    def setUp(self):
        self.examples = load_contract_examples()
        self.checker = load_contract_checker()

    def test_todos_los_escenarios_pasan_validador_oficial(self):
        self.assertGreaterEqual(len(self.examples), 6)
        for scenario in self.examples:
            with self.subTest(scenario=scenario["name"]):
                self.checker.check(scenario)

    def test_to_frontend_nunca_expone_session_id(self):
        for scenario in self.examples:
            with self.subTest(scenario=scenario["name"]):
                self.assertNotIn("session_id", scenario["to_frontend"])

    def test_error_y_clarify_no_modifican_estado_ni_revision(self):
        for scenario in self.examples:
            cn = scenario["from_constructor"]
            if cn["status"] in ("error", "needs_clarification"):
                with self.subTest(scenario=scenario["name"]):
                    self.assertEqual(cn["changes"], [])
                    self.assertEqual(cn["revision"], scenario["revision_before"])

    def test_revision_nunca_decrece(self):
        for scenario in self.examples:
            with self.subTest(scenario=scenario["name"]):
                self.assertGreaterEqual(
                    scenario["from_constructor"]["revision"],
                    scenario["revision_before"],
                )

    def test_dictado_literal_en_ejemplos_no_usa_set_formula(self):
        dictation_cases = [
            s for s in self.examples if s["frontend_request"]["mode"] == "dictation"
        ]
        self.assertTrue(dictation_cases, "Debe existir al menos un ejemplo de dictado")
        for scenario in dictation_cases:
            for op in scenario["to_constructor"]["operations"]:
                self.assertEqual(op["op"], "set_cell")
                self.assertTrue(op["args"].get("literal"), f"{scenario['name']} requiere literal=True")


class TestSeguridadFormulas(unittest.TestCase):
    """Regresión SEG-001 y SEG-004: validación estricta de fórmulas y celdas A1."""

    def test_formulas_validas_lista_blanca(self):
        valid_formulas = [
            "=B2-C2",
            "=SUM(Ventas!B2:B3)",
            "=AVERAGE(B2:B10)",
            "=IF(D2>=0,1,0)",
            "=MAX(B2:B5)-MIN(B2:B5)",
            "=COUNT(B2:B10)",
            "=VLOOKUP(A2,Presupuesto!A2:B10,2,0)",
        ]
        for formula in valid_formulas:
            with self.subTest(formula=formula):
                self.assertTrue(is_safe_formula(formula))

    def test_formulas_maliciosas_rechazadas(self):
        for formula in MALICIOUS_FORMULAS:
            with self.subTest(formula=formula):
                self.assertFalse(
                    is_safe_formula(formula),
                    f"Vector inseguro aceptado: {formula!r}",
                )

    def test_formulas_en_espanol_rechazadas_en_xlsx(self):
        # openpyxl requiere funciones en inglés (SUM, no SUMA) y '=' inicial en contrato
        self.assertFalse(is_safe_formula("=SUMA(A1:A3)"))
        self.assertFalse(is_safe_formula("=PROMEDIO(A1:A3)"))
        self.assertFalse(is_safe_formula("SUM(A1:A3)"))

    def test_validacion_celdas_a1_y_limites_anti_dos(self):
        for valid in ("A1", "B2", "D2", "Z1000"):
            with self.subTest(cell=valid):
                self.assertTrue(is_valid_cell(valid))

        invalid_cells = [
            "", "A0", "0A", "B-2", "ZZ99999", "XFD1048576",
            "../A1", "A1:B2", "B2;DROP", None, 123,
        ]
        for invalid in invalid_cells:
            with self.subTest(cell=invalid):
                self.assertFalse(is_valid_cell(invalid))


class TestSinSecretosEnRepo(unittest.TestCase):
    """Verifica que no haya archivos .env reales ni claves embebidas en el repo."""

    def test_sin_archivos_env_con_secretos(self):
        for path in REPO_ROOT.rglob(".env*"):
            if any(part in IGNORED_DIRS for part in path.parts):
                continue
            allowed = {".env.example", ".env.sample", ".env.template"}
            self.assertIn(
                path.name,
                allowed,
                f"Archivo de entorno sensible detectado en el repo: {path}",
            )

    def test_sin_patrones_de_credenciales_en_archivos_texto(self):
        for path in REPO_ROOT.rglob("*"):
            if not path.is_file():
                continue
            if any(part in IGNORED_DIRS for part in path.parts):
                continue
            if path.suffix.lower() in {".png", ".jpg", ".jpeg", ".xlsx", ".docx", ".pptx", ".pdf"}:
                continue
            # Excluir este propio archivo que contiene regex de prueba
            if path.resolve() == REPO_ROOT.joinpath("tests", "test_contrato_y_seguridad.py").resolve():
                continue
            try:
                content = path.read_text(encoding="utf-8")
            except UnicodeDecodeError:
                continue
            for label, pattern in SECRET_PATTERNS:
                match = pattern.search(content)
                self.assertIsNone(
                    match,
                    f"Posible secreto ({label}) encontrado en {path.relative_to(REPO_ROOT)}",
                )


class TestSeguridadFrontendEstatica(unittest.TestCase):
    """Regresión XSS y credenciales en navegador sobre frontend/**."""

    def test_frontend_sin_sinks_xss_ni_eval(self):
        frontend_dir = REPO_ROOT / "frontend"
        if not frontend_dir.exists():
            self.skipTest("frontend/ aún no existe en esta rama")

        forbidden = [
            ("innerHTML", re.compile(r"\.innerHTML\b")),
            ("outerHTML", re.compile(r"\.outerHTML\b")),
            ("document.write", re.compile(r"\bdocument\.write\s*\(")),
            ("eval", re.compile(r"\beval\s*\(")),
            ("new Function", re.compile(r"\bnew\s+Function\s*\(")),
        ]
        for path in frontend_dir.rglob("*"):
            if path.suffix.lower() not in {".js", ".html"} or not path.is_file():
                continue
            content = path.read_text(encoding="utf-8")
            for label, pattern in forbidden:
                with self.subTest(file=path.name, check=label):
                    self.assertIsNone(
                        pattern.search(content),
                        f"Patrón peligroso ({label}) detectado en {path.relative_to(REPO_ROOT)}",
                    )

    def test_frontend_usa_credentials_same_origin(self):
        app_js = REPO_ROOT / "frontend" / "app.js"
        if not app_js.exists():
            self.skipTest("frontend/app.js aún no existe en esta rama")
        content = app_js.read_text(encoding="utf-8")
        self.assertIn('credentials: "same-origin"', content)


if __name__ == "__main__":
    unittest.main()
