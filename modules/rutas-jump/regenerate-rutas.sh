#!/usr/bin/env bash
# regenerate-rutas.sh — escanea las raíces (RUTAS_ROOT_*) y regenera rutas.generated.sh
# con los aliases cd-* actualizados. Cross-platform (ChromeOS, macOS, Linux).
#
# Las raíces se leen de rutas.config.sh:
#   RUTAS_ROOT_N="etiqueta|path|prefijo|maxdepth|filtro"   (filtro: "" | "whitelist:a,b" | "blacklist:a,b")
# Retro-compat: si no hay RUTAS_ROOT_*, se usa RUTAS_BASE como raíz única (sin prefijo).
# Ejecutar:  bash regenerate-rutas.sh      ·      o vía función:  rutas-refresh
set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]:-$0}")" && pwd)"
CONFIG="$SCRIPT_DIR/rutas.config.sh"

if [ ! -f "$CONFIG" ]; then
    echo "ERROR: falta $CONFIG" >&2
    echo "  Ejecuta primero:  bash \"$SCRIPT_DIR/install.sh\"" >&2
    exit 1
fi
# shellcheck source=/dev/null
. "$CONFIG"

OUT="$SCRIPT_DIR/rutas.generated.sh"

# --- Recolectar las raíces (RUTAS_ROOT_1, _2, …) o caer a RUTAS_BASE ---
roots=()
i=1
while :; do
    var="RUTAS_ROOT_$i"
    val="${!var:-}"
    [ -z "$val" ] && break
    roots+=("$val")
    i=$((i + 1))
done
if [ ${#roots[@]} -eq 0 ] && [ -n "${RUTAS_BASE:-}" ]; then
    roots+=("Drive|$RUTAS_BASE||40|")
fi
if [ ${#roots[@]} -eq 0 ]; then
    echo "ERROR: ni RUTAS_ROOT_* ni RUTAS_BASE definidos en $CONFIG" >&2
    exit 1
fi

# Normaliza un nombre de carpeta a un alias-safe ASCII (minúsculas; espacios/_ → guión; resto fuera).
# LC_ALL=C lo hace DETERMINISTA en ChromeOS, Linux y macOS (mismo resultado, sin depender del locale).
# tr -cd y no sed: sed trabaja por líneas y conservaba los saltos de línea del nombre.
normalize() {
    printf '%s' "$1" | LC_ALL=C tr '[:upper:]' '[:lower:]' | LC_ALL=C tr ' _' '--' | LC_ALL=C tr -cd 'a-z0-9-'
}

# ¿Lleva el nombre un salto de línea u otro carácter de control? Cada línea de rutas.generated.sh es
# una orden de shell: un salto de línea en un nombre (válido en POSIX y en Google Drive) partiría el
# alias en varias y la del medio se ejecutaría en cada terminal nueva. Esos nombres se saltan.
tiene_control() {
    case "$1" in *$'\n'* | *$'\r'*) return 0 ;; esac
    [[ "$1" == *[[:cntrl:]]* ]]
}

# Cita con %q, para que los caracteres de control de un nombre no lleguen crudos a la terminal. En el locale C:
# con uno UTF-8, el bash 3.2 de macOS escapa solo algunos bytes de una letra con tilde y deja un UTF-8 roto.
citar() { (LC_ALL=C; printf '%q' "$1"); }

avisar_control() {
    printf 'AVISO: se salta %s: su nombre lleva un salto de línea u otro carácter de control.\n' "$(citar "$1")" >&2
}

# Carpetas que NO generan alias: ocultas, screencast con fecha, Icon\r de Mac, duplicados "(N)".
# Icon\r exacto: con Icon* se perdían carpetas como «Iconos» o «Icons».
should_skip() {
    local name="$1"
    [[ "$name" =~ ^\. ]] && return 0
    [[ "$name" =~ ^screencast-[0-9]{4}-[0-9]{2}-[0-9]{2} ]] && return 0
    [[ "$name" == $'Icon\r' ]] && return 0
    [[ "$name" =~ \([0-9]+\)$ ]] && return 0
    return 1
}

# ¿Es $1 la carpeta de las Unidades compartidas? Cuelga de la de Google Drive (GoogleDrive o GoogleDrive-<correo>), como
# My Drive, y su nombre cambia con el idioma: es la que no se llama como My Drive (los nombres de install.sh).
es_de_unidades() {
    local padre="${1%/*}"
    case "${padre##*/}" in GoogleDrive | GoogleDrive-*) ;; *) return 1 ;; esac
    case "${1##*/}" in
        MyDrive | "My Drive" | "Mi unidad" | "O meu disco" | "Meu Drive" | "Mon Drive" | "Il mio Drive" | "Mein Drive") return 1 ;;
    esac
    return 0
}
con_numero='^(.+) \([0-9]+\)$'

# ¿Hay en $1 más de una Unidad que se llame $2, con número o sin él?
varias_unidades() {
    local u n=0
    for u in "$1/$2"/ "$1/$2 ("[0-9]*")"/; do [ -d "$u" ] && n=$((n + 1)); done
    [ "$n" -gt 1 ]
}

# Escapa un nombre para el interior de comillas dobles (\, $, `, ").
esc_dq() {
    local s="$1"
    s="${s//\\/\\\\}"
    s="${s//\$/\\\$}"
    s="${s//\`/\\\`}"
    s="${s//\"/\\\"}"
    printf '%s' "$s"
}

# Emite:  alias <name>='cd "$<VAR>/<path>"'   (<path> ya escapado para comillas dobles)
# Defensa en profundidad: un nombre de alias que no sea cd-[A-Za-z0-9_-] o un camino con un carácter
# de control no se escriben nunca.
emit_alias() {
    local name="$1" var="$2" path_dq="$3"
    [[ "$name" =~ ^cd-[A-Za-z0-9_-]+$ ]] || return 0
    tiene_control "$path_dq" && return 0
    local body="cd \"\$${var}/${path_dq}\"" q="'" qq="'\\''"
    # La comilla y su escape, en variables: con \' escrito en el reemplazo, el bash 3.2 de macOS deja la barra.
    body="${body//$q/$qq}"
    printf "alias %s='%s'\n" "$name" "$body"
}

# ¿está $1 en la lista CSV $2?
in_csv() {
    case ",$2," in *",$1,"*) return 0 ;; *) return 1 ;; esac
}

# Nombre de la variable base para un prefijo ("" → DRIVE, "sd" → DRIVE_SD).
var_for_prefix() {
    if [ -z "$1" ]; then printf 'DRIVE'; else printf 'DRIVE_%s' "$(printf '%s' "$1" | LC_ALL=C tr '[:lower:]' '[:upper:]')"; fi
}

# Las raíces que valen: existen y su prefijo da un nombre de variable válido (DRIVE_<PREFIJO>) y un
# alias limpio. El prefijo sale de rutas.config.sh, pero se escribe tal cual en rutas.generated.sh:
# uno con «$(…)», «;» o un espacio sería una orden al cargarlo.
r_labels=(); r_bases=(); r_prefixes=(); r_vars=(); r_filters=()
for entry in "${roots[@]}"; do
    IFS='|' read -r r_label r_base r_prefix r_maxd r_filter <<< "$entry"
    case "$r_base" in "~"|"~/"*) r_base="$HOME${r_base#\~}" ;; esac
    while [ "${#r_base}" -gt 1 ] && [ "${r_base%/}" != "$r_base" ]; do r_base="${r_base%/}"; done
    [ -d "$r_base" ] || continue
    if ! [[ "$r_prefix" =~ ^[A-Za-z0-9_]*$ ]]; then
        printf 'AVISO: se salta la raíz %s: su prefijo %s no vale (solo letras, números y _).\n' \
            "$(citar "$r_label")" "$(citar "$r_prefix")" >&2
        continue
    fi
    r_labels+=("$r_label"); r_bases+=("$r_base"); r_prefixes+=("$r_prefix")
    r_vars+=("$(var_for_prefix "$r_prefix")"); r_filters+=("$r_filter")
done

# Sin ninguna raíz que exista (la Drive sin montar, un cron al arrancar…), no se toca rutas.generated.sh:
# vaciarlo dejaría sin alias a cada terminal nueva hasta la próxima regeneración.
if [ ${#r_bases[@]} -eq 0 ]; then
    echo "ERROR: ninguna raíz de $CONFIG existe ahora mismo (¿la Drive sin montar?); no toco $OUT." >&2
    exit 1
fi

# Escritura atómica: el temporal va en la MISMA carpeta que rutas.generated.sh, para que el mv sea un
# rename(2). En /tmp (a menudo otro sistema de archivos, tmpfs) mv copia y borra, y una terminal que se
# abriera justo entonces cargaría el archivo a medias. Antes se borran los temporales de más de un
# minuto que dejara una regeneración matada (el servidor mata el grupo al vencer su tope).
find "$SCRIPT_DIR" -maxdepth 1 -name '.rutas.generated.sh.*' -type f -mmin +1 -exec rm -f {} + 2>/dev/null || true
TMP=$(mktemp "$SCRIPT_DIR/.rutas.generated.sh.XXXXXX")
trap 'rm -f "$TMP"' EXIT

{
    echo "#!/usr/bin/env bash"
    echo "# rutas.generated.sh — AUTOGENERADO por regenerate-rutas.sh. NO EDITAR."
    echo "# Atajos personales en custom-aliases.sh · Regenerar: rutas-refresh"
    echo ""

    # --- exports de las variables base (una por raíz), con la ruta escapada para comillas dobles ---
    for n in "${!r_bases[@]}"; do
        printf 'export %s="%s"\n' "${r_vars[$n]}" "$(esc_dq "${r_bases[$n]}")"
    done

    # --- aliases por raíz (nivel 1 y 2) ---
    for n in "${!r_bases[@]}"; do
        r_label="${r_labels[$n]}"; r_base="${r_bases[$n]}"; r_prefix="${r_prefixes[$n]}"
        var="${r_vars[$n]}"; r_filter="${r_filters[$n]}"
        if [ -z "$r_prefix" ]; then aprefix=""; else aprefix="${r_prefix}-"; fi
        wl=""; bl=""
        case "$r_filter" in
            whitelist:*) wl="${r_filter#whitelist:}" ;;
            blacklist:*) bl="${r_filter#blacklist:}" ;;
        esac

        echo ""
        echo "# === ${r_label//[[:cntrl:]]/ } ==="
        if [ -z "$r_prefix" ]; then
            echo "alias cd-drive='cd \"\$${var}\"'"
        else
            echo "alias cd-${r_prefix}='cd \"\$${var}\"'"
        fi

        # Raíces (nivel 1) + subcarpetas (nivel 2). El nombre sale de quitar la barra final y lo que va
        # hasta la última barra, sin basename: $(basename …) se come los saltos de línea del final.
        for root in "$r_base"/*/; do
            [ -d "$root" ] || continue
            root_name="${root%/}"; root_name="${root_name##*/}"
            # Una Unidad compartida con número, «Norte (1)», no es un duplicado: Google Drive se lo pone a su carpeta cuando
            # hay otra que se llama igual, y lo deja aunque ya no esté. Su alias va sin él, salvo si hay otra montada.
            alias_de=$root_name
            if es_de_unidades "$r_base" && [[ "$root_name" =~ $con_numero ]]; then
                should_skip "${BASH_REMATCH[1]}" && continue
                varias_unidades "$r_base" "${root_name% (*}" || alias_de=${root_name% (*}
            else
                should_skip "$root_name" && continue
            fi
            if tiene_control "$root_name"; then avisar_control "${root%/}"; continue; fi
            [ -n "$wl" ] && { in_csv "$root_name" "$wl" || continue; }
            [ -n "$bl" ] && { in_csv "$root_name" "$bl" && continue; }
            alias_root=$(normalize "$alias_de")
            [ -z "$alias_root" ] && continue
            emit_alias "cd-${aprefix}${alias_root}" "$var" "$(esc_dq "$root_name")"
            for sub in "$root"*/; do
                [ -d "$sub" ] || continue
                sub_name="${sub%/}"; sub_name="${sub_name##*/}"
                should_skip "$sub_name" && continue
                if tiene_control "$sub_name"; then avisar_control "${sub%/}"; continue; fi
                alias_sub=$(normalize "$sub_name")
                [ -z "$alias_sub" ] && continue
                emit_alias "cd-${aprefix}${alias_root}-${alias_sub}" "$var" "$(esc_dq "$root_name")/$(esc_dq "$sub_name")"
            done
        done
    done
} > "$TMP"

mv "$TMP" "$OUT"
trap - EXIT

echo "✓ Regenerado $OUT ($(grep -c "^alias cd-" "$OUT") aliases)"

# Regenerar también el dashboard web (no bloquea ni falla si node no está instalado).
if command -v node >/dev/null 2>&1; then
    node "$SCRIPT_DIR/generate-dashboard.js" >/dev/null 2>&1 || true
fi
