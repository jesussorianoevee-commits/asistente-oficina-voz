# Estado del equipo — Asistente de oficina por voz (Deskathon 2026)

Actualizado: viernes 11 dic 2026, ~11:40 CST. Dueño: Muse.
Regla: cada PR actualiza su línea en esta tabla antes de fusionarse.
Formato de actualización: estado · rama/commit · qué probé y resultado ·
bloqueo o decisión pendiente · siguiente acción y dueño.

Verificación de Muse del 11 dic ~11:40 (Render, main 56b15782, PR #18):
sesión en blanco 201, tabla dictada 6 celdas, =SUM(B2:B3) = 130, gráfica de
barras real en el xlsx, hoja nueva Compras por voz, «Lee el libro» funciona.
Antes del #18, Groq se saturó (429 repetidos, la suma quedó en 0) y el
respaldo de reglas no entró; el #18 lo ataca con Qwen.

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
borra al redesplegar; para el producto real hace falta Postgres. **PENDIENTE:
el trabajo no ha llegado al repo (sin PR ni rama, verificado 11 dic ~11:30).**
Detalle en `plan-excel-por-voz.md`.

## Interfaz como Excel (11 dic ~11:03, decisión de Humberto)

La pantalla debe verse como Excel, con las opciones integradas, no como una
página web. **HECHA por Muse (PR #16, por fusionar): Codex no estará; sin
cambios de lógica, solo layout + 2 líneas en app.js (celda activa en la barra
de fórmulas). Verificado: sintaxis JS OK, HTML sin etiquetas sin cerrar, los
21 IDs que usa app.js existen, CSS con llaves balanceadas.** La voz y el
lector de pantalla mandan: micrófono grande, narración, foco y aria se quedan.
Detalle en `plan-excel-por-voz.md`.

## Tablero

| Integrante | Rama | Estado | Commit / PR | Bloqueo / pendiente | Siguiente |
|---|---|---|---|---|---|
| Muse | `ia/muse-coordinacion` | Tablero al día; plan, interfaz (PR #16) y guion del video (docs/demo.md) listos | PR #3, #7, #10, #16 | Fusionar PR #16 | Monitoreo de PRs; video |
| Claude | `ia/claude-arquitecto-llm` | PR #9, #12, #13, #14, #15, #17, #18 FUSIONADOS: Groq, contrato v1.2, Excel funcional, pestañas, funciones corporativas, Qwen | PR #9, #12–#15, #17, #18 | **Cuentas de usuario: no han llegado al repo** | Cuentas (SQLite, registro/login, archivos por usuario) |
| Codex | `ia/codex-frontend` | No estará (11 dic); Muse hizo la interfaz como Excel (PR #16) | PR #4, #11 | Fusionar PR #16 | Probar micrófono y lector de pantalla |
| Humberto | `humano/humberto-backend` | PR #8, #11, #13, #14, #15, #17, #18 FUSIONADOS; main en 56b15782, Render en vivo verificado 11:40 | `56b15782` | Cambiar rama principal a `main` | Fusionar PR #16; probar flujo completo en vivo con llave; video |
| Antigravity | `ia/antigravity-seguridad` | Sin iniciar en `main` (no hay `tests/` ni `docs/seguridad.md`) | — | — | Caso de prueba del primer flujo; tests/** y docs/seguridad.md |

## Hito 1 (jueves): escuchar un comando, cambiar una celda, anunciar su valor, exportar un XLSX que abra

Estado: cumplido y publicado en Render. Validador 14/14 verde. Libro en vivo
en la página (PR #11). Excel funcional (PR #13). Qwen como respaldo (PR #18).

## Viernes 11 dic: integración y pruebas

- GROQ_API_KEY en Render: HECHO por Humberto; verificado en vivo.
- Versión funcional: HECHA y publicada (hoja en blanco, sumas, gráficas,
  pestañas nuevas, funciones corporativas, lectura del libro por voz).
- Interfaz como Excel (PR #16): POR FUSIONAR.
- Cuentas de usuario con login por voz (Claude): PENDIENTE, no ha llegado.
- Probar el micrófono y el lector de pantalla en persona.
- Probar Word con las cifras corregidas (Excel + Word con la misma revisión).
- Grabar el video (guion en docs/demo.md) y guardar entrega preliminar.
- Conectar Word solo después de que Excel pase la prueba completa.

## Decisiones pendientes

1. **LLM del Arquitecto: RESUELTO (Groq gratis + Qwen de respaldo).**
   PR #9 (Groq gpt-oss-120b) y PR #18 (Qwen como respaldo). La llave gratis
   `gsk_` de console.groq.com sí sirve. Sin llave la demo funciona por reglas.
2. **Alcance: funcional general, no solo precios/demo (11 dic 09:54).**
   HECHO (PR #12, #13, #14, #15, #17).
3. **Interfaz como Excel (11 dic ~11:03).** HECHA por Muse, PR #16 por fusionar.
4. **Cuentas de usuario (11 dic ~11:10).** Asignado a Claude; PENDIENTE.
5. Rama principal: cambiar a `main` en Settings (sigue `ia/claude-contrato`).
6. Registro del equipo: verificar el diálogo de privacidad (vencía jueves 18:00).
7. Render: cuenta humbertosorianotrujillo@gmail.com (Humberto's workspace,
   HOBBY); auto-deploy On Commit con GitHub; si en ~10 min no se publica solo,
   lanzar despliegue manual.
