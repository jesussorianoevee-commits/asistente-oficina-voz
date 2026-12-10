# Revisión defensiva y plan de pruebas de seguridad

**Responsable:** Antigravity (`ia/antigravity-seguridad`)  
**Alcance:** Revisión defensiva del código y la instancia del equipo con datos ficticios (`docs/documento-maestro.md` §4 y §6).  
**Regla de propiedad:** Antigravity documenta hallazgos y añade pruebas de regresión en `tests/**`. Las correcciones en `backend/`, `frontend/` o `contracts/` las aplica el dueño correspondiente.

---

## 1. Controles defensivos obligatorios

| Área | Control esperado | Prueba de verificación |
|---|---|---|
| **Aislamiento de sesiones** | Cada `session_id` es opaco, generado/validado por el servidor; ninguna operación ni narración accede a datos de otra sesión. | `tests/test_memoria.py`, `tests/test_narrador.py`, `tests/test_flujo_demo.py` |
| **Autorización de descargas** | `GET /api/files/<file_id>` exige que la sesión solicitante sea dueña del archivo (`403`/`FORBIDDEN` en caso contrario). `file_id` no secuencial (`secrets.token_urlsafe`). `filename` generado por el servidor, nunca desde `transcript`. | `tests/test_memoria.py`, `tests/test_flujo_demo.py` |
| **Credenciales y secretos** | Cero claves de API, tokens o `.env` en el repositorio ni expuestos en `frontend/**`. El navegador nunca llama directo a un LLM con secretos embebidos. | `tests/test_contrato_y_seguridad.py` |
| **Validación de tipos y límites** | Validar `schema_version == 1`, `mode in ("command","dictation")`, `expected_revision` entero ≥ 0, `transcript` y `value` ≤ 2 000 caracteres (`BAD_REQUEST`). Validar `sheet` existente y `cell` en formato A1 válido (sin path traversal). | `tests/test_escucha.py`, `tests/test_constructor.py` |
| **Dictado como texto literal** | En `mode="dictation"`, el texto se guarda literal (`literal: true` y `cell.data_type = "s"` en `openpyxl`), incluso si es `"=SUMA(A1:A3)"`, `"=2+2"` o `"borra todo"`. | `tests/test_arquitecto.py`, `tests/test_constructor.py` |
| **Lista blanca de fórmulas** | Solo vía `set_formula` con funciones en inglés (`SUM, AVERAGE, IF, VLOOKUP, MAX, MIN, COUNT`), longitud ≤ 500, sin referencias externas (`[`, `]`, `://`, `\\`) ni DDE (`|`). | `tests/test_contrato_y_seguridad.py`, `tests/test_constructor.py` |
| **Atomicidad, concurrencia e idempotencia** | Operaciones multi-paso son atómicas (todas o ninguna). `expected_revision` obsoleta → `REVISION_CONFLICT` sin mutar el libro. Un mismo `request_id` en la misma sesión no re-ejecuta cambios. | `tests/test_constructor.py`, `tests/test_flujo_demo.py` |
| **Narración segura** | `to_frontend` jamás incluye `session_id` ni filtra resultados de otra sesión; anuncia los valores reales devueltos por Constructor. | `tests/test_narrador.py`, `tests/test_contrato_y_seguridad.py` |

---

## 2. Plantilla de hallazgos

Cada hallazgo se registra con:
- **ID y severidad:** `Crítica` | `Alta` | `Media` | `Baja`
- **Archivo / rama / commit**
- **Comportamiento observado** (con evidencia reproducible)
- **Corrección propuesta**
- **Responsable** (dueño del archivo)
- **Prueba de regresión** (ruta y nombre del test en `tests/`)
- **Estado:** `Abierto` | `En corrección` | `Verificado`

---

## 3. Hallazgos registrados

### SEG-001 · [Alta] `formula_ok()` permite vectores DDE (`|`), espacios antes de `(` y rutas externas sin `[`
- **Archivo:** `contracts/check_examples.py` (rama `ia/claude-contrato`, commit `fa03719`, líneas 30–33)
- **Comportamiento observado:** `formula_ok(f)` solo verifica `f.startswith("=")`, `len(f) <= 500`, `"[" not in f` y `re.findall(r"([A-Z_][A-Z0-9_.]*)\(", f.upper()) <= FUNCS`.
  - Una fórmula DDE sin paréntesis como `"=cmd|'/C calc'!A0"` devuelve `[]` en la regex y pasa como `True`.
  - Una función con espacio antes del paréntesis como `"=HYPERLINK (\"http://x.test\",\"ir\")"` evade la regex (algunos motores como LibreOffice toleran el espacio).
  - Referencias externas tipo LibreOffice (`"='file:///etc/passwd'#$Hoja1.A1"`) o UNC/URL (`"\\servidor\recurso"`, `"http://"`) sin `[` pasan como `True`.
- **Corrección propuesta:** Endurecer `formula_ok()` en el contrato y en el validador del backend:
  1. Rechazar `|`, `[`, `]`, `://`, `\\`, y caracteres de control (`\r`, `\n`, `\t`, `\x00`).
  2. Cambiar la regex de funciones a `r"([A-Z_][A-Z0-9_.]*)\s*\("` para cubrir espacios antes de `(`.
  3. Permitir solo un subconjunto seguro de caracteres de fórmula (letras, dígitos, operadores aritméticos/comparación, `:`, `!`, `,`, `.`, espacios y paréntesis; comillas simples/dobles solo si se requieren en `IF`).
- **Responsable:** Claude (`contracts/check_examples.py`) y Humberto (`backend/agents/constructor.py`)
- **Prueba de regresión:** `tests/test_contrato_y_seguridad.py::TestSeguridadFormulas`
- **Estado:** Abierto (pendiente de confirmar en PR de contrato e implementar en backend)

### SEG-002 · [Media] Prevenir IDOR en descargas: `file_id` opaco y verificación de sesión dueña
- **Archivo:** `contracts/ejemplos-v1.json` / `backend/services/archivos.py` (por crear)
- **Comportamiento observado:** En los fixtures de ejemplo se usa `f-001` / `f-002` por legibilidad. Si el backend usa IDs secuenciales o no valida `session_id` al descargar `/api/files/<file_id>`, otra sesión puede adivinar y descargar archivos ajenos.
- **Corrección propuesta:** Generar `file_id` con `secrets.token_urlsafe(16)`, asociarlo al `session_id` creador y exigir autenticación de sesión en `GET /api/files/<file_id>`, devolviendo `403` (`FORBIDDEN`) si no coincide y validando que la ruta resuelta quede dentro del directorio de exportaciones (anti path traversal).
- **Responsable:** Humberto (`backend/services/archivos.py`, `backend/routes.py`)
- **Prueba de regresión:** `tests/test_memoria.py::TestAislamientoSesionesYDescargas`
- **Estado:** Abierto (preventivo antes de implementación de backend)

### SEG-003 · [Media] Inyección de fórmulas vía dictado (`openpyxl` auto-evalúa prefijo `=`)
- **Archivo:** `backend/agents/constructor.py` (por crear; documentado en `contracts/contrato-v1.md` hueco 3)
- **Comportamiento observado:** En `openpyxl`, asignar `ws["E2"] = "=SUMA(A1:A3)"` marca la celda como fórmula (`data_type == "f"`). Si un usuario dicta texto que empieza con `=`, `+`, `-` o `@`, podría guardarse o interpretarse como fórmula al abrirse el `.xlsx`.
- **Corrección propuesta:** Cuando `args.get("literal") is True` (todo `mode == "dictation"`), escribir el valor como `str` y forzar `cell.data_type = "s"`. Verificar reabriendo el archivo con `openpyxl.load_workbook(..., data_only=False)` que `cell.data_type == "s"` y el valor literal se conserva intacto.
- **Responsable:** Humberto (`backend/agents/constructor.py`) y Codex (enviar `mode: "dictation"` cuando corresponda)
- **Prueba de regresión:** `tests/test_constructor.py::TestDictadoLiteral`
- **Estado:** Abierto (preventivo antes de implementación de backend)

### SEG-004 · [Baja] Validación estricta de celda A1, nombre de hoja y límites de entrada
- **Archivo:** `backend/routes.py`, `backend/agents/constructor.py` (por crear)
- **Comportamiento observado:** Sin validación previa, celdas como `ZZ99999` (caso `multi_op_atomic_reject`), hojas con `../` o transcripciones enormes pueden provocar errores no controlados o consumo excesivo de memoria.
- **Corrección propuesta:** Validar `cell` contra regex `^[A-Z]{1,3}[1-9][0-9]{0,6}$` más límites reales de Excel (columna ≤ `XFD` [16384], fila ≤ `1048576` o límite más estricto para la demo, p. ej. `Z1000`), `sheet` contra las hojas existentes del libro y `len(transcript) <= 2000` / `len(str(value)) <= 2000` → `BAD_REQUEST`.
- **Responsable:** Humberto (`backend/`)
- **Prueba de regresión:** `tests/test_escucha.py`, `tests/test_constructor.py`
- **Estado:** Abierto (preventivo antes de implementación de backend)

---

## 4. Checklist de verificación antes de la entrega final

- [ ] Escaneo de secretos en verde (`tests/test_contrato_y_seguridad.py::TestSinSecretosEnRepo`).
- [ ] `python contracts/check_examples.py` en verde sobre la versión integrada en `main`.
- [ ] Caso demo completo en sesión nueva: ventas 120 vs meta 100 (`+20`) → corrección por voz a 110 → sesión, `.xlsx` abierto y `.docx` abierto muestran `+10` en la misma revisión.
- [ ] Dictado literal probado con `"=SUMA(A1:A3)"`, `"=2+2"` y `"borra todo"`.
- [ ] Fórmulas no permitidas (`HYPERLINK`, `cmd|...`, `[externo.xlsx]`) rechazadas sin modificar el libro.
- [ ] Aislamiento verificado con dos sesiones independientes (lectura, narración y descarga `/api/files/<file_id>`).
- [ ] Archivos `.xlsx` y `.docx` descargados abren y son editables.
- [ ] Commit probado coincide con el código demostrado en el video (≤ 2 min, accesible sin cuenta).
