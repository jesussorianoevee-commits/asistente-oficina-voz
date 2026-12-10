# Asistente de oficina por voz

Un asistente con agentes de IA que permite a una persona ciega crear
documentos de oficina hablando. **La voz es el teclado.**

La persona habla, el agente construye el documento y le narra por voz, a
detalle, cómo se va generando: qué puso en cada parte y cómo quedó. Al
final descarga el archivo terminado y sabe exactamente qué hay dentro, sin
haber visto la pantalla.

## Qué hace

- **Excel ejecutivo:** cualquier tipo (precios, tablas, hoja en blanco
  desde cero), con fórmulas reales (SUMA, PROMEDIO, BUSCARV, SI...) y
  formato profesional.
- **Word:** cartas, registros, solicitudes (.docx).
- **PowerPoint:** presentaciones (.pptx).
- **Templates gratuitos y predeterminados,** explicados por voz antes de
  elegir.
- **Memoria:** recuerda cada archivo creado; la persona puede pedir que
  lo actualice o preguntar qué hay en él.
- Los archivos se abren en Office y en Google Docs / Sheets / Slides.

## Agentes (internos)

1. **Escucha** — voz a texto + entender qué documento y qué datos.
2. **Arquitecto** — planea columnas, fórmulas y formato.
3. **Constructor** — escribe el archivo (.xlsx con openpyxl, .docx con
   python-docx, .pptx con python-pptx).
4. **Narrador** — explica por voz, paso a paso, qué se generó y dónde,
   y lee los totales.

## Stack

Python + Flask, SQLite, frontend de una sola página sin build. Voz en el
navegador (Web Speech API, español es-MX).

Estructura: `backend/` (Flask + agentes), `frontend/` (micrófono y
narración), `contracts/` (contrato JSON v1), `tests/`, `docs/`. Cada
integrante trabaja en su rama y abre un PR a `main` (ver
`docs/arquitectura.md`).

## Cómo correrlo

```bash
pip install -r requirements.txt
python backend/app.py
```

Abrir http://localhost:5000, pulsar el micrófono y hablar.

## Deskathon 2026

Proyecto del Deskathon 2026, tema «Agentes para todos». Equipo Jesús
Soriano, en línea desde Aguascalientes.
