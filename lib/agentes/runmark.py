"""Atomic file writes, stable tree fingerprints, and execution completion markers.

Adapted from Google Research's Harness2 (`harness2/core/runmark.py`): never leave partial
files behind on slow/FUSE mounts (like 9p Drive or macOS FileProvider), and fingerprint
harness trees deterministically so unchanged configs and valid cached runs are skipped safely.
"""

from __future__ import annotations

import hashlib
import json
import os
import stat
import tempfile
import time
from pathlib import Path
from typing import Any, Dict, Optional

MARK = ".adapt_complete"
VERSION = 1


_IGNORED_DIRS = frozenset({
    "__pycache__", ".git", ".venv", "venv", "node_modules",
    "secrets", ".ssh", ".gnupg", ".aws", ".config", ".cache", ".local",
})


def _ignored(p: Path) -> bool:
    return (
        any(part in _IGNORED_DIRS for part in p.parts)
        or p.suffix in (".pyc", ".pyo")
        or p.name == ".DS_Store"
        or p.name.endswith(".tmp")
    )


def _walk_sorted_files(base: Path):
    """Yield sorted files under `base`, pruning sensitive or noisy directories before descending."""
    for dirpath, dirnames, filenames in os.walk(base, followlinks=False):
        dirnames[:] = sorted(d for d in dirnames if d not in _IGNORED_DIRS)
        for fn in sorted(filenames):
            p = Path(dirpath) / fn
            if p.name == MARK or _ignored(p):
                continue
            if p.is_file():
                yield p


def _en_drive(target: str) -> bool:
    """¿`target` (ya resuelto) está en la Drive? Según maquina.conf y, si no se puede cargar, los montajes conocidos."""
    from . import maquina  # aquí y no arriba: maquina no debe depender de runmark al importarse

    try:
        return maquina.cargar().en_drive(target)
    except Exception:  # noqa: BLE001 — sin maquina.conf legible, al menos los montajes conocidos
        for r in maquina.RAICES_DRIVE:
            base = os.path.realpath(os.path.expanduser(r)).rstrip(os.sep)
            if target == base or target.startswith(base + os.sep):
                return True
        return False


def _escribir_en_su_sitio(target: str, content: str, mode: Optional[int]) -> None:
    with open(target, "w", encoding="utf-8") as fh:
        fh.write(content)
        fh.flush()
        os.fsync(fh.fileno())
    if mode is not None:
        try:
            os.chmod(target, mode)
        except OSError:
            pass  # la Drive no guarda permisos


def _modo_nuevo() -> int:
    """Mode for a new file, as a plain open() would give it: 0o666 minus the process umask (mkstemp would give 0600)."""
    actual = os.umask(0)
    os.umask(actual)
    return 0o666 & ~actual


def atomic_write_text(path: str, content: str, mode: Optional[int] = None) -> None:
    """Write UTF-8 text atomically via a sibling temp file, fsync, preserving mode/symlinks, and os.replace.

    In the Drive no temp file is created (Cerebro rule: no temporaries in the Drive; DriveFS would upload them):
    the file is written in place, as the kit did before atomic writes.
    """
    target = os.path.realpath(os.path.expanduser(path))
    parent = os.path.dirname(target)
    os.makedirs(parent, exist_ok=True)
    if _en_drive(target):
        _escribir_en_su_sitio(target, content, mode)
        return
    if mode is None:
        try:
            mode = stat.S_IMODE(os.stat(target).st_mode)
        except OSError:
            mode = _modo_nuevo()
    fd, tmp_path = tempfile.mkstemp(prefix=f".{os.path.basename(target)}.", suffix=".tmp", dir=parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(content)
            fh.flush()
            os.fsync(fh.fileno())
        os.chmod(tmp_path, mode)
        os.replace(tmp_path, target)
    except Exception:
        try:
            os.unlink(tmp_path)
        except OSError:
            pass
        raise


def tree_fingerprint(root: Optional[str]) -> str:
    """Return a 16-hex SHA-256 digest of a directory tree, 'base' if None, or 'absent' if missing."""
    if root is None:
        return "base"
    base = Path(os.path.expanduser(str(root)))
    if not base.is_dir():
        return "absent"
    h = hashlib.sha256()
    for p in _walk_sorted_files(base):
        h.update(str(p.relative_to(base)).encode("utf-8"))
        h.update(b"\0")
        try:
            h.update(p.read_bytes())
        except OSError:
            h.update(b"<unreadable>")
        h.update(b"\0")
    return h.hexdigest()[:16]


def inputs_fingerprint(prompt_text: str, files_dir: Optional[str] = None) -> str:
    """Stable digest of a task prompt plus any sorted source files under files_dir."""
    h = hashlib.sha256()
    h.update(b"prompt\0")
    h.update(str(prompt_text).encode("utf-8"))
    h.update(b"\0")
    root = Path(os.path.expanduser(str(files_dir))) if files_dir is not None else None
    if root is not None and root.is_dir():
        for p in _walk_sorted_files(root):
            h.update(str(p.relative_to(root)).encode("utf-8"))
            h.update(b"\0")
            try:
                h.update(p.read_bytes())
            except OSError:
                h.update(b"<unreadable>")
            h.update(b"\0")
    return h.hexdigest()[:16]


def mark_complete(
    where: str,
    *,
    run_id: str,
    harness_dir: Optional[str] = None,
    inputs: Optional[str] = None,
    extra: Optional[Dict[str, Any]] = None,
) -> str:
    """Atomically write a completion marker inside `where` after a run finishes cleanly."""
    payload: Dict[str, Any] = {
        "version": VERSION,
        "run_id": run_id,
        "at": time.time(),
        "harness": tree_fingerprint(harness_dir),
    }
    if extra:
        payload.update(extra)
    if inputs is not None:
        payload["inputs"] = inputs
    marker_path = os.path.join(os.path.expanduser(str(where)), MARK)
    atomic_write_text(marker_path, json.dumps(payload, indent=2, sort_keys=True) + "\n")
    return marker_path


def read_mark(where: str) -> Optional[Dict[str, Any]]:
    """Read and parse the completion marker in `where`, or return None if absent/invalid."""
    marker_path = os.path.join(os.path.expanduser(str(where)), MARK)
    try:
        with open(marker_path, encoding="utf-8") as fh:
            data = json.load(fh)
        return data if isinstance(data, dict) else None
    except (OSError, ValueError):
        return None


def is_complete(
    where: str,
    *,
    harness_dir: Optional[str] = None,
    match_harness: bool = True,
    inputs: Optional[str] = None,
) -> bool:
    """Check whether `where` holds a valid completion marker matching harness and inputs."""
    data = read_mark(where)
    if not data or data.get("version") != VERSION:
        return False
    if match_harness and data.get("harness") != tree_fingerprint(harness_dir):
        return False
    if inputs is not None and data.get("inputs") != inputs:
        return False
    return True
