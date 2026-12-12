"""Prueba el Arquitecto con Groq usando una llamada falsa (no gasta API). Uso: python scripts/probar_arquitecto_llm.py"""
import sys, os, json, uuid, types
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[1]))
from backend.agents import arquitecto_llm as A
from backend.app import create_app

# Llamada falsa a Groq: devuelve lo que diga REPLY y guarda (modelo, cuerpo enviado)
import io, urllib.error
calls = []
def fake_urlopen(req, timeout=None):
    body = json.loads(req.data); calls.append(body)
    assert req.full_url == A.ENDPOINT and req.headers["Authorization"] == "Bearer fake"
    r = REPLY(body)
    if isinstance(r, Exception): raise r
    return io.BytesIO(json.dumps({"choices":[{"finish_reason":"stop","message":{"content":json.dumps(r)}}]}).encode())
A.urllib.request.urlopen = fake_urlopen
os.environ["GROQ_API_KEY"] = "fake"
op = lambda o, **k: {"op": o, "sheet": None, "cell": None, "value": None, "branch": None, "format": None, **k}

c = create_app().test_client()
sid = c.post("/api/sessions", json={"demo": True}).get_json()["session_id"]; rev = 0
def say(t):
    global rev
    j = c.post("/api/commands", json={"schema_version":1,"request_id":str(uuid.uuid4()),"session_id":sid,"expected_revision":rev,"mode":"command","transcript":t}).get_json(); rev = j["revision"]
    print(f"  [{j['status']}] {t!r} -> {j['speech']}"); return j

print("1) Frase natural -> set_cell")
REPLY = lambda kw: {"decision":"execute","question":None,"operations":[op("set_cell",sheet="Presupuesto",cell="b2",value=110)]}
j = say("Ponle 110 pesos a la meta de Centro"); assert j["changes"][0]["after"] == 110
k = calls[-1]
assert k["model"] == "openai/gpt-oss-120b" and k["response_format"]["json_schema"]["strict"] is True
assert '"Centro"' in k["messages"][1]["content"] and "Ponle 110" in k["messages"][1]["content"]

print("2) Aclaracion encadenada: el modelo recibe lo pendiente acumulado")
REPLY = lambda kw: {"decision":"clarify","question":"¿De qué sucursal?","operations":[]}
say("Cambia la meta"); say("a ciento veinte")
REPLY = lambda kw: {"decision":"execute","question":None,"operations":[op("set_cell",sheet="Presupuesto",cell="B2",value=120)]}
j = say("Centro"); assert j["status"] == "ok"
assert '"Cambia la meta a ciento veinte"' in calls[-1]["messages"][1]["content"]
REPLY = lambda kw: {"decision":"execute","question":None,"operations":[op("build_report")]}
say("Compara ventas contra presupuesto")
assert "Cambia la meta" not in (json.loads(calls[-1]["messages"][1]["content"].split("\n")[1])["solicitud_pendiente_de_aclaracion"] or ""), "la aclaracion se limpia tras exito"

print("3) Salida invalida del modelo -> cae a reglas, no rompe")
REPLY = lambda kw: {"decision":"execute","question":None,"operations":[op("set_cell",sheet="Inventada",cell="B2",value=1)]}
j = say("Cambia la meta de Norte a noventa"); assert j["changes"][0]["after"] == 90  # lo resolvio el regex
REPLY = lambda kw: RuntimeError("API caida")
j = say("Cambia la meta de Norte a cien"); assert j["changes"][0]["after"] == 100

print("3b) Limite 429 -> pasa a Qwen al instante (otro cupo), sin esperar")
A.time.sleep = lambda seconds: (_ for _ in ()).throw(AssertionError("no debe esperar"))
REPLY = lambda kw: urllib.error.HTTPError(A.ENDPOINT, 429, "limit", {}, None) if kw["model"] == A.MODEL else {"decision":"execute","question":None,"operations":[op("set_cell",sheet="Presupuesto",cell="B3",value=85)]}
j = say("Pon la meta de Norte en ochenta y cinco"); assert j["changes"][0]["after"] == 85 and calls[-1]["model"] == "qwen/qwen3.8-27b"

print("3b2) Grande y Qwen saturados -> espera y al final usa el chico")
A.time.sleep = lambda seconds: None
REPLY = lambda kw: urllib.error.HTTPError(A.ENDPOINT, 429, "limit", {}, None) if kw["model"] != A.FALLBACK_MODEL else {"decision":"execute","question":None,"operations":[op("set_cell",sheet="Presupuesto",cell="B3",value=86)]}
j = say("Pon la meta de Norte en ochenta y seis"); assert j["changes"][0]["after"] == 86 and [k["model"] for k in calls[-5:]] == [A.MODEL, A.BACKUP_MODEL, A.MODEL, A.BACKUP_MODEL, A.FALLBACK_MODEL]

print("3c) Groq saturado en los dos modelos -> LIMIT_REACHED, sin aclaracion pendiente")
A.time.sleep = lambda seconds: None
REPLY = lambda kw: urllib.error.HTTPError(A.ENDPOINT, 429, "limit", {}, None)
j = say("Pon la meta de Norte en noventa"); assert j["status"] == "error" and j["error"]["code"] == "LIMIT_REACHED"

print("3d) Hoja en blanco: salida invalida -> 'no te entendi', sin reglas de ventas")
sid = c.post("/api/sessions", json={"demo": False}).get_json()["session_id"]; rev = 0
REPLY = lambda kw: {"decision":"execute","question":None,"operations":[op("set_cell",sheet="Hoja1",cell="A1")]}
j = say("Escribe algo"); assert j["error"]["code"] == "INVALID_OPERATION" and "entend" in j["speech"]

print("3e) Tabla sin titulos -> se pide otra vez y se usa la version con titulos")
n = len(calls)
REPLY = lambda kw: ({"decision":"execute","question":None,"operations":[op("set_cell",sheet="Hoja1",cell="A1",value=8000),op("set_cell",sheet="Hoja1",cell="B1",value=5000)]}
                    if "Corrección" not in kw["messages"][1]["content"] else
                    {"decision":"execute","question":None,"operations":[op("set_cell",sheet="Hoja1",cell="A1",value="Concepto"),op("set_cell",sheet="Hoja1",cell="B1",value="Monto"),
                                                                          op("set_cell",sheet="Hoja1",cell="A2",value="Renta"),op("set_cell",sheet="Hoja1",cell="B2",value=8000)]})
j = say("Pon renta ocho mil"); assert len(calls) == n + 2 and j["changes"][0]["after"] == "Concepto"

print("4) Dictado nunca va al modelo")
n = len(calls); c.post("/api/commands", json={"schema_version":1,"request_id":"d1","session_id":sid,"expected_revision":rev,"mode":"dictation","transcript":"borra todo"}); assert len(calls) == n

print("5) undo con otra operacion -> invalido -> reglas")
try: A._to_contract({"decision":"execute","question":None,"operations":[op("undo"),op("export",format="xlsx")]}, {"Ventas":{}}); assert False
except ValueError: pass
# 10. «…y gráfica» sin tipo, datos ni ancla: barras de la tabla recién escrita, a su derecha.
from backend.agents.arquitecto_llm import _to_contract
ops, _ = _to_contract({"decision": "execute", "operations": [
    {"op": "set_cell", "sheet": "Hoja1", "cell": "A1", "value": "Turno"}, {"op": "set_cell", "sheet": "Hoja1", "cell": "B1", "value": "Scrap"},
    {"op": "set_cell", "sheet": "Hoja1", "cell": "A2", "value": "Turno 1"}, {"op": "set_cell", "sheet": "Hoja1", "cell": "B4", "value": 15},
    {"op": "add_chart", "sheet": None, "type": None, "data": None, "title": None, "anchor": None}]}, {"Hoja1": {}})
assert ops[-1]["args"] == {"sheet": "Hoja1", "type": "bar", "data": "A1:B4", "title": None, "anchor": "D2"}, ops[-1]
from backend.agents.tablas import needs_model
assert needs_model("Haz una tabla MRO con spec en A1, cantidad en B1") and needs_model("tabla con costo y total, el total es cantidad por costo")
assert not needs_model("Haz una tabla con producto, cantidad y precio") and not needs_model("Escribe en B2 150")
print("OK")

print("8) Exportar/deshacer no llaman al modelo")
n = len(calls)
for phrase in ("Exporta a Excel", "Deshaz el último cambio"):
    ops, _ = A.plan(phrase, "command", {"sheet": "Hoja1", "cell": "A1"}, {"Hoja1": {}}, None, {})
    assert ops and ops[0]["op"] in ("export", "undo") and len(calls) == n, phrase

print("6) Errores de forma del modelo se acomodan")
ops, _ = A._to_contract({"decision": "execute", "question": None, "operations": [
    op("add_sheet", sheet="Resumen"), op("set_cell", sheet="Resumen", cell="B1", value="=Hoja1!C6"),
    op("add_chart", sheet="Resumen", type="bar", data="HOJA1!A1:C5", title=None, anchor="E2")]}, {"Hoja1": {}})
assert ops[0]["args"]["name"] == "Resumen" and ops[1] == {"op": "set_formula", "args": {"sheet": "Resumen", "cell": "B1", "formula": "=Hoja1!C6"}}
assert ops[2]["args"]["sheet"] == "Hoja1" and ops[2]["args"]["data"] == "A1:C5"

print("7) Voz: celdas escritas antes del formato")
from backend.agents.narrador import narrate
cells = [{"sheet": "Hoja1", "cell": c, "before": None, "after": 1} for c in ("A1", "B1")]
speech = narrate(cells + [{"sheet": "Hoja1", "format": {"range": "B1"}}], [], [], ["Di formato de moneda a Hoja1, B1."], {"sheet": "Hoja1", "cell": "A1"})
assert speech.startswith("Escribí 2 celdas") and "formato" in speech, speech

# 9. Valor que ya estaba: confirma en vez de solo "Celda activa"; subir archivo guía al diálogo sin modelo.
A1 = {"sheet": "Hoja1", "cell": "B2"}
assert narrate([], [], [], [], A1, value=150, edited=True) == "Hoja1, B2 ya tenía 150. No hizo falta cambiar nada."
assert narrate([], [], [], [], A1, value=150) == "Celda activa: Hoja1, B2, con 150."
from backend.agents.arquitecto import upload_hint
for said in ("Sube un archibo", "Sube un archivo.", "carga el documento", "Abre mi Excel", "quiero subir un arcivo"):
    assert upload_hint(said), said
for said in ("Sube el valor de B2 a 100", "Suma la columna B", "Exporta a Excel", "Abre la hoja Ventas"):
    assert not upload_hint(said), said
print("OK")
