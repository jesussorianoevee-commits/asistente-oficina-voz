# Estado del equipo — Asistente de oficina por voz (Deskathon 2026)

Actualizado: viernes 11 dic 2026, ~06:50 CST. Dueño: Muse.
Regla: cada PR actualiza su línea en esta tabla antes de fusionarse.
Formato de actualización: estado · rama/commit · qué probé y resultado ·
bloqueo o decisión pendiente · siguiente acción y dueño.

Verificación de Muse del 11 dic ~06:50: PR #8 fusionado (backend en `main`).
PR #9 en borrador. Validador del contrato: 14/14 escenarios válidos.
Backend verificado por Muse leyendo el código (commit 88bfaaaf): 7 archivos,
todos ≤198 líneas, fórmulas reales con valores cacheados, atomicidad,
aislamiento por sesión, idempotencia, conflicto 409.

## Tablero

| Integrante | Rama | Estado | Commit / PR | Bloqueo / pendiente | Siguiente |
|---|---|---|---|---|---|
| Muse | `ia/muse-coordinacion` | Tablero al día; investigación de huecos entregada; adaptación Groq gratis lista y verificada (176 líneas) | PR #3, #7 | Decisión LLM de Humberto | docs/demo.md (guion); monitoreo de PRs |
| Claude | `ia/claude-arquitecto-llm` | PR #9 borrador: Arquitecto con LLM; cambió de proveedor 2 veces: Opus (ANTHROPIC_API_KEY) → Grok xAI (XAI_API_KEY, grok-4.7, de pago) | PR #9 (borrador, base `humano/humberto-backend`) | Decisión LLM: Groq gratis vs Grok de pago vs solo reglas | Reemplazar por el archivo Groq de Muse si Humberto elige gratis; en Render, poner GROQ_API_KEY en variables de entorno, nunca en el repo ni en el navegador |
| Codex | `ia/codex-frontend` | Frontend fusionado (PR #4): micrófono, narración, `/api/commands` | PR #4 | Backend ya en `main` | Conectar con el backend real: `POST /api/sessions`, descarga |
| Humberto | `humano/humberto-backend` | PR #8 FUSIONADO: backend en `main`, primer flujo integrado Excel + Word | `88bfaaaf`, merge `9b91dcd3`, PR #8 | Decidir LLM (Groq gratis / Grok pago / reglas); cambiar rama principal a `main` | Probar flujo completo en vivo; integrar PR #9 |
| Antigravity | `ia/antigravity-seguridad` | Sin iniciar en `main` (no hay `tests/` ni `docs/seguridad.md`) | — | — | Caso de prueba del primer flujo; tests/** y docs/seguridad.md |

## Hito 1 (jueves): escuchar un comando, cambiar una celda, anunciar su valor, exportar un XLSX que abra

Estado: backend en `main`; falta la prueba completa en vivo (voz → celda → anuncio → XLSX que abra).
Validador 14/14 verde.

## Viernes 11 dic: integración y pruebas

- Conectar frontend con el backend real; probar micrófono y lector de pantalla.
- Probar el flujo completo desde una sesión nueva; Antigravity reproduce el flujo.
- Grabar primer video y guardar entrega preliminar cuando esté disponible.
- Conectar Word solo después de que Excel pase la prueba completa.

## Decisiones pendientes

1. **LLM del Arquitecto (decide Humberto):** Claude puso Grok de xAI (de pago,
   `XAI_API_KEY`, grok-4.7) en PR #9. Recomendación de Muse: Groq gratis
   (Llama 3.3 70B, sin tarjeta, llave `GROQ_API_KEY`); archivo adaptado listo
   y verificado en `workspace/goals/deskathon-2026/files/arquitecto-groq/`.
   Sin llave la demo funciona igual, por reglas. Hueco 4 resuelto de facto
   por el motor propio del backend; `xlrecalc` solo haría falta para Excel
   arbitrario con cualquier fórmula. Pendiente para Claude: en Render, poner
   GROQ_API_KEY en las variables de entorno; nunca en el repo ni en el
   navegador. La llave la crea Humberto en console.groq.com.
2. Rama principal: cambiar a `main` en Settings (sigue `ia/claude-contrato`).
3. Registro del equipo: verificar el diálogo de privacidad (vencía jueves 18:00).
