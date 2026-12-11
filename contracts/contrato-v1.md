# contracts/ · Contrato JSON v1

Dueño: Claude (`ia/claude-contrato`). Fuente de verdad: documento maestro §3.

- `ejemplos-v1.json`: recorridos completos (Frontend → Escucha → Arquitecto → Constructor → Narrador → Frontend). **Fixtures compartidos**: backend y frontend prueban contra estos mismos.
- `check_examples.py`: valida los ejemplos contra las reglas del contrato. `python contracts/check_examples.py`

Cualquier cambio al contrato: revisión de Humberto + Codex + Claude, y se actualiza `ejemplos-v1.json` en el mismo PR.

## Reglas que el validador ya fija (interpretaciones mías, confirmar)

1. La revisión sube **+1 solo si `changes` no está vacío**; nunca baja (ni con `undo`).
2. `clarify`, `error` y `export` no cambian el libro: `changes: []`, misma revisión.
3. En `REVISION_CONFLICT`, `revision` devuelve la revisión **actual** del servidor, no la esperada.
4. Un `request_id` repetido en la misma sesión devuelve la respuesta guardada, sin re-ejecutar.
5. `artifacts[].revision` == `revision` de la respuesta, y XLSX/DOCX de la demo salen de la misma.
6. Narrador solo agrega `speech` (y quita `session_id`); con `needs_clarification` el `speech` contiene la pregunta.

## Decisiones propuestas v1.1 (default de Claude; Humberto + Codex confirman o cambian)

Compatibles hacia atrás con v1: solo agregan una operación (`set_formula`) y un argumento opcional (`literal`). Cada una tiene escenario en `ejemplos-v1.json` (marcados `proposed`).

| # | Hueco | Decisión por default |
|---|---|---|
| 1 | Fórmulas sin operación | Nueva op `set_formula {sheet,cell,formula}`. Lista blanca **en inglés**: `SUM AVERAGE IF VLOOKUP MAX MIN COUNT`. Sin `[` (libros externos), máx. 500 caracteres. Referencia: `formula_ok()` en `check_examples.py`. Rechazo → `INVALID_OPERATION`. `changes.after` lleva el texto de la fórmula; el valor calculado va en `results`. |
| 1b | **Nombres de función:** el `.xlsx` guarda `SUM`, no `SUMA`; `=SUMA()` escrito con openpyxl sale como error en Excel (el programa lo traduce solo al mostrarlo). | Arquitecto traduce lo que se dijo ("suma", "promedio", "si") a inglés. Narrador siempre habla en español. |
| 2 | Dictado: Constructor no recibe `mode` | Arquitecto pone `args.literal: true` en `set_cell` cuando `mode=="dictation"`. |
| 3 | openpyxl vuelve fórmula todo texto que empiece con `=` | Con `literal`, escribir con `cell.data_type = "s"`. Antigravity: prueba de regresión con `"=SUMA(A1:A3)"` y `"=2+2"`. |
| 4 | openpyxl no calcula; la voz necesita el valor al instante | Motor propio en Python que evalúa solo la lista blanca sobre los valores del libro (para la demo basta SUM/resta/IF). El `.xlsx` se verifica con LibreOffice solo en la prueba final. `# ponytail:` evaluador limitado; cambiar a LibreOffice headless si se amplía la lista. |
| 5 | Forma de `describe_workbook` | Una entrada de `results` por hoja: `{label:"Hoja: N sucursales, rango A1:B3", sheet, cell:"A1", value:null}`. No sube revisión. |
| 6 | Códigos de error | `REVISION_CONFLICT` (documento maestro) + `INVALID_OPERATION, UNKNOWN_SHEET, INVALID_CELL, NOTHING_TO_UNDO, SESSION_NOT_FOUND, FORBIDDEN, BAD_REQUEST`. |
| 7 | Varias operaciones | Atómico: todas o ninguna. +1 de revisión por solicitud, no por operación. El artifact sale de la revisión nueva. |
| 8 | Tipo de `value` | Número JSON cuando es número ("ciento diez" → `110`). Si la transcripción de un número es dudosa → `clarify` ("¿dijiste 5,000?"); nunca adivinar. |
| 9 | `set_cell` con el mismo valor | `ok`, `changes: []`, revisión igual; Narrador: "ya era 110". |
| 10 | **Cómo se inicia la sesión** (el frontend de Codex hoy pide pegar `session_id` y revisión a mano). | `POST /api/sessions` con `{"demo": true}` crea el libro con los datos ficticios de Ventas/Presupuesto y devuelve `{"schema_version":1,"session_id":"…","revision":0}`. `session_id` opaco (`secrets.token_urlsafe`), la cookie de sesión lo liga al navegador. |
| 11 | **Una aclaración no tiene memoria:** tras `needs_clarification`, el frontend manda solo "Centro, a ciento diez" y Arquitecto no sabe de qué se habla. | El servidor guarda la última pregunta pendiente por sesión y Escucha agrega `context:{last_question,last_transcript}` al mensaje hacia Arquitecto (solo si la respuesta anterior fue `needs_clarification`). El frontend no cambia. Ejemplo: `clarify_followup`. |
| 12 | Códigos HTTP | Siempre cuerpo JSON con la forma del contrato. `ok`/`needs_clarification` → 200; `REVISION_CONFLICT` → 409; `BAD_REQUEST` → 400; `FORBIDDEN` → 403; `SESSION_NOT_FOUND` → 404; `INVALID_*`/`UNKNOWN_SHEET`/`NOTHING_TO_UNDO` → 422. El frontend de Codex ya acepta cualquier código si `status=="error"`. |
| 13 | Descarga | `GET /api/files/{file_id}`: comprueba que la sesión (cookie) sea la dueña; `file_id` no adivinable; `Content-Disposition` con `filename`. |

## v1.2 · Versión funcional: hoja en blanco y gráficas (11 dic, decisión de Humberto)

Compatible hacia atrás: agrega una operación (`add_chart`), un valor de inicio de sesión y una clave opcional en `changes`. Escenarios: `blank_set_cell`, `add_chart_ok`, `add_chart_rejected`.

| # | Tema | Decisión |
|---|---|---|
| 14 | **Hoja en blanco** | `POST /api/sessions` con `{"demo": false}` crea un libro con una sola hoja `Hoja1` vacía, celda activa `Hoja1!A1`, revisión 0. `{"demo": true}` sigue igual (Ventas/Presupuesto). Cualquier otro cuerpo → 400. Una tabla dictada se arma con varias `set_cell` en una solicitud (atómico, regla 7). |
| 15 | **Gráficas** | Nueva op `add_chart {sheet, type, data, title, anchor}`. `type`: `bar`, `line` o `pie`. `data`: rango `A1:B4` dentro de `sheet`; primera columna = categorías, primera fila = encabezados, el resto números. `title`: texto o `null`. `anchor`: celda donde va la esquina de la gráfica. |
| 15b | Validación | Rango mal escrito, invertido o de más de 1 000 celdas, sin al menos una columna de números, o `pie` con más de una serie → `INVALID_OPERATION`, libro intacto. Hoja inexistente → `UNKNOWN_SHEET`. |
| 15c | Respuesta | La gráfica es un cambio: revisión +1 y una entrada en `changes` con `cell = anchor`, `before: null`, `after: null` y la clave extra `chart: {type, data, title}`. `undo` la quita. Narrador: "Agregué una gráfica de barras de A1:B4 en la hoja Hoja1." |
| 15d | Exportación | XLSX: `openpyxl.chart` (`BarChart`, `LineChart`, `PieChart`) con `Reference` al mismo rango, anclada en `anchor`. DOCX: sin gráfica por ahora; una línea de texto "Gráfica de barras: título (A1:B4)". |
| 16 | **Sumas y fórmulas por voz** | Ya decidido en huecos 1 y 1b (`set_formula`, nombres en inglés). Lo que la persona dice → lo que se guarda: suma → `SUM`, promedio → `AVERAGE`, máximo → `MAX`, mínimo → `MIN`, contar → `COUNT`, si → `IF`, buscarv → `VLOOKUP`. **Pendiente backend:** el Constructor de `main` aún no tiene `set_formula` ni evaluador. |

| 17 | **Hojas nuevas** (v1.2.1) | Op `add_sheet {name}`: 1–31 caracteres, sin `[ ] : * ? / \ '`, sin repetir (sin distinguir mayúsculas), máx. 20 hojas → si no, `INVALID_OPERATION`. Mueve la celda activa a `name!A1`. Es un cambio: `changes[]` lleva `{sheet: name, cell: "A1", before: null, after: null, sheet_change: "added"}` (y `"removed"` cuando `undo` la quita). En la misma solicitud pueden seguir operaciones sobre la hoja nueva. |
| 18 | Fórmulas entre hojas | `=SUM(Ventas!B2:B3)` o `='Mis datos'!B2`. El nombre de hoja se conserva tal cual y se busca sin distinguir mayúsculas, como Excel. |

| 19 | **Funciones de oficina** (v1.3) | La lista blanca del hueco 1 se amplía con lo que más usan oficinistas (SUMA, SI, BUSCARV, CONTAR.SI, SUMAR.SI, SI.ERROR en todas las guías): `SUM` (SUMA), `AVERAGE` (PROMEDIO), `COUNT` (CONTAR), `COUNTA` (CONTARA), `COUNTBLANK` (CONTAR.BLANCO), `MAX` (MAX), `MIN` (MIN), `MEDIAN` (MEDIANA), `LARGE` (K.ESIMO.MAYOR), `SMALL` (K.ESIMO.MENOR), `IF` (SI), `IFS` (SI.CONJUNTO), `IFERROR` (SI.ERROR), `AND` (Y), `OR` (O), `NOT` (NO), `SUMIF` (SUMAR.SI), `SUMIFS` (SUMAR.SI.CONJUNTO), `COUNTIF` (CONTAR.SI), `COUNTIFS` (CONTAR.SI.CONJUNTO), `AVERAGEIF` (PROMEDIO.SI), `AVERAGEIFS` (PROMEDIO.SI.CONJUNTO), `MAXIFS` (MAX.SI.CONJUNTO), `MINIFS` (MIN.SI.CONJUNTO), `VLOOKUP` (BUSCARV), `HLOOKUP` (BUSCARH), `XLOOKUP` (BUSCARX), `INDEX` (INDICE), `MATCH` (COINCIDIR), `ROUND` (REDONDEAR), `ROUNDUP` (REDONDEAR.MAS), `ROUNDDOWN` (REDONDEAR.MENOS), `ABS` (ABS), `PMT` (PAGO), `CONCATENATE` (CONCATENAR), `CONCAT` (CONCAT), `LEFT` (IZQUIERDA), `RIGHT` (DERECHA), `MID` (EXTRAE), `LEN` (LARGO), `TRIM` (ESPACIOS), `UPPER` (MAYUSC), `LOWER` (MINUSC), `PROPER` (NOMPROPIO). También el operador `%` (`=B2*16%`). En el `.xlsx`, `IFS MAXIFS MINIFS XLOOKUP CONCAT` se guardan con prefijo `_xlfn.` (si no, Excel muestra #¿NOMBRE?). Referencia: `backend/agents/formulas.py`. Fechas (HOY, FECHA, DIAS.LAB) no entran todavía. |
| 20 | **Formato** | Op `format_cells {sheet, range, format}`, `format`: `currency` ($#,##0.00), `percent` (0.0%), `number` (#,##0.00), `bold`. Es un cambio: `changes[]` lleva `{sheet, cell: primera celda, before: null, after: null, format: {range, format}}`. |
| 21 | **Ordenar** | Op `sort_range {sheet, range, column, order: asc\|desc}`. Si el rango empieza en la fila 1, esa fila es encabezado y no se mueve. Con fórmulas dentro del rango → `INVALID_OPERATION` (dejar fuera la fila del total). Los cambios son las celdas que se movieron. |
| 22 | **Tablas con títulos** | Una tabla nueva en hoja vacía lleva encabezados en la fila 1. Si el Arquitecto propone números o fórmulas en la fila 1 de una hoja vacía, pide el plan otra vez indicando la falta (un solo reintento). |

| 23 | **Subir un Excel** (v1.4) | `POST /api/upload`, `multipart/form-data`, campo `file`, cookie `oficina_session` (la sesión debe existir; si no, 404 `SESSION_NOT_FOUND`). Solo `.xlsx`, máx. 2 MB, 10 hojas, 20 000 celdas con dato, dentro de A1:ZZ999 (lo demás se omite y se cuenta en `skipped`). Reemplaza el libro de la sesión (historial vacío, `revision` +1, celda activa A1 de la primera hoja). Fórmulas con la lista blanca (decisión 19) se conservan y se recalculan; las demás quedan como su último valor guardado. Fechas llegan como texto ISO, booleanos como Sí/No. No se importan gráficas ni formatos todavía. **Respuesta 200:** `{schema_version: 1, status: "ok", revision, active, error: null, filename, sheets: [nombres], rows, columns, headers: [fila 1 de la primera hoja], skipped, speech}` (`rows`/`columns` de la primera hoja; `speech` es la narración para leer en voz alta). **Errores** (`{status: "error", error: {code, message}, speech}`, `message` en español legible por voz): 400 `BAD_REQUEST` si no hay `file`, la extensión no es `.xlsx`, el archivo está vacío, supera el límite o está dañado. `GET /api/workbook`, lectura por voz, edición y exportación funcionan igual sobre el libro importado. Referencia: `backend/services/importar.py`. |

| 24 | **Cuenta gratuita sin registro** (v1.5) | Sin correo ni contraseña: `POST /api/account` crea la cuenta si la cookie `oficina_user` (httponly, 1 año) no existe o no es válida y responde `{schema_version: 1, mode: null\|"visual"\|"voz", returning}`; si ya existe, devuelve su modo. El servidor guarda solo el sha256 del token (SQLite, `OFICINA_DB`, por defecto `data/oficina.db`). `PUT /api/account {mode: "visual"\|"voz"}` guarda la respuesta al saludo (400 si el modo no es válido, 404 sin cuenta). Cada exportación de `/api/commands` se guarda en la cuenta (máx. 20, se borran las más viejas). `GET /api/account/files` → `{files: [{id, filename, created, download_url}]}` (404 sin cuenta); `GET /api/account/files/<id>` descarga; `POST /api/account/files/<id>/open` carga ese `.xlsx` en la sesión con la misma respuesta y errores que `/api/upload` (decisión 23). Un archivo de otra cuenta responde 404. Frontend: al entrar sin modo guardado, diálogo con voz «¿Tienes alguna discapacidad visual?» (respuesta por voz o botón); `visual` lee todo en voz alta, `voz` solo lo que se pide; ambos abren una hoja en blanco y encienden el micrófono. Voz: «Mis archivos», «Abre archivo N». Referencia: `backend/services/cuentas.py`. |

| 25 | **Subir un Word para leerlo** (v1.6) | `POST /api/upload` acepta también `.docx` (mismos límites y errores). Párrafo N (sin vacíos) → celda `A{N}` de la hoja `Documento`; cada tabla → hoja `Tabla N` (cifras como «$1,250.50» pasan a número). Celda activa `Documento!A1`. `headers: []`, `rows` = párrafos. `speech` dice cuántos párrafos y tablas hay y lee el inicio del primero. Solo lectura: se puede leer por voz («Léeme la fila 2», «Léeme la tabla»); exportar genera un libro, no el Word original. El error de extensión ahora dice «Solo puedo abrir archivos de Excel (.xlsx) o de Word (.docx).» |

No entra en v1.2: formato (negritas, títulos), tablas dinámicas, formato condicional, macros.

## Casos límite del planificador (Arquitecto)

- Sucursal inexistente ("Sur" cuando solo hay Centro/Norte) → `clarify` listando las que existen.
- Dos sucursales con nombre parecido → `clarify`, no elegir.
- "Cámbialo a 90" sin referente → `clarify` salvo que haya celda activa inequívoca.
- Dictado nunca ejecuta comandos: "borra todo" en `dictation` se escribe como texto.
- Números en español: "ciento diez", "cinco mil", "diez punto cinco" (coma/punto decimal es-MX usa punto). Negativos y porcentajes ("diez por ciento" → ¿0.1 o 10?): preguntar si la celda es porcentaje.
- Transcripción vacía o de baja confianza → `clarify` ("No te escuché bien").
- Dos pedidos en una frase ("cambia la meta y expórtalo") → `operations` ordenadas, atómicas; si una es ambigua, `clarify` de todo.
- Doble clic al micrófono → mismo `request_id`, no duplicar efecto (regla 4).

## Revisión técnica del backend (para Humberto)

- Validar `sheet`/`cell` contra el libro antes de escribir (A1 con regex, hoja existente); nunca usar el valor como ruta ni en nombres de archivo.
- `filename` de exportación generado por el servidor (no del transcript).
- `download_url` verifica `session_id` dueño; `file_id` no debe ser secuencial adivinable (en los ejemplos es `f-001` solo por legibilidad: usar `secrets.token_urlsafe`).
- Límite de tamaño de `transcript` y de `value` (p. ej. 2 000 caracteres) → `BAD_REQUEST`.
- `describe_workbook` y `go_to` no suben revisión.
