# Arquitectura — orden del código (regla del proyecto)

Regla del usuario: el código debe tener orden. Nada de código espagueti.
capu revisa cada cambio en el repo y marca lo que rompa esta estructura
antes de fusionar.

Estructura acordada en el documento maestro del equipo
(`docs/documento-maestro.md`). Si el repositorio ya tiene otra estructura,
Muse registra el mapeo antes de repartir cambios.

## Estructura de carpetas

```
asistente-oficina-voz/
  README.md
  requirements.txt
  backend/
    app.py                # solo arranca la app, nada de lógica
    config.py             # configuración y variables de entorno
    routes.py             # solo rutas HTTP: reciben, llaman a un servicio, devuelven
    agents/
      escucha.py          # voz a texto + entender qué documento y qué datos
      arquitecto.py       # planea columnas, fórmulas y formato
      constructor.py      # escribe .xlsx / .docx / .pptx
      narrador.py         # explica por voz qué se generó y lee los totales
    services/
      memoria.py          # guardar, indexar y buscar archivos creados
      templates.py        # plantillas gratuitas y predeterminadas
      archivos.py         # guardar y descargar archivos generados
    llm/
      cliente.py          # un solo cliente LLM configurable
    utils/
      voz.py              # helpers de voz (nada de lógica de negocio)
  frontend/
    index.html            # una sola página: botón grande de micrófono
    css/
    js/
  contracts/
    contrato-v1.md        # especificación del JSON (dueño: Claude)
    ejemplos-v1.json      # ejemplos del recorrido completo
  tests/
    test_escucha.py
    test_arquitecto.py
    test_constructor.py
    test_narrador.py
    test_memoria.py
  docs/
    arquitectura.md       # este archivo
    documento-maestro.md  # documento maestro del equipo
    demo.md               # guion de la demo (dueño: Muse)
    estado.md             # estado y bloqueos (dueño: Muse)
    seguridad.md          # revisión defensiva (dueño: Antigravity)
```

## Ramas y propiedad (documento maestro)

| Integrante | Rama | Archivos |
|---|---|---|
| Humberto | `humano/humberto-backend` | `backend/**`, `requirements.txt` |
| Codex | `ia/codex-frontend` | `frontend/**` |
| Claude | `ia/claude-contrato` | `contracts/**` |
| Antigravity | `ia/antigravity-seguridad` | `tests/**`, `docs/seguridad.md` |
| Muse | `ia/muse-coordinacion` | `README.md`, `docs/demo.md`, `docs/estado.md` |

Cada uno trabaja en su rama y abre un PR a `main`, sin commits directos
a `main`. Si un hallazgo requiere editar archivos ajenos, se entrega al
dueño con evidencia y una propuesta de cambio. Un cambio al contrato
requiere revisión conjunta de Humberto, Codex y Claude antes de
integrarse.

## Reglas (las revisa capu en cada PR o commit)

1. **Un agente, un módulo, una responsabilidad.** Escucha no escribe
   archivos; Constructor no entiende voz; Narrador no planea hojas.
2. **Las rutas no tienen lógica de negocio.** `routes.py` solo recibe la
   petición, llama a un servicio y devuelve la respuesta.
3. **Nada de archivos gigantes.** Si un archivo pasa de ~300 líneas, se
   parte en módulos más chicos.
4. **El contrato JSON es fijo (v1, en `contracts/`).** Campos y claves
   según la especificación; nada de pasar texto libre entre agentes.
   Cambiar el contrato exige revisión conjunta antes de integrarse.
5. **Sin copiar y pegar lógica entre módulos.** Lo común va a `utils/` o
   a `services/`, una sola vez.
6. **Sin código de otros proyectos.** Nada de copiar de Industrialpedia
   ni de MECAPRO; solo conocimiento y patrones. El código empieza en el
   Deskathon (regla del evento).
7. **Cada cambio con su prueba.** Un escenario de `tests/` por cada flujo
   nuevo o cambiado.

## Cómo se monitorea

- Claude, Codex y Antigravity trabajan en la PC del usuario y suben su
  trabajo al repo. capu revisa los commits y PRs en GitHub: estructura,
  tamaño de archivos, contrato entre agentes y las 7 reglas de arriba.
- Si algo rompe el orden, capu lo marca en el PR con el archivo y la
  línea exactos, y propone cómo partirlo. No se fusiona hasta
  corregirlo.
