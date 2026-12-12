# Oficina por voz

[Probar la aplicación sin cuenta](https://asistente-oficina-voz.onrender.com/) · [Panel para Deska](#instalar-el-panel-en-deska) · [Descripción para el jurado](docs/entrega-deskathon.md)

Una persona ciega o con baja visión puede dictar datos, preguntar qué cambió y corregir una cifra antes de descargar el informe. El libro de Excel y el documento de Word salen de la misma revisión. El proyecto se desarrolló para **Agentes para todos**, Deskathon 2026, por el equipo Jesús Soriano.

## Probar con datos ficticios

Elige **Demo de ventas**. Usa **Micrófono** o **Alt + M** y permite el acceso del navegador. También puedes escribir cada instrucción en modo **Comando**. Espera la respuesta entre pasos.

1. «Compara las ventas con el presupuesto por sucursal». En Resumen, Centro tiene ventas de 120, meta de 100 y diferencia de +20.
2. «Cambia la meta de Centro a ciento diez». La diferencia baja a +10. Norte sigue en +10.
3. «Exporta a Excel y a Word». Descarga ambos archivos. En la revisión 2 verás 120, 110 y +10 para Centro. La celda D2 de Resumen usa la fórmula `=B2-C2`.

**Escape** detiene la lectura. Prueba «Repite», «Dónde estoy» o «Léeme la fila 2». En **Ajustar voz** puedes escuchar una muestra. El reconocimiento y las voces disponibles dependen del navegador y del sistema. Para dictar, usa un navegador compatible con Web Speech API en HTTPS o localhost.

## Otras tareas en la web

- Desde **Hoja en blanco**, pregunta «¿Qué plantillas hay?». Para explorar repuestos, di «Plantilla de MRO» y luego «Ejemplo». Hay 13 plantillas de industria y oficina.
- Usa **Dictar tabla** para capturar varias filas, **Tabla dinámica** para agruparlas o **Graficar** para visualizar datos. Si el asistente pregunta qué calcular, especifica la operación y la columna, por ejemplo «suma Ventas».
- Con **Subir archivo** puedes elegir un Excel o Word, escuchar su contenido y editarlo. La selección inicial puede requerir usar el selector del sistema. La importación no garantiza conservar el formato original ni todos los objetos incrustados. Trabaja con copias.

## Cómo se hace el trabajo

El navegador convierte la voz en texto. El [Arquitecto](backend/agents/arquitecto_llm.py) puede usar un modelo de lenguaje para elegir operaciones admitidas según el contexto. Hay reglas locales para instrucciones conocidas y preguntas de aclaración. En modo dictado, el texto se trata como contenido literal.

El [Constructor](backend/agents/constructor.py) aplica las operaciones al documento. El servidor conserva la revisión y genera archivos editables con openpyxl y python-docx. El lector del navegador anuncia los cambios y permite repetirlos. Puedes revisar el [contrato de operaciones](contracts/contrato-v1.md) y los [datos de ejemplo](contracts/datos-demo.json).

## Instalar el panel en Deska

1. Usa Deska Desktop 2.9.0 o posterior con sesión iniciada. [Descarga el repositorio en ZIP](https://github.com/jesussorianoevee-commits/asistente-oficina-voz/archive/refs/heads/main.zip) y descomprímelo, o clónalo.
2. En **Marketplace → Yours → My panels → Create a panel**, elige **Load a folder**. Selecciona [panel-deska](panel-deska), la carpeta que contiene `panel.json`. No necesita servidor, claves ni compilación.
3. Abre **Oficina por voz**. En **Try an action** prueba `cambiar_meta` con `{"sucursal":"Centro","meta":110}` y después `leer_resumen` con `{}`. En el ejemplo inicial verás Centro +10, Norte +10 y una diferencia total de +20. **Deshacer** revierte el último cambio.
4. En una tarea local supervisada, pide al agente que consulte los paneles conectados y use **Oficina por voz**. Por ejemplo, «Cambia la meta de Centro a 110 y lee el resumen». Revisa las autorizaciones que muestre Deska. Para guardar en tu PC, usa **Guardar Excel** y **Guardar Word** en el panel y elige la ubicación.

El panel implementa el informe de ventas y presupuesto con almacenamiento local de Deska. Su información es independiente de la sesión web. Recibe instrucciones a través del agente de Deska o del formulario. La lectura en voz alta depende de la síntesis disponible. El micrófono propio, las plantillas y la importación están en la aplicación web.

| Acción del agente | Resultado |
| --- | --- |
| `preparar_informe` | Sustituye la tabla completa por 1 a 50 sucursales únicas. Ejemplo de entrada `{"filas":[{"sucursal":"Sur","ventas":140,"meta":125}]}`. |
| `cambiar_meta` | Actualiza una meta y recalcula la diferencia. |
| `leer_resumen` | Devuelve revisión, indicador de ejemplo y cifras por sucursal. |

El [manifiesto](panel-deska/panel.json) usa SDK 8, permiso `agent` y cero dominios de red. Consulta la [guía de paneles](https://deska.dev/docs/tutorial-first-panel) y el [protocolo de acciones](https://deska.dev/docs/panel-mcp).

## Ejecutar la aplicación web localmente

Con Python 3.10 o posterior, desde la raíz del repositorio y preferiblemente en un entorno virtual activo, ejecuta

```sh
python -m pip install -r requirements.txt
python -m backend.app
```

Abre [localhost en el puerto 5000](http://localhost:5000). La demo básica funciona con reglas. Para ampliar la interpretación de lenguaje libre puedes definir `GROQ_API_KEY` solo en el entorno del servidor antes de iniciarlo. Nunca publiques la clave.

**Privacidad.** El proveedor de voz del navegador puede procesar el audio. Si se configura el modelo externo, puede recibir instrucciones y contexto del documento. Usa datos ficticios en la demo pública. Render usa almacenamiento temporal para cuentas y «Mis archivos». Descarga tus copias antes de un reinicio o despliegue.

## Verificar la entrega

Con las dependencias anteriores y Node.js 22 o posterior, ejecuta

```sh
python contracts/check_examples.py
python -m unittest backend.test_tablas
node --test frontend/lectura.test.mjs frontend/voz.test.mjs scripts/panel-deska.test.mjs
python -m scripts.probar_panel
```

Las pruebas simulan el puente del SDK y abren los archivos generados para comprobar fórmulas y cifras. Para verificar la integración de escritorio, repite las acciones en Deska con el panel abierto y cerrado.
