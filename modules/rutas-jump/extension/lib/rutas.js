// rutas.js — la lógica que comparten el panel del 7777 (src/) y la extensión de Chrome (extension/): el comando de
// arranque, la búsqueda, el árbol de una sección y la regla de los toggles `warn`. UNA sola fuente, para que los dos
// copien exactamente lo mismo: src/data.js y src/launcher.js la importan al compilar, y la extensión la carga tal cual.
//
// Pura y sin imports (ni React, ni chrome.*, ni el DOM): así la cargan también los tests con Node, sin empaquetador
// (tests/comun.js). Si un día necesita algo de fuera, que lo reciba como argumento.

// Lo que llevan delante las rutas de dentro de una base: la base con UNA barra final (la raíz «/» ya la
// trae). generate-dashboard.js quita las barras finales de cada base; esto cubre «/».
function prefijo(base) {
  return base.endsWith('/') ? base : base + '/';
}

// Port literal de buildSectionTree del dashboard vanilla: convierte el array plano
// section.folders (con rel/depth/root) en un árbol anidado {name, rel, abs, children}.
export function buildSectionTree(section) {
  const map = new Map();
  (section.roots || []).forEach((r) =>
    map.set(r, { name: r, rel: r, abs: prefijo(section.base) + r, children: [] })
  );
  (section.folders || []).forEach((f) =>
    map.set(f.rel, { name: f.name, rel: f.rel, abs: f.abs, children: [] })
  );
  (section.folders || []).forEach((f) => {
    const i = f.rel.lastIndexOf('/');
    const parent = map.get(i === -1 ? f.root : f.rel.slice(0, i)) || map.get(f.root);
    if (parent) parent.children.push(map.get(f.rel));
  });
  map.forEach((n) => n.children.sort((a, b) => a.name.localeCompare(b.name)));
  return (section.roots || []).map((r) => map.get(r)).filter(Boolean);
}

// ---------------- comando de arranque ----------------

// Cita para bash y zsh con comillas SIMPLES. Dentro de comillas DOBLES una ruta con `!` se expande
// en silencio (histexpand está on en bash interactivo) y te llevaría a otro sitio sin avisar;
// `$` y las backticks también se interpretan. Con simples solo hay que escapar la comilla,
// con el idioma estándar '\'' — y queda inmune a todo lo demás.
//
// Salvo a los caracteres de control: un salto de línea dentro de las comillas partiría el comando en
// dos líneas, y el terminal ejecutaría la primera al pegarlo. Si hay alguno (los C0, DEL, los C1 y
// U+2028/U+2029, los mismos que [[:cntrl:]] en bash con UTF-8), va en $'…' (bash y zsh): cada uno
// como \xHH de sus bytes UTF-8, la barra como \\ y la comilla como \x27, para que la expansión de
// historial vea una sola zona entre comillas simples. Así sale siempre UNA línea, sin nada crudo.
const CONTROL = new RegExp('[\\x00-\\x1f\\x7f-\\x9f' + String.fromCharCode(0x2028, 0x2029) + ']');

function bytesHex(ch) {
  const c = ch.codePointAt(0);
  const b = c < 0x80 ? [c]
    : c < 0x800 ? [0xc0 | (c >> 6), 0x80 | (c & 0x3f)]
    : [0xe0 | (c >> 12), 0x80 | ((c >> 6) & 0x3f), 0x80 | (c & 0x3f)];
  return b.map((x) => '\\x' + x.toString(16).padStart(2, '0')).join('');
}

export function shellQuote(s) {
  const str = String(s);
  if (!CONTROL.test(str)) return "'" + str.replace(/'/g, "'\\''") + "'";
  let out = '';
  for (const ch of str) {
    if (ch === '\\') out += '\\\\';
    else if (ch === "'") out += '\\x27';
    else if (CONTROL.test(ch)) out += bytesHex(ch);
    else out += ch;
  }
  return "$'" + out + "'";
}

// El `cd` de una carpeta, citado (lo copia el botón «cd» y lo lleva delante el comando de cada CLI).
export function cdCommand(abs) {
  return 'cd ' + shellQuote(abs);
}

// Ámbito de la bóveda que hay que desbloquear para que la CLI vea sus tokens, o null si no hace
// falta: bóveda ya abierta, o este entorno no usa ninguna (`ambito` vacío / sin bóveda instalada).
// Fail-safe: un estado que no sea 'abierta' —incluido 'desconocido'— pide el unlock. Sobrar
// el prefijo cuesta teclear el PIN de más; faltar cuesta arrancar sin tokens y no enterarte.
export function ambitoPendiente(ambito, vault) {
  if (!ambito || !vault || !vault.instalada) return null;
  const a = (vault.ambitos || []).find((x) => x.ambito === ambito);
  if (!a) return null;
  return a.estado === 'abierta' ? null : ambito;
}

// La sección (raíz) de una ruta: la de `base` MÁS LARGA que la contiene, porque una raíz puede
// colgar de otra (un home en $HOME contiene a todas las demás).
export function seccionDe(abs, sections) {
  let best = null;
  for (const s of sections || []) {
    if ((abs === s.base || abs.startsWith(prefijo(s.base))) && (!best || s.base.length > best.base.length)) best = s;
  }
  return best;
}

// ¿Está instalada esta CLI en el equipo? Lo dice generate-dashboard.js (instalados.js) en `instalada`. Unos datos de
// antes, sin la marca, cuentan como instalada: así un servidor viejo no deja todo en gris.
export function cliInstalada(cli) {
  return !!cli && cli.instalada !== false;
}

// Por qué esta CLI no tiene comando en esa sección: 'no-instalada' (su programa no está en este equipo), 'lanzador' (la
// raíz se abre con su propio lanzador, que envuelve a claude) o '' si lo tiene. El panel y la extensión la pintan en gris
// con eso, y buildCommand no da comando: ninguna vía de copiar se salta la regla.
export function sinComando(cli, seccion) {
  if (!cliInstalada(cli)) return 'no-instalada';
  if (seccion && seccion.lanzador && cli.bin !== 'claude') return 'lanzador';
  return '';
}

// La CLI que sale elegida al abrir: la guardada (su id), si está instalada; si no, la primera instalada; y si no hay
// ninguna, la guardada o la primera, que saldrán en gris. Ningún agente es obligatorio: tampoco el primero de la lista.
export function cliPorDefecto(clis, guardada) {
  const lista = clis || [];
  const suya = lista.find((c) => c.id === guardada) || null;
  if (suya && cliInstalada(suya)) return suya;
  return lista.find(cliInstalada) || suya || lista[0] || null;
}

// El comando completo de una carpeta para la CLI activa. UNA sola línea y sin salto final:
// un \n haría que el terminal lo EJECUTE al pegarlo, con los flags peligrosos dentro.
//
// Raíz con lanzador propio (section.lanzador, de RUTAS_LANZADOR_<PREFIJO>): el lanzador hace el
// cd, recibe la subcarpeta RELATIVA a la raíz y envuelve a claude, así que con otra CLI esa raíz
// no tiene comando. Tampoco lleva los toggles `warn`: el lanzador trae sus propias confirmaciones
// y saltárselas es justo lo que no se quiere ahí.
export function buildCommand({ cli, modo, toggles, abs, vault, ambito, seccion }) {
  if (!cli || !abs || sinComando(cli, seccion)) return '';
  const lanzador = (seccion && seccion.lanzador) || '';
  const partes = [];
  const amb = ambitoPendiente(ambito, vault);
  if (amb) partes.push('llave unlock ' + amb + ' &&');
  if (lanzador) {
    partes.push(lanzador);
    if (abs !== seccion.base) partes.push(shellQuote(abs.slice(prefijo(seccion.base).length)));
  } else {
    partes.push(cdCommand(abs) + ' &&');
    partes.push(cli.bin);
  }
  // El modo va INMEDIATAMENTE tras el binario: en codex es un subcomando ('resume --last'),
  // no una bandera, y los subcomandos no admiten flags por delante.
  const m = (cli.modos || []).find((x) => x.id === modo);
  if (m && m.args) partes.push(m.args);
  for (const t of cli.toggles || []) {
    if (lanzador && t.warn) continue;
    if ((toggles || []).includes(t.id) && t.args) partes.push(t.args);
  }
  return partes.join(' ');
}

export const SEARCH_CAP = 500;

// Búsqueda de carpetas (port de runSearch, rama rutas): match en nombre o rel.
// Recorre cada sección en el orden del árbol (cada carpeta del primer nivel delante de sus
// descendientes), sin duplicados y respetando SEARCH_CAP.
export function filterFolders(data, q) {
  const needle = q.toLowerCase();
  const out = [];
  const seen = new Set();
  const aliasesByPath = data.aliasByPath || {};

  function visit(node, sectionLabel) {
    if (seen.has(node.abs)) return false;
    seen.add(node.abs);
    if (node.name.toLowerCase().includes(needle) || node.rel.toLowerCase().includes(needle)) {
      out.push({
        id: 'r:' + node.abs,
        name: node.name,
        rel: node.rel,
        abs: node.abs,
        section: sectionLabel,
        aliases: aliasesByPath[node.abs] || [],
      });
      if (out.length >= SEARCH_CAP) return true;
    }
    for (const child of node.children || []) {
      if (visit(child, sectionLabel)) return true;
    }
    return false;
  }

  for (const s of data.sections || []) {
    for (const rootNode of buildSectionTree(s)) {
      if (visit(rootNode, s.label)) return { rows: out, capped: true };
    }
    for (const f of s.folders || []) {
      if (visit(f, s.label)) return { rows: out, capped: true };
    }
  }
  return { rows: out, capped: false };
}

// Búsqueda de comandos (port de runSearch, rama comandos): match en cmd o desc.
export function filterCommands(data, q) {
  const needle = q.toLowerCase();
  const out = [];
  for (const cat of (data.commands && data.commands.categories) || []) {
    for (const c of cat.commands || []) {
      if (c.cmd.toLowerCase().includes(needle) || (c.desc || '').toLowerCase().includes(needle)) {
        out.push({ id: 'c:' + cat.name + ':' + c.cmd, cmd: c.cmd, desc: c.desc, category: cat.name });
        if (out.length >= SEARCH_CAP) return { rows: out, capped: true };
      }
    }
  }
  return { rows: out, capped: false };
}

// ---------------- preferencias de cada CLI ----------------

function esWarn(cli, id) {
  return (cli.toggles || []).some((t) => t.id === id && t.warn);
}

// Los toggles marcados `warn` NO se leen de lo guardado: arrancan SIEMPRE en su `default`. Con `default: true` (el caso
// de --dangerously-skip-permissions y el bypass de codex) eso significa que el comando copiado los lleva siempre, y
// desmarcarlos vale solo para esa sesión (o esa vista del panel lateral). Los demás toggles sí se recuerdan; su
// `default` solo aplica la primera vez, cuando no hay nada guardado para esa CLI.
// raw: lo guardado ({ <cli>: { modo, toggles } }), del localStorage del panel o del chrome.storage de la extensión.
export function leerPrefs(raw, clis) {
  const out = {};
  for (const cli of clis || []) {
    const p = raw && typeof raw === 'object' ? raw[cli.id] : null;
    const modos = (cli.modos || []).map((m) => m.id);
    const ids = (cli.toggles || []).map((t) => t.id);
    const warnPorDefecto = (cli.toggles || []).filter((t) => t.warn && t.default).map((t) => t.id);
    const resto = p
      ? (Array.isArray(p.toggles) ? p.toggles : []).filter((id) => ids.includes(id) && !esWarn(cli, id))
      : (cli.toggles || []).filter((t) => !t.warn && t.default).map((t) => t.id);
    out[cli.id] = {
      modo: modos.includes(p && p.modo) ? p.modo : (modos[0] || ''),
      toggles: warnPorDefecto.concat(resto),
    };
  }
  return out;
}

// Lo que se guarda de las preferencias: todo menos los toggles `warn`.
export function prefsAGuardar(prefs, clis) {
  const out = {};
  for (const cli of clis || []) {
    const p = prefs && prefs[cli.id];
    if (!p) continue;
    out[cli.id] = { modo: p.modo, toggles: (p.toggles || []).filter((id) => !esWarn(cli, id)) };
  }
  return out;
}
