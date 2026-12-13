// pagina.js — lo que la extensión saca de la página de una nube y de un comando, sin el servidor ni chrome.*. Pura y sin
// imports, como rutas.js: la cargan también los tests (tests/comun.js).

export const OPCIONALES = {
  dropbox: ['https://www.dropbox.com/*'],
  onedrive: ['https://onedrive.live.com/*', 'https://*.sharepoint.com/*'],
};

function url(texto) {
  try {
    const u = new URL(texto);
    return u.protocol === 'https:' ? u : null;
  } catch (e) {
    return null;
  }
}

// La nube de una página: 'gdrive', 'dropbox', 'onedrive' o '' (otra web, o una que no es https).
export function nubeDeUrl(texto) {
  const u = url(texto);
  if (!u) return '';
  if (u.hostname === 'drive.google.com') return 'gdrive';
  if (u.hostname === 'www.dropbox.com' || u.hostname === 'dropbox.com') return 'dropbox';
  if (u.hostname === 'onedrive.live.com' || u.hostname.endsWith('.sharepoint.com')) return 'onedrive';
  return '';
}

// La clave con la que se recuerda la carpeta que elegiste cuando varias coinciden: el ID de la carpeta en Drive, la ruta
// en Dropbox, el id de OneDrive o, si no hay nada de eso, el título. My Drive no lleva ID y cada cuenta tiene la suya: su
// clave lleva el número de la sesión (/u/1/ o authuser; sin él, la 0). '' = no es la página de una carpeta de una nube.
export function clavePagina(texto, titulo) {
  const u = url(texto);
  const nube = nubeDeUrl(texto);
  if (!u || !nube) return '';
  if (nube === 'gdrive') {
    const m = /\/folders\/([A-Za-z0-9_-]{10,200})/.exec(u.pathname);
    const id = m ? m[1] : u.searchParams.get('id');
    if (id) return 'gdrive:' + id;
    const segs = u.pathname.split('/').filter(Boolean);
    if (!segs.includes('my-drive')) return '';
    const iu = segs.indexOf('u');
    const cuenta = iu !== -1 ? segs[iu + 1] : u.searchParams.get('authuser') || '0';
    return /^\d{1,3}$/.test(cuenta || '') ? 'gdrive:my-drive:' + cuenta : '';
  }
  if (nube === 'dropbox') return /^\/home(\/|$)/.test(u.pathname) ? 'dropbox:' + decodeURIComponent(u.pathname) : '';
  const id = u.searchParams.get('id') || u.searchParams.get('RootFolder');
  return 'onedrive:' + u.hostname + ':' + (id || 'titulo:' + String(titulo || ''));
}

// El nombre de la carpeta (el último tramo) y la ruta acortada del chip: «…/» y los tres últimos tramos.
export function nombreDe(abs) {
  const p = String(abs).split('/').filter(Boolean);
  return p.length ? p[p.length - 1] : String(abs);
}

export function rutaCorta(abs) {
  const p = String(abs).split('/').filter(Boolean);
  return p.length <= 3 ? String(abs) : '…/' + p.slice(-3).join('/');
}

// El comando, en trozos para pintarlo: los argumentos de los toggles activos, aparte (los `warn`, en ámbar), y en lo
// demás un corte posible tras cada «/», para que una ruta larga parta por sus carpetas. La copia es siempre el texto
// entero, nunca esto.
export function trozosComando(comando, cli, toggles) {
  const flags = (cli && cli.toggles ? cli.toggles : [])
    .filter((t) => t.args && (toggles || []).includes(t.id))
    .map((t) => ({ args: t.args, warn: !!t.warn }));
  const out = [];
  let resto = String(comando);
  while (resto) {
    let mejor = null;
    for (const f of flags) {
      const i = resto.indexOf(' ' + f.args);
      const fin = i + 1 + f.args.length;
      if (i !== -1 && (fin === resto.length || resto[fin] === ' ') && (!mejor || i < mejor.i)) mejor = { i, f };
    }
    if (!mejor) {
      out.push({ texto: resto, tipo: 'texto' });
      break;
    }
    out.push({ texto: resto.slice(0, mejor.i + 1), tipo: 'texto' });
    out.push({ texto: mejor.f.args, tipo: mejor.f.warn ? 'warn' : 'flag' });
    resto = resto.slice(mejor.i + 1 + mejor.f.args.length);
  }
  return out.filter((x) => x.texto);
}
