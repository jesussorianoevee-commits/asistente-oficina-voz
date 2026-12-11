"""Prueba el Arquitecto con Claude usando un cliente falso (no gasta API). Uso: python scripts/probar_arquitecto_llm.py"""
import sys, os, json, uuid, types
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[1]))
from backend.agents import arquitecto_llm as A
from backend.app import create_app

# Cliente falso: devuelve lo que diga REPLY y guarda los kwargs
calls = []
class Fake:
    class beta:
        class messages:
            @staticmethod
            def create(**kw):
                calls.append(kw)
                r = REPLY(kw)
                if isinstance(r, Exception): raise r
                return types.SimpleNamespace(stop_reason="end_turn", content=[types.SimpleNamespace(type="text", text=json.dumps(r))])
A._client = Fake()
os.environ["ANTHROPIC_API_KEY"] = "fake"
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
assert k["model"] == "claude-opus-5-5" and k["fallbacks"] == "default" and k["output_config"]["effort"] == "low"
assert '"Centro"' in k["messages"][0]["content"] and "Ponle 110" in k["messages"][0]["content"]

print("2) Aclaracion encadenada: el modelo recibe lo pendiente acumulado")
REPLY = lambda kw: {"decision":"clarify","question":"¿De qué sucursal?","operations":[]}
say("Cambia la meta"); say("a ciento veinte")
REPLY = lambda kw: {"decision":"execute","question":None,"operations":[op("set_cell",sheet="Presupuesto",cell="B2",value=120)]}
j = say("Centro"); assert j["status"] == "ok"
assert '"Cambia la meta a ciento veinte"' in calls[-1]["messages"][0]["content"]
REPLY = lambda kw: {"decision":"execute","question":None,"operations":[op("build_report")]}
say("Compara ventas contra presupuesto")
assert "Cambia la meta" not in (json.loads(calls[-1]["messages"][0]["content"].split("\n")[1])["solicitud_pendiente_de_aclaracion"] or ""), "la aclaracion se limpia tras exito"

print("3) Salida invalida del modelo -> cae a reglas, no rompe")
REPLY = lambda kw: {"decision":"execute","question":None,"operations":[op("set_cell",sheet="Inventada",cell="B2",value=1)]}
j = say("Cambia la meta de Norte a noventa"); assert j["changes"][0]["after"] == 90  # lo resolvio el regex
REPLY = lambda kw: RuntimeError("API caida")
j = say("Cambia la meta de Norte a cien"); assert j["changes"][0]["after"] == 100

print("4) Dictado nunca va al modelo")
n = len(calls); c.post("/api/commands", json={"schema_version":1,"request_id":"d1","session_id":sid,"expected_revision":rev,"mode":"dictation","transcript":"borra todo"}); assert len(calls) == n

print("5) undo con otra operacion -> invalido -> reglas")
try: A._to_contract({"decision":"execute","question":None,"operations":[op("undo"),op("export",format="xlsx")]}, {"Ventas":{}}); assert False
except ValueError: pass
print("OK")
