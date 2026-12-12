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

## Recorrido de integración

1. Iniciar una sesión de demostración.
2. Pedir «Compara las ventas con el presupuesto por sucursal».
3. Pedir «Cambia la meta de Centro a ciento diez». Revisar que la aplicación anuncie la desviación de 10 si el backend devuelve el resultado del ejemplo v1.
4. Pedir las exportaciones Excel y Word. Descargar con los enlaces o con «Descarga el Excel» y «Descarga el Word». Comparar las revisiones de ambos archivos y abrirlos para verificar las cifras.
5. Probar una solicitud ambigua, dar la aclaración, pedir deshacer y probar **Dictado en la celda activa** con texto que parezca una fórmula.

Si se pierde la respuesta, **Reintentar solicitud** reutiliza el mismo identificador y la misma revisión esperada para que el servidor pueda reconocer la petición original. Una respuesta válida de error conserva el detalle textual del servidor y actualiza la revisión a la que devuelva la API.
