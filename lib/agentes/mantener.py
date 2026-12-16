"""«agentes mantener»: lo que hace el temporizador agentes-mantener (systemd de usuario, cada 2 h y al arrancar).

En la Drive, solo la máquina mantenedora («mantenedora|si» en maquina.conf):
- un borrador de AGENTS.md, con su puntero, en cada carpeta de trabajo nueva que no lo tenga;
- el CLAUDE.md puntero junto a cada AGENTS.md que no lo tenga;
- Cerebro/handoffs.md, el índice de los handoffs abiertos de todos los proyectos;
- lo que completa el registro de los MCP de Claude («despues» en Cerebro/mcp.json, p. ej. activar plugins
  de proyecto en esas carpetas), en cada vuelta.

En esta máquina, todas:
- la memoria de Claude de cada carpeta, enlazada a la de su proyecto;
- los MCP de Claude que falten en las carpetas de su alcance (con «mcp_claude|manual», solo avisa);
- «agentes sincronizar» (reglas, hooks, skills, Codex y agy);
- una copia diaria del Cerebro en ~/.local/share/agentes/cerebro/ (se quedan las 30 últimas).

Un CLAUDE.md completo sin AGENTS.md no se convierte solo: sale en el informe, y lo pasa «agentes iniciar».
"""

from __future__ import annotations

import datetime
import os
import tarfile
import time
from typing import List, Optional, Tuple

from . import generar, iniciar, instalar, ledger, mcp, memoria, revisar, runmark
from .maquina import Maquina
from .proyectos import Mapa
from .util import leer_texto

COPIAS = "~/.local/share/agentes/cerebro"
CUANTAS_COPIAS = 30
RESPALDO_MEMORIA = "~/.claude/backups/memorias-retiradas"


def _rel(maquina: Maquina, ruta: str) -> str:
    for base in (maquina.compartidas, maquina.drive):
        b = (base or "").rstrip(os.sep)
        if b and ruta.startswith(b + os.sep):
            return ruta[len(b) + 1:]
    return ruta


def indice_handoffs(maquina: Maquina, mapa: Mapa) -> str:
    s = ["# Handoffs abiertos", "",
         "> GENERADO por «agentes mantener» (harness-jump): no lo edites. Cada handoff vive en",
         "> `<Proyecto>/memoria/handoffs/`; se continúa solo el que el usuario nombre.", ""]
    alguno = False
    for p in sorted(mapa.proyectos(), key=lambda p: p.nombre.casefold()):
        if p.memoria_de:      # memoria prestada («@<Proyecto>»): sus handoffs salen con su dueño, una sola vez
            continue
        hs = memoria.handoffs(p.memoria) if p.memoria else []
        if not hs:
            continue
        alguno = True
        s.append(f"## {p.nombre}")
        for nombre, cabeza in hs:
            ruta = os.path.join(p.memoria, "handoffs", nombre)
            enlace = os.path.relpath(ruta, maquina.cerebro) if maquina.cerebro else ruta
            s.append(f"- [{nombre}]({enlace.replace(' ', '%20')})" + (f" — {cabeza}" if cabeza else ""))
        s.append("")
    if not alguno:
        s.append("Ninguno abierto.")
    return "\n".join(s).rstrip() + "\n"


def copia_cerebro(maquina: Maquina, hoy: Optional[datetime.date] = None) -> Optional[str]:
    """Una copia por día; devuelve la ruta si la ha hecho."""
    if not maquina.cerebro or not os.path.isdir(maquina.cerebro):
        return None
    destino = os.path.expanduser(COPIAS)
    os.makedirs(destino, exist_ok=True)
    archivo = os.path.join(destino, f"{(hoy or datetime.date.today()).isoformat()}.tar.gz")
    if os.path.exists(archivo):
        return None
    tmp = archivo + ".tmp"
    try:
        with tarfile.open(tmp, "w:gz") as tar:
            tar.add(maquina.cerebro, arcname="Cerebro")
    except BaseException:
        if os.path.exists(tmp):
            os.remove(tmp)      # una copia a medias no sirve: se reintenta en la siguiente vuelta
        raise
    os.replace(tmp, archivo)
    viejas = sorted(f for f in os.listdir(destino) if f.endswith(".tar.gz"))
    for f in viejas[:-CUANTAS_COPIAS]:
        os.remove(os.path.join(destino, f))
    return archivo


def mantener(maquina: Maquina, ensayo: bool = False) -> Tuple[List[str], int]:
    t0 = time.monotonic()
    s: List[str] = []
    fallos = 0
    mapa = Mapa(maquina)

    def hecho(texto: str) -> None:
        s.append(("~ " if ensayo else "✓ ") + texto)

    def fallo(texto: str) -> None:
        nonlocal fallos
        fallos += 1
        s.append("✗ " + texto)

    # ---- La Drive (solo la mantenedora). Si no responde, se dice primero, con quién la retiene.
    aviso = maquina.aviso_drive()
    if aviso:
        fallo(aviso)
    if maquina.mantenedora and maquina.drive_montada():
        r = revisar.revisar(maquina, mapa)
        for h in r["hallazgos"]:
            if h.tipo == "sin_agents":
                if ensayo:
                    hecho(f"{_rel(maquina, h.ruta)}: borrador de AGENTS.md")
                    continue
                try:
                    res = iniciar.iniciar(h.ruta, maquina, mapa, crear=False, mcp_claude=False)
                    hecho(f"{_rel(maquina, h.ruta)}: {', '.join(res.hechos) or 'nada'}")
                except (OSError, ValueError, RuntimeError) as e:
                    fallo(f"{_rel(maquina, h.ruta)}: {e}")
            elif h.tipo == "sin_puntero":
                carpeta = os.path.dirname(h.ruta)
                if ensayo:
                    hecho(f"{_rel(maquina, carpeta)}: CLAUDE.md puntero")
                elif iniciar.poner_puntero(carpeta):
                    hecho(f"{_rel(maquina, carpeta)}: CLAUDE.md puntero")
            elif h.tipo == "solo_claude":
                s.append(f"· {_rel(maquina, h.ruta)}: CLAUDE.md sin AGENTS.md («agentes iniciar <carpeta>» lo pasa)")
        if maquina.cerebro and os.path.isdir(maquina.cerebro):
            ruta = os.path.join(maquina.cerebro, "handoffs.md")
            texto = indice_handoffs(maquina, mapa)
            if leer_texto(ruta) != texto:
                if not ensayo:
                    runmark.atomic_write_text(ruta, texto)
                hecho("Cerebro/handoffs.md al día")
    elif not maquina.mantenedora:
        s.append("· esta máquina no mantiene la Drive (mantenedora|no): solo lo local")

    # ---- Esta máquina.
    for e in memoria.plan_enlaces(mapa):
        if e.estado in ("ya enlazada", "sin proyecto", "otro enlace") or not os.path.isdir(e.destino):
            continue
        if ensayo:
            hecho(f"memoria de Claude {os.path.basename(e.carpeta)} → {_rel(maquina, e.destino)}")
            continue
        try:
            memoria.enlazar(e, os.path.expanduser(RESPALDO_MEMORIA))
            hecho(f"memoria de Claude {os.path.basename(e.carpeta)} → {_rel(maquina, e.destino)}")
        except OSError as err:
            fallo(f"memoria de Claude {os.path.basename(e.carpeta)}: {err}")
    for srv, carpetas in mcp.huecos_claude(maquina) if instalar.aqui("claude", maquina) else []:
        if not maquina.mcp_auto:
            s.append(f"· MCP {srv.nombre} en Claude: falta en {len(carpetas)} carpeta(s); con mcp_claude|manual no se "
                     "registra solo («agentes mcp claude --aplicar», con el OK del usuario)")
            continue
        if ensayo:
            hecho(f"MCP {srv.nombre} en Claude: {len(carpetas)} carpeta(s)")
            continue
        for donde, bien, mensaje in mcp.registrar_claude(srv, carpetas):
            (hecho if bien else fallo)(f"MCP {srv.nombre} en Claude ({_rel(maquina, donde)}): {mensaje}")
    # Lo que completa el registro escribe en la Drive (los .claude/settings.json de proyecto): solo la
    # mantenedora. Va en cada vuelta, no solo tras registrar aquí, porque una carpeta también se registra a mano.
    if maquina.mantenedora and maquina.drive_montada():
        con_despues = [x for x in mcp.para("claude", mcp.cargar(maquina)) if x.despues]
        if ensayo:
            for orden in sorted({x.despues for x in con_despues}):
                hecho(f"lanzaría «{mcp.corta(orden)}»")
        else:
            for orden, bien, algo, ultima in mcp.despues_claude(con_despues):
                if algo or not bien:
                    (hecho if bien else fallo)(f"{mcp.corta(orden)}: {ultima}")
    for que, ruta, aplicar in instalar.planear(maquina):
        if ensayo:
            hecho(que)
            continue
        try:
            aplicar()
            hecho(que)
        except (OSError, RuntimeError) as err:
            fallo(f"{que}: {err}")
    for c in generar.planear(maquina):
        if c.error:
            fallo(f"{c.agente}: {c.error}")
        elif c.cambia:
            if not ensayo:
                generar.escribir(c)
            hecho(f"reglas de {c.agente} regeneradas desde el Cerebro")
    if not ensayo:
        try:
            copia = copia_cerebro(maquina)
            if copia:
                hecho(f"copia del Cerebro: {copia.replace(os.path.expanduser('~'), '~')}")
        except (OSError, tarfile.TarError) as err:
            fallo(f"copia del Cerebro: {err}")
    if not ensayo:
        dur_ms = int((time.monotonic() - t0) * 1000)
        ledger.registrar(
            "maintain",
            "error" if fallos else "ok",
            detail=f"{len(s)} línea(s), {fallos} fallo(s)",
            duration_ms=dur_ms,
        )
    return s, fallos
