#!/usr/bin/env bash
# tests/resolver.sh — resolver.js y GET /api/ext/resolver: de la URL, el título y las migas de una página de Google
# Drive, Dropbox u OneDrive a su carpeta del índice. Con raíces falsas (una carpeta con tilde en NFD, como las da a
# veces la Drive de la Mac) y un xattr falso en el PATH, que da los IDs de Drive como el de macOS. Sin red: el servidor
# escucha en un puerto libre de 127.0.0.1 y se para al acabar.
. "$(dirname "$(readlink -f "$0")")/comun.sh"

o_nfd=$(printf 'o\314\201') # «ó» en NFD: la «o» y el acento aparte
NUBE="$T/CloudStorage"
G="$NUBE/GoogleDrive-ana@example.com"
G2="$NUBE/GoogleDrive-otra@example.com"
mkdir -p "$G/My Drive/Formaci${o_nfd}n/UC1" "$G/My Drive/assets" "$G/My Drive/.archivo/assets" \
    "$G/Shared drives/Equipo/assets" "$G/Shared drives/Equipo/Informes" "$G2/My Drive/Notas" "$G/Archivo/viejo" \
    "$NUBE/Dropbox/Proyecto Ñ/sub" "$NUBE/Dropbox/Viajes/Fotos" "$NUBE/Dropbox/Fotos" "$NUBE/Dropbox/Dropbox Paper/Notas" \
    "$NUBE/OneDrive-Contoso/Informes/2026" "$T/nube rara/Docs/Actas" "$T/casa/dev"
cat >"$R/rutas.config.sh" <<EOF
RUTAS_ROOT_1="My Drive|$G/My Drive||6|"
RUTAS_ROOT_2="Equipo|$G/Shared drives/Equipo|equipo|6|"
RUTAS_ROOT_3="Otra cuenta|$G2/My Drive|otra|6|"
RUTAS_ROOT_4="Dropbox|$NUBE/Dropbox|db|6|"
RUTAS_ROOT_5="OneDrive|$NUBE/OneDrive-Contoso|od|6|"
RUTAS_ROOT_6="Rara|$T/nube rara|rara|4|"
RUTAS_ROOT_7="Casa|$T/casa|casa|2|"
RUTAS_ROOT_8="Archivo|$G/Archivo|archivo|2|"
RUTAS_NUBE_RARA="onedrive"
RUTAS_NUBE_CASA="icloud"
RUTAS_NUBE_ARCHIVO="ninguna"
EOF

# Los IDs de Drive de cada carpeta, como los guarda la Drive de la Mac. La oculta no está en el índice.
cat >"$T/ids.tsv" <<EOF
$G/My Drive	0AAmiDriveAnaxxxxxxxx
$G/My Drive/Formaci${o_nfd}n	1FormacionIDxxxxxxxx
$G/My Drive/Formaci${o_nfd}n/UC1	1UC1IDxxxxxxxxxxxxxx
$G/My Drive/assets	1AssetsMiosxxxxxxxxx
$G/My Drive/.archivo/assets	1AssetsOcultosxxxxxx
$G/Shared drives/Equipo	0AEquipoIDxxxxxxxxxx
$G/Shared drives/Equipo/assets	1AssetsEquipoxxxxxxx
$G/Shared drives/Equipo/Informes	1InformesEquipoxxxxx
$G2/My Drive	0AAmiDriveOtraxxxxxxx
$G2/My Drive/Notas	1NotasOtraxxxxxxxxxx
EOF
: >"$T/vacio.tsv"
mkdir -p "$T/bin"
cat >"$T/bin/xattr" <<'EOF'
#!/bin/bash
# El xattr de macOS, de mentira: con -v -p <atributo> <rutas…>, «ruta: id» por cada ruta que tiene ID en $XATTR_IDS
# (líneas «ruta<TAB>id») y un error por las demás, con salida 1. Apunta en $XATTR_LOG cada ruta que le piden.
[ "$1" = -v ] && [ "$2" = -p ] && [ "$3" = 'com.google.drivefs.item-id#S' ] || { echo "xattr falso: $*" >&2; exit 2; }
shift 3
estado=0
for ruta in "$@"; do
    printf '%s\n' "$ruta" >>"$XATTR_LOG"
    id=$(awk -F '\t' -v r="$ruta" '$1 == r { print $2; exit }' "$XATTR_IDS")
    if [ -n "$id" ]; then
        printf '%s: %s\n' "$ruta" "$id"
    else
        printf 'xattr: %s: No such xattr: com.google.drivefs.item-id#S\n' "$ruta" >&2
        estado=1
    fi
done
exit $estado
EOF
chmod +x "$T/bin/xattr"

echo "== la nube de cada raíz (generate-dashboard.js)"
node "$R/generate-dashboard.js" >"$T/generar.log" 2>&1
esperar "por su ruta o por RUTAS_NUBE_<ID>; «ninguna» la quita" "gdrive gdrive gdrive dropbox onedrive onedrive - -" \
    "$(node -e 'console.log(JSON.parse(require("fs").readFileSync(process.argv[1], "utf8")).sections.map((s) => s.nube || "-").join(" "))' "$R/datos.json")"
contiene "avisa de un RUTAS_NUBE_ que no vale" 'RUTAS_NUBE_CASA="icloud"' "$(cat "$T/generar.log")"
esperar "las rutas de cada sistema" "gdrive gdrive gdrive dropbox dropbox onedrive onedrive -" "$(node -e '
    const { nubeDeRuta } = require(process.argv[1]);
    console.log(["/mnt/chromeos/GoogleDrive/MyDrive", "/Volumes/GoogleDrive/My Drive",
        "/Users/x/Library/CloudStorage/GoogleDrive-a@b.c/Shared drives/E", "/Users/x/Dropbox (Personal)/A", "/home/x/Dropbox",
        "/Users/x/Library/CloudStorage/OneDrive-Contoso/A", "/Users/x/OneDrive - Contoso", "/home/x/Drive"]
        .map((b) => nubeDeRuta(b) || "-").join(" "));' "$R/resolver.js")"

echo "== lo que se lee de cada URL, título y migas"
esperar "nube|tipo|id|ruta|cuenta de cada URL" "gdrive|carpeta|1UC1IDxxxxxxxxxxxxxx||
gdrive|carpeta|1UC1IDxxxxxxxxxxxxxx||1
gdrive|carpeta|1UC1IDxxxxxxxxxxxxxx||2
gdrive|raiz|||0
gdrive|otra|||
gdrive|otra|||
gdrive|otra|||
|otra|||
|otra|||
dropbox|carpeta||Proyecto Ñ/sub|
dropbox|raiz|||
dropbox|otra|||
onedrive|carpeta||Informes/2026|
onedrive|carpeta||Informes|
onedrive|carpeta|||
onedrive|raiz|||" "$(node -e '
    const { leerPista } = require(process.argv[1]);
    for (const url of [
        "https://drive.google.com/drive/folders/1UC1IDxxxxxxxxxxxxxx",
        "https://drive.google.com/drive/u/1/folders/1UC1IDxxxxxxxxxxxxxx?resourcekey=0-abc",
        "https://drive.google.com/open?id=1UC1IDxxxxxxxxxxxxxx&authuser=2",
        "https://drive.google.com/drive/u/0/my-drive",
        "https://drive.google.com/drive/recent",
        "https://drive.google.com/drive/search?q=x",
        "https://drive.google.com/file/d/1ArchivoIDxxxxxxxxxx/view",
        "http://drive.google.com/drive/folders/1UC1IDxxxxxxxxxxxxxx",
        "https://drive.google.com.example.org/drive/folders/1UC1IDxxxxxxxxxxxxxx",
        "https://www.dropbox.com/home/Proyecto%20%C3%91/sub?preview=a.pdf",
        "https://www.dropbox.com/home",
        "https://www.dropbox.com/scl/fi/abc/x.pdf",
        "https://contoso-my.sharepoint.com/personal/ana_contoso_com/_layouts/15/onedrive.aspx?id=%2Fpersonal%2Fana%5Fcontoso%5Fcom%2FDocuments%2FInformes%2F2026&view=0",
        "https://contoso.sharepoint.com/sites/Ventas/Shared%20Documents/Forms/AllItems.aspx?id=%2Fsites%2FVentas%2FShared%20Documents%2FInformes",
        "https://onedrive.live.com/?id=ABC123%21456&cid=ABC123",
        "https://onedrive.live.com/",
    ]) {
        const p = leerPista({ url });
        console.log([p.nube, p.tipo, p.id, (p.ruta || []).join("/"), p.cuenta].join("|"));
    }' "$R/resolver.js")"
esperar "el nombre del título, y las migas desde la última elipsis" "UC1|
My Drive|
Informes|
|
Fotos|
UC1|Formación/UC1" "$(node -e '
    const { leerPista } = require(process.argv[1]);
    const u = "https://drive.google.com/drive/folders/1UC1IDxxxxxxxxxxxxxx";
    for (const [titulo, migas] of [["UC1 - Google Drive"], ["My Drive – Google Drive"], ["Informes - OneDrive"], ["Google Drive"],
        ["Dropbox - Fotos"], ["", ["Mi unidad", "…", "Formación", "UC1"]]]) {
        const p = leerPista({ url: u, titulo, migas });
        console.log(p.nombre + "|" + p.migas.join("/"));
    }' "$R/resolver.js")"

puerto_libre() { node -e 'const s = require("net").createServer().listen(0, "127.0.0.1", () => { console.log(s.address().port); s.close(); })'; }
# Como pide Chrome desde una extensión (tests/servidor.sh).
ext=(-H 'Sec-Fetch-Site: none' -H 'Sec-Fetch-Mode: cors')
export XATTR_LOG="$T/xattr.log"
: >"$XATTR_LOG"
# servir <ids>: arranca el servidor con el xattr falso y esos IDs, y deja su dirección en $u.
servir() {
    local p
    p=$(puerto_libre)
    XATTR_IDS=$1 PATH="$T/bin:$PATH" RUTAS_PORT=$p node "$R/serve-dashboard.js" >>"$T/serve.log" 2>&1 &
    srv=$!
    u="http://127.0.0.1:$p"
    for _ in $(seq 100); do curl -fs "$u/health" >/dev/null 2>&1 && break; sleep 0.1; done
}
servir "$T/ids.tsv"
trap 'kill "$srv" 2>/dev/null; rm -rf "$T"' EXIT

# resolver <url> [título] [miga…]: «método|exacta|carpetas|motivo», con las carpetas sin «$T/» delante y en NFC.
resolver() {
    local args m
    args=(--get -s "${ext[@]}" --data-urlencode "url=$1" --data-urlencode "titulo=${2-}")
    if [ $# -gt 2 ]; then for m in "${@:3}"; do args+=(--data-urlencode "miga=$m"); done; fi
    curl "${args[@]}" "$u/api/ext/resolver" | T="$T" node -e '
        let s = "";
        process.stdin.on("data", (d) => (s += d)).on("end", () => {
            const r = JSON.parse(s), t = process.env.T + "/";
            const c = (r.carpetas || []).map((x) => (x.abs.startsWith(t) ? x.abs.slice(t.length) : x.abs).normalize("NFC"));
            console.log([r.metodo || "-", r.exacta ? "exacta" : "-", c.join(",") || "-", r.motivo || "-"].join("|"));
        });'
}
ga="CloudStorage/GoogleDrive-ana@example.com"
go="CloudStorage/GoogleDrive-otra@example.com"
dr="https://drive.google.com/drive/folders"

echo "== Google Drive con los IDs de la carpeta (la Mac)"
esperar "por el ID, con el nombre de la pestaña" "id|exacta|$ga/My Drive/Formación/UC1|-" \
    "$(resolver "$dr/1UC1IDxxxxxxxxxxxxxx" "UC1 - Google Drive")"
esperar "el nombre en NFC encuentra la carpeta en NFD" "id|exacta|$ga/My Drive/Formación|-" \
    "$(resolver "$dr/1FormacionIDxxxxxxxx" "Formación - Google Drive")"
esperar "y devuelve su ruta tal cual está en el índice (en NFD)" "$G/My Drive/Formaci${o_nfd}n" \
    "$(curl --get -s "${ext[@]}" --data-urlencode "url=$dr/1FormacionIDxxxxxxxx" \
        --data-urlencode "titulo=Formación - Google Drive" "$u/api/ext/resolver" |
        node -e 'let s = ""; process.stdin.on("data", (d) => (s += d)).on("end", () => console.log(JSON.parse(s).carpetas[0].abs))')"
esperar "con el título de otra carpeta, también (lee todo el índice)" "id|exacta|$ga/My Drive/Formación/UC1|-" \
    "$(resolver "$dr/1UC1IDxxxxxxxxxxxxxx" "Otra cosa - Google Drive")"
esperar "y sin título" "id|exacta|$ga/My Drive/Formación/UC1|-" "$(resolver "$dr/1UC1IDxxxxxxxxxxxxxx")"
esperar "la raíz de una unidad compartida" "id|exacta|$ga/Shared drives/Equipo|-" \
    "$(resolver "$dr/0AEquipoIDxxxxxxxxxx" "Equipo - Google Drive")"
esperar "de dos carpetas con el mismo nombre, la suya" "id|exacta|$ga/Shared drives/Equipo/assets|-" \
    "$(resolver "$dr/1AssetsEquipoxxxxxxx" "assets - Google Drive")"
esperar "una que no está en el índice: no encontrada, sin adivinar por el nombre" "id|-|-|no-encontrada" \
    "$(resolver "$dr/1AssetsOcultosxxxxxx" "assets - Google Drive")"
esperar "un ID que no es de nadie, igual" "id|-|-|no-encontrada" "$(resolver "$dr/1NoExisteXXXXXXXXXXX" "UC1 - Google Drive")"
esperar "My Drive, con dos cuentas: las dos, y elige el usuario" "raiz|-|$ga/My Drive,$go/My Drive|-" \
    "$(resolver "https://drive.google.com/drive/u/0/my-drive" "My Drive - Google Drive")"
esperar "con el número de la sesión, para recordar la elección" "1 equipo" \
    "$(curl --get -s "${ext[@]}" --data-urlencode "url=https://drive.google.com/drive/u/1/folders/1AssetsEquipoxxxxxxx" \
        "$u/api/ext/resolver" | node -e 'let s = ""; process.stdin.on("data", (d) => (s += d)).on("end", () => { const r = JSON.parse(s); console.log(r.cuenta + " " + r.carpetas[0].seccion); })')"
esperar "una página que no es una carpeta" "-|-|-|no-es-carpeta" "$(resolver "https://drive.google.com/drive/recent" "Recentes - Google Drive")"
esperar "una web que no es una nube" "-|-|-|no-es-nube" "$(resolver "https://example.org/drive/folders/1UC1IDxxxxxxxxxxxxxx" "UC1")"

echo "== la caché de los IDs dura lo que el índice"
antes=$(wc -l <"$XATTR_LOG")
resolver "$dr/1NoExisteXXXXXXXXXXX" >/dev/null
esperar "repetir no vuelve a leer los IDs" "$antes" "$(wc -l <"$XATTR_LOG")"
node "$R/generate-dashboard.js" >/dev/null 2>&1
resolver "$dr/1NoExisteXXXXXXXXXXX" >/dev/null
esperar "con el índice nuevo, sí" "sí" "$([ "$(wc -l <"$XATTR_LOG")" -gt "$antes" ] && echo sí || echo no)"

echo "== xattr solo recibe carpetas de Google Drive del índice"
resolver "$dr/1NoExisteXXXXXXXXXXX" "/etc/passwd - Google Drive" "/etc" "passwd" >/dev/null
esperar "ninguna de otra nube, de otra raíz ni de la petición" "" \
    "$(awk -v a="$G/" -v b="$G2/" 'index($0, a) != 1 && index($0, b) != 1' "$XATTR_LOG")"
no_contiene "ni la carpeta que no está en el índice" ".archivo" "$(cat "$XATTR_LOG")"

echo "== Dropbox y OneDrive: la ruta de la URL"
esperar "Dropbox, con espacios y tildes" "ruta|-|CloudStorage/Dropbox/Proyecto Ñ/sub|-" \
    "$(resolver "https://www.dropbox.com/home/Proyecto%20%C3%91/sub?preview=a.pdf")"
esperar "la de la raíz, no otra del mismo nombre más abajo" "ruta|-|CloudStorage/Dropbox/Fotos|-" \
    "$(resolver "https://www.dropbox.com/home/Fotos")"
esperar "y la de abajo, por su ruta" "ruta|-|CloudStorage/Dropbox/Viajes/Fotos|-" "$(resolver "https://www.dropbox.com/home/Viajes/Fotos")"
esperar "la raíz de Dropbox" "raiz|-|CloudStorage/Dropbox|-" "$(resolver "https://www.dropbox.com/home" "Dropbox")"
esperar "una ruta que no está: no encontrada, sin buscar por el nombre" "ruta|-|-|no-encontrada" \
    "$(resolver "https://www.dropbox.com/home/No%20existe/Fotos" "Fotos - Dropbox")"
esperar "otra del mismo nombre con otro padre no vale: no encontrada" "ruta|-|-|no-encontrada" \
    "$(resolver "https://www.dropbox.com/home/sub" "sub - Dropbox")"
esperar "una de dentro que se llama como la nube no la confunde" "ruta|-|CloudStorage/Dropbox/Dropbox Paper/Notas|-" \
    "$(resolver "https://www.dropbox.com/home/Dropbox%20Paper/Notas")"
esperar "«..» en un nombre no sale del índice" "ruta|-|-|no-encontrada" "$(resolver "https://www.dropbox.com/home/..%2F..%2Fetc")"
esperar "y en la ruta, la URL ya lo resuelve: otra página" "-|-|-|no-es-carpeta" "$(resolver "https://www.dropbox.com/home/../../etc")"
esperar "OneDrive de empresa (la ruta va en «id»)" "ruta|-|CloudStorage/OneDrive-Contoso/Informes/2026|-" \
    "$(resolver "https://contoso-my.sharepoint.com/personal/ana_contoso_com/_layouts/15/onedrive.aspx?id=%2Fpersonal%2Fana%5Fcontoso%5Fcom%2FDocuments%2FInformes%2F2026&view=0")"
esperar "SharePoint, en una raíz con RUTAS_NUBE_" "ruta|-|nube rara/Docs|-" \
    "$(resolver "https://contoso.sharepoint.com/sites/Ventas/Shared%20Documents/Forms/AllItems.aspx?id=%2Fsites%2FVentas%2FShared%20Documents%2FDocs")"
esperar "OneDrive de empresa, otra del mismo nombre con otro padre no vale" "ruta|-|-|no-encontrada" \
    "$(resolver "https://contoso-my.sharepoint.com/personal/ana_contoso_com/_layouts/15/onedrive.aspx?id=%2Fpersonal%2Fana%5Fcontoso%5Fcom%2FDocuments%2F2026")"
esperar "con RUTAS_NUBE_, una que cuelga de la raíz más hondo que la URL tampoco" "ruta|-|-|no-encontrada" \
    "$(resolver "https://contoso.sharepoint.com/sites/Ventas/Shared%20Documents/Forms/AllItems.aspx?id=%2Fsites%2FVentas%2FShared%20Documents%2FActas")"
esperar "y la que encaja, sí" "ruta|-|nube rara/Docs/Actas|-" \
    "$(resolver "https://contoso.sharepoint.com/sites/Ventas/Shared%20Documents/Forms/AllItems.aspx?id=%2Fsites%2FVentas%2FShared%20Documents%2FDocs%2FActas")"
esperar "OneDrive personal (ID opaco), por el título" "titulo|-|CloudStorage/OneDrive-Contoso/Informes|-" \
    "$(resolver "https://onedrive.live.com/?id=ABC123%21456&cid=ABC123" "Informes - OneDrive")"
esperar "la raíz de OneDrive" "raiz|-|CloudStorage/OneDrive-Contoso|-" "$(resolver "https://onedrive.live.com/" "Mis archivos - OneDrive")"

echo "== límites"
largo=$(node -e 'console.log("https://drive.google.com/drive/folders/" + "x".repeat(5000))')
esperar "una URL de más de 4096 caracteres → 400" "400" \
    "$(curl --get -s -o /dev/null -w '%{http_code}' "${ext[@]}" --data-urlencode "url=$largo" "$u/api/ext/resolver")"

kill "$srv" 2>/dev/null
wait "$srv" 2>/dev/null

echo "== Google Drive sin IDs (ChromeOS): por las migas y el nombre"
servir "$T/vacio.tsv"
trap 'kill "$srv" 2>/dev/null; rm -rf "$T"' EXIT
esperar "por las migas" "migas|-|$ga/My Drive/Formación/UC1|-" \
    "$(resolver "$dr/1UC1IDxxxxxxxxxxxxxx" "UC1 - Google Drive" "My Drive" "Formación" "UC1")"
esperar "con la primera en otro idioma y una elipsis" "migas|-|$ga/My Drive/Formación/UC1|-" \
    "$(resolver "$dr/1UC1IDxxxxxxxxxxxxxx" "UC1 - Google Drive" "Mi unidad" "…" "Formación" "UC1")"
esperar "las migas deshacen el empate de nombres" "migas|-|$ga/Shared drives/Equipo/assets|-" \
    "$(resolver "$dr/1AssetsEquipoxxxxxxx" "assets - Google Drive" "Shared drives" "Equipo" "assets")"
esperar "si su padre no está en el índice, no encontrada" "migas|-|-|no-encontrada" \
    "$(resolver "$dr/1AssetsOcultosxxxxxx" "assets - Google Drive" "My Drive" ".archivo" "assets")"
esperar "solo con el título, las dos del mismo nombre" "titulo|-|$ga/My Drive/assets,$ga/Shared drives/Equipo/assets|-" \
    "$(resolver "$dr/1AssetsEquipoxxxxxxx" "assets - Google Drive")"
kill "$srv" 2>/dev/null
wait "$srv" 2>/dev/null

echo "== una Unidad compartida montada con un número, «Norte (1)» (la web dice «Norte»)"
# Google Drive añade « (1)» al nombre local de la segunda Unidad que se llama igual, y lo deja aunque la otra ya no esté.
# unidad <índice> <ids> <id de la página> <título> [miga…]: las carpetas, sin la de Google Drive delante, o el motivo.
CR="/mnt/chromeos/GoogleDrive"
MAC="/x/CloudStorage/GoogleDrive-ana@example.com"
printf '{"sections": [{"id": "md", "base": "%s", "nube": "gdrive", "roots": ["Norte", "Sur (1)"], "folders": [{"abs": "%s"}]},
    {"id": "sd", "base": "%s", "nube": "gdrive", "roots": ["Norte (1)", "Este", "Este (1)"], "folders": [{"abs": "%s"}, {"abs": "%s"}, {"abs": "%s"}, {"abs": "%s"}, {"abs": "%s"}]}]}\n' \
    "$CR/MyDrive" "$CR/MyDrive/Norte/actas" "$CR/SharedDrives" "$CR/SharedDrives/Norte (1)/planos" "$CR/SharedDrives/Norte (1)/actas" "$CR/SharedDrives/Norte (1)/actas/Copia (1)" \
    "$CR/SharedDrives/Este/fotos" "$CR/SharedDrives/Este (1)/fotos" >"$T/datos-unidades.json"
printf '{"sections": [{"id": "md", "base": "%s", "nube": "gdrive", "roots": ["Norte"], "folders": []},
    {"id": "n", "base": "%s", "nube": "gdrive", "roots": ["actas"], "folders": []}]}\n' \
    "$MAC/O meu disco" "$MAC/Discos partilhados/Norte (1)" >"$T/datos-unidades-mac.json"
printf '%s\t%s\n' "$MAC/O meu disco/Norte" 1NorteMioxxxxxxxxxxx "$MAC/Discos partilhados/Norte (1)/actas" 1ActasNortexxxxxxxxx >"$T/ids-mac.tsv"
{ cat "$T/ids-mac.tsv"; printf '%s\t%s\n' "$MAC/Discos partilhados/Norte (1)" 0AOtraUnidadxxUk9PVA; } >"$T/ids-mac-otra.tsv"
unidad() {
    XATTR_IDS=$2 PATH="$T/bin:$PATH" node -e '
        const [, resolver, archivo, id, titulo, ...migas] = process.argv;
        require(resolver).crearResolutor({ archivo }).resolver({ url: "https://drive.google.com/drive/folders/" + id, titulo: titulo + " - Google Drive", migas })
            .then((r) => console.log(r.carpetas.map((c) => c.abs.replace(/^.*\/GoogleDrive[^/]*\//, "")).join(",") || r.motivo));' \
        "$R/resolver.js" "$T/$1" "${@:3}"
}
nada="$T/vacio.tsv"
esperar "su raíz, y no la carpeta de My Drive que se llama igual" "SharedDrives/Norte (1)" \
    "$(unidad datos-unidades.json "$nada" 0ANorteIDxxxxxUk9PVA Norte "Unidades compartidas" Norte)"
esperar "también sin migas" "SharedDrives/Norte (1)" "$(unidad datos-unidades.json "$nada" 0ANorteIDxxxxxUk9PVA Norte)"
esperar "una carpeta de dentro" "SharedDrives/Norte (1)/planos" \
    "$(unidad datos-unidades.json "$nada" 1PlanosNortexxxxxxxx planos "Unidades compartidas" Norte planos)"
esperar "si My Drive tiene otra con el mismo padre, las dos, y elige el usuario" "MyDrive/Norte/actas,SharedDrives/Norte (1)/actas" \
    "$(unidad datos-unidades.json "$nada" 1ActasNortexxxxxxxxx actas "Unidades compartidas" Norte actas)"
esperar "la carpeta de My Drive que se llama igual, en su página" "MyDrive/Norte" \
    "$(unidad datos-unidades.json "$nada" 1NorteMioxxxxxxxxxxx Norte "Mi unidad" Norte)"
esperar "dos Unidades que se llaman igual: las dos, y elige el usuario" "SharedDrives/Este,SharedDrives/Este (1)" \
    "$(unidad datos-unidades.json "$nada" 0AEsteIDxxxxxxUk9PVA Este "Unidades compartidas" Este)"
esperar "y una carpeta que está en las dos, también" "SharedDrives/Este/fotos,SharedDrives/Este (1)/fotos" \
    "$(unidad datos-unidades.json "$nada" 1FotosEstexxxxxxxxxx fotos "Unidades compartidas" Este fotos)"
esperar "una Unidad sin montar: no encontrada, sin dar la de My Drive" "no-encontrada" \
    "$(unidad datos-unidades.json "$nada" 0ASurIDxxxxxxxUk9PVA Sur "Unidades compartidas" Sur)"
esperar "el número solo se quita a una Unidad: «Copia» no es «Copia (1)»" "no-encontrada" \
    "$(unidad datos-unidades.json "$nada" 1CopiaIDxxxxxxxxxxxx Copia "Unidades compartidas" Norte actas Copia)"
esperar "y con su número en la web, sí" "SharedDrives/Norte (1)/actas/Copia (1)" \
    "$(unidad datos-unidades.json "$nada" 1CopiaIDxxxxxxxxxxxx "Copia (1)" "Unidades compartidas" Norte actas "Copia (1)")"
esperar "en la Mac, si la raíz de la Unidad no tiene ID" "Discos partilhados/Norte (1)" \
    "$(unidad datos-unidades-mac.json "$T/ids-mac.tsv" 0ANorteIDxxxxxUk9PVA Norte "Discos partilhados" Norte)"
esperar "y si tiene otro ID, no es esa" "no-encontrada" \
    "$(unidad datos-unidades-mac.json "$T/ids-mac-otra.tsv" 0ANorteIDxxxxxUk9PVA Norte "Discos partilhados" Norte)"

echo "== una nube sin raíces"
printf '{"sections": [{"id": "md", "base": "%s", "nube": "dropbox", "roots": [], "folders": []}]}\n' "$NUBE/Dropbox" >"$T/datos-solo-dropbox.json"
esperar "Google Drive, sin raíces de Google Drive" "sin-raices" "$(node -e '
    const { crearResolutor } = require(process.argv[1]);
    crearResolutor({ archivo: process.argv[2] }).resolver({ url: "https://drive.google.com/drive/folders/1UC1IDxxxxxxxxxxxxxx" })
        .then((r) => console.log(r.motivo));' "$R/resolver.js" "$T/datos-solo-dropbox.json")"

echo "== una biblioteca de SharePoint sincronizada (OneDrive-SharedLibraries-…)"
sl="/x/CloudStorage/OneDrive-SharedLibraries-Contoso"
printf '{"sections": [{"id": "sl", "base": "%s", "nube": "onedrive", "roots": ["Ventas - Documentos"], "folders": [{"abs": "%s"}, {"abs": "%s"}]}]}\n' \
    "$sl" "$sl/Ventas - Documentos/Actas" "$sl/Ventas - Documentos/Otra/Actas" >"$T/datos-biblioteca.json"
esperar "su ruta cuenta desde la carpeta de la biblioteca, que la URL no nombra" "$sl/Ventas - Documentos/Actas" "$(node -e '
    const { crearResolutor } = require(process.argv[1]);
    crearResolutor({ archivo: process.argv[2] }).resolver({ url: process.argv[3] })
        .then((r) => console.log(r.carpetas.map((c) => c.abs).join(",") || r.motivo));' "$R/resolver.js" "$T/datos-biblioteca.json" \
    "https://contoso.sharepoint.com/sites/Ventas/Shared%20Documents/Forms/AllItems.aspx?id=%2Fsites%2FVentas%2FShared%20Documents%2FActas")"

resumen
