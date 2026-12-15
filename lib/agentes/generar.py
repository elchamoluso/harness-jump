"""«agentes sincronizar»: las reglas globales de cada agente se generan desde el Cerebro.

    Cerebro/AGENTS.md            reglas comunes (sin nada de una máquina concreta)
  + Cerebro/maquinas/<id>.md     la ficha de ESTA máquina
  + plantillas/agente-<x>.md     lo propio de cada agente (agy, según su modo: agente-agy.md, con el punto de
                                 Figma de agente-agy-figma.md si figma-puente tiene a quién pasárselo, o, solo en
                                 encargos de Claude, el bloque corto de agente-agy-encargos.md)
  = ~/.claude/CLAUDE.md          (bloque entre marcas: lo demás del archivo se respeta; o «reglas_claude»)
    ~/.gemini/AGENTS.md          (entero; agy corta a 24.000 bytes, así que si no cabe no se escribe)
    ~/.codex/AGENTS.md           (entero)

Solo para los agentes que se permiten en la máquina («agentes|…») y están instalados (instalar.aqui): Claude
siempre, y agy y Codex cuando estén; la próxima sincronización escribe las suyas en cuanto aparezcan. Nunca en un
archivo de la Drive: esas reglas llevan la ficha de esta máquina, y otra que leyera el mismo archivo se quedaría con la
ajena.
Nadie edita las copias: se edita el Cerebro y se vuelve a sincronizar (lo hace el temporizador).
"""

from __future__ import annotations

import hashlib
import os
import re
import shutil
import tempfile
from dataclasses import dataclass, field
from typing import Dict, List, Optional

from . import KIT, instalar
from .ficha import FIN as FICHA_FIN
from .ficha import INICIO as FICHA_INICIO
from .ficha import ruta_ficha
from .maquina import Maquina
from .runmark import atomic_write_text
from .surface import ACTIVE_CLI_SURFACES, get_surface
from .util import bonita, indice_de_maquina, leer_texto

AGENTES = ACTIVE_CLI_SURFACES
INICIO = "<!-- harness-jump:inicio · GENERADO por «agentes sincronizar»: no lo edites aquí, se edita en el Cerebro -->"
FIN = "<!-- harness-jump:fin -->"
# El bloque con las marcas de antes del cambio de nombre (el núcleo se llamaba agentes-global): se sustituye por el
# nuevo, en su sitio. Su huella no cuenta: con ese bloque, las reglas no están al día.
_BLOQUE_ANTES = re.compile(r"<!-- agentes-global:inicio[^\n]*-->.*?<!-- agentes-global:fin -->", re.S)
_MARCAS_ANTES = ("<!-- agentes-global:inicio", "<!-- agentes-global:fin -->")
LIMITE = {"agy": get_surface("agy").always_on_max or 24_000}
# plantillas/agente-<x>.md: una por agente, más las dos partes de agy que dependen de su modo.
PLANTILLAS = tuple(AGENTES) + ("agy-figma", "agy-encargos")
_HUELLA = re.compile(r"<!-- harness-jump:huella ([0-9a-f]{12}) -->")


def destino(agente: str, maquina: Optional[Maquina] = None) -> str:
    if agente == "claude" and maquina and maquina.reglas_claude:
        return maquina.reglas_claude
    if agente == "claude":
        return os.path.join(os.environ.get("AGENTES_CLAUDE_DIR") or os.path.expanduser("~/.claude"), "CLAUDE.md")
    if agente == "agy":
        return os.path.join(os.environ.get("AGENTES_GEMINI_DIR") or os.path.expanduser("~/.gemini"), "AGENTS.md")
    return os.path.join(os.environ.get("CODEX_HOME") or os.path.expanduser("~/.codex"), "AGENTS.md")


def _sin_titulo(texto: str) -> str:
    lineas = texto.strip("\n").split("\n")
    if lineas and lineas[0].startswith("# "):
        lineas = lineas[1:]
    return "\n".join(lineas).strip("\n")


def _ficha_para_reglas(texto: str) -> str:
    """La ficha sin título, sin las marcas y sin la tabla de versiones: cambia con cada actualización de
    un CLI y no le dice nada a un agente que no sepa preguntar (está en la ficha del Cerebro)."""
    salida, saltar = [], False
    for linea in _sin_titulo(texto).split("\n"):
        if linea.strip() in (FICHA_INICIO, FICHA_FIN):
            continue
        if linea.startswith("### "):
            saltar = linea.strip() == "### Agentes y herramientas"
        elif linea.startswith("## ") or linea.startswith("**Kits**"):
            saltar = False
        if not saltar:
            # Dentro de «## Esta máquina», los títulos de la ficha bajan un nivel.
            salida.append("#" + linea if linea.startswith("#") else linea)
    return re.sub(r"\n{3,}", "\n\n", "\n".join(salida)).strip("\n")


@dataclass
class Fuentes:
    comun: Optional[str]
    ficha: Optional[str]
    bloques: Dict[str, Optional[str]]
    ruta_comun: Optional[str]
    ruta_ficha: Optional[str]
    ilegibles: List[str] = field(default_factory=list)   # existen pero no se pudieron leer (¿sin descargar?)
    figma: bool = False                                    # figma-puente tiene a quién pasarle Figma (instalar)
    memoria_maquina: Optional[str] = None                  # el MEMORY-<id>.md de la memoria común, si existe


def leer_fuentes(maquina: Maquina) -> Fuentes:
    rc = os.path.join(maquina.cerebro, "AGENTS.md") if maquina.cerebro else None
    rf = ruta_ficha(maquina)
    comun = leer_texto(rc) if rc else None
    ficha = leer_texto(rf) if rf else None
    rm = indice_de_maquina(os.path.join(maquina.cerebro, "memoria"), maquina.id) if maquina.cerebro else None
    return Fuentes(
        comun=comun,
        ficha=ficha,
        bloques={p: leer_texto(os.path.join(KIT, "plantillas", f"agente-{p}.md")) for p in PLANTILLAS},
        ruta_comun=rc,
        ruta_ficha=rf,
        ilegibles=[r for r, t in ((rc, comun), (rf, ficha)) if r and t is None and os.path.exists(r)],
        figma=instalar.figma_por_puente(maquina),
        memoria_maquina=rm if rm and os.path.isfile(rm) else None,
    )


def bloque_de(agente: str, maquina: Maquina, f: Fuentes) -> Optional[str]:
    """Lo propio de cada agente. agy, según su modo: solo en encargos de Claude, el bloque corto (sin MCP, sin skills
    y sin Figma); si no, el completo, con el punto de Figma solo si figma-puente tiene a quién pasárselo."""
    if agente == "agy" and maquina.solo_en_encargos("agy"):
        return f.bloques.get("agy-encargos")
    bloque = f.bloques.get(agente)
    if bloque and agente == "agy" and f.figma and f.bloques.get("agy-figma"):
        bloque = bloque.strip("\n") + "\n" + f.bloques["agy-figma"].strip("\n")
    return bloque


def componer(agente: str, maquina: Maquina, f: Fuentes) -> str:
    """El texto que va entre las marcas (o el archivo entero, en agy y Codex)."""
    partes = [(f.comun or "").strip("\n")]
    if f.ficha:
        partes.append(f"## Esta máquina: «{maquina.id}»\n\n{_ficha_para_reglas(f.ficha)}")
    propio = bloque_de(agente, maquina, f)
    if propio:
        bloque = propio.strip("\n")
        if agente == "claude" and maquina.cerebro:
            # El hook de Claude tiene tope de 10.000 caracteres: el índice común entra por import.
            bloque += (f"\n- Índice de la memoria común (se carga solo): @{os.path.join(maquina.cerebro, 'memoria', 'MEMORY.md')}")
            if f.memoria_maquina:
                bloque += f"\n- Y el de sus notas que solo valen en esta máquina: @{f.memoria_maquina}"
        partes.append(bloque)
    cuerpo = "\n\n".join(p for p in partes if p)
    huella = hashlib.sha256(cuerpo.encode("utf-8")).hexdigest()[:12]
    return f"{INICIO}\n<!-- harness-jump:huella {huella} -->\n\n{cuerpo}\n\n{FIN}\n"


def huella_de(texto: Optional[str]) -> Optional[str]:
    m = _HUELLA.search(texto or "")
    return m.group(1) if m else None


def aplicar(agente: str, actual: Optional[str], bloque: str) -> str:
    """Claude: el bloque al principio del CLAUDE.md, respetando lo demás (p. ej. el de graphify-global).
    agy y Codex: el archivo entero es el bloque."""
    if agente != "claude":
        return bloque
    if not actual:
        return bloque
    viejo = _BLOQUE_ANTES.search(actual)
    if viejo and INICIO not in actual and FIN not in actual:     # el de antes del cambio de nombre: en su sitio
        return actual[:viejo.start()] + bloque.rstrip("\n") + actual[viejo.end():]
    if viejo:                                                   # los dos: el de antes sale
        actual = actual[:viejo.start()] + actual[viejo.end():].lstrip("\n")
    elif any(m in actual for m in _MARCAS_ANTES):
        raise ValueError("el CLAUDE.md tiene una marca de agentes-global (el nombre de antes) sin su pareja; arréglalo a mano")
    if INICIO in actual and FIN in actual:
        antes, resto = actual.split(INICIO, 1)
        _, despues = resto.split(FIN, 1)
        return antes + bloque.rstrip("\n") + despues
    if INICIO in actual or FIN in actual:
        raise ValueError("el CLAUDE.md tiene una marca de harness-jump sin su pareja; arréglalo a mano")
    return bloque + "\n" + actual.lstrip("\n")


@dataclass
class Cambio:
    agente: str
    ruta: str
    antes: Optional[str]
    despues: str
    error: Optional[str] = None

    @property
    def cambia(self) -> bool:
        return self.error is None and self.antes != self.despues


def planear(maquina: Maquina, agentes=None) -> List[Cambio]:
    f = leer_fuentes(maquina)
    cambios: List[Cambio] = []
    for a in [x for x in AGENTES if instalar.aqui(x, maquina)] if agentes is None else agentes:
        ruta = destino(a, maquina)
        actual = leer_texto(ruta)
        if maquina.en_drive(ruta):
            cambios.append(Cambio(a, ruta, actual, actual or "", _en_drive(a, ruta)))
            continue
        if f.ilegibles:   # unas reglas sin la ficha (o sin lo común) pisarían las buenas: mejor no tocarlas
            cambios.append(Cambio(a, ruta, actual, actual or "",
                                  f"no pude leer {', '.join(bonita(r) for r in f.ilegibles)} (¿sin descargar de la "
                                  "Drive?): no toco las reglas"))
            continue
        if not f.comun:
            cambios.append(Cambio(a, ruta, actual, actual or "", f"no hay reglas comunes en {bonita(f.ruta_comun)}"))
            continue
        try:
            nuevo = aplicar(a, actual, componer(a, maquina, f))
        except ValueError as e:
            cambios.append(Cambio(a, ruta, actual, actual or "", str(e)))
            continue
        tope = LIMITE.get(a)
        if tope and len(nuevo.encode("utf-8")) > tope:
            cambios.append(Cambio(a, ruta, actual, actual or "",
                                  f"saldrían {len(nuevo.encode('utf-8'))} bytes y agy solo lee {tope}: acorta el Cerebro"))
            continue
        cambios.append(Cambio(a, ruta, actual, nuevo))
    return cambios


def _en_drive(agente: str, ruta: str) -> str:
    mensaje = (f"{bonita(ruta)} está en la Drive ({os.path.realpath(ruta)}): las reglas llevan la ficha de esta "
               "máquina y ese archivo lo leen otras")
    if agente == "claude":
        mensaje += (". Pon «reglas_claude|~/.claude/harness-jump.md» en maquina.conf e impórtalo desde ese CLAUDE.md "
                    "con una línea «@~/.claude/harness-jump.md»")
    return mensaje


def escribir(c: Cambio) -> None:
    """Escritura atómica. Si el destino es un symlink fuera de la Drive, se escribe el archivo real y el enlace
    se conserva. La primera vez que se pisa un archivo hecho a mano, queda una copia «.antes-agentes» al lado."""
    real = os.path.realpath(c.ruta)
    os.makedirs(os.path.dirname(real), exist_ok=True)
    if c.antes is not None and INICIO not in c.antes and not _BLOQUE_ANTES.search(c.antes):
        copia = real + ".antes-agentes"
        if not os.path.exists(copia):
            shutil.copy2(real, copia)
    modo = os.stat(real).st_mode & 0o777 if os.path.exists(real) else None
    atomic_write_text(real, c.despues, mode=modo)


def al_dia(maquina: Maquina) -> Dict[str, Optional[bool]]:
    """¿Cada copia generada lleva la huella de las fuentes de ahora? (None: no hay copia generada.) Solo de los agentes
    que están aquí: de uno que se permite y no está instalado no hay nada que mirar."""
    f = leer_fuentes(maquina)
    salida: Dict[str, Optional[bool]] = {}
    for a in [x for x in AGENTES if instalar.aqui(x, maquina)]:
        actual = leer_texto(destino(a, maquina))
        h = huella_de(actual)
        if h is None or not f.comun:
            salida[a] = None
            continue
        salida[a] = h == huella_de(componer(a, maquina, f))
    return salida
