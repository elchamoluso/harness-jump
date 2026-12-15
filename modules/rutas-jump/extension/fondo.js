// fondo.js — el service worker. Abre el panel lateral con el icono de la barra, pone el botón en Dropbox y OneDrive
// cuando les das permiso (en Google Drive lo pone el manifest) y contesta al botón de la página (en-pagina.js): un
// content script no puede llamar a 127.0.0.1, así que le pide aquí el estado y el comando. Nunca ejecuta nada: el
// comando solo se copia, y lo copia la página con tu clic.
import { buildCommand, seccionDe, cliInstalada } from './lib/rutas.js';
import * as servidor from './lib/servidor.js';
import { leerPreferencias, elegida } from './lib/estado.js';
import { OPCIONALES, clavePagina } from './lib/pagina.js';

const LOGOS = ['claudecode', 'codex', 'antigravity'];

chrome.runtime.onInstalled.addListener(configurar);
chrome.runtime.onStartup.addListener(configurar);
chrome.permissions.onAdded.addListener(registrarBoton);
chrome.permissions.onRemoved.addListener(registrarBoton);

async function configurar() {
  await chrome.sidePanel.setPanelBehavior({ openPanelOnActionClick: true }).catch(() => {});
  await registrarBoton();
}

// El botón en Dropbox y OneDrive, solo en las nubes con permiso.
async function registrarBoton() {
  const ya = await chrome.scripting.getRegisteredContentScripts();
  if (ya.length) await chrome.scripting.unregisterContentScripts({ ids: ya.map((s) => s.id) });
  const matches = [];
  for (const origins of Object.values(OPCIONALES)) {
    if (await chrome.permissions.contains({ origins })) matches.push(...origins);
  }
  if (matches.length) {
    await chrome.scripting.registerContentScripts([
      { id: 'en-pagina', matches, js: ['en-pagina.js'], runAt: 'document_idle', persistAcrossSessions: true },
    ]);
  }
}

// ---------------- el botón de la página ----------------

chrome.runtime.onMessage.addListener((msg, sender, responder) => {
  if (sender.id !== chrome.runtime.id || !msg || typeof msg !== 'object') return undefined;
  if (msg.tipo === 'abrir-panel' && sender.tab) {
    // Sin await delante: Chrome solo abre el panel dentro del gesto (el clic que mandó el mensaje).
    chrome.sidePanel.open({ tabId: sender.tab.id }).catch(() => {});
    return undefined;
  }
  if (msg.tipo === 'estado-boton' && sender.tab) {
    estadoBoton(pagina(msg.pagina)).then(responder, () => responder({ estado: 'error' }));
    return true;
  }
  if (msg.tipo === 'recursos-boton' && sender.tab) {
    recursosBoton().then(responder, () => responder(null));
    return true;
  }
  if (msg.tipo === 'datos-cambiaron') cache = null;
  return undefined;
});

// Lo que manda la página, como texto y con los límites del servidor.
function pagina(p) {
  const texto = (x, max) => String(x == null ? '' : x).slice(0, max);
  return {
    url: texto(p && p.url, 4096),
    titulo: texto(p && p.titulo, 1024),
    migas: Array.isArray(p && p.migas) ? p.migas.slice(0, 64).map((m) => texto(m, 1024)) : [],
  };
}

// El índice, un minuto en memoria: cada carpeta que abres en la nube pide un estado.
let cache = null;
async function datosEnCache() {
  if (cache && Date.now() - cache.t < 60000) return cache.datos;
  const { cuerpo } = await servidor.datos();
  cache = { datos: cuerpo, t: Date.now() };
  return cuerpo;
}

async function estadoBoton(p) {
  if (!(await servidor.ajustes()).boton) return { estado: 'oculto' };
  let datos;
  let res;
  try {
    [datos, res] = await Promise.all([datosEnCache(), servidor.resolver(p).then((r) => r.cuerpo)]);
  } catch (e) {
    return { estado: e instanceof servidor.ErrorServidor ? e.estado : 'error' };
  }
  if (!res.carpetas.length) {
    return { estado: res.motivo === 'no-encontrada' || res.motivo === 'sin-raices' ? res.motivo : 'oculto' };
  }
  const foco = await elegida(clavePagina(p.url, p.titulo), res.carpetas);
  if (!foco) return { estado: 'varias', n: res.carpetas.length, mas: !!res.mas };
  const clis = (datos.launchers && datos.launchers.clis) || [];
  const { prefs, cli } = await leerPreferencias(clis);
  if (!cli) return { estado: 'sin-clis' };
  // leerPreferencias da la primera instalada si la elegida no lo está: si esta no lo está, no lo está ninguna.
  if (!cliInstalada(cli)) return { estado: 'sin-instalar' };
  const vault = datos.llaveAmbito ? await servidor.llave().then((r) => r.cuerpo, () => null) : null;
  const pref = prefs[cli.id];
  const comando = buildCommand({
    cli, modo: pref.modo, toggles: pref.toggles, abs: foco.abs, vault, ambito: datos.llaveAmbito || '',
    seccion: seccionDe(foco.abs, datos.sections),
  });
  const modo = (cli.modos || []).find((m) => m.id === pref.modo) || null;
  return {
    estado: comando ? 'listo' : 'sin-comando',
    comando,
    abs: foco.abs,
    cli: { id: cli.id, name: cli.name, bin: cli.bin, logo: cli.logo || '', icon: cli.icon || '' },
    modo: modo ? { id: modo.id, label: modo.label } : null,
    warn: (cli.toggles || []).some((t) => t.warn && pref.toggles.includes(t.id)),
  };
}

// Lo que pinta el botón dentro de su shadow root, leído de la propia extensión: la página no puede cargar nada de ella.
// :root pasa a :host, porque dentro de un shadow root :root no es nadie. Y el oscuro del sistema
// (:root:not([data-theme="light"])) pasa a :host a secas: desde dentro, :host no admite más selectores pegados.
let recursos = null;
async function recursosBoton() {
  if (recursos) return recursos;
  const leer = (ruta) => fetch(chrome.runtime.getURL(ruta)).then((r) => {
    if (!r.ok) throw new Error(ruta);
    return r;
  });
  const texto = (ruta) => leer(ruta).then((r) => r.text());
  const [marca, propio, simbolo, mas, fuente, ...logos] = await Promise.all([
    texto('marca/harness-jump.css'), texto('en-pagina.css'), texto('marca/symbol.svg'), texto('marca/ui/more.svg'),
    leer('marca/fuentes/lexend-variable.woff2').then((r) => r.arrayBuffer()),
    ...LOGOS.map((l) => texto(`logos/${l}.svg`)),
  ]);
  recursos = {
    css: marca.replace(/:root:not\(\[data-theme="light"\]\)/g, ':host').replace(/:root\b/g, ':host') + '\n' + propio,
    simbolo,
    mas,
    logos: Object.fromEntries(LOGOS.map((l, i) => [l, logos[i]])),
    fuente: base64(fuente),
  };
  return recursos;
}

function base64(buffer) {
  const bytes = new Uint8Array(buffer);
  let s = '';
  for (let i = 0; i < bytes.length; i += 0x8000) s += String.fromCharCode(...bytes.subarray(i, i + 0x8000));
  return btoa(s);
}
