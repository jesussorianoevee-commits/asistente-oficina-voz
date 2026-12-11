# Estado del equipo — Asistente de oficina por voz (Deskathon 2026)

Actualizado: viernes 11 dic 2026, ~08:00 CST. Dueño: Muse.
Regla: cada PR actualiza su línea en esta tabla antes de fusionarse.
Formato de actualización: estado · rama/commit · qué probé y resultado ·
bloqueo o decisión pendiente · siguiente acción y dueño.

Verificación de Muse del 11 dic ~08:00: PR #8 fusionado (backend en `main`),
PR #9 fusionado (Arquitecto con Groq). Servicio Render creado. Validador del
contrato: 14/14 escenarios válidos. Backend verificado por Muse leyendo el
código: archivos ≤198 líneas, fórmulas reales con valores cacheados,
atomicidad, aislamiento por sesión, idempotencia, conflicto 409.
`memoria.py` en `main` importa `plan` de `arquitecto_llm`: el LLM está conectado.

## Tablero

| Integrante | Rama | Estado | Commit / PR | Bloqueo / pendiente | Siguiente |
|---|---|---|---|---|---|
| Muse | `ia/muse-coordinacion` | Tablero al día; investigación de huecos entregada; adaptación Groq lista (Claude hizo su propia versión Groq, la de Muse ya no hace falta) | PR #3, #7, #10 | Nada | docs/demo.md (guion); monitoreo de PRs |
| Claude | `ia/claude-arquitecto-llm` | PR #9 FUSIONADO: Arquitecto con Groq (openai/gpt-oss-120b), GROQ_API_KEY, salida JSON por esquema, respaldo de reglas; 171 líneas | PR #9 | Poner GROQ_API_KEY en Render (lo hace Humberto) | Verificar en vivo con llave |
| Codex | `ia/codex-frontend` | Frontend fusionado (PR #4): micrófono, narración, `/api/commands` | PR #4 | Backend ya en `main` | Conectar con el backend real: `POST /api/sessions`, descarga |
| Humberto | `humano/humberto-backend` | PR #8 FUSIONADO: backend en `main`, primer flujo integrado Excel + Word; servicio Render creado: asistente-oficina-voz.onrender.com | `88bfaaaf`, merge `9b91dcd3`, PR #8 | Poner GROQ_API_KEY en variables de entorno de Render; cambiar rama principal a `main` | Probar flujo completo en vivo con llave |
| Antigravity | `ia/antigravity-seguridad` | Sin iniciar en `main` (no hay `tests/` ni `docs/seguridad.md`) | — | — | Caso de prueba del primer flujo; tests/** y docs/seguridad.md |

## Hito 1 (jueves): escuchar un comando, cambiar una celda, anunciar su valor, exportar un XLSX que abra

Estado: backend + LLM en `main`, servicio Render creado (primer despliegue en
curso al reportar). Falta la prueba completa en vivo con llave (voz → celda →
anuncio → XLSX que abra). Validador 14/14 verde.

## Viernes 11 dic: integración y pruebas

- Poner GROQ_API_KEY en Render y verificar que la app responda en la URL.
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
2. Rama principal: cambiar a `main` en Settings (sigue `ia/claude-contrato`).
3. Registro del equipo: verificar el diálogo de privacidad (vencía jueves 18:00).
4. Render: cuenta humbertosorianotrujillo@gmail.com (Humberto's workspace,
   HOBBY); jesussorianoevee@gmail.com no tiene cuenta de Render.
