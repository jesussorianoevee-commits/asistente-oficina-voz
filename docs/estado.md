# Estado del equipo — Asistente de oficina por voz (Deskathon 2026)

Actualizado: jueves 10 dic 2026, ~16:00 CST. Dueño: Muse.
Regla: cada PR actualiza su línea en esta tabla antes de fusionarse.
Formato de actualización: estado · rama/commit · qué probé y resultado ·
bloqueo o decisión pendiente · siguiente acción y dueño.

## Tablero

| Integrante | Rama | Estado | Commit | Bloqueo / pendiente | Siguiente |
|---|---|---|---|---|---|
| Muse | `ia/muse-coordinacion` | `main` creado con esqueleto (README, requirements, .gitignore, docs/arquitectura.md, docs/documento-maestro.md), verificado en GitHub | `a6da4b0f` | Cambiar rama principal a `main` en Settings (sigue `ia/claude-contrato`) | docs/demo.md (guion) y monitoreo de PRs |
| Claude | `ia/claude-contrato` | Contrato JSON v1 listo: README del contrato, 6 recorridos, validador | `f0a4f809` | 9 huecos del contrato por decidir antes de programar | Resolver huecos con Humberto y Codex; actualizar examples.json |
| Humberto | `humano/humberto-backend` | Sin iniciar | — | Verificar registro del equipo antes de las 18:00 si sigue pendiente | backend + cálculo + XLSX/DOCX; integrar PRs |
| Codex | `ia/codex-frontend` | Sin iniciar | — | Esperar decisión de huecos (afecta al frontend) | frontend: micrófono, narración, accesibilidad, descargas |
| Antigravity | `ia/antigravity-seguridad` | Sin iniciar | — | — | Caso de prueba del primer flujo; tests/** y docs/seguridad.md |

## Hito 1 (jueves): escuchar un comando, cambiar una celda, anunciar su valor, exportar un XLSX que abra

Estado: en curso. Falta: decisión de huecos + backend + frontend.

## Decisiones pendientes

1. Los 9 huecos del contrato (ver contracts/README.md, sección Huecos).
   Investigación a fondo en curso (Muse, 10 dic ~16:00); la propuesta
   llega para decidir entre Humberto, Claude y Codex.
2. Rama principal: cambiar a `main` en Settings.
3. Registro del equipo: verificar el diálogo de privacidad antes de las
   18:00 del jueves.
