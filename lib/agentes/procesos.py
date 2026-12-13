"""Los procesos de arriba: la línea de órdenes, el padre y la carpeta de un proceso (para el cortafuegos de agy).

En Linux, y en las pruebas con un /proc falso, salen de /proc/<pid>/cmdline, stat y cwd. La Mac no tiene /proc: lo
mismo sale de sysctl (KERN_PROCARGS2, la línea de órdenes) y de libproc (proc_pidinfo: PROC_PIDTBSDINFO para el
padre y PROC_PIDVNODEPATHINFO para la carpeta), por ctypes. Medido el 2026-12-05 en macOS 27.2 (arm64): unos 15 µs
por proceso, y da los argumentos exactos, también los que llevan espacios.

Un proceso que no se puede leer (no existe, o es de otro usuario, como launchd) da OSError, y quien pregunta deja de
subir: entonces no hay encargo, y en un encargo, ante la duda, no se escribe.
"""

from __future__ import annotations

import ctypes
import os
import struct
import sys
from typing import List, Optional

PROC = "/proc"

# sysctl
CTL_KERN = 1
KERN_PROCARGS2 = 49
# libproc (sys/proc_info.h)
PROC_PIDTBSDINFO = 3
TAM_BSDINFO = 136                    # sizeof(struct proc_bsdinfo)
DESPL_PPID = 16                      # pbi_flags, pbi_status, pbi_xstatus, pbi_pid y, luego, pbi_ppid (uint32)
PROC_PIDVNODEPATHINFO = 9
TAM_VNODE_INFO = 152                 # sizeof(struct vnode_info)
MAXPATHLEN = 1024
TAM_VNODEPATHINFO = 2 * (TAM_VNODE_INFO + MAXPATHLEN)   # pvi_cdir (la carpeta) y pvi_rdir

_libc = None
_libproc = None


def es_mac(proc: str = PROC) -> bool:
    """¿Se leen los procesos con las llamadas de macOS? Solo con el /proc de verdad, en una Mac (que no lo tiene)."""
    return proc == PROC and sys.platform == "darwin" and not os.path.isdir(PROC)


def _bibliotecas():
    global _libc, _libproc
    if _libproc is None:
        _libc = ctypes.CDLL(None, use_errno=True)
        _libproc = ctypes.CDLL("/usr/lib/libproc.dylib", use_errno=True)
        _libproc.proc_pidinfo.argtypes = [ctypes.c_int, ctypes.c_int, ctypes.c_uint64, ctypes.c_void_p, ctypes.c_int]
        _libproc.proc_pidinfo.restype = ctypes.c_int
        _libc.sysctl.argtypes = [ctypes.POINTER(ctypes.c_int), ctypes.c_uint, ctypes.c_void_p,
                                 ctypes.POINTER(ctypes.c_size_t), ctypes.c_void_p, ctypes.c_size_t]
        _libc.sysctl.restype = ctypes.c_int
    return _libc, _libproc


def _pid(pid: int) -> int:
    pid = int(pid)
    if pid <= 0:
        raise OSError(f"pid {pid} no vale")
    return pid


# --- macOS -----------------------------------------------------------------------------------------------------
def _argv_mac(pid: int) -> List[str]:
    libc, _ = _bibliotecas()
    mib = (ctypes.c_int * 3)(CTL_KERN, KERN_PROCARGS2, _pid(pid))
    tam = ctypes.c_size_t(0)
    if libc.sysctl(mib, 3, None, ctypes.byref(tam), None, 0) != 0:
        raise OSError(ctypes.get_errno(), f"sysctl KERN_PROCARGS2 {pid}")
    buf = ctypes.create_string_buffer(tam.value)
    if libc.sysctl(mib, 3, buf, ctypes.byref(tam), None, 0) != 0:
        raise OSError(ctypes.get_errno(), f"sysctl KERN_PROCARGS2 {pid}")
    crudo = buf.raw[:tam.value]
    if len(crudo) < 4:
        raise OSError(f"KERN_PROCARGS2 {pid}: corto")
    argc = struct.unpack_from("i", crudo, 0)[0]
    # argc, la ruta del ejecutable, ceros de relleno y luego argv[0..argc-1] (y el entorno, que no se mira).
    resto = crudo[4:]
    fin = resto.find(b"\0")
    if fin < 0 or argc < 0:
        raise OSError(f"KERN_PROCARGS2 {pid}: sin forma")
    partes = resto[fin:].lstrip(b"\0").split(b"\0")
    if len(partes) < argc:
        raise OSError(f"KERN_PROCARGS2 {pid}: faltan argumentos")
    # Como /proc/<pid>/cmdline en cortafuegos: sin los argumentos vacíos.
    return [p.decode("utf-8", "replace") for p in partes[:argc] if p]


def _info_mac(pid: int, sabor: int, tam: int) -> bytes:
    _, libproc = _bibliotecas()
    buf = ctypes.create_string_buffer(tam)
    n = libproc.proc_pidinfo(_pid(pid), sabor, 0, buf, tam)
    if n != tam:
        raise OSError(ctypes.get_errno(), f"proc_pidinfo({pid}, {sabor}) dio {n} bytes")
    return buf.raw


def _padre_mac(pid: int) -> int:
    return struct.unpack_from("I", _info_mac(pid, PROC_PIDTBSDINFO, TAM_BSDINFO), DESPL_PPID)[0]


def _carpeta_mac(pid: int) -> str:
    crudo = _info_mac(pid, PROC_PIDVNODEPATHINFO, TAM_VNODEPATHINFO)
    ruta = crudo[TAM_VNODE_INFO:TAM_VNODE_INFO + MAXPATHLEN].split(b"\0", 1)[0].decode("utf-8", "surrogateescape")
    if not ruta.startswith("/"):
        raise OSError(f"proc_pidinfo({pid}): sin carpeta")
    return ruta


# --- Lo común --------------------------------------------------------------------------------------------------
def argv(pid: int, proc: str = PROC) -> List[str]:
    """La línea de órdenes del proceso, sin los argumentos vacíos. OSError si no se puede leer."""
    if es_mac(proc):
        return _argv_mac(pid)
    with open(os.path.join(proc, str(pid), "cmdline"), "rb") as fh:
        return [a.decode("utf-8", "replace") for a in fh.read().split(b"\0") if a]


def padre(pid: int, proc: str = PROC) -> int:
    """El pid del padre. OSError o ValueError si no se puede leer."""
    if es_mac(proc):
        return _padre_mac(pid)
    with open(os.path.join(proc, str(pid), "stat"), encoding="utf-8", errors="replace") as fh:
        return int(fh.read().rsplit(")", 1)[1].split()[1])       # el campo 4, tras «pid (nombre) estado»


def carpeta(pid: int, proc: str = PROC) -> Optional[str]:
    """La carpeta de trabajo del proceso, o None si no se puede leer."""
    try:
        if es_mac(proc):
            return _carpeta_mac(pid)
        return os.readlink(os.path.join(proc, str(pid), "cwd"))
    except (OSError, ValueError):
        return None
