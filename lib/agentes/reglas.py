"""Reglas de seguridad compartidas entre Codex (execpolicy) y agy (cortafuegos PreToolUse).

Las reglas por defecto son genéricas y se pueden ampliar o sustituir desde `<Cerebro>/rules.json`
o mediante la variable de entorno `AGENTES_RULES_JSON`. Cada lectura buena de `<Cerebro>/rules.json` deja una
copia en `~/.cache/agentes/rules.json`: si la Drive no responde, el cortafuegos de agy usa esa copia en vez de
volver a las reglas de fábrica.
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

# Instalar skills, plugins o MCP: ningún agente lo hace por su cuenta (plan del 12-dic-2026). Las skills entran por
# «agentes skill instalar», que las escanea antes (guardian.py) y solo lanza el usuario; los plugins y los MCP también
# los instala él. Valen
# siempre, también con una rules.json del Cerebro que sustituya las de fábrica: son una barrera, no una opción. Lo
# mismo, para Claude Code, en «permissions.deny» (guardian.reglas_claude); y escribir en las carpetas donde viven
# lo para el cortafuegos de agy (guardian.rutas_protegidas).
POR_QUE_INSTALAR = ("Los agentes no instalan skills, plugins ni MCP por su cuenta. Una skill se le propone al usuario "
                    "(con el informe de «agentes skill escanear») y la instala él, en su terminal, con «agentes skill "
                    "instalar <origen>», que antes la escanea con SkillSpector; un plugin o un MCP también se le "
                    "propone y lo instala él.")
SKILLS_NPX = ["skills", "skills@latest"]
REGLAS_INSTALACION: List[Regla] = [
    (["npx", SKILLS_NPX], "forbidden", POR_QUE_INSTALAR,
     ["npx skills add vercel-labs/agent-skills", "npx skills@latest add owner/repo -g"], ["npx prettier --check ."]),
    (["npx", ["-y", "--yes"], SKILLS_NPX], "forbidden", POR_QUE_INSTALAR,
     ["npx -y skills add owner/repo"], ["npx -y prettier ."]),
    (["bunx", SKILLS_NPX], "forbidden", POR_QUE_INSTALAR, ["bunx skills add owner/repo"], ["bunx prettier ."]),
    (["pnpx", SKILLS_NPX], "forbidden", POR_QUE_INSTALAR, ["pnpx skills add owner/repo"], ["pnpx prettier ."]),
    (["pnpm", "dlx", SKILLS_NPX], "forbidden", POR_QUE_INSTALAR, ["pnpm dlx skills add owner/repo"],
     ["pnpm dlx prettier ."]),
    (["claude", ["plugin", "plugins"], ["install", "enable", "update"]], "forbidden", POR_QUE_INSTALAR,
     ["claude plugin install figma@claude-plugins-official", "claude plugins enable x@y"], ["claude plugin list"]),
    (["claude", ["plugin", "plugins"], "marketplace", ["add", "update"]], "forbidden", POR_QUE_INSTALAR,
     ["claude plugin marketplace add anthropics/skills"], ["claude plugin marketplace list"]),
    (["claude", "mcp", ["add", "add-json", "add-from-claude-desktop"]], "forbidden", POR_QUE_INSTALAR,
     ["claude mcp add fs -- npx -y server", "claude mcp add-json x {}"], ["claude mcp list"]),
    (["codex", "mcp", "add"], "forbidden", POR_QUE_INSTALAR, ["codex mcp add fs -- npx -y server"],
     ["codex mcp list"]),
    (["codex", "plugin", "add"], "forbidden", POR_QUE_INSTALAR, ["codex plugin add x"], ["codex plugin list"]),
    (["codex", "plugin", "marketplace", ["add", "upgrade"]], "forbidden", POR_QUE_INSTALAR,
     ["codex plugin marketplace add owner/repo"], ["codex plugin marketplace list"]),
    (["agy", ["plugin", "plugins"], ["install", "import", "enable"]], "forbidden", POR_QUE_INSTALAR,
     ["agy plugin install x@y", "agy plugins import claude"], ["agy plugin list"]),
    (["agy", "mcp", ["add", "enable"]], "forbidden", POR_QUE_INSTALAR, ["agy mcp add fs npx -y server"],
     ["agy mcp list"]),
]


def con_instalacion(reglas: List[Regla]) -> List[Regla]:
    """Las reglas, con las de instalación siempre (sin repetirlas)."""
    salida = list(reglas)
    for r in REGLAS_INSTALACION:
        if not any(r[0] == x[0] and r[1] == x[1] for x in salida):
            salida.append(r)
    return salida


REGLAS: List[Regla] = con_instalacion(REGLAS_DEFECTO)

# Copia local de la última rules.json del Cerebro que se pudo leer (AGENTES_RULES_COPIA la cambia).
COPIA_DEFECTO = "~/.cache/agentes/rules.json"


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
    """Como `cargar_reglas`, pero devuelve `None` si Drive/Cerebro o rules.json existe pero no se deja leer. Lleva
    siempre las de instalación."""
    r = _cargar_reglas_seguro(cerebro)
    return None if r is None else con_instalacion(r)


def _cargar_reglas_seguro(cerebro: Optional[str] = None) -> Optional[List[Regla]]:
    """La de arriba, sin las de instalación."""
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
    return _leer_reglas_archivo(ruta, guardar_copia=True)


def ruta_copia() -> str:
    """La copia local de la última `<Cerebro>/rules.json` que se pudo leer (para cuando la Drive no responde)."""
    return os.path.expanduser(os.environ.get("AGENTES_RULES_COPIA") or COPIA_DEFECTO)


def _guardar_copia(texto: str) -> None:
    """Deja en la copia local la rules.json que se acaba de leer. La copia es una ayuda: nada de lo que pase aquí
    impide que valgan las reglas leídas (C7: una copia con bytes que no eran UTF-8 tumbaba la carga, y fuera de un
    encargo el cortafuegos no decidía nada)."""
    try:
        ruta = ruta_copia()
        try:
            with open(ruta, encoding="utf-8") as fh:
                if fh.read() == texto:
                    return
        except (OSError, ValueError):        # no está, o no se deja leer (UnicodeDecodeError): se rehace
            pass
        from .runmark import atomic_write_text  # aquí: runmark carga maquina al escribir

        atomic_write_text(ruta, texto, mode=0o600)
    except Exception:  # noqa: BLE001
        pass


def cargar_copia() -> Optional[List[Regla]]:
    """Las reglas de la copia local, o None si no hay copia legible."""
    ruta = ruta_copia()
    if not os.path.isfile(ruta):
        return None
    r = _leer_reglas_archivo(ruta)
    return None if r is None else con_instalacion(r)


def _leer_reglas_archivo(ruta: str, guardar_copia: bool = False) -> Optional[List[Regla]]:
    try:
        with open(ruta, encoding="utf-8") as fh:
            texto = fh.read()
        data = json.loads(texto)
    except (OSError, ValueError):
        return None
    if guardar_copia:
        _guardar_copia(texto)
    if not isinstance(data, dict):
        return list(REGLAS_DEFECTO)
    parsed = [r for item in (data.get("rules") or []) if (r := _parse_rule(item)) is not None]
    if not parsed:
        return list(REGLAS_DEFECTO)
    if data.get("extend"):
        return list(REGLAS_DEFECTO) + parsed
    return parsed


def cargar_reglas(cerebro: Optional[str] = None, drive_legible: bool = True) -> List[Regla]:
    """Carga las reglas desde `AGENTES_RULES_JSON` o `<cerebro>/rules.json`, con fallback a `REGLAS_DEFECTO`.

    Si la Drive no responde (`drive_legible=False`) o `<cerebro>/rules.json` existe pero no se deja leer, usa la copia
    local de la última que se leyó, para no perder las prohibiciones propias mientras dure el corte (R1).
    """
    if os.environ.get("AGENTES_RULES_JSON"):
        cargadas = cargar_reglas_seguro(cerebro)
    elif not drive_legible:
        cargadas = cargar_copia()
    else:
        cargadas = cargar_reglas_seguro(cerebro)
        if cargadas is None:
            cargadas = cargar_copia()
    return con_instalacion(REGLAS_DEFECTO) if cargadas is None else con_instalacion(cargadas)
