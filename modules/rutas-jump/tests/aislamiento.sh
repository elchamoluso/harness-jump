#!/usr/bin/env bash
# tests/aislamiento.sh — los tests no miran lo que una instalación deja junto al módulo (rutas.config.sh,
# rutas.generated.sh, dashboard.html, temporales…), sino la copia $R de comun.sh. Si no, en un clon
# instalado fallarían por los datos de esa máquina. Se prueba con una copia del módulo llena de restos.
. "$(dirname "$(readlink -f "$0")")/comun.sh"

C="$T/clon"
mkdir -p "$C"
(cd "$modulo" && tar cf - --exclude=./node_modules --exclude=./rutas.config.sh --exclude=./rutas.generated.sh \
    --exclude=./dashboard.html --exclude=./datos.json --exclude=./custom-aliases.sh --exclude=./commands.local.json \
    --exclude=./.serve.log \
    --exclude='*.tmp' --exclude='.rutas.generated.sh.*' .) | (cd "$C" && tar xf -)
# Restos de una instalación, con lo que sintaxis.sh no deja que lleve el módulo.
maquina='/mnt/shared/GoogleDrive/MyDrive lusomagnet llave-usb'
printf 'RUTAS_ROOT_1="Drive|%s||40|"\n' "$maquina" >"$C/rutas.config.sh"
printf 'export DRIVE="%s"\nif then\n' "$maquina" >"$C/rutas.generated.sh"
printf '<script>window.DATA = {"base": "%s"}</script>\n' "$maquina" >"$C/dashboard.html"
cp "$C/dashboard.html" "$C/dashboard.html.4242.tmp"
printf '{"base": "%s"}\n' "$maquina" >"$C/datos.json"
cp "$C/datos.json" "$C/datos.json.4242.tmp"
printf '{"categories": [{"name": "Cerebro", "commands": [], "nota": "%s"}]}\n' "$maquina" >"$C/commands.local.json"
printf 'alias cd-mio="cd %s"\n' "$maquina" >"$C/custom-aliases.sh"
printf 'export DRIVE="%s"\n' "$maquina" >"$C/.rutas.generated.sh.AbC123"
printf '%s\n' "$maquina" >"$C/.serve.log"

salida=$(bash "$C/tests/sintaxis.sh" 2>&1)
esperar "sintaxis.sh pasa en un clon con restos de una instalación" "0" "$?"
printf '%s\n' "$salida" | grep '✗' | head -5
cat >"$C/tests/copia.sh" <<'EOF'
. "$(dirname "$(readlink -f "$0")")/comun.sh"
ls -A "$R"
EOF
esperar "y la copia \$R de comun.sh no lleva ninguno" "" "$(bash "$C/tests/copia.sh" | grep -E \
    '^(rutas\.config\.sh|rutas\.generated\.sh|dashboard\.html|datos\.json|commands\.local\.json|custom-aliases\.sh|\.serve\.log)$|\.tmp$|^\.rutas\.generated\.sh\.')"

resumen
