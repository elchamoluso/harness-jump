#!/usr/bin/env python3
"""Rehace lib/agentes/largas.py: las --opciones largas de las órdenes que lee el cortafuegos.

Las saca de la ayuda de cada orden de esta máquina (--help; xz --long-help, porque su --help no las dice todas; y
git <sub> -h dentro de un repo temporal). Una que sale también sin «=» (sort --check y --check=quiet) lleva el valor
opcional, pegado con «=»: no se come la palabra siguiente. Las de rsync,
zip y awk (gawk y mawk) van a mano, desde su manual: en la máquina en que se hizo no estaban, o su ayuda no dice las
--largas. Uso: python3 scripts/largas.py   (escribe lib/agentes/largas.py)
"""

import os
import re
import subprocess
import sys
import tempfile
import textwrap

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DESTINO = os.path.join(RAIZ, "lib", "agentes", "largas.py")

# Las de getopt_long, argp o parse-options: aceptan una abreviatura que solo encaje con una opción.
GNU = ["rm", "rmdir", "unlink", "tee", "link", "mkfifo", "mknod", "mkdir", "touch", "truncate", "fallocate", "shred",
       "chmod", "chown", "chgrp", "mv", "cp", "ln", "install", "sort", "uniq", "split", "csplit", "mktemp", "tar",
       "cpio", "sed", "wget", "gzip", "xz", "grep"]
AYUDA = {"xz": "--long-help"}      # la que dice todas sus --largas (xz --help se calla --files y --files0)
ALIAS = {"gunzip": "gzip", "unxz": "xz", "lzma": "xz", "unlzma": "xz", "gawk": "awk", "mawk": "awk", "nawk": "awk"}
# git <sub> y sus subórdenes (stash push, config set…), juntas. submodule no: su capa de shell no abrevia.
GIT = {
    "config": ["", "get", "set", "list", "unset", "rename-section", "remove-section", "edit", "--list"],
    "branch": [""], "tag": [""], "clone": [""], "init": [""], "archive": [""], "format-patch": [""],
    "worktree": ["", "add", "list", "lock", "move", "prune", "remove", "repair", "unlock"],
    "remote": ["", "add", "rename", "remove", "set-head", "set-branches", "get-url", "set-url", "show", "prune",
               "update"],
    "stash": ["", "push", "save", "list", "show", "drop", "pop", "apply", "branch", "clear", "create", "store"],
    "notes": ["", "add", "copy", "append", "edit", "show", "merge", "remove", "prune", "get-ref", "list"],
    "reflog": ["", "show", "expire", "delete", "exists"],
    "bundle": ["", "create", "verify", "list-heads", "unbundle"],
}
# (todas, con valor obligatorio), sin los «--».
A_MANO = {
    # rsync 3.2/3.3 (rsync --help). El de Samba no abrevia (popt); openrsync, que es el rsync de macOS, sí.
    "rsync": (
        "verbose info debug stderr quiet no-motd checksum archive recursive relative no-implied-dirs backup backup-dir "
        "suffix update inplace append append-verify dirs old-dirs mkpath links copy-links copy-unsafe-links safe-links "
        "munge-links copy-dirlinks keep-dirlinks hard-links perms executability chmod acls xattrs owner group devices "
        "copy-devices write-devices specials times atimes open-noatime crtimes omit-dir-times omit-link-times super "
        "fake-super sparse preallocate dry-run whole-file checksum-choice one-file-system block-size rsh rsync-path "
        "existing ignore-existing remove-source-files del delete delete-before delete-during delete-delay "
        "delete-after delete-excluded ignore-missing-args delete-missing-args ignore-errors force max-delete max-size "
        "min-size max-alloc partial partial-dir delay-updates prune-empty-dirs numeric-ids usermap groupmap chown "
        "timeout contimeout ignore-times size-only modify-window temp-dir fuzzy compare-dest copy-dest link-dest "
        "compress compress-choice compress-level skip-compress cvs-exclude filter exclude exclude-from include "
        "include-from files-from from0 old-args secluded-args protect-args trust-sender copy-as address port sockopts "
        "blocking-io outbuf stats 8-bit-output human-readable progress itemize-changes remote-option out-format "
        "log-file log-file-format log-format password-file early-input list-only bwlimit stop-after stop-at fsync "
        "write-batch only-write-batch read-batch protocol iconv checksum-seed ipv4 ipv6 version help daemon config "
        "dparam no-detach zc zl cc inc-recursive i-r",
        "info debug stderr backup-dir suffix chmod block-size rsh rsync-path max-delete max-size min-size max-alloc "
        "partial-dir usermap groupmap chown timeout contimeout modify-window temp-dir compare-dest copy-dest "
        "link-dest checksum-choice compress-choice compress-level skip-compress filter exclude exclude-from include "
        "include-from files-from copy-as address port sockopts outbuf remote-option out-format log-file "
        "log-file-format log-format password-file early-input bwlimit stop-after stop-at write-batch "
        "only-write-batch read-batch protocol iconv checksum-seed config dparam zc zl cc"),
    # Info-ZIP zip 3.0 (zip -h2).
    "zip": (
        "ascii adjust-sfx archive-clear archive-set binary temp-path entry-comments preserve-case delete display-bytes "
        "display-counts display-dots display-globaldots dot-size display-usize display-volume no-dir-entries "
        "difference-archive encrypt longnames freshen fix fixfix fifo filesync grow help more-help include "
        "no-image ignore-case junk-paths absolute-path junk-sfx DOS-names to-crlf log-append logfile-path log-info "
        "from-crlf license move must-match suffixes no-wild notes latest-time output-file paths password quiet "
        "recurse-paths recurse-patterns regex split-size split-pause split-bell split-verbose system-hidden "
        "show-command show-debug show-files show-options show-unicode show-just-unicode from-date before-date test "
        "unzip-command update copy-entries unicode verbose VMS-portable VMS-versions VMS-dot-versions "
        "wild-stop-dirs exclude no-extra symlinks archive-comment compression-method use-privileges names-stdin "
        "volume-label",
        "temp-path dot-size include logfile-path suffixes output-file password split-size from-date before-date "
        "unzip-command unicode exclude compression-method"),
    # gawk 5.3 (gawk --help) y mawk 1.3.4, que acepta como --largas sus -W (mawk -W usage): awk puede ser cualquiera.
    "awk": (
        "assign bignum characters-as-bytes copyright csv debug dump-variables exec field-separator file gen-pot help "
        "include lint lint-old load no-optimize non-decimal-data optimize persist posix pretty-print profile "
        "re-interval sandbox source traditional trace use-lc-numeric version dump interactive random sprintf usage",
        "assign exec field-separator file include load source random sprintf"),
}
SPEC = re.compile(r"(?<![\w-])--(\[no-\])?([A-Za-z0-9][A-Za-z0-9_-]*)(\[=|\[<|=| <)?")


def ayuda(argv, cwd=None):
    env = dict(os.environ, LC_ALL="C", LANG="C", COLUMNS="200", GIT_PAGER="cat", PAGER="cat")
    r = subprocess.run(argv, capture_output=True, text=True, env=env, timeout=20, cwd=cwd)
    return r.stdout + r.stderr


def leer(texto):
    """(todas, con valor obligatorio) de una ayuda: «--x=VALOR» o «--x <valor>» lo llevan; «--x[=VALOR]», opcional."""
    todas, req, opt, sueltas = set(), set(), set(), set()
    lineas = [l for l in texto.splitlines() if not re.match(r"(?i)\s*(usage|or):", l)]
    for m in SPEC.finditer("\n".join(lineas)):
        no, nombre, spec = m.groups()
        todas.update([nombre] + (["no-" + nombre] if no else []))
        if spec in ("=", " <"):
            req.add(nombre)
        elif spec in ("[=", "[<"):
            opt.add(nombre)
    for linea in lineas:                     # «-c, --check, --check=diagnose-first»: sin valor también vale
        definicion = re.match(r"\s*(-\S.*?)(?:\s{2,}|$)", linea)
        if definicion:
            sueltas.update(m.group(2) for m in SPEC.finditer(definicion.group(1)) if not m.group(3))
    return sorted(todas), sorted(req - opt - sueltas)


def version(argv):
    return re.sub(r" built on .*", "", ayuda(argv).splitlines()[0].strip())


def main():
    datos = {}
    for o in GNU:
        datos[o] = leer(ayuda([o, AYUDA.get(o, "--help")]))
        if not datos[o][0]:
            sys.exit(f"{o}: sin --largas en su ayuda (¿no está instalada?)")
    with tempfile.TemporaryDirectory() as repo:
        subprocess.run(["git", "init", "-q", repo], check=True)
        for s, subs in GIT.items():
            datos["git " + s] = leer("\n".join(ayuda(["git", s] + ([x] if x else []) + ["-h"], repo) for x in subs))
    for o, (todas, req) in A_MANO.items():
        datos[o] = (sorted(todas.split()), sorted(req.split()))
    versiones = ", ".join(version(a) for a in (["cp", "--version"], ["tar", "--version"], ["sed", "--version"],
                                                ["wget", "--version"], ["cpio", "--version"], ["gzip", "--version"],
                                                ["xz", "--version"], ["fallocate", "--version"], ["git", "--version"]))
    lineas = [
        '"""Las --opciones largas de las órdenes que lee el cortafuegos (shell.opciones): todas, y las que llevan un',
        "valor obligatorio, que puede ir en la palabra siguiente. Todas estas órdenes aceptan una abreviatura que solo",
        'encaje con una opción (getopt_long, argp o parse-options): «cp --target-dir=X» es «--target-directory=X».',
        "",
        "Lo escribe scripts/largas.py, desde la ayuda de cada orden; rsync, zip y awk, a mano. No se edita a mano.",
        *textwrap.wrap("Hecho con: " + versiones + ".", 116),
        '"""',
        "",
        "from typing import Dict, FrozenSet, Tuple",
        "",
        "_LARGAS = {",
    ]
    for o in sorted(datos):
        todas, req = datos[o]
        lineas.append(f"    {o!r}: (")
        for parte in (todas, req):
            texto = " ".join(parte)
            trozos = textwrap.wrap(texto, 104, break_long_words=False, break_on_hyphens=False) or [""]
            lineas += [f"        {t + (' ' if k < len(trozos) - 1 else '')!r}" for k, t in enumerate(trozos)]
            lineas[-1] += ","
        lineas.append("    ),")
    lineas += [
        "}",
        f"_ALIAS = {ALIAS!r}",
        "",
        "# orden (o «git <sub>») -> (todas sus --largas, las que llevan valor obligatorio)",
        "LARGAS_DE: Dict[str, Tuple[Tuple[str, ...], FrozenSet[str]]] = {",
        "    o: (tuple(\"--\" + n for n in todas.split()), frozenset(\"--\" + n for n in valor.split()))",
        "    for o, (todas, valor) in _LARGAS.items()",
        "}",
        "LARGAS_DE.update({a: LARGAS_DE[o] for a, o in _ALIAS.items()})",
        "",
    ]
    with open(DESTINO, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lineas))
    print(f"{DESTINO}: {len(datos)} órdenes, {sum(len(t) for t, _ in datos.values())} --largas")


if __name__ == "__main__":
    main()
