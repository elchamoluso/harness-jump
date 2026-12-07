"""TOML sin dependencias: leer con tomllib (Python 3.11+) y volver a escribir lo leído.

Sirve para el config.toml de Codex, que escriben a la vez Codex (la confianza en las carpetas, los hooks
confiados, el modelo…) y «agentes sincronizar» (sus claves). Se fusiona por el significado, no por el
texto: lo que no es nuestro se conserva tal cual, aunque cambie el formato y se pierdan los comentarios.
"""

from __future__ import annotations

import datetime
import json
import math
import re
from typing import Any, Dict, List, Optional

_DESNUDA = re.compile(r"^[A-Za-z0-9_-]+$")


def disponible() -> bool:
    try:
        import tomllib  # noqa: F401
    except ImportError:
        return False
    return True


def cargar(texto: str) -> Dict[str, Any]:
    import tomllib
    return tomllib.loads(texto)


def _cadena(s: str) -> str:
    # Una cadena JSON es una cadena básica de TOML válida, salvo el DEL, que TOML exige escapar.
    return json.dumps(s, ensure_ascii=False).replace("\x7f", "\\u007f")


def _clave(k: str) -> str:
    return k if _DESNUDA.match(k) else _cadena(k)


def _valor(v: Any) -> str:
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, int):
        return str(v)
    if isinstance(v, float):
        if math.isnan(v):
            return "nan"
        if math.isinf(v):
            return "inf" if v > 0 else "-inf"
        return repr(v)
    if isinstance(v, str):
        return _cadena(v)
    if isinstance(v, (datetime.datetime, datetime.date, datetime.time)):
        return v.isoformat()
    if isinstance(v, list):
        return "[" + ", ".join(_valor(x) for x in v) + "]"
    if isinstance(v, dict):
        return "{ " + ", ".join(f"{_clave(k)} = {_valor(x)}" for k, x in v.items()) + " }"
    raise TypeError(f"no sé escribir en TOML un {type(v).__name__}")


def _tabla_de_tablas(v: Any) -> bool:
    return isinstance(v, list) and bool(v) and all(isinstance(x, dict) for x in v)


def _simple(v: Any) -> bool:
    return not isinstance(v, dict) and not _tabla_de_tablas(v)


def _volcar_tabla(lineas: List[str], ruta: List[str], datos: Dict[str, Any]) -> None:
    # Primero los valores de esta tabla; después sus subtablas (si no, caerían dentro de la última).
    for k, v in datos.items():
        if _simple(v):
            lineas.append(f"{_clave(k)} = {_valor(v)}")
    for k, v in datos.items():
        sub = ruta + [k]
        if isinstance(v, dict):
            if not v or any(_simple(x) for x in v.values()):
                lineas += ["", "[" + ".".join(_clave(x) for x in sub) + "]"]
            _volcar_tabla(lineas, sub, v)
        elif _tabla_de_tablas(v):
            for item in v:
                lineas += ["", "[[" + ".".join(_clave(x) for x in sub) + "]]"]
                _volcar_tabla(lineas, sub, item)


def volcar(datos: Dict[str, Any], cabecera: Optional[List[str]] = None) -> str:
    lineas: List[str] = []
    for linea in cabecera or []:
        lineas.append(f"# {linea}".rstrip())
    if cabecera:
        lineas.append("")
    _volcar_tabla(lineas, [], datos)
    while lineas and lineas[0] == "":
        lineas.pop(0)
    return "\n".join(lineas).rstrip() + "\n"
