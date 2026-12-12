const clave = 'informe-v1'
const inicial = {
  revision: 1, ejemplo: true,
  filas: [
    { sucursal: 'Centro', ventas: 120, meta: 100 },
    { sucursal: 'Norte', ventas: 90, meta: 80 }
  ]
}

function importe(n) {
  return Number.isFinite(n) && n >= 0 && n <= 1e9 && Math.round(n * 100) / 100 === n
}

const nombre = s => s.trim().normalize('NFC').toLocaleLowerCase('es-MX')

function validar(filas) {
  const vistas = new Set()
  if (!Array.isArray(filas) || !filas.length || filas.length > 50) return false
  for (const fila of filas) {
    const { sucursal, ventas, meta } = fila ?? {}
    if (typeof sucursal !== 'string' || sucursal.length > 48 || !nombre(sucursal) ||
        /[\p{Cc}\p{Cf}\p{Cs}\ufffe\uffff]/u.test(sucursal) || vistas.has(nombre(sucursal)) ||
        !importe(ventas) || !importe(meta)) return false
    vistas.add(nombre(sucursal))
  }
  return true
}

function resumen({revision, ejemplo, filas}) {
  return { revision, ejemplo, filas: filas.map(({sucursal, ventas, meta}) => ({
    sucursal, ventas, meta, desviacion: Math.round((ventas - meta) * 100) / 100
  })) }
}

export function conectar(sdk, mostrar, avisar) {
  // El SDK puede enviar una acción incluso antes de mostrar la ventana.
  let cola = Promise.resolve()
  async function ejecutar(accion, entrada, revisionVista) {
    const actual = await sdk.storage.get(clave) ?? inicial
    if (!validar(actual.filas)) throw new Error('Informe guardado inválido')
    const { revision, filas, ejemplo } = actual
    if (accion === 'leer_resumen') {
      const datos = resumen(actual)
      mostrar(datos, !!actual.anterior)
      return datos
    }
    if (revisionVista !== undefined && revisionVista !== revision) {
      mostrar(resumen(actual), !!actual.anterior)
      return {ok: false, error: 'conflict'}
    }
    let cambio
    if (accion === 'cambiar_meta') {
      const { sucursal, meta } = entrada
      if (typeof sucursal !== 'string' || !importe(meta)) return {ok: false, error: 'invalid'}
      const fila = filas.find(f => nombre(f.sucursal) === nombre(sucursal))
      if (!fila) return {ok: false, error: 'not_found'}
      cambio = { ejemplo, filas: filas.map(f => f === fila ? {...f, meta} : f) }
    } else if (accion === 'preparar_informe' && validar(entrada.filas)) {
      cambio = { ejemplo: false, filas: entrada.filas.map(({sucursal, ventas, meta}) =>
        ({sucursal: sucursal.trim(), ventas, meta})) }
    } else if (accion === 'deshacer' && revisionVista && actual.anterior) {
      cambio = actual.anterior
    } else return {ok: false, error: 'invalid'}

    const siguiente = {...cambio, revision: revision + 1}
    if (accion !== 'deshacer') siguiente.anterior = {filas, ejemplo}
    await sdk.storage.set(clave, siguiente)
    mostrar(resumen(siguiente), !!siguiente.anterior)
    return {ok: true, revision: String(siguiente.revision)}
  }

  function solicitar(...args) {
    const tarea = cola.then(() => ejecutar(...args))
    cola = tarea.catch(() => avisar('No pude acceder al informe. Vuelve a abrir el panel.'))
    return tarea
  }

  sdk.on('agent.action', async ({callId, action, input}) => {
    try {
      const resultado = await solicitar(action, input).catch(() => ({ok: false, error: 'failed'}))
      await sdk.agent.respond(callId, resultado)
    } catch {
      avisar('Deska no recibió la respuesta. Consulta la revisión antes de repetir.')
    }
  })
  cola = sdk.ready()
  return solicitar
}
