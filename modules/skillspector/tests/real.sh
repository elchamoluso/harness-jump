#!/usr/bin/env bash
# tests/real.sh — el guardián entero con el SkillSpector de verdad, en un HOME temporal: escanear e instalar las dos
# skills de prueba. Busca el escáner en SKILLSPECTOR_REAL o donde lo deja install.sh en el HOME de verdad; si no
# está, se omite (sale 0 y lo dice).
# shellcheck source=comun.sh
. "$(dirname "$(readlink -f "$0")")/comun.sh"
echo "el guardián con SkillSpector de verdad"
real=${SKILLSPECTOR_REAL:-$HOME_REAL/.local/share/agentes/bin/skillspector}
if [ ! -x "$real" ]; then
    echo "  — omitido: no hay SkillSpector (bash modules/skillspector/install.sh, o SKILLSPECTOR_REAL=<ruta>)"
    exit 0
fi
mkdir -p "$HOME/.local/share/agentes/bin" "$HOME/.claude/skills"
ln -s "$real" "$HOME/.local/share/agentes/bin/skillspector"
agentes() { PATH=/usr/bin:/bin python3 -I "$repo/bin/agentes" "$@"; }
fx=$modulo/tests/fixtures

salida=$(agentes skill escanear "$fx/limpia" 2>&1); rc=$?
esperar "la limpia: escanear sale 0" 0 "$rc"
contiene "y es segura" "prueba-limpia: segura" "$salida"

salida=$(agentes skill escanear "$fx/maliciosa" 2>&1); rc=$?
esperar "la maliciosa: escanear sale 3" 3 "$rc"
contiene "y no se instala" "NO INSTALAR" "$salida"
contiene "con el robo de variables" "E2" "$salida"

salida=$(CLAUDECODE=1 PATH=/usr/bin:/bin python3 -I "$repo/bin/agentes" skill instalar "$fx/limpia" 2>&1); rc=$?
esperar "un agente no instala, ni la limpia" 2 "$rc"
contiene "y le dice que lo lance el usuario" "Que lo lance él: agentes skill instalar" "$salida"
esperar "ni la deja" 0 "$([ -e "$HOME/.claude/skills/prueba-limpia" ] && echo 1 || echo 0)"

# ¿Los lanza un agente? Entonces el guardián no le deja instalar ni quitar (eso solo lo hace el usuario): lo que
# instala corre en la CI o en tu terminal.
agente=$(PATH=/usr/bin:/bin python3 -I -c 'import sys; sys.path.insert(0, sys.argv[1]); from agentes import guardian
e, n = guardian.agente_en_la_cadena(); print(n if e == 0 else "")' "$repo/lib" 2>/dev/null)
if [ -n "$agente" ]; then
    echo "  — lo que instala se salta: estos tests los lanza un agente ($agente). Corre en la CI o en tu terminal."
    resumen
    exit
fi

salida=$(agentes skill instalar "$fx/limpia" 2>&1); rc=$?
esperar "instalar la limpia" 0 "$rc"
esperar "queda en ~/.claude/skills" 1 "$([ -f "$HOME/.claude/skills/prueba-limpia/SKILL.md" ] && echo 1)"

salida=$(agentes skill instalar "$fx/maliciosa" 2>&1); rc=$?
esperar "instalar la maliciosa sale 3" 3 "$rc"
esperar "y no la instala" 0 "$([ -e "$HOME/.claude/skills/prueba-maliciosa" ] && echo 1 || echo 0)"
contiene "dice que solo el usuario la puede forzar" "--forzar" "$salida"

salida=$(agentes skill instalar "$fx/maliciosa" --forzar </dev/null 2>&1); rc=$?
esperar "--forzar sin una persona delante no vale" 2 "$rc"
esperar "y sigue sin instalarla" 0 "$([ -e "$HOME/.claude/skills/prueba-maliciosa" ] && echo 1 || echo 0)"

registro=$HOME/.local/share/agentes/guardian/registro.json
contiene "el registro apunta de dónde vino" "$fx/limpia" "$(cat "$registro")"
esperar "el registro solo lo lee el usuario" 600 "$(stat -c %a "$registro" 2>/dev/null || stat -f %Lp "$registro")"
resumen
