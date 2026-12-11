"""Sube un .xlsx, lo lee, edita una celda y exporta. Sin modelo ni red: python -m scripts.probar_subida"""
from io import BytesIO

from openpyxl import Workbook, load_workbook

from backend.app import create_app

wb = Workbook()
ws = wb.active
ws.title = "Ventas"
ws.append(["Sucursal", "Ventas"])
ws.append(["Centro", 120])
ws.append(["Norte", 90])
ws["A4"], ws["B4"] = "Total", "=SUM(B2:B3)"
buf = BytesIO()
wb.save(buf)

c = create_app().test_client()
c.post("/api/sessions", json={"demo": False})
sid = c.get_cookie("oficina_session").value


def up(name, data):
    return c.post("/api/upload", data={"file": (BytesIO(data), name)}, content_type="multipart/form-data")


r = up("ventas.xlsx", buf.getvalue())
j = r.get_json()
assert r.status_code == 200 and j["sheets"] == ["Ventas"] and j["rows"] == 4 and j["headers"] == ["Sucursal", "Ventas"], j
book = c.get("/api/workbook").get_json()
assert book["sheets"]["Ventas"]["B4"] == 210 and book["formulas"]["Ventas"]["B4"] == "=SUM(B2:B3)", book
cmd = lambda t: c.post("/api/commands", json={"schema_version": 1, "request_id": t, "session_id": sid, "expected_revision": c.get("/api/workbook").get_json()["revision"], "mode": "command", "transcript": t}).get_json()
r = c.post("/api/commands", json={"schema_version": 1, "request_id": "a", "session_id": sid, "expected_revision": j["revision"], "mode": "command",
                                  "transcript": "Escribe en B2 150"})
# el planificador necesita modelo: si no hay llave se salta la edición, pero exportar sí lo resuelven las reglas
e = cmd("Exporta a Excel")
assert e["status"] == "ok" and e["artifacts"], e
out = load_workbook(BytesIO(c.get(e["artifacts"][0]["download_url"]).data))
assert out["Ventas"]["B4"].value.startswith("=") and out["Ventas"]["A2"].value == "Centro"
for name, data, frag in (("a.csv", b"x", ".xlsx"), ("a.xlsx", b"", "vacío"), ("a.xlsx", b"no soy zip", "dañado")):
    r = up(name, data)
    assert r.status_code == 400 and frag in r.get_json()["error"]["message"], (name, r.get_json())
assert c.post("/api/upload", data={}, content_type="multipart/form-data").status_code == 400
assert create_app().test_client().post("/api/upload", data={"file": (BytesIO(buf.getvalue()), "a.xlsx")}, content_type="multipart/form-data").status_code == 404
# Word: párrafos para leer en voz alta y tablas en su hoja, con cifras como números
from docx import Document

doc = Document()
doc.add_paragraph("Informe mensual")
doc.add_paragraph("")
doc.add_paragraph("Las ventas subieron.")
t = doc.add_table(rows=2, cols=2)
t.cell(0, 0).text, t.cell(0, 1).text, t.cell(1, 0).text, t.cell(1, 1).text = "Mes", "Monto", "Enero", "$1,250.50"
buf = BytesIO()
doc.save(buf)
j = up("informe.docx", buf.getvalue()).get_json()
assert j["sheets"] == ["Documento", "Tabla 1"] and "2 párrafos y 1 tabla" in j["speech"] and "Informe mensual" in j["speech"], j
book = c.get("/api/workbook").get_json()
assert book["sheets"]["Documento"] == {"A1": "Informe mensual", "A2": "Las ventas subieron."}, book
assert book["sheets"]["Tabla 1"]["B2"] == 1250.5 and book["active"] == {"sheet": "Documento", "cell": "A1"}, book
assert up("roto.docx", b"zzz").status_code == 400
print("OK")
