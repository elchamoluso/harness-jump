# shellcheck shell=bash
# tests/comun.sh — sandbox y utilidades de los tests del módulo skillspector: un HOME temporal (nada del de verdad)
# y un uv falso que apunta cómo lo llaman y deja un skillspector falso donde lo dejaría el de verdad.
set -u
modulo=$(cd "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")/.." && pwd)
repo=$(cd "$modulo/../.." && pwd)
HOME_REAL=$HOME
T=$(mktemp -d)
trap 'rm -rf "$T"' EXIT
export HOME="$T/home"
unset UV_TOOL_DIR UV_TOOL_BIN_DIR CLAUDECODE CODEX_THREAD_ID ANTIGRAVITY_AGENT
mkdir -p "$HOME" "$T/falsos"
REGISTRO=$T/uv.log
cat >"$T/falsos/uv" <<FALSO
#!/usr/bin/env bash
printf '%s | UV_TOOL_DIR=%s UV_TOOL_BIN_DIR=%s\n' "\$*" "\${UV_TOOL_DIR-}" "\${UV_TOOL_BIN_DIR-}" >>"$REGISTRO"
if [ "\$1 \$2" = "tool install" ]; then
    mkdir -p "\$UV_TOOL_BIN_DIR"
    printf '#!/usr/bin/env bash\necho "SkillSpector v%s"\n' "\${VERSION_FALSA:-2.13.8}" >"\$UV_TOOL_BIN_DIR/skillspector"
    chmod +x "\$UV_TOOL_BIN_DIR/skillspector"
fi
if [ "\$1 \$2" = "tool uninstall" ]; then rm -f "\$UV_TOOL_BIN_DIR/skillspector"; fi
FALSO
chmod +x "$T/falsos/uv"
PATH_SIN_UV=/usr/bin:/bin
PATH_CON_UV=$T/falsos:/usr/bin:/bin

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
        *"$2"*) falla=$((falla + 1)); printf '  ✗ %s\n      contiene: «%s»\n' "$1" "$2" ;;
        *) pasa=$((pasa + 1)); printf '  ✓ %s\n' "$1" ;;
    esac
}
resumen() {
    printf '\n%d bien, %d mal\n' "$pasa" "$falla"
    [ "$falla" -eq 0 ]
}
