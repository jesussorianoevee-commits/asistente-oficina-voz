# Revisión defensiva y plan de pruebas de seguridad

**Responsable:** Antigravity (`ia/antigravity-seguridad`)  
**Alcance:** Revisión defensiva del código y la instancia del equipo con datos ficticios (`docs/documento-maestro.md` §4 y §6).  
**Última auditoría:** 10 dic 2026 sobre `main` (`69adea1`), `frontend/**` (`3790f10`) y `humano/humberto-backend` (`62f095b`).  
**Regla de propiedad:** Antigravity registra hallazgos y añade pruebas de regresión en `tests/**`. Cada dueño aplica las correcciones en sus archivos.

---

## 1. Controles defensivos obligatorios

| Área | Control esperado | Estado actual observado | Prueba |
|---|---|---|---|
| **Aislamiento de sesiones** | `session_id` opaco (`secrets.token_urlsafe`), ligado a cookie `HttpOnly; SameSite=Strict`. | Implementado en `humano/humberto-backend`; falta conectar `POST /api/sessions` en `frontend/app.js` (`SEG-008`). | `tests/test_memoria.py`, `tests/test_flujo_demo.py` |
| **Autorización de descargas** | `GET /api/files/<file_id>` verifica dueño de sesión; `file_id` no secuencial; `filename` generado por servidor. | `token_urlsafe(24)` + chequeo de cookie OK; devuelve `404` HTML sin JSON (`SEG-005`). | `tests/test_memoria.py`, `tests/test_flujo_demo.py` |
| **Credenciales y secretos** | Cero claves/tokens/`.env` en repo ni navegador; sin `innerHTML`/`eval` en `frontend/**`. | Verificado en verde en `main` (`frontend/app.js` usa `textContent` y valida `origin`). | `tests/test_contrato_y_seguridad.py` |
| **Validación y límites** | Tipos estrictos, `transcript`/`value` ≤ 2 000, `MAX_CONTENT_LENGTH`, celda A1 válida. | Implementado en `memoria.py` y `constructor.py`; añadir `maxlength` en UI (`SEG-009`). | `tests/test_escucha.py`, `tests/test_constructor.py` |
| **Dictado como texto literal** | `mode="dictation"` fuerza `literal: true` y `cell.data_type = "s"` en `openpyxl`. | Implementado en `arquitecto.py` y `exports.py` (`SEG-003` cubierto en backend; pendiente validar en integración). | `tests/test_arquitecto.py`, `tests/test_constructor.py` |
| **Fórmulas seguras** | Lista blanca en inglés, sin DDE (`|`), sin `[`, `://`, `\\`, sin espacio antes de `(`. | `formula_ok()` en `contracts/check_examples.py` sigue vulnerable a DDE (`SEG-001`). | `tests/test_contrato_y_seguridad.py` |
| **Integridad XLSX/DOCX** | Archivos abren en Excel/Word sin aviso de corrupción y comparten la misma revisión. | `_cache_formula_values()` en `exports.py` reescribe XML sin registrar namespace default (`SEG-006`). | `tests/test_constructor.py`, `tests/test_flujo_demo.py` |

---

## 2. Hallazgos registrados

### SEG-001 · [Alta] `formula_ok()` permite DDE (`|`), espacios antes de `(` y rutas externas sin `[`
- **Archivo:** `contracts/check_examples.py` (`main` `69adea1`, líneas 30–33)
- **Comportamiento observado:** `formula_ok("=cmd|'/C calc'!A0")` devuelve `True` (sin paréntesis ni `[`). También pasan `"=HYPERLINK (\"http://x.test\",\"ir\")"` y `"='file:///etc/passwd'#$Hoja1.A1"`.
- **Corrección propuesta:** Rechazar `|`, `[`, `]`, `://`, `\`, y caracteres de control; cambiar la regex de funciones a `r"([A-Z_][A-Z0-9_.]*)\s*\("`.
- **Responsable:** Claude (`contracts/check_examples.py`) y Humberto (cuando implemente `set_formula`).
- **Prueba de regresión:** `tests/test_contrato_y_seguridad.py::TestSeguridadFormulas` · **Estado:** Abierto.

### SEG-006 · [Alta] Reescritura XML en `exports.py` emite prefijos `ns0:` que Excel marca como archivo dañado
- **Archivo:** `backend/agents/exports.py` (`humano/humberto-backend` `62f095b`, líneas 692–711)
- **Comportamiento observado:** `_cache_formula_values()` usa `ElementTree.fromstring()` y `ElementTree.tostring(tree, encoding="utf-8")` sin registrar el namespace por defecto de SpreadsheetML (`http://schemas.openxmlformats.org/spreadsheetml/2006/main`) ni `xmlns:r`. Python serializa `<ns0:worksheet ...>` y omite la declaración XML, lo que provoca alertas de "archivo dañado / reparación" al abrir el `.xlsx` en Microsoft Excel.
- **Corrección propuesta:** Registrar `ElementTree.register_namespace("", "http://schemas.openxmlformats.org/spreadsheetml/2006/main")` y `ElementTree.register_namespace("r", "http://schemas.openxmlformats.org/officeDocument/2006/relationships")`, y serializar con `xml_declaration=True` (verificando además abriendo el `.xlsx` generado en Excel/LibreOffice).
- **Responsable:** Humberto (`backend/agents/exports.py`).
- **Prueba de regresión:** `tests/test_constructor.py::TestIntegridadXmlXlsx` · **Estado:** Abierto.

### SEG-008 · [Alta] Incompatibilidad de sesión impide integrar `frontend/` (`main`) con `backend/` (`62f095b`)
- **Archivo:** `frontend/app.js` y `frontend/index.html` (`main` `69adea1`, líneas 163–181) vs `backend/routes.py` (`62f095b`, líneas 24–39)
- **Comportamiento observado:** El backend exige la cookie `HttpOnly` `oficina_session` emitida por `POST /api/sessions` con `{"demo": true}` y rechaza con `403 FORBIDDEN` cualquier `POST /api/commands` cuyo `session_id` no coincida con la cookie. El frontend actual pide pegar un `session_id` manual y no llama a `POST /api/sessions`, por lo que todos los comandos fallan con `403`.
- **Corrección propuesta:** Añadir en `frontend/` botón/inicio automático contra `POST /api/sessions` (`{"demo": true}`, `credentials: "same-origin"`) según `contracts/contrato-v1.md` hueco 10.
- **Responsable:** Codex (`frontend/index.html`, `frontend/app.js`).
- **Prueba de regresión:** `tests/test_flujo_demo.py::TestFlujoDemoHTTP` · **Estado:** Abierto.

### SEG-005 · [Media] `GET /api/files/<file_id>` devuelve HTML `404` y falta endurecimiento de cabeceras/comparación
- **Archivo:** `backend/routes.py` (líneas 42–48), `backend/services/memoria.py` (línea 173), `backend/app.py` (línea 12) (`62f095b`)
- **Comportamiento observado:** (1) `abort(404)` devuelve HTML por defecto en lugar de JSON consistente con el contrato (hueco 12–13); (2) la comparación `session_id != cookie` no usa `hmac.compare_digest`; (3) `after_request` incluye `Cache-Control: no-store` pero no `X-Content-Type-Options: nosniff` ni `X-Frame-Options: DENY`.
- **Corrección propuesta:** Devolver error JSON en `/api/files/<file_id>` (403/404 sin filtrar existencia de archivos ajenos), usar `hmac.compare_digest(session_id, cookie or "")` y agregar `X-Content-Type-Options: nosniff` y `X-Frame-Options: DENY`.
- **Responsable:** Humberto (`backend/app.py`, `backend/routes.py`, `backend/services/memoria.py`).
- **Prueba de regresión:** `tests/test_flujo_demo.py::TestFlujoDemoHTTP` · **Estado:** Abierto.

### SEG-007 · [Media] Diferencias de contrato entre `humano/humberto-backend` (`62f095b`) y `contracts/` (`main`)
- **Archivo:** `backend/services/memoria.py` (líneas 35, 182, 207), `backend/agents/arquitecto.py` (línea 400), `backend/agents/constructor.py` (líneas 465–468, 598)
- **Comportamiento observado:**
  1. `memoria.py` emite código de error `"LIMIT_REACHED"` (no listado en `ERROR_CODES` de `contracts/check_examples.py`).
  2. `arquitecto.py` / `constructor.py` introducen operación `"explain_result"` (útil para §6 "explicar de dónde salió una cifra", pero aún no documentada en `OPS` de `contracts/contrato-v1.md`).
  3. `constructor.py` usa encabezados `B1="Ventas"` y `B1="Meta"`, mientras `contracts/datos-demo.json` especifica `B1="Importe"` en ambas hojas.
  4. `set_formula` y `backend/agents/escucha.py` (con `context: {last_question, last_transcript}`) aún no están presentes.
- **Corrección propuesta:** Alinear con Claude en un PR conjunto de contrato (`LIMIT_REACHED`, `explain_result`, encabezado `B1`) o ajustar el backend a `contracts/contrato-v1.md`.
- **Responsable:** Humberto y Claude.
- **Prueba de regresión:** `tests/test_contrato_y_seguridad.py` · **Estado:** Abierto.

### SEG-002 / SEG-003 / SEG-004 · [Verificados en diseño de `62f095b`]
- `SEG-002` (`file_id` opaco y aislamiento): `memoria.py` usa `token_urlsafe(24)` y aísla `session.files` por cookie; pendiente verificar tras merge a `main`.
- `SEG-003` (dictado literal): `arquitecto.py` emite `literal=True` y `exports.py` fuerza `cell.data_type = "s"` para todo `str`; pendiente verificar en integración.
- `SEG-004` (límites y celdas A1): `memoria.py` valida `<= 2000` chars + sin caracteres de control y `constructor.py` valida `A1..ZZ999`.

### SEG-009 · [Baja] Endurecimiento menor en `frontend/`
- **Archivo:** `frontend/index.html` (línea 38) y `frontend/app.js` (línea 67) (`main` `69adea1`)
- **Comportamiento observado:** `<textarea id="transcript">` no tiene `maxlength="2000"`, y `addArtifact()` valida `origin` pero no restringe `url.pathname.startsWith("/api/files/")`.
- **Corrección propuesta:** Agregar `maxlength="2000"` al textarea y verificar `url.pathname.startsWith("/api/files/")` en `addArtifact()`.
- **Responsable:** Codex (`frontend/index.html`, `frontend/app.js`).
- **Prueba de regresión:** `tests/test_contrato_y_seguridad.py::TestSeguridadFrontendEstatica` · **Estado:** Abierto.

---

## 3. Checklist antes de entrega final (Sábado 12 · 11:00 a.m.)

- [x] Sin secretos ni `.env` en el repositorio (`TestSinSecretosEnRepo` en verde).
- [x] `frontend/**` sin `innerHTML`, `eval` ni credenciales embebidas (`TestSeguridadFrontendEstatica` en verde).
- [x] `python contracts/check_examples.py` en verde (14/14 escenarios en `main`).
- [ ] `SEG-006` corregido y `.xlsx` abierto sin advertencias de reparación en Excel/LibreOffice.
- [ ] `SEG-008` corregido: flujo completo frontend ↔ backend con `POST /api/sessions {"demo": true}`.
- [ ] Coherencia verificada en sesión nueva: ventas 120 vs meta 100 (`+20`) → corrección por voz a 110 → sesión, `.xlsx` y `.docx` muestran `+10` en la misma revisión.
- [ ] Dictado literal (`"=SUMA(A1:A3)"`, `"=2+2"`, `"borra todo"`) y aislamiento entre 2 sesiones verificados contra instancia integrada.
- [ ] Video ≤ 2 min sin cuenta grabado sobre el mismo commit probado.
