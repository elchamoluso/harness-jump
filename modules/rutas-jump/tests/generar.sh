#!/usr/bin/env bash
# tests/generar.sh — los alias cd-*, el dashboard, el instalador y el servidor, en una copia del módulo,
# con raíces falsas cuyos nombres llevan espacios, tildes y «!». Sin red: el servidor escucha en un
# puerto libre de 127.0.0.1 y se para al acabar.
. "$(dirname "$(readlink -f "$0")")/comun.sh"

U="$T/raiz uno"
D="$T/raíz dos"
mkdir -p "$U/Proyecto Ñandú/sub carpeta!" "$U/.oculta/x" "$U/Copia (1)" "$U/notas_2026" "$D/dev/app web" "$D/otra"
cat >"$R/rutas.config.sh" <<EOF
RUTAS_ROOT_1="Uno|$U||3|"
RUTAS_ROOT_2="Dos|$D|dos|2|whitelist:dev"
RUTAS_TITLE="Prueba"
EOF

# Los alias cd-* de rutas.generated.sh, y si cada uno lleva a una carpeta que existe.
alias_que_hay() {
    bash -c '
        . "$1"
        for a in "${!BASH_ALIASES[@]}"; do
            case $a in cd-*) ;; *) continue ;; esac
            if ( eval "${BASH_ALIASES[$a]}" ) 2>/dev/null; then printf "%s\n" "$a"; else printf "%s ROTO\n" "$a"; fi
        done | LC_ALL=C sort
    ' _ "$R/rutas.generated.sh"
}
adonde() { # adonde <alias>: la carpeta a la que lleva
    bash -c '. "$1"; eval "${BASH_ALIASES[$2]}" && pwd' _ "$R/rutas.generated.sh" "$1"
}

echo "== regenerate-rutas.sh"
salida=$(bash "$R/regenerate-rutas.sh" 2>&1)
esperar "termina bien" "0" "$?"
contiene "dice cuántos alias" "(7 aliases)" "$salida"
esperar "los alias: sin ocultas ni copias «(1)», y en la raíz 2 solo dev" "cd-dos
cd-dos-dev
cd-dos-dev-app-web
cd-drive
cd-notas-2026
cd-proyecto-and
cd-proyecto-and-sub-carpeta" "$(alias_que_hay)"
esperar "uno con espacios, tilde y «!» lleva a su carpeta" "$U/Proyecto Ñandú/sub carpeta!" "$(adonde cd-proyecto-and-sub-carpeta)"
esperar "y el de la raíz con prefijo, a la suya" "$D/dev/app web" "$(adonde cd-dos-dev-app-web)"

echo "== generate-dashboard.js"
node "$R/generate-dashboard.js" >/dev/null 2>&1
esperar "termina bien" "0" "$?"
html=$(cat "$R/dashboard.html" 2>/dev/null)
contiene "lleva los datos" "window.DATA = " "$html"
contiene "con las carpetas y sus tildes" "Proyecto Ñandú" "$html"
no_contiene "y la UI dentro (no queda el marcador)" "/*__BUNDLE__*/" "$html"
no_contiene "sin temporales a medias" ".tmp" "$(ls "$R")"

echo "== install.sh"
rm -f "$R/rutas.config.sh" "$R/rutas.generated.sh"
salida=$(bash "$R/install.sh" --base "$U" --yes 2>&1)
esperar "termina bien" "0" "$?"
bloque=$(cat "$HOME/.bashrc" 2>/dev/null)
contiene "cablea ~/.bashrc" "# >>> rutas-jump >>>" "$bloque"
contiene "con la carpeta del módulo" "export RUTAS_DIR=\"$R\"" "$bloque"
bash "$R/install.sh" --base "$U" --yes >/dev/null 2>&1
esperar "reinstalar no duplica el bloque" "1" "$(grep -c '# >>> rutas-jump >>>' "$HOME/.bashrc")"
esperar "el rc carga rutas-help y los alias" "function
alias" "$(bash -c 'shopt -s expand_aliases; . "$HOME/.bashrc"; type -t rutas-help; type -t cd-proyecto-and' 2>&1)"
bash "$R/install.sh" --base "$U" --yes --no-shell >/dev/null 2>&1
esperar "--no-shell no toca el rc" "1" "$(grep -c '# >>> rutas-jump >>>' "$HOME/.bashrc")"

echo "== serve-dashboard.js"
puerto=$(node -e 'const s = require("net").createServer().listen(0, "127.0.0.1", () => { console.log(s.address().port); s.close(); })')
RUTAS_PORT=$puerto node "$R/serve-dashboard.js" >"$T/serve.log" 2>&1 &
srv=$!
trap 'kill "$srv" 2>/dev/null; rm -rf "$T"' EXIT
u="http://127.0.0.1:$puerto"
for _ in $(seq 100); do curl -fs "$u/health" >/dev/null 2>&1 && break; sleep 0.1; done
esperar "/health responde" "ok" "$(curl -fs "$u/health")"
contiene "/ sirve el dashboard" "window.DATA = " "$(curl -fs "$u/")"
esperar "un Host ajeno no llega a /api" "403" "$(curl -s -o /dev/null -w '%{http_code}' -H "Host: evil.example:$puerto" "$u/api/llave")"
esperar "sin la cabecera X-Rutas no se regenera" "403" "$(curl -s -o /dev/null -w '%{http_code}' -X POST "$u/api/regenerate")"
esperar "con ella, sí" "200" "$(curl -s -o /dev/null -w '%{http_code}' -X POST -H 'X-Rutas: 1' "$u/api/regenerate")"
if command -v ss >/dev/null 2>&1; then
    esperar "solo escucha en 127.0.0.1" "127.0.0.1:$puerto" "$(ss -Hltn "sport = :$puerto" | awk '{print $4}')"
fi
kill "$srv" 2>/dev/null
wait "$srv" 2>/dev/null

resumen
