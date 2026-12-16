#!/usr/bin/env node
/*
 * generate-dashboard.js — Escanea varias raíces (My Drive · Unidades Compartidas · home…)
 * + parsea los aliases cd-* y genera un dashboard.html AUTOCONTENIDO (rutas copiables + comandos).
 *
 * Cero dependencias (solo módulos nativos de Node).
 *
 * Uso:        node generate-dashboard.js [--max-depth N]
 * Cron:       lo llama regenerate-rutas.sh tras regenerar rutas.generated.sh.
 * On-demand:  el comando `rutas-jump` regenera y abre el dashboard.
 */
'use strict';
const fs = require('fs');
const path = require('path');
const { readConfig } = require('./config');
const { NUBES, nubeDeRuta } = require('./resolver');
const { instalada } = require('./instalados');

// ---------------- CONFIG ----------------
const SCRIPT_DIR = __dirname;

// Expande ~ y $HOME en una ruta leída de la config.
// Solo el ~ inicial (como regenerate-rutas.sh). $HOME ya lo expande readConfig donde lo expandiría bash:
// aquí, una carpeta que se llame «$HOME» de verdad (escrita \$HOME o entre comillas simples) cambiaría.
function expandHome(p) {
  if (!p) return p;
  const home = process.env.HOME || process.env.USERPROFILE || '';
  if (p === '~') return home;
  if (p.startsWith('~/')) return path.join(home, p.slice(2));
  return p;
}

// Quita las barras finales de una ruta (salvo la raíz «/»): con el autocompletado de la terminal es
// fácil escribir una base con «/» al final, y entonces ni los alias de nivel 1 ni seccionDe() casaban.
function sinBarraFinal(p) {
  return p && p.length > 1 ? (p.replace(/\/+$/, '') || '/') : p;
}

const CONFIG_FILE = path.join(SCRIPT_DIR, 'rutas.config.sh');
const CFG = readConfig(CONFIG_FILE);

// La marca: el símbolo y el turquesa de harness-jump, salvo un RUTAS_EMOJI o un RUTAS_ACCENT propios. Vacío = la
// marca. 🗂️ y #0070f3 eran los valores por defecto que install.sh escribía en cada rutas.config.sh: también cuentan
// como «sin personalizar».
// El 🗂️ va con y sin su selector de variante (U+FE0F), que no se ve.
const DE_ANTES = { emoji: [String.fromCodePoint(0x1f5c2, 0xfe0f), String.fromCodePoint(0x1f5c2)], accent: ['#0070f3'] };
function propio(valor, deAntes) {
  const v = valor == null ? '' : String(valor);
  return deAntes.includes(v.trim().toLowerCase()) ? '' : v;
}
const BRAND = {
  title: CFG.RUTAS_TITLE || 'Rutas',
  emoji: propio(CFG.RUTAS_EMOJI, DE_ANTES.emoji),
  accent: propio(CFG.RUTAS_ACCENT, DE_ANTES.accent),
};

// Carpetas que NO se escanean (ruido / pesadas). Se suman a "empieza por ."
const EXCLUDE_NAMES = new Set([
  'node_modules', '.git', '.claude', '.claude-sync', 'claude-sync', '.claude-flow', '.antigravitycli',
  'build', 'dist', '.next', '.cache', '__pycache__', '.venv', 'venv'
]);
// Salta dotfolders y screencast-YYYY-MM-DD (igual que should_skip en regenerate-rutas.sh)
const SCREENCAST_RE = /^screencast-\d{4}-\d{2}-\d{2}/;

// Tope de profundidad por defecto (si una raíz no define el suyo). Override global: --max-depth N
let MAX_DEPTH = 40;
const mdIdx = process.argv.indexOf('--max-depth');
if (mdIdx !== -1 && process.argv[mdIdx + 1]) {
  const n = parseInt(process.argv[mdIdx + 1], 10);
  if (!isNaN(n) && n > 0) MAX_DEPTH = n;
}

// --- Raíces múltiples: RUTAS_ROOT_N="etiqueta|path|prefijo|maxdepth|filtro" ---
// filtro: "" (escanea todo el nivel 1) | "whitelist:a,b" (solo esas) | "blacklist:a,b" (todas menos esas)
// prefijo: vacío = My Drive (alias sin prefijo, var $DRIVE) · "sd"/"home" = prefijo de alias + var $DRIVE_SD/$DRIVE_HOME
function parseRoots(cfg) {
  const keys = Object.keys(cfg).filter(k => /^RUTAS_ROOT_\d+$/.test(k))
    .sort((a, b) => parseInt(a.slice(11), 10) - parseInt(b.slice(11), 10));
  const roots = [];
  for (const k of keys) {
    const parts = cfg[k].split('|');
    const base = sinBarraFinal(expandHome((parts[1] || '').trim()));
    if (!base) continue;
    const prefix = (parts[2] || '').trim();
    const mdn = parseInt((parts[3] || '').trim(), 10);
    const filter = (parts[4] || '').trim();
    roots.push({
      id: prefix || 'md',
      label: (parts[0] || base).trim(),
      base,
      prefix,
      varName: prefix ? 'DRIVE_' + prefix.toUpperCase() : 'DRIVE',
      maxdepth: (!isNaN(mdn) && mdn > 0) ? mdn : MAX_DEPTH,
      whitelist: filter.startsWith('whitelist:')
        ? filter.slice('whitelist:'.length).split(',').map(s => s.trim()).filter(Boolean) : null,
      blacklist: filter.startsWith('blacklist:')
        ? filter.slice('blacklist:'.length).split(',').map(s => s.trim()).filter(Boolean) : null,
    });
  }
  return roots;
}

let ROOTS = parseRoots(CFG);
if (!ROOTS.length) {
  // Retro-compat: una sola raíz desde RUTAS_BASE (o, si no está, $DRIVE del entorno). RUTAS_BASE va
  // primero: el $DRIVE de una terminal abierta es el de antes de `install.sh --base /nueva`.
  const base = sinBarraFinal(expandHome(CFG.RUTAS_BASE) || process.env.DRIVE || '');
  if (base) ROOTS = [{ id: 'md', label: 'Drive', base, prefix: '', varName: 'DRIVE', maxdepth: MAX_DEPTH, whitelist: null }];
}
if (!ROOTS.length) {
  console.error('ERROR: no hay ninguna raíz. Define RUTAS_ROOT_* o RUTAS_BASE en rutas.config.sh.');
  console.error('  Ejecuta primero:  bash install.sh');
  process.exit(1);
}

const TEMPLATE = path.join(SCRIPT_DIR, 'dashboard.template.html');
const COMMANDS_FILE = path.join(SCRIPT_DIR, 'commands.json');
// Secciones de comandos propias de ESTA máquina (gitignored). Se fusionan con las del repo:
// así el proyecto se publica genérico y cada entorno añade lo suyo sin tocar commands.json.
const COMMANDS_LOCAL_FILE = path.join(SCRIPT_DIR, 'commands.local.json');
const LAUNCHERS_FILE = path.join(SCRIPT_DIR, 'launchers.json');
const OUT = path.join(SCRIPT_DIR, 'dashboard.html');
// Temporal PROPIO de este proceso: si coinciden dos regeneraciones (el servidor, rutas-refresh, un
// cron…), cada una escribe el suyo y el rename atómico deja siempre un dashboard completo. Con un
// nombre fijo, una truncaba el temporal mientras la otra lo renombraba (página en blanco).
const OUT_TMP = OUT + '.' + process.pid + '.tmp';
// El mismo DATA en JSON, para la extensión de Chrome (GET /api/ext/datos y el resolutor de serve-dashboard.js).
const DATOS = path.join(SCRIPT_DIR, 'datos.json');
const DATOS_TMP = DATOS + '.' + process.pid + '.tmp';
const GENERATED_SH = path.join(SCRIPT_DIR, 'rutas.generated.sh');
const CUSTOM_SH = path.join(SCRIPT_DIR, 'custom-aliases.sh');
// Bundle React Spectrum PREBUILD y COMMITEADO. generate-dashboard.js solo lo INYECTA
// (node-only); se reconstruye en la máquina de dev con `npm run build` (build.js).
const BUNDLE = path.join(SCRIPT_DIR, 'ui', 'dashboard.bundle.js');

// ---------------- helpers ----------------
// Saltos de línea y otros caracteres de control (los C0, DEL, los C1 y U+2028/U+2029: los mismos que
// [[:cntrl:]] en bash con UTF-8, así que el panel salta lo mismo que regenerate-rutas.sh). Un nombre así
// no cabe en un comando de una línea: se salta, con un aviso que lo cita con JSON (nada crudo en la terminal).
const CONTROL_RE = new RegExp('[\\x00-\\x1f\\x7f-\\x9f' + String.fromCharCode(0x2028, 0x2029) + ']');
function shouldSkip(name, dir) {
  if (name.startsWith('.')) return true;
  if (EXCLUDE_NAMES.has(name)) return true;
  if (SCREENCAST_RE.test(name)) return true;
  if (CONTROL_RE.test(name)) {
    console.warn('AVISO: se salta ' + JSON.stringify(path.join(dir, name)) + ': su nombre lleva un salto de línea u otro carácter de control.');
    return true;
  }
  return false;
}

// Escaneo de una raíz. Devuelve { roots:[nombres nivel-1], folders:[{name,abs,rel,depth,root}] }
// rel es relativo a root.base (único DENTRO de la sección).
function scanBase(root) {
  const out = [];
  let level1;
  try { level1 = fs.readdirSync(root.base, { withFileTypes: true }); }
  catch (e) { return { roots: [], folders: [] }; }
  const rootNames = level1
    .filter(d => d.isDirectory() && !shouldSkip(d.name, root.base))
    .filter(d => !root.whitelist || root.whitelist.includes(d.name))
    .filter(d => !root.blacklist || !root.blacklist.includes(d.name))
    .map(d => d.name)
    .sort();
  for (const rn of rootNames) {
    const rootAbs = path.join(root.base, rn);
    (function walk(dirAbs, depth) {
      if (depth > root.maxdepth) return;
      let entries;
      try { entries = fs.readdirSync(dirAbs, { withFileTypes: true }); }
      catch (e) { return; } // permisos / dir ilegible → se salta
      for (const ent of entries) {
        if (!ent.isDirectory()) continue;          // ignora archivos y symlinks (evita bucles)
        const name = ent.name;
        if (shouldSkip(name, dirAbs)) continue;
        const abs = path.join(dirAbs, name);
        out.push({ name, abs, rel: path.relative(root.base, abs), depth, root: rn });
        walk(abs, depth + 1);
      }
    })(rootAbs, 1);
  }
  return { roots: rootNames, folders: out };
}

// Parsea  alias cd-XXX='cd "$VAR/PATH"'  (uno por línea) resolviendo $VAR→base, y también detecta
// redefiniciones no reconocidas (ruta absoluta, otra variable…) y `unalias`, para seguir la regla
// de bash: vale la última definición y cualquier redefinición/unalias posterior anula lo anterior.
// El cuerpo va entre comillas simples (una ' dentro se escribe '\'') y la ruta, entre dobles (con \ $ ` "
// escapadas, como las escribe esc_dq en regenerate-rutas.sh). Se deshacen en ese orden, para volver a la
// ruta REAL de la carpeta: si no, una carpeta con ', ", $, ` o \ se quedaba sin alias en el panel.
function parseAliases(file, baseByVar) {
  let txt;
  try { txt = fs.readFileSync(file, 'utf8'); } catch (e) { return []; }
  // El subpath es OPCIONAL: así los atajos a la RAÍZ de una sección (cd "$DRIVE")
  // también se reconocen y pueden salir como favoritos, no solo los de subcarpeta.
  const re = /^\s*alias\s+(?:--\s+)?(cd-[\w-]+)='cd\s+"\$(DRIVE[A-Z0-9_]*)(?:\/(.*))?"'\s*(?:#.*)?$/;
  const anyAliasRe = /^\s*alias\s+(?:--\s+)?(cd-[\w-]+)=/;
  const unaliasRe = /^\s*unalias\s+(.+)$/;
  const res = [];
  for (const raw of txt.split('\n')) {
    const line = raw.replace(/\r$/, '');
    if (/^\s*(?:#|$)/.test(line)) continue;
    const m = line.match(re);
    if (m) {
      const base = baseByVar[m[2]];
      if (!base) { res.push({ alias: m[1], unset: true }); continue; }
      const sub = (m[3] || '').replace(/'\\''/g, "'").replace(/\\(["$`\\])/g, '$1');
      res.push({ alias: m[1], rel: sub, abs: sub ? path.join(base, sub) : base });
      continue;
    }
    const ma = line.match(anyAliasRe);
    if (ma) { res.push({ alias: ma[1], unset: true }); continue; }
    const mu = line.match(unaliasRe);
    if (mu) {
      const body = mu[1].split(/(?:#|;|&&|\|\||\|)/)[0].trim();
      let opts = true;
      for (const tok of body ? body.split(/\s+/) : []) {
        if (opts && tok === '--') { opts = false; continue; }
        if (opts && tok === '-a') { res.push({ clear: true }); continue; }
        if (opts && tok.startsWith('-')) continue;
        if (/^cd-[\w-]+$/.test(tok)) res.push({ alias: tok, unset: true });
      }
    }
  }
  return res;
}

// Aplica los eventos de alias en orden (última definición gana; unset/clear anulan las anteriores).
function resolveAliases(events) {
  const byAlias = new Map();
  for (const ev of events) {
    if (ev.clear) byAlias.clear();
    else if (ev.unset) byAlias.delete(ev.alias);
    else byAlias.set(ev.alias, ev);
  }
  return byAlias;
}

// ---------------- escaneo ----------------
const t0 = Date.now();
const baseByVar = {};
ROOTS.forEach(r => { baseByVar[r.varName] = r.base; });

const sections = [];
let totalFolders = 0;
const perSection = {};
for (const r of ROOTS) {
  const { roots, folders } = scanBase(r);
  perSection[r.id] = folders.length;
  totalFolders += folders.length;
  // Lanzador propio de la raíz (RUTAS_LANZADOR_<PREFIJO> en rutas.config.sh): si existe, esa raíz
  // se abre con él y no con `cd && <cli>`. Es de la máquina, como la bóveda; vacío = como siempre.
  const lanzador = (r.prefix && CFG['RUTAS_LANZADOR_' + r.prefix.toUpperCase()]) || '';
  // La nube de la raíz (gdrive, dropbox, onedrive o ninguna), para que la extensión sepa qué raíces mirar: por su ruta,
  // o la que fije RUTAS_NUBE_<ID> (el prefijo en mayúsculas; MD, la raíz sin prefijo).
  const claveNube = 'RUTAS_NUBE_' + r.id.toUpperCase();
  const fijada = (CFG[claveNube] || '').trim().toLowerCase();
  if (fijada && fijada !== 'ninguna' && !NUBES.includes(fijada)) {
    console.warn('AVISO: ' + claveNube + '=' + JSON.stringify(CFG[claveNube]) + ' no es gdrive, dropbox, onedrive ni ninguna: se mira la ruta.');
  }
  const nube = nubeDeRuta(r.base, fijada);
  sections.push({ id: r.id, label: r.label, base: r.base, prefix: r.prefix, lanzador, nube, roots, folders });
}

// ---------------- aliases (indexados por ruta ABSOLUTA → sin colisión entre secciones) ----------------
// En bash vale la última definición: custom-aliases.sh sobrescribe rutas.generated.sh y dentro de
// cada archivo gana la última línea (incluidas redefiniciones no reconocidas y `unalias`).
const generatedEvents = parseAliases(GENERATED_SH, baseByVar);
const customEvents = parseAliases(CUSTOM_SH, baseByVar);

const aliasByPath = {};
for (const a of resolveAliases(generatedEvents.concat(customEvents)).values()) {
  if (!aliasByPath[a.abs]) aliasByPath[a.abs] = [];
  if (!aliasByPath[a.abs].includes(a.alias)) aliasByPath[a.abs].push(a.alias);
}

// Favoritos = aliases custom de custom-aliases.sh (última definición de cada uno) que apuntan a carpetas existentes
const favorites = [];
for (const a of resolveAliases(customEvents).values()) {
  let exists = false;
  try { exists = fs.statSync(a.abs).isDirectory(); } catch (e) {}
  if (exists) favorites.push({ alias: a.alias, rel: a.rel || '(raíz)', abs: a.abs });
}
favorites.sort((x, y) => x.alias.localeCompare(y.alias));

// ---------------- comandos ----------------
let commands = { categories: [] };
try { commands = JSON.parse(fs.readFileSync(COMMANDS_FILE, 'utf8')); }
catch (e) { console.warn('AVISO: no se pudo leer commands.json:', e.message); }
// Las secciones locales van DETRÁS de las del repo. Si no existe el fichero, no pasa nada:
// es opcional por diseño (cada entorno decide si tiene algo propio que añadir).
if (fs.existsSync(COMMANDS_LOCAL_FILE)) {
  try {
    const local = JSON.parse(fs.readFileSync(COMMANDS_LOCAL_FILE, 'utf8'));
    commands = { ...commands, categories: (commands.categories || []).concat(local.categories || []) };
  } catch (e) { console.warn('AVISO: no se pudo leer commands.local.json:', e.message); }
}
const cmdCount = (commands.categories || []).reduce((n, c) => n + ((c.commands || []).length), 0);

// ---------------- lanzadores (las CLIs de la barra lateral) ----------------
// Misma pauta que commands.json: JSON editable a mano, leído en scan-time. Así se añade
// una CLI o un flag sin recompilar el bundle (que sí requiere npm).
let launchers = { clis: [] };
try { launchers = JSON.parse(fs.readFileSync(LAUNCHERS_FILE, 'utf8')); }
catch (e) { console.warn('AVISO: no se pudo leer launchers.json:', e.message); }
// Qué CLIs usa ESTA máquina (RUTAS_CLIS="claude,codex", por id). Vacío = todas las de launchers.json.
const clisOk = (CFG.RUTAS_CLIS || '').split(',').map(s => s.trim()).filter(Boolean);
if (clisOk.length) launchers = { ...launchers, clis: (launchers.clis || []).filter(c => clisOk.includes(c.id)) };
// Y si cada una está instalada en este equipo (instalados.js): si no, el panel y la extensión la enseñan en gris y no
// copian su comando. Lo de «buscar» (dónde más mirar) se queda aquí.
launchers = { ...launchers, clis: (launchers.clis || []).map(({ buscar, ...c }) => ({ ...c, instalada: instalada({ ...c, buscar }) })) };
const cliCount = (launchers.clis || []).length;

// ---------------- datos + render ----------------
const now = new Date();
const DATA = {
  generatedAt: now.toISOString(),
  generatedAtHuman: now.toLocaleString('es-ES', { dateStyle: 'medium', timeStyle: 'short' }),
  brand: BRAND,
  platform: process.platform,
  sections,
  aliasByPath,
  favorites,
  commands,
  launchers,
  // Ámbito de la bóveda de credenciales de ESTA máquina (RUTAS_LLAVE_AMBITO en rutas.config.sh).
  // Vacío = este entorno no usa bóveda: la UI no enseña la nota ni antepone ningún `unlock`.
  llaveAmbito: CFG.RUTAS_LLAVE_AMBITO || '',
  stats: {
    folderCount: totalFolders,
    sectionCount: sections.length,
    commandCount: cmdCount,
    cliCount,
    aliasCount: Object.keys(aliasByPath).length,
    perSection,
  },
};

let tpl;
try { tpl = fs.readFileSync(TEMPLATE, 'utf8'); }
catch (e) { console.error('ERROR: falta dashboard.template.html en', SCRIPT_DIR); process.exit(1); }

// Escapamos para no romper el cierre de <script> ni el parser JS.
// U+2028/U+2029 se construyen con RegExp para no meter caracteres invisibles en el fuente.
const json = JSON.stringify(DATA)
  .replace(/</g, '\\u003c')
  .replace(new RegExp('\\u2028', 'g'), '\\u2028')
  .replace(new RegExp('\\u2029', 'g'), '\\u2029');

// 1) Inyección del DATA (mismo marcador y escaping de siempre). Como global window.DATA
//    para que la app React lo lea al arrancar.
if (tpl.indexOf('/*__DATA__*/') === -1) {
  console.error('ERROR: la plantilla no contiene el marcador /*__DATA__*/');
  process.exit(1);
}
let html = tpl.replace('/*__DATA__*/', () => 'window.DATA = ' + json + ';');

// 2) Inyección del bundle React Spectrum PREBUILD y COMMITEADO. Degradación elegante:
//    si falta, error claro (no un HTML roto). El scan-time sigue siendo node-only:
//    aquí solo se LEE un archivo versionado, nunca se ejecuta npm/esbuild.
if (tpl.indexOf('/*__BUNDLE__*/') === -1) {
  console.error('ERROR: la plantilla no contiene el marcador /*__BUNDLE__*/');
  process.exit(1);
}
let bundle;
try { bundle = fs.readFileSync(BUNDLE, 'utf8'); }
catch (e) {
  console.error('ERROR: falta el bundle de la UI:', BUNDLE);
  console.error('  Es un artefacto versionado en el repo. Si editaste src/, recompílalo:');
  console.error('    npm install   (una sola vez)');
  console.error('    npm run build   (o: rutas-jump-rebuild)');
  console.error('  En una máquina sin npm, basta `git pull` para traerlo ya compilado.');
  process.exit(1);
}
// El bundle es código local de confianza; solo neutralizamos un </script> literal que
// pudiera venir dentro de un string CSS inlineado, para no cerrar el <script> antes de tiempo.
const bundleSafe = bundle.replace(/<\/script>/gi, '<\\/script>');
html = html.replace('/*__BUNDLE__*/', () => bundleSafe);

// Escritura atómica (tmp + rename), igual patrón que regenerate-rutas.sh. datos.json va primero: un dashboard.html
// recién escrito tiene siempre detrás su datos.json.
fs.writeFileSync(DATOS_TMP, JSON.stringify(DATA));
fs.renameSync(DATOS_TMP, DATOS);
fs.writeFileSync(OUT_TMP, html);
fs.renameSync(OUT_TMP, OUT);

const ms = Date.now() - t0;
const kb = (Buffer.byteLength(html) / 1024).toFixed(0);
console.log(`✓ dashboard.html generado — ${totalFolders} carpetas · ${sections.length} secciones · ${cliCount} CLIs · ${cmdCount} comandos · ${favorites.length} favoritos · ${kb} KB · ${ms} ms`);
console.log('  Abrir: ' + OUT);
