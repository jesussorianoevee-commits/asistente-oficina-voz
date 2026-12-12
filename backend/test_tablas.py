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
