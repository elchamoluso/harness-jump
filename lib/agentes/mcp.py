"""Los MCP de cada carpeta, los mismos en los tres agentes (fase 6).

El catálogo está en Cerebro/mcp.json: cada servidor con su orden (o su URL) y su alcance, en rutas de dentro de
SharedDrives («X/**»: la carpeta y todo lo de debajo; «X»: solo esa carpeta; «*»: en todas). Cada agente lo
recibe a su manera:
- Claude: registro por carpeta, en ámbito local, con el registrador de la herramienta (p. ej. «tool registrar»)
  o con «claude mcp add --scope local». Nunca se edita ~/.claude.json a mano. Detrás va su «despues», si lo
  tiene: p. ej. activar plugins de proyecto en esas carpetas.
- Codex: todos en config.toml, apagados salvo los globales. El shim (bin/codex-shim) enciende los de la carpeta
  con «-c mcp_servers.<nombre>.enabled=true», leyendo ~/.config/agentes/mcp-codex.tsv.
- agy: no separa por carpeta (haría falta un .agents/ en el proyecto, que en la Drive no se crea), así que los
  tiene todos en ~/.gemini/config/mcp_config.json y el hook de inicio le dice cuáles valen en cada carpeta.
  Con «nombre_agy» en el catálogo, un servidor lleva otro nombre solo en agy (ver Servidor.en_agy).
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
from dataclasses import dataclass, field
from typing import Callable, Dict, List, Optional, Tuple

from . import claude
from .maquina import Maquina
from .util import dentro, leer_json, leer_texto, nfc

Cambio = Tuple[str, str, Callable[[], None]]   # (qué, ruta, cómo aplicarlo)
AGENTES = ("claude", "codex", "agy")


@dataclass
class Servidor:
    nombre: str
    orden: Optional[str]            # la orden del catálogo (None si es HTTP)
    command: Optional[str]          # su ruta en esta máquina (None si es HTTP o si no está instalada)
    args: List[str]
    env: Dict[str, str]
    url: Optional[str]
    alcance: List[str]
    agentes: List[str]
    herramientas_fuera: List[str] = field(default_factory=list)
    oauth: bool = False
    registrar: Optional[str] = None
    excepto: List[str] = field(default_factory=list)   # dentro del alcance, donde no va (mismas reglas)
    despues: Optional[str] = None                      # lo que completa su registro en Claude («~» vale)
    nombre_agy: Optional[str] = None                   # otro nombre, solo en agy (ver en_agy)

    @property
    def en_agy(self) -> str:
        """Su nombre en agy. agy compone «mcp_<servidor>_<herramienta>» con un máximo de 64 caracteres y descarta
        las que se pasan: con nombres largos (p. ej. «vercel-workspace»), se pierden herramientas. «nombre_agy» lo acorta."""
        return self.nombre_agy or self.nombre

    @property
    def disponible(self) -> bool:
        return bool(self.url) or bool(self.command)

    @property
    def es_global(self) -> bool:
        return "*" in self.alcance

    def reglas(self, compartidas: str, entradas: Optional[List[str]] = None) -> List[Tuple[str, str]]:
        """[(«bajo»|«en», ruta absoluta)] de su alcance (o de «entradas»), sin el «*»."""
        salida = []
        for e in self.alcance if entradas is None else entradas:
            if e == "*":
                continue
            if e.endswith("/**"):
                salida.append(("bajo", os.path.join(compartidas, e[:-3])))
            else:
                salida.append(("en", os.path.join(compartidas, e)))
        return salida

    def vale_en(self, ruta: str, compartidas: Optional[str]) -> bool:
        if not compartidas:
            return self.es_global
        casa = lambda reglas: any((dentro(ruta, r) if t == "bajo" else nfc(ruta) == nfc(r)) for t, r in reglas)  # noqa: E731
        if casa(self.reglas(compartidas, self.excepto)):
            return False
        return self.es_global or casa(self.reglas(compartidas))


def ruta_catalogo(maquina: Maquina) -> Optional[str]:
    if os.environ.get("AGENTES_MCP_CATALOGO"):
        return os.environ["AGENTES_MCP_CATALOGO"]
    if maquina.cerebro:
        r = os.path.join(maquina.cerebro, "mcp.json")
        if os.path.isfile(r):
            return r
    return None


def catalogo(maquina: Maquina) -> Optional[dict]:
    """El catálogo, o None si no se puede leer: no está, no es JSON o la Drive no responde. Quien quita
    servidores tiene que distinguir «no lo puedo leer» de «está vacío»: el 2026-10-20, con la Drive caída,
    cargar() daba [] y «agentes mantener» dejó a agy y a Codex sin ningún MCP."""
    ruta = ruta_catalogo(maquina)
    datos = leer_json(ruta) if ruta else None
    return datos if isinstance(datos, dict) else None


def cargar(maquina: Maquina) -> List[Servidor]:
    """Los servidores del catálogo, con la ruta de su orden en esta máquina (vacía si no está). Sin catálogo
    legible da []: para quitar servidores, lee antes catalogo() y pasa sus datos a servidores_de()."""
    return servidores_de(catalogo(maquina) or {})


def servidores_de(datos: dict) -> List[Servidor]:
    salida = []
    for nombre, c in sorted((datos.get("servidores") or {}).items()):
        orden = c.get("command")
        salida.append(Servidor(
            nombre=nombre, orden=orden,
            command=(shutil.which(orden) if orden else None),
            args=list(c.get("args") or []), env=dict(c.get("env") or {}), url=c.get("url"),
            alcance=list(c.get("alcance") or []), agentes=list(c.get("agentes") or AGENTES),
            herramientas_fuera=list(c.get("herramientas_fuera") or []), oauth=bool(c.get("oauth")),
            registrar=c.get("registrar"), excepto=list(c.get("excepto") or []), despues=c.get("despues"),
            nombre_agy=c.get("nombre_agy"),
        ))
    return salida


def para(agente: str, servidores: List[Servidor]) -> List[Servidor]:
    return [s for s in servidores if agente in s.agentes and s.disponible]


def de_carpeta(servidores: List[Servidor], ruta: str, compartidas: Optional[str], agente: str) -> List[Servidor]:
    return [s for s in para(agente, servidores) if s.vale_en(ruta, compartidas)]


# ---------------------------------------------------------------------- Codex

def tabla_codex(s: Servidor) -> Dict[str, object]:
    t: Dict[str, object] = {"url": s.url} if s.url else {"command": s.command, "args": s.args}
    if s.env:
        t["env"] = dict(s.env)
    t["enabled"] = s.es_global
    if s.herramientas_fuera:
        t["disabled_tools"] = list(s.herramientas_fuera)
    return t


def tsv_codex(servidores: List[Servidor], compartidas: Optional[str]) -> str:
    """Lo que lee el shim: «bajo|en <TAB> carpeta <TAB> servidor», una línea por regla de alcance, y
    «no-bajo|no-en …» para las excepciones, que mandan."""
    lineas = ["# GENERADO por «agentes sincronizar»: qué MCP enciende el shim de Codex en cada carpeta."]
    if compartidas:
        for s in para("codex", servidores):
            if not s.es_global:
                lineas += [f"{t}\t{r}\t{s.nombre}" for t, r in s.reglas(compartidas)]
            lineas += [f"no-{t}\t{r}\t{s.nombre}" for t, r in s.reglas(compartidas, s.excepto)]
    return "\n".join(lineas) + "\n"


def ruta_tsv() -> str:
    return os.environ.get("AGENTES_MCP_CODEX") or os.path.expanduser("~/.config/agentes/mcp-codex.tsv")


# ---------------------------------------------------------------------- agy

def ruta_agy() -> str:
    d = os.environ.get("AGENTES_GEMINI_DIR") or os.path.expanduser("~/.gemini")
    return os.path.join(d, "config", "mcp_config.json")


def entrada_agy(s: Servidor) -> Dict[str, object]:
    if s.url:
        return {"url": s.url}
    e: Dict[str, object] = {"command": s.command, "args": s.args}
    if s.env:
        e["env"] = dict(s.env)
    return e


def planear_agy(maquina: Maquina) -> Optional[Cambio]:
    from .instalar import _escribir_json      # la misma escritura (atómica, con .antes-agentes) que el resto
    ruta = ruta_agy()
    gestion = os.path.join(os.path.dirname(ruta), ".agentes-mcp.json")
    try:
        actual = json.loads(leer_texto(ruta) or "{}") or {}
    except ValueError:
        return (f"agy: {ruta} no es JSON; no lo toco", ruta, _falla("mcp_config.json no es JSON"))
    antes = set((leer_json(gestion, {}) or {}).get("servidores") or [])
    datos = catalogo(maquina)
    if datos is None:                              # sin catálogo legible no se sabe qué sobra: no se toca nada
        return (("agy: no puedo leer el catálogo de MCP; no toco mcp_config.json", ruta,
                 _falla("¿la Drive no responde?")) if antes else None)
    deseados = {s.en_agy: entrada_agy(s) for s in para("agy", servidores_de(datos))}
    if not deseados and not antes:
        return None                                # sin catálogo (o vacío): nada que gestionar
    servidores = {k: v for k, v in (actual.get("mcpServers") or {}).items() if k not in antes}   # lo de otros
    servidores.update(deseados)
    nuevo = dict(actual, mcpServers=servidores)
    if nuevo == actual and antes == set(deseados):
        return None

    def aplicar():
        _escribir_json(ruta, nuevo)
        _escribir_json(gestion, {"servidores": sorted(deseados)})
    return (f"agy: {len(deseados)} MCP en mcp_config.json", ruta, aplicar)


def _falla(mensaje: str) -> Callable[[], None]:
    def aplicar():
        raise RuntimeError(mensaje)
    return aplicar


# ---------------------------------------------------------------------- Claude

def huecos_claude(maquina: Maquina) -> List[Tuple[Servidor, List[str]]]:
    """Por servidor, las carpetas de su alcance donde Claude ya ha trabajado (o la base del alcance) y no lo
    tiene registrado. Las de material no cuentan, ni las que ya lo tienen por su .mcp.json aprobado."""
    from .proyectos import Mapa
    mapa = Mapa(maquina)
    proyectos = claude.proyectos_json()
    salida = []
    for s in para("claude", cargar(maquina)):
        if s.es_global or not maquina.compartidas:
            continue
        candidatas = {r for t, r in s.reglas(maquina.compartidas) if os.path.isdir(r)}
        candidatas |= {p for p in proyectos if s.vale_en(p, maquina.compartidas) and os.path.isdir(p)}
        candidatas = {p for p in candidatas if s.vale_en(p, maquina.compartidas)
                      and not mapa.ruta_es_material(mapa.resolver(p))}
        faltan = sorted(p for p in candidatas
                        if s.nombre not in ((proyectos.get(p) or {}).get("mcpServers") or {})
                        and not _en_mcp_json(p, s.nombre))
        if faltan:
            salida.append((s, faltan))
    return salida


def _en_mcp_json(carpeta: str, nombre: str) -> bool:
    """¿Lo da ya el .mcp.json de esa carpeta, aprobado en su .claude/settings.json?"""
    declarados = ((leer_json(os.path.join(carpeta, ".mcp.json"), {}) or {}).get("mcpServers") or {})
    if nombre not in declarados:
        return False
    ajustes = leer_json(os.path.join(carpeta, ".claude", "settings.json"), {}) or {}
    return ajustes.get("enableAllProjectMcpServers") is True or nombre in (ajustes.get("enabledMcpjsonServers") or [])


def orden_claude_add(s: Servidor) -> List[str]:
    if s.url:
        return ["claude", "mcp", "add", "--scope", "local", "--transport", "http", s.nombre, s.url]
    # El nombre va antes que «-e»: «-e» admite varios valores y se tragaría el nombre.
    orden = ["claude", "mcp", "add", "--scope", "local", s.nombre]
    for k, v in s.env.items():
        orden += ["-e", f"{k}={v}"]
    return orden + ["--", s.command] + s.args


def registrar_claude(s: Servidor, carpetas: List[str]) -> List[Tuple[str, bool, str]]:
    """Registra el servidor en esas carpetas: con su registrador si lo tiene (una vez, él sabe dónde) o con
    «claude mcp add --scope local» carpeta a carpeta. [(carpeta o «registrador», bien, mensaje)]."""
    salida = []
    if s.registrar:
        try:
            r = subprocess.run(s.registrar.split(), capture_output=True, text=True, timeout=300, stdin=subprocess.DEVNULL)
            ultima = ((r.stdout or r.stderr or "").strip().splitlines() or [""])[-1]
            salida.append(("registrador", r.returncode == 0, ultima))
        except (OSError, subprocess.SubprocessError) as e:
            salida.append(("registrador", False, str(e)))
        return salida
    for c in carpetas:
        try:
            r = subprocess.run(orden_claude_add(s), cwd=c, capture_output=True, text=True, timeout=120,
                               stdin=subprocess.DEVNULL)
            salida.append((c, r.returncode == 0, ((r.stdout or r.stderr or "").strip().splitlines() or [""])[-1]))
        except (OSError, subprocess.SubprocessError) as e:
            salida.append((c, False, str(e)))
    return salida


def despues_claude(servidores: List[Servidor]) -> List[Tuple[str, bool, bool, str]]:
    """Lanza una vez cada «despues» de esos servidores. Son órdenes idempotentes que, si no tienen nada que
    hacer, solo imprimen su resumen. [(orden, bien, si ha hecho algo, última línea)]."""
    salida = []
    for orden in sorted({s.despues for s in servidores if s.despues}):
        try:
            r = subprocess.run([os.path.expanduser(x) for x in orden.split()], capture_output=True, text=True,
                               timeout=900, stdin=subprocess.DEVNULL)
            lineas = [x for x in (r.stdout or "").splitlines() if x.strip()]
            ultima = (lineas or (r.stderr or "").strip().splitlines() or [""])[-1]
            salida.append((orden, r.returncode == 0, len(lineas) > 1, ultima))
        except (OSError, subprocess.SubprocessError) as e:
            salida.append((orden, False, False, str(e)))
    return salida


def corta(orden: str) -> str:
    """«~/dev/…/activar-subcarpetas --aplicar» → «activar-subcarpetas --aplicar», para los informes."""
    primera, _, resto = orden.partition(" ")
    return " ".join(x for x in (os.path.basename(primera), resto) if x)
