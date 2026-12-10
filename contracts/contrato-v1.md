# contracts/ · Contrato JSON v1

Dueño: Claude (`ia/claude-contrato`). Fuente de verdad: documento maestro §3.

- `ejemplos-v1.json`: 6 recorridos completos (Frontend → Escucha → Arquitecto → Constructor → Narrador → Frontend). **Fixtures compartidos**: backend y frontend prueban contra estos mismos.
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
