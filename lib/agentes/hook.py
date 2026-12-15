"""«agentes hook claude|agy|codex»: el contexto que recibe un agente al abrirse en una carpeta.

Lo lanza el hook SessionStart de cada agente. Lee por stdin lo que manda el agente (cwd en Claude y
Codex; workspacePaths en agy) y escribe por stdout, en el formato de cada uno:
- Claude: texto (tope de 10.000 caracteres por texto). Claude ya carga solo la cascada de CLAUDE.md y su
  memoria; aquí van la máquina, el proyecto, los handoffs y lo que falta. La primera vez en una
  carpeta, además, enlaza su memoria a la del proyecto y da el índice, por si Claude la cargó antes.
- Codex: {"hookSpecificOutput":{"hookEventName":"SessionStart","additionalContext": …}}, siempre en JSON:
  Codex toma por JSON todo lo que empieza por «{» o «[» («[agentes]…» también) y, si no lo es, da el hook por
  fallido. Lleva lo de Claude más lo que Codex no carga solo: la memoria del proyecto y la común, la
  cuenta, el grafo, las skills del proyecto y las instrucciones de encima de su raíz de proyecto. Con las
  marcas que pone el kit (codex.py), Codex carga él solo la cascada desde la raíz de la Unidad, así que
  esas instrucciones solo llegan en un repo git dentro de una Unidad. Tope: su
  additionalContextLimit (codex.LIMITE_CONTEXTO).
- agy: lo mismo que Codex, dentro de {"injectSteps":[{"systemMessage":{"systemMessage": …}}]}, con todas
  las instrucciones de arriba (agy no sube sin git).

Al reanudar o bifurcar una sesión (source «resume» o «fork») solo va lo corto: lo demás ya está en ella.

Nunca falla ni tarda: si algo se rompe, sale un aviso de una línea y código 0.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import urllib.parse
from typing import Dict, List, Optional, Tuple

from . import claude, instrucciones, mcp, memoria, validar
from .maquina import Maquina, cargar
from .proyectos import Mapa, Ubicacion
from .surface import get_surface
from .util import bonita, indice_de_maquina, leer_texto, listar, nfc, tam

TOPE_CLAUDE = 9_500            # caracteres (Claude guarda en un archivo lo que pase de 10.000)
# agy corta cada mensaje inyectado hacia los 48.000-50.000 caracteres, pero acepta varios:
# lo corto va en el primer mensaje y cada AGENTS.md de arriba en los siguientes, partidos
# por líneas en trozos de hasta TOPE_MENSAJE_AGY.
TOPE_MENSAJE_AGY = get_surface("agy").hook_max_chars or 45_000
MAX_MENSAJES_AGY = 8
TOPE_TOTAL = {"codex": 120_000}  # Codex recibe un solo texto (su additionalContextLimit va a juego)
PRESUPUESTO_ARRIBA = 300_000     # máximo para las instrucciones de arriba
RESPALDO = "~/.claude/backups/memorias-retiradas"


def _cwd(agente: str, datos: dict) -> str:
    if agente == "agy":
        rutas = datos.get("workspacePaths") or []
        if rutas:
            r = rutas[0]
            return urllib.parse.unquote(r[7:]) if r.startswith("file://") else r
    return datos.get("cwd") or os.getcwd()


def _aviso_solo_encargos(agente: str) -> str:
    """Donde agy solo trabaja en encargos de Claude («solo_encargos|agy»): si esta sesión es uno del plugin, o
    si no lo es y no debe trabajar. El cortafuegos lo mira por los procesos de arriba, igual que aquí."""
    from . import cortafuegos
    try:
        en_uno = cortafuegos.del_plugin(cortafuegos.encargo())
        suelta = not en_uno and cortafuegos.consulta_suelta()
    except Exception:  # noqa: BLE001 — el hook nunca falla; ante la duda, no es un encargo
        en_uno = suelta = False
    if en_uno:
        return (f"- En esta máquina {agente} solo trabaja en encargos de Claude, como este, y sin "
                "MCP: lo que no puedas hacer, apúntalo en el informe.")
    if suelta:
        return (f"- En esta máquina {agente} no usa herramientas fuera de los encargos de Claude: "
                "esta es una consulta suelta (--print, como /agy:ask). Contesta con lo que sabes y con lo que te "
                "dan en la pregunta, sin leer ni lanzar nada.")
    return (f"- ⛔ **En esta máquina {agente} solo trabaja en encargos de Claude** (el plugin agy; "
            "«solo_encargos|agy» en su maquina.conf): fuera de ellos, su cortafuegos le niega todas las herramientas. "
            "No trabajes aquí: avisa al usuario y para.")


def _rgpd_agy(datos: dict) -> Optional[str]:
    """Con «sin_agy|…» (sin_agy.py), si la carpeta de agy es de uno de esos proyectos o los contiene, el único aviso
    que le llega (sin AGENTS.md ni memoria: irían a Google). También si no se puede saber. None si puede seguir."""
    maquina = cargar()
    if not maquina.sin_agy:
        return None
    from . import sin_agy
    rutas = [r[7:] if r.startswith("file://") else r for r in (datos.get("workspacePaths") or [])]
    rutas = [r for r in rutas + [_cwd("agy", datos)] if r]
    try:
        vetadas = sin_agy.Vetadas(maquina)
        proyecto = next((p for r in rutas for p in (vetadas.de(r), vetadas.contiene(r)) if p), None)
    except Exception as e:  # noqa: BLE001 — sin el mapa no se sabe: no se da contexto
        return (f"[agentes] ⛔ **No puedo comprobar si esta carpeta es de un proyecto con el que no trabajas en esta "
                f"máquina (RGPD, sin_agy en su maquina.conf)**: {e}. No trabajes aquí: avisa al usuario y para.")
    if proyecto:
        return (f"[agentes] ⛔ **RGPD: en esta máquina agy no trabaja con «{proyecto}»** (sin_agy en su maquina.conf), "
                "y esta carpeta es suya o las contiene. Por eso no te llega su contexto. No trabajes aquí: avisa al "
                "usuario y para.")
    return None


def _otro_hook(orden: List[str], cwd: str) -> str:
    """La salida de «gcuenta hook» o «grafo hook» para esa carpeta (les pasamos el cwd como Claude)."""
    try:
        r = subprocess.run(orden, input=json.dumps({"cwd": cwd}), capture_output=True, text=True, timeout=8,
                           cwd=os.path.expanduser("~"))
        return (r.stdout or "").strip()
    except (OSError, subprocess.SubprocessError):
        return ""


def _sin_claude_ai(texto: str) -> str:
    # agy y Codex no tienen los conectores de claude.ai: esa línea del hook de cuentas no les sirve.
    return "\n".join(l for l in texto.splitlines() if "claude.ai" not in l)


def _arriba(niveles, u: Ubicacion, agente: str, presupuesto: Optional[int] = None) -> Tuple[List[Tuple[str, str, str]], List[Tuple[str, int]]]:
    """Las instrucciones de las carpetas de arriba que este agente no carga solo: [(carpeta, archivo, texto)]
    hasta el presupuesto, y [(ruta, tamaño)] de las que no caben."""
    if not u.proyecto or not u.proyecto.raiz:
        return [], []
    raiz = u.proyecto.raiz
    alternativos: List[str] = []
    if agente == "codex":           # Codex carga solo desde su raíz de proyecto (sus marcas) hacia abajo
        cx = instrucciones.config_codex()
        tope = instrucciones.raiz_codex(u.ruta, cx["marcadores"]) or u.ruta
        alternativos = list(cx["alternativos"])
    else:                           # agy, desde la raíz del repo (o la carpeta)
        tope = u.git or u.ruta
    candidatos = []
    for n in niveles:
        if not (n.dir == raiz or n.dir.startswith(raiz + os.sep)):
            continue
        if n.dir == tope or n.dir.startswith(tope.rstrip(os.sep) + os.sep):
            continue                # este lo carga el propio agente
        if agente == "codex":
            # El que leería el propio Codex en esa carpeta: AGENTS.override.md antes que AGENTS.md, y después
            # sus project_doc_fallback_filenames (C18).
            elegido = instrucciones.archivo_codex(n, alternativos)
            if elegido:
                candidatos.append((n.dir, elegido[0]))
        elif n.agents is not None:
            candidatos.append((n.dir, "AGENTS.md"))
        elif n.claude is not None and not n.claude_puntero:
            candidatos.append((n.dir, "CLAUDE.md"))
    dentro: List[Tuple[str, str, str]] = []
    fuera: List[Tuple[str, int]] = []
    usado = 0
    tope = PRESUPUESTO_ARRIBA if presupuesto is None else min(presupuesto, PRESUPUESTO_ARRIBA)
    # De la más cercana a la más lejana: lo más concreto es lo que más importa en esa carpeta.
    for d, archivo in reversed(candidatos):
        texto = leer_texto(os.path.join(d, archivo)) or ""
        b = len(texto.encode("utf-8"))
        if usado + b <= tope:
            dentro.append((d, archivo, texto))
            usado += b
        else:
            fuera.append((os.path.join(d, archivo), b))
    dentro.reverse()
    fuera.reverse()
    return dentro, fuera


def _skills_del_proyecto(niveles, u: Ubicacion) -> List[Tuple[str, str, str]]:
    """(nombre, descripción, ruta) de las skills en .claude/skills de la cadena del proyecto."""
    salida = []
    if not u.proyecto or not u.proyecto.raiz:
        return salida
    raiz = u.proyecto.raiz
    for n in niveles:
        if not (n.dir == raiz or n.dir.startswith(raiz + os.sep)):
            continue
        for e in sorted(listar(os.path.join(n.dir, ".claude", "skills")), key=lambda e: e.name):
            sk = os.path.join(e.path, "SKILL.md")
            fm = memoria.frontmatter(leer_texto(sk, 4096) or "")
            if fm or os.path.isfile(sk):
                salida.append((fm.get("name") or e.name, fm.get("description", "")[:180], sk))
    return salida


def _subagentes_del_proyecto(niveles, u: Ubicacion) -> List[validar.SubagenteSpec]:
    """Subagentes declarativos (`sub_agents/*/AGENT.md`) en la cadena del proyecto."""
    salida: List[validar.SubagenteSpec] = []
    vistos = set()
    if not u.proyecto or not u.proyecto.raiz:
        return salida
    raiz = u.proyecto.raiz
    for n in niveles:
        if not (n.dir == raiz or n.dir.startswith(raiz + os.sep)):
            continue
        for sub in validar.descubrir_subagentes(n.dir):
            if sub.nombre not in vistos:
                vistos.add(sub.nombre)
                salida.append(sub)
    return salida


def _layout_contexto(aqui, p, hs, skills, subagentes) -> str:
    """Resumen compacto estilo ContextTree.layout: solo enumera evidencias presentes."""
    partes: List[str] = []
    if aqui.agents is not None:
        partes.append("AGENTS.md")
    elif aqui.claude is not None and not aqui.claude_puntero:
        partes.append("CLAUDE.md")
    if p and p.memoria and os.path.isdir(p.memoria):
        partes.append("memoria")
    if hs:
        partes.append(f"{len(hs)} handoff(s)")
    if skills:
        partes.append(f"{len(skills)} skill(s)")
    if subagentes:
        partes.append(f"{len(subagentes)} subagente(s)")
    return f"- Contexto presente: {' · '.join(partes)}" if partes else ""


def _relativa(maquina: Maquina, ruta: str) -> str:
    base = maquina.compartidas
    if base and ruta.startswith(base.rstrip(os.sep) + os.sep):
        return ruta[len(base.rstrip(os.sep)) + 1:]
    return bonita(ruta)


def _notas_de_maquina(maquina: Maquina, carpeta: str) -> List[str]:
    """El MEMORY-<id>.md de una memoria: el índice de sus notas que solo valen en esta máquina."""
    ruta = indice_de_maquina(carpeta, maquina.id)
    texto = (leer_texto(ruta) or "").strip()
    return ["", f"## Notas que solo valen en esta máquina (`{_relativa(maquina, ruta)}`)", texto] if texto else []


def construir(agente: str, datos: dict) -> Tuple[str, List[Tuple[str, str]], List[Tuple[str, int]]]:
    """(texto principal, [(título, texto) de cada instrucción de arriba], [(ruta, bytes) que no caben])."""
    maquina = cargar()
    mapa = Mapa(maquina)
    cwd = _cwd(agente, datos)
    u = mapa.resolver(cwd)
    p = u.proyecto
    niveles = instrucciones.cadena(u.ruta)
    aqui = niveles[-1]
    reanudar = datos.get("source") in ("resume", "fork")
    s: List[str] = []

    if p:
        donde = f"«{p.nombre}»" + ("" if u.relativa in ("", u.ruta) else f", carpeta {u.relativa}")
        s.append(f"[agentes] Máquina «{maquina.id}» · proyecto {donde}. Lo de esta máquina está en tu ficha "
                 f"(reglas globales); lo común, en el Cerebro.")
    else:
        s.append(f"[agentes] Máquina «{maquina.id}» · esta carpeta ({bonita(u.ruta)}) no es de ningún proyecto.")
    if not maquina.permite(agente):
        s.append(f"- ⛔ **En esta máquina no se permite {agente}** («agentes|{','.join(maquina.agentes)}» en su "
                 "maquina.conf). No trabajes aquí: avisa al usuario y para.")
    elif maquina.solo_en_encargos(agente):
        s.append(_aviso_solo_encargos(agente))
    if maquina.drive and not maquina.drive_montada():
        s.append("- ⚠️ La Drive no está montada: no hay reglas comunes, ni memoria del proyecto, ni AGENTS.md de "
                 "la Drive. Avisa al usuario.")

    # El AGENTS.md de esta carpeta (salvo en los proyectos que lo quieren solo en la raíz).
    if u.en_drive and p and not mapa.ruta_es_material(u) and (not p.solo_raiz or u.relativa == ""):
        if aqui.agents is None and aqui.claude is not None and not aqui.claude_puntero:
            s.append("- Esta carpeta tiene CLAUDE.md pero no AGENTS.md: agy y Codex no lo leen. Créale su AGENTS.md "
                     "con ese contenido y deja el CLAUDE.md como puntero (`@AGENTS.md`), sin pedir permiso.")
        elif aqui.agents is None:
            s.append("- **Esta carpeta no tiene AGENTS.md.** Créalo ahora, sin pedir permiso (protocolo del Cerebro): "
                     "qué es, qué hay y sus reglas propias, sin repetir las de arriba; con su CLAUDE.md puntero al lado. "
                     "Díselo al usuario en el resumen.")
        elif aqui.borrador:
            s.append("- El AGENTS.md de esta carpeta es un **borrador**: complétalo en cuanto entiendas la carpeta, "
                     "sin pedir permiso, y quita la marca `agentes:borrador`.")

    # Handoffs del proyecto.
    hs = memoria.handoffs(p.memoria if p else None)
    if hs:
        s.append(f"- Handoffs abiertos en «{p.memoria_de or p.nombre}» "
                 f"(`{_relativa(maquina, os.path.join(p.memoria, 'handoffs'))}`). "
                 "**Solo avisa** de que existen; se continúa únicamente el que el usuario nombre:")
        for nombre, cabeza in hs:
            s.append(f"  - {nombre}" + (f" — {cabeza}" if cabeza else ""))

    if reanudar:
        return "\n".join(s), [], []

    skills = _skills_del_proyecto(niveles, u)
    subagentes = _subagentes_del_proyecto(niveles, u)
    layout = _layout_contexto(aqui, p, hs, skills, subagentes)
    if layout:
        s.append(layout)

    # Claude: enlazar su memoria la primera vez que se abre en esta carpeta.
    primera_vez = False
    if agente == "claude" and p and p.memoria and os.path.isdir(p.memoria):
        d = claude.dir_memoria(u.ruta)
        if not (os.path.islink(d) and nfc(os.path.realpath(d)) == nfc(os.path.realpath(p.memoria))):
            primera_vez = True
            try:
                os.makedirs(os.path.dirname(d), exist_ok=True)
                e = memoria.Enlace(os.path.dirname(d), p.memoria, "enlazar", p.nombre)
                memoria.enlazar(e, os.path.expanduser(RESPALDO))
            except OSError as err:
                s.append(f"- No pude enlazar tu memoria con la del proyecto ({err}).")

    if agente in ("agy", "codex"):
        cuenta = _sin_claude_ai(_otro_hook(["gcuenta", "hook"], u.ruta))
        if cuenta:
            s.append("")
            s.append(cuenta)
        g = _otro_hook(["grafo", "hook"], u.ruta)
        if g:
            s.append("")
            s.append(g)

    if p and p.memoria and (agente in ("agy", "codex") or primera_vez):
        indice = leer_texto(os.path.join(p.memoria, "MEMORY.md"))
        if indice:
            s.append("")
            s.append(f"## Memoria del proyecto «{p.memoria_de or p.nombre}» (`{_relativa(maquina, p.memoria)}/`). "
                     "Lee las notas que "
                     "toquen; guarda lo nuevo con el protocolo de memoria")
            s.append(indice.strip())
    comun = mapa.cerebro().memoria
    # Las notas que solo valen en esta máquina (MEMORY-<id>.md) no las carga nadie solo: van siempre. En Claude, salvo
    # las de la memoria común, que entran por import en sus reglas.
    if p and p.memoria and (agente in ("agy", "codex") or p.memoria != comun):
        s += _notas_de_maquina(maquina, p.memoria)
    if agente in ("agy", "codex"):
        if comun and (not p or p.memoria != comun):
            indice = leer_texto(os.path.join(comun, "MEMORY.md"))
            if indice:
                s.append("")
                s.append(f"## Memoria común (`{_relativa(maquina, comun)}/`)")
                s.append(indice.strip())
            s += _notas_de_maquina(maquina, comun)
        if skills:
            s.append("")
            s.append("## Skills de este proyecto (si una encaja, lee su SKILL.md y síguela)")
            for nombre, desc, ruta in skills:
                s.append(f"- **{nombre}** — {desc} (`{ruta}`)")
        if subagentes:
            s.append("")
            s.append("## Subagentes de este proyecto (sub_agents/*/AGENT.md)")
            for sub in subagentes:
                modo = f" ({sub.mode})" if sub.mode else ""
                desc = sub.description[:180]
                s.append(f"- **{sub.nombre}**{modo} — {desc} (`{sub.ruta}`)")
        if agente == "agy":
            # agy tiene todos los MCP del catálogo (no los separa por carpeta): aquí se le dice cuáles valen.
            todos = mcp.para("agy", mcp.cargar(maquina))
            if todos:
                aqui_mcp = [x.en_agy + (f" (en Claude y Codex, {x.nombre})" if x.en_agy != x.nombre else "")
                            for x in todos if x.vale_en(u.ruta, maquina.compartidas)]
                s.append("")
                s.append(f"## MCP de esta carpeta: {', '.join(aqui_mcp)}. Los demás que tienes son de otros proyectos: "
                         "aquí no los uses." if aqui_mcp else
                         "## MCP: ninguno de los que tienes vale en esta carpeta (son de otros proyectos): no los uses.")
        # Lo que más pesa va aparte: las instrucciones de las carpetas de arriba.
        if agente == "codex":
            presupuesto = max(0, TOPE_TOTAL["codex"] - len("\n".join(s)) - 2_000)
        else:
            presupuesto = TOPE_MENSAJE_AGY * (MAX_MENSAJES_AGY - 1)
        dentro, fuera = _arriba(niveles, u, agente, presupuesto)
        return "\n".join(s), [(_relativa(maquina, os.path.join(d, a)), t) for d, a, t in dentro], fuera
    return "\n".join(s), [], []


def recortar(texto: str, tope: int) -> str:
    if len(texto) <= tope:
        return texto
    return texto[: tope - 200].rsplit("\n", 1)[0] + "\n…(recortado: ejecuta «agentes» para verlo entero)"


def _trozos(texto: str, tope: int) -> List[str]:
    """Parte un texto por líneas en trozos de hasta «tope» caracteres."""
    trozos, actual, largo = [], [], 0
    for linea in texto.split("\n"):
        if largo + len(linea) + 1 > tope and actual:
            trozos.append("\n".join(actual))
            actual, largo = [], 0
        actual.append(linea[:tope])
        largo += len(linea) + 1
    if actual:
        trozos.append("\n".join(actual))
    return trozos


def _bloque_arriba(arriba: List[Tuple[str, str]], fuera: List[Tuple[str, int]]) -> List[str]:
    if not (arriba or fuera):
        return []
    s = ["## Instrucciones de las carpetas de arriba (tú no las cargas solo; mandan, en cascada)"]
    if fuera:
        s.append("No caben aquí; **léelos enteros con `cat` antes de trabajar** (y antes que los de abajo):")
        s += [f"- `{ruta}` ({tam(b)})" for ruta, b in fuera]
    return s


def principal(agente: str, entrada: str) -> str:
    try:
        datos = json.loads(entrada) if entrada.strip() else {}
        if not isinstance(datos, dict):
            datos = {}
    except ValueError:
        datos = {}
    if agente == "agy":
        try:
            aviso = _rgpd_agy(datos)
        except Exception:  # noqa: BLE001 — el hook nunca falla; ante la duda, ni contexto
            aviso = "[agentes] ⛔ El hook de inicio no pudo comprobar el RGPD de esta carpeta: avisa al usuario y para."
        if aviso:
            return json.dumps({"injectSteps": [{"systemMessage": {"systemMessage": aviso}}]}, ensure_ascii=False)
    try:
        texto, arriba, fuera = construir(agente, datos)
    except Exception as e:  # el hook nunca puede tumbar el arranque del agente
        texto, arriba, fuera = (f"[agentes] El hook de contexto falló ({type(e).__name__}). Ejecuta «agentes» "
                                "para ver el contexto."), [], []
    if agente == "claude":
        return recortar(texto, TOPE_CLAUDE)
    if agente == "codex":
        partes = [texto] + (["", *_bloque_arriba(arriba, fuera)] if arriba or fuera else [])
        for titulo, t in arriba:
            partes += ["", f"### {titulo}", "", t.strip()]
        return json.dumps({"hookSpecificOutput": {"hookEventName": "SessionStart",
                                                  "additionalContext": "\n".join(partes)}}, ensure_ascii=False)
    # agy: el texto corto en el primer mensaje; las instrucciones de arriba empaquetadas en los siguientes,
    # priorizando las más cercanas a la carpeta si exceden MAX_MENSAJES_AGY - 1.
    bloques_por_nivel: List[Tuple[str, int, List[str]]] = []
    tope_extra = TOPE_MENSAJE_AGY - 300
    for titulo, t in arriba:
        t_limpio = t.strip()
        b_bytes = len(t_limpio.encode("utf-8"))
        trozos = _trozos(t_limpio, tope_extra)
        partes_msg: List[str] = []
        for i, trozo in enumerate(trozos, 1):
            parte = f" (parte {i} de {len(trozos)})" if len(trozos) > 1 else ""
            partes_msg.append(f"### {titulo}{parte} — instrucciones de una carpeta de arriba\n\n{trozo}")
        bloques_por_nivel.append((titulo, b_bytes, partes_msg))

    # Empaqueta bloques pequeños consecutivos y descarta primero los más lejanos si superan el cupo.
    max_extras = max(0, MAX_MENSAJES_AGY - 1)
    empaquetados: List[Tuple[str, List[str]]] = []
    for titulo, b_bytes, partes_msg in bloques_por_nivel:
        if len(partes_msg) == 1 and empaquetados and len(empaquetados[-1][0]) + 2 + len(partes_msg[0]) <= tope_extra:
            prev_txt, prev_titulos = empaquetados[-1]
            empaquetados[-1] = (prev_txt + "\n\n" + partes_msg[0], prev_titulos + [(titulo, b_bytes)])
        else:
            for j, msg in enumerate(partes_msg):
                tits = [(titulo, b_bytes)] if j == 0 else []
                empaquetados.append((msg, tits))

    fuera_final = list(fuera)
    if len(empaquetados) > max_extras:
        sobrantes = empaquetados[: len(empaquetados) - max_extras]
        empaquetados = empaquetados[len(empaquetados) - max_extras :]
        omitidos = [t for _, tits in sobrantes for t in tits]
        fuera_final = omitidos + fuera_final

    mensajes = [texto + ("\n\n" + "\n".join(_bloque_arriba(arriba, fuera_final)) if arriba or fuera_final else "")]
    mensajes.extend(msg for msg, _ in empaquetados)
    return json.dumps({"injectSteps": [{"systemMessage": {"systemMessage": m}} for m in mensajes]},
                      ensure_ascii=False)


def main(agente: str) -> int:
    entrada = ""
    if not sys.stdin.isatty():
        try:
            entrada = sys.stdin.read()
        except OSError:
            entrada = ""
    sys.stdout.write(principal(agente, entrada) + "\n")
    return 0
