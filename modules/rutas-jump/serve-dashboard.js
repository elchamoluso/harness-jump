#!/usr/bin/env node
/*
 * serve-dashboard.js — Sirve dashboard.html por HTTP.
 *
 * Útil en general, e imprescindible en ChromeOS: el Chrome del host no puede
 * abrir file:// del contenedor Linux, así que se sirve por http.
 *
 * Cero dependencias. Escucha SOLO en loopback (127.0.0.1), que es lo que abre
 * `rutas-jump` y además es "secure context" (requisito de navigator.clipboard).
 * No hay forma de abrirlo a la red: no tiene autenticación ni TLS, y el filtro de Host no es una
 * contraseña (desde la red cualquiera manda «Host: 127.0.0.1»).
 *
 * Uso:    node serve-dashboard.js        (puerto de rutas.config.sh, o RUTAS_PORT, o 7777)
 * Normal: lo arranca `rutas-jump` vía systemd (Linux) o launchd (macOS). Detener: `rutas-jump-stop`.
 *
 * Toda petición con un Host que no sea localhost:<puerto> o 127.0.0.1:<puerto> recibe un 403 sin
 * nada dentro (DNS rebinding). Todas las respuestas llevan X-Frame-Options: DENY, frame-ancestors
 * 'none', nosniff y no-referrer.
 *
 * Rutas servidas:
 *   GET  /                -> regenera el dashboard (carpetas) y sirve dashboard.html. Solo regenera
 *                            si la carga la pide la ventana del panel o el usuario (Fetch Metadata) y
 *                            si se generó hace más de 2 s. También /index.html; HEAD sirve sin regenerar.
 *   GET  /api/llave       -> estado de la bóveda de credenciales (solo existencia de ficheros)
 *   POST /api/regenerate  -> regenerate-rutas.sh (alias cd-* + dashboard) y devuelve {ok}.
 *                            Exige la cabecera X-Rutas: 1 (la manda el botón «Actualizar»).
 *                            La API rechaza un Origin ajeno o una petición cross-site.
 *   GET  /health          -> ok
 *   /api/ext/*            -> la API de la extensión de Chrome (abajo). Solo para el Origin chrome-extension://<id> de
 *                            una extensión de la lista; ni el panel ni ninguna web llegan.
 *     GET  /api/ext/datos      -> regenera (la rápida, como una carga) y devuelve datos.json: el DATA del panel.
 *     GET  /api/ext/resolver   -> ?url=…&titulo=…&miga=… (una por miga): la carpeta del índice que está abierta en
 *                                 esa página de Google Drive, Dropbox u OneDrive (resolver.js).
 *     GET  /api/ext/llave      -> lo mismo que /api/llave.
 *     POST /api/ext/actualizar -> lo mismo que /api/regenerate, también con X-Rutas: 1.
 *   Lo demás              -> 404 (sin el HTML)
 */
'use strict';
const http = require('http');
const crypto = require('crypto');
const fs = require('fs');
const os = require('os');
const path = require('path');
const { spawn } = require('child_process');
const { readConfig } = require('./config');
const { crearResolutor } = require('./resolver');

const DIR = __dirname;
const HTML = path.join(DIR, 'dashboard.html');
const DATOS = path.join(DIR, 'datos.json');
const GEN = path.join(DIR, 'generate-dashboard.js');
const REGEN = path.join(DIR, 'regenerate-rutas.sh');

// Puerto: env RUTAS_PORT → RUTAS_PORT de rutas.config.sh → 7777. Valida que sea un puerto real.
function validPort(n) { return Number.isInteger(n) && n > 0 && n < 65536; }
function parsePort(v) {
  if (typeof v !== 'string') return NaN;
  const s = v.trim();
  return /^\d+$/.test(s) ? Number(s) : NaN;
}
function configPort() {
  const env = parsePort(process.env.RUTAS_PORT);
  if (validPort(env)) return env;
  const cfg = readConfig(path.join(DIR, 'rutas.config.sh'));
  const p = parsePort(cfg.RUTAS_PORT);
  if (validPort(p)) return p;
  return 7777;
}
const PORT = configPort();
// Siempre loopback. RUTAS_HOST abría antes el panel a la red; ahora se ignora (con un aviso), porque
// desde fuera solo serviría a quien falsee el Host.
const HOST = '127.0.0.1';
if (process.env.RUTAS_HOST && process.env.RUTAS_HOST !== HOST) {
  console.error('AVISO: se ignora RUTAS_HOST=' + process.env.RUTAS_HOST + ': el panel solo escucha en ' + HOST + '.');
}

// Nada responde si el Host no es el nuestro. Con el bind en loopback esto deja fuera el DNS rebinding:
// una web que hace que su dominio apunte a 127.0.0.1 queda en el MISMO origen que el panel y, si se le
// sirviera, leería window.DATA entero (el árbol de carpetas, los favoritos, los comandos propios…).
// El navegador omite el puerto 80 en el Host y en el Origin.
const NOMBRES = ['localhost', '127.0.0.1'];
const HOSTS_OK = new Set(NOMBRES.map((h) => h + ':' + PORT).concat(PORT === 80 ? NOMBRES : []));
const ORIGENES_OK = new Set([...HOSTS_OK].map((h) => 'http://' + h));
function hostOk(req) { return HOSTS_OK.has(String(req.headers.host || '').toLowerCase()); }

// ¿La pide el propio panel o el usuario? Un <img>, un <iframe>, un fetch o un enlace desde otra web
// llevan nuestro Host (piden 127.0.0.1), pero el navegador los delata: Sec-Fetch-Site cross-site o
// same-site (otra web en otro puerto de localhost), u Origin ajeno. Sin esas cabeceras (curl, un
// navegador antiguo) se da por buena, como antes.
function deAqui(req) {
  const site = req.headers['sec-fetch-site'];
  if (site && site !== 'same-origin' && site !== 'none') return false;
  const origin = req.headers.origin;
  return !origin || ORIGENES_OK.has(String(origin).toLowerCase());
}
// La carga de la ventana principal, no un recurso ni un marco.
function esNavegacion(req) {
  const mode = req.headers['sec-fetch-mode'];
  const dest = req.headers['sec-fetch-dest'];
  return (!mode || mode === 'navigate') && (!dest || dest === 'document');
}

// En TODAS las respuestas: que ninguna web lo meta en un marco (clickjacking sobre «Actualizar»), que el
// navegador no adivine tipos, que no se filtre la URL al salir y que otra web no pueda cargarlo como
// recurso.
const SEGURIDAD = {
  'X-Frame-Options': 'DENY',
  'Content-Security-Policy': "frame-ancestors 'none'",
  'X-Content-Type-Options': 'nosniff',
  'Referrer-Policy': 'no-referrer',
  'Cross-Origin-Resource-Policy': 'same-origin',
};
function responder(res, code, tipo, cuerpo, extra) {
  res.writeHead(code, { ...SEGURIDAD, 'Content-Type': tipo, 'Cache-Control': 'no-store', ...extra });
  res.end(cuerpo);
}
function sendJSON(res, code, obj) { responder(res, code, 'application/json; charset=utf-8', JSON.stringify(obj)); }
function sendText(res, code, txt, extra) { responder(res, code, 'text/plain; charset=utf-8', txt, extra); }

// Regeneración. La rápida (completa=false) solo rehace el dashboard con generate-dashboard.js
// (~0,3 s): es la de cada carga de la página. La completa (completa=true) corre
// regenerate-rutas.sh, que rehace los alias cd-* y después el dashboard (~2 s): es la del botón
// «Actualizar».
//
// - El servidor no lanza dos a la vez: una carga que llega con otra en marcha espera a esa y no
//   lanza otra; una completa espera su turno. (Que no se pisen al escribir lo garantiza el
//   temporal por proceso de generate-dashboard.js, también frente a rutas-refresh o un cron.)
// - Una carga no vuelve a escanear si el dashboard tiene menos de 2 s: el botón «Actualizar» justo
//   antes de recargar, o `rutas-jump` antes de abrir el navegador.
// - Los topes evitan colgar el servidor si la Drive no responde (o si macOS espera el permiso de
//   File Provider): al vencer, se mata el grupo de procesos entero y se sirve la última versión,
//   aunque algo no muera.
// - El PATH lleva delante la carpeta de este node: bajo launchd no está /usr/local/bin, y el script
//   se saltaría en silencio su `node generate-dashboard.js`.
const ENV = { ...process.env, PATH: path.dirname(process.execPath) + path.delimiter + (process.env.PATH || '') };
let enMarcha = null;

function recien() {
  try { return Date.now() - fs.statSync(HTML).mtimeMs < 2000; } catch (e) { return false; }
}

// Temporales que dejó una regeneración matada a medias. Solo los de más de un minuto: uno reciente
// puede ser de otra que está escribiendo ahora mismo.
function limpiarTemporales() {
  let nombres = [];
  try { nombres = fs.readdirSync(DIR); } catch (e) { return; }
  for (const n of nombres) {
    if (!/^(dashboard\.html|datos\.json)\.\d+\.tmp$/.test(n)) continue;
    const f = path.join(DIR, n);
    try { if (Date.now() - fs.statSync(f).mtimeMs > 60000) fs.unlinkSync(f); } catch (e) { /* ya no está */ }
  }
}

// Corre una regeneración con su tope. El hijo va en su propio grupo de procesos (detached): al vencer
// el tope se mata el grupo entero, también el node que lanza regenerate-rutas.sh, y se contesta sin
// esperar a que muera (un proceso colgado en la Drive puede no atender ni a SIGKILL).
// spawn y no execFile: execFile no pasa `detached` a spawn, y el kill al grupo no encontraría a nadie.
function correr(cmd, args, tope) {
  return new Promise((resolve) => {
    let t = null;
    let hecho = false;
    const fin = (ok) => { if (hecho) return; hecho = true; clearTimeout(t); resolve(ok); };
    const hijo = spawn(cmd, args, { env: ENV, detached: true, stdio: 'ignore' });
    hijo.on('error', () => fin(false));
    hijo.on('exit', (code) => fin(code === 0));
    t = setTimeout(() => {
      try { process.kill(-hijo.pid, 'SIGKILL'); } catch (e) { /* ya no existe */ }
      fin(false);
    }, tope);
  });
}

function regenerar(completa) {
  if (enMarcha && !completa) return enMarcha;
  if (!enMarcha && !completa && recien()) return Promise.resolve(true);
  const p = (enMarcha || Promise.resolve()).then(() => {
    limpiarTemporales();
    return completa ? correr('bash', [REGEN], 30000) : correr(process.execPath, [GEN], 10000);
  });
  enMarcha = p;
  p.then(() => { if (enMarcha === p) enMarcha = null; });
  return p;
}

// ---------------- sonda de la bóveda (llave) ----------------
// Solo se mira la EXISTENCIA y el TIPO de unas rutas conocidas: nunca su contenido, nunca
// la clave del pendrive, y jamás se ejecuta `llave` (que pediría PIN). Ver secrets-protocol.
//
// Con la bóveda ABIERTA cada ruta del manifiesto es un symlink a un tmpfs; al reiniciar el
// tmpfs se vacía y quedan COLGANDO. Que un fichero exista de verdad (no sea enlace) significa
// que está EN CLARO en el disco — el caso que deja `gws` al caer en las credenciales de gcloud.
// Por eso la sonda va por las rutas del manifiesto y no por el directorio del tmpfs: ese
// directorio lo deja creado hasta un `unlock` fallido, y daría "abierta" en falso.
const HOME = os.homedir();
const LLAVE_HOME = process.env.LLAVE_HOME || path.join(HOME, '.llave');
const MANIF_DIR = path.join(LLAVE_HOME, 'manifiestos');
const REMOVABLE = '/mnt/chromeos/removable';

function ambitosConocidos() {
  try {
    return fs.readdirSync(MANIF_DIR)
      .filter((f) => f.endsWith('.txt'))
      .map((f) => f.slice(0, -4))
      .filter((a) => /^[a-z0-9_-]+$/.test(a))   // el ámbito NUNCA viene de la petición
      .sort();
  } catch (e) { return []; }
}

function rutasDelManifiesto(ambito) {
  const txt = fs.readFileSync(path.join(MANIF_DIR, ambito + '.txt'), 'utf8');
  return txt.split('\n').map((l) => l.trim()).filter((l) => l && !l.startsWith('#'));
}

function estadoDe(ambito) {
  let rutas;
  try { rutas = rutasDelManifiesto(ambito); } catch (e) { return null; }
  let enlazadas = 0, enClaro = 0;
  for (const rel of rutas) {
    const p = path.join(HOME, rel);
    let st;
    try { st = fs.lstatSync(p); } catch (e) { continue; }   // ausente
    if (st.isSymbolicLink()) { if (fs.existsSync(p)) enlazadas++; }  // existsSync sigue el enlace
    else enClaro++;
  }
  // El naranja gana al verde: un 🟢 con credenciales en claro certificaría como seguro
  // un disco que no lo está.
  let estado;
  if (enClaro > 0) estado = 'en-claro';
  else if (rutas.length && enlazadas === rutas.length) estado = 'abierta';
  else if (enlazadas > 0) estado = 'a-medias';
  else estado = 'cerrada';
  return { ambito, estado, total: rutas.length, enlazadas, enClaro };
}

function pendrivePresente() {
  try {
    for (const e of fs.readdirSync(REMOVABLE)) {          // readdirSync, no glob: hay espacios
      if (fs.existsSync(path.join(REMOVABLE, e, '.llave', 'key.bin'))) return true;
    }
  } catch (e) {}
  return false;
}

function estadoLlave() {
  const ambitos = ambitosConocidos().map(estadoDe).filter(Boolean);
  return { instalada: ambitos.length > 0, pendrive: pendrivePresente(), ambitos };
}

// ---------------- la extensión de Chrome ----------------
// /api/ext/* solo atiende a las extensiones de la lista, por su Origin (chrome-extension://<id>), que ninguna web
// puede poner. Sin CORS: la extensión lee las respuestas por su permiso de host, y nadie más.
//
// La lista: la extensión de este repo, cuyo ID sale de la clave pública de extension/manifest.json igual que lo
// calcula Chrome (los 16 primeros bytes del SHA-256 de la clave, en hexadecimal escrito con las letras de la «a» a la
// «p»), y las de RUTAS_EXTENSION_IDS (en el entorno o en rutas.config.sh), separadas por comas.
function idDeClave(clave) {
  const der = Buffer.from(String(clave).replace(/\s+/g, ''), 'base64');
  if (der.length < 64) return '';
  return crypto.createHash('sha256').update(der).digest('hex').slice(0, 32)
    .replace(/[0-9a-f]/g, (c) => String.fromCharCode(97 + parseInt(c, 16)));
}
function idsDeExtension() {
  const ids = new Set();
  try {
    const m = JSON.parse(fs.readFileSync(path.join(DIR, 'extension', 'manifest.json'), 'utf8'));
    const id = m && typeof m.key === 'string' ? idDeClave(m.key) : '';
    if (id) ids.add(id);
  } catch (e) { /* este clon no trae la extensión */ }
  const lista = [process.env.RUTAS_EXTENSION_IDS, readConfig(path.join(DIR, 'rutas.config.sh')).RUTAS_EXTENSION_IDS];
  for (const s of lista.join(',').split(',')) {
    const id = s.trim().toLowerCase();
    if (/^[a-p]{32}$/.test(id)) ids.add(id);
    else if (id) console.error('AVISO: se ignora el ID de extensión ' + JSON.stringify(s.trim()) + ': un ID de Chrome son 32 letras de la a a la p.');
  }
  return ids;
}
const EXT_IDS = idsDeExtension();
function deLaExtension(req) {
  const m = /^chrome-extension:\/\/([a-p]{32})$/.exec(String(req.headers.origin || ''));
  return !!m && EXT_IDS.has(m[1]);
}

const resolutor = crearResolutor({ archivo: DATOS, env: ENV });
// Lo que trae la página es corto: una URL, un título y unas migas. Más que esto, no es una página de una nube.
const LIMITES = { url: 4096, titulo: 1024, migas: 64, miga: 1024 };

function metodo(res, req, permitido) {
  if (req.method === permitido) return true;
  responder(res, 405, 'application/json; charset=utf-8', JSON.stringify({ error: 'método no permitido' }), { Allow: permitido });
  return false;
}

function atenderExtension(req, res, url) {
  if (!deLaExtension(req)) { sendJSON(res, 403, { error: 'origen no permitido' }); return; }
  if (url === '/api/ext/datos') {
    if (!metodo(res, req, 'GET')) return;
    regenerar(false).then(() => fs.readFile(DATOS, (err, buf) => {
      if (err) { sendJSON(res, 500, { error: 'no hay datos.json: ejecuta node generate-dashboard.js' }); return; }
      responder(res, 200, 'application/json; charset=utf-8', buf);
    }));
    return;
  }
  if (url === '/api/ext/resolver') {
    if (!metodo(res, req, 'GET')) return;
    let q;
    try { q = new URL(req.url, 'http://127.0.0.1').searchParams; } catch (e) { sendJSON(res, 400, { error: 'petición mal formada' }); return; }
    const entrada = { url: q.get('url') || '', titulo: q.get('titulo') || '', migas: q.getAll('miga') };
    if (entrada.url.length > LIMITES.url || entrada.titulo.length > LIMITES.titulo || entrada.migas.length > LIMITES.migas
        || entrada.migas.some((m) => m.length > LIMITES.miga)) {
      sendJSON(res, 400, { error: 'demasiado largo' }); return;
    }
    (fs.existsSync(DATOS) ? Promise.resolve() : regenerar(false))
      .then(() => resolutor.resolver(entrada))
      .then((r) => sendJSON(res, 200, r), () => sendJSON(res, 500, { error: 'no se pudo resolver' }));
    return;
  }
  if (url === '/api/ext/llave') {
    if (!metodo(res, req, 'GET')) return;
    sendJSON(res, 200, estadoLlave()); return;
  }
  if (url === '/api/ext/actualizar') {
    if (!metodo(res, req, 'POST')) return;
    if (req.headers['x-rutas'] !== '1') { sendJSON(res, 403, { error: 'falta la cabecera X-Rutas' }); return; }
    regenerar(true).then((ok) => sendJSON(res, ok ? 200 : 500, { ok })); return;
  }
  sendJSON(res, 404, { error: 'no existe' });
}

// ---------------- servidor ----------------
const server = http.createServer((req, res) => {
  // Lo primero, el Host: con uno ajeno no sale nada, ni el HTML con window.DATA.
  if (!hostOk(req)) { sendText(res, 403, 'host no permitido'); return; }
  const url = (req.url || '/').split('?')[0];

  if (url === '/health') { sendText(res, 200, 'ok'); return; }

  // La API de la extensión tiene su propia puerta (su Origin); la del panel, la suya (abajo).
  if (url.startsWith('/api/ext/')) { atenderExtension(req, res, url); return; }

  if (url.startsWith('/api/')) {
    // Defensa en profundidad frente al CSRF, además de X-Rutas: nada de otra web llega a la API.
    if (!deAqui(req)) { sendJSON(res, 403, { error: 'origen no permitido' }); return; }

    if (url === '/api/llave' && req.method === 'GET') {
      sendJSON(res, 200, estadoLlave()); return;
    }
    if (url === '/api/regenerate' && req.method === 'POST') {
      // Cabecera propia: un fetch desde otra web que la lleve necesita preflight, y este servidor
      // no lo autoriza; un formulario no puede ponerla. Así ninguna web ajena dispara esto.
      if (req.headers['x-rutas'] !== '1') { sendJSON(res, 403, { error: 'falta la cabecera X-Rutas' }); return; }
      regenerar(true).then((ok) => sendJSON(res, ok ? 200 : 500, { ok })); return;
    }
    sendJSON(res, 404, { error: 'no existe' }); return;
  }

  // Al cargar la página se regenera el dashboard (la rápida): recargar el navegador = carpetas al
  // día. Solo si la carga es de la ventana del panel o del usuario: el Host no basta, porque un <img>
  // o un <iframe> de otra web también piden 127.0.0.1 y dispararían escaneos de la Drive. Esos reciben
  // la última versión, sin escanear. Los alias cd-* solo los rehace el botón «Actualizar».
  if (url === '/' || url === '/index.html') {
    if (req.method !== 'GET' && req.method !== 'HEAD') {
      sendText(res, 405, 'método no permitido', { Allow: 'GET, HEAD' }); return;
    }
    if (req.method === 'GET' && deAqui(req) && esNavegacion(req)) {
      regenerar(false).then(() => serveHtml(res)); return;
    }
    serveHtml(res); return;
  }
  sendText(res, 404, 'no existe');
});

// Sirve el dashboard (leído fresco -> siempre la última versión generada)
function serveHtml(res) {
  fs.readFile(HTML, (err, buf) => {
    if (err) { sendText(res, 500, 'No se pudo leer dashboard.html.\nEjecuta: node generate-dashboard.js'); return; }
    responder(res, 200, 'text/html; charset=utf-8', buf);
  });
}

server.on('error', (e) => {
  if (e.code === 'EADDRINUSE') {
    // Ya hay un servidor en ese puerto: no es un error, simplemente salimos.
    // OJO: por eso la unidad systemd usa Restart=on-failure y NUNCA always (este exit 0
    // con el puerto ocupado la metería en un bucle de reinicios).
    console.error('El puerto ' + PORT + ' ya está en uso (servidor ya activo). OK.');
    process.exit(0);
  }
  console.error('Error del servidor:', e.message);
  process.exit(1);
});

server.listen(PORT, HOST, () => {
  console.log('✓ Dashboard sirviéndose:');
  console.log('   http://localhost:' + PORT);
});
