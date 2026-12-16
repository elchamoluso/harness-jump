#!/usr/bin/env bash
# tests/instalar.sh — install.sh, loader.sh y rutas.lib.sh en un HOME de mentira: que lo que escriben
# (rutas.config.sh y el bloque del ~/.bashrc) se lea igual que se escribió, sin ejecutar nada; que
# reinstalar conserve la configuración y lo tuyo del rc; y que rutas-jump-stop solo apunte a su servidor.
# Las «órdenes intrusas» dejan una marca en $T si llegan a correr. systemctl, launchctl y pkill son
# falsos: rutas-jump-stop nunca llega a los de verdad (pararían el panel que tengas en marcha).
. "$(dirname "$(readlink -f "$0")")/comun.sh"
export AYUDA="$modulo/tests/comun.js"

mkdir -p "$T/bin" "$T/tmp"
printf '#!/bin/sh\n: > "%s"\n' "$T/MARCA" >"$T/bin/intrusa"
printf '#!/bin/sh\nexit 1\n' >"$T/bin/systemctl"
printf '#!/bin/sh\nexit 1\n' >"$T/bin/launchctl"
printf '#!/bin/sh\nprintf "%%s\\n" "$@" >"%s"\nexit 1\n' "$T/pkill.args" >"$T/bin/pkill"
chmod +x "$T/bin/"*
export PATH="$T/bin:$PATH" TMPDIR="$T/tmp"
unset XDG_RUNTIME_DIR DBUS_SESSION_BUS_ADDRESS
for f in systemctl launchctl pkill; do
    [ "$(command -v "$f")" = "$T/bin/$f" ] || { echo "ABORTO: $f no es el falso de $T/bin"; exit 1; }
done

marca() { [ -e "$T/MARCA" ] && echo "se ejecutó" || echo "nada"; }
# Lo que bash lee de un rutas.config.sh, una clave por línea.
en_bash() { bash -c '. "$1" >/dev/null 2>&1; shift; for k; do printf "%s\n" "${!k}"; done' _ "$@"; }
# Lo que lee generate-dashboard.js (readConfig), visto en el window.DATA de dashboard.html.
en_panel() {
    rm -f "$R/dashboard.html"
    node "$R/generate-dashboard.js" >/dev/null 2>&1
    node -e '
        const d = require(process.env.AYUDA).datos(process.argv[1]);
        const s = d.sections[0] || {};
        const v = { base: s.base, etiqueta: s.label, lanzador: s.lanzador, titulo: d.brand.title, emoji: d.brand.emoji,
          acento: d.brand.accent, ambito: d.llaveAmbito, clis: d.launchers.clis.map((c) => c.id).join(",") };
        for (const k of process.argv.slice(2)) console.log(v[k]);' "$R/dashboard.html" "$@"
}
iguales() { cmp -s "$1" "$2" && echo igual || echo distinto; }

B="$T/base \"comillas\" \$(intrusa) \`intrusa\` \\ barra"
mkdir -p "$B/carpeta"
titulo='Mis "rutas" $(intrusa) `intrusa` \ fin'
emoji='🗂️ $HOME'
acento='#0070f3"; intrusa; "'

echo "== install.sh escribe rutas.config.sh escapado"
bash "$R/install.sh" --base "$B" --title "$titulo" --emoji "$emoji" --accent "$acento" --yes --no-shell >/dev/null 2>&1
esperar "termina bien" "0" "$?"
esperar "bash -n lo acepta" "ok" "$(bash -n "$R/rutas.config.sh" 2>&1 && echo ok)"
esperar "bash lee cada valor tal cual" "$B
$titulo
$emoji
$acento" "$(en_bash "$R/rutas.config.sh" RUTAS_BASE RUTAS_TITLE RUTAS_EMOJI RUTAS_ACCENT)"
esperar "y el panel (readConfig), igual" "$B
$titulo
$emoji
$acento" "$(en_panel base titulo emoji acento)"
esperar "sin ejecutar nada" "nada" "$(marca)"
salida=$(bash "$R/install.sh" --base "$B" --title "$(printf 'dos\nlíneas')" --yes --no-shell 2>&1)
esperar "un valor con salto de línea se rechaza" "1" "$?"
contiene "y lo dice" "salto de línea" "$salida"
esperar "sin tocar la config" "$titulo" "$(en_bash "$R/rutas.config.sh" RUTAS_TITLE)"

echo "== el bloque del ~/.bashrc y lo que se imprime para copiar, con el módulo en una carpeta rara"
M="$T/mód 'x' \"y\" \$(intrusa) \`intrusa\`/rutas"
mkdir -p "$(dirname "$M")"
cp -R "$R" "$M"
rm -f "$M/rutas.config.sh" "$M/rutas.generated.sh"
salida=$(bash "$M/install.sh" --base "$B" --yes 2>&1)
esperar "termina bien" "0" "$?"
esperar "cargar ~/.bashrc deja RUTAS_DIR igual" "$M" "$(bash -c '. "$HOME/.bashrc" >/dev/null 2>&1; printf %s "$RUTAS_DIR"')"
esperar "y carga las funciones" "function" "$(bash -c '. "$HOME/.bashrc" >/dev/null 2>&1; type -t rutas-help')"
cargar=$(printf '%s\n' "$salida" | sed -n 's/.*ejecuta:  \(source .*\) )$/\1/p')
esperar "el «source» que imprime lleva a su loader.sh" "$M/loader.sh" \
    "$(bash -c 'source() { printf %s "$1"; }; eval "$1"' _ "$cargar")"
cron=$(printf '%s\n' "$salida" | sed -n 's|.*\* \* \* \* /bin/bash \(.*\) >/dev/null 2>&1$|\1|p')
esperar "y la línea del crontab, a su regenerate-rutas.sh" "$M/regenerate-rutas.sh" "$(bash -c 'eval "printf %s $1"' _ "$cron")"
tienda='https://chromewebstore\.google\.com/detail/jgcebcpemnbojnlnakmfjkchjpnhahed$'
esperar "y la extensión de Chrome, con el enlace de la tienda al final de su línea" "1" \
    "$(printf '%s\n' "$salida" | grep -c "$tienda")"
esperar "sin ejecutar nada" "nada" "$(marca)"
rm -f "$HOME/.bashrc" "$HOME/.bashrc.rutasjump.bak"

echo "== una instalación nueva, sin --emoji ni --accent, no los escribe: el panel lleva la marca"
rm -f "$R/rutas.config.sh"
bash "$R/install.sh" --base "$B" --yes --no-shell >/dev/null 2>&1
esperar "termina bien" "0" "$?"
esperar "sin RUTAS_EMOJI ni RUTAS_ACCENT en rutas.config.sh" "" "$(grep -E 'RUTAS_(EMOJI|ACCENT)=' "$R/rutas.config.sh")"
esperar "y el panel, con los dos vacíos" "

Rutas" "$(en_panel emoji acento titulo)"
cp "$R/rutas.config.sh" "$T/config.nueva"
bash "$R/install.sh" --yes --no-shell >/dev/null 2>&1
esperar "reinstalar no los añade" "igual" "$(iguales "$T/config.nueva" "$R/rutas.config.sh")"
esperar "sin ejecutar nada" "nada" "$(marca)"

echo "== readConfig lee rutas.config.sh como bash"
mkdir -p "$HOME/raiz/x"
cat >"$R/rutas.config.sh" <<'EOF'
RUTAS_ROOT_1='Uno '\''comillas'\'' $HOME y "dobles"|'"$HOME"'/raiz|uno|2|'
export RUTAS_LANZADOR_UNO="lz \"x\" \$y \`z\` \\ w $HOME"
RUTAS_TITLE="Título $HOME y ${HOME}"
RUTAS_EMOJI=🦊 # un comentario
RUTAS_ACCENT="#123456"; RUTAS_LLAVE_AMBITO='personal'  # dos en una línea
RUTAS_CLIS=claude,codex
EOF
esperar "lo mismo que bash" "$(en_bash "$R/rutas.config.sh" RUTAS_ROOT_1 RUTAS_LANZADOR_UNO RUTAS_TITLE RUTAS_EMOJI \
    RUTAS_ACCENT RUTAS_LLAVE_AMBITO RUTAS_CLIS | sed '1s/|.*//')" "$(en_panel etiqueta lanzador titulo emoji acento ambito clis)"
esperar "con la base de la raíz expandida" "$HOME/raiz" "$(en_panel base)"

echo "== reinstalar conserva la configuración"
mkdir -p "$T/otra base"
cat >"$R/rutas.config.sh" <<'EOF'
# mi configuración, con comentarios
RUTAS_BASE="$HOME/raiz"
RUTAS_PORT="7777"
  export RUTAS_TITLE="Viejo"   # el título
RUTAS_EMOJI="🙂"; RUTAS_ACCENT="#111111"   # marca
export RUTAS_ROOT_1="Uno|$HOME/raiz|uno|2|"
RUTAS_START_DIR=""
RUTAS_LLAVE_AMBITO="personal"
RUTAS_CLIS="claude,codex"
RUTAS_LANZADOR_UNO="mi-lanzador uno"
EOF
cp "$R/rutas.config.sh" "$T/config.antes"
bash "$R/install.sh" --yes --no-shell >/dev/null 2>&1
esperar "sin cambiar nada, rutas.config.sh se queda igual, byte a byte" "igual" "$(iguales "$T/config.antes" "$R/rutas.config.sh")"
bash "$R/install.sh" --yes --no-shell --title 'Nuevo "título"' >/dev/null 2>&1
esperar "con --title solo cambia esa línea, con su export y su comentario" '<   export RUTAS_TITLE="Viejo"   # el título
>   export RUTAS_TITLE="Nuevo \"título\""   # el título' "$(diff "$T/config.antes" "$R/rutas.config.sh" | grep '^[<>]')"
salida=$(bash "$R/install.sh" --yes --no-shell --accent '#222222' 2>&1 >/dev/null)
contiene "si la clave comparte línea, avisa" "comparte línea" "$salida"
esperar "la deja y pone la nueva al final" 'RUTAS_EMOJI="🙂"; RUTAS_ACCENT="#111111"   # marca
RUTAS_ACCENT="#222222"' "$(grep -E 'RUTAS_(EMOJI|ACCENT)=' "$R/rutas.config.sh")"
esperar "bash sigue leyendo todo" "Uno|$HOME/raiz|uno|2|
personal
claude,codex
mi-lanzador uno
Nuevo \"título\"
🙂
#222222" "$(en_bash "$R/rutas.config.sh" RUTAS_ROOT_1 RUTAS_LLAVE_AMBITO RUTAS_CLIS RUTAS_LANZADOR_UNO RUTAS_TITLE \
    RUTAS_EMOJI RUTAS_ACCENT)"
esperar "y el panel, igual" "personal
claude,codex
mi-lanzador uno
Nuevo \"título\"
🙂
#222222" "$(en_panel ambito clis lanzador titulo emoji acento)"
salida=$(bash "$R/install.sh" --yes --no-shell --base "$T/otra base" 2>&1 >/dev/null)
contiene "con raíces RUTAS_ROOT_*, --base avisa de que mandan ellas" "RUTAS_ROOT_" "$salida"

echo "== el rc: no se toca si las marcas no casan, y reinstalar no lo cambia"
rm -f "$R/rutas.config.sh"
printf '%s\n' 'alias antes=1' '# >>> rutas-jump >>>' 'export RUTAS_DIR="/viejo"' 'alias despues=1' >"$HOME/.bashrc"
cp "$HOME/.bashrc" "$T/rc.antes"
salida=$(bash "$R/install.sh" --base "$HOME/raiz" --yes 2>&1)
esperar "un bloque sin cerrar: no instala" "1" "$?"
contiene "y lo dice" "sin cerrar" "$salida"
esperar "el rc, intacto (con lo de después de la marca)" "igual" "$(iguales "$T/rc.antes" "$HOME/.bashrc")"
esperar "y rutas.config.sh, sin escribir" "no" "$([ -e "$R/rutas.config.sh" ] && echo sí || echo no)"
printf '%s\n' 'alias antes=1' '# <<< rutas-jump <<<' 'alias despues=1' >"$HOME/.bashrc"
cp "$HOME/.bashrc" "$T/rc.antes"
bash "$R/install.sh" --base "$HOME/raiz" --yes >/dev/null 2>&1
esperar "un cierre suelto: tampoco" "1 igual" "$? $(iguales "$T/rc.antes" "$HOME/.bashrc")"
printf '%s\n' 'alias antes=1' '' '  # >>> rutas-jump >>>  ' 'export RUTAS_DIR="/viejo"' '# <<< rutas-jump <<<' 'alias despues=1' '' '' >"$HOME/.bashrc"
bash "$R/install.sh" --base "$HOME/raiz" --yes >/dev/null 2>&1
esperar "con las marcas bien, cambia el bloque y deja lo tuyo" "alias antes=1

alias despues=1

# >>> rutas-jump >>>
export RUTAS_DIR=\"$R\"
[ -f \"\$RUTAS_DIR/loader.sh\" ] && . \"\$RUTAS_DIR/loader.sh\"
# <<< rutas-jump <<<" "$(cat "$HOME/.bashrc")"
cp "$HOME/.bashrc" "$T/rc.1"
bash "$R/install.sh" --base "$HOME/raiz" --yes >/dev/null 2>&1
bash "$R/install.sh" --base "$HOME/raiz" --yes >/dev/null 2>&1
esperar "reinstalar deja el rc igual (sin sumar líneas en blanco)" "igual" "$(iguales "$T/rc.1" "$HOME/.bashrc")"
mkdir -p "$T/otra/rel"
(cd "$T/otra" && bash "$R/install.sh" --base ./rel/ --yes --no-shell >/dev/null 2>&1)
esperar "un --base relativo se guarda absoluto y sin barra final" "$T/otra/rel" "$(en_bash "$R/rutas.config.sh" RUTAS_BASE)"
esperar "no deja temporales" "" "$(ls -A "$T/tmp")"

echo "== la copia del rc: se hace la primera vez y el mensaje dice la que hay"
rm -f "$HOME/.bashrc" "$HOME/.bashrc.rutasjump.bak" "$HOME/.bashrc.drivejump.bak"
printf '%s\n' 'alias mio=1' >"$HOME/.bashrc"
salida=$(bash "$R/install.sh" --base "$HOME/raiz" --yes 2>&1)
esperar "la primera vez, la copia es el rc de antes" "alias mio=1" "$(cat "$HOME/.bashrc.rutasjump.bak" 2>&1)"
contiene "y el mensaje la nombra" "copia de antes de instalar está en $HOME/.bashrc.rutasjump.bak" "$salida"
salida=$(bash "$R/install.sh" --base "$HOME/raiz" --yes 2>&1)
esperar "reinstalar no la pisa" "alias mio=1" "$(cat "$HOME/.bashrc.rutasjump.bak" 2>&1)"
contiene "y la sigue nombrando" "copia de antes de instalar está en $HOME/.bashrc.rutasjump.bak" "$salida"
rm -f "$HOME/.bashrc.rutasjump.bak"
printf '%s\n' 'alias de_drive_jump=1' >"$HOME/.bashrc.drivejump.bak"
salida=$(bash "$R/install.sh" --base "$HOME/raiz" --yes 2>&1)
esperar "con la de drive-jump, no hace otra" "no" "$([ -e "$HOME/.bashrc.rutasjump.bak" ] && echo sí || echo no)"
contiene "y nombra la que hay" "copia de antes de instalar está en $HOME/.bashrc.drivejump.bak" "$salida"
no_contiene "sin nombrar una que no existe" ".bashrc.rutasjump.bak" "$salida"
rm -f "$HOME/.bashrc" "$HOME/.bashrc.rutasjump.bak" "$HOME/.bashrc.drivejump.bak"

echo "== loader.sh y rutas-jump-stop"
esperar "sourcear loader.sh sin RUTAS_START_DIR sale con 0" "0" "$(bash -c '. "$1" >/dev/null 2>&1; echo $?' _ "$R/loader.sh")"
RUTAS_DIR="$M" bash -c '. "$RUTAS_DIR/rutas.lib.sh"; rutas-jump-stop' >/dev/null 2>&1
patron=$(sed -n 2p "$T/pkill.args" 2>/dev/null)
casa() { printf '%s\n' "$1" | grep -cE -- "$patron"; }
esperar "pkill apunta al servidor de este módulo" "1 1" "$(casa "node $M/serve-dashboard.js") $(casa "/opt/node/bin/node $M/serve-dashboard.js")"
esperar "y no a un editor, otro clon u otra ruta parecida" "0 0 0 0" "$(casa "vim $M/serve-dashboard.js") \
$(casa "node /otro/clon/rutas/serve-dashboard.js") $(casa "node ${M//./X}/serve-dashboard.js") $(casa "node $M/serve-dashboard.jsx")"

echo "== rutas-jump-reiniciar (install.sh --reiniciar): solo el servidor de este módulo, y solo si está en marcha"
# Falsos que apuntan cada llamada en $LLAMADAS y contestan lo que diga el caso (CASO_*). El node falso solo finge el
# servidor: lo demás (generate-dashboard.js) va al de verdad. pgrep dice «en marcha» hasta que pasa pkill.
F="$T/falsos"
mkdir -p "$F"
NODE_REAL=$(command -v node)
export NODE_REAL
cat >"$F/systemctl" <<'EOF'
#!/bin/sh
echo "systemctl $*" >>"$LLAMADAS"
case "$*" in
    "--user cat rutas-jump.service") [ "${CASO_UNIDAD-}" = si ] ;;
    "--user show -p ExecStart --value rutas-jump.service")
        printf '{ path=/usr/bin/node ; argv[]=/usr/bin/node %s ; }\n' "$CASO_PROGRAMA" ;;
    "--user is-active --quiet rutas-jump.service") [ "${CASO_ACTIVO-}" = si ] ;;
    "--user restart rutas-jump.service") [ "${CASO_FALLA-}" != si ] ;;
    *) exit 1 ;;
esac
EOF
cat >"$F/launchctl" <<'EOF'
#!/bin/sh
echo "launchctl $*" >>"$LLAMADAS"
case "$1" in
    print) [ "${CASO_ACTIVO-}" = si ] ;;
    kickstart) exit 0 ;;
    *) exit 1 ;;
esac
EOF
cat >"$F/pgrep" <<'EOF'
#!/bin/sh
echo "pgrep $*" >>"$LLAMADAS"
[ "${CASO_ACTIVO-}" = si ] && [ ! -e "$LLAMADAS.parado" ]
EOF
cat >"$F/pkill" <<'EOF'
#!/bin/sh
echo "pkill $*" >>"$LLAMADAS"
: >"$LLAMADAS.parado"
EOF
cat >"$F/curl" <<'EOF'
#!/bin/sh
echo "curl $*" >>"$LLAMADAS"
EOF
cat >"$F/node" <<'EOF'
#!/bin/sh
case "$1" in
    */serve-dashboard.js) echo "node $* RUTAS_PORT=$RUTAS_PORT" >>"$LLAMADAS" ;;
    *) exec "$NODE_REAL" "$@" ;;
esac
EOF
chmod +x "$F"/*
con_falsos() { # con_falsos [CASO_…=…] <orden…>
    rm -f "$T/llamadas" "$T/llamadas.parado"
    env LLAMADAS="$T/llamadas" PATH="$F:$PATH" "$@"
}
reiniciar() { # reiniciar [CASO_…=…]: rutas-jump-reiniciar del módulo $M
    con_falsos "$@" RUTAS_DIR="$M" RUTAS_PORT=7799 bash -c '. "$RUTAS_DIR/rutas.lib.sh"; rutas-jump-reiniciar' 2>&1
}
llamo() { awk -v p="$1" 'index($0, p) == 1 { n++ } END { print n + 0 }' "$T/llamadas" 2>/dev/null || echo 0; }
aqui="$M/serve-dashboard.js"

salida=$(reiniciar CASO_UNIDAD=si CASO_ACTIVO=si CASO_PROGRAMA="$aqui")
esperar "la unidad de systemd de este módulo, en marcha, se reinicia" "1" "$(llamo 'systemctl --user restart rutas-jump.service')"
contiene "y lo dice" "✓ servidor reiniciado" "$salida"
salida=$(reiniciar CASO_UNIDAD=si CASO_ACTIVO=si CASO_PROGRAMA="/otro/clon/rutas/serve-dashboard.js")
esperar "la de otro clon no se toca" "0" "$(llamo 'systemctl --user restart')"
contiene "y dice por qué" "no lanza $aqui" "$salida"
salida=$(reiniciar CASO_UNIDAD=si CASO_PROGRAMA="$aqui")
esperar "una unidad parada no se arranca" "0 «»" "$(llamo 'systemctl --user restart') «${salida}»"

mkdir -p "$HOME/Library/LaunchAgents"
printf '<string>%s</string>\n' "$aqui" >"$HOME/Library/LaunchAgents/com.rutas-jump.plist"
reiniciar CASO_ACTIVO=si >/dev/null
esperar "el LaunchAgent de este módulo, cargado, se reinicia" "1" "$(llamo "launchctl kickstart -k gui/$(id -u)/com.rutas-jump")"
reiniciar >/dev/null
esperar "sin cargar, no se arranca" "0" "$(llamo 'launchctl kickstart')"
printf '<string>/otro/clon/rutas/serve-dashboard.js</string>\n' >"$HOME/Library/LaunchAgents/com.rutas-jump.plist"
reiniciar CASO_ACTIVO=si >/dev/null
esperar "el de otro clon no se toca" "0" "$(llamo 'launchctl kickstart')"
rm -rf "$HOME/Library"

salida=$(reiniciar)
esperar "sin dueño y sin servidor en marcha, no arranca ninguno" "0 0 «»" "$(llamo 'pkill') $(llamo 'node ') «${salida}»"
salida=$(reiniciar CASO_ACTIVO=si)
for _ in $(seq 40); do [ "$(llamo "node $aqui")" = 0 ] || break; sleep 0.1; done
esperar "el suyo en nohup se para y se vuelve a lanzar, en su puerto" "1 1" \
    "$(llamo 'pkill -f ') $(llamo "node $aqui RUTAS_PORT=7799")"
patron=$(sed -n 's/^pkill -f //p' "$T/llamadas")
esperar "pkill, con el mismo patrón que rutas-jump-stop" "1 0" "$(casa "node $aqui") $(casa "node /otro/clon/rutas/serve-dashboard.js")"
contiene "y lo dice" "✓ servidor reiniciado" "$salida"

salida=$(con_falsos CASO_UNIDAD=si CASO_ACTIVO=si CASO_PROGRAMA="$aqui" bash "$M/install.sh" --base "$B" --yes --no-shell 2>&1)
esperar "install.sh sin --reiniciar no lo toca" "0" "$(llamo 'systemctl --user restart')"
salida=$(con_falsos CASO_UNIDAD=si CASO_ACTIVO=si CASO_PROGRAMA="$aqui" bash "$M/install.sh" --base "$B" --yes --no-shell --reiniciar 2>&1)
esperar "con --reiniciar, lo reinicia" "0 1" "$? $(llamo 'systemctl --user restart rutas-jump.service')"
salida=$(con_falsos CASO_UNIDAD=si CASO_ACTIVO=si CASO_FALLA=si CASO_PROGRAMA="$aqui" bash "$M/install.sh" --base "$B" --yes --no-shell --reiniciar 2>&1)
esperar "si no puede, avisa y la instalación sigue bien" "0" "$?"
contiene "con el aviso" "AVISO: no pude reiniciar el servidor" "$salida"
esperar "sin ejecutar nada" "nada" "$(marca)"

echo "== README"
esperar "no junta dos asignaciones en una línea" "" \
    "$(grep -nE '^[[:space:]]*RUTAS_[A-Z0-9_]+=.*;[[:space:]]*RUTAS_[A-Z0-9_]+=' "$R/README.md")"

resumen
