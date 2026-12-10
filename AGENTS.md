# Instrucciones para cualquier agente (Claude, Codex, Antigravity, Muse)

<!-- NOTA-TEMPORAL-INICIO: borrar este bloque cuando Humberto lo indique -->
> **NOTA TEMPORAL (de Humberto):** todos sigan trabajando en lo suyo, cada quien en su rama y sus archivos.
> No esperen a que otro termine. Si algo los bloquea, regístrenlo en `docs/estado.md` o en un issue y sigan con lo siguiente.
> Esta nota se quita cuando ya no aplique.
<!-- NOTA-TEMPORAL-FIN -->

Proyecto: asistente de oficina por voz (Deskathon 2026). Fuente de verdad: `docs/documento-maestro.md`.

## Al empezar cada sesion y antes de cada tarea nueva

1. `scripts/contexto.sh` — ramas, PRs, commits nuevos y estado del contrato. Solo lectura.
2. Lee `docs/estado.md` (bloqueos y decisiones) y, si cambio, `contracts/contrato-v1.md`.
3. Trabaja **solo en tu rama y en tus archivos** (tabla en `docs/documento-maestro.md` §2). Nunca commits a `main`; todo por PR.
4. Si ves un problema en archivo ajeno: abre un issue `[para: <dueno>] resumen` con evidencia y propuesta. No lo edites.
5. Si tu trabajo depende del contrato, corre `python contracts/check_examples.py` antes de abrir PR. Un cambio al contrato se propone en `contracts/` y lo revisan Humberto, Codex y Claude.

## Al terminar

Reporta en el PR (o en tu mensaje al equipo) en este formato:
`estado · rama/commit · que probe y resultado · bloqueo o decision pendiente · siguiente accion y responsable`

## Reglas rapidas

- Codigo ordenado segun `docs/arquitectura.md`: rutas solo reciben y llaman; la logica va en agents/ y services/.
- Sin credenciales en el repo ni en el navegador.
- El dictado por voz es texto literal, nunca un comando.
