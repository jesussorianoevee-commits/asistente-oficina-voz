# Estado del equipo — Asistente de oficina por voz (Deskathon 2026)

Actualizado: viernes 11 dic 2026, ~11:05 CST. Dueño: Muse.
Regla: cada PR actualiza su línea en esta tabla antes de fusionarse.
Formato de actualización: estado · rama/commit · qué probé y resultado ·
bloqueo o decisión pendiente · siguiente acción y dueño.

Verificación de Muse del 11 dic ~10:31: PR #12 y #13 fusionados y publicados
en Render (verificado en vivo: sesión en blanco 201, tabla dictada, suma
=SUM(B2:B3) = 130, gráfica de barras real en el xlsx). Validador del contrato:
14/14 escenarios válidos. `memoria.py` en `main` importa `plan` de
`arquitecto_llm`.

## Dirección nueva (11 dic 09:54, decisión de Humberto): de demo a funcional

Excel funcional por voz, de cualquier tipo, no solo de precios. HECHO y
publicado (PR #12 y #13): hoja en blanco, cualquier tabla, sumas y fórmulas,
gráficas (barras, líneas, circular). Detalle en `plan-excel-por-voz.md`.

## Cuentas de usuario con inicio de sesión por voz (11 dic ~11:10, decisión de Humberto)

Se hace ahora, con el patrón de Industrialpedia (usuarios, hash, sesión por
cookie, cada quien ve solo sus archivos; sin copiar código). **Dueño: Claude**
(backend, con Humberto; documenta las rutas en `contracts/`). Registro +
login por voz (la contraseña nunca se lee en voz alta), libros guardados por
usuario en SQLite, memoria entre sesiones. **El flujo anónimo no se toca:**
el video no depende de esto. Límite honesto: en Render gratis el SQLite se
borra al redesplegar; para el producto real hace falta Postgres. Detalle en
`plan-excel-por-voz.md`.

## Interfaz como Excel (11 dic ~11:03, decisión de Humberto)

La pantalla debe verse como Excel, con las opciones integradas, no como una
página web. Hoy es columna centrada con tarjetas y el libro es una tarjeta
más. Detalle en `plan-excel-por-voz.md` (sección "Interfaz como Excel").

**Resumen:** la hoja ocupa la pantalla; barra de herramientas arriba (sesión,
micrófono, narración, modo); la caja del pedido es la barra de fórmulas (con
la celda activa a la izquierda); pestañas de hojas abajo; barra de estado
abajo (revisión, celda activa, voz); descargas como botones de la barra;
gráficas sobre la hoja. La voz y el lector de pantalla mandan: micrófono
grande, narración, foco y aria se quedan. **HECHA por Muse (PR #16, por
fusionar): Codex no estará; sin cambios de lógica, solo layout + 2 líneas en
app.js (celda activa en la barra de fórmulas). Verificado: sintaxis JS OK,
HTML sin etiquetas sin cerrar, los 21 IDs que usa app.js existen, CSS con
llaves balanceadas.**

## Tablero

| Integrante | Rama | Estado | Commit / PR | Bloqueo / pendiente | Siguiente |
|---|---|---|---|---|---|
| Muse | `ia/muse-coordinacion` | Tablero al día; plan funcional e interfaz Excel registrados | PR #3, #7, #10 | Nada | docs/demo.md (guion); monitoreo de PRs |
| Claude | `ia/claude-arquitecto-llm` | PR #9, #12, #13 FUSIONADOS: Groq, contrato v1.2, Excel funcional | PR #9, #12, #13 | **Nuevo: cuentas de usuario con login por voz (ver plan)** | Cuentas (SQLite, registro/login, archivos por usuario) |
| Codex | `ia/codex-frontend` | No estará (11 dic); Muse hizo la interfaz como Excel (PR #16) | PR #4, #11 | Fusionar PR #16 | Probar micrófono y lector de pantalla |
| Humberto | `humano/humberto-backend` | PR #8, #11, #13 FUSIONADOS; servicio Render en vivo con la versión nueva | `dad0c5b`, PR #8, #11, #13 | Cambiar rama principal a `main` | Probar flujo completo en vivo con llave; video |
| Antigravity | `ia/antigravity-seguridad` | Sin iniciar en `main` (no hay `tests/` ni `docs/seguridad.md`) | — | — | Caso de prueba del primer flujo; tests/** y docs/seguridad.md |

## Hito 1 (jueves): escuchar un comando, cambiar una celda, anunciar su valor, exportar un XLSX que abra

Estado: cumplido y publicado en Render. Validador 14/14 verde. Libro en vivo
en la página (PR #11). Excel funcional (PR #13).

## Viernes 11 dic: integración y pruebas

- GROQ_API_KEY en Render: HECHO por Humberto; verificado en vivo.
- Versión funcional: HECHA y publicada (hoja en blanco, sumas, gráficas).
- Interfaz como Excel (Codex): rehacer el layout; la voz manda.
- Cuentas de usuario con login por voz (Claude): registro/login, libros por usuario en SQLite; el flujo anónimo no se toca.
- Probar el micrófono y el lector de pantalla en persona.
- Probar el flujo completo desde una sesión nueva; Antigravity reproduce el flujo.
- Grabar primer video y guardar entrega preliminar cuando esté disponible.
- Conectar Word solo después de que Excel pase la prueba completa.

## Decisiones pendientes

1. **LLM del Arquitecto: RESUELTO (Groq gratis).** Claude fusionó el PR #9 con
   Groq (openai/gpt-oss-120b, llave `GROQ_API_KEY`, respaldo de reglas).
   La llave gratis `gsk_` de console.groq.com sí sirve. Sin llave la demo
   funciona igual, por reglas.
2. **Alcance: funcional general, no solo precios/demo (11 dic 09:54).**
   HECHO (PR #12 y #13).
3. **Interfaz como Excel (11 dic ~11:03).** HECHA por Muse (PR #16, por fusionar).
4. Rama principal: cambiar a `main` en Settings (sigue `ia/claude-contrato`).
5. Registro del equipo: verificar el diálogo de privacidad (vencía jueves 18:00).
6. Render: cuenta humbertosorianotrujillo@gmail.com (Humberto's workspace,
   HOBBY); auto-deploy On Commit con GitHub; si en ~10 min no se publica solo,
   lanzar despliegue manual.
