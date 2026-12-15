#!/usr/bin/env bash
# tests/paquete.sh <agentes> [<sdist>] — usa el «agentes» que instaló pip o pipx como lo usaría alguien nuevo: desde una
# carpeta con módulos trampa (agentes/, json.py, argparse.py), con un HOME vacío y sin Google Drive. Lo lanza la CI
# después de construir el wheel; aquí: «bash tests/paquete.sh <venv>/bin/agentes dist/harness_jump-<versión>.tar.gz».
# La web (site/) va aparte: ni en el paquete instalado ni en el sdist, si se lo das.
set -uo pipefail
agentes=${1:?uso: bash tests/paquete.sh <ruta del agentes instalado> [<sdist>]}
case $agentes in /*) ;; *) agentes=$PWD/$agentes ;; esac
sdist=${2:-}
case $sdist in /* | '') ;; *) sdist=$PWD/$sdist ;; esac
# El Python de su entorno, junto al lanzador de verdad: con pipx, $agentes es un enlace desde ~/.local/bin (o PIPX_BIN_DIR).
py=$(dirname "$(python3 -I -c 'import os, sys; print(os.path.realpath(sys.argv[1]))' "$agentes")")/python
kit=$(cd -P "$(dirname "$0")/.." && pwd)
t=$(mktemp -d)
trap 'rm -rf "$t"' EXIT
fallos=0
ok() { printf '  ✓ %s\n' "$*"; }
mal() { printf '  ✗ %s\n' "$*"; fallos=$((fallos + 1)); }

mkdir -p "$t/trampa/agentes" "$t/home" "$t/trabajo/Proyecto A"
for m in agentes/__init__ json argparse; do
    printf 'open("%s", "w").write("x")\nraise ImportError("plantado")\n' "$t/plantado" >"$t/trampa/$m.py"
done
export HOME=$t/home AGENTES_MAQUINA_CONF=$t/home/.config/agentes/maquina.conf AGENTES_LEDGER_PATH=$t/home/ledger.jsonl
cd "$t/trampa" || exit 1

echo "El paquete instalado ($agentes):"
v=$("$agentes" version 2>&1)
if [ "$v" = "$(cat "$kit/VERSION")" ]; then ok "agentes version: $v"; else mal "agentes version da «${v}»"; fi
datos=$("$py" -I -c 'import agentes; print(agentes.KIT)' 2>&1)
case $datos in
*/site-packages/agentes/_kit) ok "los datos del kit, dentro del paquete" ;;
*) mal "agentes.KIT es «${datos}»" ;;
esac
salida=$("$agentes" demo 2>&1)
if grep -q 'PASS (10/10' <<<"$salida"; then ok "demo 10/10"; else mal "demo: $(tail -3 <<<"$salida")"; fi
if salida=$("$agentes" validar "$datos/templates/brain" --surface all --strict 2>&1); then
    ok "validar --strict de la plantilla"
else
    mal "validar: $(tail -3 <<<"$salida")"
fi
salida=$("$agentes" eval --harness "$datos/templates/brain" 2>&1)
if grep -q '6/6 aprobadas' <<<"$salida"; then ok "eval 6/6 con la suite que trae"; else mal "eval: $(tail -3 <<<"$salida")"; fi
salida=$("$agentes" init --drive "$t/trabajo" --brain-template 2>&1)
if [ -f "$t/trabajo/Cerebro/AGENTS.md" ] && grep -qxF "compartidas|$t/trabajo" "$AGENTES_MAQUINA_CONF" 2>/dev/null; then
    ok "init con una carpeta local, sin Google Drive"
else
    mal "init sin Drive: $(tail -3 <<<"$salida")"
fi
if [ "$("$py" -I -m agentes version 2>&1)" = "$v" ]; then ok "python -I -m agentes"; else mal "python -I -m agentes"; fi
if [ -x "$datos/bin/codex-shim" ] && [ -x "$datos/bin/figma-puente" ]; then ok "los shims, ejecutables"; else mal "shims"; fi
if [ ! -e "$t/plantado" ]; then ok "no se cargó nada de la carpeta actual"; else mal "se cargó un módulo plantado"; fi
web=$(find "$(dirname "$datos")" \( -name node_modules -o -name astro.config.mjs -o -name package.json \) -print 2>/dev/null)
if [ ! -d "$datos" ]; then
    mal "no está la carpeta de datos del paquete («${datos}»)"
elif [ -z "$web" ]; then
    ok "nada de la web en el paquete instalado"
else
    mal "la web, en el paquete: $(head -3 <<<"$web")"
fi
if [ -n "$sdist" ]; then
    # Sin «grep -q»: con pipefail, el SIGPIPE de tar daría la tubería por fallida justo cuando hay algo.
    if ! listado=$(tar -tzf "$sdist" 2>&1); then
        mal "no se puede leer el sdist: $(tail -1 <<<"$listado")"
    elif grep -E '^[^/]+/site(/|$)' <<<"$listado" >/dev/null; then
        mal "el sdist lleva site/: $(grep -E '^[^/]+/site(/|$)' <<<"$listado" | head -3)"
    else
        ok "el sdist, sin site/ ($(wc -l <<<"$listado" | tr -d ' ') entradas)"
    fi
fi
# C29: el lanzador arranca Python con -I, así que un sitecustomize.py del PYTHONPATH no corre antes que el cortafuegos.
# También por un enlace desde otra carpeta, como el de ~/.local/bin que pone pipx.
mkdir -p "$t/veneno" "$t/enlaces"
printf 'open("%s", "w").write("x")\n' "$t/envenenado" >"$t/veneno/sitecustomize.py"
ln -s "$agentes" "$t/enlaces/agentes"
for orden in "$agentes" "$t/enlaces/agentes"; do
    salida=$(PYTHONPATH=$t/veneno "$orden" version 2>&1)
    if [ "$salida" = "$v" ] && [ ! -e "$t/envenenado" ]; then
        ok "un sitecustomize.py del PYTHONPATH no se carga ($orden)"
    else
        mal "con PYTHONPATH ($orden): «${salida}»$([ -e "$t/envenenado" ] && echo ', y se cargó el sitecustomize.py')"
        rm -f "$t/envenenado"
    fi
done

if [ "$fallos" -eq 0 ]; then echo "OK"; else echo "FALLOS: $fallos"; exit 1; fi
