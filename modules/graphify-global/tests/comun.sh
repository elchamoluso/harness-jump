# shellcheck shell=bash
# tests/comun.sh — sandbox y utilidades compartidas por los tests (sin red, sin tocar el
# $HOME real). Monta un árbol que imita el Drive de ChromeOS, un HOME temporal con un repo git,
# una configuración de proyectos y un graphify falso que apunta cómo lo llaman.
set -u
kit=$(cd "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")/.." && pwd)
T=$(mktemp -d)
trap 'rm -rf "$T"' EXIT
PATH_REAL=$PATH
export HOME=$T/home GRAFOS_CONF=$T/proyectos.conf GRAFOS_DATOS=$T/datos GRAFOS_CACHE=$T/cache
export GRAFOS_DRIVE=$T/mnt/shared/GoogleDrive REGISTRO=$T/registro
unset GRAPHIFY_OUT CLAUDE_PROJECT_DIR ANTHROPIC_API_KEY
D=$GRAFOS_DRIVE
FORM=$D/SharedDrives/Formación
ASOC="$D/SharedDrives/Asociación Local"
mkdir -p "$FORM/01-sub/x/y" "$ASOC/02 comites/y z" "$D/SharedDrives/Suelta/a" "$D/MyDrive" \
    "$HOME/dev/app/src/sub" "$HOME/dev/appx" "$T/mnt/chromeos" "$T/fuera"
ln -s ../shared "$T/mnt/chromeos/shared"
ln -s app "$HOME/dev/app-enlace"
git -C "$HOME/dev/app" init -q
cat >"$GRAFOS_CONF" <<CONF
# configuración de prueba
proyecto|formacion|$FORM|drive
proyecto|asociacion|  $ASOC  |drive
proyecto|app|~/dev/app|repo
proyecto|sub-form|$FORM/01-sub/x|drive
avisos|asociacion|completo
excluir|formacion|borradores/
excluir|formacion|*.tmp
CONF

# graphify y python falsos: apuntan (añadiendo) argumentos, entorno y stdin.
F=$T/falsos
mkdir -p "$F" "$T/bin" "$T/conclaude"
cat >"$F/graphify" <<'FAKE'
#!/usr/bin/env bash
entrada=""
[ "${1-}" = hook-guard ] && entrada=$(cat)
{
    printf 'args=%s\n' "$*"
    printf 'pwd=%s\n' "$PWD"
    printf 'out=%s\n' "${GRAPHIFY_OUT-<no>}"
    printf 'claude=%s\n' "$(command -v claude || echo no)"
    printf 'clave=%s\n' "${ANTHROPIC_API_KEY-<no>}"
    printf 'tips=%s workers=%s\n' "${GRAPHIFY_NO_TIPS-}" "${GRAPHIFY_MAX_WORKERS-}"
    printf 'stdin=%s\n' "$entrada"
    printf -- '--\n'
} >>"$REGISTRO"
[ "${1-}" = hook-guard ] && printf '{"aviso":"graphify"}'
exit 0
FAKE
printf '#!/bin/sh\nexit 0\n' >"$F/python"
printf '#!/bin/sh\necho claude\n' >"$T/conclaude/claude"
chmod 755 "$F/graphify" "$F/python" "$T/conclaude/claude"
export GRAFOS_GRAPHIFY_BIN=$F/graphify GRAFOS_PYTHON=$F/python
export PATH="$T/conclaude:$PATH_REAL"
ln -s "$kit/bin/graphify-shim" "$T/bin/graphify"
G=$T/bin/graphify
GR=$kit/bin/grafo

registro() { cat "$REGISTRO" 2>/dev/null; }
limpiar_registro() { rm -f "$REGISTRO"; }
grafo_falso() { # grafo_falso <carpeta graphify-out> — un graph.json cualquiera
    mkdir -p "$1"
    printf '{"nodes":[],"links":[]}\n' >"$1/graph.json"
}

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
        *) falla=$((falla + 1)); printf '  ✗ %s\n      no contiene: «%s»\n      en: «%s»\n' "$1" "$2" "$3" ;;
    esac
}
no_contiene() { # no_contiene <descripción> <aguja> <pajar>
    case $3 in
        *"$2"*) falla=$((falla + 1)); printf '  ✗ %s\n      contiene: «%s»\n      en: «%s»\n' "$1" "$2" "$3" ;;
        *) pasa=$((pasa + 1)); printf '  ✓ %s\n' "$1" ;;
    esac
}
resumen() {
    printf '\n%d bien, %d mal\n' "$pasa" "$falla"
    [ "$falla" -eq 0 ]
}
