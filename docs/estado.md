# Estado del equipo — Asistente de oficina por voz (Deskathon 2026)

Actualizado: viernes 11 dic 2026, ~12:25 CST. Dueño: Muse.
Regla: cada PR actualiza su línea en esta tabla antes de fusionarse.
Formato de actualización: estado · rama/commit · qué probé y resultado ·
bloqueo o decisión pendiente · siguiente acción y dueño.

Verificación de Muse del 11 dic ~12:20 (Render, main 3c5371d0, PR #22):
interfaz Excel en vivo, sesión en blanco 201, tabla dictada 6 celdas,
=SUM(B2:B3) = 130. Ojo: la conexión se cortó dos veces al verificar
(instancia gratuita recién desplegada); calentar el servicio antes de grabar.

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
borra al redesplegar; para el producto real hace falta Postgres. **PENDIENTE:
el trabajo no ha llegado al repo (sin PR ni rama, verificado 11 dic ~11:30).**
Detalle en `plan-excel-por-voz.md`.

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
que el asistente se lo dicte bien, y trabajar y editarlo. **No existe aún:**
sin input de archivo en el frontend ni ruta de subida en el backend
(verificado 12:22). Espec en `docs/subir-documento-por-voz.md`.

- «Sube un archivo» abre el diálogo nativo (accesible con lector de
  pantalla); la voz sola no puede elegir el archivo por seguridad del
  navegador. Todo lo demás es por voz.
- Backend: `POST /api/upload`, openpyxl lee el `.xlsx` (fórmulas
  incluidas); Narrador anuncia nombre, hojas, tamaño y encabezados; los
  comandos de lectura y edición que ya existen funcionan sobre el libro
  importado.
- Alcance hoy: `.xlsx`. Si sobra tiempo: `.docx` solo para dictarlo.
- Reparto: Claude backend (ruta + importación + contrato), Muse frontend
  (botón/input + comando de voz + anuncio). **Confirmado por Humberto
  11 dic ~12:27: el frontend es de Muse.** Frontend HECHO (PR por abrir):
  botón «Subir archivo» en la barra, comando de voz «Sube un archivo»
  (local, sin gastar el modelo), subida a `POST /api/upload` con anuncio
  del resumen; si el backend aún no tiene la ruta, anuncia que todavía no
  está lista. Codex no está.
- Video: se suma la escena de subir un archivo, escucharlo, corregir una
  cifra por voz y descargar el editado.

## Tablero

| Integrante | Rama | Estado | Commit / PR | Bloqueo / pendiente | Siguiente |
|---|---|---|---|---|---|
| Muse | `ia/muse-coordinacion` | Tablero al día; interfaz fusionada (PR #20), guion del video (docs/demo.md) listo, espec de subida lista, frontend de subida HECHO | PR #20, #21, #23 | Nada | Monitoreo de PRs; video |
| Claude | `ia/claude-arquitecto-llm` | PR #9, #12, #13, #14, #15, #17, #18 FUSIONADOS: Groq, contrato v1.2, Excel funcional, pestañas, funciones corporativas, Qwen | PR #9, #12–#15, #17, #18 | **Cuentas de usuario: no han llegado al repo. Subida de documento: backend ASIGNADO a Claude, por empezar** | Cuentas (SQLite, registro/login, archivos por usuario); subida (`POST /api/upload` + importación) |
| Codex | `ia/codex-frontend` | No está (11 dic); Muse hizo la interfaz como Excel (PR #20) | PR #4, #11 | — | Probar micrófono y lector de pantalla |
| Humberto | `humano/humberto-backend` | PR #8, #11, #13, #14, #15, #17, #18, #20, #21, #22 FUSIONADOS; main en 3c5371d0, Render en vivo verificado 12:20 | `3c5371d0` | — | Integrar subida; probar flujo completo en vivo; video |
| Antigravity | `ia/antigravity-seguridad` | Sin iniciar en `main` (no hay `tests/` ni `docs/seguridad.md`) | — | — | Caso de prueba del primer flujo; tests/** y docs/seguridad.md |

## Hito 1 (jueves): escuchar un comando, cambiar una celda, anunciar su valor, exportar un XLSX que abra

Estado: cumplido y publicado en Render. Validador 14/14 verde. Libro en vivo
en la página (PR #11). Excel funcional (PR #13). Qwen como respaldo (PR #18).
Interfaz como Excel (PR #20).

## Viernes 11 dic: integración y pruebas

- GROQ_API_KEY en Render: HECHO por Humberto; verificado en vivo.
- Versión funcional: HECHA y publicada (hoja en blanco, sumas, gráficas,
  pestañas nuevas, funciones corporativas, lectura del libro por voz).
- Interfaz como Excel: HECHA, fusionada (PR #20) y publicada.
- Subir documento por voz: ESPEC LISTA, por construir (Claude backend,
  Muse frontend).
- Cuentas de usuario (Claude): HECHO, gratis y sin registro (decisión de Humberto 11 dic): cookie + SQLite, saludo por voz que pregunta por discapacidad visual, archivos por cuenta. Contrato decisión 24.
- Probar el micrófono y el lector de pantalla en persona.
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
5. **Subir documento por voz (11 dic ~12:22).** Espec en
   `docs/subir-documento-por-voz.md`; reparto propuesto: Claude backend,
   Muse frontend.
6. Registro del equipo: verificar el diálogo de privacidad (vencía jueves 18:00).
7. Render: cuenta de Humberto (workspace propio, HOBBY); auto-deploy On Commit
   con GitHub; si en ~10 min no se publica solo, lanzar despliegue manual.
   Calentar el servicio antes de grabar el video.
