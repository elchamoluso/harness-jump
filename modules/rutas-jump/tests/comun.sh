# shellcheck shell=bash
# tests/comun.sh — sandbox y utilidades compartidas por los tests de rutas-jump: sin red y sin tocar el
# $HOME real. Cada test trabaja en una copia del módulo ($R), porque los scripts escriben junto a sí
# mismos (rutas.config.sh, rutas.generated.sh, dashboard.html).
set -u
modulo=$(cd "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")/.." && pwd)
T=$(mktemp -d)
trap 'rm -rf "$T"' EXIT
export HOME="$T/home" SHELL=/bin/bash
unset RUTAS_DIR RUTAS_PORT RUTAS_HOST LLAVE_HOME DRIVE
mkdir -p "$HOME"
R="$T/rutas"
mkdir -p "$R"
# Lo que no es del módulo (lo que deja una instalación en su sitio) no entra en la copia.
(cd "$modulo" && tar cf - --exclude=./tests --exclude=./node_modules --exclude=./rutas.config.sh \
    --exclude=./rutas.generated.sh --exclude=./dashboard.html --exclude=./custom-aliases.sh \
    --exclude=./commands.local.json --exclude=./.serve.log .) | (cd "$R" && tar xf -)

pasa=0
falla=0
esperar() { # esperar <descripción> <esperado> <obtenido>
    if [ "$3" = "$2" ]; then
        pasa=$((pasa + 1))
        printf '  ✓ %s\n' "$1"
    else
        falla=$((falla + 1))
        printf '  ✗ %s\n      esperado: «%s»\n      obtenido: «%s»\n' "$1" "$2" "$3"
    fi
}
contiene() { # contiene <descripción> <aguja> <pajar>
    case $3 in
        *"$2"*) pasa=$((pasa + 1)); printf '  ✓ %s\n' "$1" ;;
        *) falla=$((falla + 1)); printf '  ✗ %s\n      no contiene: «%s»\n' "$1" "$2" ;;
    esac
}
no_contiene() { # no_contiene <descripción> <aguja> <pajar>
    case $3 in
        *"$2"*) falla=$((falla + 1)); printf '  ✗ %s\n      contiene: «%s»\n' "$1" "$2" ;;
        *) pasa=$((pasa + 1)); printf '  ✓ %s\n' "$1" ;;
    esac
}
resumen() {
    printf '\n%d bien, %d mal\n' "$pasa" "$falla"
    [ "$falla" -eq 0 ]
}
