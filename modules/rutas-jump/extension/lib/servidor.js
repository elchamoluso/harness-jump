// servidor.js — hablar con rutas-jump (serve-dashboard.js) en este equipo: solo 127.0.0.1 o localhost, en el puerto de
// las opciones, y nada más. El servidor reconoce lo que pide una extensión por las cabeceras Sec-Fetch-* que pone
// Chrome (ninguna web puede ponerlas); la respuesta se lee por el permiso de host del manifest, sin CORS.

export const PUERTO = 7777;
const HOSTS = ['127.0.0.1', 'localhost'];

export async function ajustes() {
  const { ajustes: a } = await chrome.storage.local.get('ajustes');
  const puerto = Number(a && a.puerto);
  return {
    puerto: Number.isInteger(puerto) && puerto > 0 && puerto < 65536 ? puerto : PUERTO,
    boton: !(a && a.boton === false),
  };
}

// estado: «apagado» (nadie contesta), «antiguo» (contesta, pero sin la API de la extensión: 404, un rutas-jump de antes
// o otro programa en ese puerto), «origen» (la rechaza: 403) o «error».
export class ErrorServidor extends Error {
  constructor(estado, detalle) {
    super(estado + (detalle ? ': ' + detalle : ''));
    this.estado = estado;
  }
}

// El host que contestó la última vez va primero: en ChromeOS puede que solo llegue uno de los dos.
let preferido = HOSTS[0];

async function pedir(ruta, { metodo = 'GET', cabeceras = {}, espera = 5000, puerto } = {}) {
  const p = puerto || (await ajustes()).puerto;
  for (const host of [preferido, ...HOSTS.filter((x) => x !== preferido)]) {
    const ctrl = new AbortController();
    const reloj = setTimeout(() => ctrl.abort(), espera);
    let r;
    try {
      r = await fetch(`http://${host}:${p}${ruta}`, {
        method: metodo, headers: cabeceras, signal: ctrl.signal, cache: 'no-store', credentials: 'omit', redirect: 'error',
      });
    } catch (e) {
      continue; // este host no contesta: el siguiente
    } finally {
      clearTimeout(reloj);
    }
    preferido = host;
    const donde = `${host}:${p}`;
    if (r.status === 403) throw new ErrorServidor('origen', donde);
    if (r.status === 404) throw new ErrorServidor('antiguo', donde);
    if (!r.ok || !(r.headers.get('content-type') || '').includes('application/json')) {
      throw new ErrorServidor('error', `${donde} → ${r.status}`);
    }
    try {
      return { cuerpo: await r.json(), host: donde };
    } catch (e) {
      throw new ErrorServidor('error', `${donde}: JSON`);
    }
  }
  throw new ErrorServidor('apagado', `${HOSTS.join(' / ')}:${p}`);
}

// La primera carga puede regenerar el índice (hasta ~10 s con la caché de la nube fría): por eso las esperas largas.
export function datos(opciones) {
  return pedir('/api/ext/datos', { espera: 20000, ...opciones });
}

export function resolver({ url, titulo, migas }) {
  const q = new URLSearchParams();
  q.set('url', String(url || ''));
  if (titulo) q.set('titulo', String(titulo).slice(0, 1024));
  for (const m of (migas || []).slice(0, 64)) q.append('miga', String(m).slice(0, 1024));
  return pedir('/api/ext/resolver?' + q, { espera: 20000 });
}

export function llave() {
  return pedir('/api/ext/llave');
}

// La regeneración completa: con muchas carpetas y la caché fría, minutos.
export function actualizar() {
  return pedir('/api/ext/actualizar', { metodo: 'POST', cabeceras: { 'X-Rutas': '1' }, espera: 180000 });
}
