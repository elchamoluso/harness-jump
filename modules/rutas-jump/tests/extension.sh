#!/usr/bin/env bash
# tests/extension.sh — la extensión de Chrome (extension/): el manifest y sus permisos exactos, la key, los iconos, los
# tres idiomas, que no traiga nada de fuera ni pinte HTML, que el comando salga de la misma fuente que el panel del
# 7777, la regla de los toggles `warn`, lo que saca de una página, las copias de la marca y el empaquetado. Sin red ni
# Chrome: node, openssl y python3.
. "$(dirname "$(readlink -f "$0")")/comun.sh"
E="$R/extension"
# jm <expresión>: la expresión de JavaScript sobre el manifest (m), en JSON.
jm() { node -e 'const m = JSON.parse(require("fs").readFileSync(process.argv[1], "utf8")); console.log(JSON.stringify(eval(process.argv[2])))' "$E/manifest.json" "$1"; }

echo "== manifest.json"
esperar "MV3" "3" "$(jm m.manifest_version)"
esperar "nombre y descripción, traducidos" '["__MSG_nombre__","__MSG_descripcion__","en"]' "$(jm '[m.name, m.description, m.default_locale]')"
esperar "permisos fijos: sidePanel, storage y scripting (sin tabs)" '["sidePanel","storage","scripting"]' "$(jm m.permissions)"
esperar "hosts fijos: Google Drive y este equipo" '["https://drive.google.com/*","http://127.0.0.1/*","http://localhost/*"]' \
    "$(jm m.host_permissions)"
esperar "opcionales: Dropbox, OneDrive y SharePoint" \
    '["https://www.dropbox.com/*","https://onedrive.live.com/*","https://*.sharepoint.com/*"]' "$(jm m.optional_host_permissions)"
esperar "el botón entra solo en Drive; los demás, al dar su permiso (fondo.js)" \
    '[{"matches":["https://drive.google.com/*"],"js":["en-pagina.js"],"run_at":"document_idle"}]' "$(jm m.content_scripts)"
esperar "el service worker es un módulo" '{"service_worker":"fondo.js","type":"module"}' "$(jm m.background)"
esperar "panel lateral y opciones" '["panel.html","opciones.html"]' "$(jm '[m.side_panel.default_path, m.options_ui.page]')"
esperar "sin CSP propia (la de MV3: ni eval ni código de fuera)" "undefined" "$(jm m.content_security_policy)"
esperar "sin web_accessible_resources: ninguna web carga nada de la extensión" "undefined" "$(jm m.web_accessible_resources)"
esperar "sin externally_connectable: ninguna web le habla" "undefined" "$(jm m.externally_connectable)"
for f in $(node -e 'const m = JSON.parse(require("fs").readFileSync(process.argv[1], "utf8"));
        const r = [...Object.values(m.icons), ...Object.values(m.action.default_icon), m.side_panel.default_path,
            m.background.service_worker, m.options_ui.page, ...m.content_scripts.flatMap((c) => [...(c.js || []), ...(c.css || [])])];
        console.log([...new Set(r)].join("\n"))' "$E/manifest.json"); do
    esperar "existe $f" "sí" "$([ -s "$E/$f" ] && echo sí || echo no)"
done

echo "== la key: el mismo ID en todos los equipos"
clave=$(jm m.key | tr -d '"')
esperar "es una clave pública RSA (DER en base64)" "ok" \
    "$(printf '%s' "$clave" | openssl base64 -d -A | openssl pkey -pubin -inform DER -noout 2>/dev/null && echo ok)"
# Como lo calcula Chrome: los 16 primeros bytes del SHA-256 de la clave, en hexadecimal escrito con las letras a-p.
id=$(printf '%s' "$clave" | openssl base64 -d -A | openssl dgst -sha256 -binary | od -An -tx1 | tr -d ' \n' | cut -c1-32 |
    tr '0-9a-f' 'a-p')
contiene "su ID ($id) es el que dice extension/AGENTS.md" "$id" "$(cat "$E/AGENTS.md")"

echo "== iconos"
for s in 16 32 48 128; do
    esperar "icon-$s.png es un PNG de ${s}x$s" "PNG ${s}x$s" "$(node -e 'const b = require("fs").readFileSync(process.argv[1]);
        console.log(b.toString("latin1", 1, 4) + " " + b.readUInt32BE(16) + "x" + b.readUInt32BE(20))' "$E/iconos/icon-$s.png")"
done

echo "== los tres idiomas"
esperar "en, es y pt_PT, con las mismas claves y los mismos marcadores; y existe toda clave que se usa" "" "$(node -e '
const fs = require("fs"), path = require("path");
const E = process.argv[1], L = ["en", "es", "pt_PT"];
const loc = Object.fromEntries(L.map((l) => [l, JSON.parse(fs.readFileSync(path.join(E, "_locales", l, "messages.json"), "utf8"))]));
const mal = [];
const claves = Object.keys(loc.en).sort().join();
for (const l of L) if (Object.keys(loc[l]).sort().join() !== claves) mal.push(l + ": otras claves");
for (const l of L) for (const [k, v] of Object.entries(loc[l])) {
    const usados = [...new Set((v.message.match(/\$([A-Za-z0-9_]+)\$/g) || []).map((x) => x.slice(1, -1).toLowerCase()))].sort().join();
    const declarados = Object.keys(v.placeholders || {}).sort().join();
    if (usados !== declarados) mal.push(`${l}/${k}: marcadores ${usados || "-"} ≠ ${declarados || "-"}`);
    if (declarados !== Object.keys(loc.en[k].placeholders || {}).sort().join()) mal.push(`${l}/${k}: otros marcadores que en`);
    if (!v.message.trim()) mal.push(`${l}/${k}: vacío`);
}
// Las claves que se usan: las literales del código y de las páginas, y las que se arman con un prefijo, por cada valor
// que pueden tomar.
const usadas = new Set();
const leer = (f) => fs.readFileSync(path.join(E, f), "utf8");
const codigo = ["manifest.json", "panel.html", "opciones.html", "panel.js", "fondo.js", "en-pagina.js", "opciones.js",
    ...fs.readdirSync(path.join(E, "lib")).map((f) => "lib/" + f)];
for (const f of codigo) {
    const s = leer(f);
    for (const re of [/__MSG_(\w+)__/g, /\bt\(\s*["\x27](\w+)["\x27]\s*[,)]/g, /\bmsg\(\s*["\x27](\w+)["\x27]\s*[,)]/g,
        /getMessage\(\s*["\x27](\w+)["\x27]\s*[,)]/g, /data-i18n(?:-[a-z]+)?="(\w+)"/g, /["\x27](boton_pagina_\w+)["\x27]/g]) {
        for (const m of s.matchAll(re)) usadas.add(m[1]);
    }
}
const estados = ["apagado", "antiguo", "origen", "error"];
for (const e of estados) for (const k of [`estado_${e}`, `vacio_${e}_titulo`, `vacio_${e}_texto`, `boton_pagina_${e}`]) usadas.add(k);
for (const v of ["carpeta", "buscar", "favoritos", "comandos"]) usadas.add("vista_" + v);
for (const n of ["gdrive", "dropbox", "onedrive"]) usadas.add("nube_" + n);
const { clis } = JSON.parse(fs.readFileSync(path.join(E, "..", "launchers.json"), "utf8"));
for (const c of clis) {
    for (const m of c.modos || []) { usadas.add("modo_" + m.id); usadas.add("accion_" + m.id); }
    for (const t of c.toggles || []) if (!loc.en[`toggle_${c.id}_${t.id}`]) usadas.add("toggle_" + t.id);
}
for (const k of usadas) if (!loc.en[k]) mal.push("falta " + k);
console.log(mal.join("\n"));
' "$E")"

echo "== nada de fuera, nada de HTML"
esperar "ni innerHTML, outerHTML, insertAdjacentHTML, document.write, eval ni new Function" "" \
    "$(cd "$E" && grep -nE 'innerHTML|outerHTML|insertAdjacentHTML|document\.write|\beval\(|new Function' ./*.js lib/*.js)"
esperar "ninguna URL de fuera: solo este equipo y las nubes del manifest" "" \
    "$(cd "$E" && grep -noE "https?://[^'\"\` )]+" ./*.js lib/*.js ./*.html ./*.css |
        grep -vE ':https?://(127\.0\.0\.1|localhost|\$\{host\}|drive\.google\.com|(www\.)?dropbox\.com|onedrive\.live\.com|\*\.sharepoint\.com|www\.w3\.org/2000/svg)([/:*]|$)')"
esperar "ni scripts, ni hojas, ni @import de fuera en las páginas y estilos" "" \
    "$(cd "$E" && grep -nE '<script[^>]+src="https?:|<link[^>]+href="https?:|@import' ./*.html ./*.css)"
esperar "en-pagina.js es un script clásico (un content script no puede ser un módulo)" "" \
    "$(grep -nE '^[[:space:]]*(import|export)[[:space:]{*]' "$E/en-pagina.js")"
esperar "lib/rutas.js y lib/pagina.js, puras: sin imports ni chrome.*" "" \
    "$(cd "$E" && grep -nE '^[[:space:]]*import[[:space:]]|chrome\.' lib/rutas.js lib/pagina.js | grep -vE '^[^:]+:[0-9]+:[[:space:]]*//')"
esperar "nunca ejecuta nada ni fuerza la bóveda" "" \
    "$(cd "$E" && grep -nE 'LLAVE_PIN|--force|chrome\.(debugger|nativeMessaging)|connectNative' ./*.js lib/*.js ./*.html _locales/*/messages.json)"

echo "== una sola fuente para el comando"
esperar "src/data.js lo toma de extension/lib/rutas.js" "sí" \
    "$(grep -q "from '../extension/lib/rutas.js'" "$R/src/data.js" && echo sí || echo no)"
esperar "y ni src/data.js ni src/launcher.js lo vuelven a definir" "" \
    "$(grep -nE 'function (shellQuote|cdCommand|buildCommand|ambitoPendiente|seccionDe|filterFolders|filterCommands|leerPrefs|prefsAGuardar)\b' \
        "$R/src/data.js" "$R/src/launcher.js")"
esperar "src/launcher.js guarda con leerPrefs y prefsAGuardar de la lib" "sí" \
    "$(grep -q "import { leerPrefs, prefsAGuardar } from '../extension/lib/rutas.js'" "$R/src/launcher.js" && echo sí || echo no)"
esperar "el panel lateral y el botón usan buildCommand de la lib" "2" \
    "$(cd "$E" && grep -lE "import \{[^}]*buildCommand[^}]*\} from './lib/rutas.js'" panel.js fondo.js | wc -l | tr -d ' ')"
esperar "y los dos saben si el agente está instalado con cliInstalada de la lib (el panel, también con sinComando)" "panel.js fondo.js" \
    "$(cd "$E" && for f in panel.js fondo.js; do grep -qE "import \{[^}]*cliInstalada[^}]*\} from './lib/rutas.js'" "$f" && echo "$f"; done | tr '\n' ' ' | sed 's/ $//')"
esperar "y el panel pinta en gris con sinComando" "sí" \
    "$(cd "$E" && grep -qE "import \{[^}]*sinComando[^}]*\} from './lib/rutas.js'" panel.js && echo sí || echo no)"

echo "== los toggles warn, solo en memoria (chrome.storage.session)"
esperar "lo que se guarda en disco y lo que vuelve tras cerrar el navegador" \
    'local ["opus"] · sesión ["skip"] · leído opus,skip · cerrado opus,skip · apagado en sesión opus · cerrado otra vez opus,skip · local codex ["search"]' \
    "$(cd "$E" && node --input-type=module -e '
import fs from "node:fs";
const area = () => { const d = {}; return { d, async get(k) { const o = {}; for (const x of [].concat(k)) if (x in d) o[x] = structuredClone(d[x]); return o; },
    async set(o) { Object.assign(d, structuredClone(o)); } }; };
globalThis.chrome = { storage: { local: area(), session: area() } };
const { leerPreferencias, guardarPreferencias } = await import("./lib/estado.js");
const { clis } = JSON.parse(fs.readFileSync("../launchers.json", "utf8"));
const lista = (p) => [...p.claude.toggles].sort().join(",");
const r = [];
let { prefs } = await leerPreferencias(clis);
prefs.claude.toggles = ["skip", "opus"];
prefs.codex.toggles = ["search"];
await guardarPreferencias(prefs, "claude", clis);
r.push("local " + JSON.stringify(chrome.storage.local.d.prefs.claude.toggles));
r.push("sesión " + JSON.stringify(chrome.storage.session.d.warn.claude));
r.push("leído " + lista((await leerPreferencias(clis)).prefs));
chrome.storage.session.d = {}; chrome.storage.session = area();
r.push("cerrado " + lista((await leerPreferencias(clis)).prefs));
({ prefs } = await leerPreferencias(clis));
prefs.claude.toggles = ["opus"];
await guardarPreferencias(prefs, "claude", clis);
r.push("apagado en sesión " + lista((await leerPreferencias(clis)).prefs));
chrome.storage.session = area();
r.push("cerrado otra vez " + lista((await leerPreferencias(clis)).prefs));
r.push("local codex " + JSON.stringify(chrome.storage.local.d.prefs.codex.toggles));
console.log(r.join(" · "));
')"

echo "== el agente por defecto: el guardado si está instalado; si no, el primero que lo está"
esperar "sin nada guardado · el guardado · el guardado ya no está · no hay ninguno" "codex · claude · agy · claude" \
    "$(cd "$E" && node --input-type=module -e '
import fs from "node:fs";
const area = () => { const d = {}; return { d, async get(k) { const o = {}; for (const x of [].concat(k)) if (x in d) o[x] = structuredClone(d[x]); return o; },
    async set(o) { Object.assign(d, structuredClone(o)); } }; };
globalThis.chrome = { storage: { local: area(), session: area() } };
const { leerPreferencias, guardarPreferencias } = await import("./lib/estado.js");
const { clis } = JSON.parse(fs.readFileSync("../launchers.json", "utf8"));
const con = (...ids) => clis.map((c) => ({ ...c, instalada: ids.includes(c.id) }));
const r = [];
r.push((await leerPreferencias(con("codex"))).cli.id);
const { prefs } = await leerPreferencias(con("claude", "codex"));
await guardarPreferencias(prefs, "claude", clis);
r.push((await leerPreferencias(con("claude", "codex"))).cli.id);
r.push((await leerPreferencias(con("agy"))).cli.id);
r.push((await leerPreferencias(con())).cli.id);
console.log(r.join(" · "));
')"

echo "== lo que saca de una página (lib/pagina.js)"
esperar "la nube de cada URL" "gdrive dropbox onedrive onedrive - - -" "$(cd "$E" && node --input-type=module -e '
import { nubeDeUrl } from "./lib/pagina.js";
console.log(["https://drive.google.com/drive/folders/1abcdefghijk", "https://www.dropbox.com/home/A", "https://onedrive.live.com/?id=X",
    "https://contoso-my.sharepoint.com/personal/a/Documents", "http://drive.google.com/drive/folders/1abcdefghijk",
    "https://drive.google.com.evil.example/folders/1abcdefghijk", "no es una url"].map((u) => nubeDeUrl(u) || "-").join(" "))')"
esperar "la clave para recordar tu elección (My Drive, una por cuenta)" \
    "gdrive:1AbCdEfGhIjK|gdrive:1XyZxYzXyZ|-|gdrive:my-drive:1|gdrive:my-drive:2|gdrive:my-drive:0|-|dropbox:/home/Proyecto Ñ/sub|onedrive:onedrive.live.com:ABC!123|onedrive:contoso.sharepoint.com:titulo:Informes|-" \
    "$(cd "$E" && node --input-type=module -e '
import { clavePagina } from "./lib/pagina.js";
console.log([["https://drive.google.com/drive/u/1/folders/1AbCdEfGhIjK?usp=sharing", "x"], ["https://drive.google.com/open?id=1XyZxYzXyZ"],
    ["https://drive.google.com/drive/recent"], ["https://drive.google.com/drive/u/1/my-drive?authuser=0"],
    ["https://drive.google.com/drive/my-drive?authuser=2"], ["https://drive.google.com/drive/my-drive"],
    ["https://drive.google.com/drive/my-drive?authuser=ana%40example.com"], ["https://www.dropbox.com/home/Proyecto%20%C3%91/sub"],
    ["https://onedrive.live.com/?id=ABC%21123&cid=9"], ["https://contoso.sharepoint.com/sites/x/Shared%20Documents/Forms/AllItems.aspx", "Informes"],
    ["https://example.com/folders/1AbCdEfGhIjK"]].map(([u, t]) => clavePagina(u, t) || "-").join("|"))')"
esperar "el comando en trozos: los toggles aparte, los warn en ámbar; juntos, el comando entero" \
    "texto:cd '/a b/--model opus' && claude |warn:--dangerously-skip-permissions|texto: |flag:--model opus|=igual" \
    "$(cd "$E" && node --input-type=module -e '
import { trozosComando } from "./lib/pagina.js";
const cli = { toggles: [{ id: "skip", args: "--dangerously-skip-permissions", warn: true }, { id: "opus", args: "--model opus" }] };
const c = "cd \x27/a b/--model opus\x27 && claude --dangerously-skip-permissions --model opus";
const t = trozosComando(c, cli, ["skip", "opus"]);
console.log(t.map((x) => x.tipo + ":" + x.texto).join("|") + "|=" + (t.map((x) => x.texto).join("") === c ? "igual" : "distinto"));')"

echo "== las copias de la marca (marca-extension.sh)"
esperar "están al día con design/" "0" "$(bash "$modulo/marca-extension.sh" --comprobar >/dev/null 2>&1; echo $?)"

echo "== el empaquetado (empaquetar-extension.py)"
python3 -I "$R/empaquetar-extension.py" --salida "$T/dist" >/dev/null
zip="$T/dist/rutas-jump-extension-$(jm m.version | tr -d '"').zip"
esperar "deja el zip con la versión del manifest" "sí" "$([ -s "$zip" ] && echo sí || echo no)"
esperar "sin key, sin lo de personas y herramientas ni ocultos, y con todo lo que nombra el manifest" "" "$(python3 -I - "$zip" <<'EOF'
import json, sys, zipfile
z = zipfile.ZipFile(sys.argv[1])
n = set(z.namelist())
m = json.loads(z.read("manifest.json"))
mal = []
if "key" in m:
    mal.append("lleva key")
mal += [f"lleva {x}" for x in sorted(n) if x.split("/")[-1] in ("AGENTS.md", "CLAUDE.md", "README.md", "package.json")
        or any(p.startswith(".") for p in x.split("/"))]
nombrados = [*m["icons"].values(), m["side_panel"]["default_path"], m["background"]["service_worker"], m["options_ui"]["page"],
             *[f for c in m["content_scripts"] for f in c.get("js", []) + c.get("css", [])],
             *[f"_locales/{l}/messages.json" for l in ("en", "es", "pt_PT")]]
mal += [f"falta {f}" for f in nombrados if f not in n]
print("\n".join(mal))
EOF
)"

resumen
