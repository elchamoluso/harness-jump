#!/usr/bin/env bash
# install.sh — instalador de rutas-jump (ChromeOS · macOS · Linux).
#
# Qué hace:
#   1) Detecta tu carpeta base (tu Google Drive, o la que indiques) y tu shell.
#   2) Escribe rutas.config.sh con tu configuración.
#   3) Genera los aliases cd-* (rutas.generated.sh) escaneando esa carpeta.
#   4) Cablea tu ~/.bashrc o ~/.zshrc para cargarlo en cada terminal nueva.
#
# Al reinstalar, de rutas.config.sh solo cambia lo que cambie de estas cinco claves: RUTAS_BASE,
# RUTAS_PORT, RUTAS_TITLE, RUTAS_EMOJI y RUTAS_ACCENT. Lo demás (RUTAS_ROOT_*, RUTAS_LLAVE_AMBITO,
# RUTAS_CLIS, RUTAS_LANZADOR_*, tus comentarios…) se queda como está.
#
# Uso interactivo:     bash install.sh
# Uso no interactivo:  bash install.sh --base /ruta/a/carpeta --yes
#
# Flags:
#   --base DIR     Carpeta base a escanear (si se omite, se autodetecta/pregunta).
#   --port N       Puerto del dashboard (def. 7777).
#   --title T      Título del dashboard (def. "Rutas").
#   --emoji E      Emoji del dashboard en lugar del símbolo de harness-jump (def. el símbolo).
#   --accent C     Color de acento en lugar del turquesa de la marca, p.ej. "#0070f3".
#   --yes          No preguntar; usa lo detectado/los flags.
#   --no-shell     No tocar ~/.bashrc / ~/.zshrc (solo config + generar).
#   --reiniciar    Si el servidor del dashboard está en marcha, lo reinicia con el código nuevo (bootstrap.sh lo
#                  pasa al instalar y al actualizar). Si no lo está, no lo arranca.
#   --help         Muestra esta ayuda.
set -e

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]:-$0}")" && pwd)"
CONFIG="$REPO_DIR/rutas.config.sh"
CLAVES="RUTAS_BASE RUTAS_PORT RUTAS_TITLE RUTAS_EMOJI RUTAS_ACCENT"
TMP_CFG=""; TMP_RC=""
trap '[ -z "$TMP_CFG" ] || rm -f "$TMP_CFG"; [ -z "$TMP_RC" ] || rm -f "$TMP_RC"' EXIT

# Para escribir un valor entre comillas dobles en un archivo que se sourcea (rutas.config.sh, el rc):
# \ $ ` y " van con barra, y así se lee tal cual, sin ejecutar nada. Los saltos de línea se rechazan antes.
esc_dq() {
    local s="$1"
    s="${s//\\/\\\\}"
    s="${s//\$/\\\$}"
    s="${s//\`/\\\`}"
    s="${s//\"/\\\"}"
    printf '%s' "$s"
}
# Para lo que se imprime para copiar y pegar en una terminal: entre comillas simples.
esc_sq() { printf "'%s'" "$(printf '%s' "$1" | sed "s/'/'\\\\''/g")"; }
# Lo que va entre comillas en rutas.config.sh o en el rc no puede llevar saltos de línea: partiría la
# asignación, y config.js (generate-dashboard.js y serve-dashboard.js) la lee línea a línea.
una_linea() {
    case "$2" in
        *$'\n'* | *$'\r'*) echo "✗ $1 no puede llevar un salto de línea." >&2; exit 1 ;;
    esac
}

# ---------- valores por defecto / previos ----------
# Sin emoji ni acento, el panel lleva la marca de harness-jump: vacíos no se escriben en rutas.config.sh.
RUTAS_BASE=""; RUTAS_PORT="7777"; RUTAS_TITLE="Rutas"; RUTAS_EMOJI=""; RUTAS_ACCENT=""
# Si re-instalas, parte de tus valores actuales.
# shellcheck source=/dev/null
[ -f "$CONFIG" ] && . "$CONFIG"
# Lo que había, para no reescribir en rutas.config.sh lo que no cambia.
for c in $CLAVES; do printf -v "ANTES_$c" '%s' "${!c}"; done

# ---------- flags ----------
print_help() { awk 'NR>1 && /^#/{sub(/^# ?/,"");print;next} NR>1{exit}' "$0"; }
ASSUME_YES=false; DO_SHELL=true; BASE_FROM_FLAG=false; REINICIAR=false
while [ $# -gt 0 ]; do
    case "$1" in
        --base)   RUTAS_BASE="${2:?--base requiere una ruta}"; BASE_FROM_FLAG=true; shift 2 ;;
        --port)   RUTAS_PORT="${2:?--port requiere un número}"; shift 2 ;;
        --title)  RUTAS_TITLE="${2:?--title requiere un texto}"; shift 2 ;;
        --emoji)  RUTAS_EMOJI="${2:?--emoji requiere un valor}"; shift 2 ;;
        --accent) RUTAS_ACCENT="${2:?--accent requiere un color}"; shift 2 ;;
        --yes|-y) ASSUME_YES=true; shift ;;
        --no-shell) DO_SHELL=false; shift ;;
        --reiniciar) REINICIAR=true; shift ;;
        --help|-h) print_help; exit 0 ;;
        *) echo "Flag desconocido: $1" >&2; exit 2 ;;
    esac
done

echo "rutas-jump · instalador"
echo "  repo: $REPO_DIR"

# ---------- detectar carpeta base ----------
detect_base() {
    local c acct root
    # ChromeOS / Crostini
    [ -d "/mnt/chromeos/GoogleDrive/MyDrive" ] && { echo "/mnt/chromeos/GoogleDrive/MyDrive"; return; }
    # macOS — Google Drive vía CloudStorage (GoogleDrive-<cuenta>/<raíz localizada>)
    if [ -d "$HOME/Library/CloudStorage" ]; then
        for acct in "$HOME"/Library/CloudStorage/GoogleDrive-*/; do
            [ -d "$acct" ] || continue
            for root in "$acct"*/; do
                [ -d "$root" ] || continue
                case "$(basename "$root")" in
                    "My Drive"|"Mi unidad"|"O meu disco"|"Meu Drive"|"Mon Drive"|"Il mio Drive"|"Mein Drive")
                        echo "${root%/}"; return ;;
                esac
            done
            for root in "$acct"*/; do [ -d "$root" ] && { echo "${root%/}"; return; }; done
        done
    fi
    # Linux — ubicaciones comunes
    for c in "$HOME/GoogleDrive" "$HOME/Google Drive" "$HOME/gdrive"; do
        [ -d "$c" ] && { echo "$c"; return; }
    done
    echo ""
}

# Si la base heredada de una config previa ya no existe (carpeta movida) y no se pasó --base,
# vacíala para volver a autodetectar en lugar de fallar.
if [ -n "$RUTAS_BASE" ] && [ ! -d "$RUTAS_BASE" ] && [ "$BASE_FROM_FLAG" != true ]; then
    RUTAS_BASE=""
fi
if [ -z "$RUTAS_BASE" ]; then
    RUTAS_BASE="$(detect_base)"
fi

if [ "$ASSUME_YES" != true ] && [ -t 0 ]; then
    if [ -n "$RUTAS_BASE" ]; then
        printf "→ Carpeta base a navegar [%s]: " "$RUTAS_BASE"
    else
        printf "→ Carpeta base a navegar (ruta absoluta): "
    fi
    read -r reply
    [ -n "$reply" ] && RUTAS_BASE="$reply"
fi

# Expande ~ inicial por si lo escribieron a mano.
case "$RUTAS_BASE" in "~"|"~/"*) RUTAS_BASE="$HOME${RUTAS_BASE#\~}" ;; esac

if [ -z "$RUTAS_BASE" ]; then
    echo "✗ No se indicó carpeta base. Pásala con --base /ruta o ejecuta sin --yes." >&2
    exit 1
fi
for c in $CLAVES; do una_linea "$c" "${!c}"; done
if [ ! -d "$RUTAS_BASE" ]; then
    echo "✗ La carpeta no existe: $RUTAS_BASE" >&2
    echo "  (¿Google Drive montado? Revisa la ruta.)" >&2
    exit 1
fi
# Ruta absoluta y sin barra final: un --base relativo solo valdría desde la carpeta en que se instaló, y
# las terminales nuevas, systemd y launchd arrancan en otra.
base_abs="$(CDPATH= cd -- "$RUTAS_BASE" && pwd)" || { echo "✗ No puedo entrar en la carpeta: $RUTAS_BASE" >&2; exit 1; }
RUTAS_BASE="$base_abs"
echo "  base: $RUTAS_BASE"
if [ "$BASE_FROM_FLAG" = true ] && [ -f "$CONFIG" ] \
    && grep -Eq '^[[:space:]]*(export[[:space:]]+)?RUTAS_ROOT_[0-9]+=' "$CONFIG"; then
    echo "  AVISO: rutas.config.sh define raíces (RUTAS_ROOT_*), y mandan sobre RUTAS_BASE: --base no cambia lo" >&2
    echo "         que se escanea. Las raíces se cambian a mano en $CONFIG." >&2
fi

# ---------- comprobar el rc antes de tocar nada ----------
# Marcas del bloque, ancladas. Si alguna está suelta (un bloque sin cerrar, un cierre de más), no se toca el
# rc: quitar el bloque se llevaría por delante todo lo que hay detrás de la apertura.
ABRE='^[[:space:]]*# >>> (drive|rutas)-jump >>>[[:space:]]*$'
CIERRA='^[[:space:]]*# <<< (drive|rutas)-jump <<<[[:space:]]*$'
if [ "$DO_SHELL" = true ]; then
    case "${SHELL:-}" in
        */zsh) RC="$HOME/.zshrc" ;;
        */bash) RC="$HOME/.bashrc" ;;
        *) if [ -n "${ZSH_VERSION:-}" ]; then RC="$HOME/.zshrc"; else RC="$HOME/.bashrc"; fi ;;
    esac
    una_linea "La ruta del módulo" "$REPO_DIR"
    if [ -f "$RC" ] && ! awk -v abre="$ABRE" -v cierra="$CIERRA" '
        $0 ~ abre { if (dentro) { mal = 1; exit } dentro = 1; next }
        $0 ~ cierra { if (!dentro) { mal = 1; exit } dentro = 0 }
        END { exit (mal || dentro) }' "$RC"; then
        echo "✗ $RC tiene un bloque de rutas-jump sin cerrar, o un cierre suelto: no lo toco, para no borrar nada" >&2
        echo "  tuyo. Arregla a mano las líneas «# >>> rutas-jump >>>» y «# <<< rutas-jump <<<» y vuelve a instalar." >&2
        exit 1
    fi
fi

# ---------- escribir config ----------
# La primera vez, entera. Al reinstalar, solo las claves que cambian, en su sitio: una línea CLAVE=valor
# (con export delante o un comentario detrás) se sustituye; si la clave comparte línea con más cosas, esa
# línea se deja y la nueva asignación va al final, que es la que manda; y si no estaba, también al final.
# (Con read y no con $(cat <<…): el bash 3.2 de macOS se lía con las comillas de un heredoc dentro de $(…).)
IFS= read -r -d '' AWK_CONFIG <<'AWK' || true
BEGIN { n = split(ENVIRON["RJ_CAMBIAR"], k, " "); for (i = 1; i <= n; i++) cambiar[k[i]] = 1 }
match($0, /^[[:space:]]*(export[[:space:]]+)?RUTAS_[A-Z0-9_]+=/) {
    pre = substr($0, 1, RLENGTH - 1)
    clave = pre
    sub(/^[[:space:]]*(export[[:space:]]+)?/, "", clave)
    if (clave in cambiar) {
        resto = substr($0, RLENGTH + 1)
        if (resto ~ /^("([^"\\]|\\.)*"|'[^']*'|[^[:space:];"'\\]*)[[:space:]]*(#.*)?$/) {
            match(resto, /^("([^"\\]|\\.)*"|'[^']*'|[^[:space:];"'\\]*)/)
            print pre "=\"" ENVIRON["RJ_" clave] "\"" substr(resto, RLENGTH + 1)
            hecho[clave] = 1
            next
        }
        compleja[clave] = 1
    }
}
# Una clave que cambia y aparece en mitad de otra línea (RUTAS_X=…; RUTAS_ACCENT=…): esa línea se queda,
# y por eso la nueva va al final.
!/^[[:space:]]*#/ { for (c in cambiar) if ($0 ~ ("(^|[;[:space:]])(export[[:space:]]+)?" c "=")) compleja[c] = 1 }
{ print }
END {
    for (i = 1; i <= n; i++) {
        c = k[i]
        if (c in compleja) print "  AVISO: " c " comparte línea con más cosas en rutas.config.sh: la dejo, y pongo el valor nuevo al final, que manda." > "/dev/stderr"
        if (!(c in hecho) || (c in compleja)) print c "=\"" ENVIRON["RJ_" c] "\""
    }
}
AWK
if [ ! -f "$CONFIG" ]; then
    TMP_CFG="$(mktemp)"
    {
        echo "# rutas.config.sh — configuración local (generado por install.sh; edítalo libremente)."
        echo "# Está en .gitignore: es tuyo, no se publica."
        for c in $CLAVES; do [ -n "${!c}" ] || continue; printf '%s="%s"\n' "$c" "$(esc_dq "${!c}")"; done
    } > "$TMP_CFG"
else
    CAMBIAR=""
    for c in $CLAVES; do
        a="ANTES_$c"
        [ "${!c}" = "${!a}" ] || CAMBIAR="$CAMBIAR $c"
    done
    if [ -n "$CAMBIAR" ]; then
        TMP_CFG="$(mktemp)"
        RJ_CAMBIAR="$CAMBIAR" RJ_RUTAS_BASE="$(esc_dq "$RUTAS_BASE")" RJ_RUTAS_PORT="$(esc_dq "$RUTAS_PORT")" \
            RJ_RUTAS_TITLE="$(esc_dq "$RUTAS_TITLE")" RJ_RUTAS_EMOJI="$(esc_dq "$RUTAS_EMOJI")" \
            RJ_RUTAS_ACCENT="$(esc_dq "$RUTAS_ACCENT")" awk "$AWK_CONFIG" "$CONFIG" > "$TMP_CFG"
    fi
fi
if [ -n "$TMP_CFG" ]; then
    bash -n "$TMP_CFG" || { echo "✗ No sé escribir rutas.config.sh sin romperlo: lo dejo como estaba." >&2; exit 1; }
    # cat (no mv): si rutas.config.sh es un enlace (a tus dotfiles, por ejemplo), sigue siéndolo.
    cat "$TMP_CFG" > "$CONFIG"
    echo "  ✓ Escrito rutas.config.sh"
else
    echo "  ✓ rutas.config.sh, sin cambios"
fi

# ---------- generar aliases ----------
echo "→ Generando aliases (escaneando la carpeta base)…"
bash "$REPO_DIR/regenerate-rutas.sh" || { echo "✗ Fallo al generar aliases; revisa RUTAS_BASE en $CONFIG" >&2; exit 1; }

# ---------- cablear el shell ----------
if [ "$DO_SHELL" = true ]; then
    touch "$RC"
    # Backup del rc original SOLO la primera vez (no clobberear en re-instalaciones). Si ya estaba la de drive-jump, no
    # se hace otra: el mensaje dice la copia que hay de verdad.
    COPIA_RC=""
    if [ -f "$RC.rutasjump.bak" ]; then COPIA_RC="$RC.rutasjump.bak"
    elif [ -f "$RC.drivejump.bak" ]; then COPIA_RC="$RC.drivejump.bak"
    elif cp "$RC" "$RC.rutasjump.bak" 2>/dev/null; then COPIA_RC="$RC.rutasjump.bak"
    fi

    # Quita el bloque previo (marcadores drive-jump O rutas-jump, para limpiar el legacy sin dejar
    # huérfanos), las líneas 'source' del sistema antiguo y las líneas en blanco del final (si no,
    # cada reinstalación sumaba una). Acotado para no borrar líneas legítimas del usuario.
    TMP_RC="$(mktemp)"
    awk -v abre="$ABRE" -v cierra="$CIERRA" '
        $0 ~ abre { fuera = 1; next }
        fuera { if ($0 ~ cierra) fuera = 0; next }
        /^[[:space:]]*(source|\.|\[).*\/(rutas|mac-rutas)\.sh/ { next }
        /^# Aliases de carpetas Google Drive/ { next }
        /^[[:space:]]*$/ { blancas = blancas $0 "\n"; next }
        { printf "%s%s\n", blancas, $0; blancas = "" }
    ' "$RC" > "$TMP_RC"
    {
        echo ""
        echo "# >>> rutas-jump >>>"
        printf 'export RUTAS_DIR="%s"\n' "$(esc_dq "$REPO_DIR")"
        echo '[ -f "$RUTAS_DIR/loader.sh" ] && . "$RUTAS_DIR/loader.sh"'
        echo "# <<< rutas-jump <<<"
    } >> "$TMP_RC"
    # cat (no mv) para preservar inode/modo/propietario del rc original.
    cat "$TMP_RC" > "$RC"
    if [ -n "$COPIA_RC" ]; then
        echo "  ✓ Cableado $RC (la copia de antes de instalar está en $COPIA_RC)"
    else
        echo "  ✓ Cableado $RC (no pude guardar una copia de antes)"
    fi
else
    echo "  (--no-shell: no se tocó ningún rc)"
fi

# ---------- el servidor, con el código nuevo ----------
# Con --reiniciar, el servidor de este módulo que esté en marcha se reinicia con su dueño (rutas-jump-reiniciar, en
# rutas.lib.sh). Sin set -e: un fallo aquí es un aviso, no una instalación fallida.
if [ "$REINICIAR" = true ]; then
    ( set +e; RUTAS_DIR="$REPO_DIR"; RUTAS_PORT="$RUTAS_PORT"; . "$REPO_DIR/rutas.lib.sh"; rutas-jump-reiniciar ) \
        || echo "  AVISO: no pude reiniciar el servidor; hazlo tú con rutas-jump-stop y rutas-jump." >&2
fi

# Lo que se imprime para copiar y pegar, entre comillas simples (en el crontab, además, % es especial).
CARGAR="source $(esc_sq "$REPO_DIR/loader.sh")"
CRON="*/30 * * * * /bin/bash $(esc_sq "$REPO_DIR/regenerate-rutas.sh" | sed 's/%/\\%/g') >/dev/null 2>&1"
cat <<EOF

✓ Instalación completa.

  Abre una terminal NUEVA (o ejecuta:  $CARGAR )
  y prueba:
    rutas-help        # lista todos los atajos cd-*
    cd-drive          # salta a la raíz de tu carpeta base
    rutas-jump         # abre el dashboard web en el navegador

  La extensión de Chrome (también en Edge, Brave y ChromeOS) copia, desde la carpeta de Drive que tengas abierta en
  el navegador, el comando que abre tu agente en ella. La instalas tú, desde la tienda:
    https://chromewebstore.google.com/detail/jgcebcpemnbojnlnakmfjkchjpnhahed

  Atajos personales: copia custom-aliases.example.sh a custom-aliases.sh y edítalo.
  Mantén actualizado automáticamente (opcional) añadiendo a tu crontab:
    $CRON
EOF
