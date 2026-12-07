# shellcheck shell=bash
# lib/grafos.sh — registro y resolución de proyectos de graphify-global.
#
# Lo sourcean bin/graphify-shim y bin/grafo. No escribe nada en stdout: los avisos van a
# stderr y los resultados se dejan en variables globales (GG_*). El shim pasa por aquí en
# cada llamada de herramienta de Claude Code (hooks PreToolUse), así que nada de subshells
# al leer la configuración.
#
# Formato de la configuración (una directiva por línea, campos separados por «|»):
#   proyecto|<slug>|<ruta>|<repo|drive>   → carpeta (y todo lo que cuelga) → proyecto
#   avisos|<slug>|<completo|busqueda|ninguno>
#                                           → qué avisa el hook antes de cada herramienta
#                                             (por defecto: repo=completo, drive=busqueda)
#   excluir|<slug>|<patrón>               → patrón extra (sintaxis .gitignore) para ese proyecto
#   refresco|<horas>                       → antigüedad a partir de la cual el hook de sesión
#                                             actualiza el grafo en segundo plano (defecto 24; 0 = nunca)
#
# Tipos:
#   repo   → repo git. El grafo vive en <repo>/graphify-out (excluido en .git/info/exclude) y los
#            hooks de git de graphify lo reconstruyen en cada commit.
#   drive  → cualquier otra carpeta (las de Google Drive, sobre todo). El grafo vive FUERA, en
#            $GRAFOS_DATOS/<slug>/graphify-out; dentro de la carpeta no se escribe nada.

GRAFOS_CONF="${GRAFOS_CONF:-$HOME/.config/graphify-global/proyectos.conf}"
GRAFOS_DATOS="${GRAFOS_DATOS:-$HOME/.local/share/graphify-global}"
GRAFOS_CACHE="${GRAFOS_CACHE:-$HOME/.cache/graphify-global}"
GRAFOS_VENV="${GRAFOS_VENV:-$HOME/.venvs/graphify}"
GRAFOS_GRAPHIFY_BIN="${GRAFOS_GRAPHIFY_BIN:-$GRAFOS_VENV/bin/graphify}"
GRAFOS_PYTHON="${GRAFOS_PYTHON:-$GRAFOS_VENV/bin/python}"
GRAFOS_DRIVE="${GRAFOS_DRIVE:-/mnt/shared/GoogleDrive}"

# Exclusiones de las carpetas «drive» (se suman a las «excluir|» del proyecto). Sin LLM, los
# medios, los binarios y los documentos de ofimática no aportan nodos: fuera, y así graphify
# ni los recorre. Los JSON de la segunda parte son volcados de herramientas que solo meten ruido.
GRAFOS_EXCLUIR_DRIVE=(
    '*.mp3' '*.mp4' '*.m4a' '*.mov' '*.wav' '*.aif' '*.aiff' '*.ogg' '*.webm'
    '*.swf' '*.cxt' '*.zip' '*.rar' '*.7z'
    '*.pdf' '*.png' '*.jpg' '*.jpeg' '*.gif' '*.webp' '*.svg' '*.ico' '*.heic' '*.psd' '*.ai' '*.fig'
    '*.ttf' '*.otf' '*.woff' '*.woff2'
    '*.docx' '*.xlsx' '*.pptx' '*.doc' '*.xls' '*.ppt'
    '*.gdoc' '*.gsheet' '*.gslides' '*.gform' '*.gdraw' '*.gsite'
    'notebooklm.json' 'lh-*.json' 'downloaded_chunk_*.json' 'zona-*.json'
    'settings.local.json' 'package-lock.json'
)

PROY_SLUGS=()
declare -A PROY_RUTA=() PROY_TIPO=() PROY_AVISOS=() PROY_EXCLUIR=()
GRAFOS_REFRESCO_H=24
GG_SLUG=""
GG_RAIZ=""

_gg_err() { printf 'graphify-global: %s\n' "$*" >&2; }

_gg_recortar() { # _gg_recortar <var> <texto> — quita espacios al principio y al final (sin subshell)
    local s=$2
    s=${s#"${s%%[![:space:]]*}"}
    s=${s%"${s##*[![:space:]]}"}
    printf -v "$1" '%s' "$s"
}

_gg_expandir() { # _gg_expandir <var> <ruta> — ~ y $HOME al principio
    local p=$2
    case $p in
        "~") p=$HOME ;;
        "~/"*) p=$HOME/${p#"~/"} ;;
        '$HOME' | '${HOME}') p=$HOME ;;
        '$HOME/'*) p=$HOME/${p#'$HOME/'} ;;
        '${HOME}/'*) p=$HOME/${p#'${HOME}/'} ;;
    esac
    printf -v "$1" '%s' "$p"
}

proyecto_existe() { [ -n "${PROY_TIPO[$1]+x}" ]; }

grafos_cargar() {
    PROY_SLUGS=()
    PROY_RUTA=() PROY_TIPO=() PROY_AVISOS=() PROY_EXCLUIR=()
    GRAFOS_REFRESCO_H=24
    if [ ! -r "$GRAFOS_CONF" ]; then
        _gg_err "no encuentro la configuración $GRAFOS_CONF (parte de config/proyectos.example.conf)"
        return 2
    fi
    local linea tipo a b c resto n=0 previo s
    local -a pendientes=()
    while IFS= read -r linea || [ -n "$linea" ]; do
        n=$((n + 1))
        linea=${linea%$'\r'}
        _gg_recortar linea "$linea"
        case $linea in '' | '#'*) continue ;; esac
        IFS='|' read -r tipo a b c resto <<<"$linea"
        _gg_recortar tipo "$tipo"
        _gg_recortar a "${a-}"
        _gg_recortar b "${b-}"
        _gg_recortar c "${c-}"
        case $tipo in
            proyecto)
                if ! [[ $a =~ ^[a-z0-9][a-z0-9-]*$ ]]; then
                    _gg_err "$GRAFOS_CONF:$n: slug no válido «$a» (minúsculas, cifras y guiones)"
                    return 2
                fi
                if proyecto_existe "$a"; then
                    _gg_err "$GRAFOS_CONF:$n: proyecto «$a» repetido"
                    return 2
                fi
                _gg_expandir b "$b"
                if [ "${b:0:1}" != / ]; then
                    _gg_err "$GRAFOS_CONF:$n: la ruta de «$a» tiene que ser absoluta (o empezar por ~ o \$HOME)"
                    return 2
                fi
                case $c in repo | drive) ;; *)
                    _gg_err "$GRAFOS_CONF:$n: tipo «$c» no válido para «$a» (repo o drive)"
                    return 2 ;;
                esac
                for previo in "${PROY_SLUGS[@]}"; do
                    if [ "${PROY_RUTA[$previo]%/}" = "${b%/}" ]; then
                        _gg_err "$GRAFOS_CONF:$n: la ruta de «$a» ya es la de «$previo»"
                        return 2
                    fi
                done
                PROY_SLUGS+=("$a")
                PROY_RUTA[$a]=$b
                PROY_TIPO[$a]=$c
                ;;
            avisos)
                case $b in completo | busqueda | ninguno) ;; *)
                    _gg_err "$GRAFOS_CONF:$n: avisos «$b» no válido (completo, busqueda o ninguno)"
                    return 2 ;;
                esac
                PROY_AVISOS[$a]=$b
                pendientes+=("$n:$a")
                ;;
            excluir)
                if [ -z "$b" ]; then
                    _gg_err "$GRAFOS_CONF:$n: «excluir|$a|» sin patrón"
                    return 2
                fi
                PROY_EXCLUIR[$a]+="$b"$'\n'
                pendientes+=("$n:$a")
                ;;
            refresco)
                if ! [[ $a =~ ^[0-9]+$ ]]; then
                    _gg_err "$GRAFOS_CONF:$n: refresco «$a» no es un número de horas"
                    return 2
                fi
                GRAFOS_REFRESCO_H=$a
                ;;
            *)
                _gg_err "$GRAFOS_CONF:$n: directiva desconocida «$tipo»"
                return 2
                ;;
        esac
    done <"$GRAFOS_CONF"
    for s in "${pendientes[@]}"; do
        if ! proyecto_existe "${s#*:}"; then
            _gg_err "$GRAFOS_CONF:${s%%:*}: «${s#*:}» no es un proyecto configurado"
            return 2
        fi
    done
    return 0
}

# grafos_resolver [ruta] → GG_SLUG y GG_RAIZ (canónica) del proyecto que contiene la ruta
# (la carpeta actual si no se da). Gana el prefijo registrado más largo. 1 si ninguno.
grafos_resolver() {
    local ruta=${1-}
    GG_SLUG="" GG_RAIZ=""
    [ ${#PROY_SLUGS[@]} -gt 0 ] || return 1
    if [ -z "$ruta" ]; then
        ruta=$(pwd -P 2>/dev/null) || return 1
    else
        ruta=$(realpath -m -- "$ruta" 2>/dev/null) || return 1
    fi
    [ -n "$ruta" ] || return 1
    local -a rutas=() canon=()
    local s
    for s in "${PROY_SLUGS[@]}"; do rutas+=("${PROY_RUTA[$s]}"); done
    mapfile -d '' -t canon < <(realpath -m -z -- "${rutas[@]}" 2>/dev/null)
    [ ${#canon[@]} -eq ${#rutas[@]} ] || return 1
    local i p mejor=-1 largo=-1
    for i in "${!canon[@]}"; do
        p=${canon[$i]%/}
        if [ "$ruta" = "$p" ] || [ -z "$p" ] || [[ $ruta == "$p"/* ]]; then
            if [ ${#p} -gt $largo ]; then
                mejor=$i
                largo=${#p}
            fi
        fi
    done
    [ $mejor -ge 0 ] || return 1
    GG_SLUG=${PROY_SLUGS[$mejor]}
    GG_RAIZ=${canon[$mejor]%/}
    [ -n "$GG_RAIZ" ] || GG_RAIZ=/
    return 0
}

# grafos_sesion_dir → GG_SESION: la carpeta donde se abrió la sesión del agente (Claude Code, Codex o agy) que
# hace la llamada, la del proceso «claude», «codex» o «agy» más cercano, que no cambia aunque su shell haga cd.
# Como cuentas_sesion_dir de gws-cuentas. 1 si no hay agente en la cadena (o no hay /proc, como en la Mac).
grafos_sesion_dir() {
    local proc=${GRAFOS_PROC:-/proc} p=$PPID siguiente nombre linea n=0
    GG_SESION=""
    while [ "${p:-0}" -gt 1 ] && [ $n -lt 64 ]; do
        [ -r "$proc/$p/comm" ] && [ -r "$proc/$p/status" ] || return 1
        IFS= read -r nombre <"$proc/$p/comm"
        case $nombre in
            claude | codex | agy)
                GG_SESION=$(readlink -- "$proc/$p/cwd" 2>/dev/null) && [ -d "$GG_SESION" ] && return 0
                GG_SESION=""
                return 1
                ;;
        esac
        siguiente=
        while IFS= read -r linea; do
            case $linea in PPid:*) siguiente=${linea#PPid:}; break ;; esac
        done <"$proc/$p/status"
        p=${siguiente//[[:space:]]/}
        n=$((n + 1))
    done
    return 1
}

# grafos_salida <var> <slug> <raíz canónica> — carpeta graphify-out absoluta del proyecto
grafos_salida() {
    if [ "${PROY_TIPO[$2]}" = repo ]; then
        printf -v "$1" '%s/graphify-out' "${3%/}"
    else
        printf -v "$1" '%s/%s/graphify-out' "$GRAFOS_DATOS" "$2"
    fi
}

# grafos_avisos <var> <slug> — completo | busqueda | ninguno
grafos_avisos() {
    local v=${PROY_AVISOS[$2]-}
    if [ -z "$v" ]; then
        if [ "${PROY_TIPO[$2]}" = repo ]; then v=completo; else v=busqueda; fi
    fi
    printf -v "$1" '%s' "$v"
}

# grafos_exclusiones <slug> → GG_EXCLUIR (array): las de su tipo más las del proyecto
grafos_exclusiones() {
    GG_EXCLUIR=()
    [ "${PROY_TIPO[$1]}" = drive ] && GG_EXCLUIR=("${GRAFOS_EXCLUIR_DRIVE[@]}")
    local p
    while IFS= read -r p; do
        [ -n "$p" ] && GG_EXCLUIR+=("$p")
    done <<<"${PROY_EXCLUIR[$1]-}"
    return 0
}

# Sin LLM: graphify no encuentra ni claves ni el binario «claude», así que todo camino que
# necesite un modelo falla en vez de gastar el plan de Claude. «cluster-only» y «label» caen
# solos en claude-cli si lo ven en el PATH (llm.generate_community_labels).
grafos_entorno_seguro() {
    local -a partes=()
    local d nuevo=""
    IFS=: read -r -a partes <<<"$PATH"
    for d in "${partes[@]}"; do
        [ -n "$d" ] || continue
        [ -x "$d/claude" ] && continue
        nuevo+="${nuevo:+:}$d"
    done
    PATH=$nuevo
    unset ANTHROPIC_API_KEY ANTHROPIC_AUTH_TOKEN ANTHROPIC_BASE_URL ANTHROPIC_MODEL \
        GEMINI_API_KEY GOOGLE_API_KEY OPENAI_API_KEY OPENAI_BASE_URL OPENAI_MODEL \
        DEEPSEEK_API_KEY MOONSHOT_API_KEY AZURE_OPENAI_API_KEY AZURE_OPENAI_ENDPOINT \
        OLLAMA_BASE_URL AWS_ACCESS_KEY_ID AWS_SECRET_ACCESS_KEY AWS_SESSION_TOKEN AWS_PROFILE \
        GRAPHIFY_TRIAGE_BACKEND GRAPHIFY_TRIAGE_MODEL GRAPHIFY_CLAUDE_CLI_MODEL
    export PATH AWS_CONFIG_FILE=/dev/null AWS_SHARED_CREDENTIALS_FILE=/dev/null
    export GRAPHIFY_NO_TIPS=1 GRAPHIFY_NO_AUTO_REFRESH=1
    export GRAPHIFY_MAX_WORKERS="${GRAPHIFY_MAX_WORKERS:-2}"
}
