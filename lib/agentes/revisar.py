"""«agentes revisar»: lo que no está bien en la Drive para que los tres agentes trabajen igual.

Solo lee: no crea, no mueve y no abre los archivos que parecen credenciales (solo mira el nombre).

Una carpeta es «de trabajo» (y tiene que llevar AGENTS.md) si no es de material ni está dentro de
una de material, y además:
  - es la raíz del proyecto o está en su primer nivel;
  - se ha abierto Claude en ella (hay carpeta suya en ~/.claude/projects);
  - ya tiene CLAUDE.md, GEMINI.md, un handoff o un ancla vieja de la Mac (.gemini/protocolo-cerebro.md);
  - o casa con un patrón de trabajo de su proyecto (mapa de proyectos).
"""

from __future__ import annotations

import os
import re
import urllib.parse
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

from . import claude, instrucciones, surface, validar
from .maquina import Maquina
from .proyectos import Mapa, Proyecto
from .util import bonita, home, leer_texto, listar, tam

TIPOS: List[Tuple[str, str]] = [
    ("sin_agents", "Carpetas de trabajo sin AGENTS.md"),
    ("solo_claude", "CLAUDE.md sin AGENTS.md: agy y Codex no lo leen"),
    ("claude_no_puntero", "CLAUDE.md completo junto a un AGENTS.md: o se carga dos veces o se contradicen"),
    ("sin_puntero", "AGENTS.md sin su CLAUDE.md puntero (si hay un CLAUDE.md encima, Claude ni lo carga)"),
    ("puntero_huerfano", "CLAUDE.md puntero sin AGENTS.md al lado"),
    ("grande", "Instrucciones de más de 24 KB: agy las corta"),
    ("borrador", "AGENTS.md que siguen siendo un borrador"),
    ("protocolo_cerebro", ".gemini/protocolo-cerebro.md muertos (agy no los lee)"),
    ("enlace_roto", "Enlaces de AGENTS.md/CLAUDE.md a rutas que no existen"),
    ("skill_invalida", "Skills con frontmatter, scripts o referencias con errores"),
    ("subagente_invalido", "Subagentes declarativos (sub_agents/*/AGENT.md) con errores"),
    ("handoff_suelto", "Handoffs fuera de la memoria del proyecto"),
    ("basura", "Restos de descargas de agentes"),
    ("credenciales", "Archivos que por el nombre pueden ser credenciales (no se han abierto)"),
]

# Lo que deja «gws … --params '{"alt":"media"}'» sin -o en la carpeta actual (no los iconos «download.svg»).
_BASURA = re.compile(r"^download(\.(bin|txt|html?|json|dat))?$", re.IGNORECASE)
# Por el nombre y la extensión de un archivo de configuración; un PDF que diga «secret» en el título no cuenta.
_CREDENCIALES = re.compile(
    r"^\.env(\..+)?$|^id_(rsa|ed25519)$|\.(pem|p12|pfx)$|"
    r"(creds?|credentials?|client[_-]?secrets?|secrets?|service[_-]?account|oauth)"
    r"[^/]*\.(json|txt|ya?ml|env|key|cfg|ini|toml|conf)$|"
    r"[_.-](creds?|credentials?|client[_-]?secrets?|secrets?)[_.-]?[^/]*\.(json|txt|ya?ml|env|key|cfg|ini|toml|conf)$",
    re.IGNORECASE,
)
_ENLACE = re.compile(r"\[[^\]\n]*\]\((<[^>\n]+>|[^)\s\n]+)(?:\s+\"[^\"\n]*\")?\)")
_SALTAR = {".git", "node_modules", "__pycache__", ".venv", "venv", "sub_agents"}


@dataclass
class Hallazgo:
    tipo: str
    proyecto: str
    ruta: str
    detalle: str = ""


_CODIGO = re.compile(r"```.*?```|`[^`\n]*`", re.DOTALL)


def _enlaces_rotos(archivo: str) -> List[str]:
    # Los ejemplos dentro de bloques de código no son enlaces de verdad.
    texto = _CODIGO.sub("", leer_texto(archivo) or "")
    base = os.path.dirname(archivo)
    rotos = []
    for m in _ENLACE.finditer(texto):
        destino = m.group(1).strip("<>")
        if re.match(r"^[a-z][a-z0-9+.-]*:", destino, re.IGNORECASE) or destino.startswith("#"):
            continue  # http:, mailto:, anclas…
        destino = urllib.parse.unquote(destino.split("#", 1)[0].split("?", 1)[0])
        if not destino:
            continue
        objetivo = destino if os.path.isabs(destino) else os.path.join(base, destino)
        if not os.path.exists(os.path.expanduser(objetivo)):
            rotos.append(destino)
    return rotos


def _es_trabajo(mapa: Mapa, proyecto: Proyecto, d: str, nivel: int, nombres: set,
                sesiones: set) -> Optional[str]:
    if nivel == 0:
        return "raíz del proyecto"
    if proyecto.solo_raiz:
        return None                 # el proyecto pide AGENTS.md solo en la raíz (proyectos.json)
    if nivel == 1:
        return "primer nivel"
    if claude.nombre_proyecto(d) in sesiones:
        return "has abierto Claude aquí"
    if "CLAUDE.md" in nombres or "GEMINI.md" in nombres:
        return "tiene CLAUDE.md"
    if any(n.startswith("HANDOFF") and n.endswith(".md") for n in nombres):
        return "tiene un handoff"
    if ".gemini" in nombres and os.path.isfile(os.path.join(d, ".gemini", "protocolo-cerebro.md")):
        return "era un ancla de la Mac (.gemini)"
    patron = mapa.casa_trabajo(proyecto, os.path.relpath(d, proyecto.raiz))
    if patron:
        return f"patrón «{patron}»"
    return None


def revisar_proyecto(mapa: Mapa, proyecto: Proyecto, sesiones: set) -> Tuple[List[Hallazgo], Dict[str, int]]:
    hallazgos: List[Hallazgo] = []
    cuenta = {"carpetas": 0, "trabajo": 0, "con_agents": 0}
    if not proyecto.montado:
        return hallazgos, cuenta
    raiz = proyecto.raiz
    memoria_handoffs = os.path.join(proyecto.memoria or "", "handoffs")
    nombre_p = proyecto.nombre

    def h(tipo: str, ruta: str, detalle: str = "") -> None:
        hallazgos.append(Hallazgo(tipo, nombre_p, ruta, detalle))

    # (carpeta, nivel, dentro de material, hay CLAUDE.md en una carpeta de arriba dentro del proyecto)
    pila: List[Tuple[str, int, bool, bool]] = [(raiz, 0, False, False)]
    while pila:
        d, nivel, material, claude_arriba = pila.pop()
        entradas = listar(d)
        nombres = {e.name for e in entradas}
        cuenta["carpetas"] += 1
        tiene_claude = "CLAUDE.md" in nombres
        tiene_agents = "AGENTS.md" in nombres

        if not material:
            motivo = _es_trabajo(mapa, proyecto, d, nivel, nombres, sesiones)
            if motivo:
                cuenta["trabajo"] += 1
                if tiene_agents:
                    cuenta["con_agents"] += 1
                elif not (tiene_claude and not _es_puntero(d)):
                    h("sin_agents", d, motivo)

        # Dentro de archivo, plantillas o material no trabaja nadie: sus instrucciones no se revisan.
        n = instrucciones.nivel(d) if (tiene_agents or tiene_claude) and not material else None
        if n:
            if n.agents is not None and n.agents > instrucciones.LIMITE_AGY:
                h("grande", os.path.join(d, "AGENTS.md"), tam(n.agents))
            if n.claude is not None and not n.claude_puntero and n.claude > instrucciones.LIMITE_AGY:
                h("grande", os.path.join(d, "CLAUDE.md"), tam(n.claude))
            if n.claude is not None and not n.claude_puntero:
                h("claude_no_puntero" if n.agents is not None else "solo_claude",
                  os.path.join(d, "CLAUDE.md"), tam(n.claude))
            if n.claude is not None and n.claude_puntero and n.agents is None:
                h("puntero_huerfano", os.path.join(d, "CLAUDE.md"))
            if n.agents is not None and n.claude is None:
                h("sin_puntero", os.path.join(d, "AGENTS.md"),
                  "bajo un CLAUDE.md: Claude no lo carga" if claude_arriba else "")
            if n.borrador:
                h("borrador", os.path.join(d, "AGENTS.md"))
            for archivo in ("AGENTS.md", "CLAUDE.md"):
                ruta = os.path.join(d, archivo)
                if archivo == "CLAUDE.md" and (n.claude is None or n.claude_puntero):
                    continue
                if archivo == "AGENTS.md" and n.agents is None:
                    continue
                for roto in _enlaces_rotos(ruta):
                    h("enlace_roto", ruta, roto)

        muerto = os.path.join(d, ".gemini", "protocolo-cerebro.md")
        if ".gemini" in nombres and os.path.isfile(muerto) and not proyecto.se_conserva(muerto):
            h("protocolo_cerebro", muerto)

        if not material:
            dir_skills = os.path.join(d, ".claude", "skills")
            if os.path.isdir(dir_skills):
                texto_ao = (leer_texto(os.path.join(d, "AGENTS.md")) or "") if tiene_agents else ""
                ps, _ = validar.check_skills(dir_skills, surface.get_surface("claude"), always_on_text=texto_ao)
                for p in ps:
                    if p.nivel == "error":
                        h("skill_invalida", p.ruta, p.mensaje)
            dir_sub = os.path.join(d, "sub_agents")
            if "sub_agents" in nombres and os.path.isdir(dir_sub):
                ps, _ = validar.check_subagents(dir_sub, surface.get_surface("claude"))
                for p in ps:
                    if p.nivel == "error":
                        h("subagente_invalido", p.ruta, p.mensaje)

        for e in entradas:
            nombre = e.name
            try:
                es_archivo = e.is_file(follow_symlinks=False)
                es_carpeta = e.is_dir(follow_symlinks=False)
            except OSError:
                continue
            if es_archivo:
                if _BASURA.match(nombre):
                    h("basura", e.path)
                elif _CREDENCIALES.search(nombre):
                    h("credenciales", e.path)
                elif nombre.startswith("HANDOFF") and nombre.endswith(".md") and \
                        os.path.dirname(e.path) != memoria_handoffs:
                    h("handoff_suelto", e.path)
            elif es_carpeta and nombre not in _SALTAR and not nombre.startswith("."):
                pila.append((e.path, nivel + 1, material or mapa.es_material(nombre),
                             claude_arriba or tiene_claude))
    return hallazgos, cuenta


def _es_puntero(d: str) -> bool:
    return instrucciones.es_puntero(leer_texto(os.path.join(d, "CLAUDE.md"), 4096))


def revisar(maquina: Maquina, mapa: Optional[Mapa] = None, solo: Optional[str] = None) -> Dict[str, object]:
    mapa = mapa or Mapa(maquina)
    sesiones = claude.sesiones()
    todos: List[Hallazgo] = []
    cuentas: Dict[str, Dict[str, int]] = {}
    for p in mapa.proyectos():
        if solo and p.nombre.casefold() != solo.casefold():
            continue
        hs, c = revisar_proyecto(mapa, p, sesiones)
        if p.montado:
            cuentas[p.nombre] = c
        todos += hs
    # Handoffs que se quedaron en el home (fuera de la Drive).
    if not solo:
        for base in (home(), os.path.join(home(), "dev")):
            for e in listar(base):
                if e.name.startswith(".") or not e.is_dir():
                    continue
                for f in listar(e.path):
                    if f.name.startswith("HANDOFF") and f.name.endswith(".md"):
                        todos.append(Hallazgo("handoff_suelto", "home", f.path, "fuera de la Drive"))
    return {"hallazgos": todos, "cuentas": cuentas, "drive": maquina.drive_montada()}


def _relativa(maquina: Maquina, ruta: str) -> str:
    for base in (maquina.compartidas, maquina.drive):
        if base and ruta.startswith(base.rstrip(os.sep) + os.sep):
            return ruta[len(base.rstrip(os.sep)) + 1:]
    return bonita(ruta)


def texto(maquina: Maquina, resultado: Dict[str, object]) -> str:
    s: List[str] = []
    if not resultado["drive"]:
        return "La Drive no está montada en esta máquina: no hay nada que revisar."
    s.append("Proyectos:")
    for nombre, c in resultado["cuentas"].items():
        s.append(f"  {nombre}: {c['carpetas']} carpetas · {c['trabajo']} de trabajo · {c['con_agents']} con AGENTS.md")
    hallazgos: List[Hallazgo] = resultado["hallazgos"]
    total = 0
    for tipo, titulo in TIPOS:
        de_tipo = [x for x in hallazgos if x.tipo == tipo]
        if not de_tipo:
            continue
        total += len(de_tipo)
        s.append("")
        s.append(f"{titulo} ({len(de_tipo)}):")
        for x in sorted(de_tipo, key=lambda x: x.ruta):
            detalle = f"  — {x.detalle}" if x.detalle else ""
            s.append(f"  ✗ {_relativa(maquina, x.ruta)}{detalle}")
    s.append("")
    s.append("Todo en orden." if total == 0 else f"{total} cosas que arreglar.")
    return "\n".join(s)


def a_json(resultado: Dict[str, object]) -> Dict[str, object]:
    return {
        "drive": resultado["drive"],
        "cuentas": resultado["cuentas"],
        "hallazgos": [x.__dict__ for x in resultado["hallazgos"]],
    }
