#!/usr/bin/env bash
# tests/hook.sh — hook-guard (PreToolUse) por el shim y «grafo hook» (SessionStart).
# shellcheck source=comun.sh
. "$(dirname "$(readlink -f "$0")")/comun.sh"
RFORM=$(realpath "$FORM")
RAPP=$(realpath "$HOME/dev/app")
GREP='{"session_id":"s","tool_name":"Grep","tool_input":{"pattern":"TODO"}}'
LS='{"session_id":"s","tool_name":"Bash","tool_input":{"command":"ls -la && echo hecho"}}'
BUSCA='{"session_id":"s","tool_name":"Bash","tool_input":{"command":"cd src && grep -rn foo ."}}'
BUSCA_RUTA='{"session_id":"s","tool_name": "Bash","tool_input":{"command":"/usr/bin/rg foo"}}'
LEE='{"session_id":"s","tool_name":"Read","tool_input":{"file_path":"notas.md"}}'

guardia() { # guardia <carpeta> <search|read> <json> → stdout;código
    local dir=$1 tipo=$2 json=$3
    (cd "$dir" && printf '%s' "$json" | "$G" hook-guard "$tipo"; printf ';%s' "$?")
}

echo "hook-guard sin grafo:"
limpiar_registro
esperar "fuera de proyectos: nada y código 0" ";0" "$(guardia "$T/fuera" search "$GREP")"
esperar "…sin arrancar graphify" "" "$(registro)"
esperar "Formación sin grafo: nada" ";0" "$(guardia "$FORM" search "$GREP")"
esperar "…sin arrancar graphify" "" "$(registro)"

grafo_falso "$GRAFOS_DATOS/formacion/graphify-out"
grafo_falso "$GRAFOS_DATOS/asociacion/graphify-out"
grafo_falso "$HOME/dev/app/graphify-out"

echo "hook-guard con grafo:"
limpiar_registro
esperar "drive, Grep → aviso" '{"aviso":"graphify"};0' "$(guardia "$FORM/01-sub" search "$GREP")"
contiene "…con el grafo de fuera de Drive" "out=$GRAFOS_DATOS/formacion/graphify-out" "$(registro)"
contiene "…y el stdin intacto" "stdin=$GREP" "$(registro)"
contiene "…y sin LLM" "claude=no" "$(registro)"
limpiar_registro
esperar "drive (busqueda), Read → nada" ";0" "$(guardia "$FORM" read "$LEE")"
esperar "…sin arrancar graphify" "" "$(registro)"
esperar "Bash que no busca → nada" ";0" "$(guardia "$FORM" search "$LS")"
esperar "…sin arrancar graphify" "" "$(registro)"
esperar "Bash con grep → aviso" '{"aviso":"graphify"};0' "$(guardia "$FORM" search "$BUSCA")"
esperar "Bash con /usr/bin/rg (y espacio tras los dos puntos) → aviso" '{"aviso":"graphify"};0' "$(guardia "$FORM" search "$BUSCA_RUTA")"
limpiar_registro
esperar "repo (completo), Read → aviso" '{"aviso":"graphify"};0' "$(guardia "$HOME/dev/app/src" read "$LEE")"
contiene "…con <repo>/graphify-out" "out=$RAPP/graphify-out" "$(registro)"
esperar "drive con avisos completo, Read → aviso" '{"aviso":"graphify"};0' "$(guardia "$ASOC" read "$LEE")"
limpiar_registro
esperar "Formación/01-sub/x (sub-form, sin grafo) → nada" ";0" "$(guardia "$FORM/01-sub/x" search "$GREP")"
limpiar_registro
r=$(cd "$T/fuera" && printf '%s' "$GREP" | CLAUDE_PROJECT_DIR=$HOME/dev/app "$G" hook-guard search; printf ';%s' "$?")
esperar "carpeta suelta en una sesión del repo → aviso del repo" '{"aviso":"graphify"};0' "$r"
limpiar_registro
grafo_falso "$T/fuera/graphify-out"
esperar "carpeta sin registrar con graphify-out/ estándar → aviso" '{"aviso":"graphify"};0' "$(guardia "$T/fuera" read "$LEE")"
rm -rf "$T/fuera/graphify-out"
cp "$GRAFOS_CONF" "$T/buena.conf"
printf 'avisos|formacion|ninguno\n' >>"$GRAFOS_CONF"
limpiar_registro
esperar "avisos ninguno → nada" ";0" "$(guardia "$FORM" search "$GREP")"
printf 'basura\n' >>"$GRAFOS_CONF"
esperar "configuración rota → nada, código 0" ";0" "$(guardia "$FORM" search "$GREP" 2>&1)"
cp "$T/buena.conf" "$GRAFOS_CONF"
esperar "stdin vacío → nada, código 0" ";0" "$(cd "$T/fuera" && "$G" hook-guard search </dev/null; printf ';%s' "$?")"
TIMEFORMAT=%R
t=$( { time (printf '%s' "$GREP" | (cd "$T/fuera" && "$G" hook-guard search)) ; } 2>&1 )
esperar "sin grafo tarda menos de 0,2 s ($t s)" 1 "$(awk -v t="$t" 'BEGIN{print (t < 0.2) ? 1 : 0}')"

echo "grafo hook (SessionStart):"
mkdir -p "$GRAFOS_CACHE"
printf '1234|5678|9\n' >"$GRAFOS_CACHE/estado-formacion"
r=$(printf '{"session_id":"s","cwd":"%s","source":"startup"}' "$FORM/01-sub" | "$GR" hook)
contiene "proyecto y nodos" "[graphify] Esta carpeta es del proyecto «formacion», que tiene grafo de conocimiento: 1234 nodos" "$r"
contiene "cómo consultarlo" 'graphify query "<pregunta>"' "$r"
contiene "dónde vive el grafo de Drive" "Vive fuera de la carpeta" "$r"
no_contiene "grafo reciente: sin actualización" "segundo plano" "$r"
r=$(printf '{"cwd":"%s"}' "$HOME/dev/app/src" | "$GR" hook)
contiene "repo: lo dice" "del repo «app»" "$r"
contiene "repo: los commits lo actualizan" "Los commits lo actualizan solos" "$r"
r=$(printf '{"cwd":"%s"}' "$FORM/01-sub/x/y" | "$GR" hook)
contiene "registrado sin grafo → cómo construirlo" "grafo construir sub-form" "$r"
esperar "fuera de proyectos y de git → nada" "" "$(printf '{"cwd":"%s"}' "$T/fuera" | "$GR" hook)"
git -C "$HOME/dev/appx" init -q
contiene "repo git sin registrar → sugiere añadirlo" "grafo añadir $(realpath "$HOME/dev/appx")" "$(printf '{"cwd":"%s"}' "$HOME/dev/appx" | "$GR" hook)"
contiene "sin stdin usa la carpeta actual" "«formacion»" "$(cd "$FORM" && "$GR" hook </dev/null)"
cp "$GRAFOS_CONF" "$T/buena.conf"
printf 'basura\n' >>"$GRAFOS_CONF"
r=$(printf '{"cwd":"%s"}' "$FORM" | "$GR" hook 2>/dev/null; printf ';%s' "$?")
contiene "configuración rota → aviso y código 0" "no se puede leer" "$r"
contiene "…código 0" ";0" "$r"
cp "$T/buena.conf" "$GRAFOS_CONF"

echo "grafo hook: actualización en segundo plano:"
touch -d '3 days ago' "$GRAFOS_DATOS/formacion/graphify-out/graph.json"
limpiar_registro
r=$(printf '{"cwd":"%s"}' "$FORM" | "$GR" hook)
contiene "grafo viejo → lo dice" "se está actualizando en segundo plano" "$r"
contiene "…con su edad" "actualizado hace 3 días" "$r"
for _ in $(seq 1 50); do grep -q 'args=global add' "$REGISTRO" 2>/dev/null && break; sleep 0.1; done
contiene "…y lanza update sobre la raíz" "args=update $RFORM" "$(registro)"
contiene "…con el grafo de fuera de Drive" "out=$GRAFOS_DATOS/formacion/graphify-out" "$(registro)"
contiene "…y lo añade al grafo global" "args=global add $GRAFOS_DATOS/formacion/graphify-out/graph.json --as formacion" "$(registro)"
cp "$GRAFOS_CONF" "$T/buena.conf"
printf 'refresco|0\n' >>"$GRAFOS_CONF"
no_contiene "refresco 0 → nunca" "segundo plano" "$(printf '{"cwd":"%s"}' "$FORM" | "$GR" hook)"
cp "$T/buena.conf" "$GRAFOS_CONF"

resumen
