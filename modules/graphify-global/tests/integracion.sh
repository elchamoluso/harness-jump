#!/usr/bin/env bash
# tests/integracion.sh — de principio a fin con el graphify REAL de ~/.venvs/graphify, en un
# sandbox (HOME, Drive y grafo global temporales). Se salta si graphify no está instalado.
VENV_REAL=${GRAFOS_VENV:-$HOME/.venvs/graphify}
# shellcheck source=comun.sh
. "$(dirname "$(readlink -f "$0")")/comun.sh"
if [ ! -x "$VENV_REAL/bin/graphify" ]; then
    echo "graphify no está en $VENV_REAL: me salto la integración"
    exit 0
fi
export GRAFOS_VENV=$VENV_REAL GRAFOS_GRAPHIFY_BIN=$VENV_REAL/bin/graphify GRAFOS_PYTHON=$VENV_REAL/bin/python
export GIT_AUTHOR_NAME=t GIT_AUTHOR_EMAIL=t@t GIT_COMMITTER_NAME=t GIT_COMMITTER_EMAIL=t@t

# Una carpeta «de Drive» con documentos, código, medios y ruido, y un repo con código.
P="$D/SharedDrives/Curso Uno"
mkdir -p "$P/docs" "$P/borradores" "$P/web"
printf '# Curso Uno\nVer [la guía](docs/guia.md).\n## Módulo 1\n### Actividad\n' >"$P/README.md"
printf '# Guía\n## Evaluación\nRelacionado con [[notas]].\n' >"$P/docs/guia.md"
printf '# Notas\n' >"$P/docs/notas.md"
printf '# Borrador secreto\n' >"$P/borradores/idea.md"
printf 'function iniciar() { return pintar(); }\nfunction pintar() { return 1; }\n' >"$P/web/app.js"
printf '{"ruido": true}\n' >"$P/notebooklm.json"
head -c 4096 /dev/urandom >"$P/clase.mp3"
R=$HOME/dev/repo
mkdir -p "$R/src"
printf 'def ayuda():\n    return 1\n\n\ndef main():\n    return ayuda()\n' >"$R/src/app.py"
printf '# Repo\n## Uso\n' >"$R/README.md"
git -C "$R" init -q && git -C "$R" add -A && git -C "$R" commit -qm inicial
cat >"$GRAFOS_CONF" <<CONF
proyecto|curso|$P|drive
proyecto|repo|~/dev/repo|repo
excluir|curso|borradores/
CONF
touch "$T/marca"
sleep 1

echo "grafo construir todos:"
r=$("$GR" construir todos 2>&1; echo "código=$?")
contiene "termina bien" "código=0" "$r"
contiene "informa del repo" "✓ repo:" "$r"
contiene "informa de la carpeta de Drive" "✓ curso:" "$r"
OUTC=$GRAFOS_DATOS/curso/graphify-out
OUTR=$(realpath "$R")/graphify-out
nodos() { "$GRAFOS_PYTHON" -c 'import json,sys; print(len(json.load(open(sys.argv[1]))["nodes"]))' "$1" 2>/dev/null || echo 0; }
esperar "grafo de Drive con nodos" 1 "$([ "$(nodos "$OUTC/graph.json")" -gt 0 ] && echo 1 || echo 0)"
esperar "grafo del repo con nodos" 1 "$([ "$(nodos "$OUTR/graph.json")" -gt 0 ] && echo 1 || echo 0)"
g=$(cat "$OUTC/graph.json")
etiquetas=$("$GRAFOS_PYTHON" -c 'import json,sys; print("\n".join(str(n.get("label")) for n in json.load(open(sys.argv[1]))["nodes"]))' "$OUTC/graph.json")
contiene "entran los títulos de los .md (con tildes)" "Evaluación" "$etiquetas"
contiene "entra el código de la carpeta" 'iniciar' "$g"
no_contiene "exclusión del proyecto (borradores/)" "Borrador secreto" "$g"
no_contiene "exclusión por defecto (notebooklm.json)" "notebooklm" "$g"
no_contiene "exclusión por defecto (*.mp3)" "clase.mp3" "$g"
esperar "nada escrito dentro de la carpeta de Drive" "" "$(find "$D" -newer "$T/marca" 2>/dev/null)"
contiene "estado para el hook" "|" "$(cat "$GRAFOS_CACHE/estado-curso" 2>/dev/null)"

echo "El repo queda limpio:"
esperar "git status vacío" "" "$(git -C "$R" status --porcelain)"
contiene "hook post-commit de graphify" "graphify-hook-start" "$(cat "$R/.git/hooks/post-commit" 2>/dev/null)"
esperar "sin .gitattributes" no "$([ -e "$R/.gitattributes" ] && echo sí || echo no)"
esperar "sin merge driver en .git/config" "" "$(git -C "$R" config --get merge.graphify.driver)"
contiene "graphify-out/ en .git/info/exclude" "graphify-out/" "$(cat "$R/.git/info/exclude")"
n0=$(nodos "$OUTR/graph.json")
printf '\n\ndef extra():\n    return main()\n' >>"$R/src/app.py"
git -C "$R" commit -qam "añade extra" 2>/dev/null
for _ in $(seq 1 60); do [ "$(nodos "$OUTR/graph.json")" != "$n0" ] && break; sleep 0.5; done
esperar "un commit reconstruye el grafo solo" 1 "$([ "$(nodos "$OUTR/graph.json")" -gt "$n0" ] && echo 1 || echo 0)"

echo "Consultas y grafo global por el shim:"
contiene "query desde una subcarpeta de Drive" "NODE" "$(cd "$P/docs" && "$G" query "evaluación guía" 2>/dev/null)"
contiene "query desde una subcarpeta del repo" "NODE" "$(cd "$R/src" && "$G" query "main ayuda" 2>/dev/null)"
contiene "path en el repo" "ayuda" "$(cd "$R" && "$G" path "main" "ayuda" 2>/dev/null)"
r=$(cd "$T/fuera" && "$G" global list 2>/dev/null)
contiene "grafo global con la carpeta" "curso:" "$r"
contiene "grafo global con el repo" "repo:" "$r"
contiene "query sobre el grafo global" "NODE" "$(cd "$T/fuera" && "$G" query "guía" --graph "$HOME/.graphify/global-graph.json" 2>/dev/null)"
esperar "update desde una subcarpeta no deja graphify-out en Drive" "" \
    "$(cd "$P/docs" && "$G" update . >/dev/null 2>&1; find "$D" -name graphify-out)"

echo "Hooks con el graphify real:"
GREP='{"session_id":"s","tool_name":"Grep","tool_input":{"pattern":"x"}}'
contiene "Drive: Grep → aviso de graphify" "graphify query" "$(cd "$P" && printf '%s' "$GREP" | CLAUDE_PROJECT_DIR=$P "$G" hook-guard search)"
esperar "Drive: Read de un .md → nada (avisos de búsqueda)" "" \
    "$(cd "$P" && printf '{"tool_name":"Read","tool_input":{"file_path":"%s"}}' "$P/docs/guia.md" | CLAUDE_PROJECT_DIR=$P "$G" hook-guard read)"
contiene "repo: Read de un .py → aviso" "graphify" \
    "$(cd "$R" && printf '{"tool_name":"Read","tool_input":{"file_path":"%s"}}' "$R/src/app.py" | CLAUDE_PROJECT_DIR=$R "$G" hook-guard read)"
contiene "grafo hook con los nodos reales" "nodos, actualizado hace" "$(printf '{"cwd":"%s"}' "$P/docs" | "$GR" hook)"

echo "Sin LLM con el graphify real:"
r=$(cd "$T/fuera" && "$G" extract "$P" --out "$T/x" 2>&1; echo "código=$?")
contiene "extract sin --code-only no llega a graphify" "código=3" "$r"
esperar "…ni crea nada" no "$([ -e "$T/x" ] && echo sí || echo no)"

echo "grafo quitar con el graphify real:"
r=$("$GR" quitar curso 2>&1; echo "código=$?")
contiene "termina bien" "código=0" "$r"
r=$(cd "$T/fuera" && "$G" global list 2>/dev/null)
no_contiene "fuera del grafo global" "curso:" "$r"
contiene "…y el repo sigue en él" "repo:" "$r"
r=$("$GR" quitar repo 2>&1; echo "código=$?")
contiene "repo: termina bien" "código=0" "$r"
no_contiene "…sin los hooks de git de graphify" "graphify" "$(cat "$R/.git/hooks/post-commit" 2>/dev/null)"
esperar "…y el registro queda vacío de proyectos" 0 "$(grep -c '^proyecto|' "$GRAFOS_CONF")"

resumen
