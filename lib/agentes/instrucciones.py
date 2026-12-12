"""La cascada de instrucciones de una carpeta y lo que ve de ella cada agente.

Cada agente lee distinto (comprobado en sus documentaciones, octubre de 2026):
- Claude Code: los CLAUDE.md de la carpeta y de todas las de arriba. Un CLAUDE.md puntero («@AGENTS.md»)
  carga su AGENTS.md. Un AGENTS.md suelto solo se lee en el modo «claude-md-and-agents-md», o en el modo
  por defecto si no hay ningún CLAUDE.md en la carpeta ni encima.
- agy: AGENTS.md y GEMINI.md desde la carpeta hasta la raíz del repo git. Sin git (la Drive), solo los
  de la carpeta. Corta cada archivo a 24.000 bytes.
- Codex: desde su raíz de proyecto hasta la carpeta, uno por nivel (AGENTS.override.md, AGENTS.md o los
  de project_doc_fallback_filenames), y deja de añadir cuando la suma pasa de project_doc_max_bytes
  (32 KiB por defecto). La raíz es la carpeta más cercana con alguna marca de project_root_markers (por
  defecto .git; sin marca, solo la carpeta). El kit pone como marcas «memoria/MEMORY.md» y
  `.claude/memory/MEMORY.md`, así que en la Drive la raíz es la de la Unidad (comprobado en Codex 0.163).
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass
from typing import Dict, List, Optional, Sequence, Tuple

from .util import ancestros, home, leer_texto, tamano

LIMITE_AGY = 24_000
LIMITE_CODEX = 32 * 1024
MARCA_BORRADOR = "<!-- agentes:borrador -->"
_PUNTERO = re.compile(r"@(\./)?AGENTS\.md")


@dataclass
class Nivel:
    dir: str
    agents: Optional[int]
    claude: Optional[int]
    claude_puntero: bool
    claude_punto: Optional[int]     # .claude/CLAUDE.md
    claude_local: Optional[int]     # CLAUDE.local.md
    gemini: Optional[int]
    override: Optional[int]         # AGENTS.override.md (solo Codex)
    borrador: bool

    @property
    def vacio(self) -> bool:
        return all(x is None for x in (self.agents, self.claude, self.claude_punto, self.claude_local,
                                       self.gemini, self.override))

    @property
    def algun_claude(self) -> bool:
        return any(x is not None for x in (self.claude, self.claude_punto, self.claude_local))


def es_puntero(texto: Optional[str]) -> bool:
    """¿El CLAUDE.md solo importa el AGENTS.md de su carpeta? (títulos y comentarios aparte)"""
    if not texto:
        return False
    utiles = []
    for linea in texto.splitlines():
        linea = linea.strip()
        if not linea or linea.startswith("#") or (linea.startswith("<!--") and linea.endswith("-->")):
            continue
        utiles.append(linea)
    return bool(utiles) and all(_PUNTERO.fullmatch(x) for x in utiles)


def nivel(d: str) -> Nivel:
    agents = tamano(os.path.join(d, "AGENTS.md"))
    claude = tamano(os.path.join(d, "CLAUDE.md"))
    puntero = False
    if claude is not None and claude <= 4096:
        puntero = es_puntero(leer_texto(os.path.join(d, "CLAUDE.md")))
    borrador = False
    if agents is not None:
        cabeza = leer_texto(os.path.join(d, "AGENTS.md"), 4096) or ""
        borrador = MARCA_BORRADOR in cabeza
    # ~/.claude/CLAUDE.md es la memoria de usuario, no un CLAUDE.md de proyecto en el home.
    punto = None if d == home() else tamano(os.path.join(d, ".claude", "CLAUDE.md"))
    return Nivel(
        dir=d,
        agents=agents,
        claude=claude,
        claude_puntero=puntero,
        claude_punto=punto,
        claude_local=tamano(os.path.join(d, "CLAUDE.local.md")),
        gemini=tamano(os.path.join(d, "GEMINI.md")),
        override=tamano(os.path.join(d, "AGENTS.override.md")),
        borrador=borrador,
    )


def cadena(ruta: str) -> List[Nivel]:
    """Un Nivel por cada carpeta, de la raíz del sistema a «ruta»."""
    return [nivel(d) for d in ancestros(ruta)]


# Cada vista devuelve, por carpeta de la cadena, lo que carga ese agente: [(archivo, estado)], con
# estado «carga», «carga (por el puntero)», «cortado» (agy: a 24 KB; Codex: no cabe entero),
# «fuera» (no llega) o «no».
Vista = Dict[str, List[Tuple[str, str]]]


def vista_claude(niveles: Sequence[Nivel], modo: str) -> Vista:
    hay_claude = any(n.algun_claude for n in niveles)
    v: Vista = {}
    for n in niveles:
        filas: List[Tuple[str, str]] = []
        if modo == "managed-only":
            v[n.dir] = [(f, "no") for f in ("CLAUDE.md", "AGENTS.md") if getattr(n, f[:-3].lower()) is not None]
            continue
        if n.claude is not None:
            filas.append(("CLAUDE.md", "carga"))
        if n.claude_punto is not None:
            filas.append((".claude/CLAUDE.md", "carga"))
        if n.claude_local is not None:
            filas.append(("CLAUDE.local.md", "carga"))
        if n.agents is not None:
            if n.claude is not None and n.claude_puntero:
                filas.append(("AGENTS.md", "carga (por el puntero)"))
            elif modo == "claude-md-and-agents-md":
                filas.append(("AGENTS.md", "carga"))
            elif modo == "claude-md-or-agents-md" and not hay_claude:
                filas.append(("AGENTS.md", "carga"))
            else:
                filas.append(("AGENTS.md", "no"))
        if filas:
            v[n.dir] = filas
    return v


def vista_agy(niveles: Sequence[Nivel], ruta: str, git: Optional[str], por_hook: bool = False) -> Vista:
    desde = git or ruta
    v: Vista = {}
    for n in niveles:
        alcanza = n.dir == ruta or (git is not None and _bajo(n.dir, desde) and _bajo(ruta, n.dir))
        filas: List[Tuple[str, str]] = []
        for nombre, t in (("AGENTS.md", n.agents), ("GEMINI.md", n.gemini)):
            if t is None:
                continue
            if alcanza:
                filas.append((nombre, "cortado" if t > LIMITE_AGY else "carga"))
            elif por_hook:
                filas.append((nombre, "por el hook"))
            else:
                filas.append((nombre, "no"))
        if n.claude is not None and not n.claude_puntero:
            filas.append(("CLAUDE.md", "no"))
        if filas:
            v[n.dir] = filas
    return v


def archivo_codex(n: Nivel, alternativos: Sequence[str] = ()) -> Optional[Tuple[str, int]]:
    """El archivo que lee Codex en la carpeta de «n», uno por nivel, con su tamaño: AGENTS.override.md, AGENTS.md o el
    primero de project_doc_fallback_filenames, el primero que no esté vacío. None si no hay ninguno."""
    for nombre, t in (("AGENTS.override.md", n.override), ("AGENTS.md", n.agents)):
        if t is not None and t > 0:
            return nombre, t
    for alt in alternativos:
        t = tamano(os.path.join(n.dir, alt))
        if t:
            return alt, t
    return None


def vista_codex(niveles: Sequence[Nivel], ruta: str, raiz: Optional[str], max_bytes: int = LIMITE_CODEX,
                alternativos: Sequence[str] = (), por_hook: bool = False) -> Vista:
    """«raiz» es la raíz de proyecto de Codex (raiz_codex); None: solo la carpeta."""
    desde = raiz or ruta
    v: Vista = {}
    usado = 0
    for n in niveles:
        alcanza = _bajo(n.dir, desde) and _bajo(ruta, n.dir)
        candidato = archivo_codex(n, alternativos)
        extra = [("CLAUDE.md", "no")] if (n.claude is not None and not n.claude_puntero and
                                          (candidato is None or candidato[0] != "CLAUDE.md")) else []
        if candidato is None:
            if extra:
                v[n.dir] = extra
            continue
        nombre, t = candidato
        if not alcanza:
            v[n.dir] = [(nombre, "por el hook" if por_hook else "no")] + extra
            continue
        if usado >= max_bytes:
            v[n.dir] = [(nombre, "fuera")] + extra
        elif usado + t > max_bytes:
            v[n.dir] = [(nombre, "cortado")] + extra
        else:
            v[n.dir] = [(nombre, "carga")] + extra
        usado += t
    return v


def _bajo(ruta: str, raiz: str) -> bool:
    raiz = raiz.rstrip(os.sep) or os.sep
    return ruta == raiz or ruta.startswith(raiz + os.sep) or raiz == os.sep


def raiz_codex(ruta: str, marcadores: Sequence[str]) -> Optional[str]:
    """La raíz de proyecto de Codex: la carpeta más cercana hacia arriba (la propia incluida) en la que
    existe alguna marca (archivo o carpeta; una marca puede ser una ruta como «memoria/MEMORY.md»)."""
    if not marcadores:
        return None
    for d in reversed(ancestros(ruta)):
        if any(os.path.exists(os.path.join(d, m)) for m in marcadores):
            return d
    return None


def config_codex() -> Dict[str, object]:
    """project_doc_max_bytes, project_doc_fallback_filenames y project_root_markers de
    ~/.codex/config.toml: con tomllib si lo hay; si no (el Python de la Mac), con expresiones."""
    ruta = os.path.join(os.environ.get("CODEX_HOME") or os.path.expanduser("~/.codex"), "config.toml")
    texto = leer_texto(ruta) or ""
    salida: Dict[str, object] = {"max_bytes": LIMITE_CODEX, "alternativos": [], "marcadores": [".git"]}
    try:
        import tomllib
    except ImportError:
        tomllib = None
    if tomllib is not None:
        try:
            datos = tomllib.loads(texto)
        except ValueError:
            return salida
        if isinstance(datos.get("project_doc_max_bytes"), int):
            salida["max_bytes"] = datos["project_doc_max_bytes"]
        for clave, campo in (("project_doc_fallback_filenames", "alternativos"), ("project_root_markers", "marcadores")):
            if isinstance(datos.get(clave), list):
                salida[campo] = [x for x in datos[clave] if isinstance(x, str)]
        return salida
    m = re.search(r"^\s*project_doc_max_bytes\s*=\s*(\d+)", texto, re.MULTILINE)
    if m:
        salida["max_bytes"] = int(m.group(1))
    for clave, campo in (("project_doc_fallback_filenames", "alternativos"), ("project_root_markers", "marcadores")):
        m = re.search(rf"^\s*{clave}\s*=\s*\[([^\]]*)\]", texto, re.MULTILINE)
        if m:
            salida[campo] = re.findall(r'"([^"]+)"', m.group(1))
    return salida
