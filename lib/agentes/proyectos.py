"""Qué proyecto es cada carpeta y dónde está su memoria.

Un proyecto es una Unidad de la Drive (Study, Workspace, Organization, Client...), la
My Drive de la cuenta montada o el Cerebro, que guarda lo común. Los repos y carpetas del home se
reparten por el mapa (`locales`): ~/dev/study/* es de Study, ~/dev/org de Organization… y lo que no
esté en el mapa es del Cerebro.

El mapa vale para todas las máquinas: vive en Cerebro/proyectos.json cuando existe y, mientras no,
en config/proyectos.json del kit.
"""

from __future__ import annotations

import fnmatch
import os
import re
from dataclasses import dataclass, field, replace
from typing import Dict, List, Optional, Tuple

from . import KIT
from .maquina import NOMBRE_CEREBRO, Maquina
from .util import dentro, home, leer_json, nfc, real

NOMBRE_MYDRIVE = "My Drive"
# «memoria»: "@<Proyecto>" en proyectos.json: el proyecto usa la memoria de otro, que sigue siendo su dueño.
# - "@Cerebro": la memoria común (la usó la My Drive de la Mac del 2026-10-17 al 2026-11-15);
# - "@Study": una Unidad satélite (p. ej. un proyecto de equipo) que comparte entregables con el grupo
#   pero guarda en Study la memoria privada del usuario.
# Un proyecto que se apunta a sí mismo, o una cadena que vuelve a uno de sus eslabones, usa su memoria de siempre.
PRESTADA = "@"
MEMORIA_COMUN = PRESTADA + "Cerebro"
# Un silo (dinero real, datos sensibles) guarda su memoria aparte, en <silo>/.claude/memory, y no se mezcla.
MEMORIA_SILO = os.path.join(".claude", "memory")


@dataclass
class Proyecto:
    nombre: str
    tipo: str                 # unidad | cerebro | mydrive
    raiz: Optional[str]       # None si no está montado en esta máquina
    memoria: Optional[str]    # carpeta de su memoria
    patrones_trabajo: List[str] = field(default_factory=list)
    agents_md: str = "carpetas"   # «carpetas» (en cada carpeta de trabajo) o «solo-raiz» (lo pide el proyecto)
    silos: List[str] = field(default_factory=list)   # rutas relativas con su propia memoria (MEMORIA_SILO)
    conservar: List[str] = field(default_factory=list)   # rutas relativas que se guardan a propósito: no se avisa de ellas
    memoria_de: Optional[str] = None   # el dueño de la memoria, si es prestada («@<Proyecto>»); None si es la suya

    @property
    def montado(self) -> bool:
        return bool(self.raiz) and os.path.isdir(self.raiz)

    @property
    def solo_raiz(self) -> bool:
        return self.agents_md == "solo-raiz"

    def se_conserva(self, ruta: str) -> bool:
        """¿Es «ruta» una de las que el proyecto conserva a propósito («conservar» en proyectos.json)? Entonces
        no se avisa de ella aunque parezca muerta: es una decisión tomada, y su porqué va en el «_por_que»."""
        if not self.raiz or not self.conservar or not dentro(ruta, self.raiz):
            return False
        rel = os.path.normpath(os.path.relpath(nfc(ruta), nfc(self.raiz)))   # una en NFC y otra en NFD (la Mac)
        return rel in {os.path.normpath(nfc(c)) for c in self.conservar}


@dataclass
class Ubicacion:
    ruta: str
    proyecto: Optional[Proyecto]
    motivo: str
    git: Optional[str] = None          # raíz del repo git que contiene la ruta, si hay
    en_drive: bool = False

    @property
    def relativa(self) -> str:
        """Ruta dentro de su proyecto ('' en la raíz; la ruta entera si no es de la Drive)."""
        if self.proyecto and self.proyecto.raiz and dentro(self.ruta, self.proyecto.raiz):
            rel = os.path.relpath(nfc(self.ruta), nfc(self.proyecto.raiz))   # una en NFC y otra en NFD (la Mac)
            return "" if rel == "." else rel
        return self.ruta


class Mapa:
    def __init__(self, maquina: Maquina, datos: Optional[dict] = None, origen: Optional[str] = None):
        self.maquina = maquina
        if datos is None:
            origen = ruta_mapa(maquina)
            datos = leer_json(origen, {}) or {}
        self.origen = origen
        self.datos = datos
        self.memoria_defecto = datos.get("memoria", "memoria")
        # Las claves, en NFC: el nombre de una Unidad puede llegar del listado de la Drive en NFD (la Mac).
        self.por_proyecto: Dict[str, dict] = {nfc(k): v for k, v in (datos.get("proyectos", {}) or {}).items()}
        self.locales: List[dict] = datos.get("locales", []) or []
        self.trabajo: Dict[str, List[str]] = {nfc(k): v for k, v in (datos.get("trabajo", {}) or {}).items()}
        patron = datos.get("material") or r"^(?:[._]|99-)"
        self.material = re.compile(patron, re.IGNORECASE)
        self._unidades: Optional[Dict[str, str]] = None

    def unidades(self) -> Dict[str, str]:
        """Las Unidades de esta máquina (se lista la Drive una sola vez por Mapa)."""
        if self._unidades is None:
            self._unidades = self.maquina.unidades()
        return self._unidades

    # ------------------------------------------------------------------ proyectos

    def _proyecto(self, nombre: str, tipo: str, raiz: Optional[str], _cadena: Tuple[str, ...] = ()) -> Proyecto:
        propio = self.por_proyecto.get(nfc(nombre)) or {}
        rel = propio.get("memoria", self.memoria_defecto)
        patrones = list(self.trabajo.get("*", [])) + list(self.trabajo.get(nfc(nombre), []))
        dueno = rel[len(PRESTADA):] if rel.startswith(PRESTADA) else None
        memoria_de = None
        if dueno and nfc(dueno) != nfc(nombre) and nfc(dueno) not in _cadena:
            otro = self._dueno(dueno, _cadena + (nfc(nombre),))
            memoria, memoria_de = otro.memoria, (otro.memoria_de or otro.nombre)
        else:
            # Sin «@», con «@» a sí mismo (el Cerebro no se apunta a sí mismo) o en un ciclo: la suya de siempre.
            rel = self.memoria_defecto if dueno is not None else rel
            memoria = os.path.join(raiz, rel) if raiz else None
        return Proyecto(
            nombre=nombre,
            tipo=tipo,
            raiz=raiz,
            memoria=memoria,
            patrones_trabajo=patrones,
            agents_md=propio.get("agents_md", "carpetas"),
            silos=list(propio.get("silos") or []),
            conservar=list(propio.get("conservar") or []),
            memoria_de=memoria_de,
        )

    def _dueno(self, nombre: str, cadena: Tuple[str, ...]) -> Proyecto:
        """El proyecto que presta su memoria: el Cerebro, la My Drive o una Unidad (sin raíz si aquí no se monta)."""
        if nfc(nombre) == nfc(NOMBRE_CEREBRO):
            return self._proyecto(NOMBRE_CEREBRO, "cerebro", self.maquina.cerebro, cadena)
        if nfc(nombre) == nfc(NOMBRE_MYDRIVE):
            return self._proyecto(NOMBRE_MYDRIVE, "mydrive", self.maquina.mydrive, cadena)
        for n, r in self.unidades().items():
            if nfc(n) == nfc(nombre):
                return self._proyecto(n, "unidad", r, cadena)
        return self._proyecto(nombre, "unidad", None, cadena)

    def silos(self, p: Proyecto) -> List[Tuple[str, Proyecto]]:
        """(ruta del silo, el proyecto con la memoria del silo) de cada silo de «p»."""
        if not p.raiz:
            return []
        salida = []
        for rel in p.silos:
            silo = os.path.join(p.raiz, rel)
            salida.append((silo, replace(p, memoria=os.path.join(silo, MEMORIA_SILO))))
        return salida

    def _con_silo(self, p: Proyecto, ruta: str) -> Proyecto:
        for silo, con_silo in self.silos(p):
            if dentro(ruta, silo):
                return con_silo
        return p

    def cerebro(self) -> Proyecto:
        return self._proyecto(NOMBRE_CEREBRO, "cerebro", self.maquina.cerebro)

    def proyectos(self) -> List[Proyecto]:
        """Todos los proyectos de la Drive de esta máquina: las Unidades, la My Drive y el Cerebro."""
        salida = [self._proyecto(n, "unidad", r) for n, r in self.unidades().items()]
        if self.maquina.mydrive and os.path.isdir(self.maquina.mydrive):
            salida.append(self._proyecto(NOMBRE_MYDRIVE, "mydrive", self.maquina.mydrive))
        salida.append(self.cerebro())
        return salida

    def por_nombre(self, nombre: str) -> Optional[Proyecto]:
        if nombre == NOMBRE_CEREBRO:
            return self.cerebro()
        for p in self.proyectos():
            if nfc(p.nombre) == nfc(nombre):
                return p
        # Una Unidad que esta máquina no monta.
        return self._proyecto(nombre, "unidad", None)

    # ------------------------------------------------------------------ resolver

    def resolver(self, ruta: str) -> Ubicacion:
        p = real(os.path.abspath(os.path.expanduser(ruta)))
        git = raiz_git(p)
        m = self.maquina
        if m.cerebro and dentro(p, real(m.cerebro)):
            return Ubicacion(p, self.cerebro(), "Unidad Cerebro (lo común)", git, True)
        unidades = sorted(self.unidades().items(), key=lambda kv: len(kv[1]), reverse=True)
        for nombre, raiz in unidades:
            if dentro(p, real(raiz)):
                return Ubicacion(p, self._con_silo(self._proyecto(nombre, "unidad", raiz), p), f"Unidad «{nombre}»",
                                 git, True)
        if m.mydrive and dentro(p, real(m.mydrive)):
            return Ubicacion(p, self._con_silo(self._proyecto(NOMBRE_MYDRIVE, "mydrive", m.mydrive), p),
                             "My Drive de la cuenta montada", git, True)
        if m.drive and dentro(p, real(m.drive)):
            return Ubicacion(p, None, "Drive, fuera de las Unidades", git, True)
        if m.en_drive(p):
            # La Mac ve cada Unidad por varias cuentas: por un montaje que no es el suyo, no es de ningún proyecto
            # (si cayera en el Cerebro, el hook le enlazaría la memoria común).
            return Ubicacion(p, None, "Drive, fuera de las Unidades de esta máquina (¿otro montaje?)", git, True)
        h = home()
        if dentro(p, h):
            rel = os.path.relpath(p, h)
            for regla in self.locales:
                patron = regla.get("patron", "")
                if casa_prefijo(rel, patron):
                    nombre = regla.get("proyecto", NOMBRE_CEREBRO)
                    return Ubicacion(p, self.por_nombre(nombre), f"mapa: ~/{patron} → {nombre}", git)
            return Ubicacion(p, self.cerebro(), "home: lo que no es de un proyecto va al Cerebro", git)
        return Ubicacion(p, None, "fuera del home y de la Drive", git)

    # ------------------------------------------------------------------ carpetas

    def es_material(self, nombre: str) -> bool:
        return bool(self.material.search(nombre))

    def ruta_es_material(self, ubicacion: Ubicacion) -> bool:
        """¿Algún tramo de la ruta (dentro del proyecto) es de material o de archivo?"""
        rel = ubicacion.relativa
        if not ubicacion.en_drive or not rel:
            return False
        return any(self.es_material(t) for t in rel.split(os.sep))

    def casa_trabajo(self, proyecto: Proyecto, relativa: str) -> Optional[str]:
        """El patrón de trabajo del proyecto que casa con la ruta relativa, si alguno."""
        for patron in proyecto.patrones_trabajo:
            if casa_glob(relativa, patron):
                return patron
        return None


def ruta_mapa(maquina: Maquina) -> str:
    if maquina.cerebro:
        candidato = os.path.join(maquina.cerebro, "proyectos.json")
        if os.path.isfile(candidato):
            return candidato
    return os.path.join(KIT, "config", "proyectos.json")


def raiz_git(ruta: str) -> Optional[str]:
    """La carpeta más cercana hacia arriba que tiene .git (directorio o archivo), sin lanzar git."""
    p = ruta
    while True:
        if os.path.exists(os.path.join(p, ".git")):
            return p
        padre = os.path.dirname(p)
        if padre == p:
            return None
        p = padre


def _tramos(ruta: str) -> List[str]:
    return [t for t in ruta.split("/") if t not in ("", ".")]


def casa_glob(ruta: str, patron: str) -> bool:
    """Glob por tramos: «*» no cruza «/», «**» vale por cero o más tramos."""
    return _casa(_tramos(ruta), _tramos(patron))


def _casa(ts: List[str], ps: List[str]) -> bool:
    if not ps:
        return not ts
    if ps[0] == "**":
        return any(_casa(ts[i:], ps[1:]) for i in range(len(ts) + 1))
    return bool(ts) and fnmatch.fnmatchcase(ts[0], ps[0]) and _casa(ts[1:], ps[1:])


def casa_prefijo(ruta: str, patron: str) -> bool:
    """¿El principio de la ruta casa con el patrón? (~/dev/study/x/y casa con dev/study/*)"""
    ps = _tramos(patron)
    ts = _tramos(ruta)
    return len(ts) >= len(ps) and _casa(ts[: len(ps)], ps)
