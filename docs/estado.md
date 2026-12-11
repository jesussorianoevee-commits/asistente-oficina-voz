# Estado del equipo — Asistente de oficina por voz (Deskathon 2026)

Actualizado: viernes 11 dic 2026, ~09:55 CST. Dueño: Muse.
Regla: cada PR actualiza su línea en esta tabla antes de fusionarse.
Formato de actualización: estado · rama/commit · qué probé y resultado ·
bloqueo o decisión pendiente · siguiente acción y dueño.

Verificación de Muse del 11 dic ~09:15: PR #11 fusionado y publicado en Render
(verificado en vivo: sesión 201, `/api/workbook` 200 con hojas, corrección
Centro 100→110, revisión 1). Validador del contrato: 14/14 escenarios válidos.
Backend verificado por Muse leyendo el código: archivos ≤198 líneas, fórmulas
reales con valores cacheados, atomicidad, aislamiento por sesión, idempotencia,
conflicto 409. `memoria.py` en `main` importa `plan` de `arquitecto_llm`.

## Dirección nueva (11 dic 09:54, decisión de Humberto): de demo a funcional

El producto deja de ser solo el caso de ventas. Excel funcional por voz, de
cualquier tipo, no solo de precios. Detalle en `plan-excel-por-voz.md`
(sección "Versión funcional, no solo demo").

**Entra hoy:** hoja en blanco desde cero (elegir demo de ventas o libro vacío
al iniciar); cualquier tabla dictada; sumas y fórmulas por voz (SUMA,
PROMEDIO, MÁXIMO, MÍNIMO, CONTAR, SI, BUSCARV); gráficas por voz (barras,
líneas, circular) con nueva operación `add_chart`; formato básico (títulos,
negritas). Word y PowerPoint siguen.

**No entra hoy:** tablas dinámicas, formato condicional complejo, macros,
todas las funciones de Excel (son cientos).

**Reparto:** contrato (Claude): `add_chart` + sesión en blanco. Backend
(Humberto): `add_chart` con openpyxl + libro vacío. Frontend (Codex):
elegir demo o hoja en blanco al iniciar. Video: caso de ventas + un momento
de hoja en blanco, suma y gráfica.

**Criterio:** si una persona ciega pide por voz una tabla cualquiera, le pone
una suma y una gráfica y descarga el archivo que abre en Excel, es funcional.

## Tablero

| Integrante | Rama | Estado | Commit / PR | Bloqueo / pendiente | Siguiente |
|---|---|---|---|---|---|
| Muse | `ia/muse-coordinacion` | Tablero al día; plan funcional registrado | PR #3, #7, #10 | Nada | docs/demo.md (guion); monitoreo de PRs |
| Claude | `ia/claude-arquitecto-llm` | PR #9 FUSIONADO: Arquitecto con Groq (openai/gpt-oss-120b), GROQ_API_KEY, salida JSON por esquema, respaldo de reglas; 171 líneas | PR #9 | Contrato: agregar `add_chart` y sesión en blanco | Verificar en vivo con llave |
| Codex | `ia/codex-frontend` | Frontend fusionado (PR #4 y #11): micrófono, narración, libro en vivo en la página | PR #4, #11 | Elegir demo o hoja en blanco al iniciar | Conectar con el backend real: `POST /api/sessions`, descarga |
| Humberto | `humano/humberto-backend` | PR #8 y #11 FUSIONADOS; servicio Render en vivo con la versión nueva | `dba5452`, PR #8, #11 | Poner en marcha `add_chart` y libro vacío; cambiar rama principal a `main` | Probar flujo completo en vivo con llave |
| Antigravity | `ia/antigravity-seguridad` | Sin iniciar en `main` (no hay `tests/` ni `docs/seguridad.md`) | — | — | Caso de prueba del primer flujo; tests/** y docs/seguridad.md |

## Hito 1 (jueves): escuchar un comando, cambiar una celda, anunciar su valor, exportar un XLSX que abra

Estado: cumplido y publicado en Render. Validador 14/14 verde. Libro en vivo
en la página (PR #11).

## Viernes 11 dic: integración y pruebas

- Poner GROQ_API_KEY en Render: HECHO por Humberto; verificado en vivo.
- Versión funcional: hoja en blanco, cualquier tabla, sumas, gráficas.
- Conectar frontend con el backend real; probar micrófono y lector de pantalla.
- Probar el flujo completo desde una sesión nueva; Antigravity reproduce el flujo.
- Grabar primer video y guardar entrega preliminar cuando esté disponible.
- Conectar Word solo después de que Excel pase la prueba completa.

## Decisiones pendientes

1. **LLM del Arquitecto: RESUELTO (Groq gratis).** Claude fusionó el PR #9 con
   Groq (openai/gpt-oss-120b, llave `GROQ_API_KEY`, respaldo de reglas).
   La llave gratis `gsk_` de console.groq.com sí sirve. Sin llave la demo
   funciona igual, por reglas. Hueco 4 resuelto de facto por el motor propio
   del backend; `xlrecalc` solo haría falta para Excel arbitrario con
   cualquier fórmula.
2. **Alcance: funcional general, no solo precios/demo (11 dic 09:54).**
   Hoja en blanco, cualquier tabla, sumas, gráficas de barras/líneas/circular.
3. Rama principal: cambiar a `main` en Settings (sigue `ia/claude-contrato`).
4. Registro del equipo: verificar el diálogo de privacidad (vencía jueves 18:00).
5. Render: cuenta humbertosorianotrujillo@gmail.com (Humberto's workspace,
   HOBBY); jesussorianoevee@gmail.com no tiene cuenta de Render.
