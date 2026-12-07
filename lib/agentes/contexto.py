"""«agentes contexto»: todo lo que un agente debería saber al abrirse en una carpeta, y lo que falta.

Solo lee. Lo único que lanza es «gcuenta cual <ruta>», que no toca la red ni las credenciales.
"""

from __future__ import annotations

import glob
import os
import shutil
import subprocess
from typing import Dict, List, Optional

from . import claude, instrucciones, memoria
from .maquina import Maquina
from .proyectos import Mapa, Ubicacion
from .util import bonita, edad_de, leer_json, leer_texto, listar, nfc, tam, tamano

GRAFOS_CONF = "~/.config/graphify-global/proyectos.conf"
GRAFOS_DATOS = "~/.local/share/graphify-global"
GRAFOS_CACHE = "~/.cache/graphify-global"


# ---------------------------------------------------------------------- piezas

def cuenta(ruta: str) -> Optional[str]:
    """La cuenta Google que usarían gws, gcloud y clasp en esa carpeta (kit gws-cuentas)."""
    if not shutil.which("gcuenta"):
        return None
    entorno = dict(os.environ)
    entorno.pop("GCUENTA", None)
    try:
        r = subprocess.run(["gcuenta", "cual", ruta], capture_output=True, text=True, timeout=5,
                           env=entorno, stdin=subprocess.DEVNULL)
    except (OSError, subprocess.SubprocessError):
        return None
    texto = (r.stdout or "").strip().splitlines()
    return texto[0] if r.returncode == 0 and texto else None


def grafo(ruta: str) -> Optional[Dict[str, object]]:
    """El proyecto de graphify-global que contiene la ruta (gana el prefijo más largo), sin lanzar nada."""
    conf = os.path.expanduser(GRAFOS_CONF)
    mejor = None
    for linea in (leer_texto(conf) or "").splitlines():
        campos = linea.strip().split("|")
        if len(campos) < 4 or campos[0] != "proyecto":
            continue
        slug, raiz, tipo = campos[1], os.path.realpath(os.path.expanduser(campos[2])), campos[3]
        if ruta == raiz or ruta.startswith(raiz + os.sep):
            if mejor is None or len(raiz) > len(mejor[1]):
                mejor = (slug, raiz, tipo)
    if not mejor:
        return None
    slug, raiz, tipo = mejor
    if tipo == "drive":
        g = os.path.join(os.path.expanduser(GRAFOS_DATOS), slug, "graphify-out", "graph.json")
    else:
        g = os.path.join(raiz, "graphify-out", "graph.json")
    nodos = None
    estado = leer_texto(os.path.join(os.path.expanduser(GRAFOS_CACHE), f"estado-{slug}"))
    if estado:
        nodos = estado.strip().split("|")[0]
    return {"slug": slug, "raiz": raiz, "tipo": tipo, "grafo": g, "existe": os.path.isfile(g),
            "edad": edad_de(g), "nodos": nodos}


def memoria_de(carpeta: Optional[str]) -> Dict[str, object]:
    info: Dict[str, object] = {"ruta": carpeta, "existe": bool(carpeta) and os.path.isdir(carpeta)}
    if info["existe"]:
        indice = os.path.join(carpeta, "MEMORY.md")
        texto = leer_texto(indice)
        info["indice"] = tamano(indice)
        info["lineas"] = len(texto.splitlines()) if texto is not None else None
        info["notas"] = len(memoria.notas(carpeta))
        info["handoffs"] = [n for n, _ in memoria.handoffs(carpeta)]
    return info


def skills_en(d: str) -> int:
    return sum(1 for e in listar(d) if os.path.isfile(os.path.join(e.path, "SKILL.md")))


def global_de(ruta: str) -> Dict[str, object]:
    t = tamano(ruta)
    cabeza = leer_texto(ruta, 400) or ""
    return {"ruta": ruta, "tam": t, "generado": "GENERADO" in cabeza}


def version_claude() -> Optional[str]:
    b = shutil.which("claude")
    if not b:
        return None
    destino = os.path.realpath(b)
    return os.path.basename(destino) if "/versions/" in destino else "?"


# ---------------------------------------------------------------------- contexto

def calcular(ruta: str, maquina: Maquina, mapa: Optional[Mapa] = None) -> Dict[str, object]:
    mapa = mapa or Mapa(maquina)
    u: Ubicacion = mapa.resolver(ruta)
    p = u.ruta
    niveles = instrucciones.cadena(p)
    ajustes = claude.ajustes_usuario()
    modo = claude.modo_agents_md(ajustes)
    cx = instrucciones.config_codex()
    hooks_agy = leer_texto(os.path.expanduser("~/.gemini/config/hooks.json")) or ""
    hooks_codex = leer_texto(os.path.join(os.environ.get("CODEX_HOME") or os.path.expanduser("~/.codex"),
                                          "hooks.json")) or ""
    raiz_codex = instrucciones.raiz_codex(p, cx["marcadores"])
    vistas = {
        "claude": instrucciones.vista_claude(niveles, modo),
        "agy": instrucciones.vista_agy(niveles, p, u.git, por_hook="agentes hook agy" in hooks_agy),
        "codex": instrucciones.vista_codex(niveles, p, raiz_codex, int(cx["max_bytes"]), cx["alternativos"],
                                           por_hook="agentes hook codex" in hooks_codex),
    }
    proyecto = u.proyecto
    mem_proyecto = memoria_de(proyecto.memoria if proyecto else None)
    mem_comun = memoria_de(mapa.cerebro().memoria)
    mem_claude = claude.estado_memoria(p)

    # Handoffs sueltos (el formato viejo: HANDOFF*.md junto al trabajo), en la cadena del proyecto.
    sueltos: List[str] = []
    if proyecto and proyecto.raiz:
        for n in niveles:
            if n.dir == proyecto.raiz or n.dir.startswith(proyecto.raiz + os.sep):
                sueltos += sorted(glob.glob(os.path.join(glob.escape(n.dir), "HANDOFF*.md")))

    # Skills que ve Claude: las de usuario y las .claude/skills de la cadena (hasta la raíz del repo).
    tope = u.git or "/"
    skills_proyecto = []
    for n in niveles:
        if n.dir == tope or n.dir.startswith(tope.rstrip(os.sep) + os.sep) or tope == "/":
            k = skills_en(os.path.join(n.dir, ".claude", "skills"))
            if k:
                skills_proyecto.append((n.dir, k))

    mcp_json = []
    for n in niveles:
        datos = os.path.join(n.dir, ".mcp.json")
        if os.path.isfile(datos):
            nombres = sorted(((leer_json(datos, {}) or {}).get("mcpServers") or {}).keys())
            mcp_json.append((n.dir, nombres))

    ctx: Dict[str, object] = {
        "ruta": p,
        "maquina": maquina.id,
        "ubicacion": u,
        "proyecto": proyecto,
        "motivo": u.motivo,
        "git": u.git,
        "material": mapa.ruta_es_material(u),
        "cuenta": cuenta(p),
        "grafo": grafo(p),
        "niveles": niveles,
        "vistas": vistas,
        "modo_claude": modo,
        "codex": cx,
        "raiz_codex": raiz_codex,
        "globales": {
            "claude": global_de(os.path.join(claude.dir_claude(), "CLAUDE.md")),
            "agy": global_de(os.path.expanduser("~/.gemini/AGENTS.md")),
            "codex": global_de(os.path.join(os.environ.get("CODEX_HOME") or os.path.expanduser("~/.codex"),
                                            "AGENTS.md")),
        },
        "instalados": {
            "claude": version_claude(),
            "agy": shutil.which("agy"),
            "codex": shutil.which("codex"),
        },
        "memoria": {"proyecto": mem_proyecto, "comun": mem_comun, "claude": mem_claude},
        "handoffs_sueltos": sueltos,
        "skills": {"usuario": skills_en(os.path.join(claude.dir_claude(), "skills")),
                   "proyecto": skills_proyecto},
        "mcp": {"claude_local": claude.mcp_locales(p), "mcp_json": mcp_json},
        "cerebro_existe": bool(maquina.cerebro) and os.path.isdir(maquina.cerebro),
        "base_drive": maquina.compartidas,
    }
    ctx["falta"] = que_falta(ctx, mapa)
    return ctx


def que_falta(ctx: Dict[str, object], mapa: Mapa) -> List[str]:
    falta: List[str] = []
    u: Ubicacion = ctx["ubicacion"]
    p = ctx["ruta"]
    aqui = ctx["niveles"][-1]
    proyecto = ctx["proyecto"]
    if u.en_drive and proyecto and not ctx["material"] and (not proyecto.solo_raiz or u.relativa == ""):
        if aqui.agents is None:
            if aqui.claude is not None and not aqui.claude_puntero:
                falta.append("Esta carpeta tiene CLAUDE.md pero no AGENTS.md: agy y Codex no lo leen.")
            else:
                falta.append("Esta carpeta no tiene AGENTS.md.")
        elif aqui.borrador:
            falta.append("El AGENTS.md de esta carpeta es un borrador: hay que completarlo.")
    for n in ctx["niveles"]:
        for t, nombre in ((n.agents, "AGENTS.md"), (n.claude if not n.claude_puntero else None, "CLAUDE.md")):
            if t is not None and t > instrucciones.LIMITE_AGY:
                falta.append(f"{_etiqueta(ctx, os.path.join(n.dir, nombre))} pesa {tam(t)}: agy solo lee 24 KB.")
        for nombre, estado in ctx["vistas"]["claude"].get(n.dir, []):
            if nombre == "AGENTS.md" and estado == "no":
                falta.append(f"Claude no carga {_etiqueta(ctx, os.path.join(n.dir, nombre))}: le falta su CLAUDE.md puntero.")
        muerto = os.path.join(n.dir, ".gemini", "protocolo-cerebro.md")
        if os.path.isfile(muerto) and not (proyecto and proyecto.se_conserva(muerto)):
            falta.append(f"{_etiqueta(ctx, muerto)} está muerto (agy no lo lee).")
    arriba_agy = [d for d, filas in ctx["vistas"]["agy"].items() if d != p and any(e == "no" for _, e in filas)]
    if arriba_agy:
        falta.append(f"agy no ve los AGENTS.md de {len(arriba_agy)} carpeta(s) de arriba (sin git no sube).")
    arriba_codex = [d for d, filas in ctx["vistas"]["codex"].items() if d != p and any(e == "no" for _, e in filas)]
    if arriba_codex:
        raiz = ctx["raiz_codex"]
        motivo = f"su raíz de proyecto es {_etiqueta(ctx, raiz)}" if raiz else "no encuentra raíz de proyecto"
        falta.append(f"Codex no ve los AGENTS.md de {len(arriba_codex)} carpeta(s) de arriba ({motivo}).")
    if not ctx["cerebro_existe"]:
        falta.append("No existe la Unidad «Cerebro» (fase 2): no hay reglas ni memoria comunes.")
    mp = ctx["memoria"]["proyecto"]
    if proyecto and proyecto.raiz and not mp["existe"]:
        falta.append(f"El proyecto «{proyecto.nombre}» no tiene memoria en {_etiqueta(ctx, proyecto.memoria)} (fase 3).")
    mc = ctx["memoria"]["claude"]
    if proyecto and proyecto.memoria and not (mc.get("symlink")
                                              and nfc(mc.get("destino")) == nfc(os.path.realpath(proyecto.memoria))):
        if mc.get("existe"):
            falta.append("La memoria de Claude aquí es propia de esta carpeta, no la del proyecto.")
    if ctx["handoffs_sueltos"]:
        falta.append(f"Hay {len(ctx['handoffs_sueltos'])} handoff(s) sueltos fuera de la memoria del proyecto.")
    if not ctx["instalados"]["codex"]:
        falta.append("Codex no está instalado en esta máquina.")
    return falta


# ---------------------------------------------------------------------- texto

SIMBOLO = {"carga": "✓", "carga (por el puntero)": "✓ puntero", "cortado": "✂ cortado", "fuera": "✗ no cabe",
           "no": "✗", "por el hook": "✓ hook"}


def _celda(vista: List, nombre: str) -> str:
    for archivo, estado in vista:
        if archivo == nombre:
            return SIMBOLO.get(estado, estado)
    return ""


def texto(ctx: Dict[str, object]) -> str:
    u: Ubicacion = ctx["ubicacion"]
    proyecto = ctx["proyecto"]
    s: List[str] = []
    s.append(f"Carpeta:   {bonita(ctx['ruta'])}")
    s.append(f"Máquina:   {ctx['maquina']}")
    if proyecto:
        donde = bonita(proyecto.raiz) if proyecto.raiz else "no montado en esta máquina"
        s.append(f"Proyecto:  {proyecto.nombre} ({u.motivo}) · raíz {donde}")
    else:
        s.append(f"Proyecto:  ninguno ({u.motivo})")
    if ctx["git"]:
        s.append(f"Repo git:  {bonita(ctx['git'])}")
    if ctx["material"]:
        s.append("Tipo:      carpeta de material o archivo (no lleva AGENTS.md propio)")
    s.append(f"Cuenta:    {ctx['cuenta'] or 'sin gws-cuentas en esta máquina'}")
    g = ctx["grafo"]
    if g:
        estado = f"{g['nodos']} nodos, {g['edad']}" if g["existe"] else "sin construir"
        s.append(f"Grafo:     {g['slug']} ({g['tipo']}) · {estado}")
    else:
        s.append("Grafo:     ninguno")

    s.append("")
    s.append("Instrucciones (de arriba abajo)                     tamaño  Claude     agy        Codex")
    for n in ctx["niveles"]:
        if n.vacio and n.dir != ctx["ruta"]:
            continue
        nombre_dir = _etiqueta(ctx, n.dir)
        archivos = []
        if n.agents is not None:
            archivos.append(("AGENTS.md", n.agents))
        if n.claude is not None and not n.claude_puntero:
            archivos.append(("CLAUDE.md", n.claude))
        if n.gemini is not None:
            archivos.append(("GEMINI.md", n.gemini))
        if not archivos:
            s.append(f"  {_corta(nombre_dir, 40):40s} (sin instrucciones propias)")
            continue
        for archivo, t in archivos:
            etiqueta = _corta(os.path.join(nombre_dir, archivo), 40)
            fila = f"  {etiqueta:40s} {tam(t):>8s} "
            for agente in ("claude", "agy", "codex"):
                fila += f" {_celda(ctx['vistas'][agente].get(n.dir, []), archivo):10s}"
            if n.borrador and archivo == "AGENTS.md":
                fila += " (borrador)"
            s.append(fila.rstrip())
    raiz = ctx["raiz_codex"]
    s.append(f"  (Claude en modo {ctx['modo_claude']}; agy corta cada archivo a 24 KB; Codex carga desde "
             f"{_etiqueta(ctx, raiz) if raiz else 'la carpeta'} y llega a {tam(int(ctx['codex']['max_bytes']))} en total)")

    s.append("")
    s.append("Reglas globales")
    for agente, nombre in (("claude", "Claude"), ("agy", "agy"), ("codex", "Codex")):
        gl = ctx["globales"][agente]
        inst = ctx["instalados"][agente]
        if not inst:
            s.append(f"  {nombre:7s} no instalado")
            continue
        marca = " (generado)" if gl["generado"] else ""
        s.append(f"  {nombre:7s} {bonita(gl['ruta'])} · {tam(gl['tam']) if gl['tam'] is not None else 'no existe'}{marca}")

    s.append("")
    s.append("Memoria")
    mp = ctx["memoria"]["proyecto"]
    prestada = getattr(ctx.get("proyecto"), "memoria_de", None)
    s.append(f"  del proyecto: {_memoria(mp, ctx)}" + (f" · prestada: la de «{prestada}»" if prestada else ""))
    mc = ctx["memoria"]["comun"]
    s.append(f"  común:        {_memoria(mc, ctx)}")
    ml = ctx["memoria"]["claude"]
    if ml.get("symlink"):
        s.append(f"  de Claude:    enlazada a {bonita(ml.get('destino'))}" + (" (ROTA)" if ml.get("roto") else ""))
    elif ml.get("existe"):
        s.append(f"  de Claude:    propia de esta carpeta, {ml.get('notas')} notas ({bonita(ml['ruta'])})")
    else:
        s.append("  de Claude:    ninguna todavía")
    if mp.get("handoffs"):
        s.append(f"  handoffs:     {', '.join(mp['handoffs'])}")
    for h in ctx["handoffs_sueltos"]:
        s.append(f"  handoff suelto: {_etiqueta(ctx, h)}")

    s.append("")
    sk = ctx["skills"]
    extra = "; ".join(f"{_etiqueta(ctx, d)}/.claude/skills ({k})" for d, k in sk["proyecto"])
    s.append(f"Skills de Claude: {sk['usuario']} de usuario" + (f"; {extra}" if extra else ""))
    mcp = ctx["mcp"]
    s.append(f"MCP de Claude aquí: {', '.join(mcp['claude_local']) or 'ninguno local'}")
    for d, nombres in mcp["mcp_json"]:
        s.append(f"  declarados en {_etiqueta(ctx, d)}/.mcp.json: {', '.join(nombres) or '—'}")

    s.append("")
    if ctx["falta"]:
        s.append("Qué falta")
        for f in ctx["falta"]:
            s.append(f"  - {f}")
    else:
        s.append("No falta nada.")
    return "\n".join(s)


def _etiqueta(ctx: Dict[str, object], ruta: Optional[str]) -> str:
    """«Study/Course-1/AGENTS.md» dentro de la Drive; con ~ fuera."""
    if not ruta:
        return "—"
    base = ctx.get("base_drive")
    if base and ruta.startswith(base.rstrip(os.sep) + os.sep):
        return ruta[len(base.rstrip(os.sep)) + 1:]
    return bonita(ruta)


def _memoria(m: Dict[str, object], ctx: Optional[Dict[str, object]] = None) -> str:
    if not m.get("ruta"):
        return "—"
    nombre = _etiqueta(ctx, m["ruta"]) if ctx else bonita(m["ruta"])
    if not m.get("existe"):
        return f"{nombre} (no existe)"
    indice = f"MEMORY.md de {m.get('lineas')} líneas" if m.get("indice") is not None else "sin MEMORY.md"
    return f"{nombre} · {m.get('notas')} notas · {indice}"


def _corta(t: str, n: int) -> str:
    return t if len(t) <= n else "…" + t[-(n - 1):]


def a_json(ctx: Dict[str, object]) -> Dict[str, object]:
    """Versión serializable (para --json y para los hooks)."""
    u: Ubicacion = ctx["ubicacion"]
    proyecto = ctx["proyecto"]
    return {
        "ruta": ctx["ruta"],
        "maquina": ctx["maquina"],
        "proyecto": None if not proyecto else {
            "nombre": proyecto.nombre, "tipo": proyecto.tipo, "raiz": proyecto.raiz, "memoria": proyecto.memoria,
            "memoria_de": proyecto.memoria_de},
        "motivo": u.motivo,
        "git": ctx["git"],
        "material": ctx["material"],
        "cuenta": ctx["cuenta"],
        "grafo": ctx["grafo"],
        "niveles": [n.__dict__ for n in ctx["niveles"] if not n.vacio or n.dir == ctx["ruta"]],
        "vistas": ctx["vistas"],
        "modo_claude": ctx["modo_claude"],
        "raiz_codex": ctx["raiz_codex"],
        "globales": ctx["globales"],
        "instalados": ctx["instalados"],
        "memoria": ctx["memoria"],
        "handoffs_sueltos": ctx["handoffs_sueltos"],
        "skills": ctx["skills"],
        "mcp": ctx["mcp"],
        "falta": ctx["falta"],
    }
