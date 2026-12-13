#!/usr/bin/env bash
# marca-extension.sh — copia en extension/ lo que la extensión de Chrome toma del design system (design/) y de los
# logos de las CLIs (src/logos/): Chrome carga la extensión de su carpeta y no ve nada de fuera. Las copias se
# versionan; tests/extension.sh comprueba que están al día.
#   bash marca-extension.sh              copia lo que haya cambiado
#   bash marca-extension.sh --comprobar  solo dice qué copia está vieja (sale con 1 si hay alguna)
set -u
modulo=$(cd "$(dirname "$0")" && pwd)
repo=$(cd "$modulo/../.." && pwd)
comprobar=0
[ "${1:-}" = "--comprobar" ] && comprobar=1

# origen (desde la raíz del repo) → destino (dentro de extension/)
COPIAS='
design/assets/icons/extension/icon-16.png         iconos/icon-16.png
design/assets/icons/extension/icon-32.png         iconos/icon-32.png
design/assets/icons/extension/icon-48.png         iconos/icon-48.png
design/assets/icons/extension/icon-128.png        iconos/icon-128.png
design/tokens/harness-jump.css                    marca/harness-jump.css
design/assets/fonts/fonts.css                     marca/fuentes/fonts.css
design/assets/fonts/lexend-variable.woff2         marca/fuentes/lexend-variable.woff2
design/assets/fonts/martian-mono-variable.woff2   marca/fuentes/martian-mono-variable.woff2
design/assets/fonts/OFL-lexend.txt                marca/fuentes/OFL-lexend.txt
design/assets/fonts/OFL-martian-mono.txt          marca/fuentes/OFL-martian-mono.txt
design/assets/logo/symbol.svg                     marca/symbol.svg
design/assets/mascot/phidi-idle.svg               marca/phidi-idle.svg
design/assets/mascot/phidi-hanging.svg            marca/phidi-hanging.svg
design/assets/mascot/phidi-search.svg             marca/phidi-search.svg
design/assets/mascot/phidi-unsure.svg             marca/phidi-unsure.svg
design/assets/mascot/phidi-asleep.svg             marca/phidi-asleep.svg
design/assets/icons/ui/check.svg                  marca/ui/check.svg
design/assets/icons/ui/chevron-down.svg           marca/ui/chevron-down.svg
design/assets/icons/ui/copy.svg                   marca/ui/copy.svg
design/assets/icons/ui/folder.svg                 marca/ui/folder.svg
design/assets/icons/ui/info.svg                   marca/ui/info.svg
design/assets/icons/ui/lock.svg                   marca/ui/lock.svg
design/assets/icons/ui/more.svg                   marca/ui/more.svg
design/assets/icons/ui/refresh.svg                marca/ui/refresh.svg
design/assets/icons/ui/search.svg                 marca/ui/search.svg
design/assets/icons/ui/star.svg                   marca/ui/star.svg
design/assets/icons/ui/terminal.svg               marca/ui/terminal.svg
design/assets/icons/ui/warning.svg                marca/ui/warning.svg
modules/rutas-jump/src/logos/claudecode.svg       logos/claudecode.svg
modules/rutas-jump/src/logos/codex.svg            logos/codex.svg
modules/rutas-jump/src/logos/antigravity.svg      logos/antigravity.svg
modules/rutas-jump/src/logos/LICENSE              logos/LICENSE
'

viejas=0
while read -r origen destino; do
    [ -n "$origen" ] || continue
    o="$repo/$origen"
    d="$modulo/extension/$destino"
    if [ ! -f "$o" ]; then
        echo "✗ falta el original: $origen" >&2
        viejas=$((viejas + 1))
        continue
    fi
    cmp -s "$o" "$d" && continue
    if [ "$comprobar" -eq 1 ]; then
        echo "✗ extension/$destino no es la copia de $origen" >&2
        viejas=$((viejas + 1))
    else
        mkdir -p "$(dirname "$d")"
        cp "$o" "$d"
        echo "  copiado: extension/$destino"
    fi
done <<LISTA
$COPIAS
LISTA

if [ "$viejas" -gt 0 ]; then
    [ "$comprobar" -eq 1 ] && echo "  Ejecuta: bash modules/rutas-jump/marca-extension.sh" >&2
    exit 1
fi
[ "$comprobar" -eq 1 ] && echo "✓ las copias de la marca están al día"
exit 0
