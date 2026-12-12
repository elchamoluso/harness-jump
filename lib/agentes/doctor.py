"""«agentes doctor»: ¿está bien montado harness-jump en esta máquina?

Cada fase del plan añade sus comprobaciones. Lo que todavía no toca sale como «pendiente (fase N)»
y no cuenta como fallo.
"""

from __future__ import annotations

import os
import shutil
import sys
from typing import List, Tuple

from . import KIT, claude, codex, generar, instalar, mcp, surface, validar, version
from .ficha import ruta_ficha
from .maquina import Maquina, ruta_conf
from .util import bonita

Linea = Tuple[str, str]   # (✓ | ✗ | ⚠ | ·, texto)


def comprobar(maquina: Maquina) -> List[Tuple[str, List[Linea]]]:
    secciones: List[Tuple[str, List[Linea]]] = []

    inst: List[Linea] = []
    inst.append(("✓", f"harness-jump {version()} en {bonita(KIT)}"))
    if sys.version_info >= (3, 9):
        inst.append(("✓", f"Python {sys.version.split()[0]}"))
    else:
        inst.append(("✗", f"Python {sys.version.split()[0]}: hace falta 3.9 o más"))
    enlace = os.path.expanduser("~/.local/bin/agentes")
    destino = os.path.join(KIT, "bin", "agentes")
    if os.path.islink(enlace) and os.path.realpath(enlace) == os.path.realpath(destino):
        inst.append(("✓", f"«agentes» → {bonita(destino)}"))
    else:
        inst.append(("✗", "falta el enlace ~/.local/bin/agentes (ejecuta install.sh)"))
    if maquina.conf:
        inst.append(("✓", f"máquina «{maquina.id}» ({bonita(maquina.conf)})"))
    else:
        inst.append(("⚠", f"sin {bonita(ruta_conf())}: uso los valores por defecto (máquina «{maquina.id}»)"))
    for e in maquina.errores:
        inst.append(("✗", e))
    secciones.append(("Instalación", inst))

    drive: List[Linea] = []
    aviso = maquina.aviso_drive()
    if aviso:
        drive.append(("✗", aviso))
    elif maquina.drive_montada():
        unidades = maquina.unidades()
        drive.append(("✓", f"Drive montada en {maquina.drive or maquina.compartidas} ({len(unidades)} Unidades)"))
    else:
        drive.append(("✗", "la Drive no está montada (o la ruta de maquina.conf no es la buena)"))
    if maquina.cerebro and os.path.isdir(maquina.cerebro):
        drive.append(("✓", f"Unidad Cerebro en {maquina.cerebro}"))
    else:
        drive.append(("·", "Unidad Cerebro: pendiente (fase 2)"))
    rf = ruta_ficha(maquina)
    if rf and os.path.isfile(rf):
        drive.append(("✓", f"ficha de esta máquina: Cerebro/maquinas/{maquina.id}.md"))
    elif maquina.cerebro and os.path.isdir(maquina.cerebro):
        drive.append(("✗", f"falta la ficha Cerebro/maquinas/{maquina.id}.md (agentes maquina --escribir)"))
    secciones.append(("Drive", drive))

    reglas: List[Linea] = []
    if maquina.cerebro and os.path.isfile(os.path.join(maquina.cerebro, "AGENTS.md")):
        for agente, ok in generar.al_dia(maquina).items():
            ruta = bonita(generar.destino(agente, maquina))
            if ok:
                reglas.append(("✓", f"{agente}: {ruta} generado y al día"))
            elif ok is None:
                reglas.append(("✗", f"{agente}: {ruta} no está generado (agentes sincronizar)"))
            else:
                reglas.append(("✗", f"{agente}: {ruta} desfasado respecto al Cerebro (agentes sincronizar)"))
    else:
        reglas.append(("·", "reglas comunes (Cerebro/AGENTS.md): pendiente (fase 2)"))
    secciones.append(("Reglas globales", reglas))

    agentes: List[Linea] = []
    if shutil.which("claude"):
        destino_claude = os.path.realpath(shutil.which("claude"))
        v = os.path.basename(destino_claude) if "/versions/" in destino_claude else "?"
        agentes.append(("✓", f"Claude Code {v}"))
    else:
        agentes.append(("✗", "Claude Code no está en el PATH"))
    if not maquina.permite("agy"):
        agentes.append(("·", "agy no se permite en esta máquina"))
    else:
        agentes.append(("✓", "agy en el PATH") if shutil.which("agy") else ("⚠", "agy no está en el PATH"))
    for herramienta, para in (("gcuenta", "la cuenta de cada carpeta"), ("grafo", "los grafos")):
        if shutil.which(herramienta):
            agentes.append(("✓", f"«{herramienta}» para {para}"))
        else:
            agentes.append(("⚠", f"sin «{herramienta}»: el contexto no dirá {para}"))
    secciones.append(("Agentes y kits", agentes))

    hooks: List[Linea] = []
    h = claude.hooks()
    e = instalar.estado()
    hooks.append(("✓", "Claude: hook SessionStart «agentes hook claude»") if e["hook_claude"]
                 else ("✗", "Claude: falta el hook SessionStart de agentes (agentes sincronizar)"))
    hooks.append(("✓", "Claude: lee todos los AGENTS.md (claude-md-and-agents-md)") if e["modo_claude"]
                 else ("✗", "Claude: un CLAUDE.md de arriba le apaga los AGENTS.md (agentes sincronizar)"))
    hooks.append(("✓", "temporizador agentes-mantener (cada 2 h y al arrancar)") if e["temporizador"]
                 else ("⚠", "falta el temporizador agentes-mantener (agentes sincronizar)"))
    if maquina.permite("agy"):
        hooks.append(("✓", "agy: hooks SessionStart y PreToolUse (el cortafuegos) en ~/.gemini/config/hooks.json")
                     if e["hook_agy"] else ("✗", "agy: le faltan sus hooks (agentes sincronizar)"))
        hooks.append(("✓", f"agy: skills globales en su carpeta curada ({instalar.DIR_SKILLS_AGY})") if e["skills_agy"]
                     else ("✗", "agy: su carpeta curada de skills o skills.json, desfasados (agentes sincronizar)"))
        hooks.append(("✓", "agy: «figma-puente» para Figma, a través de Codex o de Claude") if e["puente_figma"]
                     else ("✗", "agy: falta ~/.local/bin/figma-puente (agentes sincronizar)"))
    else:
        hooks.append(("·", f"agy no se permite en esta máquina (agentes|{','.join(maquina.agentes)})"))
    if any("graphify hook-guard" in c for c in h.get("PreToolUse", [])):
        hooks.append(("⚠", "Claude: siguen los avisos PreToolUse de graphify (~/dev/graphify-global/install.sh los quita)"))
    else:
        hooks.append(("✓", "Claude: sin avisos de graphify antes de cada herramienta (a propósito)"))
    for ruta_hk, sup_nombre in (
        (os.path.join(claude.dir_claude(), "settings.json"), "claude"),
        (os.path.join(instalar.dir_gemini(), "config", "hooks.json"), "agy") if maquina.permite("agy") else (None, ""),
    ):
        if ruta_hk and os.path.isfile(ruta_hk):
            for prob in validar.check_hooks(ruta_hk, surface.get_surface(sup_nombre)):
                if prob.nivel == "error":
                    hooks.append(("✗", f"hooks inválidos en {bonita(ruta_hk)}: {prob.mensaje}"))
    secciones.append(("Hooks", hooks))
    secciones.append(("Codex", _codex(maquina)))
    secciones.append(("MCP", _mcp(maquina)))
    return secciones


def _mcp(maquina: Maquina) -> List[Linea]:
    cat = mcp.catalogo(maquina)
    if cat is None and (mcp.ruta_catalogo(maquina) or maquina.fallo_drive()):     # está, pero no se deja leer
        return [("✗", "no puedo leer el catálogo de MCP (Cerebro/mcp.json): mientras, los MCP de agy y de Codex "
                      "se quedan como están")]
    servidores = mcp.servidores_de(cat or {})
    if not servidores:
        return [("·", "sin catálogo de MCP (Cerebro/mcp.json)")]
    faltan = [x.nombre for x in servidores if not x.disponible]
    s: List[Linea] = [("✓", f"catálogo Cerebro/mcp.json: {len(servidores)} servidores"
                            + (f" ({len(faltan)} sin instalar aquí: {', '.join(faltan)})" if faltan else ""))]
    huecos = mcp.huecos_claude(maquina)
    if huecos:
        n = sum(len(c) for _, c in huecos)
        s.append(("⚠", f"Claude: faltan {n} registro(s) de {len(huecos)} servidor(es) (agentes mcp claude)"))
    else:
        s.append(("✓", "Claude: registrados en las carpetas de su alcance que conoce"))
    if maquina.permite("agy") and os.path.isdir(instalar.dir_gemini()):   # con G-3, lo de agy no se mira
        s.append(("✓", "agy: los del catálogo en ~/.gemini/config/mcp_config.json") if mcp.planear_agy(maquina) is None
                 else ("✗", "agy: mcp_config.json desfasado (agentes sincronizar)"))
    return s


def _codex(maquina: Maquina) -> List[Linea]:
    if not maquina.permite("codex"):
        return [("·", f"Codex no se permite en esta máquina (agentes|{','.join(maquina.agentes)})")]
    if not codex.real():
        return [("·", f"Codex no está instalado en esta máquina ({bonita(codex.prefijo())})")]
    s: List[Linea] = [("✓", f"Codex {codex.version() or '?'} en {bonita(codex.prefijo())}")]
    e = codex.estado(maquina)
    sandbox = "sin sandbox (sandbox_codex|apagar)" if maquina.apaga_sandbox_codex else "su sandbox, sin tocar"
    for clave, bien, mal in (
        ("shim", "«codex» → el shim del kit", "«codex» no es el shim del kit"),
        ("config", f"config.toml con las claves de agentes (cascada, sin memorias propias, MCP; {sandbox})",
         "config.toml desfasado"),
        ("mcp", "el shim enciende los MCP de cada carpeta (~/.config/agentes/mcp-codex.tsv)", "tabla de MCP del shim desfasada"),
        ("hook", "hook SessionStart en ~/.codex/hooks.json", "falta su hook SessionStart"),
        ("reglas", "reglas en ~/.codex/rules/agentes.rules", "reglas desfasadas"),
        ("skills", "skills globales en ~/.codex/skills", "skills desfasadas"),
    ):
        s.append(("✓", bien) if e[clave] else ("✗", f"{mal} (agentes sincronizar)"))
    ruta_hk_codex = os.path.join(codex.home_codex(), "hooks.json")
    if os.path.isfile(ruta_hk_codex):
        for prob in validar.check_hooks(ruta_hk_codex, surface.get_surface("codex")):
            if prob.nivel == "error":
                s.append(("✗", f"hooks inválidos en {bonita(ruta_hk_codex)}: {prob.mensaje}"))
    confiado = codex.hook_confiado()
    if confiado:
        s.append(("✓", "el hook está confiado (si cambia, Codex pide confiarlo otra vez)"))
    elif confiado is False:
        s.append(("⚠", "el hook aún no está confiado: abre «codex» y confía en él con /hooks (una vez)"))
    if os.path.isfile(os.path.join(codex.home_codex(), "auth.json")):
        s.append(("✓", "con sesión iniciada"))
    else:
        s.append(("⚠", "sin sesión: «codex login --device-auth» en la Terminal (paso del usuario)"))
    return s


def texto(secciones: List[Tuple[str, List[Linea]]]) -> Tuple[str, int]:
    s: List[str] = []
    fallos = 0
    for titulo, lineas in secciones:
        s.append(f"{titulo}:")
        for simbolo, t in lineas:
            s.append(f"  {simbolo} {t}")
            fallos += simbolo == "✗"
        s.append("")
    s.append("Sin fallos." if fallos == 0 else f"{fallos} fallo(s).")
    return "\n".join(s), fallos
