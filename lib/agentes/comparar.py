"""«agentes comparar <viejo.md> <nuevo.md> [más.md…]»: que al ordenar un AGENTS.md no se pierda nada (fase 8).

Parte el archivo viejo en unidades (párrafos, y cada viñeta, cada elemento numerado y cada fila de tabla por
separado) y busca cada una, tal cual, en el texto de los archivos nuevos juntos (el AGENTS.md ordenado y los
_agentes/*.md). Para comparar se normaliza la forma: las marcas de cita («>») del principio de cada línea, los
espacios y el destino de los enlaces, que cambia al bajar un texto a _agentes/ (cuenta su texto). Una unidad que no
aparece es texto perdido o reescrito: se enseña para decidir.
"""

from __future__ import annotations

import re
from typing import List, Tuple

_ITEM = re.compile(r"^\s*(?:[-*+] |\d+\. |\|)")
_VALLA = re.compile(r"^\s*```")


def _normal(texto: str) -> str:
    lineas = [re.sub(r"^\s*(?:>\s?)+", "", l) for l in texto.splitlines()]
    return re.sub(r"\s+", " ", re.sub(r"\]\([^)\s]*\)", "]()", " ".join(lineas))).strip()


def unidades(texto: str) -> List[str]:
    """Párrafos, viñetas, elementos numerados y filas de tabla; un bloque de código entero es una unidad."""
    salida: List[str] = []
    actual: List[str] = []
    en_codigo = False

    def cerrar():
        if actual:
            u = _normal("\n".join(actual))
            # Ni la fila separadora de una tabla ni los títulos cuentan: son forma, no contenido.
            if u and not re.fullmatch(r"[|:\- ]+", u) and not u.startswith("#"):
                salida.append(u)
            actual.clear()

    for linea in texto.splitlines():
        sin_cita = re.sub(r"^\s*(?:>\s?)+", "", linea)
        if _VALLA.match(sin_cita):
            if en_codigo:
                actual.append(linea)
                cerrar()
                en_codigo = False
            else:
                cerrar()
                actual.append(linea)
                en_codigo = True
            continue
        if en_codigo:
            actual.append(linea)
            continue
        if not sin_cita.strip():
            cerrar()
            continue
        if _ITEM.match(sin_cita) or sin_cita.lstrip().startswith("#"):
            cerrar()
        actual.append(linea)
        if sin_cita.lstrip().startswith("#") or sin_cita.lstrip().startswith("|"):
            cerrar()
    cerrar()
    return salida


def comparar(viejo: str, nuevos: List[str]) -> Tuple[int, List[str]]:
    """(cuántas unidades tenía el viejo, las que no aparecen tal cual en los nuevos)."""
    todo = _normal("\n\n".join(nuevos))
    us = unidades(viejo)
    return len(us), [u for u in us if u not in todo]
