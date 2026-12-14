"""Onboarding wizard (`agentes init`) for configuring a new workstation and bootstrapping Cerebro."""

from __future__ import annotations

import glob
import os
import shutil
import socket
from typing import Dict, List, Optional

from . import KIT, maquina as mod_maquina
from .maquina import MONTAJES_CONOCIDOS, ruta_conf
from .runmark import atomic_write_text


def _tiene_drive_en(c: str) -> bool:
    return any(
        os.path.isdir(os.path.join(c, sub))
        for sub in ("SharedDrives", "MyDrive", "Shared drives", "My Drive")
    )


def _dir_compartidas(drive_path: str) -> str:
    mac_dir = os.path.join(drive_path, "Shared drives")
    std_dir = os.path.join(drive_path, "SharedDrives")
    if os.path.isdir(mac_dir) and not os.path.isdir(std_dir):
        return mac_dir
    return std_dir


def _dir_mydrive(drive_path: str) -> str:
    mac_dir = os.path.join(drive_path, "My Drive")
    std_dir = os.path.join(drive_path, "MyDrive")
    if os.path.isdir(mac_dir) and not os.path.isdir(std_dir):
        return mac_dir
    return std_dir


def _lineas_montaje(drive_path: str) -> List[str]:
    """The conf lines for a Drive mount: its root and, where they are not the defaults cargar() assumes (on the Mac,
    «Shared drives» and «My Drive»), where the Shared drives and the My Drive are (M6, C13).

    A folder with no Drive layout (no SharedDrives or MyDrive in it) is a plain local folder, for whoever works
    without Google Drive: its subfolders are the projects and the brain is <folder>/Cerebro."""
    lineas = [f"drive|{drive_path}"]
    if not _tiene_drive_en(drive_path):
        lineas.append(f"compartidas|{drive_path}")
        return lineas
    compartidas = _dir_compartidas(drive_path)
    if compartidas != os.path.join(drive_path, "SharedDrives"):
        lineas.append(f"compartidas|{compartidas}")
    mydrive = _dir_mydrive(drive_path)
    if mydrive != os.path.join(drive_path, "MyDrive"):
        lineas.append(f"mydrive|{mydrive}")
    return lineas


def detectar_drive() -> Optional[str]:
    """Return the first mounted Google Drive root found on this machine, or None."""
    candidatos: List[str] = list(MONTAJES_CONOCIDOS) + [
        os.path.expanduser("~/GoogleDrive"),
        os.path.expanduser("~/Drive"),
    ]
    for c in candidatos:
        if _tiene_drive_en(c):
            return c
    for match in sorted(glob.glob(os.path.expanduser("~/Library/CloudStorage/GoogleDrive-*"))):
        if os.path.isdir(match):
            return match
    return None


def _copiar_plantilla_cerebro(cerebro_dir: str) -> List[str]:
    """Copy generic `templates/brain/` files into `cerebro_dir` without overwriting existing files."""
    src_root = os.path.join(KIT, "templates", "brain")
    if not os.path.isdir(src_root):
        return []
    creados: List[str] = []
    mapeo = {
        "projects.example.json": "proyectos.json",
        "mcp.example.json": "mcp.json",
        "rules.example.json": "rules.json",
    }
    for root, _, files in os.walk(src_root):
        rel_dir = os.path.relpath(root, src_root)
        for fname in sorted(files):
            dest_name = mapeo.get(fname, fname) if rel_dir == "." else fname
            src = os.path.join(root, fname)
            dst = os.path.join(cerebro_dir, dest_name) if rel_dir == "." else os.path.join(cerebro_dir, rel_dir, dest_name)
            if os.path.exists(dst):
                continue
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copy2(src, dst)
            creados.append(os.path.relpath(dst, cerebro_dir))
    return creados


def _absoluta(ruta: str) -> str:
    """Una ruta dada a mano («./trabajo», «~/trabajo») como absoluta: maquina.conf se lee desde cualquier carpeta."""
    return os.path.abspath(os.path.expanduser(ruta))


def init_maquina(
    *,
    drive: Optional[str] = None,
    maquina_id: Optional[str] = None,
    dev: str = "~/dev",
    agentes: Optional[str] = None,
    solo_encargos: Optional[str] = None,
    sin_agy: Optional[str] = None,
    mantenedora: bool = False,
    brain_template: bool = False,
    force: bool = False,
) -> Dict[str, object]:
    """Write `~/.config/agentes/maquina.conf` atomically and optionally bootstrap `Cerebro/`.

    The agents (`agentes|`), the agents that only work on Claude's jobs (`solo_encargos|`) and the projects agy stays
    out of (`sin_agy|`) go into a new conf only: an existing one keeps its lines (`sin_aplicar` says which were not
    applied). A combination that `maquina.conf` would reject raises ValueError, and nothing is written."""
    conf_path = ruta_conf()
    existed = os.path.isfile(conf_path)
    wrote_conf = False
    drive_added = False
    cerebro_dir: Optional[str] = None

    pedidas = {k: v for k, v in (("agentes", agentes), ("solo_encargos", solo_encargos), ("sin_agy", sin_agy)) if v}
    sin_aplicar: List[str] = []
    if force or not existed:
        errores = mod_maquina.errores_de_agentes(agentes, solo_encargos, "agentes init")
        if errores:
            raise ValueError("; ".join(errores))
        # Sin --maquina, el id de gws-cuentas, como en install.sh: así las dos herramientas llaman igual a la máquina.
        mid = (maquina_id or mod_maquina.id_de_gcuentas() or socket.gethostname() or "workstation").strip()
        drive_path = _absoluta(drive) if drive else detectar_drive()
        lines = [
            "# Generated by `agentes init`",
            f"maquina|{mid}",
        ]
        if drive_path:
            lines.extend(_lineas_montaje(drive_path))
        lines.append(f"dev|{dev}")
        lines.append(f"mantenedora|{'si' if mantenedora else 'no'}")
        lines.extend(f"{k}|{v}" for k, v in pedidas.items())
        atomic_write_text(conf_path, "\n".join(lines) + "\n", mode=0o644)
        wrote_conf = True
        if drive_path:
            # El Cerebro, donde lo buscarán los demás comandos: el de la configuración recién escrita.
            cerebro_dir = mod_maquina.cargar().cerebro
    else:
        sin_aplicar = [f"{k}|{v}" for k, v in pedidas.items()]
        existente = mod_maquina.cargar()
        mid = existente.id
        drive_path = existente.drive
        if not drive_path:
            # install.sh writes the conf without a Drive when it finds none at the ChromeOS mounts (macOS, other Linux).
            # The Drive init finds or is given is added to it, keys the conf lacks only, so the other commands find
            # the same Cerebro that init fills (C12).
            drive_path = _absoluta(drive) if drive else detectar_drive()
            if drive_path:
                claves = {c[0] for c in mod_maquina.leer_directivas(conf_path) if len(c) > 1 and c[1]}
                nuevas = [ln for ln in _lineas_montaje(drive_path) if ln.split("|", 1)[0] not in claves]
                if nuevas:
                    with open(conf_path, encoding="utf-8") as fh:
                        previo = fh.read()
                    if previo and not previo.endswith("\n"):
                        previo += "\n"
                    atomic_write_text(conf_path, previo + "# Added by `agentes init`\n" + "\n".join(nuevas) + "\n")
                    drive_added = True
                existente = mod_maquina.cargar()
        cerebro_dir = existente.cerebro

    brain_files: List[str] = []
    if brain_template and (cerebro_dir or drive_path):
        if not cerebro_dir and drive_path:
            base = _dir_compartidas(drive_path) if _tiene_drive_en(drive_path) else drive_path
            cerebro_dir = os.path.join(base, "Cerebro")
        if cerebro_dir:
            os.makedirs(cerebro_dir, exist_ok=True)
            brain_files = _copiar_plantilla_cerebro(cerebro_dir)

    return {
        "conf_path": conf_path,
        "wrote_conf": wrote_conf,
        "drive_added": drive_added,
        "existed": existed,
        "maquina": mid,
        "drive": drive_path,
        "cerebro": cerebro_dir,
        "brain_files": brain_files,
        "sin_aplicar": sin_aplicar,
    }
