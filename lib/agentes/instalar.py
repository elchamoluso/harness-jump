"""Los hooks y las skills de cada agente, en su configuración (lo llama «agentes sincronizar»).

- Claude: el hook SessionStart «agentes hook claude» en ~/.claude/settings.json, sin tocar los demás.
- agy: ~/.gemini/config/hooks.json (hook con nombre «harness-jump») y ~/.gemini/config/skills.json, que
  apunta a una carpeta curada (DIR_SKILLS_AGY) con un enlace por skill global: su cupo de skills es fijo y no
  caben todas. Las skills de cada proyecto no van aquí: se las da el hook de inicio, para que no salgan en
  otros proyectos.
- Codex: lo suyo está en codex.py (config.toml, hooks.json, reglas, skills y shim), si está instalado.
- El temporizador agentes-mantener: systemd de usuario en Linux, launchd en la Mac.

Ningún agente es obligatorio, tampoco Claude Code: cada uno recibe algo solo si se permite en la máquina («agentes|…»
en maquina.conf) y además está instalado (aqui). Uno que se permite y no está no recibe nada, y la próxima
sincronización lo monta cuando aparezca. Nada va dentro de la Drive: si ~/.claude/settings.json es
un symlink a la Drive (la Mac lo enlaza al cerebro de la My Drive), no se toca. Donde agy va solo en encargos de Claude
(«solo_encargos|agy»), de agy solo se ponen los hooks. figma-puente, solo si el catálogo le da Figma a Codex o a
Claude, que son a quienes se lo pasa (figma_por_puente).

Todo idempotente. Se escribe solo lo que cambia, de forma atómica, y la primera vez que se pisa un
archivo hecho a mano queda una copia «.antes-agentes» al lado.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from typing import Callable, Dict, List, Optional, Tuple

from . import KIT, claude
from .runmark import atomic_write_text
from .util import leer_texto, listar

ORDEN = {"claude": "~/.local/bin/agentes hook claude", "agy": "~/.local/bin/agentes hook agy",
         "codex": "~/.local/bin/agentes hook codex"}
NOMBRE_HOOK_AGY = "harness-jump"
NOMBRES_HOOK_AGY_ANTES = ("agentes-global",)    # el del núcleo antes del cambio de nombre: sale al sincronizar
ORDEN_CORTAFUEGOS = "~/.local/bin/agentes cortafuegos agy"


def dir_gemini() -> str:
    return os.environ.get("AGENTES_GEMINI_DIR") or os.path.expanduser("~/.gemini")


def agy_instalado() -> bool:
    """¿Está agy en esta máquina? Su programa en el PATH, o la carpeta que crea agy al usarse (~/.gemini/antigravity-cli).

    No basta con que exista ~/.gemini: la crea también «agentes sincronizar» al escribir las reglas de agy
    (~/.gemini/AGENTS.md), y es la de Gemini CLI. Con ese criterio, una máquina sin agy necesitaba dos pasadas de
    sincronizar, y la segunda le ponía los hooks, las skills, los MCP y figma-puente de un agy que no tenía (C34)."""
    return shutil.which("agy") is not None or os.path.isdir(os.path.join(dir_gemini(), "antigravity-cli"))


def instalado(agente: str) -> bool:
    """¿Está ese agente en esta máquina? Claude Code, si claude.binario() lo encuentra; agy, por agy_instalado();
    Codex, si el kit encuentra el de verdad (codex.real, sin contar su shim). Ninguno es obligatorio: el doctor solo da
    un fallo si no hay ninguno."""
    if agente == "agy":
        return agy_instalado()
    if agente == "codex":
        from . import codex
        return codex.real() is not None
    return claude.binario() is not None


def aqui(agente: str, maquina) -> bool:
    """Se permite en esta máquina («agentes|…») y está instalado: solo entonces recibe algo del kit (sus reglas, sus
    hooks, sus skills, sus MCP). Lo deciden igual sincronizar, el doctor y el reparto de skills."""
    return maquina.permite(agente) and instalado(agente)


def agy_aqui(maquina) -> bool:
    return aqui("agy", maquina)


def skills_a_agy(maquina) -> bool:
    """¿Se le reparten skills a agy? No donde solo trabaja en encargos de Claude («solo_encargos|agy»)."""
    return agy_aqui(maquina) and not maquina.solo_en_encargos("agy")


def _leer_json(ruta: str):
    try:
        with open(ruta, encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return None


def _escribir_json(ruta: str, datos) -> None:
    real = os.path.realpath(ruta)
    os.makedirs(os.path.dirname(real), exist_ok=True)
    if os.path.exists(real) and not os.path.exists(real + ".antes-agentes"):
        shutil.copy2(real, real + ".antes-agentes")
    fd, tmp = tempfile.mkstemp(prefix=".agentes-", dir=os.path.dirname(real))
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        json.dump(datos, fh, indent=2, ensure_ascii=False)
        fh.write("\n")
    if os.path.exists(real):
        shutil.copymode(real, tmp)
    os.replace(tmp, real)


Cambio = Tuple[str, str, Callable[[], None]]   # (qué, ruta, cómo aplicarlo)


def _cambio_settings_claude(que: str, falta: Callable[[dict], bool], poner: Callable[[dict], None],
                            maquina=None) -> Optional[Cambio]:
    """Un cambio en ~/.claude/settings.json que se vuelve a leer al aplicarse: varios cambios sobre el mismo
    archivo no se pisan. Si el archivo está en la Drive, el cambio solo explica qué falta."""
    ruta = os.path.join(claude.dir_claude(), "settings.json")
    if not falta(_leer_json(ruta) or {}):
        return None
    if maquina is not None and maquina.en_drive(ruta):
        def no_en_la_drive():
            raise RuntimeError(f"está en la Drive ({os.path.realpath(ruta)}) y el kit no escribe ahí: se pone a mano, "
                               "una vez (README.es.md, «Los ajustes de Claude en la Drive»)")
        return (que, ruta, no_en_la_drive)

    def aplicar():
        datos = _leer_json(ruta) or {}
        if falta(datos):
            poner(datos)
            _escribir_json(ruta, datos)
    return (que, ruta, aplicar)


def hooks_claude(maquina=None) -> Optional[Cambio]:
    def falta(datos):
        grupos = (datos.get("hooks") or {}).get("SessionStart") or []
        return not any(ORDEN["claude"] in (h.get("command") or "") for g in grupos for h in g.get("hooks", []))

    def poner(datos):
        datos.setdefault("hooks", {}).setdefault("SessionStart", []).append(
            {"hooks": [{"type": "command", "command": ORDEN["claude"], "timeout": 20}]})
    return _cambio_settings_claude("Claude: hook SessionStart «agentes hook claude»", falta, poner, maquina)


MODO_AGENTS_MD = "claude-md-and-agents-md"


def modo_agents_md_claude(maquina=None) -> Optional[Cambio]:
    """Que Claude lea el AGENTS.md de cualquier carpeta aunque arriba haya un CLAUDE.md (por defecto, un CLAUDE.md
    en la cadena lo apaga). Medido el 2026-10-17: con el CLAUDE.md puntero al lado no lo carga dos veces."""
    def falta(datos):
        opciones = (((datos.get("pluginConfigs") or {}).get("cc-plugin-agents-md@builtin") or {}).get("options") or {})
        return opciones.get("instructionFiles") != MODO_AGENTS_MD

    def poner(datos):
        (datos.setdefault("pluginConfigs", {}).setdefault("cc-plugin-agents-md@builtin", {})
         .setdefault("options", {}))["instructionFiles"] = MODO_AGENTS_MD
    return _cambio_settings_claude(f"Claude: lee todos los AGENTS.md (instructionFiles = {MODO_AGENTS_MD})", falta, poner,
                                   maquina)


def permisos_claude(maquina=None) -> Optional[Cambio]:
    """Las «permissions.deny» del guardián en ~/.claude/settings.json: Claude no instala skills, plugins ni MCP por su
    cuenta, ni escribe donde viven; son las mismas reglas que el cortafuegos de agy y las de Codex (guardian.py). Se
    añaden las que falten; las que hubiera se quedan. Claude Code las respeta también con los permisos saltados."""
    from . import guardian
    deseadas = guardian.reglas_claude()

    def falta(datos):
        perm = datos.get("permissions") if isinstance(datos.get("permissions"), dict) else {}
        deny = perm.get("deny") if isinstance(perm.get("deny"), list) else []
        return any(r not in deny for r in deseadas)

    def poner(datos):
        if not isinstance(datos.get("permissions"), dict):
            datos["permissions"] = {}
        if not isinstance(datos["permissions"].get("deny"), list):
            datos["permissions"]["deny"] = []
        deny = datos["permissions"]["deny"]
        deny.extend(r for r in deseadas if r not in deny)
    return _cambio_settings_claude(f"Claude: {len(deseadas)} reglas «deny» del guardián (no instala skills, plugins "
                                   "ni MCP por su cuenta)", falta, poner, maquina)


def hooks_agy() -> Optional[Cambio]:
    """El SessionStart (el contexto de la carpeta) y el PreToolUse, el cortafuegos con las reglas de Codex más
    ~/secrets (cortafuegos.py), que agy respeta también con --dangerously-skip-permissions."""
    ruta = os.path.join(dir_gemini(), "config", "hooks.json")
    datos = _leer_json(ruta) or {}
    deseado = {"SessionStart": [{"type": "command", "command": ORDEN["agy"], "timeout": 30}],
               "PreToolUse": [{"matcher": "*", "hooks": [
                   {"type": "command", "command": ORDEN_CORTAFUEGOS, "timeout": 10}]}]}
    viejos = [n for n in NOMBRES_HOOK_AGY_ANTES if n in datos]
    if datos.get(NOMBRE_HOOK_AGY) == deseado and not viejos:
        return None
    for n in viejos:                # con los dos, agy pasaría cada llamada dos veces por el cortafuegos
        del datos[n]
    datos[NOMBRE_HOOK_AGY] = deseado
    return ("agy: hooks SessionStart «agentes hook agy» y PreToolUse «agentes cortafuegos agy»", ruta,
            lambda: _escribir_json(ruta, datos))


def dir_plugin_agy() -> str:
    return os.environ.get("AGY_PLUGIN_CONFIG_DIR") or os.path.expanduser("~/.config/agy-plugin")


def plugin_agy() -> bool:
    """¿Tiene Claude Code el plugin agy (elchamoluso/agy-plugin-cc) instalado y activado para el usuario? Sin él, con
    «solo_encargos|agy», agy no recibe ningún encargo. Vale cualquier marketplace: el plugin se llama «agy»."""
    instalados = _leer_json(os.path.join(claude.dir_claude(), "plugins", "installed_plugins.json")) or {}
    activos = {k for k, v in (claude.ajustes_usuario().get("enabledPlugins") or {}).items() if v}
    return any(k.split("@", 1)[0] == "agy" and k in activos for k in (instalados.get("plugins") or {}))


def puerta_plugin_agy(maquina) -> Optional[Cambio]:
    """Con «sin_agy|…», ~/.config/agy-plugin/gate.json: la orden que el plugin agy lanza, con la carpeta y las raíces,
    antes de un trabajo, una revisión o una pregunta («agentes puerta agy», sin_agy.py). Sin «sin_agy», se quita la
    que puso el kit."""
    ruta = os.path.join(dir_plugin_agy(), "gate.json")
    actual = _leer_json(ruta) if os.path.exists(ruta) else None
    nuestra = isinstance(actual, dict) and actual.get("_kit") == "agentes-global"
    if not maquina.sin_agy:
        if not nuestra:
            return None
        return ("plugin agy: fuera la puerta de sin_agy (~/.config/agy-plugin/gate.json)", ruta, lambda: os.remove(ruta))
    deseado = {"_kit": "agentes-global",
               "_por_que": "sin_agy en maquina.conf (RGPD): el plugin agy pregunta antes de lanzar nada",
               "command": [os.path.expanduser(ORDEN["agy"].split()[0]), "puerta", "agy"]}
    if actual == deseado:
        return None
    if os.path.exists(ruta) and not nuestra:
        def no_la_piso():
            raise RuntimeError(f"{ruta} no la puso el kit: no la piso")
        return ("plugin agy: hay otra gate.json; no la piso", ruta, no_la_piso)
    return ("plugin agy: la puerta de sin_agy en ~/.config/agy-plugin/gate.json (agentes puerta agy)", ruta,
            lambda: _escribir_json(ruta, deseado))


# Plugins de Claude cuyas skills solo funcionan dentro de él: no se reparten a agy ni a Codex. codex-plugin-cc
# («codex review»): sus tres skills son internas de su subagente y llaman a ${CLAUDE_PLUGIN_ROOT}.
PLUGINS_SIN_SKILLS_GLOBALES = {"codex@openai-codex"}


def fuentes_skills_globales() -> List[Tuple[Optional[str], str]]:
    """(plugin, carpeta) de las skills que valen en cualquier carpeta: las de usuario de Claude (plugin None) y
    las de sus plugins de ámbito usuario que estén activados (los genéricos, los de Figma…), salvo los de
    PLUGINS_SIN_SKILLS_GLOBALES. Los plugins de una entidad (p. ej. estudio, empresa) son de ámbito proyecto y no
    entran: el hook da las skills de cada proyecto."""
    salida: List[Tuple[Optional[str], str]] = []
    usuario = os.path.join(claude.dir_claude(), "skills")
    if os.path.isdir(usuario):
        salida.append((None, usuario))
    activos = {k for k, v in (claude.ajustes_usuario().get("enabledPlugins") or {}).items() if v}
    instalados = _leer_json(os.path.join(claude.dir_claude(), "plugins", "installed_plugins.json")) or {}
    for ident, entradas in sorted((instalados.get("plugins") or {}).items()):
        if ident not in activos or ident in PLUGINS_SIN_SKILLS_GLOBALES:
            continue
        for e in entradas if isinstance(entradas, list) else [entradas]:
            d = os.path.join(e.get("installPath", ""), "skills")
            if e.get("scope") == "user" and os.path.isdir(d) and d not in (x for _, x in salida):
                salida.append((ident, d))
    return salida


def dirs_skills_globales() -> List[str]:
    return [d for _, d in fuentes_skills_globales()]


# ---- Las skills de agy. Su cupo de skills es fijo y no caben todas en proyectos con muchas skills (p. ej.
# Figma). agy 1.4.3 no respeta el «exclude» de skills.json (probado con regex y con
# glob), así que se le da una carpeta curada, con un enlace por skill, sin estas:
DIR_SKILLS_AGY = "~/.local/share/agentes/skills-agy"
MARCA_COPIA = ".agentes"              # en las carpetas que escribe el kit dentro (las skills sin «name:»)
PLANTILLAS_GWS = ("recipe-", "persona-", "gws-modelarmor")       # las genéricas del repo de gws
SOLO_CLAUDE = {"academy-guide", "brand-guidelines", "claude-api", "discernment-nudge", "skill-creator",
               "web-artifacts-builder"}
PLUGINS_SOLO_CLAUDE = {"pdf-viewer@genericos"}                    # usa el MCP de PDF de Claude
SIN_AGY = {"security-audit"}          # Cloudflare no la probó en agy (modules/security-audit): Claude y Codex
# Las de Figma piden su MCP (use_figma…), que no acepta a agy: el trabajo en Figma lo hace el puente con Codex o
# Claude, que sí las tienen. Vuelven solas cuando el catálogo le dé a agy un MCP de Figma (figma_en_agy).
PLUGINS_FIGMA = {"figma@claude-plugins-official", "skills-for-figma@skills-for-figma", "bridge-ds@bridge-ds-local"}
FIGMA_SUELTAS = {                     # las de ~/.claude/skills, según ~/.local/share/claude-figma-skills/SOURCES.md
    "apca-compliance-figma", "bulk-capture", "delight-audit", "design-narrative", "design-react-api",
    "ds-compliance-audit", "ds-init", "emote-behavioral-contracts", "figjam-builder", "generate-project-plan",
    "generate-tokens-from-figma", "localeflow", "reconstruct-component-figma", "screens-to-ia",
    "video-interaction-mapper", "workshop-board"}


def figma_en_agy(maquina) -> bool:
    """¿Le da el catálogo a agy un MCP de Figma? Entonces también le valen sus skills."""
    from . import mcp
    return any("mcp.figma.com" in (s.url or "") for s in mcp.para("agy", mcp.cargar(maquina)))


def _con_nombre(texto: str, nombre: str) -> Optional[str]:
    """El SKILL.md con «name:» puesto, si no lo trae: agy llama «SKILL» a todas las que no lo tienen y se queda
    con una (les pasaba a las 11 de searchfit-seo). None si ya lo trae o si no tiene cabecera."""
    if not texto.startswith("---\n"):
        return None
    if re.search(r"^name\s*:", texto[4:].split("\n---", 1)[0], re.M):
        return None
    return f"---\nname: {nombre}\n" + texto[4:]


def skills_agy_deseadas(maquina) -> Dict[str, Tuple[str, Optional[str]]]:
    """nombre → (carpeta de la skill, su SKILL.md con «name:» puesto si no lo trae, o None)."""
    con_figma = figma_en_agy(maquina)
    salida: Dict[str, Tuple[str, Optional[str]]] = {}
    for ident, raiz in fuentes_skills_globales():
        if ident in PLUGINS_SOLO_CLAUDE or (ident in PLUGINS_FIGMA and not con_figma):
            continue
        for e in sorted(listar(raiz), key=lambda e: e.name):
            n = e.name
            if (n.startswith(".") or n == "synced" or n.startswith(PLANTILLAS_GWS) or n in SOLO_CLAUDE or n in SIN_AGY
                    or n in salida
                    or (ident is None and n in FIGMA_SUELTAS and not con_figma)):
                continue
            texto = leer_texto(os.path.join(e.path, "SKILL.md"))
            if texto is not None:
                salida[n] = (e.path, _con_nombre(texto, n))
    return salida


def _es_nuestra(ruta: str) -> bool:
    return os.path.islink(ruta) or os.path.isfile(os.path.join(ruta, MARCA_COPIA))


def _quitar(ruta: str) -> None:
    if os.path.isdir(ruta) and not os.path.islink(ruta):
        shutil.rmtree(ruta)
    else:
        os.remove(ruta)


def _recursos(carpeta: str) -> Dict[str, str]:
    """Lo que trae una skill además de su SKILL.md (scripts/, references/, assets/…): nombre → ruta."""
    return {e.name: e.path for e in listar(carpeta) if e.name not in ("SKILL.md", MARCA_COPIA)}


def _recursos_al_dia(copia: str, origen: str) -> bool:
    """¿La copia tiene un enlace por cada recurso de la skill de origen, y nada más?"""
    quiere, hay = _recursos(origen), _recursos(copia)
    return set(hay) == set(quiere) and all(os.path.islink(hay[n]) and os.readlink(hay[n]) == quiere[n] for n in quiere)


def _plan_curada(curada: str, deseadas: Dict[str, Tuple[str, Optional[str]]]):
    """Qué enlazar, qué copiar (las que no traen «name:») y qué quitar. Solo se toca lo del kit (enlaces y
    carpetas con su marca): lo que haya puesto otro en la carpeta se queda."""
    enlazar: Dict[str, str] = {}
    copiar: Dict[str, Tuple[str, str]] = {}
    for n, (objetivo, texto) in deseadas.items():
        p = os.path.join(curada, n)
        if texto is None:
            al_dia = os.path.islink(p) and os.readlink(p) == objetivo
        else:
            al_dia = (not os.path.islink(p) and os.path.isfile(os.path.join(p, MARCA_COPIA))
                      and leer_texto(os.path.join(p, "SKILL.md")) == texto and _recursos_al_dia(p, objetivo))
        if al_dia or (os.path.lexists(p) and not _es_nuestra(p)):
            continue
        if texto is None:
            enlazar[n] = objetivo
        else:
            copiar[n] = (objetivo, texto)
    quitar = sorted(e.name for e in listar(curada) if e.name not in deseadas and _es_nuestra(e.path))
    return enlazar, copiar, quitar


def skills_agy(maquina=None) -> Optional[Cambio]:
    from .maquina import cargar
    maquina = maquina or cargar()
    ruta = os.path.join(dir_gemini(), "config", "skills.json")
    gestion = os.path.join(dir_gemini(), "config", ".agentes-skills.json")
    curada = os.path.expanduser(DIR_SKILLS_AGY)
    from . import guardian                    # las que no pasan, y las nuevas sin escanear, no se reparten
    deseadas = {n: v for n, v in skills_agy_deseadas(maquina).items()
                if guardian.permitida(v[0], os.path.lexists(os.path.join(curada, n)))}
    enlazar, copiar, quitar = _plan_curada(curada, deseadas)
    datos = _leer_json(ruta) or {}
    antes = set((_leer_json(gestion) or {}).get("entries", []))
    entradas = [e for e in datos.get("entries", []) if e.get("path") not in antes]   # lo que puso otro
    entradas.append({"path": curada})
    if not enlazar and not copiar and not quitar and datos.get("entries") == entradas and antes == {curada}:
        return None
    datos["entries"] = entradas

    def aplicar():
        os.makedirs(curada, exist_ok=True)
        for n in quitar:
            _quitar(os.path.join(curada, n))
        for n, objetivo in enlazar.items():
            p = os.path.join(curada, n)
            if os.path.lexists(p):
                _quitar(p)
            os.symlink(objetivo, p)
        for n, (objetivo, texto) in copiar.items():
            p = os.path.join(curada, n)
            if os.path.islink(p):
                os.remove(p)
            os.makedirs(p, exist_ok=True)
            atomic_write_text(os.path.join(p, "SKILL.md"), texto)
            atomic_write_text(
                os.path.join(p, MARCA_COPIA),
                "Copia de harness-jump con «name:» puesto: se rehace sola. No la edites.\n",
            )
            # Sus recursos (scripts/, references/, assets/…), enlazados: lo que la skill cita con rutas relativas
            # sigue estando a su lado, y lo que cambie en el original se ve sin rehacer la copia (C17).
            quiere = _recursos(objetivo)
            for nombre, ruta_hay in _recursos(p).items():
                if not (os.path.islink(ruta_hay) and os.readlink(ruta_hay) == quiere.get(nombre)):
                    _quitar(ruta_hay)
            for nombre, destino in quiere.items():
                if not os.path.lexists(os.path.join(p, nombre)):
                    os.symlink(destino, os.path.join(p, nombre))
        _escribir_json(ruta, datos)
        _escribir_json(gestion, {"entries": [curada]})
    return (f"agy: {len(deseadas)} skills en su carpeta curada ({DIR_SKILLS_AGY}), "
            f"+{len(enlazar) + len(copiar)} −{len(quitar)}", ruta, aplicar)


def figma_por_puente(maquina) -> bool:
    """¿Tiene agy a quién pasarle Figma? figma-puente se lo da a Codex o a Claude, así que el catálogo tiene que darle a
    alguno de los dos un MCP de Figma. Si el catálogo está pero no se deja leer (la Drive caída, un JSON a medio
    editar), sigue como estaba: lo dicen las reglas de agy ya escritas, con el punto de Figma o sin él. Una caída no
    tiene que cambiar las reglas de agy. Sin catálogo, no hay Figma."""
    from . import generar, mcp
    cat = mcp.catalogo(maquina)
    if cat is None:
        if not (mcp.ruta_catalogo(maquina) or maquina.fallo_drive()):
            return False
        punto = (leer_texto(os.path.join(KIT, "plantillas", "agente-agy-figma.md")) or "").strip("\n").split("\n")[0]
        return bool(punto) and punto in (leer_texto(generar.destino("agy", maquina)) or "")
    servidores = mcp.servidores_de(cat)
    return any("mcp.figma.com" in (s.url or "") for a in ("codex", "claude") for s in mcp.para(a, servidores))


def puente_figma() -> Optional[Cambio]:
    """~/.local/bin/figma-puente → bin/figma-puente: Figma para agy a través de Codex o de Claude."""
    enlace = os.path.expanduser("~/.local/bin/figma-puente")
    destino = os.path.join(KIT, "bin", "figma-puente")
    if os.path.islink(enlace) and os.path.realpath(enlace) == os.path.realpath(destino):
        return None
    if os.path.exists(enlace) and not os.path.islink(enlace):
        def no_lo_piso():
            raise RuntimeError("~/.local/bin/figma-puente no es un symlink: muévelo y repite")
        return ("agy: ~/.local/bin/figma-puente es un archivo de verdad; no lo piso", enlace, no_lo_piso)

    def aplicar():
        os.makedirs(os.path.dirname(enlace), exist_ok=True)
        if os.path.islink(enlace):
            os.remove(enlace)
        os.symlink(destino, enlace)
    return ("agy: «figma-puente» → bin/figma-puente (Figma a través de Codex o de Claude)", enlace, aplicar)


SERVICIO = """[Unit]
Description=harness-jump: AGENTS.md, memoria, MCP y reglas al día («agentes mantener»)

[Service]
Type=oneshot
Environment=PATH=%h/.local/bin:/usr/local/bin:/usr/bin:/bin
ExecStart=%h/.local/bin/agentes mantener
Nice=10
"""
# El timer cuenta desde que se pone en marcha (OnActiveSec), no desde el arranque (OnBootSec). Al entrar en la sesión es
# lo mismo; pero si se vuelve a activar con la máquina ya encendida (al reinstalar, o tras un «disable --now»), el
# arranque ya pasó y, sin una pasada del servicio desde la que contar las 2 h, systemd lo dejaba sin próxima vez.
TEMPORIZADOR = """[Unit]
Description=harness-jump: «agentes mantener» cada 2 horas y al arrancar

[Timer]
OnActiveSec=5min
OnUnitActiveSec=2h
Persistent=true

[Install]
WantedBy=timers.target
"""


def dir_systemd() -> str:
    return os.environ.get("AGENTES_SYSTEMD_DIR") or os.path.expanduser("~/.config/systemd/user")


def _systemctl(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["systemctl", "--user", *args], capture_output=True, text=True, timeout=60,
                          stdin=subprocess.DEVNULL)


def _escrito_y_activado(d: str) -> bool:
    """¿Están el servicio y el timer de esta versión, y el timer activado?"""
    return (_leer(os.path.join(d, "agentes-mantener.service")) == SERVICIO
            and _leer(os.path.join(d, "agentes-mantener.timer")) == TEMPORIZADOR
            and _systemctl("is-enabled", "agentes-mantener.timer").stdout.strip() == "enabled")


def _timer_systemd() -> Dict[str, str]:
    """Lo que dice ahora systemd del timer: ActiveState, SubState y sus próximas veces."""
    r = _systemctl("show", "agentes-mantener.timer", "-p", "ActiveState", "-p", "SubState",
                   "-p", "NextElapseUSecMonotonic", "-p", "NextElapseUSecRealtime")
    if r.returncode != 0:
        return {}
    return dict(linea.split("=", 1) for linea in r.stdout.splitlines() if "=" in linea)


def _atasco_systemd() -> Optional[str]:
    """Qué le pasa al timer, ya escrito y activado, si no va a lanzar «agentes mantener»; None si va bien. Mientras el
    servicio corre, systemd tampoco le da próxima vez (SubState=running), y eso no es un atasco: el mantenimiento pasa
    por temporizador(), y reiniciarlo ahí adelantaría la vuelta siguiente."""
    v = _timer_systemd()
    if not v:
        return None
    if v.get("ActiveState") in ("inactive", "failed"):
        return "está activado, pero parado"
    if v.get("SubState") == "running":
        return None
    if all(v.get(p, "").strip() in ("", "0", "infinity", "n/a")
           for p in ("NextElapseUSecMonotonic", "NextElapseUSecRealtime")):
        return "está en marcha, pero sin próxima vez: «agentes mantener» no vuelve a correr hasta el próximo arranque"
    return None


ETIQUETA_LAUNCHD = "com.harness-jump.mantener"
ETIQUETAS_LAUNCHD_ANTES = ("com.agentes-global.mantener",)     # la de antes del cambio de nombre: sale


def dir_launchd() -> str:
    return os.environ.get("AGENTES_LAUNCHD_DIR") or os.path.expanduser("~/Library/LaunchAgents")


def plist_launchd() -> str:
    """El agente de launchd de la Mac: «agentes mantener» cada 2 h y al entrar en la sesión."""
    from xml.sax.saxutils import escape
    home = os.path.expanduser("~")
    camino = ":".join([f"{home}/.local/bin", "/opt/homebrew/bin", "/usr/local/bin", "/usr/bin", "/bin"])
    registro = escape(f"{home}/.cache/agentes/launchd.log")
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key><string>{ETIQUETA_LAUNCHD}</string>
  <key>ProgramArguments</key>
  <array><string>{escape(home)}/.local/bin/agentes</string><string>mantener</string></array>
  <key>EnvironmentVariables</key>
  <dict><key>PATH</key><string>{escape(camino)}</string></dict>
  <key>StartInterval</key><integer>7200</integer>
  <key>RunAtLoad</key><true/>
  <key>Nice</key><integer>10</integer>
  <key>StandardOutPath</key><string>{registro}</string>
  <key>StandardErrorPath</key><string>{registro}</string>
</dict>
</plist>
"""


def _launchctl(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["launchctl", *args], capture_output=True, text=True, timeout=60, stdin=subprocess.DEVNULL)


def _leer(ruta: str) -> Optional[str]:
    try:
        with open(ruta, encoding="utf-8") as fh:
            return fh.read()
    except OSError:
        return None


def _temporizador_launchd() -> Optional[Cambio]:
    if not shutil.which("launchctl"):
        return None
    ruta = os.path.join(dir_launchd(), ETIQUETA_LAUNCHD + ".plist")
    texto = plist_launchd()
    dominio = f"gui/{os.getuid()}"
    cargado = _launchctl("print", f"{dominio}/{ETIQUETA_LAUNCHD}").returncode == 0
    viejas = [(e, os.path.join(dir_launchd(), e + ".plist")) for e in ETIQUETAS_LAUNCHD_ANTES]
    viejas = [(e, r, _launchctl("print", f"{dominio}/{e}").returncode == 0) for e, r in viejas]
    viejas = [(e, r, c) for e, r, c in viejas if c or os.path.lexists(r)]
    if _leer(ruta) == texto and cargado and not viejas:
        return None

    def aplicar():
        for e, r, c in viejas:      # con los dos, «agentes mantener» correría dos veces
            if c:
                _launchctl("bootout", f"{dominio}/{e}")
            if os.path.lexists(r):
                os.remove(r)
        os.makedirs(dir_launchd(), exist_ok=True)
        os.makedirs(os.path.expanduser("~/.cache/agentes"), exist_ok=True)
        atomic_write_text(ruta, texto)
        if cargado:
            _launchctl("bootout", f"{dominio}/{ETIQUETA_LAUNCHD}")
        r = _launchctl("bootstrap", dominio, ruta)
        if r.returncode != 0:
            raise RuntimeError(f"launchctl bootstrap {dominio} {ruta}: {(r.stderr or r.stdout).strip()}")
    return ("temporizador agentes-mantener (launchd, cada 2 h y al entrar)", ruta, aplicar)


def temporizador_posible() -> bool:
    """¿Hay aquí con qué poner el temporizador? launchd en la Mac, o el systemd de usuario en Linux. Sin ninguno (un
    contenedor, WSL sin systemd, otro sistema), temporizador() no tiene nada que hacer y nada pone al día las reglas
    solo: el doctor lo avisa. Con AGENTES_SIN_TEMPORIZADOR (los tests), no se mira."""
    if os.environ.get("AGENTES_SIN_TEMPORIZADOR") == "1":
        return True
    plataforma = os.environ.get("AGENTES_PLATAFORMA") or sys.platform
    if plataforma == "darwin":
        return True
    return plataforma.startswith("linux") and bool(shutil.which("systemctl")) and os.path.isdir("/run/systemd/system")


def temporizador() -> Optional[Cambio]:
    """agentes-mantener: el timer del systemd de usuario en Linux, o el agente de launchd en la Mac. Los tests lo
    apagan (AGENTES_SIN_TEMPORIZADOR) o eligen el sistema (AGENTES_PLATAFORMA)."""
    if os.environ.get("AGENTES_SIN_TEMPORIZADOR") == "1":
        return None
    plataforma = os.environ.get("AGENTES_PLATAFORMA") or sys.platform
    if plataforma == "darwin":
        return _temporizador_launchd()
    if not temporizador_posible():
        return None
    d = dir_systemd()
    servicio = os.path.join(d, "agentes-mantener.service")
    timer = os.path.join(d, "agentes-mantener.timer")
    al_dia = _escrito_y_activado(d)
    atasco = _atasco_systemd() if al_dia else None
    if al_dia and not atasco:
        return None

    def aplicar():
        os.makedirs(d, exist_ok=True)
        for ruta, texto in ((servicio, SERVICIO), (timer, TEMPORIZADOR)):
            atomic_write_text(ruta, texto)
        # «restart», y no «enable --now», que con el timer ya en marcha no hace nada: uno sin próxima vez solo sale al
        # volver a arrancar, y al arrancar cuenta sus 5 min (OnActiveSec).
        for args in (("daemon-reload",), ("enable", "agentes-mantener.timer"), ("restart", "agentes-mantener.timer")):
            r = _systemctl(*args)
            if r.returncode != 0:
                raise RuntimeError(f"systemctl --user {' '.join(args)}: {(r.stderr or r.stdout).strip()}")
    que = (f"temporizador agentes-mantener: {atasco}; se vuelve a poner en marcha" if atasco
           else "temporizador agentes-mantener (cada 2 h y al arrancar)")
    return (que, timer, aplicar)


def temporizador_atascado() -> Optional[str]:
    """Para el doctor: qué le pasa al timer de systemd si está escrito y activado, pero no va a correr. None si va
    bien, si falta (eso ya lo dice temporizador()), en la Mac, sin systemd o con AGENTES_SIN_TEMPORIZADOR."""
    if os.environ.get("AGENTES_SIN_TEMPORIZADOR") == "1":
        return None
    if (os.environ.get("AGENTES_PLATAFORMA") or sys.platform) == "darwin" or not temporizador_posible():
        return None
    return _atasco_systemd() if _escrito_y_activado(dir_systemd()) else None


def planear(maquina=None) -> List[Cambio]:
    from . import codex, mcp
    from .maquina import cargar
    maquina = maquina or cargar()
    agy: List[Optional[Cambio]] = []
    if agy_aqui(maquina):
        # Solo en encargos de Claude («solo_encargos|agy»): sus reglas (generar.py) y sus hooks, que llevan el
        # cortafuegos. Ni skills, ni MCP del catálogo, ni figma-puente.
        agy = ([hooks_agy()] if maquina.solo_en_encargos("agy")
               else [hooks_agy(), skills_agy(maquina), mcp.planear_agy(maquina),
                     puente_figma() if figma_por_puente(maquina) else None])
    if maquina.permite("agy"):
        agy.append(puerta_plugin_agy(maquina))
    de_claude = ([hooks_claude(maquina), modo_agents_md_claude(maquina), permisos_claude(maquina)]
                 if aqui("claude", maquina) else [])
    return ([c for c in de_claude + agy if c]
            + (codex.planear(maquina) if maquina.permite("codex") else [])
            + [c for c in [temporizador()] if c])


def estado() -> Dict[str, bool]:
    return {"hook_claude": hooks_claude() is None, "modo_claude": modo_agents_md_claude() is None,
            "permisos_claude": permisos_claude() is None,
            "hook_agy": hooks_agy() is None, "skills_agy": skills_agy() is None,
            "puente_figma": puente_figma() is None, "temporizador": temporizador() is None}
