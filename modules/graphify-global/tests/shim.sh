#!/usr/bin/env bash
# tests/shim.sh — el shim: salida por proyecto, update en la raíz, sin LLM y protección de Drive.
# shellcheck source=comun.sh
. "$(dirname "$(readlink -f "$0")")/comun.sh"
RFORM=$(realpath "$FORM")
RAPP=$(realpath "$HOME/dev/app")

echo "Salida por proyecto:"
limpiar_registro
salida=$(cd "$FORM/01-sub" && ANTHROPIC_API_KEY=secreta "$G" query "¿qué hay?" 2>/dev/null)
esperar "stdout es exactamente el de graphify" "" "$salida"
contiene "drive: grafo fuera de Drive" "out=$GRAFOS_DATOS/formacion/graphify-out" "$(registro)"
contiene "argumentos intactos" "args=query ¿qué hay?" "$(registro)"
contiene "sin «claude» en el PATH" "claude=no" "$(registro)"
contiene "sin claves de LLM" "clave=<no>" "$(registro)"
contiene "sin consejos y con 2 procesos" "tips=1 workers=2" "$(registro)"
limpiar_registro
(cd "$HOME/dev/app/src/sub" && "$G" query x >/dev/null 2>&1)
contiene "repo: <repo>/graphify-out absoluto desde una subcarpeta" "out=$RAPP/graphify-out" "$(registro)"
limpiar_registro
(cd "$T/fuera" && "$G" query x >/dev/null 2>&1)
contiene "fuera de proyectos: lo estándar de graphify" "out=<no>" "$(registro)"
limpiar_registro
(cd "$T/fuera" && CLAUDE_PROJECT_DIR=$FORM "$G" query x >/dev/null 2>&1)
contiene "fuera de proyectos pero en una sesión de Formación" "out=$GRAFOS_DATOS/formacion/graphify-out" "$(registro)"
# Codex y agy no dan la carpeta de su sesión en una variable: la del proceso. Un bash copiado con el nombre del
# agente es un proceso «codex» o «agy» de verdad, y la orden va en un subshell que hace cd sin moverla. El «exec»
# hace que el shim ocupe ese subshell: si no, el subshell (una copia del agente, con su nombre) sería el más cercano.
mkdir -p "$T/bin"
cp /bin/bash "$T/bin/codex"
cp /bin/bash "$T/bin/agy"
export G T
limpiar_registro
(cd "$FORM" && "$T/bin/codex" -c '(cd "$T/fuera" && exec "$G" query x >/dev/null 2>&1)')
contiene "fuera de proyectos, en una sesión de Codex abierta en Formación" "out=$GRAFOS_DATOS/formacion/graphify-out" "$(registro)"
limpiar_registro
(cd "$HOME/dev/app" && "$T/bin/agy" -c '(cd /tmp && exec "$G" query x >/dev/null 2>&1)')
contiene "desde /tmp, en una sesión de agy abierta en el repo" "out=$RAPP/graphify-out" "$(registro)"
limpiar_registro
(cd "$T/fuera" && "$T/bin/agy" -c '(cd /tmp && exec "$G" query x >/dev/null 2>&1)')
contiene "sesión de agy fuera de proyectos → lo estándar" "out=<no>" "$(registro)"
limpiar_registro
(cd "$T/fuera" && "$G" query "a b" --graph "$T/x y.json" >/dev/null 2>&1)
contiene "argumentos con espacios" "args=query a b --graph $T/x y.json" "$(registro)"

echo "update siempre en la raíz:"
limpiar_registro
r=$(cd "$FORM/01-sub" && "$G" update . 2>&1; echo "código=$?")
contiene "drive sin construir → rechazado" "código=3" "$r"
contiene "…y dice cómo construirlo" "grafo construir formacion" "$r"
esperar "…sin llamar a graphify" "" "$(registro)"
mkdir -p "$GRAFOS_DATOS/formacion/graphify-out"
printf '{"excludes": ["*.mp3"]}' >"$GRAFOS_DATOS/formacion/graphify-out/.graphify_build.json"
limpiar_registro
(cd "$FORM/01-sub" && "$G" update . >/dev/null 2>&1)
contiene "update . desde una subcarpeta → la raíz de Formación" "args=update $RFORM" "$(registro)"
limpiar_registro
(cd "$HOME/dev/app/src/sub" && "$G" update >/dev/null 2>&1)
contiene "update sin ruta en un repo → su raíz" "args=update $RAPP" "$(registro)"
limpiar_registro
(cd "$HOME/dev/app/src" && "$G" update --force . >/dev/null 2>&1)
contiene "los flags se conservan" "args=update --force $RAPP" "$(registro)"
limpiar_registro
(cd "$T/fuera" && "$G" update "$FORM/01-sub" >/dev/null 2>&1)
contiene "la ruta del comando manda sobre la carpeta actual" "args=update $RFORM" "$(registro)"
limpiar_registro
r=$(cd "$FORM" && "$G" update "$T/fuera" 2>&1; echo "código=$?")
contiene "update de una carpeta suelta (aunque se lance desde un proyecto) → rechazado" "código=3" "$r"
contiene "…y remite a grafo añadir" "grafo añadir" "$r"
esperar "…sin llamar a graphify" "" "$(registro)"
r=$(cd "$HOME" && "$G" extract . --code-only --force 2>&1; echo "código=$?")
contiene "extract --code-only desde ~ (grafo del home entero) → rechazado" "código=3" "$r"
r=$(cd "$T/fuera" && "$G" watch . 2>&1; echo "código=$?")
contiene "watch fuera de proyectos → rechazado" "código=3" "$r"

echo "Protección de Drive:"
limpiar_registro
r=$(cd "$D/SharedDrives/Suelta/a" && "$G" update . 2>&1; echo "código=$?")
contiene "update en una carpeta de Drive sin registrar → rechazado" "código=3" "$r"
contiene "…y remite a grafo añadir" "grafo añadir" "$r"
r=$(cd "$T/fuera" && "$G" update "$D/MyDrive" 2>&1; echo "código=$?")
contiene "update de MyDrive desde fuera → rechazado" "código=3" "$r"
r=$(cd "$D/MyDrive" && "$G" tree 2>&1; echo "código=$?")
contiene "tree (escribe en graphify-out/) en MyDrive → rechazado" "código=3" "$r"
limpiar_registro
(cd "$D/SharedDrives/Suelta/a" && "$G" query x >/dev/null 2>&1)
contiene "query sí pasa (solo lee)" "args=query x" "$(registro)"
esperar "nada se ha escrito en Drive" "" "$(find "$D" -name graphify-out)"

echo "Sin LLM:"
bloqueado() { # bloqueado <descripción> <carpeta> <args…>
    local desc=$1 dir=$2 r
    shift 2
    limpiar_registro
    r=$(cd "$dir" && "$G" "$@" 2>/dev/null; echo "código=$?")
    esperar "$desc" "código=3|" "$r|$(registro)"
}
bloqueado "label" "$T/fuera" label .
bloqueado "add" "$T/fuera" add https://example.com
bloqueado "provider" "$T/fuera" provider add x
bloqueado "extract sin --code-only" "$T/fuera" extract .
bloqueado "extract --code-only --backend" "$T/fuera" extract . --code-only --backend gemini
bloqueado "extract --code-only --dedup-llm" "$T/fuera" extract . --code-only --dedup-llm
bloqueado "cluster-only sin --no-label" "$T/fuera" cluster-only .
bloqueado "prs --triage" "$T/fuera" prs --triage
bloqueado "install" "$T/fuera" install
bloqueado "uninstall" "$T/fuera" uninstall
bloqueado "claude install" "$T/fuera" claude install
bloqueado "gemini uninstall" "$T/fuera" gemini uninstall
bloqueado "extract --code-only dentro de un proyecto" "$HOME/dev/app" extract . --code-only
bloqueado "watch dentro de un proyecto" "$FORM" watch .
limpiar_registro
(cd "$T/fuera" && "$G" cluster-only . --no-label >/dev/null 2>&1)
contiene "cluster-only --no-label sí pasa" "args=cluster-only . --no-label" "$(registro)"
limpiar_registro
(cd "$T/fuera" && "$G" query install >/dev/null 2>&1)
contiene "«install» como pregunta no se bloquea" "args=query install" "$(registro)"
limpiar_registro
(cd "$T/fuera" && "$G" hook status >/dev/null 2>&1)
contiene "hook status (git) pasa" "args=hook status" "$(registro)"
contiene "el mensaje de bloqueo va a stderr" "graphify-global:" "$(cd "$T/fuera" && "$G" label . 2>&1 >/dev/null)"

echo "Configuración rota:"
cp "$GRAFOS_CONF" "$T/buena.conf"
printf 'basura\n' >>"$GRAFOS_CONF"
r=$(cd "$D/SharedDrives/Suelta/a" && "$G" update . 2>&1; echo "código=$?")
contiene "sin configuración la protección de Drive sigue" "código=3" "$r"
limpiar_registro
(cd "$T/fuera" && "$G" query x >/dev/null 2>&1)
contiene "…y query sigue funcionando" "args=query x" "$(registro)"
cp "$T/buena.conf" "$GRAFOS_CONF"

resumen
