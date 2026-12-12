#!/usr/bin/env bash
# install.sh — instala SkillSpector (NVIDIA, Apache-2.0), el escáner del guardián de skills de harness-jump. Se puede
# repetir sin miedo.
#
#   ./install.sh                instala la versión de VERSION, o la pone al día
#   ./install.sh --desinstalar  quita SkillSpector (el registro y los informes del guardián se quedan)
#
# Qué hace:
#   1. Con uv, «uv tool install» de skillspector==<VERSION> en su propio entorno, con Python 3.13 (si no está, uv lo
#      baja) y solo con lo que había publicado en PyPI el día en que se fijó la versión (--exclude-newer). Así, si
#      mañana sale una versión maliciosa de alguna de sus ~76 dependencias, aquí no entra.
#   2. Lo deja en ~/.local/share/agentes/bin/skillspector, fuera del PATH. El guardián lo llama por esa ruta, y
#      ninguna variable puede cambiárselo por otro.
#   3. No configura ningún LLM: el guardián lo llama con --no-llm, o con el CLI de Claude si se pide --llm.
# Después, «agentes skill revisar» escanea las skills que ya tienes (unos 8 s cada una).
set -euo pipefail

kit=$(cd "$(dirname "$(readlink -f "$0")")" && pwd)
VERSION=$(tr -d '[:space:]' <"$kit/VERSION")
HASTA=2026-12-12T00:00:00Z            # lo publicado hasta aquí; se cambia a la vez que VERSION
BASE=$HOME/.local/share/agentes
export UV_TOOL_DIR="$BASE/uv-tools" UV_TOOL_BIN_DIR="$BASE/bin"
ESCANER=$UV_TOOL_BIN_DIR/skillspector

paso() { printf '→ %s\n' "$*"; }
fallo() {
    printf '✗ %s\n' "$*" >&2
    exit 1
}

UV=$(command -v uv || true)
[ -n "$UV" ] || fallo "falta uv: instálalo (https://docs.astral.sh/uv/getting-started/installation/) y repite"

case "${1-}" in
    --desinstalar)
        "$UV" tool uninstall skillspector >/dev/null 2>&1 || true
        paso "SkillSpector quitado (el registro y los informes del guardián siguen en $BASE/guardian)"
        exit 0
        ;;
    "") ;;
    *) fallo "uso: ./install.sh [--desinstalar]" ;;
esac

if "$ESCANER" --version 2>/dev/null | grep -qF "$VERSION"; then
    paso "SkillSpector $VERSION ya está ($ESCANER)"
    exit 0
fi
paso "instalando SkillSpector $VERSION con Python 3.13 (con lo publicado hasta $HASTA)"
"$UV" tool install --force --python 3.13 --exclude-newer "$HASTA" "skillspector==$VERSION"
v=$("$ESCANER" --version 2>&1) || fallo "SkillSpector no arranca: $v"
case $v in
    *"$VERSION"*) ;;
    *) fallo "esperaba la $VERSION y hay: $v" ;;
esac
paso "listo: $v en $ESCANER"
paso "ahora: agentes skill revisar (escanea las skills que ya tienes; unos 8 s cada una)"
