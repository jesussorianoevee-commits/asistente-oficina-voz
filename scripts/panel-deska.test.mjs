import {test} from 'node:test'
import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'
import {conectar} from '../panel-deska/informe.mjs'
import {excel, word} from '../panel-deska/office.mjs'

const json = ruta => JSON.parse(readFileSync(new URL(ruta, import.meta.url)))
const demo = json('../contracts/datos-demo.json')
const paquete = json('../panel-deska/panel.json')

function entorno() {
  let escuchar, guardado, contador = 0
  const respuestas = new Map()
  const sdk = {
    on(evento, fn) { assert.equal(evento, 'agent.action'); escuchar = fn },
    async ready() { assert.equal(typeof escuchar, 'function') },
    storage: {async get() { return guardado }, async set(k, v) { guardado = v }},
    agent: {async respond(id, respuesta) { respuestas.set(id, respuesta) }}
  }
  const pedir = conectar(sdk, () => {}, () => {})
  async function agente(action, input = {}) {
    const callId = ++contador
    await escuchar({callId, action, input})
    return respuestas.get(callId)
  }
  return {pedir, agente, sdk}
}

test('El panel expone las tres acciones y reproduce la corrección de la demo web', async () => {
  assert.deepEqual(paquete.permissions, ['agent'])
  assert.deepEqual(paquete.network, [])
  assert.deepEqual(paquete.agent.actions.map(a => a.name), ['preparar_informe', 'cambiar_meta', 'leer_resumen'])
  const {agente, pedir} = entorno()
  const anterior = await agente('leer_resumen')
  assert.deepEqual(anterior.filas.map(f => [f.sucursal, f.ventas]), demo.sheets.Ventas.slice(1))
  assert.deepEqual(anterior.filas.map(f => [f.sucursal, f.meta]), demo.sheets.Presupuesto.slice(1))
  assert.deepEqual(await agente('cambiar_meta', {sucursal:'centro', meta:110}), {ok:true, revision:'2'})
  const despues = await agente('leer_resumen')
  assert.equal(despues.filas[0].desviacion, demo.build_report_esperado.tras_corregir_meta_centro_a_110.D2)
  for (const generar of [excel, word]) {
    const archivo = generar(despues)
    assert.deepEqual([...new Uint8Array(await archivo.slice(0, 4).arrayBuffer())], [80,75,3,4])
  }
  assert.equal((await pedir('deshacer', {}, 1)).error, 'conflict')
  assert.equal((await pedir('deshacer', {}, 2)).revision, '3')
  assert.deepEqual((await agente('leer_resumen')).filas, anterior.filas)
})

test('Tabla dictada, decimales y dos ediciones consecutivas', async () => {
  const {agente} = entorno()
  const filas = [{sucursal:'Sur', ventas:0.3, meta:0.2}, {sucursal:'C & D', ventas:15, meta:10}]
  assert.equal((await agente('preparar_informe', {filas})).ok, true)
  assert.equal((await agente('leer_resumen')).filas[0].desviacion, 0.1)
  await Promise.all(filas.map(f => agente('cambiar_meta', {sucursal:f.sucursal, meta:5})))
  const informe = await agente('leer_resumen')
  assert.equal(informe.ejemplo, false)
  assert.equal(informe.revision, 4)
  assert.deepEqual(informe.filas.map(f => f.meta), [5,5])
})

test('Los errores no sustituyen el último informe válido', async () => {
  const {agente, sdk} = entorno()
  const fila = {sucursal:'Sur', ventas:0.3, meta:0.2}
  for (const filas of [[], [fila, {...fila, sucursal:' SUR '}], [{...fila, meta:0.111}], [{...fila, ventas:Infinity}]]) {
    assert.equal((await agente('preparar_informe', {filas})).error, 'invalid')
  }
  assert.equal((await agente('cambiar_meta', fila)).error, 'not_found')
  sdk.storage.set = async () => { throw Error('Disco lleno') }
  assert.equal((await agente('preparar_informe', {filas:[fila]})).error, 'failed')
  assert.equal((await agente('leer_resumen')).revision, 1)
})
