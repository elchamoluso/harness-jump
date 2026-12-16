"""Lo que hace falta saber de Claude Code: si está instalado, cómo llama a la carpeta de cada proyecto, dónde está
su memoria, qué MCP tiene registrados por carpeta y en qué modo lee los AGENTS.md.

- Carpeta de proyecto: ~/.claude/projects/<ruta con todo lo que no es letra o número cambiado por «-»>.
  Comprobado con las 43 que hay en esta máquina (tests/test_nombres_claude.py).
- La memoria cuelga de la raíz del repo git si la carpeta está en uno; si no, de la carpeta de lanzamiento.
- Modo de AGENTS.md (v2.1.277+): por defecto «claude-md-or-agents-md», que solo lee AGENTS.md si no hay
  ningún CLAUDE.md en la carpeta ni en las de arriba. Se cambia con
  pluginConfigs."cc-plugin-agents-md@builtin".options.instructionFiles en los ajustes de usuario.
"""

from __future__ import annotations

import glob
import os
import shutil
from typing import Dict, List, Optional

from .proyectos import raiz_git
from .util import leer_json, no_es_nota

PLUGIN_AGENTS_MD = "cc-plugin-agents-md@builtin"
MODO_DEFECTO = "claude-md-or-agents-md"


# Donde dejan a Claude Code sus instaladores, por si el PATH no lo tiene (el temporizador corre con uno corto): el
# nativo, el «local» de antes y npm (con su prefijo en ~/.npm-global, o con nvm, Volta o Bun).
CARPETAS_BINARIO = ("~/.local/bin", "~/.claude/local", "~/.npm-global/bin", "~/.nvm/versions/node/*/bin",
                    "~/.volta/bin", "~/.bun/bin")


def binario() -> Optional[str]:
    """La ruta de Claude Code: el del PATH o, si no, el de donde lo dejan sus instaladores. None si no está, y
    entonces no recibe nada del kit, como agy y Codex."""
    en_el_path = shutil.which("claude")
    if en_el_path:
        return en_el_path
    for patron in CARPETAS_BINARIO:
        for carpeta in sorted(glob.glob(os.path.expanduser(patron))):
            b = os.path.join(carpeta, "claude")
            if os.path.isfile(b) and os.access(b, os.X_OK):
                return b
    return None


def dir_claude() -> str:
    return os.environ.get("AGENTES_CLAUDE_DIR") or os.path.expanduser("~/.claude")


def ruta_claude_json() -> str:
    return os.environ.get("AGENTES_CLAUDE_JSON") or os.path.expanduser("~/.claude.json")


def nombre_proyecto(ruta: str) -> str:
    """El nombre que da Claude Code a la carpeta de un proyecto en ~/.claude/projects.

    Cada carácter que no sea [A-Za-z0-9] pasa a «-». Claude trabaja con cadenas UTF-16, así que un
    carácter fuera del plano básico (un emoji) cuenta como dos.
    """
    salida = []
    for c in ruta:
        if ("a" <= c <= "z") or ("A" <= c <= "Z") or ("0" <= c <= "9"):
            salida.append(c)
        else:
            salida.append("--" if ord(c) > 0xFFFF else "-")
    return "".join(salida)


def clave_memoria(ruta: str) -> str:
    """La carpeta de la que cuelga la memoria de una sesión abierta en «ruta»."""
    return raiz_git(ruta) or ruta


def dir_memoria(ruta: str) -> str:
    return os.path.join(dir_claude(), "projects", nombre_proyecto(clave_memoria(ruta)), "memory")


def estado_memoria(ruta: str) -> Dict[str, object]:
    """Cómo está la memoria de Claude para una sesión en «ruta»: carpeta real, symlink o nada."""
    d = dir_memoria(ruta)
    info: Dict[str, object] = {"ruta": d, "existe": os.path.exists(d), "symlink": os.path.islink(d)}
    if info["symlink"]:
        info["destino"] = os.path.realpath(d)
        info["roto"] = not os.path.exists(d)
    if info["existe"] and os.path.isdir(d):
        try:
            info["notas"] = sum(1 for e in os.listdir(d) if e.endswith(".md") and not no_es_nota(e))
        except OSError:
            info["notas"] = None
    return info


def sesiones() -> set:
    """Nombres de las carpetas de proyecto que hay en ~/.claude/projects (una por carpeta con sesiones)."""
    try:
        return set(os.listdir(os.path.join(dir_claude(), "projects")))
    except OSError:
        return set()


def proyectos_json() -> Dict[str, dict]:
    datos = leer_json(ruta_claude_json(), {}) or {}
    return datos.get("projects", {}) or {}


def mcp_locales(ruta: str, proyectos: Optional[Dict[str, dict]] = None) -> List[str]:
    """Servidores MCP registrados en ámbito local para esa carpeta exacta («claude mcp add --scope local»)."""
    proyectos = proyectos_json() if proyectos is None else proyectos
    return sorted(((proyectos.get(ruta) or {}).get("mcpServers") or {}).keys())


def ajustes_usuario() -> dict:
    return leer_json(os.path.join(dir_claude(), "settings.json"), {}) or {}


def modo_agents_md(ajustes: Optional[dict] = None) -> str:
    ajustes = ajustes_usuario() if ajustes is None else ajustes
    opciones = (((ajustes.get("pluginConfigs") or {}).get(PLUGIN_AGENTS_MD) or {}).get("options") or {})
    return opciones.get("instructionFiles") or MODO_DEFECTO


def hooks(ajustes: Optional[dict] = None) -> Dict[str, List[str]]:
    """Evento → comandos de los hooks de usuario (para doctor y contexto)."""
    ajustes = ajustes_usuario() if ajustes is None else ajustes
    salida: Dict[str, List[str]] = {}
    for evento, grupos in (ajustes.get("hooks") or {}).items():
        for g in grupos or []:
            for h in g.get("hooks", []) or []:
                if h.get("command"):
                    salida.setdefault(evento, []).append(h["command"])
    return salida
