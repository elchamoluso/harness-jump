"""«agentes iniciar <ruta>»: una carpeta de trabajo con su AGENTS.md y su CLAUDE.md puntero (fase 7).

- Si la carpeta no existe, la crea.
- Si no tiene AGENTS.md:
  - con un CLAUDE.md que no es puntero, ese contenido pasa tal cual a AGENTS.md y el CLAUDE.md queda de puntero;
  - si no, deja un borrador (plantillas/carpeta.md) con la marca agentes:borrador, que completa el primer agente
    que trabaje en ella.
- Si tiene AGENTS.md y le falta el CLAUDE.md, pone el puntero.
- Registra en Claude los MCP del catálogo que valen ahí y le faltan.

Nunca pisa nada: si hay un AGENTS.md y un CLAUDE.md completo, los deja y avisa (se funden a mano).
"""

from __future__ import annotations

import datetime
import os
from dataclasses import dataclass, field
from typing import List, Optional

from . import KIT, claude, instalar, mcp
from .instrucciones import es_puntero
from .maquina import Maquina
from .proyectos import Mapa
from .util import leer_texto, listar

PUNTERO = "# Puntero — la fuente de verdad es AGENTS.md (estándar abierto)\n@AGENTS.md\n"
OCULTOS = {"AGENTS.md", "CLAUDE.md", "desktop.ini", "Thumbs.db"}


@dataclass
class Resultado:
    ruta: str
    hechos: List[str] = field(default_factory=list)
    avisos: List[str] = field(default_factory=list)


def contenido_de(ruta: str, maximo: int = 25) -> str:
    """La tabla «Qué hay» del borrador: lo que hay en la carpeta, sin describir (eso lo hace el agente)."""
    entradas = [e for e in listar(ruta) if not e.name.startswith(".") and e.name not in OCULTOS]
    entradas.sort(key=lambda e: (not e.is_dir(), e.name.casefold()))
    if not entradas:
        return "(Vacía por ahora.)"
    filas = ["| Archivo o carpeta | Qué es |", "|---|---|"]
    filas += [f"| `{e.name}{'/' if e.is_dir() else ''}` | |" for e in entradas[:maximo]]
    if len(entradas) > maximo:
        filas.append(f"| … y {len(entradas) - maximo} más | |")
    return "\n".join(filas)


def borrador(ruta: str, hoy: Optional[datetime.date] = None) -> str:
    plantilla = leer_texto(os.path.join(KIT, "plantillas", "carpeta.md")) or ""
    return plantilla.format(titulo=os.path.basename(ruta.rstrip(os.sep)), fecha=(hoy or datetime.date.today()).isoformat(),
                            contenido=contenido_de(ruta))


def _escribir(ruta: str, texto: str) -> None:
    with open(ruta, "w", encoding="utf-8") as fh:
        fh.write(texto)


def poner_puntero(carpeta: str) -> bool:
    """El CLAUDE.md puntero junto a un AGENTS.md, si no hay ningún CLAUDE.md. ¿Lo ha puesto?"""
    destino = os.path.join(carpeta, "CLAUDE.md")
    if os.path.exists(destino) or not os.path.isfile(os.path.join(carpeta, "AGENTS.md")):
        return False
    _escribir(destino, PUNTERO)
    return True


def iniciar(ruta: str, maquina: Maquina, mapa: Optional[Mapa] = None, crear: bool = True,
            mcp_claude: bool = True, forzar: bool = False) -> Resultado:
    mapa = mapa or Mapa(maquina)
    p = os.path.abspath(os.path.expanduser(ruta))
    r = Resultado(p)
    if not os.path.isdir(p):
        if not crear:
            raise ValueError(f"no existe la carpeta {p}")
        u = mapa.resolver(os.path.dirname(p))
        if not u.en_drive or not u.proyecto:
            raise ValueError("no es una carpeta de un proyecto de la Drive")
        os.makedirs(p)
        r.hechos.append("carpeta creada")
    u = mapa.resolver(p)
    if not u.en_drive or not u.proyecto:
        raise ValueError("no es una carpeta de un proyecto de la Drive")
    if mapa.ruta_es_material(u) and not forzar:
        raise ValueError("es una carpeta de material o de archivo: no lleva AGENTS.md (si es de trabajo, --forzar)")
    if u.proyecto.solo_raiz and u.relativa != "" and not forzar:
        raise ValueError(f"«{u.proyecto.nombre}» lleva AGENTS.md solo en la raíz (proyectos.json); con --forzar, aun así")
    p = u.ruta
    agents = os.path.join(p, "AGENTS.md")
    claude_md = os.path.join(p, "CLAUDE.md")
    texto_claude = leer_texto(claude_md)

    if not os.path.exists(agents):
        if texto_claude is not None and not es_puntero(texto_claude):
            _escribir(agents, texto_claude)
            if leer_texto(agents) != texto_claude:
                raise RuntimeError("no pude copiar el CLAUDE.md a AGENTS.md; no toco el CLAUDE.md")
            _escribir(claude_md, PUNTERO)
            r.hechos.append("CLAUDE.md → AGENTS.md (mismo contenido) y el CLAUDE.md, de puntero")
        else:
            _escribir(agents, borrador(p))
            r.hechos.append("AGENTS.md (borrador)")
            if texto_claude is None:
                _escribir(claude_md, PUNTERO)
                r.hechos.append("CLAUDE.md puntero")
    elif texto_claude is None:
        _escribir(claude_md, PUNTERO)
        r.hechos.append("CLAUDE.md puntero")
    elif not es_puntero(texto_claude):
        r.avisos.append("tiene AGENTS.md y un CLAUDE.md completo: fúndelos a mano y deja el CLAUDE.md de puntero")

    if mcp_claude and instalar.aqui("claude", maquina):      # sin Claude Code, no hay a quién registrárselos
        locales = set(((claude.proyectos_json().get(p) or {}).get("mcpServers")) or {})
        registrados = []
        for s in mcp.para("claude", mcp.cargar(maquina)):
            if s.es_global or not s.vale_en(p, maquina.compartidas):
                continue
            if s.nombre in locales or mcp._en_mcp_json(p, s.nombre):
                continue
            resultado = mcp.registrar_claude(s, [p])
            for _, bien, mensaje in resultado:
                (r.hechos if bien else r.avisos).append(f"MCP {s.nombre}: {mensaje}" if not bien else f"MCP {s.nombre} en Claude")
            if any(bien for _, bien, _ in resultado):
                registrados.append(s)
        for orden, bien, _, ultima in mcp.despues_claude(registrados):
            (r.hechos if bien else r.avisos).append(f"{mcp.corta(orden)}: {ultima}")
    return r
