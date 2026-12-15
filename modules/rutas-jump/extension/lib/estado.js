// estado.js — lo que recuerda la extensión, en este navegador y nunca fuera de él:
//   - la CLI elegida y sus preferencias, en chrome.storage.local, sin los toggles `warn` (la regla es la del panel del
//     7777: leerPrefs y prefsAGuardar, en rutas.js). Esos viven solo en chrome.storage.session, en memoria: los
//     comparten el panel lateral y el botón de la página, y vuelven a su `default` al cerrar el navegador;
//   - la carpeta que elegiste cuando varias coincidían con una página (elegidas, por la clave de lib/pagina.js).
import { leerPrefs, prefsAGuardar, cliPorDefecto } from './rutas.js';

const ELEGIDAS_MAX = 500;

function idsWarn(cli) {
  return (cli.toggles || []).filter((t) => t.warn).map((t) => t.id);
}

export async function leerPreferencias(clis) {
  const [{ prefs, cli }, { warn }] = await Promise.all([
    chrome.storage.local.get(['prefs', 'cli']),
    chrome.storage.session.get('warn'),
  ]);
  const out = leerPrefs(prefs || {}, clis);
  for (const c of clis) {
    const enSesion = warn && Array.isArray(warn[c.id]) ? warn[c.id] : null;
    if (!enSesion) continue;
    const w = idsWarn(c);
    out[c.id].toggles = out[c.id].toggles.filter((id) => !w.includes(id)).concat(enSesion.filter((id) => w.includes(id)));
  }
  // La CLI elegida, si está instalada; si no, la primera que lo esté (cliPorDefecto).
  return { prefs: out, cli: cliPorDefecto(clis, cli) };
}

export async function guardarPreferencias(prefs, cliId, clis) {
  const warn = {};
  for (const c of clis) {
    if (prefs[c.id]) warn[c.id] = (prefs[c.id].toggles || []).filter((id) => idsWarn(c).includes(id));
  }
  await Promise.all([
    chrome.storage.local.set({ prefs: prefsAGuardar(prefs, clis), cli: cliId }),
    chrome.storage.session.set({ warn }),
  ]);
}

// La carpeta de una página: la única que hay o, si hay varias, la que elegiste para esa página, mientras siga entre las
// que coinciden. null = te toca elegir.
export async function elegida(clave, carpetas) {
  if (carpetas.length === 1) return { abs: carpetas[0].abs, porTi: false };
  if (!clave || !carpetas.length) return null;
  const { elegidas } = await chrome.storage.local.get('elegidas');
  const abs = elegidas && elegidas[clave];
  return abs && carpetas.some((c) => c.abs === abs) ? { abs, porTi: true } : null;
}

// abs vacío olvida la elección. Se guardan las ELEGIDAS_MAX últimas.
export async function recordar(clave, abs) {
  if (!clave) return;
  const { elegidas } = await chrome.storage.local.get('elegidas');
  const e = { ...(elegidas || {}) };
  delete e[clave];
  if (abs) e[clave] = abs;
  const claves = Object.keys(e);
  for (const k of claves.slice(0, Math.max(0, claves.length - ELEGIDAS_MAX))) delete e[k];
  await chrome.storage.local.set({ elegidas: e });
}
