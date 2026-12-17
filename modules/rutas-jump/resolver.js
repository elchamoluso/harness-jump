/*
 * resolver.js — De la carpeta que está abierta en la web de una nube (Google Drive, Dropbox u OneDrive) a la suya
 * del índice, la que el panel conoce. Lo usan serve-dashboard.js (GET /api/ext/resolver) y generate-dashboard.js (la
 * nube de cada raíz). CommonJS, sin dependencias.
 *
 * La petición trae lo que ve la extensión: la URL de la pestaña, su título y las migas de pan. Se prueba en este orden:
 *   1. El ID (Google Drive, en la Mac): cada carpeta de la Drive guarda el suyo en un atributo extendido. Se leen con un
 *      solo `xattr`, primero de las carpetas que se llaman como la pestaña y, si no está, de todo el índice de esa nube
 *      (en la Mac, unas 4000 carpetas en ~0,2 s), con una caché que dura lo que el índice. Si hay IDs y el de la
 *      página no está, la carpeta no está en el índice: no se adivina por el nombre.
 *   2. La ruta de la URL (Dropbox, OneDrive y SharePoint) o la de las migas. La de la URL va desde la raíz de la nube:
 *      vale la carpeta que está justo ahí, nunca otra que solo acaba igual. Las migas dicen quién es el padre: las
 *      carpetas cuya ruta acaba igual. Si ninguna carpeta del índice encaja, no está en él, y tampoco se adivina por el
 *      nombre.
 *   3. El nombre de la pestaña.
 * Una Unidad compartida puede llevar en su carpeta local un número que la web no enseña («Norte (1)»): vale con él y sin
 * él. Su raíz se conoce por su ID, así que, si no está por el ID, se busca por su nombre solo entre las Unidades.
 * Varias carpetas posibles = varias en la respuesta, y elige el usuario.
 *
 * Solo devuelve carpetas del índice (datos.json): nada que venga en la petición se usa como ruta ni se abre, y
 * `xattr` solo recibe rutas del índice.
 */
'use strict';
const fs = require('fs');
const path = require('path');
const { execFile } = require('child_process');

const NUBES = ['gdrive', 'dropbox', 'onedrive'];
// El nombre de la carpeta que marca cada nube en una ruta: la de la cuenta de Google Drive en la Mac
// (GoogleDrive-<correo>) o su montaje (/mnt/chromeos/GoogleDrive, /Volumes/GoogleDrive), y la raíz de Dropbox
// (Dropbox, Dropbox (Equipo)…) o de OneDrive (OneDrive-Personal, OneDrive - Empresa, OneDrive-SharedLibraries-…).
const MARCA = {
  gdrive: /^GoogleDrive(-.*)?$/,
  dropbox: /^Dropbox([ -].*)?$/,
  onedrive: /^OneDrive([ -].*)?$/,
};
const ATRIBUTO = 'com.google.drivefs.item-id#S';
const ID_RE = /^[A-Za-z0-9_-]{10,200}$/;
// El ID de la raíz de una Unidad compartida (o de My Drive, que la web abre en /my-drive): 0A…Uk9PVA.
const ID_UNIDAD = /^0A[A-Za-z0-9_-]+Uk9PVA$/;
// La carpeta de My Drive: la de ChromeOS y las de la Mac en cada idioma (las mismas que install.sh y
// regenerate-rutas.sh). Las Unidades cuelgan de su hermana, que también cambia de nombre con el idioma.
const MY_DRIVE = /^(MyDrive|My Drive|Mi unidad|O meu disco|Meu Drive|Mon Drive|Il mio Drive|Mein Drive)$/;
const TOPE = 50;

const nfc = (s) => String(s).normalize('NFC');
const partesDe = (p) => p.split('/').filter(Boolean);

// La nube de una raíz: la fijada (RUTAS_NUBE_<ID>: gdrive, dropbox, onedrive o «ninguna») o la de su ruta.
function nubeDeRuta(base, fijada) {
  const f = String(fijada || '').trim().toLowerCase();
  if (NUBES.includes(f)) return f;
  if (f === 'ninguna') return '';
  const partes = partesDe(String(base || ''));
  for (const n of NUBES) if (partes.some((p) => MARCA[n].test(p))) return n;
  return '';
}

// ---------------- lo que dice la página ----------------
function decodificar(s) {
  try { return decodeURIComponent(s); } catch (e) { return s; }
}

// El nombre de la carpeta, del título de la pestaña: «Carpeta - Google Drive», «Carpeta - OneDrive», «Dropbox - …».
function nombreDeTitulo(titulo) {
  const t = String(titulo || '').trim()
    .replace(/\s+[-–—|]\s+(Google Drive|Dropbox|OneDrive)$/i, '')
    .replace(/^(Dropbox|OneDrive)\s+[-–—|]\s+/i, '')
    .trim();
  return /^(Google Drive|Dropbox|OneDrive)$/i.test(t) ? '' : t;
}

// Las migas, desde la última elipsis: con la ruta larga, Drive esconde las del medio, y lo que va antes de «…» ya no
// es el padre de lo que va después.
function rastroDeMigas(migas) {
  const m = (Array.isArray(migas) ? migas : []).map((x) => String(x).trim());
  const corte = Math.max(m.lastIndexOf('…'), m.lastIndexOf('...'));
  return { rastro: m.slice(corte + 1).filter(Boolean), cortado: corte !== -1 };
}

// La pista: { nube, tipo: carpeta | raiz | otra, id, ruta, nombre, migas, cortadas, cuenta }. `cuenta` es el número de
// la sesión de Google (/u/1/), con el que la extensión recuerda qué My Drive es cuál.
function leerPista({ url, titulo, migas } = {}) {
  const p = { nube: '', tipo: 'otra', id: '', ruta: null, nombre: '', migas: [], cortadas: false, cuenta: '' };
  let u;
  try { u = new URL(String(url || '')); } catch (e) { return p; }
  if (u.protocol !== 'https:') return p;
  const host = u.hostname.toLowerCase();
  const segs = partesDe(u.pathname).map(decodificar);
  if (host === 'drive.google.com') {
    p.nube = 'gdrive';
    const iu = segs.indexOf('u');
    const cuenta = iu !== -1 ? segs[iu + 1] : u.searchParams.get('authuser');
    if (/^\d{1,3}$/.test(cuenta || '')) p.cuenta = cuenta;
    const ic = segs.indexOf('folders');
    const id = ic !== -1 ? segs[ic + 1] : (segs[segs.length - 1] === 'open' ? u.searchParams.get('id') : '');
    if (ID_RE.test(id || '')) { p.tipo = 'carpeta'; p.id = id; }
    else if (segs.includes('my-drive')) p.tipo = 'raiz';
  } else if (host === 'www.dropbox.com' || host === 'dropbox.com') {
    p.nube = 'dropbox';
    if (segs[0] === 'home') { p.ruta = segs.slice(1); p.tipo = p.ruta.length ? 'carpeta' : 'raiz'; }
  } else if (host === 'onedrive.live.com' || host.endsWith('.sharepoint.com')) {
    // OneDrive de empresa y SharePoint llevan la ruta en `id`: /personal/<usuario>/<biblioteca>/… o
    // /sites/<sitio>/<biblioteca>/…, y lo que va tras la biblioteca es la ruta dentro de la carpeta sincronizada. El
    // OneDrive personal lleva un ID opaco: va por el nombre.
    p.nube = 'onedrive';
    const id = u.searchParams.get('id') || u.searchParams.get('RootFolder') || '';
    if (id.startsWith('/')) {
      const partes = partesDe(id);
      p.ruta = ['personal', 'sites', 'teams'].includes(partes[0]) ? partes.slice(3) : partes;
      p.tipo = p.ruta.length ? 'carpeta' : 'raiz';
    } else if (id) p.tipo = 'carpeta';
    else if (host === 'onedrive.live.com') p.tipo = 'raiz';
  }
  ({ rastro: p.migas, cortado: p.cortadas } = rastroDeMigas(migas));
  p.nombre = nombreDeTitulo(titulo) || p.migas[p.migas.length - 1] || '';
  return p;
}

// ---------------- el índice ----------------
// Las carpetas de las raíces de una nube: la base, las de primer nivel y las de debajo, sin repetir, cada una con la
// raíz de base más larga que la contiene (como seccionDe en src/data.js).
function indiceDe(data, nube) {
  const porAbs = new Map();
  for (const s of (data.sections || []).filter((x) => x.nube === nube)) {
    const pre = s.base.endsWith('/') ? s.base : s.base + '/';
    const rutas = [s.base].concat((s.roots || []).map((r) => pre + r), (s.folders || []).map((f) => f.abs));
    for (const abs of rutas) {
      const ya = porAbs.get(abs);
      if (!ya || s.base.length > ya.base.length) porAbs.set(abs, { abs, seccion: s.id, base: s.base });
    }
  }
  return [...porAbs.values()].map((c) => {
    const partes = partesDe(nfc(c.abs));
    return { ...c, partes, ...unidadDe({ ...c, partes }, nube) };
  });
}

// La Unidad compartida de una carpeta: dónde va su nombre en la ruta (`enUnidad`, -1 si no es de ninguna) y ese nombre
// como lo enseña la web (`unidad`). Google Drive añade « (1)», « (2)»… a la carpeta local de una Unidad cuando hay otra que
// se llama igual, y lo deja aunque la otra ya no esté.
function unidadDe(c, nube) {
  const rel = nube === 'gdrive' ? rutaEnNube(c, nube) : null;
  if (!rel || rel.length < 2 || MY_DRIVE.test(rel[0])) return { enUnidad: -1, unidad: '' };
  return { enUnidad: c.partes.length - rel.length + 1, unidad: rel[1].replace(/ \(\d+\)$/, '') };
}

// ¿Se llama así la parte `i` de la ruta de una carpeta? La de su Unidad, con su número o sin él.
const seLlama = (c, i, nombre) => c.partes[i] === nombre || (i === c.enUnidad && c.unidad === nombre);
const conNombre = (indice, nombre) => indice.filter((c) => seLlama(c, c.partes.length - 1, nfc(nombre)));
const esRaizDeUnidad = (c) => c.enUnidad !== -1 && c.enUnidad === c.partes.length - 1;

// La ruta de una carpeta dentro de su nube: lo que va tras la carpeta de la nube, la primera de su raíz con la marca (una
// carpeta de dentro que se llame «Dropbox Paper» no lo es). En una biblioteca de SharePoint sincronizada
// (OneDrive-SharedLibraries-…), tras la carpeta de la biblioteca, que la URL no nombra. null = no se sabe: una raíz con
// RUTAS_NUBE_ y sin marca en su ruta.
function rutaEnNube(c, nube) {
  const enBase = partesDe(nfc(c.base)).length;
  const i = c.partes.findIndex((p, j) => j < enBase && MARCA[nube].test(p));
  if (i === -1) return null;
  return c.partes.slice(i + (nube === 'onedrive' && /^OneDrive-SharedLibraries-/i.test(c.partes[i]) ? 2 : 1));
}

// Las carpetas cuyas rutas acaban como el rastro, con el máximo de nombres seguidos en común, si son al menos `minimo`.
// Con `completo`, el rastro va desde la raíz de la nube (la URL de Dropbox u OneDrive): valen las carpetas que están justo
// ahí, y ninguna cuya ruta en la nube sea otra, aunque acabe igual. Si de una no se sabe, vale si acaba como el rastro y
// lo que cuelga de su raíz no es más largo que él.
function porRastro(rastro, indice, nube, { completo = false, minimo = 1 } = {}) {
  const r = rastro.map(nfc);
  const cands = conNombre(indice, r[r.length - 1]);
  const comun = (c) => {
    let k = 0;
    while (k < r.length && k < c.partes.length && seLlama(c, c.partes.length - 1 - k, r[r.length - 1 - k])) k++;
    return k;
  };
  if (completo) {
    const enNube = cands.map((c) => ({ c, rel: rutaEnNube(c, nube) }));
    const exactas = enNube.filter(({ rel }) => rel && rel.length === r.length && rel.every((x, j) => x === r[j]));
    if (exactas.length) return exactas.map(({ c }) => c);
    return enNube.filter(({ c, rel }) => !rel && comun(c) === r.length
      && c.partes.length - partesDe(nfc(c.base)).length <= r.length).map(({ c }) => c);
  }
  const mejor = Math.max(0, ...cands.map(comun));
  return mejor >= minimo ? cands.filter((c) => comun(c) === mejor) : [];
}

// La raíz de la nube (My Drive, la de Dropbox, la de OneDrive): las raíces que cuelgan de la carpeta de la cuenta
// (Google Drive) o que son la de la nube. Si hay varias, las que se llaman como la pestaña (sin espacios ni
// mayúsculas: «My Drive» es «MyDrive» en ChromeOS).
function raices(data, nube, nombre) {
  const suelto = (s) => nfc(s).toLowerCase().replace(/[\s_-]+/g, '');
  const cands = indiceDe(data, nube).filter((c) => {
    if (c.abs !== c.base) return false;
    const n = c.partes.length;
    return nube === 'gdrive' ? n >= 2 && MARCA.gdrive.test(c.partes[n - 2]) : MARCA[nube].test(c.partes[n - 1] || '');
  });
  const iguales = nombre ? cands.filter((c) => suelto(c.partes[c.partes.length - 1]) === suelto(nombre)) : [];
  return cands.length > 1 && iguales.length ? iguales : cands;
}

// ---------------- los IDs de Google Drive (xattr) ----------------
// Lee los IDs de unas rutas del índice en tandas, con `xattr -v -p` (una línea «ruta: id» por cada una que lo tiene;
// las demás dan un error y salida 1, que no importa). Sin `xattr`, o donde las carpetas no los guardan (el montaje de
// ChromeOS), no hay IDs y se sigue por las migas y el nombre.
function tanda(rutas, env) {
  return new Promise((resolve) => {
    execFile('xattr', ['-v', '-p', ATRIBUTO, ...rutas],
      { env, timeout: 5000, killSignal: 'SIGKILL', maxBuffer: 16 * 1024 * 1024 }, (err, stdout) => {
        if (err && err.code === 'ENOENT') { resolve(null); return; }
        const ids = new Map();
        for (const linea of String(stdout || '').split('\n')) {
          const i = linea.lastIndexOf(': ');
          const id = i > 0 ? linea.slice(i + 2).trim() : '';
          if (ID_RE.test(id)) ids.set(nfc(linea.slice(0, i)), id);
        }
        resolve(ids);
      });
  });
}

// ---------------- el resolutor ----------------
function crearResolutor({ archivo, env = process.env } = {}) {
  let datos = { version: '', data: null };
  let cache = { version: '', ids: new Map() };   // abs -> id ('' = sin ID), mientras no cambie el índice
  let sinXattr = false;

  function cargar() {
    const st = fs.statSync(archivo);
    const version = st.mtimeMs + ':' + st.size;
    if (version !== datos.version) datos = { version, data: JSON.parse(fs.readFileSync(archivo, 'utf8')) };
    return datos;
  }

  async function leerIds(rutas, version) {
    if (cache.version !== version) cache = { version, ids: new Map() };
    const faltan = rutas.filter((r) => !cache.ids.has(r));
    for (let i = 0; i < faltan.length && !sinXattr;) {
      const lote = [];
      let bytes = 0;
      while (i < faltan.length && lote.length < 400 && bytes < 200000) { bytes += Buffer.byteLength(faltan[i]) + 1; lote.push(faltan[i++]); }
      const leidos = await tanda(lote, env);
      if (!leidos) { sinXattr = true; break; }
      for (const r of lote) cache.ids.set(r, leidos.get(nfc(r)) || '');
    }
    return cache.ids;
  }

  async function porId(id, nombre, indice, version) {
    const iguales = nombre ? conNombre(indice, nombre) : [];
    let ids = await leerIds(iguales.map((c) => c.abs), version);
    const hits = iguales.filter((c) => ids.get(c.abs) === id);
    if (hits.length) return { hits, concluyente: true, ids };
    ids = await leerIds(indice.map((c) => c.abs), version);
    return { hits: indice.filter((c) => ids.get(c.abs) === id), concluyente: indice.some((c) => ids.get(c.abs)), ids };
  }

  async function resolver(entrada) {
    const p = leerPista(entrada);
    const salida = (cands, metodo, exacta, motivo) => ({
      nube: p.nube, cuenta: p.cuenta, metodo, exacta: exacta && cands.length === 1,
      carpetas: cands.slice(0, TOPE).map((c) => ({ abs: c.abs, seccion: c.seccion })),
      mas: cands.length > TOPE, ...(cands.length ? {} : { motivo }),
    });
    if (!p.nube) return salida([], '', false, 'no-es-nube');
    if (p.tipo === 'otra') return salida([], '', false, 'no-es-carpeta');
    const { data, version } = cargar();
    let indice = indiceDe(data, p.nube);
    if (!indice.length) return salida([], '', false, 'sin-raices');

    if (p.tipo === 'raiz') return salida(raices(data, p.nube, p.nombre), 'raiz', false, 'no-encontrada');
    if (p.id) {
      const { hits, concluyente, ids } = await porId(p.id, p.nombre, indice, version);
      if (hits.length) return salida(hits, 'id', true);
      if (ID_UNIDAD.test(p.id)) {
        // La raíz de una Unidad. Las que tienen ID no son esta; de una raíz con RUTAS_NUBE_ y sin la marca en su ruta no se
        // sabe si cuelga de las Unidades, y vale solo si no hay otra.
        const c = (p.nombre ? conNombre(indice, p.nombre) : []).filter((x) => !ids.get(x.abs));
        const raicesU = c.filter(esRaizDeUnidad);
        return salida(raicesU.length ? raicesU : c.filter((x) => !rutaEnNube(x, p.nube)), 'titulo', false, 'no-encontrada');
      }
      if (concluyente) return salida([], 'id', true, 'no-encontrada');
      // No es la raíz de una Unidad: si hay otra que encaje, la raíz de una Unidad que se llama igual sobra.
      const sinRaices = indice.filter((c) => !esRaizDeUnidad(c));
      if (p.nombre && conNombre(sinRaices, p.nombre).length) indice = sinRaices;
    }
    if (p.ruta && p.ruta.length) {
      return salida(porRastro(p.ruta, indice, p.nube, { completo: true }), 'ruta', false, 'no-encontrada');
    }
    if (p.migas.length) {
      // La primera miga suele ser «My Drive» o «Shared drives» en el idioma de la web, que no tiene por qué ser el de la
      // carpeta local; las demás son nombres de carpetas. Tras una elipsis, todas lo son.
      const minimo = p.cortadas ? p.migas.length : Math.max(1, p.migas.length - 1);
      const c = porRastro(p.migas, indice, p.nube, { minimo });
      if (c.length || p.migas.length > 1) return salida(c, 'migas', false, 'no-encontrada');
    }
    if (p.nombre) {
      const c = conNombre(indice, p.nombre);
      if (c.length) return salida(c, 'titulo', false);
    }
    return salida([], '', false, 'no-encontrada');
  }

  return { resolver };
}

module.exports = { NUBES, nubeDeRuta, leerPista, crearResolutor };
