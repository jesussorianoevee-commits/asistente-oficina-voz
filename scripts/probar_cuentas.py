"""Cuentas sin registro: entrar, elegir modo, guardar y reabrir archivos. Sin modelo ni red: python -m scripts.probar_cuentas"""
import os
import tempfile

os.environ["OFICINA_DB"] = os.path.join(tempfile.mkdtemp(), "t.db")
from backend.app import create_app  # noqa: E402

app = create_app()
a, b = app.test_client(), app.test_client()
j = a.post("/api/account").get_json()
assert j == {"schema_version": 1, "mode": None, "returning": False}, j
assert a.post("/api/account").get_json()["returning"] is True
assert a.put("/api/account", json={"mode": "visual"}).get_json()["mode"] == "visual"
assert a.post("/api/account").get_json()["mode"] == "visual"
assert a.put("/api/account", json={"mode": "x"}).status_code == 400
assert b.put("/api/account", json={"mode": "voz"}).status_code == 404  # sin cuenta
assert b.get("/api/account/files").status_code == 404
b.post("/api/account")

a.post("/api/sessions", json={"demo": True})
sid = a.get_cookie("oficina_session").value
r = a.post("/api/commands", json={"schema_version": 1, "request_id": "r1", "session_id": sid, "expected_revision": 0,
                                  "mode": "command", "transcript": "Exporta a Excel"}).get_json()
assert r["status"] == "ok", r
files = a.get("/api/account/files").get_json()["files"]
assert len(files) == 1 and files[0]["filename"].endswith(".xlsx"), files
fid = files[0]["id"]
assert a.get(files[0]["download_url"]).data[:2] == b"PK"
assert b.get(f"/api/account/files/{fid}").status_code == 404 and b.get("/api/account/files").get_json()["files"] == []  # cada quien lo suyo
assert b.post(f"/api/account/files/{fid}/open").status_code == 404
a.post("/api/sessions", json={"demo": False})  # sesión nueva en blanco
o = a.post(f"/api/account/files/{fid}/open").get_json()
assert o["sheets"] == ["Ventas", "Presupuesto"] and o["rows"] == 3, o
print("OK")
