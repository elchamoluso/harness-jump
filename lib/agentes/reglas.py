"""Reglas de seguridad compartidas entre Codex (execpolicy) y agy (cortafuegos PreToolUse).

Las reglas por defecto son genéricas y se pueden ampliar o sustituir desde `<Cerebro>/rules.json`
o mediante la variable de entorno `AGENTES_RULES_JSON`.
"""

from __future__ import annotations

import json
import os
from typing import Any, List, Optional, Tuple

Regla = Tuple[List[Any], str, str, List[str], List[str]]

# (patrón, decisión, por qué, ejemplos que casan, ejemplos que no)
REGLAS_DEFECTO: List[Regla] = [
    (
        ["gws", "gmail", "users", ["messages", "drafts"], "send"],
        "forbidden",
        "El correo siempre se queda en borrador y lo envía el usuario a mano: usa «gws gmail +send … --draft» "
        "o «gws gmail users drafts create».",
        ["gws gmail users messages send --json {}", "gws gmail users drafts send"],
        ["gws gmail users drafts create"],
    ),
    (
        ["gws", "auth", "login"],
        "forbidden",
        "El login lo hace el usuario («gcuenta login <id> gws»): avísale.",
        ["gws auth login"],
        ["gws auth status"],
    ),
    (
        ["gcloud", "auth", "login"],
        "forbidden",
        "El login lo hace el usuario («gcuenta login <id> gcloud»): avísale.",
        ["gcloud auth login"],
        ["gcloud auth list"],
    ),
    (
        ["gcloud", "init"],
        "forbidden",
        "gcloud init cambia la configuración global de la cuenta: el login lo hace el usuario.",
        ["gcloud init"],
        [],
    ),
    (
        ["clasp", "login"],
        "forbidden",
        "El login lo hace el usuario («gcuenta login <id> clasp»): avísale.",
        ["clasp login"],
        ["clasp push"],
    ),
    (
        ["git", "push"],
        "prompt",
        "git push solo con el OK del usuario (sin aprobaciones interactivas, lo lanza el usuario).",
        ["git push", "git push origin main"],
        ["git pull"],
    ),
]

REGLAS: List[Regla] = list(REGLAS_DEFECTO)


def _parse_rule(raw: Any) -> Optional[Regla]:
    if not isinstance(raw, dict):
        return None
    patron = raw.get("pattern")
    decision = raw.get("decision")
    porque = raw.get("reason")
    if not isinstance(patron, list) or not patron:
        return None
    if decision not in ("forbidden", "prompt"):
        return None
    if not isinstance(porque, str) or not porque.strip():
        return None
    si = raw.get("match") if isinstance(raw.get("match"), list) else []
    no = raw.get("not_match") if isinstance(raw.get("not_match"), list) else []
    return (patron, decision, porque, [str(x) for x in si], [str(x) for x in no])


def ruta_rules_json(cerebro: Optional[str] = None) -> Optional[str]:
    """Devuelve la ruta de rules.json si está configurada por entorno o en Cerebro."""
    env_path = os.environ.get("AGENTES_RULES_JSON")
    if env_path:
        return os.path.expanduser(env_path)
    if cerebro:
        candidate = os.path.join(cerebro, "rules.json")
        if os.path.isfile(candidate):
            return candidate
    return None


def cargar_reglas_seguro(cerebro: Optional[str] = None) -> Optional[List[Regla]]:
    """Como `cargar_reglas`, pero devuelve `None` si Drive/Cerebro o rules.json existe pero no se deja leer."""
    env_path = os.environ.get("AGENTES_RULES_JSON")
    if env_path:
        ruta = os.path.expanduser(env_path)
        try:
            os.stat(ruta)
        except FileNotFoundError:
            return list(REGLAS_DEFECTO)
        except OSError:
            return None
        return _leer_reglas_archivo(ruta)

    if not cerebro:
        return list(REGLAS_DEFECTO)
    try:
        os.stat(cerebro)
    except FileNotFoundError:
        return list(REGLAS_DEFECTO)
    except OSError:
        return None
    ruta = os.path.join(cerebro, "rules.json")
    try:
        os.stat(ruta)
    except FileNotFoundError:
        return list(REGLAS_DEFECTO)
    except OSError:
        return None
    return _leer_reglas_archivo(ruta)


def _leer_reglas_archivo(ruta: str) -> Optional[List[Regla]]:
    try:
        with open(ruta, encoding="utf-8") as fh:
            data = json.load(fh)
    except (OSError, ValueError):
        return None
    if not isinstance(data, dict):
        return list(REGLAS_DEFECTO)
    parsed = [r for item in (data.get("rules") or []) if (r := _parse_rule(item)) is not None]
    if not parsed:
        return list(REGLAS_DEFECTO)
    if data.get("extend"):
        return list(REGLAS_DEFECTO) + parsed
    return parsed


def cargar_reglas(cerebro: Optional[str] = None) -> List[Regla]:
    """Carga las reglas desde `AGENTES_RULES_JSON` o `<cerebro>/rules.json`, con fallback a `REGLAS_DEFECTO`."""
    cargadas = cargar_reglas_seguro(cerebro)
    return list(REGLAS_DEFECTO) if cargadas is None else cargadas
