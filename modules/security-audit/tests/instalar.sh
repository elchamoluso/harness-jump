#!/usr/bin/env bash
# tests/instalar.sh — install.sh con un agentes, un git y un node falsos: qué pide al guardián, cuándo para y cuándo
# apunta un commit nuevo en COMMIT.
# shellcheck source=comun.sh
. "$(dirname "$(readlink -f "$0")")/comun.sh"
echo "install.sh de security-audit"
FIJADO=$(cat "$COPIA/COMMIT")
NUEVO=0123456789abcdef0123456789abcdef01234567
ORDEN="agentes skill instalar https://github.com/cloudflare/security-audit-skill --ruta skills/security-audit"
instalar() { PATH=$1 bash "$COPIA/install.sh" "${@:2}" 2>&1; }
llamadas() { cat "$REGISTRO"; : >"$REGISTRO"; }

esperar "el commit fijado tiene 40 caracteres hexadecimales" 1 "$([[ $FIJADO =~ ^[0-9a-f]{40}$ ]] && echo 1)"

salida=$(instalar "$PATH_MINIMO"); rc=$?
esperar "sin git, para" 1 "$rc"
contiene "y lo dice" "falta git" "$salida"
esperar "sin llamar al guardián" "" "$(llamadas)"

mkdir -p "$T/solo-git" && ln -s "$T/falsos/git" "$T/solo-git/git"
salida=$(instalar "$T/solo-git:$PATH_MINIMO"); rc=$?
esperar "sin node, para" 1 "$rc"
contiene "y pide Node 18" "Node.js 18" "$salida"
llamadas >/dev/null

salida=$(NODE_MAYOR=16 instalar "$PATH_FALSO"); rc=$?
esperar "con Node 16, para" 1 "$rc"
contiene "y dice cuál hay" "el 16" "$salida"
esperar "sin llamar al guardián" "" "$(llamadas)"

salida=$(instalar "$PATH_FALSO"); rc=$?
esperar "instala" 0 "$rc"
esperar "pide al guardián el commit fijado" "$ORDEN --ref $FIJADO" "$(llamadas)"
contiene "y dice cómo pedirla" "security audit this codebase" "$salida"

salida=$(RC_AGENTES=1 instalar "$PATH_FALSO"); rc=$?
esperar "con precaución, queda instalada" 0 "$rc"
contiene "y lo dice" "con precaución" "$salida"
llamadas >/dev/null

salida=$(RC_AGENTES=3 instalar "$PATH_FALSO"); rc=$?
esperar "si SkillSpector no la aprueba, para" 1 "$rc"
contiene "y dice cómo forzarla, sin otro commit" "install.sh --forzar" "$salida"
llamadas >/dev/null

salida=$(instalar "$PATH_FALSO" --forzar); rc=$?
esperar "--forzar" 0 "$rc"
esperar "se lo pasa al guardián, que es quien mira si eres tú" "$ORDEN --ref $FIJADO --forzar" "$(llamadas)"

salida=$(RC_AGENTES=2 instalar "$PATH_FALSO"); rc=$?
esperar "un error del guardián (o un agente, que no instala)" 1 "$rc"
contiene "dice con qué salió" "salió con 2" "$salida"
contiene "y que su mensaje está arriba" "el guardián no la instaló" "$salida"
llamadas >/dev/null

salida=$(HEAD_REMOTO=$NUEVO RC_AGENTES=3 instalar "$PATH_FALSO" --actualizar); rc=$?
esperar "--actualizar que no pasa: para" 1 "$rc"
esperar "pide el commit nuevo" "git ls-remote https://github.com/cloudflare/security-audit-skill HEAD
$ORDEN --ref $NUEVO" "$(llamadas)"
contiene "el reintento nombra ese commit, el del informe" "install.sh --commit $NUEVO --forzar" "$salida"
esperar "y COMMIT no cambia" "$FIJADO" "$(cat "$COPIA/COMMIT")"

salida=$(HEAD_REMOTO=$NUEVO instalar "$PATH_FALSO" --actualizar); rc=$?
esperar "--actualizar que pasa" 0 "$rc"
esperar "apunta el commit nuevo en COMMIT" "$NUEVO" "$(cat "$COPIA/COMMIT")"
contiene "y dice que hay que hacer commit" "haz commit" "$salida"
llamadas >/dev/null
printf '%s\n' "$FIJADO" >"$COPIA/COMMIT"

salida=$(HEAD_REMOTO=basura instalar "$PATH_FALSO" --actualizar); rc=$?
esperar "--actualizar sin un commit que leer" 1 "$rc"
esperar "no llama al guardián" "git ls-remote https://github.com/cloudflare/security-audit-skill HEAD" "$(llamadas)"

salida=$(instalar "$PATH_FALSO" --commit "$NUEVO" --forzar); rc=$?
esperar "--commit <sha> --forzar" 0 "$rc"
esperar "instala ese commit" "$ORDEN --ref $NUEVO --forzar" "$(llamadas)"
esperar "y lo apunta" "$NUEVO" "$(cat "$COPIA/COMMIT")"
printf '%s\n' "$FIJADO" >"$COPIA/COMMIT"

salida=$(instalar "$PATH_FALSO" --commit abc123); rc=$?
esperar "--commit corto: no" 1 "$rc"
contiene "pide el commit entero" "commit entero" "$salida"

salida=$(instalar "$PATH_FALSO" --desinstalar); rc=$?
esperar "--desinstalar" 0 "$rc"
esperar "se lo pide al guardián" "agentes skill quitar security-audit" "$(llamadas)"

for malo in "--otra" "--commit" "--actualizar --commit $NUEVO" "--desinstalar --forzar"; do
    # shellcheck disable=SC2086
    salida=$(instalar "$PATH_FALSO" $malo); rc=$?
    esperar "«${malo}» no vale" 1 "$rc"
    contiene "y enseña el uso" "uso:" "$salida"
done
esperar "nada de eso llamó a nadie" "" "$(llamadas)"

printf 'no-es-un-commit\n' >"$COPIA/COMMIT"
salida=$(instalar "$PATH_FALSO"); rc=$?
esperar "un COMMIT roto" 1 "$rc"
contiene "lo dice" "no tiene un commit" "$salida"
printf '%s\n' "$FIJADO" >"$COPIA/COMMIT"

esperar "nada en el HOME" "" "$(ls -A "$HOME")"
resumen
