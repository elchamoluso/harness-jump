#!/usr/bin/env bash
# bootstrap.sh — instala harness-jump con un solo comando, o lo pone al día. Se puede repetir sin miedo.
#
#   Con el repo público:   curl -fsSL https://raw.githubusercontent.com/elchamoluso/harness-jump/main/bootstrap.sh | bash
#   Con el repo privado:   gh api -H 'Accept: application/vnd.github.raw' \
#                              repos/elchamoluso/harness-jump/contents/bootstrap.sh | bash -s -- --gh
#   Desde un clon:         bash bootstrap.sh [opciones]
#   Después, para ponerlo al día:  agentes actualizar   (trae lo nuevo de GitHub y repite esto con tus módulos)
#   Opciones por tubería:  … | bash -s -- --modulos gws-cuentas,graphify-global --si
#
# Opciones:
#   --ensayo           dice lo que haría y no cambia nada
#   --si               escribe las reglas globales de los agentes sin preguntar («agentes sincronizar»)
#   --sin-sincronizar  no las escribe: solo enseña lo que cambiaría
#   --modulos A,B      instala también esos módulos: gws-cuentas, graphify-global, rutas-jump, skillspector y
#                      security-audit (este, solo desde tu terminal: el guardián no deja que lo instale un agente).
#                      Los apunta en ~/.config/agentes/modulos, y al repetirlo se vuelven a instalar, para ponerlos al día
#   --drive RUTA       la raíz de Google Drive, o una carpeta local cuyas subcarpetas son tus proyectos
#   --maquina ID       el nombre de esta máquina (por defecto, el de gws-cuentas o el hostname)
#   --agentes A,B      los agentes que se permiten aquí: claude,agy,codex (por defecto, los tres). Ninguno es
#                      obligatorio: el kit monta solo los que se permiten y están instalados
#   --solo-encargos agy  agy solo trabaja en encargos de Claude, con el plugin agy (necesita claude y agy)
#   --sin-agy P,Q      los proyectos con los que agy no trabaja aquí, por el RGPD (nombres del mapa)
#                      (--agentes, --solo-encargos y --sin-agy van a una maquina.conf nueva: si ya la hay, no se tocan)
#   --brain-template   crea el Cerebro desde templates/brain, sin pisar nada de lo que ya tenga
#   --dir RUTA         dónde va el clon (por defecto, ~/dev/harness-jump)
#   --repo URL         de dónde se clona (por defecto, https://github.com/elchamoluso/harness-jump.git)
#   --rama RAMA        qué rama (por defecto, main)
#   --gh               git usa las credenciales de gh, para un repo privado (respeta GH_CONFIG_DIR)
#   --ayuda            esta ayuda
#
# Qué hace, en orden:
#   1. Mira que estén git y Python 3.9 o más.
#   2. Clona el repo en --dir. Si ya está, lo pone al día con un avance rápido, y solo si está limpio y en la rama
#      pedida: si no, se para sin tocar nada.
#   3. Si no hay ~/.config/agentes/maquina.conf, «agentes init» la crea. Si ya la hay, no la cambia: con --drive o
#      --brain-template, init solo le añade la Drive que le falte y rellena el Cerebro.
#   4. install.sh: «agentes» en ~/.local/bin.
#   5. Los módulos de --modulos y los que ya tiene la máquina (los de ~/.config/agentes/modulos), cada uno con su
#      install.sh (skillspector, siempre antes que security-audit). rutas-jump reinicia su servidor si está en marcha.
#   6. Si falta la ficha de la máquina (Cerebro/maquinas/<id>.md), «agentes maquina --escribir». Si ya la hay, no la
#      toca: las notas a mano y el bloque generado se quedan como están.
#   7. «agentes sincronizar --ensayo» y, si dices que sí (o con --si), «agentes sincronizar».
#   8. Apunta en ~/.config/agentes/instalado el commit que quedó instalado entero («agentes actualizar» sabe así si
#      una actualización se quedó a medias) y pasa «agentes doctor»: lo que falte, con cómo arreglarlo.
#
# Todo va dentro de main(), que se llama en la última línea: con «curl … | bash», bash lee el script entero antes de
# empezar, y nada de lo que lanza puede comerse el resto por la entrada estándar (además, todo va con </dev/null).
set -euo pipefail

REPO_DEFECTO=https://github.com/elchamoluso/harness-jump.git
ORDEN_MODULOS="gws-cuentas graphify-global rutas-jump skillspector security-audit"   # security-audit usa skillspector
TIENDA_EXTENSION="https://chromewebstore.google.com/detail/jgcebcpemnbojnlnakmfjkchjpnhahed"   # la de rutas-jump

paso() { printf '→ %s\n' "$*"; }
nota() { printf '  %s\n' "$*"; }
fallo() {
    printf '✗ %s\n' "$*" >&2
    exit 1
}

ayuda() {
    if [ -f "${BASH_SOURCE[0]-}" ]; then
        sed -n '2,/^set -euo/p' "${BASH_SOURCE[0]}" | sed -e '$d' -e 's/^# \{0,1\}//'
    else   # llegó por una tubería: no hay archivo que leer
        echo "Las opciones están al principio de bootstrap.sh: https://github.com/elchamoluso/harness-jump/blob/main/bootstrap.sh"
    fi
}

sin_credenciales() { printf '%s' "$1" | sed -E 's#(://)[^/@]*@#\1#'; }   # una URL sin el «usuario:token@»

git_() { # git con las credenciales de gh si se pidió --gh (lo mismo que hace «gh repo clone» por dentro)
    if [ "$CON_GH" = si ]; then
        git -c credential.helper= -c 'credential.helper=!gh auth git-credential' "$@"
    else
        git "$@"
    fi
}

agentes_() { python3 -I "$DIR/bin/agentes" "$@" </dev/null; }

hay_terminal() { { : </dev/tty; } 2>/dev/null; }

citar() { # los argumentos, listos para pegarlos en una terminal: lo que lleva espacios u otros signos, entre comillas
    local a salida=""
    for a in "$@"; do
        case $a in "" | *[!A-Za-z0-9_./,:=@%+-]*) a="'$(printf '%s' "$a" | sed "s/'/'\\\\''/g")'" ;; esac
        salida="$salida${salida:+ }$a"
    done
    printf '%s' "$salida"
}

# Los módulos que ya tiene esta máquina ($REGISTRO, uno por línea), separados por comas.
apuntados() {
    [ -f "$REGISTRO" ] || return 0
    sed -e 's/#.*//' -e 's/[[:space:]]//g' "$REGISTRO" | grep -v '^$' | tr '\n' ',' || true
}

apuntar() { # apuntar <módulo>: en $REGISTRO, para volver a instalarlo (ponerlo al día) cada vez que se repita
    grep -qxF -- "$1" "$REGISTRO" 2>/dev/null && return 0
    mkdir -p "$(dirname "$REGISTRO")"
    [ -s "$REGISTRO" ] ||
        printf '# Los módulos de harness-jump de esta máquina: bootstrap.sh y «agentes actualizar» los ponen al día.\n' >"$REGISTRO"
    printf '%s\n' "$1" >>"$REGISTRO"
}

es_pedido() { case " $PEDIDOS " in *" $1 "*) return 0 ;; esac; return 1; }

# Los módulos pedidos, sin repetir, en el orden de ORDEN_MODULOS; los que no conoce, detrás, en el orden dado.
ordenar_modulos() {
    local pedidos=" ${1//,/ } " m salida=""
    for m in $ORDEN_MODULOS; do
        case $pedidos in *" $m "*) salida="$salida $m" ;; esac
    done
    for m in ${1//,/ }; do
        case " $salida " in *" $m "*) ;; *) salida="$salida $m" ;; esac
    done
    printf '%s' "${salida# }"
}

main() {
    ENSAYO=no SINCRONIZAR=preguntar CON_GH=no BRAIN=no
    MODULOS="" DRIVE="" MAQUINA="" RAMA=main REPO=$REPO_DEFECTO DIR=$HOME/dev/harness-jump
    PERMITIDOS="" SOLO_ENCARGOS="" SIN_AGY=""
    while [ $# -gt 0 ]; do
        case $1 in
            --ensayo) ENSAYO=si ;;
            --si) SINCRONIZAR=si ;;
            --sin-sincronizar) SINCRONIZAR=no ;;
            --gh) CON_GH=si ;;
            --brain-template) BRAIN=si ;;
            --modulos | --drive | --maquina | --dir | --repo | --rama | --agentes | --solo-encargos | --sin-agy)
                [ $# -ge 2 ] && [ -n "$2" ] || fallo "$1 necesita un valor"
                case $1 in
                    --modulos) MODULOS=$2 ;;
                    --drive) DRIVE=$2 ;;
                    --maquina) MAQUINA=$2 ;;
                    --dir) DIR=$2 ;;
                    --repo) REPO=$2 ;;
                    --rama) RAMA=$2 ;;
                    --agentes) PERMITIDOS=$2 ;;
                    --solo-encargos) SOLO_ENCARGOS=$2 ;;
                    --sin-agy) SIN_AGY=$2 ;;
                esac
                shift ;;
            --ayuda | --help | -h) ayuda; exit 0 ;;
            *) fallo "no conozco «$1» (--ayuda dice las opciones)" ;;
        esac
        shift
    done
    case $DIR in /*) ;; *) DIR=$PWD/$DIR ;; esac
    case $DRIVE in "~") DRIVE=$HOME ;; "~/"*) DRIVE=$HOME/${DRIVE#"~/"} ;; esac    # «~/…» entre comillas
    case $DRIVE in "" | /*) ;; *) DRIVE=$PWD/$DRIVE ;; esac
    CONF=${AGENTES_MAQUINA_CONF:-$HOME/.config/agentes/maquina.conf}
    REGISTRO=$(dirname "$CONF")/modulos     # los módulos de esta máquina
    INSTALADO=$(dirname "$CONF")/instalado  # el commit que quedó instalado entero
    PEDIDOS=$(ordenar_modulos "$MODULOS")
    MODULOS=$(ordenar_modulos "$MODULOS,$(apuntados)")
    [ "$ENSAYO" = si ] && paso "ensayo: no cambio nada"
    if [ -n "$DRIVE" ] && [ ! -d "$DRIVE" ]; then
        if [ "$BRAIN" = si ]; then nota "--drive: $DRIVE no existe; --brain-template la creará"
        else nota "--drive: $DRIVE no existe"; fi
    fi

    # 1. Lo que hace falta
    command -v git >/dev/null || fallo "falta git"
    command -v python3 >/dev/null || fallo "falta python3 (hace falta la 3.9 o más)"
    python3 -c 'import sys; sys.exit(0 if sys.version_info >= (3, 9) else 1)' </dev/null ||
        fallo "hace falta Python 3.9 o más ($(python3 -V 2>&1))"
    if [ "$CON_GH" = si ]; then command -v gh >/dev/null || fallo "--gh necesita el CLI gh"; fi

    # 2. El clon
    if [ -e "$DIR" ]; then
        [ -d "$DIR" ] || fallo "$DIR existe y no es una carpeta"
        local raiz
        raiz=$(git -C "$DIR" rev-parse --show-toplevel 2>/dev/null </dev/null) || fallo "$DIR existe y no es un clon de git"
        [ "$(cd -P "$raiz" && pwd)" = "$(cd -P "$DIR" && pwd)" ] || fallo "$DIR está dentro de otro repo ($raiz)"
        [ -f "$DIR/bin/agentes" ] && [ -f "$DIR/install.sh" ] || fallo "$DIR no es un clon de harness-jump"
        local rama_actual antes despues
        rama_actual=$(git -C "$DIR" symbolic-ref --short -q HEAD </dev/null || true)
        [ "$rama_actual" = "$RAMA" ] ||
            fallo "$DIR está en «${rama_actual:-un commit suelto}», no en «${RAMA}»: no lo toco (cámbialo tú, o pasa --rama)"
        # --no-optional-locks: status no reescribe el índice (el ensayo no cambia nada, ni dentro de .git)
        [ -z "$(git --no-optional-locks -C "$DIR" status --porcelain --untracked-files=no </dev/null)" ] ||
            fallo "$DIR tiene cambios sin guardar: no lo toco (guárdalos o descártalos, y repite)"
        antes=$(git -C "$DIR" rev-parse HEAD </dev/null)
        if [ "$ENSAYO" = si ]; then
            despues=$(git_ -C "$DIR" ls-remote origin "refs/heads/$RAMA" </dev/null | cut -f1) ||
                fallo "no puedo leer el origin de $DIR"
            [ -n "$despues" ] || fallo "origin no tiene la rama «${RAMA}»"
            if [ "$despues" = "$antes" ]; then
                paso "$DIR ya está al día (${antes:0:7})"
            else
                paso "pondría al día $DIR (${antes:0:7} → ${despues:0:7}), si es un avance rápido"
            fi
        else
            git_ -C "$DIR" fetch --quiet origin "refs/heads/$RAMA" </dev/null || fallo "no puedo traer «${RAMA}» de origin"
            git -C "$DIR" merge --quiet --ff-only FETCH_HEAD </dev/null ||
                fallo "no puedo avanzar $DIR hasta origin/$RAMA (¿se han separado, o estorba un archivo sin seguimiento?): arréglalo a mano y repite"
            despues=$(git -C "$DIR" rev-parse HEAD </dev/null)
            if [ "$despues" = "$antes" ]; then
                paso "$DIR ya estaba al día (${antes:0:7})"
            else
                paso "$DIR, al día: ${antes:0:7} → ${despues:0:7}"
            fi
        fi
    elif [ "$ENSAYO" = si ]; then
        paso "clonaría $(sin_credenciales "$REPO") (rama $RAMA) en $DIR"
    else
        local pista=""
        [ "$CON_GH" = si ] || pista=" (si el repo es privado, repite con --gh)"
        git_ clone --quiet --branch "$RAMA" -- "$REPO" "$DIR" </dev/null ||
            fallo "no puedo clonar $(sin_credenciales "$REPO")$pista"
        paso "clonado $(sin_credenciales "$REPO") (rama $RAMA) en $DIR ($(git -C "$DIR" rev-parse --short HEAD </dev/null))"
    fi

    # Los módulos, comprobados contra el clon antes de instalar nada (sin clon, en el ensayo, se comprueban al clonar).
    # Uno apuntado que ya no existe (se quitó de harness-jump) se salta; uno pedido que no existe para todo.
    local m quedan=""
    if [ -n "$MODULOS" ] && [ -d "$DIR/modules" ]; then
        for m in $MODULOS; do
            if [ -f "$DIR/modules/$m/install.sh" ]; then
                quedan="$quedan $m"
            elif es_pedido "$m"; then
                fallo "no hay módulo «${m}» (hay: $(cd "$DIR/modules" && ls -d */ | tr -d / | tr '\n' ' '))"
            else
                nota "el módulo «${m}», apuntado en $REGISTRO, ya no está en harness-jump: lo salto"
            fi
        done
        MODULOS=${quedan# }
    elif [ -n "$MODULOS" ]; then
        nota "(los módulos se comprueban al clonar)"
    fi

    # 3. maquina.conf
    local init_args=()
    [ -n "$DRIVE" ] && init_args+=(--drive "$DRIVE")
    [ "$BRAIN" = si ] && init_args+=(--brain-template)
    if [ ! -f "$CONF" ]; then
        [ -n "$MAQUINA" ] && init_args+=(--maquina "$MAQUINA")
        [ -n "$PERMITIDOS" ] && init_args+=(--agentes "$PERMITIDOS")
        [ -n "$SOLO_ENCARGOS" ] && init_args+=(--solo-encargos "$SOLO_ENCARGOS")
        [ -n "$SIN_AGY" ] && init_args+=(--sin-agy "$SIN_AGY")
        if [ "$ENSAYO" = si ]; then
            paso "crearía $CONF con «agentes init $(citar "${init_args[@]}")»"
        else
            [ ${#init_args[@]} -eq 0 ] && paso "agentes init" || paso "agentes init $(citar "${init_args[@]}")"
            agentes_ init ${init_args[@]+"${init_args[@]}"} || fallo "agentes init falló"
        fi
    else
        paso "ya hay $CONF: no la cambio"
        [ -z "$MAQUINA" ] || nota "--maquina no se aplica: para cambiarla, «agentes init --force --maquina ${MAQUINA}»"
        [ -z "${PERMITIDOS}${SOLO_ENCARGOS}${SIN_AGY}" ] ||
            nota "--agentes, --solo-encargos y --sin-agy no se aplican: cámbialos en ${CONF} (agentes|, solo_encargos|, sin_agy|) y repite"
        if [ ${#init_args[@]} -gt 0 ]; then
            if [ "$ENSAYO" = si ]; then
                local que=""
                [ -z "$DRIVE" ] || que="solo le añadiría la Drive si le falta"
                [ "$BRAIN" != si ] || que="${que:+$que, y }rellenaría el Cerebro con lo que le falte de la plantilla"
                paso "agentes init $(citar "${init_args[@]}") ($que)"
            else
                paso "agentes init $(citar "${init_args[@]}")"
                agentes_ init "${init_args[@]}" || fallo "agentes init falló"
            fi
        fi
    fi

    # 4. install.sh
    if [ "$ENSAYO" = si ]; then
        paso "enlazaría «agentes» en ~/.local/bin (install.sh)"
    else
        bash "$DIR/install.sh" </dev/null
    fi

    # 5. Los módulos
    for m in $MODULOS; do
        local mod_args=()
        if [ "$m" = rutas-jump ]; then
            mod_args+=(--yes --reiniciar)
            [ -n "$DRIVE" ] && mod_args+=(--base "$DRIVE")
        fi
        if [ "$ENSAYO" = si ]; then
            paso "instalaría el módulo $m (modules/$m/install.sh${mod_args[*]+ ${mod_args[*]}})"
        else
            paso "módulo $m"
            bash "$DIR/modules/$m/install.sh" ${mod_args[@]+"${mod_args[@]}"} </dev/null ||
                fallo "el módulo $m no se pudo instalar (lo de antes ya está hecho; arréglalo y repite)"
            apuntar "$m"
        fi
    done

    if [ ! -f "$DIR/bin/agentes" ] || [ ! -f "$CONF" ]; then
        paso "después, «agentes sincronizar --ensayo» diría qué cambia en las reglas de los agentes, y «agentes doctor» revisaría la instalación"
        return 0
    fi

    # 6. La ficha de esta máquina, solo si falta. Antes de sincronizar, que la lleva a las reglas de los agentes.
    local ficha=""
    ficha=$(agentes_ maquina --ruta 2>/dev/null) || ficha=""   # sin Cerebro (o con un clon viejo, sin --ruta), nada
    if [ -n "$ficha" ] && [ ! -e "$ficha" ]; then
        if [ "$ENSAYO" = si ]; then
            paso "escribiría la ficha de esta máquina: $ficha"
        else
            paso "agentes maquina --escribir (falta la ficha de esta máquina)"
            agentes_ maquina --escribir || nota "no pude escribir la ficha; «agentes doctor» dice cómo hacerlo"
        fi
    fi

    # 7. Las reglas globales de los agentes
    paso "agentes sincronizar --ensayo"
    if ! agentes_ sincronizar --ensayo; then
        nota "«agentes sincronizar» todavía no puede (arriba, el porqué), así que no escribo nada en tus agentes."
        [ -n "$ficha" ] ||
            nota "Si aún no tienes Cerebro, repite con --brain-template (y con --drive <carpeta>, si no usas Google Drive)."
        SINCRONIZAR=no_puede
    fi
    if [ "$ENSAYO" = si ] || [ "$SINCRONIZAR" = no_puede ]; then
        :
    elif [ "$SINCRONIZAR" = no ]; then
        nota "no las escribo (--sin-sincronizar): cuando quieras, «agentes sincronizar»"
    else
        if [ "$SINCRONIZAR" = preguntar ]; then
            if hay_terminal; then
                local respuesta=""
                printf '¿Aplico estos cambios (las reglas y los hooks de tus agentes)? [s/N] ' >/dev/tty
                read -r respuesta </dev/tty || true
                case $respuesta in s | S | si | sí | Si | Sí | SI | SÍ | sim | Sim | SIM | y | Y | yes | Yes | YES) SINCRONIZAR=si ;; esac
            else
                nota "no hay terminal para preguntarte: no los escribo (repite con --si, o «agentes sincronizar»)"
            fi
        fi
        if [ "$SINCRONIZAR" = si ]; then
            paso "agentes sincronizar"
            agentes_ sincronizar || fallo "agentes sincronizar falló"
        elif hay_terminal; then
            nota "no los escribo: cuando quieras, «agentes sincronizar»"
        fi
    fi

    # 8. La marca de que esta versión quedó instalada entera, y la revisión
    if [ "$ENSAYO" != si ]; then
        git -C "$DIR" rev-parse HEAD </dev/null >"$INSTALADO" || nota "no pude apuntar el commit instalado en $INSTALADO"
    fi
    paso "agentes doctor"
    if agentes_ doctor; then
        [ "$ENSAYO" = si ] && paso "fin del ensayo: no he cambiado nada" || paso "listo"
    elif [ "$ENSAYO" = si ]; then
        paso "fin del ensayo: no he cambiado nada (arriba, lo que «agentes doctor» echa en falta hoy)"
    else
        paso "instalado; arriba, lo que «agentes doctor» echa en falta y cómo arreglar cada cosa"
    fi
    case ":$PATH:" in
        *":$HOME/.local/bin:"*) ;;
        *) [ "$ENSAYO" = si ] || nota "~/.local/bin no está en tu PATH: añádelo para llamar a «agentes» por su nombre" ;;
    esac
    if [ "$ENSAYO" != si ] && [ -z "${AGENTES_DESDE_ACTUALIZAR-}" ]; then
        # La extensión de Chrome habla con rutas-jump, y la instala la persona (la tienda pide su clic): dónde está.
        case " $MODULOS " in
            *" rutas-jump "*)
                nota "la extensión de Chrome de rutas-jump la instalas tú, desde la tienda: $TIENDA_EXTENSION" ;;
        esac
        nota "para ponerlo al día más adelante: agentes actualizar"
    fi
}

main "$@"
