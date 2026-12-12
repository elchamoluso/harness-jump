# shellcheck shell=bash
# tests/comun.sh — sandbox y utilidades de los tests del módulo security-audit: un HOME temporal (nada del de
# verdad) y una copia del módulo con un agentes, un git y un node falsos que apuntan cómo los llaman.
set -u
modulo=$(cd "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")/.." && pwd)
repo=$(cd "$modulo/../.." && pwd)
HOME_REAL=$HOME
T=$(mktemp -d)
trap 'rm -rf "$T"' EXIT
export HOME="$T/home"
unset CLAUDECODE CODEX_THREAD_ID ANTIGRAVITY_AGENT
mkdir -p "$HOME" "$T/falsos" "$T/minimo" "$T/copia/bin" "$T/copia/modules/security-audit"
cp "$modulo/install.sh" "$modulo/COMMIT" "$T/copia/modules/security-audit/"
COPIA=$T/copia/modules/security-audit
REGISTRO=$T/llamadas.log
: >"$REGISTRO"
cat >"$T/copia/bin/agentes" <<FALSO
#!/usr/bin/env bash
printf 'agentes %s\n' "\$*" >>"$REGISTRO"
exit "\${RC_AGENTES:-0}"
FALSO
cat >"$T/falsos/git" <<FALSO
#!/usr/bin/env bash
printf 'git %s\n' "\$*" >>"$REGISTRO"
printf '%s\tHEAD\n' "\${HEAD_REMOTO:-}"
FALSO
cat >"$T/falsos/node" <<FALSO
#!/usr/bin/env bash
echo "\${NODE_MAYOR:-20}"
FALSO
chmod +x "$T/copia/bin/agentes" "$T/falsos/git" "$T/falsos/node"
# Lo justo para que corra install.sh, sin el git ni el node del sistema.
for o in readlink dirname env bash; do ln -s "$(command -v "$o")" "$T/minimo/$o"; done
PATH_MINIMO=$T/minimo
PATH_FALSO=$T/falsos:$T/minimo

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
