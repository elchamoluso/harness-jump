#!/usr/bin/env bash
# install.sh — instala agentes-global en esta máquina. Se puede repetir sin miedo.
#
#   ./install.sh                instala o actualiza
#   ./install.sh --desinstalar  quita el enlace ~/.local/bin/agentes (no toca la configuración)
#
# Qué hace (fase 1: solo lo que lee):
#   1. Crea ~/.config/agentes/maquina.conf a partir del ejemplo si no existe, con el id de máquina de
#      gws-cuentas y el montaje de la Drive que encuentre.
#   2. Enlaza bin/agentes como ~/.local/bin/agentes.
set -euo pipefail

_src=$0
while [ -L "$_src" ]; do
    _dir=$(cd -P "$(dirname "$_src")" && pwd)
    _link=$(readlink "$_src")
    case $_link in /*) _src=$_link ;; *) _src=$_dir/$_link ;; esac
done
kit=$(cd -P "$(dirname "$_src")" && pwd)
BIN=$HOME/.local/bin
CONF_DIR=$HOME/.config/agentes
CONF=$CONF_DIR/maquina.conf

paso() { printf '→ %s\n' "$*"; }
fallo() {
    printf '✗ %s\n' "$*" >&2
    exit 1
}

enlazar() { # enlazar <destino> <enlace> — nunca pisa un fichero real
    local destino=$1 enlace=$2
    if [ -L "$enlace" ] || [ ! -e "$enlace" ]; then
        ln -sfn "$destino" "$enlace"
    else
        fallo "$enlace existe y no es un symlink; no lo piso (muévelo y repite)"
    fi
}

if [ "${1-}" = --desinstalar ]; then
    [ -L "$BIN/agentes" ] && rm -f "$BIN/agentes" && paso "quitado $BIN/agentes"
    exit 0
fi

command -v python3 >/dev/null || fallo "falta python3"
python3 -c 'import sys; sys.exit(0 if sys.version_info >= (3, 9) else 1)' || fallo "hace falta Python 3.9 o más"

if [ ! -f "$CONF" ]; then
    mkdir -p "$CONF_DIR"
    maquina=$(grep -m1 '^maquina|' "$HOME/.config/gws-cuentas/cuentas.conf" 2>/dev/null | cut -d'|' -f2 || true)
    [ -n "$maquina" ] || maquina=$(hostname)
    drive=""
    for c in /mnt/shared/GoogleDrive /mnt/chromeos/GoogleDrive; do
        if [ -d "$c/SharedDrives" ]; then drive=$c; break; fi
    done
    sed -e "s#^maquina|.*#maquina|$maquina#" \
        -e "s#^drive|.*#${drive:+drive|$drive}#" \
        "$kit/config/maquina.example.conf" >"$CONF"
    paso "creado $CONF (máquina «${maquina}»${drive:+, Drive en $drive}); revísalo"   # con llaves: sin ellas, el bash de macOS mete el «»» en el nombre
else
    paso "ya existe $CONF (no lo toco)"
fi

mkdir -p "$BIN"
enlazar "$kit/bin/agentes" "$BIN/agentes"
paso "«agentes» → $kit/bin/agentes"
paso "listo: «agentes doctor» revisa la instalación y «agentes» te dice qué ve cada agente aquí"
