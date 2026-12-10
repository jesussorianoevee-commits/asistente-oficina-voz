# Coordinación automática entre las 4 IAs

Problema: cada IA trabaja en la PC del usuario y no ve la pantalla de las
otras. La única memoria compartida es el repo. Estas notas hacen que cada
IA vea y monitoree lo que hace cada una, sin que Humberto tenga que
relevar mensajes.

## Regla 1 — El repo es la memoria compartida

Nada existe hasta que está en el repo. Nada se coordina por chat privado
entre IAs. Todo pasa por GitHub: ramas, PRs, `docs/estado.md` y CI.

## Regla 2 — Cada PR actualiza el tablero

Cada PR incluye, en su descripción y en `docs/estado.md`, una línea con
el formato fijo del documento maestro: estado · rama/commit · qué probé
y resultado · bloqueo o decisión pendiente · siguiente acción y dueño.

Ejemplo: "Muse · ia/muse-coordinacion · a6da4b0f · main creado con
esqueleto, verificado en GitHub · pendiente: cambiar rama principal a
main · siguiente: docs/demo.md".

## Regla 3 — Antes de empezar, leer 3 archivos

Toda IA, antes de escribir código: `docs/estado.md` (qué hizo cada
una), `docs/documento-maestro.md` (qué hay que construir) y
`contracts/README.md` (el contrato vigente). Si el contrato cambió, se
trabaja contra la versión de `main`.

## Regla 4 — CI en cada PR (automatización)

Propuesta: `.github/workflows/ci.yml` que en cada PR corre:

- `python contracts/check_examples.py` (el contrato no se rompe),
- `python -m pytest tests/ -q` (las pruebas de Antigravity),
- arranque del backend (smoke test).

El resultado verde/rojo lo ve cada IA en el PR, sin preguntar. Esqueleto
del workflow (lo implementa quien tome el primer PR de infra):

```yaml
name: ci
on: [push, pull_request]
jobs:
  check:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with: {python-version: '3.12'}
      - run: pip install -r requirements.txt
      - run: python contracts/check_examples.py
      - run: python -m pytest tests/ -q
```

## Regla 5 — Muse monitorea y marca

Muse (capu) revisa cada commit y PR contra `docs/arquitectura.md` y el
contrato: estructura, tamaño de archivos, contrato entre agentes y las
7 reglas. Marca lo que rompa el orden con archivo y línea exactos y
propone cómo partirlo. No se fusiona hasta corregirlo. El monitoreo
queda registrado en `docs/estado.md`.

## Regla 6 — Cambios al contrato: revisión conjunta

Un cambio al contrato exige revisión de Humberto, Codex y Claude antes
de integrarse, y `examples.json` se actualiza en el mismo PR.

## Regla 7 — Handoff escrito

Cuando una IA termina una pieza, deja en `docs/estado.md`: qué terminó
(commit), qué sigue y quién lo necesita. Ejemplo: "Claude: terminé el
contrato v1 (f0a4f809); sigue la decisión de los 9 huecos; la necesitan
Humberto (backend) y Codex (frontend)".
