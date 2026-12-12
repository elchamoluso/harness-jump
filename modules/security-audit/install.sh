#!/usr/bin/env bash
# install.sh — instala la skill security-audit de Cloudflare (MIT) para Claude Code y Codex: el commit de COMMIT,
# pasado por el guardián de skills. Se puede repetir: la vuelve a traer, a escanear y a instalar.
#
#   ./install.sh                 instala el commit de COMMIT
#   ./install.sh --forzar        igual, aunque SkillSpector no la apruebe: solo tú, en tu terminal (el guardián lo mira)
#   ./install.sh --actualizar    el último commit de su rama principal: lo escanea, lo instala y lo apunta en COMMIT
#   ./install.sh --commit <sha>  ese commit, igual que --actualizar (el que te dio un escaneo que no pasó)
#   ./install.sh --desinstalar   la quita de Claude y de Codex
#
# Qué hace:
#   1. Mira que estén git y Node 18 o más (sus scripts lo piden).
#   2. agentes skill instalar <repo> --ruta skills/security-audit --ref <commit>, con el agentes de este clon: el
#      guardián trae ese commit a una cuarentena, copia la skill con los enlaces resueltos (el «cp -rL» de su README),
#      la escanea con SkillSpector y, si pasa o lo decides tú, la deja en ~/.claude/skills/security-audit. Al
#      repartirla, Codex la ve por un enlace, como las demás; agy no la recibe (Cloudflare no la probó allí).
#   3. Nunca lanza una auditoría ni añade reglas: la pides tú, y la skill te dice antes lo que costará.
set -euo pipefail

kit=$(cd "$(dirname "$(readlink -f "$0")")" && pwd)
repo=$(cd "$kit/../.." && pwd)
AGENTES=$repo/bin/agentes
ORIGEN=https://github.com/cloudflare/security-audit-skill
RUTA=skills/security-audit
NOMBRE=security-audit

paso() { printf '→ %s\n' "$*"; }
fallo() {
    printf '✗ %s\n' "$*" >&2
    exit 1
}
uso() { fallo "uso: ./install.sh [--forzar] [--actualizar | --commit <sha>] | --desinstalar"; }

forzar="" actualizar="" pedido="" desinstalar=""
while [ $# -gt 0 ]; do
    case $1 in
        --forzar) forzar=--forzar ;;
        --actualizar) actualizar=1 ;;
        --commit)
            [ $# -gt 1 ] || uso
            pedido=$2
            shift
            ;;
        --desinstalar) desinstalar=1 ;;
        *) uso ;;
    esac
    shift
done
[ -z "$actualizar" ] || [ -z "$pedido" ] || uso
[ -x "$AGENTES" ] || fallo "no encuentro $AGENTES: este módulo va dentro de un clon de harness-jump"

if [ -n "$desinstalar" ]; then
    [ -z "$forzar$actualizar$pedido" ] || uso
    exec "$AGENTES" skill quitar "$NOMBRE"
fi

command -v git >/dev/null 2>&1 || fallo "falta git"
command -v node >/dev/null 2>&1 || fallo "falta Node.js 18 o más: los scripts de la skill lo piden"
mayor=$(node -p 'process.versions.node.split(".")[0]' 2>/dev/null || true)
case $mayor in
    '' | *[!0-9]*) fallo "node no arranca" ;;
esac
[ "$mayor" -ge 18 ] || fallo "la skill pide Node 18 o más, y aquí está el $mayor"

valido() { [[ ${1-} =~ ^[0-9a-f]{40}$ ]]; }
fijado=""
read -r fijado <"$kit/COMMIT" || true
valido "$fijado" || fallo "$kit/COMMIT no tiene un commit (40 caracteres hexadecimales)"
commit=$fijado
if [ -n "$pedido" ]; then
    valido "$pedido" || fallo "--commit pide el commit entero (40 caracteres hexadecimales): $pedido"
    commit=$pedido
elif [ -n "$actualizar" ]; then
    linea=$(GIT_TERMINAL_PROMPT=0 git ls-remote "$ORIGEN" HEAD 2>/dev/null || true)
    commit=${linea%%[[:space:]]*}
    valido "$commit" || fallo "no pude leer el último commit de $ORIGEN"
    if [ "$commit" = "$fijado" ]; then
        paso "COMMIT ya es el último (${commit:0:12})"
    else
        paso "hay un commit nuevo: ${fijado:0:12} → ${commit:0:12}"
    fi
fi

paso "security-audit en ${commit:0:12}, por el guardián: la trae, la escanea con SkillSpector y la instala"
rc=0
"$AGENTES" skill instalar "$ORIGEN" --ruta "$RUTA" --ref "$commit" ${forzar:+"$forzar"} || rc=$?
case $rc in
    0) ;;
    1) paso "instalada con precaución: mira arriba lo que vio SkillSpector" ;;
    3)
        otra=""
        [ "$commit" = "$fijado" ] || otra=" --commit $commit"
        fallo "no la instalo: SkillSpector no la aprueba. Lee el informe y, si la quieres igualmente, en tu terminal (no un agente): bash $kit/install.sh$otra --forzar"
        ;;
    *) fallo "el guardián no la instaló (agentes skill instalar salió con $rc): su mensaje está arriba" ;;
esac
if [ "$commit" != "$fijado" ]; then
    printf '%s\n' "$commit" >"$kit/COMMIT"
    paso "COMMIT apunta ahora a $commit: haz commit de ese cambio en harness-jump"
fi
paso "lista en Claude Code y Codex. En el repo que quieras revisar, pídele al agente: «security audit this codebase»"
