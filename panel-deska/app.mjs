import {conectar} from './informe.mjs'
import {excel, word} from './office.mjs'

const $ = id => document.getElementById(id)
const avisar = mensaje => { $('aviso').textContent = mensaje }
const numero = n => n.toLocaleString('es-MX', {maximumFractionDigits: 2})
const diferencia = n => (n > 0 ? '+' : '') + numero(n)
const narrar = f => f.sucursal + ', ventas ' + numero(f.ventas) + ', meta ' + numero(f.meta) +
  ', diferencia ' + diferencia(f.desviacion) + '.'
let informe
const voz = window.speechSynthesis

function mostrar(datos, reversible) {
  if (informe?.revision === datos.revision) return
  const seleccion = $('sucursal').value
  informe = datos
  const {filas, revision, ejemplo} = datos
  $('origen').textContent = (ejemplo ? 'Ejemplo · ' : '') + 'Revisión ' + revision
  $('filas').replaceChildren()
  $('sucursal').replaceChildren()
  let total = 0
  for (const f of filas) {
    const tr = document.createElement('tr')
    const th = document.createElement('th')
    th.scope = 'row'
    th.textContent = f.sucursal
    tr.append(th)
    for (const valor of [numero(f.ventas), numero(f.meta), diferencia(f.desviacion)]) {
      const td = document.createElement('td')
      td.textContent = valor
      tr.append(td)
    }
    $('filas').append(tr)
    $('sucursal').add(new Option(f.sucursal, f.sucursal, false, f.sucursal === seleccion))
    total += Math.round(f.desviacion * 100)
  }
  $('balance').textContent = 'Diferencia total ' + diferencia(total / 100)
  $('deshacer').disabled = !reversible
  for (const id of ['aplicar','xlsx','docx']) $(id).disabled = false
  $('meta').value = ''
  avisar($('origen').textContent + '. ' + $('balance').textContent + '.')
  if (voz) {
    voz.cancel()
    $('leer').hidden = false
    $('leer').textContent = 'Leer informe'
  }
}

const pedir = conectar(window.deska, mostrar, avisar)
const actualizar = () => pedir('leer_resumen').catch(() => {})
window.addEventListener('focus', actualizar)
document.addEventListener('visibilitychange', () => { if (!document.hidden) actualizar() })
actualizar()

$('cambiar').onsubmit = async evento => {
  evento.preventDefault()
  const sucursal = $('sucursal').value
  const meta = $('meta').valueAsNumber
  const resultado = await pedir('cambiar_meta', {sucursal, meta}, informe.revision).catch(() => null)
  if (resultado?.ok) avisar(narrar(informe.filas.find(f => f.sucursal === sucursal)))
  else if (resultado) avisar('Revisa la sucursal y la meta del informe actual.')
}
$('deshacer').onclick = async () => {
  const respuesta = await pedir('deshacer', {}, informe.revision).catch(() => null)
  if (respuesta && !respuesta.ok) avisar('El informe cambió. Revisa la última versión.')
}
$('leer').onclick = () => {
  if (voz.speaking) {
    voz.cancel()
    $('leer').textContent = 'Leer informe'
    return
  }
  const lectura = new SpeechSynthesisUtterance([$('origen').textContent,
    $('balance').textContent, ...informe.filas.map(narrar)].join('. '))
  lectura.lang = 'es-MX'
  lectura.onend = lectura.onerror = () => { $('leer').textContent = 'Leer informe' }
  $('leer').textContent = 'Detener lectura'
  voz.speak(lectura)
}
for (const [extension, generar] of [['xlsx', excel], ['docx', word]]) {
  $(extension).onclick = async () => {
    const archivo = 'ventas-r' + informe.revision + '.' + extension
    try {
      const guardado = await window.deska.files.save(generar(informe), archivo)
      avisar(guardado ? 'Guardado ' + archivo : 'Guardado cancelado.')
    } catch {
      avisar('No pude guardar. Activa el panel y vuelve a intentarlo.')
    }
  }
}
