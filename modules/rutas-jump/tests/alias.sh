#!/usr/bin/env bash
# tests/alias.sh — rutas.generated.sh con nombres de carpeta hostiles: saltos de línea, $(...), comillas
# invertidas, «;», comillas simples y dobles, espacios y tildes. Ningún nombre puede meter una orden en lo
# que se genera: cada línea del archivo es un comentario, un export o un alias, y cargarlo no ejecuta nada.
# Las «órdenes intrusas» son guiones falsos que, si llegaran a correr, dejarían una marca en $T.
. "$(dirname "$(readlink -f "$0")")/comun.sh"

nl=$'\n'
cr=$'\r'
tab=$'\t'
# Para escribir un valor dentro de comillas dobles en un rutas.config.sh de prueba.
dq() { local s=$1; s=${s//\\/\\\\}; s=${s//\$/\\\$}; s=${s//\`/\\\`}; s=${s//\"/\\\"}; printf '%s' "$s"; }

mkdir -p "$T/bin"
for c in intrusa-uno intrusa-dos intrusa-tres intrusa-cuatro intrusa-cinco intrusa-seis intrusa-siete \
    intrusa-ocho intrusa-diez INTRUSA-DIEZ; do
    printf '#!/bin/sh\n: > "%s"\n' "$T/MARCA-$c" >"$T/bin/$c"
    chmod +x "$T/bin/$c"
done
export PATH="$T/bin:$PATH"
marcas() { (cd "$T" && ls -d MARCA-* 2>/dev/null) | tr '\n' ' '; }

U="$T/raíz uno"
D="$T/dos \"comillas\" \$(intrusa-siete) \`intrusa-ocho\`"
mkdir -p "$U/línea${nl}intrusa-uno${nl}fin" "$U/fin${nl}" "$U/normal/sub${nl}intrusa-cinco${nl}x" \
    "$U/con \$(intrusa-dos) dentro" "$U/con \`intrusa-tres\` dentro" "$U/uno; intrusa-cuatro" \
    "$U/it's/sub \"dos\"" "$U/di \"hola\"" "$U/Ñandú con espacios" "$U/retorno${cr}intrusa-seis" \
    "$U/con${tab}tab" "$D/sub" "$T/diez/x"
cat >"$R/rutas.config.sh" <<EOF
RUTAS_ROOT_1="Uno|$(dq "$U")||3|"
RUTAS_ROOT_2="Dos|$(dq "$D")|dos|2|"
RUTAS_ROOT_3="Diez|$(dq "$T/diez")|$(dq 'a$(intrusa-diez)')|2|"
EOF

echo "== nombres hostiles en rutas.generated.sh"
salida=$(bash "$R/regenerate-rutas.sh" 2>"$T/avisos")
esperar "termina bien" "0" "$?"
avisos=$(cat "$T/avisos")
esperar "avisa de cada nombre con un salto de línea o un carácter de control (5)" "5" \
    "$(grep -c 'salto de línea' "$T/avisos")"
contiene "y del prefijo que no vale" "prefijo" "$avisos"
esperar "bash -n lo acepta" "ok" "$(bash -n "$R/rutas.generated.sh" 2>&1 && echo ok)"
esperar "cada línea es un comentario, un export o un alias (ninguna orden suelta)" "" \
    "$(grep -v -E "^(#.*|export [A-Z_][A-Z0-9_]*=\".*\"|alias cd-[A-Za-z0-9_-]+='.*')?\$" "$R/rutas.generated.sh")"
bash -c 'shopt -s expand_aliases; . "$1"' _ "$R/rutas.generated.sh" >/dev/null 2>&1
esperar "cargarlo no ejecuta nada" "" "$(marcas)"
esperar "los alias que salen (ninguno de un nombre con salto de línea o carácter de control)" "cd-and-con-espacios
cd-con-intrusa-dos-dentro
cd-con-intrusa-tres-dentro
cd-di-hola
cd-dos
cd-dos-sub
cd-drive
cd-its
cd-its-sub-dos
cd-normal
cd-uno-intrusa-cuatro" "$(alias_que_hay)"
esperar "y usarlos tampoco ejecuta nada" "" "$(marcas)"
esperar "\$(...) lleva a su carpeta" "$U/con \$(intrusa-dos) dentro" "$(adonde cd-con-intrusa-dos-dentro)"
esperar "las comillas invertidas, a la suya" "$U/con \`intrusa-tres\` dentro" "$(adonde cd-con-intrusa-tres-dentro)"
esperar "«;», a la suya" "$U/uno; intrusa-cuatro" "$(adonde cd-uno-intrusa-cuatro)"
esperar "las comillas simples y dobles, a la suya" "$U/it's/sub \"dos\"" "$(adonde cd-its-sub-dos)"
esperar "las dobles solas, a la suya" "$U/di \"hola\"" "$(adonde cd-di-hola)"
esperar "espacios y tildes, a la suya" "$U/Ñandú con espacios" "$(adonde cd-and-con-espacios)"
esperar "una raíz con comillas, \$(...) y comillas invertidas en su ruta: el export la deja igual" "$D" \
    "$(bash -c '. "$1" >/dev/null 2>&1; printf %s "$DRIVE_DOS"' _ "$R/rutas.generated.sh")"
esperar "y su alias lleva a la subcarpeta" "$D/sub" "$(adonde cd-dos-sub)"
esperar "al final, ni una orden intrusa ha corrido" "" "$(marcas)"

echo "== el panel asocia cada alias a su carpeta real (comillas, \$, comillas invertidas y \\)"
export AYUDA="$modulo/tests/comun.js"
mkdir -p "$U/barra\\invertida"
printf 'RUTAS_ROOT_1="Uno|%s||3|"\n' "$(dq "$U")" >"$R/rutas.config.sh"
cat >"$R/custom-aliases.sh" <<'EOF'
alias cd-fav-comillas='cd "$DRIVE/it'\''s/sub \"dos\""'
alias cd-fav-barra='cd "$DRIVE/barra\\invertida"'
EOF
bash "$R/regenerate-rutas.sh" >/dev/null 2>&1
node "$R/generate-dashboard.js" >/dev/null 2>&1
esperar "genera bien" "0" "$?"
# El guion, en un archivo: el bash 3.2 de macOS no entiende la comilla invertida suelta de un heredoc dentro de $(…).
cat >"$T/casos.js" <<'EOF'
const d = require(process.env.AYUDA).datos(process.env.HTML);
const U = process.env.U;
const casos = [["it's", 'cd-its'], ['it\'s/sub "dos"', 'cd-its-sub-dos'], ['it\'s/sub "dos"', 'cd-fav-comillas'],
  ['di "hola"', 'cd-di-hola'], ['con $(intrusa-dos) dentro', 'cd-con-intrusa-dos-dentro'],
  ['con `intrusa-tres` dentro', 'cd-con-intrusa-tres-dentro'], ['barra\\invertida', 'cd-barrainvertida'],
  ['barra\\invertida', 'cd-fav-barra']];
for (const [rel, a] of casos) {
  if (!(d.aliasByPath[U + '/' + rel] || []).includes(a)) console.log('falta ' + a + ' en ' + JSON.stringify(rel));
}
const favs = d.favorites.map((f) => f.alias).join(' ');
if (favs !== 'cd-fav-barra cd-fav-comillas') console.log('favoritos: ' + favs);
const raros = Object.keys(d.aliasByPath).filter((k) => /\\['"$`\\]|'\\''/.test(k));
if (raros.length) console.log('rutas con escapes sin deshacer: ' + JSON.stringify(raros));
console.log('fin');
EOF
salida=$(U="$U" HTML="$R/dashboard.html" node "$T/casos.js")
esperar "cada alias, en la ruta real de su carpeta; los favoritos, también" "fin" "$salida"

echo "== escritura de rutas.generated.sh"
# mktemp falso que apunta dónde se crea el temporal y llama al de verdad.
real_mktemp=$(command -v mktemp)
printf '#!/bin/sh\nprintf "%%s\\n" "$*" >>"%s"\nexec "%s" "$@"\n' "$T/mktemp.log" "$real_mktemp" >"$T/bin/mktemp"
chmod +x "$T/bin/mktemp"
node -e 'const t = Date.now() / 1000 - 3600; for (const f of process.argv.slice(1)) { require("fs").writeFileSync(f, ""); require("fs").utimesSync(f, t, t); }' \
    "$R/.rutas.generated.sh.viejo1"
: >"$R/.rutas.generated.sh.nuevo1"
mkdir -p "$U/Iconos" "$U/Icons" "$U/Icon"$'\r'
bash "$R/regenerate-rutas.sh" >"$T/salida" 2>"$T/avisos"
esperar "termina bien" "0" "$?"
contiene "el temporal va junto a rutas.generated.sh (el mv es un rename atómico)" "$R/.rutas.generated.sh." "$(cat "$T/mktemp.log" 2>/dev/null)"
esperar "no deja temporales suyos" ".rutas.generated.sh.nuevo1" "$(cd "$R" && ls -A | grep '^\.rutas\.generated')"
contiene "«Iconos» e «Icons» tienen su alias" "cd-iconos cd-icons" "$(alias_que_hay | tr '\n' ' ')"
no_contiene "«Icon⏎» (el de macOS) no, y sin aviso" "Icon" "$(cat "$T/avisos")"
rm -f "$R/.rutas.generated.sh.nuevo1"

cp "$R/rutas.generated.sh" "$T/antes.sh"
printf 'RUTAS_ROOT_1="Uno|%s||3|"\n' "$T/no-montada" >"$R/rutas.config.sh"
bash "$R/regenerate-rutas.sh" >/dev/null 2>"$T/avisos"
esperar "sin ninguna raíz montada, falla" "1" "$?"
contiene "y lo dice" "ninguna raíz" "$(cat "$T/avisos")"
esperar "sin vaciar rutas.generated.sh (las terminales siguen con sus alias)" "igual" \
    "$(cmp -s "$T/antes.sh" "$R/rutas.generated.sh" && echo igual || echo distinto)"

echo "== un alias vale lo que diga su última definición (overrides, unalias y favoritos)"
O="$T/override"
mkdir -p "$O/Proyecto" "$O/Otro" "$O/Tercero" "$O/Anulado" "$O/Borrado" "$O/FavUno" "$O/FavDos"
printf 'RUTAS_ROOT_1="Override|%s||3|"\n' "$O" >"$R/rutas.config.sh"
cat >"$R/custom-aliases.sh" <<'EOF'
alias cd-proyecto='cd "$DRIVE/Otro"'
alias cd-anulado='cd /una/ruta/absoluta'
alias cd-tercero='cd "$DRIVE_OTRA/Tercero"'
unalias cd-borrado
alias cd-fav='cd "$DRIVE/FavUno"'
alias cd-fav='cd "$DRIVE/FavDos"'
alias cd-fav-roto='cd "$DRIVE/FavUno"'
alias cd-fav-roto='cd /ruta/absoluta'
alias cd-fav-quitado='cd "$DRIVE/FavUno"'
unalias cd-fav-quitado
EOF
bash "$R/regenerate-rutas.sh" >/dev/null 2>&1
node "$R/generate-dashboard.js" >/dev/null 2>&1
esperar "genera bien con overrides" "0" "$?"
salida=$(O="$O" HTML="$R/dashboard.html" node - <<'EOF'
const d = require(process.env.AYUDA).datos(process.env.HTML);
const O = process.env.O;
const en = (rel) => d.aliasByPath[O + '/' + rel] || [];
const err = [];
if (en('Proyecto').includes('cd-proyecto')) err.push('Proyecto sigue llevando cd-proyecto');
if (!en('Otro').includes('cd-proyecto')) err.push('Otro no lleva cd-proyecto');
if (en('Anulado').includes('cd-anulado')) err.push('Anulado sigue llevando cd-anulado (override absoluto)');
if (en('Tercero').includes('cd-tercero')) err.push('Tercero sigue llevando cd-tercero (variable desconocida)');
if (en('Borrado').includes('cd-borrado')) err.push('Borrado sigue llevando cd-borrado (unalias)');
if (en('FavUno').includes('cd-fav')) err.push('FavUno sigue llevando cd-fav');
if (!en('FavDos').includes('cd-fav')) err.push('FavDos no lleva cd-fav');
if (en('FavUno').includes('cd-fav-roto')) err.push('FavUno sigue llevando cd-fav-roto');
if (en('FavUno').includes('cd-fav-quitado')) err.push('FavUno sigue llevando cd-fav-quitado');
const favMap = Object.fromEntries(d.favorites.map((f) => [f.alias, f.rel]));
if (favMap['cd-fav'] !== 'FavDos') err.push('favorito cd-fav apunta a ' + favMap['cd-fav']);
if (favMap['cd-proyecto'] !== 'Otro') err.push('favorito cd-proyecto apunta a ' + favMap['cd-proyecto']);
if ('cd-fav-roto' in favMap) err.push('cd-fav-roto salió en favoritos');
if ('cd-fav-quitado' in favMap) err.push('cd-fav-quitado salió en favoritos');
console.log(err.length ? err.join('\n') : 'fin');
EOF
)
esperar "gana la última definición en aliasByPath y en favorites; lo irreconocible y unalias anulan" "fin" "$salida"

echo "== las Unidades compartidas con número («Norte (1)»): la Unidad entera no es un duplicado"
GD="$T/mnt/GoogleDrive"
mkdir -p "$GD/SharedDrives/Norte (1)/actas" "$GD/SharedDrives/Norte (1)/Copia (1)" "$GD/SharedDrives/Este" "$GD/SharedDrives/Este (1)" \
    "$GD/SharedDrives/Oeste (1)" "$GD/SharedDrives/Oeste (2)" "$GD/SharedDrives/.oculta (1)" "$GD/MyDrive/Copia (1)" "$GD/MyDrive/Fotos"
cat >"$R/rutas.config.sh" <<EOF
RUTAS_ROOT_1="Mia|$GD/MyDrive||2|"
RUTAS_ROOT_2="Unidades|$GD/SharedDrives|sd|2|"
EOF
bash "$R/regenerate-rutas.sh" >/dev/null 2>&1
esperar "su alias va sin el número, salvo si hay otra que se llama igual; dentro y en My Drive, los duplicados se saltan" "cd-drive
cd-fotos
cd-sd
cd-sd-este
cd-sd-este-1
cd-sd-norte
cd-sd-norte-actas
cd-sd-oeste-1
cd-sd-oeste-2" "$(alias_que_hay)"
esperar "y lleva a su carpeta" "$GD/SharedDrives/Norte (1)/actas" "$(adonde cd-sd-norte-actas)"

resumen
