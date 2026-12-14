"""«agentes actualizar»: pone al día harness-jump en esta máquina con un solo comando.

Trae lo nuevo de GitHub al clon del que sale «agentes» (solo con un avance rápido, y solo si el clon está limpio y en
main: si no, se para sin tocar nada), dice qué cambia y pasa el bootstrap.sh NUEVO de ese clon. bootstrap.sh vuelve a
instalar install.sh y los módulos que la máquina ya tiene (~/.config/agentes/modulos), enseña lo que cambiaría en las
reglas de los agentes, las escribe si se le dice que sí (o con --si) y acaba con «agentes doctor». Si no hay nada nuevo
y la última instalación terminó (el commit de ~/.config/agentes/instalado), no hace nada más. Instalado con pip o pipx
no hay clon: lo dice, con la orden de pipx.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from typing import List, Optional

from . import KIT, version
from .maquina import ruta_conf

RAMA = "main"
CAMBIOS_A_LA_VISTA = 20


def _git(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", KIT, *args], capture_output=True, text=True, stdin=subprocess.DEVNULL)


def _salida(*args: str) -> Optional[str]:
    r = _git(*args)
    return r.stdout.strip() if r.returncode == 0 else None


def _fallo(texto: str) -> int:
    print(f"✗ {texto}", file=sys.stderr)
    return 1


def _junto_a_la_conf(nombre: str) -> str:
    return os.path.join(os.path.dirname(ruta_conf()), nombre)


def _instalado() -> Optional[str]:
    """El commit que bootstrap.sh apuntó al terminar su última instalación entera."""
    try:
        with open(_junto_a_la_conf("instalado"), encoding="utf-8") as fh:
            return fh.read().strip() or None
    except OSError:
        return None


def _version_en(commit: str) -> str:
    return _salida("show", f"{commit}:VERSION") or "?"


def _bootstrap(extra: List[str], modulos: Optional[str]) -> int:
    orden = ["bash", os.path.join(KIT, "bootstrap.sh"), "--dir", KIT, *extra]
    if modulos:
        orden += ["--modulos", modulos]
    sys.stdout.flush()
    # Con la terminal de quien lo llama: bootstrap.sh pregunta antes de escribir las reglas de los agentes.
    return subprocess.call(orden, env=dict(os.environ, AGENTES_DESDE_ACTUALIZAR="1"))


def actualizar(ensayo: bool = False, si: bool = False, modulos: Optional[str] = None) -> int:
    if not os.path.exists(os.path.join(KIT, ".git")) or not os.path.isfile(os.path.join(KIT, "bootstrap.sh")):
        return _fallo("este harness-jump no está en un clon de git (se instaló con pip o pipx): ponlo al día con "
                      "«pipx upgrade harness-jump»")
    if shutil.which("git") is None:
        return _fallo("falta git")
    rama = _salida("symbolic-ref", "--short", "-q", "HEAD")
    if rama != RAMA:
        return _fallo(f"{KIT} está en «{rama or 'un commit suelto'}», no en «{RAMA}»: no lo toco (vuelve a {RAMA} y "
                      "repite)")
    if _salida("--no-optional-locks", "status", "--porcelain", "--untracked-files=no"):
        return _fallo(f"{KIT} tiene cambios sin guardar: no lo toco (guárdalos o descártalos, y repite)")
    antes = _salida("rev-parse", "HEAD")
    if not antes:
        return _fallo(f"no puedo leer el commit de {KIT}")

    if ensayo:  # sin traer nada: bootstrap.sh --ensayo dice lo que haría, también con el clon
        remoto = (_salida("ls-remote", "origin", f"refs/heads/{RAMA}") or "").split("\t")[0]
        if not remoto:
            return _fallo(f"no puedo leer la rama «{RAMA}» de origin")
        if remoto == antes and not modulos and _instalado() == antes:
            print(f"→ harness-jump {version()} ({antes[:7]}) ya está al día: no haría nada")
            return 0
        return _bootstrap(["--ensayo"], modulos)

    r = _git("fetch", "--quiet", "origin", f"refs/heads/{RAMA}")
    if r.returncode:
        return _fallo(f"no puedo traer «{RAMA}» de origin: {r.stderr.strip()}")
    nuevo = _salida("rev-parse", "FETCH_HEAD")
    if not nuevo:
        return _fallo(f"no puedo leer lo que traje de origin/{RAMA}")
    if nuevo != antes:
        if _git("merge-base", "--is-ancestor", antes, nuevo).returncode != 0:
            return _fallo(f"{KIT} y GitHub se han separado ({antes[:7]} no está en la historia de {nuevo[:7]}): no lo "
                          "toco. Si en el clon no hay nada tuyo, apártalo y vuelve a instalar con el comando del README; "
                          "si lo hay, guárdalo antes.")
        r = _git("merge", "--quiet", "--ff-only", nuevo)
        if r.returncode:
            return _fallo(f"no puedo avanzar {KIT} hasta {nuevo[:7]} (¿estorba un archivo sin seguimiento?): "
                          f"{r.stderr.strip()}")
        print(f"→ harness-jump {_version_en(antes)} → {_version_en(nuevo)} ({antes[:7]} → {nuevo[:7]})")
        r = _git("log", "--no-merges", "--format=%s", f"{antes}..{nuevo}")
        cambios = [c for c in r.stdout.splitlines() if c.strip()] if r.returncode == 0 else []
        for c in cambios[:CAMBIOS_A_LA_VISTA]:
            print(f"  - {c}")
        if len(cambios) > CAMBIOS_A_LA_VISTA:
            print(f"  … y {len(cambios) - CAMBIOS_A_LA_VISTA} más: git -C {KIT} log {antes[:7]}..{nuevo[:7]}")
    elif modulos:
        print(f"→ harness-jump {version()} ({antes[:7]}) ya está al día: instalo los módulos que pides")
    elif _instalado() == antes:
        print(f"→ harness-jump {version()} ({antes[:7]}) ya está al día: no hay nada que hacer")
        return 0
    else:
        print(f"→ el clon ya está al día ({antes[:7]}), pero su instalación no consta como terminada: la repito")
    if not modulos and not os.path.exists(_junto_a_la_conf("modulos")):
        print("  (no tengo apuntado ningún módulo de esta máquina: si instalaste alguno, dímelo una vez con "
              "«agentes actualizar --modulos a,b» y lo recordaré)")
    return _bootstrap(["--si"] if si else [], modulos)
