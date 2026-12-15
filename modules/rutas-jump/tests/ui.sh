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

echo "== raíces escritas con barra final"
U2="$T/uno"
D2="$T/dos"
mkdir -p "$U2/Proyecto/sub" "$D2/dev/app"
cat >"$R/rutas.config.sh" <<EOF
RUTAS_ROOT_1="Uno|$U2/||3|"
RUTAS_ROOT_2="Dos|$D2//|dos|3|"
RUTAS_LANZADOR_DOS="mi-lanzador dos"
EOF
bash "$R/regenerate-rutas.sh" >/dev/null 2>&1
salida=$(U="$U2" D="$D2" HTML="$R/dashboard.html" node - <<'EOF'
const a = require(process.env.AYUDA);
const d = a.datos(process.env.HTML);
const ui = a.dataJs(process.env.R);
const { U, D } = process.env;
const uno = ui.buildRutasTree(d).find((n) => n.kind === 'section' && n.name === 'Uno');
const proyecto = uno.children.find((n) => n.name === 'Proyecto');
const sec = ui.seccionDe(D + '/dev/app', d.sections);
console.log([
  'bases: ' + d.sections.map((s) => s.base).join(' '),
  'nivel 1: ' + proyecto.abs + ' ' + proyecto.aliases.join(','),
  'nivel 2: ' + proyecto.children.map((n) => n.aliases.join(',')).join(' '),
  'sección: ' + (sec && sec.id),
  'comando: ' + ui.buildCommand({ cli: { bin: 'claude', modos: [], toggles: [] }, abs: D + '/dev/app', seccion: sec }),
].join('\n'));
const raiz = { id: 'r', base: '/', roots: ['x'], folders: [], lanzador: 'lz' };
console.log('base «/»: ' + ui.buildSectionTree(raiz)[0].abs + ' ' + (ui.seccionDe('/x', [raiz]) ? 'sección' : 'nada') + ' ' +
  ui.buildCommand({ cli: { bin: 'claude', modos: [], toggles: [] }, abs: '/x', seccion: raiz }));
EOF
)
esperar "la base sin barra, los alias de nivel 1 y 2 en su carpeta y la sección con su lanzador" "bases: $U2 $D2
nivel 1: $U2/Proyecto cd-proyecto
nivel 2: cd-proyecto-sub
sección: dos
comando: mi-lanzador dos 'dev/app'
base «/»: /x sección lz 'x'" "$salida"
esperar "y en rutas.generated.sh, los export sin barra final" "export DRIVE=\"$U2\"
export DRIVE_DOS=\"$D2\"" "$(grep '^export ' "$R/rutas.generated.sh")"

echo "== RUTAS_BASE manda sobre un \$DRIVE viejo del entorno"
printf 'RUTAS_BASE="%s"\n' "$U2" >"$R/rutas.config.sh"
DRIVE="$D2" node "$R/generate-dashboard.js" >/dev/null 2>&1
esperar "la raíz es la de rutas.config.sh" "$U2" \
    "$(node -e 'console.log(require(process.env.AYUDA).datos(process.argv[1]).sections.map((s) => s.base).join(" "))' "$R/dashboard.html")"

echo "== la bóveda: la app nunca emite llave unlock --force ni nombra LLAVE_PIN (regla de AGENTS.md)"
esperar "src/ no lleva --force" "" "$(grep -rl -e '--force' "$R/src")"
esperar "el bundle tampoco" "0" "$(grep -c -e '--force' "$R/ui/dashboard.bundle.js")"
esperar "ni LLAVE_PIN en src/ ni en el bundle" "" "$(grep -rl LLAVE_PIN "$R/src" "$R/ui")"

echo "== filterFolders: busca también las carpetas del primer nivel (incluso vacías)"
B3="$T/busqueda"
mkdir -p "$B3/Proyecto/zeta" "$B3/Proyecto/alfa/nieto" "$B3/Vacio"
printf 'RUTAS_ROOT_1="MiRaiz|%s||3|"\n' "$B3" >"$R/rutas.config.sh"
bash "$R/regenerate-rutas.sh" >/dev/null 2>&1
node "$R/generate-dashboard.js" >/dev/null 2>&1
salida=$(B3="$B3" HTML="$R/dashboard.html" node - <<'EOF'
const a = require(process.env.AYUDA);
const d = a.datos(process.env.HTML);
const ui = a.dataJs(process.env.R);
const B3 = process.env.B3;
const err = [];

const rv = ui.filterFolders(d, 'vacio');
if (rv.rows.length !== 1) err.push('Vacio: esperados 1 resultado, obtenidos ' + rv.rows.length);
else {
  const row = rv.rows[0];
  if (row.name !== 'Vacio' || row.rel !== 'Vacio') err.push('Vacio name/rel: ' + JSON.stringify(row));
  if (row.abs !== B3 + '/Vacio') err.push('Vacio abs: ' + row.abs);
  if (row.section !== 'MiRaiz') err.push('Vacio section: ' + row.section);
  if (!row.aliases.includes('cd-vacio')) err.push('Vacio aliases: ' + JSON.stringify(row.aliases));
}

const rp = ui.filterFolders(d, 'proyecto');
const rels = rp.rows.map((r) => r.rel);
const esperado = ['Proyecto', 'Proyecto/alfa', 'Proyecto/alfa/nieto', 'Proyecto/zeta'];
if (JSON.stringify(rels) !== JSON.stringify(esperado)) err.push('orden Proyecto: ' + JSON.stringify(rels));
if (rp.rows[0] && (rp.rows[0].abs !== B3 + '/Proyecto' || !rp.rows[0].aliases.includes('cd-proyecto'))) {
  err.push('Proyecto fila 0: ' + JSON.stringify(rp.rows[0]));
}

// Base «/» sin doble barra, sin duplicados y con tope SEARCH_CAP
const rSlash = ui.filterFolders({
  sections: [{ label: 'Root', base: '/', roots: ['x', 'x'], folders: [{ name: 'x', rel: 'x', abs: '/x', root: 'x' }] }],
  aliasByPath: { '/x': ['cd-x'] },
}, 'x');
if (rSlash.rows.length !== 1 || rSlash.rows[0].abs !== '/x' || rSlash.rows[0].aliases[0] !== 'cd-x') {
  err.push('base «/» o duplicados: ' + JSON.stringify(rSlash.rows));
}

const muchos = Array.from({ length: ui.SEARCH_CAP + 5 }, (_, i) => 'dir-' + i);
const rCap = ui.filterFolders({
  sections: [{ label: 'Cap', base: '/cap', roots: muchos, folders: [] }],
  aliasByPath: {},
}, 'dir-');
if (rCap.rows.length !== ui.SEARCH_CAP || !rCap.capped) {
  err.push('SEARCH_CAP: len=' + rCap.rows.length + ' capped=' + rCap.capped);
}

console.log(err.length ? err.join('\n') : 'fin');
EOF
)
esperar "nivel 1 (también vacío) aparece en orden de árbol, con ruta, alias, sin duplicados y bajo SEARCH_CAP" "fin" "$salida"

echo "== los agentes que no están instalados: en gris y sin comando"
salida=$(node - <<'EOF'
const ui = require(process.env.AYUDA).dataJs(process.env.R);
const si = { id: 'a', name: 'A', bin: 'claude', instalada: true, modos: [], toggles: [] };
const no = { id: 'b', name: 'B', bin: 'codex', instalada: false, modos: [], toggles: [] };
const viejo = { id: 'c', name: 'C', bin: 'agy', modos: [], toggles: [] }; // datos de antes, sin la marca
const otra = { ...si, id: 'o', bin: 'agy' };
const lz = { id: 'r', base: '/b', roots: ['x'], folders: [], lanzador: 'lz' };
const d = { ...no, id: 'd' };
console.log([
  'instalada: ' + [si, no, viejo, null].map((c) => ui.cliInstalada(c)).join(' '),
  'sin comando: ' + [[si, null], [no, null], [otra, lz], [no, lz], [si, lz]].map(([c, s]) => ui.sinComando(c, s) || '-').join(' '),
  'comando: ' + JSON.stringify(ui.buildCommand({ cli: no, abs: '/x' })) + ' ' + JSON.stringify(ui.buildCommand({ cli: no, abs: '/b/x', seccion: lz }))
    + ' | ' + ui.buildCommand({ cli: si, abs: '/x' }) + ' | ' + ui.buildCommand({ cli: viejo, abs: '/x' }),
  'por defecto: ' + [[[no, si], 'b'], [[no, si], 'a'], [[no, si], ''], [[no, d], 'd'], [[no, d], 'zz'], [[], 'a']]
    .map(([l, g]) => (ui.cliPorDefecto(l, g) || { id: 'nadie' }).id).join(' '),
].join('\n'));
EOF
)
esperar "sin la marca cuenta como instalada; sin instalar no hay comando, ni con lanzador; y por defecto, la guardada si está, si no la primera que está" \
    "instalada: true false true false
sin comando: - no-instalada lanzador no-instalada -
comando: \"\" \"\" | cd '/x' && claude | cd '/x' && agy
por defecto: a a a d b nadie" "$salida"
esperar "el panel elige y pinta con cliPorDefecto, cliInstalada y sinComando de la lib" "App.jsx FlagsBar.jsx Sidebar.jsx" \
    "$(cd "$R/src" && grep -lE 'cliPorDefecto|cliInstalada|sinComando' App.jsx components/*.jsx | xargs -n1 basename | sort | tr '\n' ' ' | sed 's/ $//')"
esperar "y el bundle está recompilado con ellos (lleva el aviso del agente sin instalar)" "sí" \
    "$(grep -q 'instalado en este equipo' "$R/ui/dashboard.bundle.js" && echo sí || echo no)"

resumen
