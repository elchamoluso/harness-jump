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
no_contiene "sin temporales a medias" ".tmp" "$(ls -A "$R")"
esperar "y datos.json, con el mismo DATA (para la extensión)" "igual" "$(node -e '
    const fs = require("fs"), assert = require("assert");
    assert.deepStrictEqual(JSON.parse(fs.readFileSync(process.argv[2], "utf8")), require(process.argv[1]).datos(process.argv[3]));
    console.log("igual");' "$modulo/tests/comun.js" "$R/datos.json" "$R/dashboard.html" 2>&1)"

echo "== los agentes instalados: en el PATH o en las carpetas de siempre, nunca un shim"
# Programas falsos con nombres que no tiene nadie, para que no cuente lo que haya instalado en el equipo. El generador
# corre con una carpeta más en el PATH y otra relativa, que no cuenta (como «.» en el PATH).
mkdir -p "$HOME/.local/bin" "$HOME/bin/hj-cinco" "$HOME/.nvm/versions/node/v1/bin" "$HOME/.local/opt/hj-cuatro/bin" \
    "$T/en-path" "$T/kit/bin" "$T/rel"
ejecutable() { printf '#!/bin/sh\n' >"$1" && chmod +x "$1"; }
ejecutable "$HOME/.local/bin/hj-uno"
ejecutable "$T/en-path/hj-dos"
ejecutable "$T/kit/bin/hj-tres-shim"
ln -s "$T/kit/bin/hj-tres-shim" "$HOME/.local/bin/hj-tres"
ejecutable "$T/kit/bin/hj-cuatro-shim"
ln -s "$T/kit/bin/hj-cuatro-shim" "$HOME/.local/bin/hj-cuatro"
ejecutable "$HOME/.local/opt/hj-cuatro/bin/hj-cuatro"
printf '#!/bin/sh\n' >"$HOME/.local/bin/hj-cinco"
ejecutable "$HOME/.nvm/versions/node/v1/bin/hj-seis"
ln -s "$T/no-existe" "$HOME/.local/bin/hj-siete"
ejecutable "$T/rel/hj-ocho"
ejecutable "$T/kit/bin/hj-nueve"
cp "$R/launchers.json" "$T/launchers.json"
cat >"$R/launchers.json" <<EOF
{"clis": [
  {"id": "uno", "name": "Uno", "bin": "hj-uno"},
  {"id": "dos", "name": "Dos", "bin": "hj-dos"},
  {"id": "tres", "name": "Tres", "bin": "hj-tres"},
  {"id": "cuatro", "name": "Cuatro", "bin": "hj-cuatro", "buscar": ["~/.local/opt/hj-cuatro/bin/hj-cuatro"]},
  {"id": "cinco", "name": "Cinco", "bin": "hj-cinco"},
  {"id": "seis", "name": "Seis", "bin": "hj-seis"},
  {"id": "siete", "name": "Siete", "bin": "hj-siete"},
  {"id": "ocho", "name": "Ocho", "bin": "hj-ocho"},
  {"id": "nueve", "name": "Nueve", "bin": "$T/kit/bin/hj-nueve"}
]}
EOF
(cd "$T" && PATH="rel:$T/en-path:$PATH" node "$R/generate-dashboard.js" >/dev/null 2>&1)
lo_instalado=$(node -e 'const { clis } = JSON.parse(require("fs").readFileSync(process.argv[1], "utf8")).launchers;
    console.log(clis.map((c) => c.id + "=" + c.instalada).join(" ") + " · buscar " + (clis.some((c) => "buscar" in c) ? "sí" : "no"))' \
    "$R/datos.json" 2>&1)
esperar "en el PATH, en ~/.local/bin, en nvm, con su ruta o donde dice «buscar», sí; un shim, un archivo sin permiso, un enlace roto o una carpeta relativa del PATH, no; y «buscar» no llega a la UI" \
    "uno=true dos=true tres=false cuatro=true cinco=false seis=true siete=false ocho=false nueve=true · buscar no" "$lo_instalado"

echo "== «buscar»: solo un ejecutable, y una \$VARIABLE solo si está definida"
# trece: con la variable vacía, la ruta quedaría en una absoluta que sí existe; no se tiene que mirar.
mkdir -p "$HOME/.local/opt/hj-diez" "$HOME/.local/opt/hj-once/bin" "$T/prefijo/bin" "$T/sin-var/bin"
printf '#!/bin/sh\n' >"$HOME/.local/opt/hj-once/bin/hj-once"
ejecutable "$T/prefijo/bin/hj-doce"
ejecutable "$T/sin-var/bin/hj-trece"
cat >"$R/launchers.json" <<EOF
{"clis": [
  {"id": "diez", "name": "Diez", "bin": "hj-diez", "buscar": ["~/.local/opt/hj-diez"]},
  {"id": "once", "name": "Once", "bin": "hj-once", "buscar": ["~/.local/opt/hj-once/bin/hj-once"]},
  {"id": "doce", "name": "Doce", "bin": "hj-doce", "buscar": ["\$HJ_PREFIJO_PRUEBA/bin/hj-doce"]},
  {"id": "trece", "name": "Trece", "bin": "hj-trece", "buscar": ["\$HJ_SIN_DEFINIR$T/sin-var/bin/hj-trece"]}
]}
EOF
(cd "$T" && unset HJ_SIN_DEFINIR && HJ_PREFIJO_PRUEBA="$T/prefijo" node "$R/generate-dashboard.js" >/dev/null 2>&1)
esperar "una carpeta o un archivo sin permiso no cuentan; una \$VARIABLE se expande si está definida y, si no, esa ruta no se mira" \
    "diez=false once=false doce=true trece=false" \
    "$(node -e 'const { clis } = JSON.parse(require("fs").readFileSync(process.argv[1], "utf8")).launchers;
        console.log(clis.map((c) => c.id + "=" + c.instalada).join(" "))' "$R/datos.json" 2>&1)"
esperar "y el Codex de launchers.json mira primero su prefijo propio (\$AGENTES_CODEX_PREFIJO)" '$AGENTES_CODEX_PREFIJO/bin/codex' \
    "$(node -e 'const c = JSON.parse(require("fs").readFileSync(process.argv[1], "utf8")).clis.find((x) => x.id === "codex");
        console.log((c.buscar || [])[0] || "")' "$T/launchers.json" 2>&1)"
cp "$T/launchers.json" "$R/launchers.json"

echo "== la marca: la de harness-jump, salvo un emoji o un color propios"
# título|emoji|acento del window.DATA, tras generar de nuevo.
la_marca() {
    node "$R/generate-dashboard.js" >/dev/null 2>&1
    node -e 'const b = require(process.argv[1]).datos(process.argv[2]).brand; console.log([b.title, b.emoji, b.accent].join("|"))' \
        "$modulo/tests/comun.js" "$R/dashboard.html"
}
esperar "sin RUTAS_EMOJI ni RUTAS_ACCENT, vacíos: la marca" "Prueba||" "$(la_marca)"
# 🗂️ (con su selector de variante, U+FE0F) y #0070f3: lo que el instalador escribía antes por defecto.
printf 'RUTAS_EMOJI="\360\237\227\202\357\270\217"\nRUTAS_ACCENT="#0070F3"\n' >>"$R/rutas.config.sh"
esperar "🗂️ y #0070f3, los de antes, también" "Prueba||" "$(la_marca)"
printf 'RUTAS_EMOJI="\360\237\227\202"\n' >>"$R/rutas.config.sh"
esperar "y el 🗂 sin el selector" "Prueba||" "$(la_marca)"
printf 'RUTAS_EMOJI="\360\237\246\212"\nRUTAS_ACCENT="#7c3aed"\n' >>"$R/rutas.config.sh"
esperar "un emoji y un color propios mandan" "Prueba|$(printf '\360\237\246\212')|#7c3aed" "$(la_marca)"
html=$(cat "$R/dashboard.html" 2>/dev/null)
contiene "el favicon va en línea (el servidor solo sirve «/»)" '<link id="favicon" rel="icon" type="image/svg+xml" href="data:image/svg+xml,' "$html"
esperar "con el color del tema, en claro y en oscuro" "2" "$(grep -c '<meta name="theme-color" content="#[0-9A-Fa-f]\{6\}" media="(prefers-color-scheme: \(light\|dark\))">' "$R/dashboard.html")"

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
# Con algo tuyo detrás del bloque: si --no-shell no hiciera nada, reinstalar movería el bloque al final.
printf 'alias mio=1\n' >>"$HOME/.bashrc"
cp "$HOME/.bashrc" "$T/rc.antes"
bash "$R/install.sh" --base "$U" --yes --no-shell >/dev/null 2>&1
esperar "--no-shell no toca el rc" "igual" "$(cmp -s "$T/rc.antes" "$HOME/.bashrc" && echo igual || echo distinto)"
mkdir -p "$T/home-nuevo"
HOME="$T/home-nuevo" bash "$R/install.sh" --base "$U" --yes --no-shell >/dev/null 2>&1
esperar "ni crea uno si no lo hay" "" "$(ls -A "$T/home-nuevo")"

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
