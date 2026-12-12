#!/usr/bin/env bash
# tests/sintaxis.sh — que todo se deja leer: bash -n de los .sh, node --check de los .js que se ejecutan
# y de la UI empaquetada, y JSON válidos. Con zsh instalado, también zsh -n de lo que carga un ~/.zshrc.
# Y que el módulo no lleva nada de una máquina concreta: lo de cada una va en sus archivos .local.
. "$(dirname "$(readlink -f "$0")")/comun.sh"

echo "== bash -n"
for f in "$modulo"/*.sh "$modulo"/tests/*.sh; do
    esperar "$(basename "$f")" "ok" "$(bash -n "$f" 2>&1 && echo ok)"
done

if command -v zsh >/dev/null 2>&1; then
    echo "== zsh -n"
    for f in loader.sh rutas.lib.sh custom-aliases.example.sh; do
        esperar "$f" "ok" "$(zsh -n "$modulo/$f" 2>&1 && echo ok)"
    done
fi

echo "== node --check"
for f in build.js generate-dashboard.js serve-dashboard.js ui/dashboard.bundle.js; do
    esperar "$f" "ok" "$(node --check "$modulo/$f" 2>&1 && echo ok)"
done

echo "== JSON"
for f in commands.json launchers.json package.json package-lock.json; do
    esperar "$f" "ok" "$(node -e 'JSON.parse(require("fs").readFileSync(process.argv[1], "utf8"))' "$modulo/$f" 2>&1 && echo ok)"
done

echo "== nada de una máquina concreta"
for patron in lusomagnet llave-usb archive-project /mnt/shared/; do
    esperar "nadie dice «$patron»" "" "$(grep -rIil --exclude-dir=node_modules --exclude-dir=tests -- "$patron" "$modulo" | sed "s|^$modulo/||")"
done
esperar "commands.json no trae secciones del Cerebro" "" \
    "$(node -e 'const d = JSON.parse(require("fs").readFileSync(process.argv[1], "utf8"));
        console.log(d.categories.map((c) => c.name).filter((n) => /cerebro/i.test(n)).join(", "))' "$modulo/commands.json")"
esperar "sin workflows propios (GitHub solo lee el .github/ de la raíz)" "no" "$([ -e "$modulo/.github" ] && echo sí || echo no)"

echo "== logos de las CLIs"
logos=$(node -e 'const fs = require("fs"), path = require("path"), m = process.argv[1];
    const ids = [];
    for (const c of JSON.parse(fs.readFileSync(path.join(m, "launchers.json"), "utf8")).clis || []) if (c.logo) ids.push(c.logo);
    for (const c of JSON.parse(fs.readFileSync(path.join(m, "commands.json"), "utf8")).categories || []) if (c.logo) ids.push(c.logo);
    console.log([...new Set(ids)].sort().join(" "))' "$modulo")
esperar "las tres CLIs llevan su logo" "antigravity claudecode codex" "$logos"
for id in $logos; do
    esperar "src/logos/$id.svg existe" "sí" "$([ -s "$modulo/src/logos/$id.svg" ] && echo sí || echo no)"
done
esperar "con la licencia de Lobe Icons al lado" "sí" "$(grep -q 'Copyright (c) 2023 LobeHub' "$modulo/src/logos/LICENSE" 2>/dev/null && echo sí || echo no)"
esperar "el bundle los lleva dentro (3 SVG en data:)" "3" "$(grep -o 'data:image/svg+xml,' "$modulo/ui/dashboard.bundle.js" | wc -l | tr -d ' ')"

resumen
