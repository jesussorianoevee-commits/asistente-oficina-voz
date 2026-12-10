# Frontend de Oficina por voz

Sirve esta carpeta desde el mismo origen que `POST /api/commands`. Usa HTTPS o localhost. La interfaz no requiere dependencias ni compilación.

## Conexión para la primera integración

El contrato v1 requiere una sesión iniciada previamente y deja abierta la ruta de arranque. Introduce un identificador emitido por el backend y la revisión de ese libro en **Sesión de trabajo**. La interfaz conserva ambos en memoria y actualiza la revisión tras cada respuesta válida.

Las descargas usan la URL de mismo origen que devuelve el servidor. Si la autorización usa una cookie, el navegador la adjunta en la descarga. Si usa una URL firmada, el servidor emite el enlace autorizado. El backend comprueba la propiedad del archivo.

El reconocimiento usa las funciones de voz del navegador en español de México. La primera activación del micrófono requiere pulsar el botón y conceder permisos. Tras narrar una respuesta, la aplicación reanuda la escucha si el micrófono sigue activado. Los controles funcionan con teclado, y se puede desactivar la narración para usar el lector de pantalla.

## Recorrido de integración

1. Conectar una sesión nueva con los datos ficticios de ventas y presupuesto.
2. Pedir «Compara las ventas con el presupuesto por sucursal».
3. Pedir «Cambia la meta de Centro a ciento diez». Revisar que la aplicación anuncie la desviación de 10 si el backend devuelve el resultado del ejemplo v1.
4. Pedir las exportaciones Excel y Word. Descargar con los enlaces o con «Descarga el Excel» y «Descarga el Word». Comparar las revisiones de ambos archivos y abrirlos para verificar las cifras.
5. Probar una solicitud ambigua, dar la aclaración, pedir deshacer y probar **Dictado en la celda activa** con texto que parezca una fórmula.

Si se pierde la respuesta, **Reintentar solicitud** reutiliza el mismo identificador y la misma revisión esperada para que el servidor pueda reconocer la petición original. Una respuesta válida de error conserva el detalle textual del servidor y actualiza la revisión a la que devuelva la API.
