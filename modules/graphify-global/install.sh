#!/usr/bin/env bash
# install.sh — instala graphify-global en esta máquina. Se puede repetir sin miedo.
#
#   ./install.sh                instala o actualiza
#   ./install.sh --desinstalar  quita el shim, «grafo», el bloque viejo de ~/.claude/CLAUDE.md, el hook
#                               de ~/.claude/settings.json y la línea de ~/.bashrc (no borra grafos,
#                               ni el venv, ni los hooks de git de cada repo)
#
# Qué hace:
#   1. Instala graphify (PyPI graphifyy, la versión de VERSION) en ~/.venvs/graphify, solo con wheels,
#      con el extra «sql» (gramática tree-sitter de SQL: análisis local, sin LLM).
#   2. Crea ~/.config/graphify-global/proyectos.conf a partir del ejemplo si no existe.
#   3. Enlaza en ~/.local/bin el shim como «graphify» y el comando «grafo».
#   4. Claude Code: el hook SessionStart (grafo hook) en ~/.claude/settings.json. Desde el 2026-10-17
#      no hay hooks PreToolUse (graphify hook-guard): el aviso antes de cada Read, Grep o búsqueda le
#      hacía dar pasos de más al modelo. Las reglas de graphify viven en las reglas comunes del Cerebro
#      (núcleo de harness-jump), así que el bloque viejo de ~/.claude/CLAUDE.md se quita. La skill
#      /graphify NO se instala: se activa sola con cualquier pregunta sobre el proyecto, escribiría
#      graphify-out/ dentro de Drive y extrae los documentos con LLM.
#   5. ~/.bashrc: GRAPHIFY_MAX_WORKERS=2, para que los hooks de git no lancen un proceso por núcleo.
set -euo pipefail

kit=$(cd "$(dirname "$(readlink -f "$0")")" && pwd)
BIN=$HOME/.local/bin
VENV=${GRAFOS_VENV:-$HOME/.venvs/graphify}
CONF_DIR=$HOME/.config/graphify-global
CONF=$CONF_DIR/proyectos.conf
SETTINGS=$HOME/.claude/settings.json
CLAUDE_MD=$HOME/.claude/CLAUDE.md
BASHRC=$HOME/.bashrc
MARCA_BASHRC='# graphify-global:'
VERSION=$(cat "$kit/VERSION")
# Solo extras de análisis local. Los de documentos (pdf, office, video…) alimentan al LLM.
EXTRAS=sql

paso() { printf '→ %s\n' "$*"; }
aviso() { printf '⚠ %s\n' "$*" >&2; }
fallo() {
    printf '✗ %s\n' "$*" >&2
    exit 1
}

enlazar() { # enlazar <destino> <enlace> — nunca pisa un fichero real
    local destino=$1 enlace=$2
    if [ -L "$enlace" ] || [ ! -e "$enlace" ]; then
        ln -sfn "$destino" "$enlace"
    else
        fallo "$enlace existe y no es un symlink; no lo piso (muévelo y repite)"
    fi
}

hooks_settings() { # hooks_settings <poner|quitar>
    mkdir -p "$(dirname "$SETTINGS")"
    # «~» y no la ruta absoluta: el hook se ejecuta en una shell, y así un HOME con espacios no
    # rompe el comando. La copia .bak-graphify-global es la de antes de la primera instalación.
    python3 -I - "$SETTINGS" "$1" <<'PY'
import json, os, shutil, sys
ruta, accion = sys.argv[1:]
# Si settings.json es un symlink (dotfiles), se edita el fichero real y el enlace se conserva.
ruta = os.path.realpath(ruta)
datos = {}
if os.path.exists(ruta):
    with open(ruta, encoding="utf-8") as f:
        datos = json.load(f)
    respaldo = ruta + ".bak-graphify-global"
    if not os.path.exists(respaldo):
        shutil.copy2(ruta, respaldo)
hooks = datos.setdefault("hooks", {})
PROPIOS = ("graphify hook-guard", "grafo hook")

def sin_propios(evento):
    grupos = []
    for grupo in hooks.get(evento, []):
        resto = [h for h in grupo.get("hooks", []) if not any(p in h.get("command", "") for p in PROPIOS)]
        if resto:
            g = dict(grupo)
            g["hooks"] = resto
            grupos.append(g)
    return grupos

pre, ses = sin_propios("PreToolUse"), sin_propios("SessionStart")
if accion == "poner":
    # Solo SessionStart (sin matcher: inicio, reanudación, /clear y compactación). Los PreToolUse
    # (graphify hook-guard) se quitan siempre, también los que pusieron versiones anteriores.
    ses.append({"hooks": [{"type": "command", "command": "~/.local/bin/grafo hook", "timeout": 10}]})
for evento, grupos in (("PreToolUse", pre), ("SessionStart", ses)):
    if grupos:
        hooks[evento] = grupos
    else:
        hooks.pop(evento, None)
if not hooks:
    datos.pop("hooks", None)
tmp = ruta + ".tmp"
with open(tmp, "w", encoding="utf-8") as f:
    json.dump(datos, f, indent=2, ensure_ascii=False)
    f.write("\n")
if os.path.exists(ruta):
    shutil.copymode(ruta, tmp)
os.replace(tmp, ruta)
PY
}

bloque_claude_md() { # bloque_claude_md <poner|quitar> — entre marcas; lo demás del fichero no se toca
    mkdir -p "$(dirname "$CLAUDE_MD")"
    python3 -I - "$CLAUDE_MD" "$1" "$kit/config/claude-md.md" "${kit/#$HOME/\~}/install.sh" <<'PY'
import os, shutil, sys
ruta, accion, plantilla, instalador = sys.argv[1:]
ruta = os.path.realpath(ruta)
INI = "<!-- graphify-global:inicio"
FIN = "<!-- graphify-global:fin -->"
texto = ""
if os.path.exists(ruta):
    with open(ruta, encoding="utf-8") as f:
        texto = f.read()
    respaldo = ruta + ".bak-graphify-global"
    if INI not in texto and not os.path.exists(respaldo):
        shutil.copy2(ruta, respaldo)
i = texto.find(INI)
if i >= 0:
    j = texto.find(FIN, i)
    if j < 0:
        sys.exit(f"{ruta}: hay una marca de inicio de graphify-global sin la de fin; arréglalo a mano")
    antes, despues = texto[:i].rstrip("\n"), texto[j + len(FIN):].lstrip("\n")
    texto = antes + ("\n\n" if antes and despues else "") + despues
if accion == "poner":
    with open(plantilla, encoding="utf-8") as f:
        bloque = f.read().strip("\n")
    bloque = f"{INI} (lo gestiona {instalador}; no edites entre las marcas) -->\n{bloque}\n{FIN}\n"
    texto = (texto.rstrip("\n") + "\n\n" if texto.strip() else "") + bloque
if texto.strip():
    texto = texto.rstrip("\n") + "\n"
    tmp = ruta + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(texto)
    if os.path.exists(ruta):
        shutil.copymode(ruta, tmp)
    os.replace(tmp, ruta)
elif os.path.exists(ruta):
    os.remove(ruta)
PY
}

linea_bashrc() { # linea_bashrc <poner|quitar>
    local tmp
    if [ "$1" = poner ]; then
        [ -f "$BASHRC" ] && grep -qF "$MARCA_BASHRC" "$BASHRC" && return 0
        if [ -f "$BASHRC" ] && [ ! -e "$BASHRC.graphify-global.bak" ]; then
            cp -p "$BASHRC" "$BASHRC.graphify-global.bak"
        fi
        printf '\n%s\n' "export GRAPHIFY_MAX_WORKERS=2  $MARCA_BASHRC hooks de git de graphify con 2 procesos como mucho" >>"$BASHRC"
    else
        [ -f "$BASHRC" ] && grep -qF "$MARCA_BASHRC" "$BASHRC" || return 0
        tmp=$(mktemp)
        grep -vF "$MARCA_BASHRC" "$BASHRC" >"$tmp" || true
        cat "$tmp" >"$BASHRC"
        rm -f "$tmp"
    fi
}

instalar_graphify() {
    local v=""
    if [ ! -x "$VENV/bin/python" ]; then
        python3 -m venv "$VENV" || fallo "no pude crear el venv $VENV (¿falta python3-venv?)"
    fi
    [ -x "$VENV/bin/graphify" ] && v=$("$VENV/bin/graphify" --version 2>/dev/null | tail -1) || true
    v=${v##* }
    if [ "$v" != "$VERSION" ] || ! "$VENV/bin/python" -c 'import tree_sitter_sql' 2>/dev/null; then
        paso "instalando graphifyy[$EXTRAS]==$VERSION en $VENV (solo wheels)…"
        "$VENV/bin/python" -m pip install --quiet --disable-pip-version-check --only-binary=:all: "graphifyy[$EXTRAS]==$VERSION" ||
            fallo "pip no pudo instalar graphifyy[$EXTRAS]==$VERSION con wheels (¿falta alguno para $(uname -m)?)"
    fi
    paso "graphify $VERSION (+$EXTRAS) en $VENV"
}

desinstalar() {
    local h
    for h in graphify grafo; do
        if [ -L "$BIN/$h" ] && [[ $(readlink -f "$BIN/$h") == "$kit"/* ]]; then
            rm -f "$BIN/$h"
            paso "quitado $BIN/$h"
        fi
    done
    if [ -f "$SETTINGS" ]; then
        hooks_settings quitar
        paso "quitados los hooks de $SETTINGS"
    fi
    bloque_claude_md quitar
    paso "quitado el bloque de $CLAUDE_MD"
    linea_bashrc quitar
    paso "quitada la línea de $BASHRC"
    cat <<EOF
Hecho. Sigue en su sitio (bórralo a mano si quieres):
  - los grafos: ~/.local/share/graphify-global, ~/.graphify y <repo>/graphify-out
  - los hooks de git de cada repo: «$VENV/bin/graphify hook uninstall» dentro de cada uno
  - el venv $VENV y la configuración $CONF
EOF
}

[ "${1:-}" = --desinstalar ] && {
    desinstalar
    exit 0
}

# 0. Requisitos
for c in python3 realpath setsid flock git nice grep find stat; do
    command -v "$c" >/dev/null 2>&1 || fallo "falta «$c»"
done

# 1. graphify
instalar_graphify

# 2. Configuración de esta máquina
mkdir -p "$CONF_DIR" && chmod 700 "$CONF_DIR"
for d in "$HOME/.local/share/graphify-global" "$HOME/.cache/graphify-global"; do
    mkdir -p "$d"
    chmod 700 "$d"
done
if [ ! -f "$CONF" ]; then
    install -m 600 "$kit/config/proyectos.example.conf" "$CONF"
    echo "He creado $CONF a partir del ejemplo."
    echo "Edítalo con tus proyectos (o usa «$kit/bin/grafo añadir <ruta>») y vuelve a ejecutar ./install.sh"
    exit 0
fi
chmod 600 "$CONF"
export GRAFOS_CONF=$CONF
# shellcheck source=lib/grafos.sh
. "$kit/lib/grafos.sh"
grafos_cargar || fallo "la configuración $CONF tiene errores"
paso "configuración: ${#PROY_SLUGS[@]} proyectos"

# 3. Shim y comando
mkdir -p "$BIN"
enlazar "$kit/bin/graphify-shim" "$BIN/graphify"
enlazar "$kit/bin/grafo" "$BIN/grafo"
paso "shim en $BIN/graphify y comando $BIN/grafo"
case ":$PATH:" in
    *":$BIN:"*) ;;
    *) aviso "$BIN no está en el PATH de esta shell: añádelo delante (export PATH=\"\$HOME/.local/bin:\$PATH\")" ;;
esac
r=$(command -v graphify || true)
[ "$r" = "$BIN/graphify" ] || aviso "«graphify» resuelve a «$r» en esta shell, no al shim: pon $BIN delante en el PATH"

# 4. Claude Code
if [ -e "$HOME/.claude/skills/graphify" ]; then
    aviso "hay una skill /graphify en ~/.claude/skills/graphify: bórrala (se activa sola, usa LLM y escribiría en Drive)"
fi
bloque_claude_md quitar
paso "sin bloque en $CLAUDE_MD: las reglas de graphify están en las del Cerebro (harness-jump)"
hooks_settings poner
paso "hook SessionStart (grafo hook) en $SETTINGS, sin avisos PreToolUse"

# 5. Hooks de git con pocos procesos
linea_bashrc poner
paso "GRAPHIFY_MAX_WORKERS=2 en $BASHRC"

echo
"$kit/bin/grafo" doctor || true
cat <<EOF

Siguientes pasos:
  grafo lista               estado de cada proyecto
  grafo construir todos     construye los grafos (sin LLM); los repos, además, con hooks de git
EOF
