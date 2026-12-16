#!/usr/bin/env bash
# tests/sintaxis.sh — que todo se deja leer: bash -n de los .sh, node --check de los .js que se ejecutan
# y de la UI empaquetada, y JSON válidos. Con zsh instalado, también zsh -n de lo que carga un ~/.zshrc.
# Y que el módulo no lleva nada de una máquina concreta: lo de cada una va en sus archivos .local.
# Mira la copia $R de comun.sh, no el módulo: lo que deja una instalación junto a él no cuenta.
. "$(dirname "$(readlink -f "$0")")/comun.sh"

echo "== bash -n"
for f in "$R"/*.sh "$modulo"/tests/*.sh; do
    esperar "$(basename "$f")" "ok" "$(bash -n "$f" 2>&1 && echo ok)"
done

if command -v zsh >/dev/null 2>&1; then
    echo "== zsh -n"
    for f in loader.sh rutas.lib.sh custom-aliases.example.sh rutas.config.example.sh; do
        esperar "$f" "ok" "$(zsh -n "$R/$f" 2>&1 && echo ok)"
    done
fi

echo "== bash 3.2 (el de macOS): nada de bash 4"
# Los patrones van partidos con [] para que este archivo no se encuentre a sí mismo.
esperar "ni alias leídos de su array, ni arrays asociativos o por nombre, ni cambios de caja con \${…}" "" \
    "$(grep -nE 'BASH_ALIASE[S]|(declare|local|typeset) -[a-zA-Z]*[An]\b|mapfil[e]|readarra[y]|copro[c]|globsta[r]|\$\{[^}]*(,,|\^\^|@Q)\}|[&]>[>]|[|][&]' \
        "$R"/*.sh "$modulo"/tests/*.sh | sed "s|^$R/||;s|^$modulo/||")"
esperar "ni una variable pegada a una letra no ASCII (el bash 3.2 la lee como parte del nombre: se escribe \${a})" "" \
    "$(LC_ALL=C grep -nE '\$[A-Za-z_][A-Za-z0-9_]*[^ -~[:space:]]' "$R"/*.sh "$modulo"/tests/*.sh | sed "s|^$R/||;s|^$modulo/||")"
esperar "ni una comilla simple con barra en el reemplazo de \${…//…} (el bash 3.2 deja la barra: la comilla va en una variable)" "" \
    "$(grep -nE "\\\$\{[A-Za-z_]+//[^}]*\\\\[']" "$R"/*.sh "$modulo"/tests/*.sh | sed "s|^$R/||;s|^$modulo/||")"

echo "== node --check"
for f in build.js config.js generate-dashboard.js instalados.js resolver.js serve-dashboard.js ui/dashboard.bundle.js; do
    esperar "$f" "ok" "$(node --check "$R/$f" 2>&1 && echo ok)"
done
for f in "$R"/extension/*.js "$R"/extension/lib/*.js; do
    esperar "extension/${f#"$R/extension/"}" "ok" "$(node --check "$f" 2>&1 && echo ok)"
done

echo "== python3"
esperar "empaquetar-extension.py" "ok" \
    "$(python3 -I -c 'import ast, sys; ast.parse(open(sys.argv[1], encoding="utf-8").read())' "$R/empaquetar-extension.py" 2>&1 && echo ok)"

echo "== JSON"
for f in commands.json launchers.json package.json package-lock.json extension/manifest.json extension/package.json \
    extension/_locales/en/messages.json extension/_locales/es/messages.json extension/_locales/pt_PT/messages.json; do
    esperar "$f" "ok" "$(node -e 'JSON.parse(require("fs").readFileSync(process.argv[1], "utf8"))' "$R/$f" 2>&1 && echo ok)"
done

echo "== nada de una máquina concreta"
for patron in lusomagnet llave-usb archive-project /mnt/shared/; do
    esperar "nadie dice «${patron}»" "" "$(grep -rIil --exclude-dir=node_modules --exclude-dir=tests -- "$patron" "$R" | sed "s|^$R/||")"
done
esperar "commands.json no trae secciones del Cerebro" "" \
    "$(node -e 'const d = JSON.parse(require("fs").readFileSync(process.argv[1], "utf8"));
        console.log(d.categories.map((c) => c.name).filter((n) => /cerebro/i.test(n)).join(", "))' "$R/commands.json")"
esperar "sin workflows propios (GitHub solo lee el .github/ de la raíz)" "no" "$([ -e "$R/.github" ] && echo sí || echo no)"

echo "== logos de las CLIs"
logos=$(node -e 'const fs = require("fs"), path = require("path"), m = process.argv[1];
    const ids = [];
    for (const c of JSON.parse(fs.readFileSync(path.join(m, "launchers.json"), "utf8")).clis || []) if (c.logo) ids.push(c.logo);
    for (const c of JSON.parse(fs.readFileSync(path.join(m, "commands.json"), "utf8")).categories || []) if (c.logo) ids.push(c.logo);
    console.log([...new Set(ids)].sort().join(" "))' "$R")
esperar "las tres CLIs llevan su logo" "antigravity claudecode codex" "$logos"
for id in $logos; do
    esperar "src/logos/$id.svg existe" "sí" "$([ -s "$R/src/logos/$id.svg" ] && echo sí || echo no)"
done
esperar "con la licencia de Lobe Icons al lado" "sí" "$(grep -q 'Copyright (c) 2023 LobeHub' "$R/src/logos/LICENSE" 2>/dev/null && echo sí || echo no)"
esperar "el bundle los lleva dentro (3 SVG en data:, más el símbolo de la marca)" "4" "$(grep -o 'data:image/svg+xml,' "$R/ui/dashboard.bundle.js" | wc -l | tr -d ' ')"
esperar "y las dos fuentes de la marca (Lexend y Martian Mono), sin pedirlas a la red" "2" "$(grep -o 'data:font/woff2;base64,' "$R/ui/dashboard.bundle.js" | wc -l | tr -d ' ')"

resumen
