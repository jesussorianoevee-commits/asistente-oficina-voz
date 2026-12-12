"""Comprueba que los archivos locales de Deska coinciden con la demo del servidor."""
from io import BytesIO
from pathlib import Path
import base64
import json
import subprocess

from docx import Document
from openpyxl import load_workbook

RAIZ = Path(__file__).resolve().parents[1]
GENERAR = """
import {excel, word} from './panel-deska/office.mjs'
import {conectar} from './panel-deska/informe.mjs'
let estado
const pedir = conectar({
  on() {}, ready() {return Promise.resolve()},
  storage: {get() {return estado}, set(k,v) {estado = v}}
}, () => {}, () => {})
await pedir('cambiar_meta', {sucursal:'Centro', meta:110})
const datos = await pedir('leer_resumen')
const base64 = async archivo => Buffer.from(await archivo.arrayBuffer()).toString('base64')
console.log(JSON.stringify([await base64(excel(datos)), await base64(word(datos))]))
"""


def verificar():
    salida = subprocess.check_output(
        ["node", "--input-type=module", "-e", GENERAR], cwd=RAIZ
    )
    xlsx, docx = (base64.b64decode(b) for b in json.loads(salida))
    demo = json.loads((RAIZ / "contracts/datos-demo.json").read_text(encoding="utf-8"))
    esperado = demo["build_report_esperado"]
    libro = load_workbook(BytesIO(xlsx))
    assert [list(f) for f in libro["Resumen"].values] == esperado["Resumen"]
    assert libro["Presupuesto"]["B2"].value == 110
    valores = load_workbook(BytesIO(xlsx), data_only=True)
    informe = Document(BytesIO(docx))
    assert "Revisión 2" in informe.paragraphs[0].text
    for i, (sucursal, ventas, meta, diferencia) in enumerate(
        list(valores["Resumen"].values)[1:], 1
    ):
        assert diferencia == ventas - meta == 10
        assert [c.text for c in informe.tables[0].rows[i].cells] == [
            sucursal, str(ventas), str(meta), f"{diferencia:+}"
        ]
    print("Panel de Deska · Excel y Word coinciden en revisión 2 y las fórmulas son válidas.")


if __name__ == "__main__":
    verificar()
