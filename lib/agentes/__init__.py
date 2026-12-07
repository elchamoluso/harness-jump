"""agentes-global: el mismo contexto, la misma memoria y las mismas reglas para Claude Code, agy y Codex."""

import os

KIT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.realpath(__file__))))


def version():
    try:
        with open(os.path.join(KIT, "VERSION"), encoding="utf-8") as f:
            return f.read().strip()
    except OSError:
        return "?"
