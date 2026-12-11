# Subir un documento ya hecho por voz

Decisión de Humberto, 11 dic 2026 ~12:22. Una persona ciega debe poder subir
un documento ya hecho a base de pura voz, que el asistente se lo dicte bien,
y trabajar y editarlo.

## Estado actual (verificado 12:22)

No existe la subida: el frontend no tiene input de archivo y el backend no
tiene ruta de subida (rutas actuales: `/`, `/api/sessions`, `/api/commands`,
`/api/workbook`, `/api/files/<id>`; el constructor no lee archivos con
openpyxl). Hay que construirla.

## Flujo

1. La persona dice «Sube un archivo».
2. El frontend abre el diálogo nativo del sistema para elegir el archivo.
3. El backend importa el archivo y lo pone como libro activo de la sesión.
4. Narrador anuncia el documento: nombre, hojas, filas y columnas,
   encabezados.
5. La persona lo escucha por voz («Léeme la tabla», «Léeme la fila 2»,
   «Dónde estoy», «Repite»), lo edita con los comandos que ya existen
   (cambiar celdas, fórmulas, gráficas) y lo descarga editado.

## Límite honesto (seguridad del navegador)

La voz sola no puede elegir el archivo del dispositivo: el navegador exige
que la persona lo elija en el diálogo nativo. Ese diálogo sí es accesible
(lector de pantalla + teclado). Todo lo demás — leerlo, editarlo,
exportarlo — es por voz. No se promete «subir por dictado de ruta»: el
navegador no lo permite.

## Backend (dueño propuesto: Claude)

- Nueva ruta `POST /api/upload` (multipart, solo `.xlsx`, tamaño máximo;
  ya existe el manejador 413).
- openpyxl lee el `.xlsx` con `load_workbook` (fórmulas incluidas, no solo
  valores) y lo convierte en el libro activo de la sesión (mismo formato
  interno que el libro en blanco y la demo).
- Respuesta: resumen del libro {nombre, hojas, filas, columnas,
  encabezados} + narración para el Narrador.
- El archivo importado pertenece a la sesión que lo subió (mismo patrón
  de propiedad que las descargas).
- Contrato: documentar la ruta, la respuesta y los errores (tipo no
  permitido, archivo vacío, archivo dañado) en `contracts/`.

## Frontend (dueño propuesto: Muse; Codex no está)

- Input de archivo oculto (`type="file"`, solo `.xlsx`) + botón «Subir
  archivo» en la barra de herramientas.
- Comando de voz «Sube un archivo» que abre el diálogo.
- Al importar, mostrar el libro en la cuadrícula (como la demo) y narrar
  el resumen del documento.

## Alcance de hoy

- Entra: `.xlsx` (subir, dictar, editar, exportar).
- Si sobra tiempo: `.docx` solo para dictarlo (leer párrafos con
  python-docx); editar un Word por voz es otro flujo y no entra al video.
- No entra: subir por dictado de ruta, abrir archivos de Drive en vivo,
  macros (openpyxl no las ejecuta; se dice en el README).

## Video

Se suma una escena al guion (`docs/demo.md`): la persona dice «Sube un
archivo», elige su Excel, el asistente le dice qué contiene, corrige una
cifra por voz y descarga el archivo editado.

## Criterio

Una persona ciega dice «Sube un archivo», elige su Excel con el lector de
pantalla, escucha qué contiene, cambia una celda por voz y descarga el
archivo editado con la fórmula calculando.
