# Estado del equipo — Asistente de oficina por voz (Deskathon 2026)

Actualizado: viernes 11 dic 2026, ~13:47 CST. Dueño: Muse.
Regla: cada PR actualiza su línea en esta tabla antes de fusionarse.
Formato de actualización: estado · rama/commit · qué probé y resultado ·
bloqueo o decisión pendiente · siguiente acción y dueño.

Verificación de Muse del 11 dic ~13:45 (Render, main 783b005):
subida completa de punta a punta con un Excel real (ver abajo). Lección del
día: un despliegue puede decir Live y servir código viejo — verificar siempre
el contenido servido (tamaño de app.js), no solo el estado del deploy.
Ojo: Groq se satura a ratos (429) y la instancia gratuita corta conexiones;
calentar el servicio antes de grabar.

Rama principal: `main` desde el 11 dic ~11:55 (antes `ia/claude-contrato`).
Las ramas nuevas salen de `main` y fusionan limpio. Los PR #16 y #10
quedaron reemplazados por #20 y #21 (base vieja, conflictos).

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
borra al redesplegar; para el producto real hace falta Postgres.
**HECHO (PR #28, Claude):** por decisión de Humberto (11 dic tarde) la cuenta
es gratis y sin registro (sin correo ni contraseña): cookie + SQLite. Al
entrar, saludo por voz que pregunta si hay discapacidad visual (voz o botón).
Contrato decisión 24.

## Interfaz como Excel (11 dic ~11:03, decisión de Humberto)

La pantalla debe verse como Excel, con las opciones integradas, no como una
página web. **HECHA y FUSIONADA (PR #20, merge 837aba94) y PUBLICADA
(main 9ce71ce5, verificado en vivo 12:13):** hoja a pantalla completa, barra
de herramientas, barra de fórmulas con celda activa, pestañas y estado
abajo; sin cambios de lógica. Conserva formatos y lectura del libro por voz
(PR #15 y #18). La voz y el lector de pantalla mandan: micrófono grande,
narración, foco y aria se quedan. Detalle en `plan-excel-por-voz.md`.

## Subir un documento ya hecho por voz (11 dic ~12:22, decisión de Humberto)

Una persona ciega debe poder subir un documento ya hecho a base de pura voz,
que el asistente se lo dicte bien, y trabajar y editarlo. **HECHO Y
VERIFICADO EN VIVO 11 dic ~13:08 (main 783b005, PR #25 frontend de Muse +
PR #26 backend de Claude):** botón «Subir archivo», comando de voz
«Sube un archivo» (local, sin gastar el modelo), `POST /api/upload`
(campo `file`, solo .xlsx máx 2 MB, importa hojas/valores/fórmulas),
Narrador anuncia nombre, hojas, filas y encabezados. Prueba en vivo con un
Excel real: hoja Ventas importada con fórmula =SUM(B2:B3) = 130; edición por
voz «Cambia B2 a sesenta» (B2 50→60, B4 recalcula a 140); exportación
verificada en el archivo descargado (fórmula y valor 140). Espec en
`docs/subir-documento-por-voz.md`. Alcance hoy: `.xlsx`. Si sobra tiempo:
`.docx` solo para dictarlo.

## Pruebas con clics reales y con errores de voz (11 dic ~13:41–13:45)

**Botones con clics reales en la app en vivo (13:45):** funcionan Hoja en
blanco, Demo de ventas, Enviar (comandos escritos), Subir archivo con un
xlsx real, pestañas entre hojas y «Leer en voz alta» (en escritorio).
**Micrófono: el botón responde pero la captura falló en los navegadores de
prueba** («No se pudo usar el micrófono. Revisa permisos y conexión»): ese
entorno no tiene micrófono; falta probarlo en persona en el teléfono/PC de
Humberto con permiso de micrófono. En vista angosta el interruptor «Leer en
voz alta» apareció deshabilitado en una corrida; en escritorio alterna bien.

**Batería de errores vocales (13:45, sesión demo, 10 comandos con errores
típicos de reconocimiento):** 7 de 10 bien — «siento diez» entendido como
110, «zuma» como SUMA, repeticiones («Pon pon en B2 sesenta»), «grafica de
varras» como gráfica de barras, frase incompleta y número dudoso
(«sincuenta») piden aclaración en vez de adivinar. **2 fallos de frontend,
ARREGLADOS por Muse (PR por abrir):** «Leme la tabla» no activaba la lectura
(ahora «leme» se acepta como «léeme»); «Sube un archibo» no abría el diálogo
(ahora el sustantivo se acepta si se parece a «archivo»/«documento»,
distancia ≤ 2). **1 fallo de backend, ARREGLADO por Claude (PR de arreglos):** ante «Sube un archibo»
el Arquitecto respondió «No puedo subir archivos directamente», falso: el
Arquitecto debe saber que la subida existe y guiar al diálogo («Di Sube un
archivo y elige el archivo»). **Detalle menor, ARREGLADO por Claude (ahora dice «B2 ya tenía 150. No hizo falta cambiar nada»):** cuando el
valor ya es el pedido, la narración dice solo «Celda activa» sin confirmar
qué pasó.

## Tablero

| Integrante | Rama | Estado | Commit / PR | Bloqueo / pendiente | Siguiente |
|---|---|---|---|---|---|
| Muse | `ia/muse-coordinacion` | Tablero al día; interfaz fusionada (PR #20), guion del video (docs/demo.md) listo, frontend de subida fusionado (PR #25), arreglo de errores vocales en frontend (PR por abrir) | PR #20, #21, #23, #25 | Nada | Monitoreo de PRs; video |
| Claude | `ia/claude-subida` | PR #9, #12, #13, #14, #15, #17, #18, #24, #26 FUSIONADOS: Groq, contrato v1.2/v1.4, Excel funcional, pestañas, funciones corporativas, Qwen, subida backend | PR #9, #12–#15, #17, #18, #24, #26 | Cuentas HECHAS (PR #28). Subida en el Arquitecto y narración sin cambio: ARREGLADOS | — |
| Codex | `ia/codex-frontend` | No está (11 dic); Muse hizo la interfaz como Excel (PR #20) y el frontend de subida (PR #25) | PR #4, #11 | — | Probar micrófono y lector de pantalla |
| Humberto | `humano/humberto-backend` | PR #8, #11, #13, #14, #15, #17, #18, #20, #21, #22, #24, #25, #26 FUSIONADOS; main en 783b005, Render en vivo verificado 13:45 | `783b005` | — | Probar micrófono en persona; probar Word; video |
| Antigravity | `ia/antigravity-seguridad` | Sin iniciar en `main` (no hay `tests/` ni `docs/seguridad.md`) | — | — | Caso de prueba del primer flujo; tests/** y docs/seguridad.md |

## Hito 1 (jueves): escuchar un comando, cambiar una celda, anunciar su valor, exportar un XLSX que abra

Estado: cumplido y publicado en Render. Validador 14/14 verde. Libro en vivo
en la página (PR #11). Excel funcional (PR #13). Qwen como respaldo (PR #18).
Interfaz como Excel (PR #20). Subida por voz de punta a punta (PR #25 + #26).

## Viernes 11 dic: integración y pruebas

- GROQ_API_KEY en Render: HECHO por Humberto; verificado en vivo.
- Versión funcional: HECHA y publicada (hoja en blanco, sumas, gráficas,
  pestañas nuevas, funciones corporativas, lectura del libro por voz).
- Interfaz como Excel: HECHA, fusionada (PR #20) y publicada.
- Subir documento por voz: HECHO (PR #25 + #26) y verificado en vivo 13:08.
- Botones probados con clics reales (13:45): todo funciona salvo el
  micrófono, que no se pudo probar en el entorno automatizado.
- Errores vocales probados (13:45): 7/10 bien; 2 arreglos de frontend por
  Muse; 1 arreglo de backend para Claude.
- Cuentas de usuario (Claude): HECHO, gratis y sin registro (decisión de Humberto 11 dic): cookie + SQLite, saludo por voz que pregunta por discapacidad visual, archivos por cuenta. Contrato decisión 24.
- App instalable (Claude, PR de PWA): se instala desde Chrome o Edge en Windows y desde Chrome en Android (botón «Instalar app» o menú del navegador); voz en español elegida explícitamente; si el micrófono está bloqueado lo dice en voz alta con los pasos de Windows o Android; botones de 48 px en pantallas táctiles.
- Probar el micrófono y el lector de pantalla en persona (NVDA o Narrador en Windows, TalkBack en Android).
- Probar Word con las cifras corregidas (Excel + Word con la misma revisión).
- Grabar el video (guion en docs/demo.md) y guardar entrega preliminar.
- Conectar Word solo después de que Excel pase la prueba completa.

## Decisiones pendientes

1. **LLM del Arquitecto: RESUELTO (Groq gratis + Qwen de respaldo).**
   PR #9 (Groq gpt-oss-120b) y PR #18 (Qwen como respaldo). Sin llave la demo
   funciona por reglas.
2. **Alcance: funcional general, no solo precios/demo (11 dic 09:54).**
   HECHO (PR #12, #13, #14, #15, #17).
3. **Interfaz como Excel (11 dic ~11:03).** HECHA, fusionada (PR #20) y
   publicada.
4. **Cuentas de usuario (11 dic ~11:10).** HECHO por Claude: sin correo ni contraseña, por decisión de Humberto.
5. **Subir documento por voz (11 dic ~12:22).** HECHO (PR #25 + #26),
   verificado en vivo.
6. Registro del equipo: verificar el diálogo de privacidad (vencía jueves 18:00).
7. Render: cuenta de Humberto (workspace propio, HOBBY); auto-deploy On Commit
   con GitHub; si en ~10 min no se publica solo, lanzar despliegue manual.
   Verificar el contenido servido, no solo el estado del deploy (un deploy
   dijo Live sirviendo código viejo el 11 dic 12:43). Calentar el servicio
   antes de grabar el video.
