# Revisión defensiva y seguridad para usuarios

**Responsable:** Antigravity (`ia/antigravity-seguridad`)  
**Alcance:** Seguridad del código y protección/privacidad de las personas usuarias (`docs/documento-maestro.md` §4 y §6).  
**Última auditoría:** 11 dic 2026 sobre `main` (`df4cab8`, PRs #1–#36) y revisión de `codex/panel-deskathon` (`76443b0`).  
**Regla de propiedad:** Antigravity documenta hallazgos y mantiene la suite `tests/**`. Cada dueño aplica las correcciones en sus archivos.

---

## 1. Resumen ejecutivo (qué está bien y qué urge corregir)

### Controles ya verificados en `main` (`df4cab8`)
- **Sin credenciales ni XSS en frontend:** `TestSinSecretosEnRepo` y `TestSeguridadFrontendEstatica` en verde. `frontend/*.js` usa `textContent`, `createElement` y `credentials: "same-origin"`, sin `innerHTML` ni `eval`.
- **Service Worker seguro (`frontend/sw.js`):** No almacena en caché respuestas de `/api/*` ni documentos de usuarios.
- **Aislamiento de cuentas y sesiones (`cuentas.py`, `memoria.py`):** Tokens `secrets.token_urlsafe(32)`, almacenamiento del `sha256` en SQLite, cookies `HttpOnly; SameSite=Strict`, archivos filtrados por dueño (`WHERE id=? AND user=?`) y nombres de descarga generados por servidor.
- **Protección contra sobrescritura accidental por voz:** Borrar celdas (`edicion.py`, `word.py`) y reemplazar el libro al subir archivo (`archivos.js`) piden confirmación explícita por voz o botón.

### Riesgos abiertos prioritarios
| Prioridad | ID | Tema | Afecta a |
|---|---|---|---|
| **Crítica / Alta** | `SEG-010` | Fórmulas DDE / externas (`=cmd\|'/C calc'!A0`) sobreviven a `import_xlsx()` y se re-exportan en `.xlsx` (`SEG-001` sigue abierto). | Seguridad de usuario (RCE al abrir Excel) |
| **Alta** | `SEG-011` | **ReDoS** en `formulas._match()` (criterios `COUNTIF`/`SUMIF` con múltiples `*` congelan el servidor) y DoS en `=10^10000` (crash 500 de `json.dumps`). | Disponibilidad / servidor |
| **Alta** | `SEG-012` | DoS al subir `.xlsx`: `ws.iter_rows()` sin `max_row`/`max_col` itera hojas dispersas (ej. `Z9999` 4.8 KB tarda ~1 s; `XFD1048576` bloquea el proceso) + XML con `<!DOCTYPE`/`<!ENTITY>` sin bloquear (riesgo XML bomb). | Disponibilidad / memoria |
| **Alta** | `SEG-006` | `exports.py` escribe `<ns0:worksheet ...>` en `.xlsx` con fórmulas (comprobado en test actual). | Integridad de archivos del usuario |
| **Alta** | `SEG-013` | `oficina_session` y `oficina_user` se envían **sin `Secure`** detrás del proxy HTTPS de Render (falta `ProxyFix`). | Seguridad de sesión de usuarios en tránsito |
| **Alta** | `SEG-014` | **Privacidad y equipos compartidos:** sin aviso al enviar todo el libro a Groq (`arquitecto_llm.py`) y sin botón/comando para cerrar sesión o borrar cuenta/archivos de un equipo compartido (`oficina_user` dura 1 año). | Privacidad de personas usuarias |

---

## 2. Hallazgos de seguridad del código

### SEG-001 + SEG-010 · [Alta] Bypass de lista blanca de fórmulas (DDE, espacios, rutas) y persistencia vía `import_xlsx`
- **Archivos:** `contracts/check_examples.py` (líneas 36–39), `backend/agents/formulas.py` (líneas 54–56), `backend/services/importar.py` (líneas 70–74)
- **Comportamiento observado:**
  - `allowed(formula)` y `formula_ok(f)` aceptan `"=cmd|'/C calc'!A0"`, `"=HYPERLINK (\"http://evil.test\",\"x\")"` y `"='file:///etc/passwd'#$Hoja1.A1"`.
  - Al subir un `.xlsx` con `=cmd|'/C calc'!A0`, `import_xlsx()` lo guarda en `book.formulas` porque solo valida `allowed()` (y no si `evaluate()` lo parsea). Al exportar, `exports.py` lo vuelve a escribir como fórmula activa en el `.xlsx` descargado.
- **Corrección propuesta:**
  1. En `formula_ok()` y `allowed()`: rechazar `|`, `[`, `]`, `://`, `\`, y caracteres de control; cambiar la regex a `r"([A-Z_][A-Z0-9_.]*)\s*\("`.
  2. En `importar.py`: exigir que la fórmula sea aceptada por el parser (`_Parser` / `evaluate` o validación de tokens) antes de guardarla en `book.formulas`.
- **Responsable:** Claude (`contracts/`, `formulas.py`, `importar.py`)
- **Prueba:** `tests/test_contrato_y_seguridad.py::TestSeguridadFormulas`, `tests/test_importar.py::TestSeguridadImportacion` · **Estado:** Abierto

### SEG-011 · [Alta] Denegación de servicio (ReDoS y crash 500) en `formulas.py`
- **Archivo:** `backend/agents/formulas.py` (líneas 169, 258–259, 290)
- **Comportamiento observado:**
  - `_match()` convierte cada `*` del criterio de `COUNTIF`/`SUMIF`/`AVERAGEIF` en `.*` dentro de `re.fullmatch(pattern, ...)`. Un criterio `"****************!"` sobre una cadena de 23 caracteres provoca backtracking exponencial (probado: `16` `*` colgó la ejecución >20 s).
  - `=10^10000` en `power()` calcula un entero de 33,220 bits; al serializar la respuesta JSON (`jsonify`), Python lanza `ValueError: Exceeds the limit (4300 digits) for integer string conversion` (HTTP 500). Lo mismo aplica a `10 ** int(digits)` en `_round()`.
- **Corrección propuesta:**
  1. En `_match()`: colapsar `\*+` consecutivos a `*` antes de construir la regex, limitar longitud de criterio (`<= 200`) o usar un matcher iterativo $O(n \cdot m)$ para `*`/`?`.
  2. Limitar exponentes (`abs(exp) <= 1000` y resultado `isfinite` y `abs(v) <= 10**12`, o `FormulaError`), y limitar `digits` en `_round()` (`-15 <= digits <= 15`).
- **Responsable:** Claude / Humberto (`backend/agents/formulas.py`)
- **Prueba:** `tests/test_constructor.py::TestSeguridadMotorFormulas` · **Estado:** Abierto

### SEG-012 · [Alta] Agotamiento de CPU/memoria al importar `.xlsx` dispersos o con DTD/entidades XML
- **Archivo:** `backend/services/importar.py` (líneas 43–68, 143)
- **Comportamiento observado:**
  - `ws.iter_rows()` sin `max_row=MAX_ROWS, max_col=MAX_COLS` recorre todas las celdas vacías hasta `ws.max_row × ws.max_column`. Un `.xlsx` de 4,830 bytes con una sola celda en `Z9999` tardó `1.0031 s`; uno en `XFD1048576` bloquea el servidor.
  - Con `lxml` instalado, `openpyxl.load_workbook()` expande declaraciones `<!DOCTYPE ... <!ENTITY ...>>` dentro de los XML del ZIP (comprobado en prueba: `&test;` se resolvió a `'XXE_LEAK'`), dejando abierta la superficie a XML bombs (Billion Laughs).
- **Corrección propuesta:**
  1. En `import_xlsx()`: rechazar cualquier entrada `.xml`/`.rels` dentro del ZIP que contenga `<!DOCTYPE` o `<!ENTITY` (case-insensitive) antes de abrir con `openpyxl` o `python-docx`.
  2. Pasar `ws.iter_rows(max_row=MAX_ROWS, max_col=MAX_COLS)` (o comprobar `ws.max_row` / `ws.max_column` e iterar `_cells` directamente en `openpyxl`) y contar celdas omitidas de forma segura.
- **Responsable:** Claude / Humberto (`backend/services/importar.py`)
- **Prueba:** `tests/test_importar.py::TestSeguridadImportacion` · **Estado:** Abierto

### SEG-006 · [Alta] XML de hojas `.xlsx` con fórmulas contiene prefijos `ns0:`
- **Archivo:** `backend/agents/exports.py` (líneas 151–170)
- **Comportamiento observado:** Comprobado hoy al correr `tests/test_constructor.py::TestIntegridadXmlXlsx`: `xl/worksheets/sheet3.xml` se serializa como `<ns0:worksheet xmlns:ns0="...">`, sin registrar namespace por defecto ni `xml_declaration=True`. Excel suele pedir reparar el archivo al abrirlo.
- **Corrección propuesta:** Registrar `ElementTree.register_namespace("", "http://schemas.openxmlformats.org/spreadsheetml/2006/main")` y `r`, o usar `lxml` / conservar atributos originales del elemento raíz.
- **Responsable:** Humberto (`backend/agents/exports.py`)
- **Prueba:** `tests/test_constructor.py::TestIntegridadXmlXlsx` · **Estado:** Abierto

### SEG-013 · [Alta] Cookies de sesión y cuenta sin flag `Secure` detrás del proxy de Render + falta cabeceras HTTP
- **Archivo:** `backend/app.py`, `backend/routes.py` (líneas 40, 62–63)
- **Comportamiento observado:** Probado con `X-Forwarded-Proto: https`: `Set-Cookie` se emite sin `; Secure`, porque Flask no tiene configurado `ProxyFix`. En producción (Render termina TLS en el proxy), `request.is_secure` es `False`, dejando las cookies expuestas si alguien accede por HTTP plano. Además faltan `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY` y `Content-Security-Policy`.
- **Corrección propuesta:** Aplicar `werkzeug.middleware.proxy_fix.ProxyFix(app.wsgi_app, x_proto=1, x_host=1)` en `create_app()` y añadir `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY` y `Referrer-Policy: no-referrer` en `after_request`.
- **Responsable:** Humberto (`backend/app.py`, `backend/routes.py`)
- **Prueba:** `tests/test_flujo_demo.py::TestSeguridadHTTP` · **Estado:** Abierto

### SEG-015 · [Media] Agotamiento global de sesiones (`64` sin TTL) y duplicación de archivos en reintentos
- **Archivo:** `backend/services/memoria.py` (líneas 79, 133), `backend/routes.py` (líneas 45–50, 80, 88, 95, 112, 119)
- **Comportamiento observado:**
  1. Comprobado en prueba: crear 64 sesiones sin usar (`POST /api/sessions`) hace que todas las visitas nuevas reciban `429` de forma permanente hasta reiniciar el servidor (no hay expiración por inactividad ni desalojo LRU). Lo mismo aplica a `MAX_USERS = 5000` en `cuentas.py`.
  2. Comprobado en prueba: reintentar 3 veces el mismo `request_id` idempotente en `/api/commands` ejecuta `accounts.save_file()` 3 veces en `routes.py`, duplicando el archivo en SQLite y desplazando archivos previos del límite de 20.
  3. `memoria.py` línea 133 compara `session_id != cookie` sin `hmac.compare_digest` y `routes.py` usa `abort(404)` (HTML en lugar de JSON).
- **Corrección propuesta:** Evicción LRU / TTL (ej. 2 h de inactividad) en `Memory.create`; evitar `save_file` en respuestas cacheadas de `request_id`; usar `hmac.compare_digest`; devolver JSON en errores `404`.
- **Responsable:** Humberto / Claude (`backend/routes.py`, `backend/services/memoria.py`)
- **Prueba:** `tests/test_memoria.py`, `tests/test_flujo_demo.py` · **Estado:** Abierto

### SEG-016 · [Media] Bloqueo prolongado por petición LLM bajo `session.lock` y límites de salida en `arquitecto_llm.py`
- **Archivo:** `backend/agents/arquitecto_llm.py` (líneas 174–221, 240–254), `backend/services/memoria.py` (línea 138)
- **Comportamiento observado:** `_ask()` puede encadenar hasta 5 llamadas (`timeout=20` s) + 20 s de espera (y repetir una segunda vez en `_missing_headers`) manteniendo adquirido `session.lock`. Además `_to_contract()` no acota `len(operations)` ni sanitiza longitud/caracteres de control en `title` de `add_chart` (en `add_chart` pasa cualquier string largo al XML/SVG).
- **Corrección propuesta:** Acotar `len(operations) <= 200` y `len(title) <= 120` sin caracteres de control en `_to_contract()`/`constructor.py`, y reducir el tiempo máximo total de reintentos por petición.
- **Responsable:** Claude (`backend/agents/arquitecto_llm.py`, `backend/agents/constructor.py`)
- **Prueba:** `tests/test_arquitecto.py` · **Estado:** Abierto

---

## 3. Seguridad y privacidad de las personas usuarias (`frontend/` y flujo)

### SEG-014 · [Alta] Transmisión silenciosa de documentos a Groq y cookie persistente de 1 año en equipos compartidos
- **Archivos:** `frontend/index.html`, `frontend/app.js` (líneas 1072–1087), `backend/agents/arquitecto_llm.py` (líneas 280–286), `backend/routes.py` (líneas 62–63)
- **Comportamiento observado para quien usa la app:**
  1. **Datos del documento enviados a IA externa sin aviso:** Cuando la persona sube un Excel o Word (por ejemplo nómina, cobranza, clientes) y dicta un comando, `arquitecto_llm.py` envía el contenido completo de `workbook` y el texto de voz a la API externa de Groq. La interfaz solo avisa en el diálogo de voz sobre voces en línea del navegador (`index.html` línea 29), pero **no informa ni pide consentimiento respecto al envío de archivos/comandos al modelo externo**.
  2. **Riesgo en computadoras compartidas / bibliotecas / escuelas:** `POST /api/account` asigna una cookie `oficina_user` por **1 año** sin inicio/cierre de sesión y guarda automáticamente cada archivo exportado (`.xlsx`/`.docx`) en SQLite. Si otra persona usa después el mismo navegador, puede decir «Mis archivos» y abrir o descargar los documentos privados de la persona anterior. **No existe botón ni comando de voz («olvidar este equipo» / «borrar mis archivos») para limpiar la cookie y los archivos guardados.**
- **Corrección propuesta:**
  1. Añadir un aviso claro y accesible (leído al subir archivo o en el mensaje inicial/ayuda) indicando si el procesamiento de comandos usa un servicio externo de IA (Groq) y evitar enviar datos confidenciales innecesarios en demo.
  2. Agregar endpoint `DELETE /api/account` (borra cookie `oficina_user` y registros en SQLite del usuario) + botón/comando de voz «Cerrar sesión y borrar mis datos de este navegador».
- **Responsable:** Muse / Codex (`frontend/`) y Claude / Humberto (`backend/routes.py`, `backend/services/cuentas.py`)
- **Estado:** Abierto

### SEG-017 · [Media] Sanitización del nombre de archivo subido y validación en `frontend/app.js`
- **Archivos:** `backend/services/importar.py` (líneas 98, 108, 166), `frontend/app.js` (líneas 75, 474, 592, 653), `frontend/index.html` (línea 84)
- **Comportamiento observado:**
  - `importar.py` usa `file.filename` sin limpiar rutas (`os.path.basename`) ni acotar longitud antes de devolverlo y narrarlo en `speech`.
  - `frontend/app.js` `addArtifact()` valida `origin` pero no restringe `url.pathname.startsWith("/api/files/")`; `exec(ref)` sin null-check puede lanzar `TypeError` si llega una referencia inesperada; `<textarea id="transcript">` no tiene `maxlength="2000"` (`SEG-009`).
- **Corrección propuesta:** Normalizar `filename = Path(filename).name[:120]` en `importar.py`; añadir `url.pathname.startsWith("/api/files/")`, guardas contra `null` en `exec(ref)` y `maxlength="2000"` en `index.html`.
- **Responsable:** Claude (`importar.py`) y Muse/Codex (`frontend/`)
- **Prueba:** `tests/test_contrato_y_seguridad.py`, `tests/test_importar.py` · **Estado:** Abierto

### SEG-005 / SEG-007 / SEG-008 / SEG-009 · Estado actualizado
- **`SEG-008` (Sesión frontend ↔ backend):** **RESUELTO** en `main` (`frontend/app.js` ya llama a `POST /api/sessions` con `credentials: "same-origin"`).
- **`SEG-002`, `SEG-003`, `SEG-004`:** **IMPLEMENTADOS Y VERIFICADOS** en `main` (aislamiento de descargas por cookie, dictado literal con `data_type = "s"`, límites de entrada y celdas `A1:ZZ999`).
- **`SEG-005` (`abort(404)` HTML y headers):** Sigue **abierto** (incorporado en `SEG-013` y `SEG-015`).
- **`SEG-007` (Contrato vs backend):** `LIMIT_REACHED`, `explain_result`, `add_chart`, `add_sheet`, `format_cells`, `sort_range` y encabezados de `demo_workbook` (`Ventas`/`Meta` vs `Importe` en `datos-demo.json`) siguen con diferencias respecto a `contracts/check_examples.py` (`ERROR_CODES`, `OPS`).
- **`SEG-009`:** Incorporado en `SEG-017`.

---

## 4. Nota sobre `codex/panel-deskathon` (`76443b0`)

Revisión preventiva antes de fusionar a `main`:
- `panel-deska/informe.mjs` valida sucursales (≤ 50, máx 48 chars, sin caracteres de control, importes `0..1e9` con 2 decimales), `panel-deska/app.mjs` usa `textContent` (sin `innerHTML`), y `panel.json` declara `network: []`.
- **Única observación menor (`SEG-018` · Baja):** en `panel-deska/office.mjs`, el generador propio de XML para Excel/Word debe escapar `& < > " '` en valores de texto de sucursales antes de interpolar en `<t>`/`<v>`, para evitar XML mal formado o inyección XML si una sucursal tiene `&` o `<`.

---

## 5. Correcciones aplicadas y verificadas (11 dic 2026)

Se aplicaron parches defensivos mínimos y compatibles con producción para todos los hallazgos abiertos (`SEG-001`..`SEG-017`):

- **`SEG-001` / `SEG-010` (Corregido):** `contracts/check_examples.py:formula_ok()` y `backend/agents/formulas.py:allowed()` ahora bloquean `|`, `]`, `\`, `://`, caracteres de control y espacios antes de `(`. `import_xlsx()` valida igual antes de conservar fórmulas.
- **`SEG-011` (Corregido):** `formulas._match()` reemplazó la regex propensa a ReDoS por un matcher iterativo $O(n \cdot m)$ (`_wildcard_match`); `power()` y `_round()` acotan exponentes, dígitos y tamaño de enteros para evitar cuelgues o fallos `ValueError` de JSON.
- **`SEG-012` (Corregido):** `backend/services/importar.py` valida el tamaño real descomprimido, bloquea `<!DOCTYPE` / `<!ENTITY` en XMLs internos y lee solo celdas pobladas vía `ws._cells` (importación de hoja dispersa en < 10 ms).
- **`SEG-006` (Corregido):** `backend/agents/exports.py` registra los namespaces OOXML por defecto y escribe declaración XML, eliminando los prefijos `ns0:` en hojas `.xlsx` con fórmulas.
- **`SEG-013` (Corregido):** `backend/app.py` aplica `ProxyFix(x_proto=1, x_host=1)` para emitir `Secure` detrás de Render y añade `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer` y `Content-Security-Policy`.
- **`SEG-014` (Corregido):** Añadido `DELETE /api/account` (`cuentas.py` + `routes.py`), botón **«Borrar mis datos»** y comando de voz **«borra mis datos»** en `frontend/` más aviso de privacidad visible en `frontend/index.html`.
- **`SEG-015` / `SEG-016` / `SEG-017` (Corregido):** Evicción LRU/TTL en `Memory.create()` (sin bloqueo permanente en 64 sesiones), `hmac.compare_digest` para cookies, deduplicación de `accounts.save_file()` en reintentos, errores JSON en 404, sanitización de `filename` en `importar.py`, acotación en `arquitecto_llm.py`, `maxlength="2000"`, filtro `/api/files/` y guardas en `frontend/app.js`.
- **Pendiente menor fuera de `main`:** `SEG-018` (escapado XML en `codex/panel-deskathon`).

## 6. Checklist final

- [x] `TestSinSecretosEnRepo` y `TestSeguridadFrontendEstatica` en verde.
- [x] `python contracts/check_examples.py` en verde (21/21 escenarios).
- [x] `tests/` completo en verde sin regresiones abiertas (`OK`, 0 fallos, 0 `expectedFailure`).
- [x] `backend.test_tablas` (17/17) y pruebas Node de frontend (9/9) en verde.
- [x] `scripts/probar_cuentas.py`, `scripts/probar_subida.py` y `scripts/probar_arquitecto_llm.py` en verde.
