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

## Recorrido de integración

1. Iniciar una sesión de demostración.
2. Pedir «Compara las ventas con el presupuesto por sucursal».
3. Pedir «Cambia la meta de Centro a ciento diez». Revisar que la aplicación anuncie la desviación de 10 si el backend devuelve el resultado del ejemplo v1.
4. Pedir las exportaciones Excel y Word. Descargar con los enlaces o con «Descarga el Excel» y «Descarga el Word». Comparar las revisiones de ambos archivos y abrirlos para verificar las cifras.
5. Probar una solicitud ambigua, dar la aclaración, pedir deshacer y probar **Dictado en la celda activa** con texto que parezca una fórmula.

Si se pierde la respuesta, **Reintentar solicitud** reutiliza el mismo identificador y la misma revisión esperada para que el servidor pueda reconocer la petición original. Una respuesta válida de error conserva el detalle textual del servidor y actualiza la revisión a la que devuelva la API.
