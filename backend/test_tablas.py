"""Pruebas de API sin conexión ni credenciales. python -m unittest backend.test_tablas"""

from io import BytesIO
import os
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from openpyxl import load_workbook

from .app import create_app


class TablasPorVoz(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        env = patch.dict(os.environ, GROQ_API_KEY="", OFICINA_DB=os.path.join(temp.name, "app.db"))
        env.start()
        self.addCleanup(env.stop)
        self.client = create_app().test_client()
        self.session = self.client.post("/api/sessions", json={"demo": False}).get_json()["session_id"]
        self.n = 0

    def book(self):
        return self.client.get("/api/workbook").get_json()

    def say(self, text, status="ok", mode="command"):
        self.n += 1
        response = self.client.post("/api/commands", json={
            "schema_version": 1, "session_id": self.session, "expected_revision": self.book()["revision"],
            "request_id": str(self.n), "mode": mode, "transcript": text,
        })
        data = response.get_json()
        self.assertEqual(data["status"], status, data)
        return data

    def test_una_frase_y_descarga(self):
        self.say("Haz una tabla de ventas enero ciento veinte febrero ochenta y marzo doscientos con total y gráfica de barras")
        view = self.book()
        self.assertEqual(view["revision"], 1)
        self.assertEqual(view["sheets"]["Hoja1"]["B5"], 400)
        self.assertEqual(view["charts"][0]["data"], "A1:B4")
        self.say("Cambia B2 a 90")
        file = self.say("Exporta Excel")["artifacts"][0]
        raw = self.client.get(file["download_url"]).data
        sheet = load_workbook(BytesIO(raw)).active
        self.assertEqual(sheet["B5"].value, "=SUM(B2:B4)")
        self.assertEqual(load_workbook(BytesIO(raw), data_only=True).active["B5"].value, 370)
        self.assertEqual(sheet._charts[0].series[0].val.numRef.f, "'Hoja1'!$B$2:$B$4")

    def test_multiserie_y_deshacer(self):
        self.say("Escribe en A1 Original")
        original = self.book()
        self.say("Tabla con columnas mes ventas y gastos fila enero 230 160 fila febrero 410 390 con totales y gráfica de líneas")
        view = self.book()
        self.assertEqual(view["sheets"]["Hoja1"], original["sheets"]["Hoja1"])
        self.assertEqual(view["sheets"]["Tabla 1"]["C4"], 550)
        self.assertEqual(view["charts"][0]["type"], "line")
        self.say("Deshacer")
        self.assertEqual(self.book()["sheets"], original["sheets"])
        self.assertEqual(self.book()["charts"], [])

    def test_aclaracion_sin_perder_datos(self):
        self.say("Tabla de gastos con columnas mes, renta y luz, fila enero 5000 240 fila febrero 5000 200 "
                 "y gráfica circular", "needs_clarification")
        self.assertEqual(self.book()["revision"], 0)
        self.say("barras")
        self.assertEqual(self.book()["charts"][0]["data"], "A1:C3")

    def test_tabla_incompleta_y_cancelacion(self):
        self.say("Tabla con columnas nombre y edad fila Ana 29 fila José", "needs_clarification")
        self.say("Cancelar")
        self.assertEqual(self.book()["sheets"]["Hoja1"], {})
        self.say("Haz una tabla con columnas nombre y edad", "needs_clarification")
        self.say("Fila Ana 29 fila José 31")
        self.assertEqual(self.book()["sheets"]["Hoja1"]["A3"], "José")

    def test_literal_y_grafica_existente(self):
        self.say("Tabla de gastos con gráfica", mode="dictation")
        self.assertEqual(self.book()["sheets"]["Hoja1"]["A1"], "Tabla de gastos con gráfica")
        self.say("Tabla de gastos renta $5,000 luz quinientos agua doscientos con total")
        self.say("Haz una gráfica de pastel")
        self.assertEqual(self.book()["charts"][0]["type"], "pie")
        self.assertEqual(self.book()["charts"][0]["data"], "A1:B4")
        self.assertEqual(self.book()["sheets"]["Gastos 1"]["B5"], 5700)

    def test_rango_y_numeros_negativos(self):
        self.say("Crea una tabla de ganancias enero menos cuarenta febrero veinte")
        self.say("Grafica de líneas de A1 a B3")
        self.assertEqual(self.book()["sheets"]["Hoja1"]["B2"], -40)
        self.assertEqual(self.book()["charts"][0]["data"], "A1:B3")
        self.say("Haz una gráfica circular", "needs_clarification")
        self.assertEqual(len(self.book()["charts"]), 1)

    def test_pausas_y_puntuacion(self):
        self.say("Crea una tabla de ventas con las columnas Producto, Cantidad y Precio. "
                 "Manzanas, 10, 15. Peras, 5, 20. Agrega una gráfica de barras.")
        view = self.book()
        self.assertEqual(view["sheets"]["Hoja1"]["C3"], 20)
        self.assertEqual(view["charts"][0]["data"], "A1:C3")

    def test_grafica_sobre_otra_hoja(self):
        self.say("Tabla de ventas enero 100 febrero 150")
        self.say("Tabla de gastos luz 300 renta 500")
        self.say("Grafica la tabla de la hoja Hoja1")
        self.assertEqual(self.book()["charts"][0]["sheet"], "Hoja1")
        self.assertEqual(self.book()["charts"][0]["type"], "line")

    def test_mantenimiento_guiado_y_grafica(self):
        self.say("Hazme una tabla dinámica de mantenimiento industrial", "needs_clarification")
        self.say("por equipo", "needs_clarification")
        self.say("suma el costo con gráfica de barras", "needs_clarification")
        self.say("fila Bomba coma Preventivo", "needs_clarification")
        self.assertEqual(self.book()["revision"], 0)
        self.say("fila Bomba coma Preventivo coma Ana coma dos coma cien "
                 "fila Bomba coma Correctivo coma Luis coma tres coma doscientos")
        self.assertEqual(self.book()["sheets"]["Dinámica"]["B2"], 300)
        self.say("agrega fila Motor coma Preventivo coma Luis coma cinco coma cincuenta")
        self.assertEqual(self.book()["charts"][0]["data"], "A1:B3")
        self.assertEqual(self.book()["sheets"]["Dinámica"]["B4"], 350)
        self.say("deshacer")
        self.assertEqual(self.book()["charts"][0]["data"], "A1:B2")
        self.say("cambia B2 a 1000", "error")
        self.assertEqual(self.book()["sheets"]["Dinámica"]["B2"], 300)

    def test_pivotes_nativos_mismo_origen_y_reapertura(self):
        self.say("Tabla dinámica de contabilidad por cuenta suma debe con datos de ejemplo")
        self.say("Tabla dinámica por mes promedio del haber")
        self.say("Tabla dinámica de CRM por etapa cuenta registros con ejemplo")
        file = self.say("Exporta Excel")["artifacts"][0]
        data = self.client.get(file["download_url"]).data
        saved = load_workbook(BytesIO(data))
        p, q, r = [sheet._pivots[0] for sheet in saved if sheet._pivots]
        self.assertEqual(p.cacheId, q.cacheId)
        self.assertNotEqual(p.cacheId, r.cacheId)
        self.assertEqual(p.cache.cacheSource.worksheetSource.ref, "A1:E5")
        self.assertEqual(len(p.cache.records.r), 4)
        self.assertEqual([i.dataFields[0].subtotal for i in (p, q, r)], ["sum", "average", "count"])
        self.assertEqual(saved["Dinámica 2"]["B4"].value, 187.5)
        self.say("plantilla de finanzas", "needs_clarification")
        body = self.client.post("/api/upload", data={"file": (BytesIO(data), "control.xlsx")}).get_json()
        self.assertIn("vinculadas", body["speech"])
        self.say("Cambia D2 de la hoja Contabilidad a 400")
        self.assertEqual(self.book()["sheets"]["Dinámica"]["B4"], 850)

    def test_plantilla_mro_y_cancelar(self):
        self.say("Tabla dinámica", "needs_clarification")
        self.say("eme erre o", "needs_clarification")
        self.say("por almacén", "needs_clarification")
        self.say("cancelar")
        self.assertEqual(self.book()["revision"], 0)
        self.say("Plantilla de MRO", "needs_clarification")
        self.say("sí")
        self.assertEqual(len(self.book()["sheets"]["MRO"]), 5)
        self.say("agrega fila Filtro, Sur, 12, 4, 400")
        self.say("tabla dinámica por almacén suma existencia")
        self.assertEqual(self.book()["sheets"]["Dinámica"]["B2"], 12)

    def test_catalogo_numerado_sin_cambios_ni_modelo(self):
        from .agents.plantillas import PROFILES
        before = self.book()
        with patch("backend.services.memoria.plan", side_effect=AssertionError("No se requiere modelo")):
            for text in ("¿Qué plantillas hay?", "Plantillas", "Muéstrame las plantillas disponibles",
                         "¿Cuáles son las plantillas?", "Lista de plantillas", "¿Qué plantillas tienes?"):
                result = self.say(text)
                for i, profile in enumerate(PROFILES, 1):
                    self.assertIn(f"{i}, {profile[0]}.", result["speech"])
            self.assertIn("Ese número", self.say("la catorce")["speech"])
            proposal = self.say("la uno", "needs_clarification")
            self.assertIn("Refacción, Almacén, Existencia, Mínimo, Costo", proposal["question"])
            self.assertEqual(self.book(), before)
            self.say("ejemplo")
            self.assertEqual(self.book()["sheets"]["MRO"]["A2"], "Filtro")
            self.say("Plantillas")
            self.assertIn("CRM", self.say("la de CRM", "needs_clarification")["speech"])
            self.say("cancelar")
            self.say("Plantillas")
            self.assertIn("Contabilidad", self.say("la tercera", "needs_clarification")["speech"])
            self.say("cancelar")
            self.assertEqual(self.book()["revision"], 1)

    def test_catalogo_en_medio_de_dinamica_y_dictado_literal(self):
        self.say("Tabla dinámica", "needs_clarification")
        self.say("¿Qué plantillas hay?", "needs_clarification")
        self.say("la número dos", "needs_clarification")
        question = self.say("por equipo", "needs_clarification")
        self.assertIn("Horas o Costo", question["speech"])
        self.say("suma", "needs_clarification")
        self.say("Costo", "needs_clarification")
        self.say("ejemplo")
        self.assertEqual(self.book()["sheets"]["Dinámica"]["B4"], 1900)
        self.say("deshacer")
        self.say("¿Qué plantillas hay?", mode="dictation")
        self.assertEqual(self.book()["sheets"]["Hoja1"]["A1"], "¿Qué plantillas hay?")

    def test_sucursal_acepta_respuestas_breves_y_conserva_pregunta(self):
        self.say("Tabla con columnas Sucursal y Ventas fila Centro 120 fila Centro 80 fila Norte 90 fila Norte 60")
        for answer, values in (("sí", [200, 150, 350]), ("suma", [200, 150, 350]),
                               ("suma Ventas", [200, 150, 350]), ("promedio", [100, 75, 87.5]),
                               ("cuenta registros", [2, 2, 4])):
            with self.subTest(answer=answer):
                proposal = self.say("Haz la dinámica por sucursal", "needs_clarification")
                self.assertIn("¿Quieres que sume Ventas por Sucursal?", proposal["question"])
                self.say("¿Qué plantillas hay?", "needs_clarification")
                result = self.say(answer)
                cells = self.book()["sheets"]["Dinámica"]
                self.assertEqual([cells[ref] for ref in ("B2", "B3", "B4")], values)
                self.assertIn(f"Centro, {values[0]}. Norte, {values[1]}.", result["speech"])
                self.say("deshacer")
        self.say("Tabla dinámica por sucursal, suma ventas")
        self.assertEqual(self.book()["sheets"]["Dinámica"]["B4"], 350)

    def test_total_original_no_se_duplica_y_dictado_literal(self):
        self.say("Tabla de ventas enero 100 febrero 200 con total")
        self.say("Tabla dinámica por mes suma ventas")
        self.assertEqual(self.book()["sheets"]["Dinámica"]["B4"], 300)
        self.say("deshacer")
        self.say("Tabla dinámica de leads", mode="dictation")
        self.assertEqual(self.book()["sheets"]["Hoja1"]["A1"], "Tabla dinámica de leads")

    def test_personalizacion_y_correccion(self):
        self.say("plantilla de proyectos", "needs_clarification")
        self.say("columnas Planta coma Turno coma Piezas", "needs_clarification")
        self.say("sí")
        self.say("Agrega fila Norte, tarde, 3 fila Norte, día, 4 fila Sur, día, 8")
        self.say("tabla dinámica por planta", "needs_clarification")
        self.say("promedio de turno", "needs_clarification")
        self.say("promedio de piezas")
        self.assertEqual(self.book()["sheets"]["Dinámica"]["B2"], 3.5)
        self.assertEqual(self.book()["sheets"]["Dinámica"]["B4"], 5)

    def test_perfiles_en_blanco_y_con_ejemplos(self):
        from .agents.plantillas import PROFILES
        for name, _, titles, rows in PROFILES:
            with self.subTest(profile=name):
                self.session = self.client.post("/api/sessions", json={"demo": False}).get_json()["session_id"]
                self.say("plantilla de " + name, "needs_clarification")
                self.assertEqual(self.book()["revision"], 0)
                self.assertIn("ficticios", self.say("ejemplo")["speech"])
                self.assertEqual(self.book()["sheets"][name]["A1"], titles.split(",")[0])
                self.say("tabla dinámica por " + titles.split(",")[0] + " cuenta registros")
                pivot = self.book()["sheets"]["Dinámica"]
                self.assertEqual(pivot["B" + str(len(pivot)//2)], len(rows))
