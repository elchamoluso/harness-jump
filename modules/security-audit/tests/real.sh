#!/usr/bin/env bash
# tests/real.sh — install.sh con el guardián y el SkillSpector de verdad, en un HOME temporal: baja de GitHub el commit
# fijado, lo escanea y lo instala solo cuando esa versión está aceptada. Busca el escáner en SKILLSPECTOR_REAL o donde
# lo deja modules/skillspector/install.sh en el HOME de verdad; si no está, se omite (sale 0 y lo dice). Necesita red,
# git y Node 18 o más.
# shellcheck source=comun.sh
. "$(dirname "$(readlink -f "$0")")/comun.sh"
echo "security-audit con el guardián y SkillSpector de verdad"
real=${SKILLSPECTOR_REAL:-$HOME_REAL/.local/share/agentes/bin/skillspector}
if [ ! -x "$real" ]; then
    echo "  — omitido: no hay SkillSpector (bash modules/skillspector/install.sh, o SKILLSPECTOR_REAL=<ruta>)"
    exit 0
fi
mkdir -p "$HOME/.local/share/agentes/bin"
ln -s "$real" "$HOME/.local/share/agentes/bin/skillspector"
FIJADO=$(cat "$modulo/COMMIT")
skill=$HOME/.claude/skills/security-audit
registro=$HOME/.local/share/agentes/guardian/registro.json
instalar() { bash "$modulo/install.sh" "$@" 2>&1; }
dato() { python3 -I -c "import json, sys; r = json.load(open(sys.argv[1])); print($1)" "$registro" 2>&1; }

salida=$(CLAUDECODE=1 bash "$modulo/install.sh" 2>&1); rc=$?
esperar "un agente no la instala" 1 "$rc"
contiene "el guardián le dice que la instala el usuario" "solo lo hace el usuario" "$salida"
contiene "y install.sh, que mire arriba" "el guardián no la instaló" "$salida"
esperar "no deja nada" 0 "$([ -e "$skill" ] && echo 1 || echo 0)"

# ¿Los lanza un agente? Entonces el guardián no le deja instalar ni quitar (eso solo lo hace el usuario): lo que
# instala corre en la CI o en tu terminal.
agente=$(PATH=/usr/bin:/bin python3 -I -c 'import sys; sys.path.insert(0, sys.argv[1]); from agentes import guardian
e, n = guardian.agente_en_la_cadena(); print(n if e == 0 else "")' "$repo/lib" 2>/dev/null)
if [ -n "$agente" ]; then
    echo "  — lo que instala se salta: estos tests los lanza un agente ($agente). Corre en la CI o en tu terminal."
    resumen
    exit
fi

salida=$(instalar); rc=$?
esperar "el commit fijado no pasa SkillSpector: para" 1 "$rc"
contiene "y dice cómo forzarlo" "install.sh --forzar" "$salida"
contiene "con el informe del guardián" "informe:" "$salida"
esperar "no la instala" 0 "$([ -e "$skill" ] && echo 1 || echo 0)"
esperar "un escaneo en el registro, que no pasa" "no-instalar" "$(dato '" ".join(e["veredicto"] for e in r["escaneos"].values())')"

# Lo que harían --forzar o «agentes skill aceptar» en tu terminal: aceptar esa huella.
python3 -I - "$registro" <<'PY'
import json, sys
r = json.load(open(sys.argv[1]))
(h,) = r["escaneos"]
r["aceptadas"][h] = {"nombre": "security-audit", "fecha": "2026-12-12T00:00:00", "veredicto": "no-instalar"}
json.dump(r, open(sys.argv[1], "w"))
PY
salida=$(instalar); rc=$?
esperar "aceptada esa versión, se instala sin preguntar" 0 "$rc"
contiene "y lo dice" "ya la aceptaste" "$salida"
esperar "en ~/.claude/skills/security-audit" 1 "$([ -f "$skill/SKILL.md" ] && echo 1)"
esperar "sin enlaces dentro (cp -rL)" "" "$(find "$skill" -type l)"
esperar "el registro apunta el commit" "$FIJADO" "$(dato 'r["instaladas"]["security-audit"]["commit"]')"
esperar "y que la forzaste tú" "True" "$(dato 'r["instaladas"]["security-audit"]["forzada"]')"
node "$skill/advise.cjs" --help >/dev/null 2>&1
esperar "sus scripts corren desde la copia" 0 "$?"

salida=$(instalar --desinstalar); rc=$?
esperar "--desinstalar" 0 "$rc"
esperar "la quita" 0 "$([ -e "$skill" ] && echo 1 || echo 0)"
esperar "y del registro" "False" "$(dato '"security-audit" in r["instaladas"]')"
esperar "sin restos en ~/.claude/skills" "" "$(ls -A "$HOME/.claude/skills")"
esperar "la cuarentena se limpia" "" "$(ls -A "$HOME/.cache/agentes/cuarentena")"
resumen
