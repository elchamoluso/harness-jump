#!/usr/bin/env bash
# tests/servidor.sh — serve-dashboard.js frente a otras webs: DNS rebinding (un Host ajeno), peticiones
# cross-site que dispararían escaneos de la Drive, CSRF a la API y clickjacking; y la API de la extensión, solo
# para las extensiones de la lista. Sin red: el servidor escucha en un puerto libre de 127.0.0.1 y se para al acabar.
. "$(dirname "$(readlink -f "$0")")/comun.sh"

U="$T/raiz"
mkdir -p "$U/carpeta"
cat >"$R/rutas.config.sh" <<EOF
RUTAS_ROOT_1="Uno|$U||2|"
EOF
bash "$R/regenerate-rutas.sh" >/dev/null 2>&1

# Una extensión con su clave pública en el manifest, como la de este repo. Su ID se calcula aquí aparte, con openssl,
# como lo hace Chrome: los 16 primeros bytes del SHA-256 de la clave, en hexadecimal escrito con las letras de la a a
# la p. Y otra en RUTAS_EXTENSION_IDS, con un ID que no vale al lado.
mkdir -p "$R/extension"
clave=$(node -e 'const { publicKey } = require("crypto").generateKeyPairSync("rsa", { modulusLength: 2048,
    publicKeyEncoding: { type: "spki", format: "der" } }); console.log(publicKey.toString("base64"))')
printf '{"manifest_version": 3, "name": "prueba", "version": "0.0.1", "key": "%s"}\n' "$clave" >"$R/extension/manifest.json"
id_manifest=$(printf '%s' "$clave" | openssl base64 -d -A | openssl dgst -sha256 -binary | od -An -tx1 | tr -d ' \n' |
    cut -c1-32 | tr '0-9a-f' 'a-p')
id_env=abcdefghijklmnopabcdefghijklmnop

puerto_libre() { node -e 'const s = require("net").createServer().listen(0, "127.0.0.1", () => { console.log(s.address().port); s.close(); })'; }
puerto=$(puerto_libre)
RUTAS_EXTENSION_IDS="$id_env, no-vale" RUTAS_PORT=$puerto node "$R/serve-dashboard.js" >"$T/serve.log" 2>&1 &
srv=$!
trap 'kill "$srv" 2>/dev/null; rm -rf "$T"' EXIT
u="http://127.0.0.1:$puerto"
for _ in $(seq 100); do curl -fs "$u/health" >/dev/null 2>&1 && break; sleep 0.1; done

# pedir <ruta> [opciones de curl…]: imprime el código; el cuerpo queda en $T/cuerpo y las cabeceras en
# $T/cabeceras.
pedir() {
    local ruta=$1
    shift
    curl -s -o "$T/cuerpo" -D "$T/cabeceras" -w '%{http_code}' "$@" "$u$ruta"
}
cabecera() { grep -i "^$1:" "$T/cabeceras" | head -1 | cut -d: -f2- | sed 's/^ *//' | tr -d '\r'; }
cuerpo() { cat "$T/cuerpo" 2>/dev/null; }
mtime() { node -e 'console.log(Math.round(require("fs").statSync(process.argv[1]).mtimeMs))' "$R/dashboard.html"; }
envejecer() { node -e 'const t = Date.now() / 1000 - 3600; require("fs").utimesSync(process.argv[1], t, t)' "$R/dashboard.html"; }

ajeno="Host: evil.example:$puerto"
echo "== un Host ajeno (DNS rebinding) no recibe nada"
for ruta in / /index.html /otra /favicon.ico /health /api/llave /api/ext/datos; do
    esperar "$ruta → 403" "403" "$(pedir "$ruta" -H "$ajeno")"
    no_contiene "$ruta, sin el HTML ni los datos" "window.DATA" "$(cuerpo)"
done

echo "== solo / e /index.html sirven el panel"
esperar "/ → 200" "200" "$(pedir /)"
contiene "con los datos" "window.DATA = " "$(cuerpo)"
esperar "HEAD / → 200" "200" "$(pedir / -I)"
esperar "/index.html → 200" "200" "$(pedir /index.html)"
esperar "otra ruta → 404" "404" "$(pedir /otra)"
no_contiene "sin el HTML" "window.DATA" "$(cuerpo)"
esperar "/favicon.ico → 404" "404" "$(pedir /favicon.ico)"
esperar "POST / → 405" "405" "$(pedir / -X POST)"
no_contiene "sin el HTML" "window.DATA" "$(cuerpo)"

echo "== cabeceras contra el clickjacking y las fugas"
for ruta in / /api/llave /otra; do
    pedir "$ruta" >/dev/null
    esperar "$ruta: X-Frame-Options" "DENY" "$(cabecera X-Frame-Options)"
    contiene "$ruta: CSP frame-ancestors 'none'" "frame-ancestors 'none'" "$(cabecera Content-Security-Policy)"
    esperar "$ruta: X-Content-Type-Options" "nosniff" "$(cabecera X-Content-Type-Options)"
    esperar "$ruta: Referrer-Policy" "no-referrer" "$(cabecera Referrer-Policy)"
done
pedir / -H "$ajeno" >/dev/null
esperar "también en el 403 de un Host ajeno" "nosniff" "$(cabecera X-Content-Type-Options)"

echo "== la carga solo escanea si la pide la ventana del panel"
envejecer
antes=$(mtime)
pedir / -H 'Sec-Fetch-Site: cross-site' -H 'Sec-Fetch-Mode: no-cors' -H 'Sec-Fetch-Dest: image' >/dev/null
esperar "un <img> desde otra web no regenera" "$antes" "$(mtime)"
pedir / -H 'Sec-Fetch-Site: cross-site' -H 'Sec-Fetch-Mode: navigate' -H 'Sec-Fetch-Dest: iframe' >/dev/null
esperar "un <iframe> desde otra web, tampoco" "$antes" "$(mtime)"
pedir / -H 'Sec-Fetch-Site: cross-site' -H 'Sec-Fetch-Mode: cors' -H 'Sec-Fetch-Dest: empty' >/dev/null
esperar "ni un fetch desde otra web" "$antes" "$(mtime)"
pedir / -H 'Sec-Fetch-Site: same-site' -H 'Sec-Fetch-Mode: navigate' -H 'Sec-Fetch-Dest: document' >/dev/null
esperar "ni una web en otro puerto de localhost (same-site)" "$antes" "$(mtime)"
pedir / -H 'Sec-Fetch-Site: cross-site' -H 'Sec-Fetch-Mode: navigate' -H 'Sec-Fetch-Dest: document' >/dev/null
esperar "ni un enlace desde otra web" "$antes" "$(mtime)"
pedir / -H 'Sec-Fetch-Site: none' -H 'Sec-Fetch-Mode: navigate' -H 'Sec-Fetch-Dest: document' >/dev/null
esperar "la barra de direcciones o rutas-jump (none) sí regenera" "sí" "$([ "$(mtime)" != "$antes" ] && echo sí || echo no)"
envejecer
antes=$(mtime)
pedir / -H 'Sec-Fetch-Site: same-origin' -H 'Sec-Fetch-Mode: navigate' -H 'Sec-Fetch-Dest: document' >/dev/null
esperar "recargar desde el panel (same-origin), también" "sí" "$([ "$(mtime)" != "$antes" ] && echo sí || echo no)"
envejecer
antes=$(mtime)
pedir / >/dev/null
esperar "sin cabeceras Fetch Metadata (curl, un navegador antiguo), como antes" "sí" "$([ "$(mtime)" != "$antes" ] && echo sí || echo no)"

echo "== la API no atiende a otras webs"
esperar "Origin ajeno en /api/regenerate → 403" "403" \
    "$(pedir /api/regenerate -X POST -H 'X-Rutas: 1' -H 'Origin: http://evil.example')"
esperar "cross-site en /api/regenerate → 403" "403" \
    "$(pedir /api/regenerate -X POST -H 'X-Rutas: 1' -H 'Sec-Fetch-Site: cross-site')"
esperar "Origin ajeno en /api/llave → 403" "403" "$(pedir /api/llave -H 'Origin: http://evil.example')"
pedir /api/regenerate -X OPTIONS -H 'Origin: http://evil.example' -H 'Access-Control-Request-Method: POST' \
    -H 'Access-Control-Request-Headers: x-rutas' >/dev/null
esperar "el preflight no autoriza a nadie (sin Access-Control-Allow-Origin)" "" "$(cabecera Access-Control-Allow-Origin)"
esperar "el panel (su Origin, same-origin) sí regenera" "200" \
    "$(pedir /api/regenerate -X POST -H 'X-Rutas: 1' -H "Origin: http://localhost:$puerto" -H 'Sec-Fetch-Site: same-origin')"
esperar "y /api/llave le responde" "200" "$(pedir /api/llave -H 'Sec-Fetch-Site: same-origin')"

echo "== la API de la extensión: solo para las extensiones de la lista"
ext="Origin: chrome-extension://$id_env"
esperar "un Host ajeno no llega, ni con el Origin de la extensión" "403" "$(pedir /api/ext/datos -H "$ajeno" -H "$ext")"
no_contiene "sin los datos" '"sections"' "$(cuerpo)"
esperar "sin Origin → 403" "403" "$(pedir /api/ext/datos)"
no_contiene "sin los datos" '"sections"' "$(cuerpo)"
esperar "con el del panel → 403" "403" "$(pedir /api/ext/datos -H "Origin: http://127.0.0.1:$puerto" -H 'Sec-Fetch-Site: same-origin')"
esperar "con el de una web → 403" "403" "$(pedir /api/ext/datos -H 'Origin: https://evil.example' -H 'Sec-Fetch-Site: cross-site')"
esperar "con el de otra extensión → 403" "403" "$(pedir /api/ext/datos -H 'Origin: chrome-extension://bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb')"
esperar "con el ID que no vale de RUTAS_EXTENSION_IDS → 403" "403" "$(pedir /api/ext/datos -H 'Origin: chrome-extension://no-vale')"
contiene "y el servidor avisa de ese ID" 'no-vale' "$(cat "$T/serve.log")"
esperar "la de RUTAS_EXTENSION_IDS → 200" "200" "$(pedir /api/ext/datos -H "$ext")"
esperar "con datos.json tal cual" "igual" "$(cmp -s "$T/cuerpo" "$R/datos.json" && echo igual || echo distinto)"
esperar "la del manifest (su ID, calculado como Chrome) → 200" "200" "$(pedir /api/ext/datos -H "Origin: chrome-extension://$id_manifest")"
esperar "/api/ext/llave → 200" "200" "$(pedir /api/ext/llave -H "$ext")"
contiene "con el estado de la bóveda" '"instalada"' "$(cuerpo)"
esperar "/api/ext/resolver → 200" "200" "$(pedir '/api/ext/resolver?url=https%3A%2F%2Fdrive.google.com%2Fdrive%2Frecent' -H "$ext")"
contiene "con su respuesta" '"motivo":"no-es-carpeta"' "$(cuerpo)"
esperar "POST /api/ext/actualizar sin X-Rutas → 403" "403" "$(pedir /api/ext/actualizar -X POST -H "$ext")"
esperar "con ella → 200" "200" "$(pedir /api/ext/actualizar -X POST -H "$ext" -H 'X-Rutas: 1')"
esperar "y desde una web, con X-Rutas → 403" "403" "$(pedir /api/ext/actualizar -X POST -H 'X-Rutas: 1' -H 'Origin: https://evil.example')"
esperar "GET /api/ext/actualizar → 405" "405" "$(pedir /api/ext/actualizar -H "$ext")"
esperar "con Allow: POST" "POST" "$(cabecera Allow)"
esperar "POST /api/ext/datos → 405" "405" "$(pedir /api/ext/datos -X POST -H "$ext")"
esperar "/api/ext/otra → 404" "404" "$(pedir /api/ext/otra -H "$ext")"
for ruta in /api/ext/datos /api/ext/resolver /api/ext/llave; do
    pedir "$ruta" -H "$ext" >/dev/null
    esperar "$ruta: sin CORS" "" "$(cabecera Access-Control-Allow-Origin)"
    esperar "$ruta: X-Frame-Options" "DENY" "$(cabecera X-Frame-Options)"
    esperar "$ruta: nosniff" "nosniff" "$(cabecera X-Content-Type-Options)"
done
pedir /api/ext/datos -X OPTIONS -H 'Origin: https://evil.example' -H 'Access-Control-Request-Method: GET' >/dev/null
esperar "el preflight de una web no autoriza a nadie" "" "$(cabecera Access-Control-Allow-Origin)"
pedir /api/ext/datos -X OPTIONS -H "$ext" -H 'Access-Control-Request-Method: GET' >/dev/null
esperar "ni el de la extensión, que no lo necesita" "" "$(cabecera Access-Control-Allow-Origin)"
esperar "la API del panel sigue sin atender a la extensión: /api/llave → 403" "403" "$(pedir /api/llave -H "$ext")"
esperar "ni /api/regenerate" "403" "$(pedir /api/regenerate -X POST -H 'X-Rutas: 1' -H "$ext")"

kill "$srv" 2>/dev/null
wait "$srv" 2>/dev/null

echo "== solo loopback, aunque RUTAS_HOST diga otra cosa"
# El panel no tiene autenticación y el filtro de Host no es una contraseña: desde la red, cualquiera manda
# «Host: 127.0.0.1:<puerto>». Por eso nada lo abre a la red, ni la documentación lo ofrece.
no_contiene "el README no ofrece RUTAS_HOST=0.0.0.0" "RUTAS_HOST=0.0.0.0" "$(cat "$R/README.md")"
no_contiene "serve-dashboard.js tampoco" "RUTAS_HOST=0.0.0.0" "$(cat "$R/serve-dashboard.js")"
puerto2=$(puerto_libre)
RUTAS_HOST=0.0.0.0 RUTAS_PORT=$puerto2 node "$R/serve-dashboard.js" >"$T/serve2.log" 2>&1 &
srv2=$!
trap 'kill "$srv2" 2>/dev/null; rm -rf "$T"' EXIT
for _ in $(seq 100); do curl -fs "http://127.0.0.1:$puerto2/health" >/dev/null 2>&1 && break; sleep 0.1; done
esperar "con RUTAS_HOST=0.0.0.0 responde en 127.0.0.1" "ok" "$(curl -fs "http://127.0.0.1:$puerto2/health")"
if command -v ss >/dev/null 2>&1; then
    esperar "y solo escucha ahí" "127.0.0.1:$puerto2" "$(ss -Hltn "sport = :$puerto2" | awk '{print $4}')"
fi
contiene "avisa de que lo ignora" "RUTAS_HOST" "$(cat "$T/serve2.log")"
kill "$srv2" 2>/dev/null
wait "$srv2" 2>/dev/null

echo "== el puerto de rutas.config.sh se lee como bash"
puerto3=$(puerto_libre)
cat >"$R/rutas.config.sh" <<EOF
RUTAS_ROOT_1="Uno|$U||2|"
RUTAS_PORT='$puerto3'
EOF
env -u RUTAS_PORT node "$R/serve-dashboard.js" >"$T/serve3.log" 2>&1 &
srv3=$!
trap 'kill "$srv3" 2>/dev/null; rm -rf "$T"' EXIT
for _ in $(seq 50); do
    curl -fs "http://127.0.0.1:$puerto3/health" >/dev/null 2>&1 && break
    kill -0 "$srv3" 2>/dev/null || break
    sleep 0.1
done
esperar "con comillas simples en rutas.config.sh responde en ese puerto" "ok" "$(curl -fs "http://127.0.0.1:$puerto3/health" 2>/dev/null)"
kill "$srv3" 2>/dev/null
wait "$srv3" 2>/dev/null

puerto_otro=$(puerto_libre)
puerto4=$(puerto_libre)
while [ "$puerto4" = "$puerto_otro" ]; do puerto4=$(puerto_libre); done
cat >"$R/rutas.config.sh" <<EOF
RUTAS_ROOT_1="Uno|$U||2|"
RUTAS_PORT="$puerto_otro"
RUTAS_PORT=$puerto4
EOF
env -u RUTAS_PORT node "$R/serve-dashboard.js" >"$T/serve4.log" 2>&1 &
srv4=$!
trap 'kill "$srv4" 2>/dev/null; rm -rf "$T"' EXIT
for _ in $(seq 50); do
    curl -fs "http://127.0.0.1:$puerto4/health" >/dev/null 2>&1 && break
    kill -0 "$srv4" 2>/dev/null || break
    sleep 0.1
done
esperar "con dos asignaciones en rutas.config.sh gana la última" "ok" "$(curl -fs "http://127.0.0.1:$puerto4/health" 2>/dev/null)"
kill "$srv4" 2>/dev/null
wait "$srv4" 2>/dev/null

puerto5=$(puerto_libre)
while [ "$puerto5" = "$puerto4" ]; do puerto5=$(puerto_libre); done
RUTAS_PORT=$puerto5 node "$R/serve-dashboard.js" >"$T/serve5.log" 2>&1 &
srv5=$!
trap 'kill "$srv5" 2>/dev/null; rm -rf "$T"' EXIT
for _ in $(seq 50); do
    curl -fs "http://127.0.0.1:$puerto5/health" >/dev/null 2>&1 && break
    kill -0 "$srv5" 2>/dev/null || break
    sleep 0.1
done
esperar "RUTAS_PORT del entorno sigue mandando sobre rutas.config.sh" "ok" "$(curl -fs "http://127.0.0.1:$puerto5/health" 2>/dev/null)"
kill "$srv5" 2>/dev/null
wait "$srv5" 2>/dev/null

resumen
