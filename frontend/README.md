# Frontend de Oficina por voz

Desde la raíz del repositorio, instala las dependencias y arranca el servidor local:

```sh
python -m pip install -r requirements.txt
python -m backend.app
```

Abre `http://127.0.0.1:5000`. Flask sirve la interfaz y la API desde el mismo origen. El libro y las descargas se guardan en memoria durante la demostración. Para usar el micrófono desde otro equipo, sirve la app por HTTPS.

## Sesión de demostración

Pulsa **Iniciar sesión de demostración** para crear un libro con datos ficticios mediante `POST /api/sessions`. La interfaz conserva en memoria el identificador de sesión y actualiza la revisión tras cada respuesta válida. **Empezar una nueva sesión de demostración** sustituye el libro activo por otro con los datos iniciales.

Las descargas usan la URL de mismo origen que devuelve el servidor. El navegador envía la cookie de sesión y el backend comprueba la propiedad del archivo.

El reconocimiento usa las funciones de voz del navegador en español de México. La primera activación del micrófono requiere pulsar el botón y conceder permisos. Tras narrar una respuesta, la aplicación reanuda la escucha si el micrófono sigue activado. Los controles funcionan con teclado, y se puede desactivar la narración para usar el lector de pantalla.

## Cómo elegir la voz

En **Ajustar voz** elige una voz en español y una velocidad. Pulsa **Escuchar muestra** y después **Guardar**. La muestra usa datos ficticios. Cancelar o pulsar Escape descarta los ajustes. La selección automática da preferencia a voces naturales mexicanas cuando el navegador las ofrece.

También puedes decir «voz mexicana», «voz natural», «otra voz», «voz local», «más despacio», «más rápido» o «ritmo normal». Di «repite» para volver al mensaje anterior. El navegador guarda tus preferencias en este dispositivo si permite el almacenamiento local.

La disponibilidad y la calidad dependen del navegador y del sistema operativo. Una voz en línea puede enviar el texto al proveedor de síntesis del navegador. Si falla, la aplicación intenta continuar con una voz local disponible. Para ejecutar las pruebas del lector y la voz usa `node --test frontend/lectura.test.mjs frontend/voz.test.mjs`.

## Recorrido sin ratón

1. Elige **Sí, activar la guía por voz** o usa tu lector de pantalla con la narración desactivada. Alt + M activa o pausa el micrófono. Si el navegador pide permiso, usa Tab hasta **Permitir** y pulsa Enter.
2. Di «vincula una carpeta». Pulsa Enter en el botón enfocado, selecciona la carpeta y autoriza su lectura. Si el navegador no admite carpetas, di «sube archivo» y selecciona uno o varios archivos con el teclado. Los permisos del navegador requieren este paso.
3. Di «archivos locales», «más archivos», «sube Precios» o «abre archivo dos». Comprueba el nombre y di «sí» o «cancelar». Abrir reemplaza la sesión de trabajo actual. Guarda una copia antes de cambiar de archivo.
4. Di «lee el archivo», «sigue», «anterior», «dónde estoy» o «busca leche». «Lee todo de corrido» continúa hasta el final. Escape o **Detener lectura** interrumpen el audio. El micrófono espera a que termine la voz. Puedes decir «repite», «más lento», «cambia la voz» o «ayuda».
5. En Excel prueba «lee la celda be dos», «cámbiala por treinta», «lee la fila dos» y «cambia el precio de Leche a cincuenta». La búsqueda por nombre usa los encabezados de la primera fila y las etiquetas de la columna A. Si se repiten, indica la fila. «Borra be dos» pide confirmación.
6. En Word prueba «lee el párrafo dos», «cámbialo por Reunión el lunes», «reemplaza lunes por martes en el párrafo dos», «agrega un párrafo Hasta pronto» y «lee la celda be dos de la tabla uno». Para escribir literalmente, di «dictar» y luego tu frase. Al terminar, se vuelve a comandos.
7. Di «deshacer» para restaurar el cambio anterior. «Descarga una copia» prepara la revisión actual en el formato del archivo abierto. «Mis archivos» enumera las exportaciones guardadas en la cuenta del navegador.

### Alcance y datos

La carpeta queda vinculada durante la visita. La aplicación solo enumera archivos .xlsx y .docx de esa carpeta. El archivo confirmado se envía al servidor, con un límite de 2 MB. Las exportaciones se guardan también en la cuenta del navegador. Si se configura Groq, las instrucciones que requieren el modelo pueden enviarle el contenido del libro. El navegador puede usar un servicio en línea para reconocer la voz.

La copia de Excel reconstruye las celdas y fórmulas compatibles. Puede cambiar el formato y omitir objetos o fórmulas del original. En Word se numeran los párrafos con texto del cuerpo y las tablas principales. Borrar vacía el texto. Las celdas combinadas se pueden consultar. Al sustituir un párrafo completo con varios estilos se puede conservar solo el del primer fragmento. Conserva el original.

## Tablas y gráficas por voz

Di «¿qué plantillas hay?» o pulsa **Plantillas**. Elige una por nombre o número, por ejemplo «MRO» o «la uno». Escucha los títulos antes de decir «sí» para crear la hoja vacía, «ejemplo» para practicar con datos ficticios o «cancelar». Consultar la lista no modifica el archivo.

Si ya tienes las columnas Sucursal y Ventas, di «haz la dinámica por sucursal». Cuando Ventas sea la única columna numérica disponible, el asistente te propondrá sumarla. Puedes responder «sí», «suma», «promedio» o «cuenta registros». Si hay varias columnas numéricas, indica cuál quieres usar. Para resolverlo de una vez, di «tabla dinámica por sucursal, suma ventas».

En **Comando**, di «Crea una tabla de ventas, enero ciento veinte, febrero ochenta y marzo doscientos, con total y gráfica de barras». La tabla y la gráfica se crean juntas. Si ya hay datos, se usa otra hoja. «Deshacer» revierte la solicitud completa.

Para dictar con pausas, di cada frase por separado.

1. «Dictar tabla».
2. «Columnas mes, ventas y gastos».
3. «Fila enero 230 160».
4. «Fila febrero 410 390».
5. «Fila marzo 380 200 con totales y gráfica de líneas».
6. «Fin de tabla».

Antes de terminar puedes decir «lee lo dictado», «deshacer» para quitar la última frase o «cancelar». Para separar dos campos de texto, di «coma». El dictado de tabla acepta hasta 1 980 caracteres. El modo **Dictar una frase** sigue escribiendo texto literal.

Si ya hay datos, prueba «grafica esta tabla» o «haz una gráfica de pastel de A1 a B4». El rango incluye una fila de títulos y una columna de categorías. El pastel requiere una serie sin negativos y con algún valor positivo. Si omites el tipo, se usan líneas para fechas, días o meses y barras para otras categorías. Di «lee la gráfica» para escuchar máximos, mínimos y valores. «Descarga el Excel» guarda las fórmulas y gráficas editables.

Para comprobar el flujo local ejecuta `python -m unittest backend.test_tablas` y `node --test frontend/lectura.test.mjs`.

## Recorrido de integración

1. Iniciar una sesión de demostración.
2. Pedir «Compara las ventas con el presupuesto por sucursal».
3. Pedir «Cambia la meta de Centro a ciento diez». Revisar que la aplicación anuncie la desviación de 10 si el backend devuelve el resultado del ejemplo v1.
4. Pedir las exportaciones Excel y Word. Descargar con los enlaces o con «Descarga el Excel» y «Descarga el Word». Comparar las revisiones de ambos archivos y abrirlos para verificar las cifras.
5. Probar una solicitud ambigua, dar la aclaración, pedir deshacer y probar **Dictado en la celda activa** con texto que parezca una fórmula.

Si se pierde la respuesta, **Reintentar solicitud** reutiliza el mismo identificador y la misma revisión esperada para que el servidor pueda reconocer la petición original. Una respuesta válida de error conserva el detalle textual del servidor y actualiza la revisión a la que devuelva la API.
