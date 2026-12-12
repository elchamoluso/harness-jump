#!/usr/bin/env bash
# tests/ui.sh — lo que la UI copia al portapapeles: cada comando sale citado, en una sola línea y sin
# caracteres de control crudos, y bash (y zsh, si está) lo vuelven a leer igual. src/data.js se carga
# en Node tal cual; de los .jsx y del bundle se mira el texto.
. "$(dirname "$(readlink -f "$0")")/comun.sh"
export AYUDA="$modulo/tests/comun.js" R

echo "== shellQuote: bash lee lo mismo que había, en una sola línea"
salida=$(node - <<'EOF'
const { execFileSync } = require('child_process');
const { shellQuote } = require(process.env.AYUDA).dataJs(process.env.R);
const casos = ['normal', 'con espacios', "it's", '$(intrusa)', '`intrusa`', 'a; intrusa', 'di "hola"',
  'barra\\invertida', 'exclamación!', 'Ñandú', 'línea\nintrusa', 'retorno\rx', 'tab\tx', 'esc\x1b[31m',
  'del\x7fx', 'c1\u0085x', 'sep' + String.fromCharCode(0x2028) + 'x', "todo '$(a)' \n`b` \\ \"c\" ! \r", 'final\n'];
const CRUDO = new RegExp('[\\x00-\\x1f\\x7f-\\x9f' + String.fromCharCode(0x2028, 0x2029) + ']');
const shells = ['bash'];
try { execFileSync('zsh', ['-c', 'true']); shells.push('zsh'); } catch (e) {}
for (const s of casos) {
  const q = shellQuote(s);
  if (CRUDO.test(q)) console.log('CRUDO ' + JSON.stringify(s) + ' -> ' + JSON.stringify(q));
  for (const sh of shells) {
    const leido = execFileSync(sh, ['-c', 'printf %s ' + q]);
    if (!leido.equals(Buffer.from(s, 'utf8'))) console.log(sh + ' ' + JSON.stringify(s) + ' -> ' + JSON.stringify(q) + ' -> ' + JSON.stringify(leido.toString()));
  }
}
console.log('fin');
EOF
)
esperar "ninguna cita lleva caracteres de control crudos y todas vuelven igual" "fin" "$salida"

echo "== el botón «cd»"
dir="$T/carpeta \"rara\" \$(intrusa) it's"$'\n'"intrusa"
mkdir -p "$dir"
mkdir -p "$T/bin"
printf '#!/bin/sh\n: > "%s"\n' "$T/MARCA" >"$T/bin/intrusa"
chmod +x "$T/bin/intrusa"
cd_cmd=$(DIR="$dir" node -e 'const { cdCommand } = require(process.env.AYUDA).dataJs(process.env.R); process.stdout.write(cdCommand(process.env.DIR))')
esperar "es una sola línea" "1" "$(printf '%s\n' "$cd_cmd" | wc -l | tr -d ' ')"
esperar "y pegado en bash lleva a la carpeta" "$dir" "$(PATH="$T/bin:$PATH" bash -c "$cd_cmd && pwd")"
esperar "sin ejecutar nada más" "no" "$([ -e "$T/MARCA" ] && echo sí || echo no)"
comando=$(DIR="$dir" node -e '
    const d = require(process.env.AYUDA).dataJs(process.env.R);
    process.stdout.write(d.buildCommand({ cli: { bin: "claude", modos: [], toggles: [] }, abs: process.env.DIR }))')
esperar "el comando de la CLI, también en una línea" "1" "$(printf '%s\n' "$comando" | wc -l | tr -d ' ')"
contiene "y empieza por ese mismo cd" "$cd_cmd &&" "$comando"
no_contiene "RouteActions.jsx no arma un cd \"…\" a mano" "'cd \"'" "$(cat "$R/src/components/RouteActions.jsx")"
contiene "usa cdCommand" "cdCommand(abs)" "$(cat "$R/src/components/RouteActions.jsx")"
esperar "el bundle tampoco lleva el cd \"…\" sin citar" "0" "$(grep -c -F "'cd \"'" "$R/ui/dashboard.bundle.js")"

echo "== el panel no lista carpetas con caracteres de control"
U="$T/raiz"
mkdir -p "$U/normal" "$U/línea"$'\n'"intrusa" "$U/retorno"$'\r'"x" "$U/normal/sub"$'\t'"tab"
printf 'RUTAS_ROOT_1="Uno|%s||3|"\n' "$U" >"$R/rutas.config.sh"
node "$R/generate-dashboard.js" >/dev/null 2>"$T/avisos"
esperar "genera bien" "0" "$?"
esperar "avisa de cada una (3)" "3" "$(grep -c 'carácter de control' "$T/avisos")"
esperar "y solo lista la normal, sin subcarpetas" "normal" "$(node -e '
    const d = require(process.env.AYUDA).datos(process.argv[1]);
    console.log(d.sections.flatMap((s) => s.roots.concat(s.folders.map((f) => f.rel))).join(" | "))' "$R/dashboard.html")"

echo "== la bóveda: la app nunca emite llave unlock --force ni nombra LLAVE_PIN (regla de AGENTS.md)"
esperar "src/ no lleva --force" "" "$(grep -rl -e '--force' "$R/src")"
esperar "el bundle tampoco" "0" "$(grep -c -e '--force' "$R/ui/dashboard.bundle.js")"
esperar "ni LLAVE_PIN en src/ ni en el bundle" "" "$(grep -rl LLAVE_PIN "$R/src" "$R/ui")"

resumen
