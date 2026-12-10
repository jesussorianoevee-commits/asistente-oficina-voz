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

## Huecos del contrato (necesitan decisión antes de codificar)

| # | Hueco | Propuesta |
|---|---|---|
| 1 | **Fórmulas:** `set_cell` solo trae `value`; el doc dice que las fórmulas pasan por "una operación explícita" pero no está en la lista. | Agregar `set_formula {sheet,cell,formula}`; el backend valida contra lista blanca de funciones (SUMA, PROMEDIO, SI, BUSCARV) y rechaza referencias a otros libros. |
| 2 | **Dictado:** Constructor no recibe `mode`, así que no sabe que debe guardar literal. | Arquitecto agrega `args.literal: true` en `set_cell` cuando `mode=="dictation"` (ejemplo `dictation_literal`). |
| 3 | **openpyxl convierte en fórmula cualquier string que empiece con `=`.** Un dictado "=SUMA(A1:A3)" o "=cmd|..." se vuelve fórmula. | Con `literal`, escribir con `cell.data_type = "s"` (o `quotePrefix`). Antigravity: prueba de regresión. |
| 4 | **openpyxl no calcula.** La narración necesita `D2 = 10` en vivo y el XLSX guardado no trae valores cacheados. | Humberto decide: (a) motor propio en Python que espeja las fórmulas del reporte (rápido, solo `build_report`), o (b) LibreOffice headless para recalcular al exportar (verifica fórmulas reales, pero pesa en Render free). Para 1 día recomiendo (a) + verificar el XLSX con LibreOffice solo en la prueba final. |
| 5 | `describe_workbook` devuelve… ¿qué? `results[]` solo tiene `{label,sheet,cell,value}`. | Una entrada por hoja: `{label:"Presupuesto: 3 sucursales, A1:B4", sheet, cell:"A1", value:null}`. |
| 6 | Códigos de error: solo existe `REVISION_CONFLICT`. | Lista propuesta (ya en el validador): `INVALID_OPERATION, UNKNOWN_SHEET, INVALID_CELL, NOTHING_TO_UNDO, SESSION_NOT_FOUND, FORBIDDEN, BAD_REQUEST`. |
| 7 | `operations` con varias operaciones: ¿atómico? ¿una revisión? | Atómico: o se aplican todas o ninguna; +1 de revisión por solicitud, no por operación. |
| 8 | `value` sin tipo: "ciento diez" vs `110` vs `"110"`. | El Arquitecto entrega número JSON cuando es número. Si la transcripción de un número es dudosa, `clarify` ("¿dijiste 5,000?"), nunca adivinar (riesgo del plan original). |
| 9 | `set_cell` con el mismo valor que ya tiene. | `status: ok`, `changes: []`, sin subir revisión; Narrador dice "ya estaba en 110". |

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
