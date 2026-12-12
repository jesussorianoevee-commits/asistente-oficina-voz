const base = 'http://schemas.openxmlformats.org/'
const rel = base + 'officeDocument/2006/relationships'
const mime = 'application/vnd.openxmlformats-officedocument.'
const xml = value => String(value).replaceAll('&', '&amp;').replaceAll('<', '&lt;').replaceAll('>', '&gt;')

// ZIP sin compresión para los pocos XML de un informe de hasta 50 filas.
function empaquetar(partes, tipo) {
  const bytes = new TextEncoder()
  const u16 = n => [n & 255, (n >>> 8) & 255]
  const u32 = n => [...u16(n), ...u16(n >>> 16)]
  const bloques = [], indice = []
  let posicion = 0
  for (const [ruta, contenido] of Object.entries(partes)) {
    const datos = bytes.encode(contenido)
    const nombre = bytes.encode(ruta)
    let crc = -1
    for (const b of datos) {
      crc ^= b
      for (let i = 0; i < 8; i++) crc = (crc >>> 1) ^ (crc & 1 ? 0xedb88320 : 0)
    }
    const cabecera = [...u16(20), ...u32(0), ...u16(0), ...u16(33), ...u32(~crc),
      ...u32(datos.length), ...u32(datos.length), ...u16(nombre.length), ...u16(0)]
    const local = new Uint8Array([80,75,3,4, ...cabecera, ...nombre])
    bloques.push(local, datos)
    indice.push(80,75,1,2, ...u16(20), ...cabecera, ...u32(0), ...u32(0), ...u16(0),
      ...u32(posicion), ...nombre)
    posicion += local.length + datos.length
  }
  const cantidad = bloques.length / 2
  const fin = [80,75,5,6, ...u32(0), ...u16(cantidad), ...u16(cantidad),
    ...u32(indice.length), ...u32(posicion), ...u16(0)]
  return new Blob([...bloques, new Uint8Array(indice), new Uint8Array(fin)], {type: mime + tipo})
}

function relaciones(tipo, rutas) {
  return '<Relationships xmlns="' + base + 'package/2006/relationships">' +
    rutas.map((ruta, i) => `<Relationship Id="rId${i+1}" Type="${rel}/${tipo}" Target="${ruta}"/>`).join('') +
    '</Relationships>'
}

function paquete(tipos) {
  return {
    '[Content_Types].xml': '<Types xmlns="' + base + 'package/2006/content-types">' +
      '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>' +
      Object.entries(tipos).map(([ruta, tipo]) =>
        `<Override PartName="/${ruta}" ContentType="${mime}${tipo}+xml"/>`).join('') + '</Types>',
    '_rels/.rels': relaciones('officeDocument', [Object.keys(tipos)[0]])
  }
}

const columnas = ['Sucursal', 'Ventas', 'Presupuesto', 'Desviación']
function hoja(filas) {
  const datos = filas.map((fila, i) => {
    const celdas = fila.map((v, j) => {
      const ref = 'ABCD'[j] + (i + 1)
      if (typeof v === 'string') {
        const literal = v.replace(/_x([a-f0-9]{4})_/gi, '_x005F_x$1_')
        return `<c r="${ref}" t="inlineStr"><is><t>${xml(literal)}</t></is></c>`
      }
      const contenido = typeof v === 'number' ? `<v>${v}</v>` : `<f>${v[0]}</f><v>${v[1]}</v>`
      return `<c r="${ref}">${contenido}</c>`
    }).join('')
    return `<row r="${i+1}">${celdas}</row>`
  }).join('')
  return `<worksheet xmlns="${base}spreadsheetml/2006/main"><cols><col min="1" max="1" width="28" customWidth="1"/><col min="2" max="4" width="18" customWidth="1"/></cols><sheetData>${datos}</sheetData></worksheet>`
}

export function excel({filas}) {
  const hojas = {
    Resumen: [columnas, ...filas.map((f, i) => [f.sucursal, ['Ventas!B' + (i+2), f.ventas],
      ['Presupuesto!B' + (i+2), f.meta], [`B${i+2}-C${i+2}`, f.desviacion]])],
    Ventas: [['Sucursal', 'Importe'], ...filas.map(f => [f.sucursal, f.ventas])],
    Presupuesto: [['Sucursal', 'Importe'], ...filas.map(f => [f.sucursal, f.meta])]
  }
  const nombres = Object.keys(hojas)
  const rutas = nombres.map((_, i) => 'worksheets/sheet' + (i+1) + '.xml')
  const tipos = {'xl/workbook.xml': 'spreadsheetml.sheet.main'}
  const partes = {}
  nombres.forEach((nombre, i) => {
    tipos['xl/' + rutas[i]] = 'spreadsheetml.worksheet'
    partes['xl/' + rutas[i]] = hoja(hojas[nombre])
  })
  return empaquetar({...paquete(tipos), ...partes,
    'xl/_rels/workbook.xml.rels': relaciones('worksheet', rutas),
    'xl/workbook.xml': `<workbook xmlns="${base}spreadsheetml/2006/main" xmlns:r="${rel}"><sheets>` +
      nombres.map((n, i) => `<sheet name="${n}" sheetId="${i+1}" r:id="rId${i+1}"/>`).join('') +
      '</sheets></workbook>'
  }, 'spreadsheetml.sheet')
}

export function word({revision, ejemplo, filas}) {
  const parrafo = (t, destacado) => '<w:p><w:r>' + (destacado ? '<w:rPr><w:b/></w:rPr>' : '') +
    '<w:t>' + xml(t) + '</w:t></w:r></w:p>'
  const datos = [columnas, ...filas.map(f => [f.sucursal, f.ventas, f.meta,
    (f.desviacion > 0 ? '+' : '') + f.desviacion])]
  const contenido = datos.map((fila, i) => '<w:tr>' + (i === 0 ? '<w:trPr><w:tblHeader/></w:trPr>' : '') +
    fila.map(v => '<w:tc>' + parrafo(v, i === 0) + '</w:tc>').join('') + '</w:tr>').join('')
  return empaquetar({...paquete({'word/document.xml': 'wordprocessingml.document.main'}),
    'word/document.xml': `<w:document xmlns:w="${base}wordprocessingml/2006/main"><w:body>` +
      parrafo('Ventas y presupuesto · Revisión ' + revision, true) +
      parrafo((ejemplo ? 'Ejemplo. ' : '') + 'La desviación es la venta menos la meta.') +
      '<w:tbl><w:tblGrid>' + '<w:gridCol w:w="2250"/>'.repeat(4) +
      '</w:tblGrid>' + contenido + '</w:tbl></w:body></w:document>'
  }, 'wordprocessingml.document')
}
