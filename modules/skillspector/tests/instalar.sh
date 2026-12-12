#!/usr/bin/env bash
# tests/instalar.sh — install.sh con un uv falso: qué le pide a uv, dónde deja el escáner y que se puede repetir.
# shellcheck source=comun.sh
. "$(dirname "$(readlink -f "$0")")/comun.sh"
echo "install.sh del módulo skillspector"

salida=$(PATH=$PATH_SIN_UV bash "$modulo/install.sh" 2>&1); rc=$?
esperar "sin uv, falla" 1 "$rc"
contiene "y dice que falta uv" "falta uv" "$salida"

salida=$(PATH=$PATH_CON_UV bash "$modulo/install.sh" 2>&1); rc=$?
esperar "con uv, instala" 0 "$rc"
llamada=$(head -1 "$REGISTRO")
contiene "la versión fijada" "skillspector==$(tr -d '[:space:]' <"$modulo/VERSION")" "$llamada"
contiene "con Python 3.13" "--python 3.13" "$llamada"
contiene "solo con lo publicado hasta el día fijado" "--exclude-newer 20" "$llamada"
contiene "en su carpeta, fuera del PATH" "UV_TOOL_BIN_DIR=$HOME/.local/share/agentes/bin" "$llamada"
esperar "el escáner, donde lo busca el guardián" 1 "$([ -x "$HOME/.local/share/agentes/bin/skillspector" ] && echo 1)"
esperar "y no en ~/.local/bin" 0 "$([ -e "$HOME/.local/bin/skillspector" ] && echo 1 || echo 0)"
contiene "dice qué hacer después" "agentes skill revisar" "$salida"

: >"$REGISTRO"
salida=$(PATH=$PATH_CON_UV bash "$modulo/install.sh" 2>&1); rc=$?
esperar "repetirlo no reinstala" "0|" "$rc|$(cat "$REGISTRO")"
contiene "y lo dice" "ya está" "$salida"

rm -f "$HOME/.local/share/agentes/bin/skillspector"
salida=$(VERSION_FALSA=9.9.9 PATH=$PATH_CON_UV bash "$modulo/install.sh" 2>&1); rc=$?
esperar "si queda otra versión, falla" 1 "$rc"
contiene "y lo dice" "esperaba la" "$salida"

salida=$(PATH=$PATH_CON_UV bash "$modulo/install.sh" --otra 2>&1); rc=$?
esperar "una opción que no existe" 1 "$rc"

salida=$(PATH=$PATH_CON_UV bash "$modulo/install.sh" --desinstalar 2>&1); rc=$?
esperar "--desinstalar" 0 "$rc"
contiene "llama a uv tool uninstall" "tool uninstall skillspector" "$(cat "$REGISTRO")"
contiene "y avisa de que el registro se queda" "guardian" "$salida"
resumen
