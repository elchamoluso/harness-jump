"""Utilidades comunes: rutas, tamaños, edades y lectura que nunca revienta.

Todo lo que lee la Drive pasa por aquí: el montaje de Google Drive en Crostini a veces tarda o
devuelve errores raros (Errno 95 con los punteros nativos), y un hook no puede caerse por eso.
"""

from __future__ import annotations

import json
import os
import re
import sys
import time
import unicodedata
from typing import Any, List, Optional, Tuple

# Los .md de una carpeta memoria/ que no son notas: el índice, un README y el AGENTS.md y el puntero CLAUDE.md que
# el protocolo pone en cada carpeta. Aquí y no en memoria.py porque claude.py también cuenta notas, y memoria.py ya
# importa claude.py (importarlo al revés sería circular).
NO_SON_NOTAS = frozenset({"MEMORY.md", "README.md", "AGENTS.md", "CLAUDE.md", "EXPERIENCE.md"})

# El índice de las notas que solo valen en una máquina, junto al MEMORY.md: así el índice que cargan todas no crece
# con lo de cada una, y cada máquina carga solo el suyo.
_INDICE_DE_MAQUINA = re.compile(r"MEMORY-[A-Za-z0-9][A-Za-z0-9._-]*\.md")


def indice_de_maquina(carpeta: str, maquina_id: str) -> str:
    """El MEMORY-<id>.md de una carpeta memoria/: el índice de sus notas que solo valen en esa máquina."""
    return os.path.join(carpeta, f"MEMORY-{maquina_id}.md")


def es_indice_de_maquina(nombre: str) -> bool:
    return bool(_INDICE_DE_MAQUINA.fullmatch(nombre))


def no_es_nota(nombre: str) -> bool:
    """Un .md de una carpeta memoria/ que no es una nota: los de NO_SON_NOTAS y los índices de cada máquina."""
    return nombre in NO_SON_NOTAS or es_indice_de_maquina(nombre)


def home() -> str:
    """El home de ahora (no el del arranque: los tests cambian HOME)."""
    return os.path.expanduser("~")


def expandir(ruta: Optional[str]) -> Optional[str]:
    """~ y rutas relativas → ruta absoluta normalizada (sin resolver symlinks)."""
    if not ruta:
        return None
    return os.path.abspath(os.path.expanduser(ruta))


def real(ruta: str) -> str:
    """Como os.path.realpath, pero si falla devuelve la ruta tal cual."""
    try:
        return os.path.realpath(ruta)
    except OSError:
        return ruta


def materializar_drive() -> bool:
    """macOS: que este proceso pueda leer los ficheros de la Drive que aún no se han descargado.

    Drive para ordenador deja «dataless» lo que no se ha abierto en la Mac (lo que escriben otras máquinas, sobre
    todo). Una sesión normal lo descarga al leerlo, pero un proceso de launchd (el temporizador) recibe EDEADLK,
    «Resource deadlock avoided». Con la política ON, la lectura lo descarga. En otros sistemas no hace nada."""
    if sys.platform != "darwin":
        return False
    try:
        import ctypes
        libc = ctypes.CDLL(None, use_errno=True)
        # <sys/resource.h>: IOPOL_TYPE_VFS_MATERIALIZE_DATALESS_FILES = 3, IOPOL_SCOPE_PROCESS = 0,
        # IOPOL_MATERIALIZE_DATALESS_FILES_ON = 2.
        return libc.setiopolicy_np(3, 0, 2) == 0
    except (OSError, AttributeError):
        return False


def nfc(texto: Optional[str]) -> Optional[str]:
    """La forma NFC. La Drive de la Mac da los nombres con tilde en NFD (listdir, getcwd) y lo escrito a mano
    llega en NFC: se compara en NFC, pero los ficheros se abren con la ruta tal cual."""
    return unicodedata.normalize("NFC", texto) if texto else texto


def nfd(texto: Optional[str]) -> Optional[str]:
    return unicodedata.normalize("NFD", texto) if texto else texto


def bonita(ruta: Optional[str]) -> str:
    """La ruta con ~ en vez del home, para mostrarla."""
    if not ruta:
        return "—"
    h = home()
    if ruta == h:
        return "~"
    if ruta.startswith(h + os.sep):
        return "~" + ruta[len(h):]
    return ruta


def dentro(ruta: str, raiz: str) -> bool:
    """¿Está «ruta» dentro de «raiz» (o es la misma)? Da igual si una viene en NFC y la otra en NFD."""
    ruta, raiz = nfc(ruta), nfc(raiz)
    raiz = raiz.rstrip(os.sep) or os.sep
    return ruta == raiz or ruta.startswith(raiz + os.sep) or raiz == os.sep


def tam(n: Optional[int]) -> str:
    """Bytes con unidades en el estilo de los AGENTS.md: «48,8 KB» (base 1000, como el límite de agy)."""
    if n is None:
        return "—"
    if n < 1000:
        return f"{n} B"
    if n < 1_000_000:
        return f"{n / 1000:.1f} KB".replace(".", ",")
    return f"{n / 1_000_000:.1f} MB".replace(".", ",")


def edad(segundos: float) -> str:
    """«hace 5 min», «hace 3 h», «hace 2 días»."""
    s = max(0, int(segundos))
    if s < 3600:
        return f"hace {max(1, s // 60)} min"
    if s < 86400:
        return f"hace {s // 3600} h"
    d = s // 86400
    return "hace 1 día" if d == 1 else f"hace {d} días"


def edad_de(ruta: str) -> Optional[str]:
    try:
        return edad(time.time() - os.stat(ruta).st_mtime)
    except OSError:
        return None


def tamano(ruta: str) -> Optional[int]:
    """Tamaño de un archivo normal, o None si no existe o no se puede mirar."""
    try:
        st = os.stat(ruta)
    except OSError:
        return None
    return st.st_size if os.path.isfile(ruta) else None


def leer_texto(ruta: str, limite: Optional[int] = None) -> Optional[str]:
    try:
        with open(ruta, encoding="utf-8", errors="replace") as f:
            return f.read(limite) if limite else f.read()
    except OSError:
        return None


def leer_json(ruta: str, defecto: Any = None) -> Any:
    try:
        with open(ruta, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return defecto


def es_dir(ruta: str) -> bool:
    try:
        return os.path.isdir(ruta)
    except OSError:
        return False


def listar(ruta: str) -> list:
    """Entradas de una carpeta (os.DirEntry), o lista vacía si no se puede leer."""
    try:
        with os.scandir(ruta) as it:
            return list(it)
    except OSError:
        return []


def procesos_dentro(ruta: str, proc: str = "/proc") -> List[Tuple[int, str, Optional[float]]]:
    """Los procesos (de este usuario: los demás no se dejan leer) cuya carpeta actual está en «ruta» o debajo:
    [(pid, nombre, cuándo arrancó)]. Con el montaje 9p de la Drive caído, basta uno para que no vuelva a
    montarse: el 2026-10-20 eran cinco demonios de agent-browser del 14 y 15-oct. Sin /proc (la Mac), []."""
    base = ruta.rstrip(os.sep)
    try:
        pids = [p for p in os.listdir(proc) if p.isdigit()]
    except OSError:
        return []
    salida = []
    for pid in pids:
        try:
            cwd = os.readlink(os.path.join(proc, pid, "cwd"))
        except OSError:
            continue
        if cwd != base and not cwd.startswith(base + os.sep):
            continue
        salida.append((int(pid), _nombre_proceso(proc, pid), _arranque(proc, pid)))
    return sorted(salida)


def _nombre_proceso(proc: str, pid: str) -> str:
    """El ejecutable entero (cmdline), que «comm» corta a 15 caracteres."""
    try:
        with open(os.path.join(proc, pid, "cmdline"), "rb") as f:
            primero = f.read().split(b"\0", 1)[0].decode("utf-8", "replace")
        if primero:
            return os.path.basename(primero)
    except OSError:
        pass
    return (leer_texto(os.path.join(proc, pid, "comm")) or "?").strip()


def _arranque(proc: str, pid: str) -> Optional[float]:
    """Cuándo arrancó, en segundos de época: el campo 22 de /proc/<pid>/stat (en ticks desde el arranque
    del sistema) más el «btime» de /proc/stat."""
    try:
        campos = (leer_texto(os.path.join(proc, pid, "stat")) or "").rsplit(")", 1)[1].split()
        arranque = next(int(x.split()[1]) for x in (leer_texto(os.path.join(proc, "stat")) or "").splitlines()
                        if x.startswith("btime "))
        return arranque + int(campos[19]) / os.sysconf("SC_CLK_TCK")
    except (IndexError, ValueError, StopIteration, OSError):
        return None


def ancestros(ruta: str) -> list:
    """De la raíz del sistema a «ruta», incluida: ['/', '/mnt', …, ruta]."""
    partes = []
    p = ruta
    while True:
        partes.append(p)
        padre = os.path.dirname(p)
        if padre == p:
            break
        p = padre
    return list(reversed(partes))
