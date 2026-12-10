# Estado del equipo — Asistente de oficina por voz (Deskathon 2026)

Actualizado: jueves 10 dic 2026, ~16:40 CST. Dueño: Muse.
Regla: cada PR actualiza su línea en esta tabla antes de fusionarse.
Formato de actualización: estado · rama/commit · qué probé y resultado ·
bloqueo o decisión pendiente · siguiente acción y dueño.

Verificación de Muse del 10 dic ~16:40: los 5 PRs están fusionados, no
hay PRs abiertos. Validador del contrato corrido por Muse: 14/14
escenarios válidos. Frontend verificado: `app.js` llama a
`/api/commands`, usa SpeechRecognition y speechSynthesis.

## Tablero

| Integrante | Rama | Estado | Commit / PR | Bloqueo / pendiente | Siguiente |
|---|---|---|---|---|---|
| Muse | `ia/muse-coordinacion` | `main` creado con esqueleto (PR #3 fusionado); tablero y automatización en `main`; investigación de huecos entregada; verificación del repo hecha | `a6da4b0f`, PR #3 | Cambiar rama principal a `main` en Settings (sigue `ia/claude-contrato`) | docs/demo.md (guion) y monitoreo de PRs |
| Claude | `ia/claude-contrato` | Contrato v1.1 con huecos 1–13 decididos (PR #5); 14 escenarios, validador verde; renombres (PR #1); AGENTS.md + contexto.sh (PR #2) | PR #5, #1, #2 | Hueco 4 pendiente de decisión de Humberto | Apoyar al backend en dudas del contrato |
| Codex | `ia/codex-frontend` | Frontend fusionado (PR #4): micrófono, narración, `/api/commands` | PR #4 | Esperar backend (`POST /api/sessions`, descarga) | Conectar con el backend real |
| Humberto | `humano/humberto-backend` | Sin iniciar en `main` (no existe `backend/`) | — | Decidir hueco 4; verificar registro del equipo antes de las 18:00 | Backend + cálculo + XLSX/DOCX; integrar PRs |
| Antigravity | `ia/antigravity-seguridad` | Sin iniciar en `main` (no hay `tests/` ni `docs/seguridad.md`) | — | — | Caso de prueba del primer flujo; tests/** y docs/seguridad.md |

## Hito 1 (jueves): escuchar un comando, cambiar una celda, anunciar su valor, exportar un XLSX que abra

Estado: en curso. Contrato listo, frontend listo, falta el backend.
Validador 14/14 verde.

## Decisiones pendientes

1. **Hueco 4, motor de cálculo (decide Humberto):** default de Claude
   es motor propio en Python, solo la lista blanca, suficiente para la
   demo. Recomendación verificada de Muse: `xlrecalc==0.16.0` (demo
   completo verificado 20→10, 461 funciones, sirve para cualquier tipo
   de Excel). LibreOffice descartado por ambos para Render free.
2. Rama principal: cambiar a `main` en Settings.
3. Registro del equipo: verificar el diálogo de privacidad antes de las
   18:00 del jueves.
