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
# Lo que no es del módulo (lo que deja una instalación en su sitio, con sus temporales) no entra en la
# copia: los tests miran $R, nunca $modulo, y así pasan también en un clon instalado (tests/aislamiento.sh).
(cd "$modulo" && tar cf - --exclude=./tests --exclude=./node_modules --exclude=./rutas.config.sh \
    --exclude=./rutas.generated.sh --exclude=./dashboard.html --exclude=./datos.json --exclude=./custom-aliases.sh \
    --exclude=./commands.local.json --exclude=./.serve.log --exclude=./dist --exclude='*.tmp' --exclude='.rutas.generated.sh.*' .) \
    | (cd "$R" && tar xf -)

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
# Los alias cd-* de rutas.generated.sh, y si cada uno lleva a una carpeta que existe. Con alias -p y no con
# el array de alias de bash 4: así corre también con el bash 3.2 de macOS.
alias_que_hay() {
    bash -c '
        shopt -s expand_aliases
        . "$1" >/dev/null 2>&1
        alias -p | sed -n "s/^alias \(cd-[^=]*\)=.*/\1/p" | LC_ALL=C sort | while read -r a; do
            if ( eval "$a" ) >/dev/null 2>&1; then printf "%s\n" "$a"; else printf "%s ROTO\n" "$a"; fi
        done
    ' _ "$R/rutas.generated.sh"
}
adonde() { # adonde <alias>: la carpeta a la que lleva
    bash -c 'shopt -s expand_aliases; . "$1" >/dev/null 2>&1; eval "$2" && pwd' _ "$R/rutas.generated.sh" "$1"
}
resumen() {
    printf '\n%d bien, %d mal\n' "$pasa" "$falla"
    [ "$falla" -eq 0 ]
}
