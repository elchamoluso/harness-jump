"""La memoria de cada proyecto (y la común del Cerebro), y cómo la ve Claude.

Formato estándar compatible con Claude Code:
- una nota por archivo, con frontmatter (name, description, metadata.type y, si solo vale en una
  máquina, maquina: <id>);
- MEMORY.md, el índice que se carga al empezar: una línea por nota, «- [Título](archivo.md) — gancho»,
  agrupadas en secciones «## …»;
- MEMORY-<id>.md, junto a él, el índice de las notas que solo valen en la máquina <id>: lo carga solo esa máquina
  (Claude, el de la memoria común por import en sus reglas; lo demás, el hook);
- handoffs/<nombre>.md, el progreso de lo que queda a medias (no van en el índice de notas: los lista
  el hook).

Claude guarda su memoria en ~/.claude/projects/<carpeta>/memory. Aquí esa carpeta pasa a ser un
symlink a la memoria del proyecto (siempre local → Drive), como hacía el sync.sh de la Mac.
"""

from __future__ import annotations

import os
import re
import shutil
import time
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from . import claude
from .maquina import RAICES_DRIVE
from .proyectos import Mapa, Proyecto
from .runmark import atomic_write_text
from .util import es_indice_de_maquina, home, leer_texto, listar, nfc, nfd, no_es_nota

LIMITE_LINEAS = 200          # lo que carga Claude del índice al empezar
LIMITE_BYTES = 17_000        # Claude Code avisa desde ~17,1 KB de índice, y desde 24,4 KB no lo carga entero
_LINEA = re.compile(r"^\s*-\s*\[[^\]]*\]\(([^)]+)\)")
_FRONT = re.compile(r"^---\n(.*?)\n---\n", re.DOTALL)


def frontmatter(texto: str) -> Dict[str, str]:
    """name, description, type y maquina de una nota (sin yaml: el formato es siempre el mismo)."""
    m = _FRONT.match(texto or "")
    datos: Dict[str, str] = {}
    if not m:
        return datos
    for linea in m.group(1).splitlines():
        mm = re.match(r"^\s*(name|description|type|maquina|harness_fingerprint|evidencia):\s*(.*)$", linea)
        if mm:
            datos[mm.group(1)] = mm.group(2).strip().strip('"').strip("'")
    return datos


def notas(carpeta: str) -> List[str]:
    """Rutas relativas de las notas (también en subcarpetas), sin handoffs/."""
    salida: List[str] = []
    pila = [""]
    while pila:
        rel = pila.pop()
        for e in listar(os.path.join(carpeta, rel)):
            r = os.path.join(rel, e.name) if rel else e.name
            if e.is_dir():
                if e.name != "handoffs" and not e.name.startswith((".", "_")):
                    pila.append(r)
            elif e.name.endswith(".md") and not no_es_nota(e.name) and not e.name.startswith("_"):
                salida.append(r)
    return sorted(salida)


def indices_de_maquina(carpeta: str) -> List[str]:
    """Los MEMORY-<id>.md de una carpeta memoria/: los índices de las notas de cada máquina."""
    return sorted(e.name for e in listar(carpeta) if not e.is_dir() and es_indice_de_maquina(e.name))


def enlaces_del_indice(indice: str) -> List[str]:
    out = []
    for linea in (indice or "").splitlines():
        m = _LINEA.match(linea)
        if m and not re.match(r"^[a-z]+:", m.group(1)):
            out.append(m.group(1).split("#", 1)[0])
    return out


@dataclass
class Revision:
    carpeta: str
    existe: bool
    notas: int = 0
    lineas: int = 0
    bytes: int = 0
    sin_indice: List[str] = field(default_factory=list)       # notas que no están en ningún índice
    rotas: List[str] = field(default_factory=list)            # líneas de un índice sin archivo
    de_maquina: List[str] = field(default_factory=list)       # los MEMORY-<id>.md
    sin_frontmatter: List[str] = field(default_factory=list)
    handoffs: List[str] = field(default_factory=list)
    con_fingerprint: int = 0

    @property
    def problemas(self) -> int:
        return len(self.sin_indice) + len(self.rotas) + (self.lineas > LIMITE_LINEAS) + (self.bytes > LIMITE_BYTES)


def revisar(carpeta: str) -> Revision:
    if not os.path.isdir(carpeta):
        return Revision(carpeta, False)
    indice = leer_texto(os.path.join(carpeta, "MEMORY.md")) or ""
    enlaces = set(enlaces_del_indice(indice))
    de_maquina = indices_de_maquina(carpeta)
    for nombre in de_maquina:       # una nota de una sola máquina está indexada en el MEMORY-<id>.md de la suya
        enlaces |= set(enlaces_del_indice(leer_texto(os.path.join(carpeta, nombre)) or ""))
    lista = notas(carpeta)
    r = Revision(carpeta, True, len(lista), len(indice.splitlines()), len(indice.encode("utf-8")))
    r.de_maquina = de_maquina
    r.sin_indice = [n for n in lista if n not in enlaces]
    r.rotas = sorted(e for e in enlaces if not os.path.isfile(os.path.join(carpeta, e)))
    fms = [(n, frontmatter(leer_texto(os.path.join(carpeta, n), 2048) or "")) for n in lista]
    r.sin_frontmatter = [n for n, fm in fms if not fm]
    r.con_fingerprint = sum(1 for _, fm in fms if fm.get("harness_fingerprint"))
    r.handoffs = sorted(e.name for e in listar(os.path.join(carpeta, "handoffs")) if e.name.endswith(".md"))
    return r


def arreglar(carpeta: str) -> Tuple[int, int]:
    """Añade las notas que no están en ningún índice y quita las líneas rotas de todos (el MEMORY.md y los
    MEMORY-<id>.md). La nota que dice «maquina: <id>» va al MEMORY-<id>.md de su máquina; las demás, al MEMORY.md, en
    «## Sin clasificar»."""
    r = revisar(carpeta)
    rotas = set(r.rotas)
    nuevas_en: Dict[str, List[str]] = {}
    for n in r.sin_indice:
        fm = frontmatter(leer_texto(os.path.join(carpeta, n), 4096) or "")
        titulo = fm.get("name") or os.path.splitext(os.path.basename(n))[0]
        gancho = fm.get("description", "")[:160]
        suyo = f"MEMORY-{fm.get('maquina', '')}.md"
        nuevas_en.setdefault(suyo if es_indice_de_maquina(suyo) else "MEMORY.md", []).append(
            f"- [{titulo}]({n})" + (f" — {gancho}" if gancho else ""))
    for nombre in ["MEMORY.md"] + sorted((set(r.de_maquina) | set(nuevas_en)) - {"MEMORY.md"}):
        ruta = os.path.join(carpeta, nombre)
        lineas = (leer_texto(ruta) or "").splitlines()
        nuevas = [l for l in lineas if not (_LINEA.match(l) and _LINEA.match(l).group(1).split("#", 1)[0] in rotas)]
        if nuevas_en.get(nombre):
            if nombre == "MEMORY.md" and "## Sin clasificar" not in nuevas:
                nuevas += ["", "## Sin clasificar"]
            elif nombre != "MEMORY.md" and not nuevas:
                nuevas = [f"# Las notas que solo valen en «{nombre[len('MEMORY-'):-len('.md')]}»", ""]
            nuevas += nuevas_en[nombre]
        if nuevas != lineas:
            atomic_write_text(ruta, "\n".join(nuevas).rstrip("\n") + "\n")
    return len(r.sin_indice), len(rotas)


def handoffs(carpeta: Optional[str]) -> List[Tuple[str, str]]:
    """(archivo, primera línea con contenido) de cada handoff abierto."""
    if not carpeta:
        return []
    salida = []
    for e in sorted(listar(os.path.join(carpeta, "handoffs")), key=lambda e: e.name):
        if not e.name.endswith(".md"):
            continue
        cabeza = ""
        for linea in (leer_texto(e.path, 2048) or "").splitlines():
            linea = linea.strip().lstrip("#").strip()
            if linea and not linea.startswith(("---", "<!--")):
                cabeza = linea[:160]
                break
        salida.append((e.name, cabeza))
    return salida


# ---------------------------------------------------------------------- Claude

def proyecto_de_carpeta_claude(nombre: str, mapa: Mapa) -> Optional[Proyecto]:
    """El proyecto de una carpeta de ~/.claude/projects, por su nombre (aunque la ruta ya no exista: una
    carpeta renombrada sigue siendo de su Unidad). Gana el prefijo más largo.

    Sin «*», el prefijo vale para la carpeta misma y lo que cuelga de ella (nombre o nombre-…). Con
    «*» (dev/workspace-*), vale cualquier continuación de lo que hay antes del asterisco."""
    h = home()
    reglas: List[Tuple[str, bool, Proyecto]] = []
    for p in mapa.proyectos():
        # Claude nombra la carpeta por la ruta tal como le llega: en NFC o en NFD (la Drive de la Mac). Un silo,
        # más largo que la raíz de su proyecto, gana y conserva su memoria.
        for ruta, proyecto in ([(p.raiz, p)] if p.raiz else []) + mapa.silos(p):
            for forma in dict.fromkeys((nfc(ruta), nfd(ruta))):
                reglas.append((claude.nombre_proyecto(forma), False, proyecto))
    for regla in mapa.locales:
        patron = regla.get("patron", "")
        if "*" in patron:
            reglas.append((claude.nombre_proyecto(os.path.join(h, patron.split("*", 1)[0])), True,
                           mapa.por_nombre(regla.get("proyecto", "Cerebro"))))
        else:
            reglas.append((claude.nombre_proyecto(os.path.join(h, patron)), False,
                           mapa.por_nombre(regla.get("proyecto", "Cerebro"))))
    del_home = claude.nombre_proyecto(h)
    reglas.append((del_home, False, mapa.cerebro()))
    mejor: Optional[Tuple[str, Proyecto]] = None
    for prefijo, comodin, p in reglas:
        casa = nombre.startswith(prefijo) if comodin else (nombre == prefijo or nombre.startswith(prefijo + "-"))
        if casa and (mejor is None or len(prefijo) > len(mejor[0])):
            mejor = (prefijo, p)
    if mejor and mejor[0] == del_home and _de_la_drive(nombre, mapa):
        return None     # de la Drive, pero de ningún proyecto de esta máquina (otro montaje): no es del Cerebro
    return mejor[1] if mejor else None


def _de_la_drive(nombre: str, mapa: Mapa) -> bool:
    m = mapa.maquina
    raices = [m.drive, m.compartidas, m.mydrive, *(os.path.expanduser(r) for r in RAICES_DRIVE)]
    for raiz in raices:
        for forma in dict.fromkeys((nfc(raiz), nfd(raiz))) if raiz else ():
            prefijo = claude.nombre_proyecto(forma)
            if nombre == prefijo or nombre.startswith(prefijo + "-"):
                return True
    return False


@dataclass
class Enlace:
    carpeta: str              # ~/.claude/projects/<nombre>
    destino: Optional[str]    # memoria del proyecto
    estado: str               # «ya enlazada», «enlazar», «sustituir (N notas)», «sin proyecto», «otro enlace»
    proyecto: Optional[str] = None


def plan_enlaces(mapa: Mapa) -> List[Enlace]:
    base = os.path.join(claude.dir_claude(), "projects")
    salida: List[Enlace] = []
    for e in sorted(listar(base), key=lambda e: e.name):
        if not e.is_dir():
            continue
        p = proyecto_de_carpeta_claude(e.name, mapa)
        mem = os.path.join(e.path, "memory")
        if not p or not p.memoria:
            salida.append(Enlace(e.path, None, "sin proyecto"))
            continue
        destino = p.memoria
        if os.path.islink(mem):
            estado = "ya enlazada" if nfc(os.path.realpath(mem)) == nfc(os.path.realpath(destino)) else "otro enlace"
        elif os.path.isdir(mem):
            n = len([x for x in os.listdir(mem) if x.endswith(".md") and not no_es_nota(x)])
            estado = f"sustituir ({n} notas)"
        else:
            estado = "enlazar"
        salida.append(Enlace(e.path, destino, estado, p.nombre))
    return salida


def enlazar(enlace: Enlace, respaldo: str) -> None:
    """Deja ~/.claude/projects/<x>/memory como symlink a la memoria del proyecto. Una carpeta real que
    hubiera se mueve a «respaldo» (nunca se borra)."""
    mem = os.path.join(enlace.carpeta, "memory")
    if enlace.destino is None:
        return
    if os.path.islink(mem):
        os.unlink(mem)
    elif os.path.isdir(mem):
        destino_respaldo = os.path.join(respaldo, os.path.basename(enlace.carpeta))
        os.makedirs(destino_respaldo, exist_ok=True)
        shutil.move(mem, os.path.join(destino_respaldo, f"memory-{time.strftime('%Y%m%d-%H%M%S')}"))
    os.symlink(enlace.destino, mem)
