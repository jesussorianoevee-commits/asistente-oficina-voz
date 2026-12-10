# Deskathon 2026 · Documento maestro del equipo
## Asistente de oficina por voz

**Equipo de trabajo:** Humberto Soriano, Muse, Codex, Claude y Antigravity. Humberto coordina y representa la participación humana. Muse, Codex, Claude y Antigravity son herramientas de IA del mismo equipo. En el registro, declara a las personas participantes conforme a las bases y describe el uso de IA en la entrega.

Este documento organiza la ejecución del plan de producto. Todos trabajan sobre un repositorio nuevo y un mismo flujo de demostración.

## 1. Resultado que debemos entregar

Una persona que trabaja con documentos de oficina puede pedir un trabajo, dirigir cambios por voz, escuchar qué ocurrió y descargar archivos editables. El flujo de la demo debe poder completarse sin mirar la pantalla. También habrá controles accesibles con teclado.

**Caso de demo:** comparar ventas contra presupuesto por sucursal. El asistente genera un Excel ejecutivo con varias pestañas, explica de dónde salió un resultado, recibe una corrección por voz, recalcula y genera un Word con las cifras corregidas. Los archivos se abren y se pueden editar.

**Orden de ejecución:** Excel con voz primero, Word alimentado por el mismo libro después y PowerPoint como expansión. La memoria mínima mantiene el libro activo durante la sesión. La recuperación en sesiones posteriores, una galería extensa y la integración con Deska se evalúan después del flujo principal. Si Word no supera la prueba de coherencia, la entrega muestra el Excel completo y la descripción declara el alcance efectivamente demostrado.

## 2. Propiedad de archivos y ramas

| Integrante | Rama desde main | Archivos propios y responsabilidad |
|---|---|---|
| Humberto | `humano/humberto-backend` | `backend/**`, `requirements.txt`. Backend, cálculo, estado del libro y generación XLSX/DOCX. Integra los PR y realiza la entrega. |
| Codex | `ia/codex-frontend` | `frontend/**`. Micrófono, narración, accesibilidad, interacción y descargas. |
| Claude | `ia/claude-contrato` | `contracts/**`. Especificación y ejemplos del JSON, casos límite del planificador y revisión técnica del backend. Pasa sus hallazgos a Humberto. |
| Antigravity | `ia/antigravity-seguridad` | `tests/**`, `docs/seguridad.md`. Revisión defensiva, pruebas de integración, regresiones y verificación de entregables. |
| Muse | `ia/muse-coordinacion` | `README.md`, `docs/demo.md`, `docs/estado.md`. Coordina bloqueos, guion, avances y lista de entrega. |

Estas rutas son la estructura acordada para iniciar. Si el repositorio ya tiene otra estructura, Muse registra el mapeo antes de repartir cambios. Cada persona o agente trabaja en su rama y abre un PR a `main`, sin commits directos a `main`. Si un hallazgo requiere editar archivos ajenos, se entrega al dueño con evidencia y una propuesta de cambio. Un cambio al contrato requiere revisión conjunta de Humberto, Codex y Claude antes de integrarse. Revisar en una misma revisión integrada, con commit identificado.

## 3. Contrato JSON v1 · un recorrido completo

El frontend envía `POST /api/commands` con JSON UTF-8. La sesión se inicia previamente con un identificador opaco validado por el servidor. El ejemplo corrige por voz una meta de 100 a 110, con ventas de 120. En los comandos de navegación o dictado claro, Arquitecto puede aplicar reglas directas. En los encargos delegados, interpreta el objetivo y produce las operaciones. Constructor valida y aplica las operaciones, calcula resultados y exporta archivos cuando corresponda. Narrador verbaliza los resultados que devuelve Constructor.

### Frontend → Escucha

```json
{"schema_version":1,"request_id":"cmd-001","session_id":"ses-demo","expected_revision":4,"mode":"command","transcript":"Cambia la meta de Centro a ciento diez"}
```

### Escucha → Arquitecto

```json
{"schema_version":1,"request_id":"cmd-001","session_id":"ses-demo","expected_revision":4,"mode":"command","transcript":"Cambia la meta de Centro a ciento diez","locale":"es-MX"}
```

### Arquitecto → Constructor

```json
{"schema_version":1,"request_id":"cmd-001","session_id":"ses-demo","expected_revision":4,"decision":"execute","operations":[{"op":"set_cell","args":{"sheet":"Presupuesto","cell":"B2","value":110}}],"question":null}
```

### Constructor → Narrador

```json
{"schema_version":1,"request_id":"cmd-001","session_id":"ses-demo","status":"ok","revision":5,"active":{"sheet":"Presupuesto","cell":"B2"},"changes":[{"sheet":"Presupuesto","cell":"B2","before":100,"after":110}],"results":[{"label":"Desviación de Centro","sheet":"Resumen","cell":"D2","value":10}],"artifacts":[],"question":null,"error":null}
```

### Narrador → Frontend

```json
{"schema_version":1,"request_id":"cmd-001","status":"ok","revision":5,"active":{"sheet":"Presupuesto","cell":"B2"},"changes":[{"sheet":"Presupuesto","cell":"B2","before":100,"after":110}],"results":[{"label":"Desviación de Centro","sheet":"Resumen","cell":"D2","value":10}],"artifacts":[],"question":null,"error":null,"speech":"Cambié la meta de Centro de 100 a 110 en Presupuesto, B2. La desviación es de 10 en Resumen, D2."}
```

### Reglas compartidas

- `mode` admite `command` o `dictation`. El dictado se guarda como texto literal en la celda activa, incluso si parece un comando o una fórmula. Las fórmulas pasan por una operación explícita validada.
- `decision` admite `execute` o `clarify`. Con `clarify`, `operations` es vacío y `question` contiene la pregunta. Constructor conserva el libro. Narrador responde con `status: "needs_clarification"` y lee la pregunta.
- Operaciones iniciales y argumentos: `go_to {sheet,cell}`, `set_cell {sheet,cell,value}`, `describe_workbook {}`, `build_report {actual_sheet,budget_sheet,summary_sheet}`, `undo {}` y `export {format}`. Para la demo, `build_report` usa tablas de sucursal e importe con encabezados acordados en los datos de prueba. `format` admite `xlsx` y `docx`, este último al estar integrado.
- `status` admite `ok`, `needs_clarification` o `error`. Las listas vacías son `[]` y los campos sin valor son `null`. Un error devuelve `error: {"code":"REVISION_CONFLICT","message":"El libro cambió. Revisa la versión actual."}` u otro código documentado. Una operación rechazada conserva el estado. La revisión del libro aumenta solo al modificarlo. Un mismo `request_id` dentro de una sesión no ejecuta dos veces una modificación.
- Cada exportación añade a `artifacts` un objeto con `file_id`, `filename`, `format`, `revision` y `download_url`. El servidor comprueba que la sesión solicitante sea la dueña del archivo. XLSX y DOCX para la demo deben salir de la misma revisión.
- Claude mantiene este contrato en `contracts/`. Humberto y Codex prueban contra los mismos ejemplos. El JSON muestra interfaces, no presupone cuatro modelos separados.

## 4. Seguridad y pruebas de Antigravity

Revisar defensivamente el código y la instancia del equipo con datos ficticios. Verificar aislamiento de sesiones y autorización de descargas, credenciales fuera del repositorio y del navegador, validación de tipos y límites de entrada, dictado tratado como texto, y validación de operaciones antes de escribir o exportar. Comprobar que la narración no expone datos de otra sesión. Registrar cada hallazgo con severidad, archivo, comportamiento observado, corrección propuesta, responsable y prueba de regresión. Antigravity puede añadir pruebas en su rama. Humberto o Codex aplican las correcciones en la parte que les corresponde.

## 5. Orden de trabajo y traspasos

1. **Jueves 10 · Contrato y primer flujo.** Humberto verifica el registro del equipo antes de las 6:00 p.m. si sigue pendiente. Humberto, Claude y Codex revisan el contrato. Antigravity prepara el caso de prueba. Muse confirma quién tiene cada bloqueo. Primer hito integrado: escuchar un comando, cambiar una celda, anunciar su valor y exportar un XLSX que abra.
2. **Viernes 11 · Integración y prueba.** Añadir el análisis de varias pestañas, deshacer y explicación por voz. Cuando Excel pase la prueba completa, conectar Word. Antigravity reproduce el flujo desde una sesión nueva. Si participa una persona ciega, incorporar sus hallazgos y documentar el alcance real de la prueba. Grabar un primer video y guardar una entrega preliminar cuando esté disponible.
3. **Sábado 12 · Revisión y entrega.** Usar el commit probado para grabar o actualizar el video. Verificar archivos, repositorio y enlaces desde una sesión independiente. Meta interna: guardar la entrega a las **11:00 a.m.** Cierre oficial: **12:00 p.m.**, hora de Aguascalientes (UTC−6). Cuenta la última versión guardada en «Mi equipo».

**Formato de actualización para todos:** estado · rama/commit · qué probé y resultado · bloqueo o decisión pendiente · siguiente acción y responsable. Avisar de inmediato si cambia el contrato o falla el flujo principal. Cada responsable se hace cargo de corregir su parte y avisar cuando esté lista para integrar. Mantener una única versión candidata para la demo.

## 6. Cuándo podemos decir que está listo

| Prueba | Evidencia esperada |
|---|---|
| **Acción por voz** | En una sesión nueva, dictar un dato, provocar una aclaración, confirmar el cambio y deshacerlo. La voz anuncia el resultado real. |
| **Agente y trazabilidad** | Pedir el análisis por sucursal. El agente ejecuta el trabajo, muestra o anuncia qué herramienta usó y puede explicar de qué hoja, celdas o fórmula salió una cifra. |
| **Corrección entre archivos** | Con datos ficticios, ventas de 120 contra una meta de 100 dan una desviación de +20. Cambiar la meta a 110 por voz. La sesión, el XLSX abierto y el DOCX muestran +10. |
| **Accesibilidad** | Completar el recorrido sin mirar, con voz y lector de pantalla donde aplique. Se puede activar el micrófono con controles accesibles y se entienden los mensajes de error y exportación. Registrar entorno y resultado. |
| **Entrega final** | Los archivos abren y son editables. El código del video coincide con la versión probada. El video se reproduce sin cuenta y dura como máximo dos minutos. |

## 7. Entrega del Deskathon

- Repositorio público en GitHub o GitLab, con código de este proyecto iniciado durante el evento. README con instalación, uso, comandos de la demo y explicación del agente.
- Video de hasta dos minutos, visible sin cuenta en YouTube, Loom, Google Drive o Vimeo. Mostrar petición, decisión y acción del agente, corrección audible y archivos terminados. El jurado revisa video y código.
- Descripción en «Mi equipo» con problema, público, uso y papel de la IA. El enlace de prueba es opcional.
- Integración con Deska opcional. Si ya funciona, mostrarla en el video y documentar instalación y acciones en el README. Hasta 7 puntos por el panel y 3 por acciones que otros agentes puedan usar.
- Prioridad del jurado: 30 resultado de punta a punta, 25 trabajo del agente, 20 facilidad para el consumidor, 15 originalidad y 10 video y descripción. Usar los criterios para seleccionar qué demostrar, sin anticipar la puntuación.

**Escena que debe quedar grabada:** Humberto corrige una cifra por voz, escucha el nuevo resultado y abre el Excel y el Word que muestran el mismo dato corregido.
