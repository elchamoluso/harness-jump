"""harness-jump: el mismo contexto, la misma memoria y las mismas reglas para Claude Code, agy y Codex."""

import os

PAQUETE = os.path.dirname(os.path.realpath(__file__))


def _kit() -> str:
    """Where the kit's data is (VERSION, plantillas/, templates/, config/, bin/): the repo, when it runs from a clone
    (bin/agentes, ./install.sh), or the copy the wheel carries in agentes/_kit, when pip or pipx installed it."""
    instalado = os.path.join(PAQUETE, "_kit")
    if os.path.isfile(os.path.join(instalado, "VERSION")):
        return instalado
    return os.path.dirname(os.path.dirname(PAQUETE))


KIT = _kit()


def version():
    try:
        with open(os.path.join(KIT, "VERSION"), encoding="utf-8") as f:
            return f.read().strip()
    except OSError:
        return "?"
