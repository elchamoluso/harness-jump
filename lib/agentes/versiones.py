"""Con qué versión de cada CLI se ha probado el kit, y qué versión hay instalada.

El kit escribe en la configuración de cada CLI y depende de detalles que cambian de una versión a otra (la
carpeta de skills de Codex ya se movió una vez). «agentes doctor» avisa cuando la versión instalada no es de
las probadas: no es un fallo, pero es lo primero que hay que mirar si algo no va.
"""

from __future__ import annotations

import re
import subprocess
from typing import Dict, Optional

# major.minor con los que se probó el kit (2026-12-12, en Linux): Claude Code 2.1.346, Codex 0.163.0, agy 1.5.27.
PROBADAS: Dict[str, str] = {"claude": "2.1", "codex": "0.163", "agy": "1.5"}
NOMBRES: Dict[str, str] = {"claude": "Claude Code", "codex": "Codex", "agy": "agy"}

_NUMERO = re.compile(r"\d+\.\d+(?:\.\d+)?")


def de_texto(salida: Optional[str]) -> Optional[str]:
    """La primera versión «1.2» o «1.2.3» que aparezca en la salida de «--version»."""
    m = _NUMERO.search(salida or "")
    return m.group(0) if m else None


def preguntar(binario: str, timeout: float = 5) -> Optional[str]:
    """Ejecuta «<binario> --version» (sin entrada, con tiempo máximo) y saca la versión. None si no se sabe."""
    try:
        r = subprocess.run([binario, "--version"], capture_output=True, text=True, timeout=timeout,
                           stdin=subprocess.DEVNULL)
    except (OSError, subprocess.SubprocessError, ValueError):
        return None
    if r.returncode != 0:            # un error de Node o de Python también lleva números («v20.11.0», «python3.13»)
        return None
    return de_texto(r.stdout) or de_texto(r.stderr)


def probada(agente: str, version: Optional[str]) -> Optional[bool]:
    """¿Coincide el major.minor con el probado? None si no se sabe la versión o no hay una probada."""
    esperada = PROBADAS.get(agente)
    numero = de_texto(version)
    if not esperada or not numero:
        return None
    return ".".join(numero.split(".")[:2]) == esperada


def aviso(agente: str, version: Optional[str]) -> Optional[str]:
    """El texto del aviso si la versión no es de las probadas; None si lo es o no se sabe."""
    if probada(agente, version) is not False:
        return None
    return f"{NOMBRES.get(agente, agente)} {version}: el kit se probó con {PROBADAS[agente]}.x"
