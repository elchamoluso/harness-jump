// panel.js — el panel lateral. Enseña la carpeta local de la carpeta de la nube que tienes delante (Google Drive, Dropbox
// u OneDrive) y copia el comando que abre en ella el agente que elijas, como el panel del 7777; además busca carpetas y
// enseña los favoritos y los comandos. Solo habla con rutas-jump en este equipo (lib/servidor.js) y nunca ejecuta nada:
// copia texto al portapapeles. Todo lo que viene del índice (nombres de carpetas…) entra como texto, nunca como HTML.
import { buildCommand, cdCommand, seccionDe, filterFolders, filterCommands, SEARCH_CAP, cliInstalada, sinComando } from './lib/rutas.js';
import * as servidor from './lib/servidor.js';
import { leerPreferencias, guardarPreferencias, elegida, recordar } from './lib/estado.js';
import { clavePagina, nubeDeUrl, nombreDe, rutaCorta, trozosComando } from './lib/pagina.js';

const t = (clave, ...subs) => chrome.i18n.getMessage(clave, subs.map(String)) || clave;
// Para las claves que salen de launchers.json (un id con guion no es un nombre de mensaje válido): '' si no hay.
const msg = (clave, subs) => (/^[A-Za-z0-9_]+$/.test(clave) ? chrome.i18n.getMessage(clave, subs) : '');
const VISTAS = ['carpeta', 'buscar', 'favoritos', 'comandos'];

const E = {
  conexion: 'busy', // busy · ok · apagado · antiguo · origen · error
  host: '',
  datos: null,
  vault: null,
  ventana: null,
  tab: null,
  pagina: null,
  res: null,
  foco: null, // { abs, porTi }
  resolviendo: false,
  eligiendo: false,
  vista: 'carpeta',
  q: '',
  seleccion: null,
  prefs: {},
  cli: null,
  actualizando: false,
};

// ---------------- DOM ----------------

function h(tag, attrs, ...hijos) {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (v == null || v === false) continue;
    if (k === 'class') el.className = v;
    else if (k.startsWith('on')) el.addEventListener(k.slice(2), v);
    else el.setAttribute(k, v === true ? '' : String(v));
  }
  for (const c of hijos.flat(Infinity)) {
    if (c != null && c !== false) el.append(c instanceof Node ? c : document.createTextNode(String(c)));
  }
  return el;
}
const icono = (nombre) => h('i', { class: 'ic ic-' + nombre, 'aria-hidden': 'true' });
const $ = (id) => document.getElementById(id);

function logoCli(cli) {
  if (cli && cli.logo && LOGOS.has(cli.logo)) return h('img', { src: `logos/${cli.logo}.svg`, alt: '' });
  return h('span', { class: 'logo-cli', 'aria-hidden': 'true' }, (cli && (cli.icon || cli.bin || '?').slice(0, 2)) || '?');
}
const LOGOS = new Set(['claudecode', 'codex', 'antigravity']);

// Por qué una CLI no tiene comando en esa sección, dicho para la persona ('' si lo tiene): no está instalada en este
// equipo, o la raíz se abre con su propio lanzador, que envuelve a Claude Code. Su opción sale entonces en gris.
function porQueNo(c, seccion) {
  const por = sinComando(c, seccion);
  if (por === 'no-instalada') return t('cli_no_instalada', c.name || c.bin || c.id);
  return por === 'lanzador' ? t('boton_pagina_solo_claude') : '';
}

// Los textos de launchers.json (modos y toggles) son de quien lo escribe; los conocidos salen traducidos.
const nombreModo = (m) => msg('modo_' + m.id) || m.label || m.id;
const nombreToggle = (cli, tg) => msg(`toggle_${cli.id}_${tg.id}`) || msg('toggle_' + tg.id) || tg.label || tg.id;
function frase(cli, modoId) {
  const m = (cli.modos || []).find((x) => x.id === modoId);
  return (m && msg('accion_' + m.id, [cli.name || cli.bin || ''])) || [m && m.label, cli.name].filter(Boolean).join(' · ');
}

// ---------------- copiar ----------------

let relojTostada = 0;
function tostada(texto) {
  const caja = $('tostada');
  caja.querySelector('span').textContent = texto;
  caja.hidden = false;
  clearTimeout(relojTostada);
  relojTostada = setTimeout(() => { caja.hidden = true; }, 1800);
}

async function copiar(texto, boton, warn = false) {
  if (!texto) return;
  let ok = false;
  try {
    await navigator.clipboard.writeText(texto);
    ok = true;
  } catch (e) {
    const area = h('textarea', { readonly: true, 'aria-hidden': 'true', style: 'position:fixed;opacity:0' });
    area.value = texto;
    document.body.append(area);
    area.select();
    try { ok = document.execCommand('copy'); } catch (e2) { ok = false; }
    area.remove();
    if (boton) boton.focus();
  }
  tostada(!ok ? t('toast_no_copiado') : warn ? t('toast_copiado_warn') : t('toast_copiado'));
  if (ok && boton && boton.classList.contains('hj-copy')) {
    boton.dataset.state = 'copied';
    setTimeout(() => { boton.dataset.state = 'idle'; }, 1400);
  }
}

// ---------------- datos, pestaña y servidor ----------------

async function cargarDatos() {
  E.conexion = 'busy';
  pintar();
  try {
    const { cuerpo, host } = await servidor.datos();
    E.datos = cuerpo;
    E.host = host;
    E.conexion = 'ok';
    const clis = (cuerpo.launchers && cuerpo.launchers.clis) || [];
    const { prefs, cli } = await leerPreferencias(clis);
    E.prefs = prefs;
    E.cli = cli;
    await refrescarLlave();
  } catch (e) {
    E.datos = null;
    E.conexion = e instanceof servidor.ErrorServidor ? e.estado : 'error';
  }
  pintar();
}

// Como el panel del 7777: si no se puede saber cómo está la bóveda, cuenta como cerrada (el comando lleva el unlock).
async function refrescarLlave() {
  if (!E.datos || !E.datos.llaveAmbito) {
    E.vault = null;
    return;
  }
  try {
    E.vault = (await servidor.llave()).cuerpo;
  } catch (e) {
    E.vault = E.vault && E.vault.instalada
      ? { ...E.vault, error: true, ambitos: (E.vault.ambitos || []).map((a) => ({ ...a, estado: 'desconocido' })) }
      : null;
  }
}

let turno = 0;
let relojMirar = 0;
const programar = () => {
  clearTimeout(relojMirar);
  relojMirar = setTimeout(mirarPestana, 250);
};

async function mirarPestana() {
  const n = ++turno;
  const [tab] = await chrome.tabs.query({ active: true, windowId: E.ventana });
  let pagina = null;
  if (tab) {
    // El content script da también las migas; sin él (otra web), la URL y el título que deja ver el permiso de host.
    pagina = await chrome.tabs.sendMessage(tab.id, { tipo: 'pagina' }).catch(() => null);
    if (!pagina && tab.url) pagina = { url: tab.url, titulo: tab.title || '', migas: [] };
  }
  if (n !== turno) return;
  const cambio = !E.pagina || !pagina || E.pagina.url !== pagina.url || E.tab?.id !== tab?.id;
  E.tab = tab || null;
  E.pagina = pagina;
  if (cambio) E.eligiendo = false;
  if (!pagina || !nubeDeUrl(pagina.url) || !E.datos) {
    E.res = null;
    E.foco = null;
    pintar();
    return;
  }
  E.resolviendo = true;
  if (cambio) {
    E.res = null;
    E.foco = null;
  }
  pintar();
  try {
    const { cuerpo } = await servidor.resolver(pagina);
    if (n !== turno) return;
    E.res = cuerpo;
    E.foco = await elegida(clavePagina(pagina.url, pagina.titulo), cuerpo.carpetas);
  } catch (e) {
    if (n !== turno) return;
    E.res = null;
    E.foco = null;
    if (e instanceof servidor.ErrorServidor && e.estado !== 'error') {
      E.conexion = e.estado;
      E.datos = null;
    }
  }
  E.resolviendo = false;
  pintar();
}

// Cambió algo que usa también el botón de la página: que vuelva a pedir su estado.
function avisarPagina() {
  if (E.tab) chrome.tabs.sendMessage(E.tab.id, { tipo: 'refrescar' }).catch(() => {});
}

async function actualizarIndice() {
  if (E.actualizando) return;
  E.actualizando = true;
  E.conexion = 'busy';
  pintar();
  let ok = false;
  try {
    ok = !!(await servidor.actualizar()).cuerpo.ok;
  } catch (e) {
    ok = false;
  }
  E.actualizando = false;
  chrome.runtime.sendMessage({ tipo: 'datos-cambiaron' }).catch(() => {});
  await cargarDatos();
  await mirarPestana();
  avisarPagina();
  tostada(ok ? t('actualizado') : t('actualizar_fallo'), ok);
}

// ---------------- preferencias ----------------

function cambiarPrefs(cambio) {
  const clis = (E.datos.launchers && E.datos.launchers.clis) || [];
  E.prefs = { ...E.prefs, [E.cli.id]: { ...E.prefs[E.cli.id], ...cambio } };
  guardarPreferencias(E.prefs, E.cli.id, clis).then(avisarPagina);
  pintar();
}

function elegirCli(id) {
  const clis = (E.datos.launchers && E.datos.launchers.clis) || [];
  E.cli = clis.find((c) => c.id === id) || E.cli;
  guardarPreferencias(E.prefs, E.cli.id, clis).then(avisarPagina);
  pintar();
}

// ---------------- pintar ----------------

function pintar() {
  // Lo que tenía el foco lo recupera después (data-foco), con el cursor donde estaba.
  const activo = document.activeElement;
  const clave = activo && activo.dataset ? activo.dataset.foco : '';
  const sel = activo && typeof activo.selectionStart === 'number' ? [activo.selectionStart, activo.selectionEnd] : null;

  pintarEstado();
  pintarVistas();
  $('contenido').replaceChildren(...contenido());
  ajustarRutas();

  if (clave) {
    const nuevo = document.querySelector(`[data-foco="${CSS.escape(clave)}"]`);
    if (nuevo && nuevo !== document.activeElement) {
      nuevo.focus({ preventScroll: true });
      if (sel && typeof nuevo.setSelectionRange === 'function') nuevo.setSelectionRange(sel[0], sel[1]);
    }
  }
}

function pintarEstado() {
  const c = $('conexion');
  const busy = E.conexion === 'busy' || E.resolviendo || E.actualizando;
  c.dataset.state = busy ? 'busy' : E.conexion === 'ok' ? 'ok' : E.conexion === 'apagado' ? 'off' : 'error';
  c.textContent = E.actualizando ? t('estado_actualizando')
    : busy ? (E.datos ? t('estado_buscando') : t('estado_conectando'))
      : E.conexion === 'ok' ? t('estado_conectado', E.host)
        : E.conexion === 'apagado' ? t('estado_apagado')
          : E.conexion === 'origen' || E.conexion === 'antiguo' ? t('estado_' + E.conexion) : t('estado_error');

  const b = $('boveda');
  const a = ambitoBoveda();
  b.hidden = !a;
  if (a) {
    b.dataset.state = a.estado === 'abierta' ? 'ok' : a.estado === 'en-claro' ? 'error' : 'locked';
    b.textContent = a.estado === 'abierta' ? t('boveda_abierta', a.ambito)
      : a.estado === 'en-claro' ? t('boveda_en_claro', a.ambito) : t('boveda_cerrada', a.ambito);
  }
  $('actualizar').disabled = E.actualizando || !E.datos;
}

function ambitoBoveda() {
  const ambito = E.datos && E.datos.llaveAmbito;
  if (!ambito || !E.vault || !E.vault.instalada) return null;
  return (E.vault.ambitos || []).find((x) => x.ambito === ambito) || null;
}

const ICONOS_VISTA = { carpeta: 'folder', buscar: 'search', favoritos: 'star', comandos: 'terminal' };

function pintarVistas() {
  const nav = $('vistas');
  nav.setAttribute('aria-label', t('vistas'));
  nav.replaceChildren(...VISTAS.map((v) => h('button', {
    type: 'button', role: 'tab', id: 'vista-' + v, 'aria-selected': String(E.vista === v), 'aria-controls': 'contenido',
    tabindex: E.vista === v ? '0' : '-1', 'data-foco': 'vista-' + v,
    onclick: () => irA(v),
    onkeydown: (ev) => {
      const i = VISTAS.indexOf(v);
      const j = ev.key === 'ArrowRight' ? i + 1 : ev.key === 'ArrowLeft' ? i - 1 : ev.key === 'Home' ? 0 : ev.key === 'End' ? VISTAS.length - 1 : null;
      if (j == null) return;
      ev.preventDefault();
      irA(VISTAS[(j + VISTAS.length) % VISTAS.length]);
      $('vista-' + E.vista).focus();
    },
  }, icono(ICONOS_VISTA[v]), h('span', {}, t('vista_' + v)))));
  $('contenido').setAttribute('aria-labelledby', 'vista-' + E.vista);
}

function irA(vista, { enfocar = false } = {}) {
  E.vista = vista;
  E.seleccion = null;
  pintar();
  if (enfocar && vista === 'buscar') document.querySelector('[data-foco="q"]')?.focus();
}

function contenido() {
  if (!E.datos) return [vacioConexion()];
  if (E.vista === 'buscar') return vistaBuscar();
  if (E.vista === 'favoritos') return vistaFavoritos();
  if (E.vista === 'comandos') return vistaComandos();
  return vistaCarpeta();
}

function vacio(pose, titulo, texto, ...botones) {
  botones = botones.filter(Boolean);
  return h('div', { class: 'hj-empty' },
    h('img', { src: `marca/phidi-${pose}.svg`, alt: '' }),
    h('strong', {}, titulo),
    texto ? h('span', {}, texto) : null, // texto o nodos
    botones.length ? h('div', { class: 'fila-botones' }, botones) : null);
}

const botonBuscar = () => h('button', {
  type: 'button', class: 'hj-btn hj-btn--secondary hj-btn--sm', 'data-foco': 'ir-buscar',
  onclick: () => irA('buscar', { enfocar: true }),
}, icono('search'), t('boton_buscar'));

function vacioConexion() {
  if (E.conexion === 'busy') return vacio('hanging', t('estado_conectando'), '');
  const reintentar = h('button', {
    type: 'button', class: 'hj-btn hj-btn--secondary hj-btn--sm', 'data-foco': 'reintentar',
    onclick: async () => { await cargarDatos(); mirarPestana(); },
  }, icono('refresh'), t('boton_reintentar'));
  if (E.conexion === 'apagado') return vacio('asleep', t('vacio_apagado_titulo'), t('vacio_apagado_texto'), reintentar);
  const opciones = h('button', { type: 'button', class: 'hj-btn hj-btn--ghost hj-btn--sm', 'data-foco': 'ir-opciones',
    onclick: () => chrome.runtime.openOptionsPage() }, t('boton_opciones'));
  if (E.conexion === 'origen') return vacio('idle', t('vacio_origen_titulo'), t('vacio_origen_texto'), reintentar, opciones);
  if (E.conexion === 'antiguo') {
    // `git pull`, en mono: se parte el texto traducido por su hueco.
    const [antes, despues = ''] = t('vacio_antiguo_texto', '\u0001').split('\u0001');
    return vacio('idle', t('vacio_antiguo_titulo'), [antes, h('code', {}, 'git pull'), despues], reintentar, opciones);
  }
  return vacio('idle', t('vacio_error_titulo'), t('vacio_error_texto'), reintentar);
}

// ---------------- vista: esta carpeta ----------------

function vistaCarpeta() {
  const p = E.pagina;
  if (!p || !nubeDeUrl(p.url)) {
    const opciones = h('button', { type: 'button', class: 'hj-btn hj-btn--ghost hj-btn--sm', onclick: () => chrome.runtime.openOptionsPage() },
      t('boton_opciones'));
    return [vacio('idle', t('vacio_otra_titulo'), t('vacio_otra_texto'), botonBuscar(), opciones)];
  }
  if (!E.res) return [vacio('search', t('estado_buscando'), '')];
  const r = E.res;
  if (!r.carpetas.length) {
    if (r.motivo === 'no-es-carpeta') return [vacio('idle', t('vacio_no_carpeta_titulo'), t('vacio_no_carpeta_texto'), botonBuscar())];
    if (r.motivo === 'sin-raices') return [vacio('idle', t('vacio_sin_raices_titulo'), t('vacio_sin_raices_texto', t('nube_' + r.nube)), botonBuscar())];
    return [vacio('idle', t('vacio_fuera_titulo'), t('vacio_fuera_texto'), botonBuscar())];
  }
  if (!E.foco || E.eligiendo) return eleccion(r);
  return [tarjeta(E.foco.abs, { etiqueta: t('seccion_carpeta'), oculta: true, metodo: E.foco.porTi ? 'elegida' : r.metodo, porTi: E.foco.porTi })];
}

function eleccion(r) {
  const clave = clavePagina(E.pagina.url, E.pagina.titulo);
  const n = r.carpetas.length + (r.mas ? '+' : '');
  const cancelar = E.foco
    ? h('button', { type: 'button', class: 'hj-btn hj-btn--ghost hj-btn--sm', onclick: () => { E.eligiendo = false; pintar(); } }, t('boton_cancelar'))
    : null;
  return [
    vacio('unsure', t('vacio_varias_titulo', n), t('vacio_varias_texto'), cancelar),
    h('ul', { class: 'lista', 'aria-label': t('vacio_varias_titulo', n) }, r.carpetas.map((c, i) => h('li', {},
      filaCarpeta(c.abs, etiquetaSeccion(c.abs), 'eleccion-' + i, async () => {
        await recordar(clave, c.abs);
        E.foco = { abs: c.abs, porTi: true };
        E.eligiendo = false;
        pintar();
        document.querySelector('[data-foco="lanzar"]')?.focus();
      }, t('boton_elegir_esta')))))];
}

function etiquetaSeccion(abs) {
  const s = seccionDe(abs, E.datos.sections);
  return s ? s.label : '';
}

const irIcono = () => h('i', { class: 'ic ic-chevron fila__ir', 'aria-hidden': 'true' });

function filaCarpeta(abs, seccion, foco, alPulsar, accion) {
  const rel = seccionDe(abs, E.datos.sections);
  const dentro = rel && abs !== rel.base ? abs.slice(rel.base.replace(/\/?$/, '/').length) : '';
  return h('button', {
    type: 'button', class: 'fila', title: abs, 'data-foco': foco, onclick: alPulsar,
    'aria-label': (accion ? accion + ': ' : '') + nombreDe(abs) + (seccion ? ' · ' + seccion : ''),
  }, icono('folder'), h('span', { class: 'fila__nombre' }, nombreDe(abs)),
  h('span', { class: 'fila__ruta' }, h('bdi', {}, [seccion, dentro].filter(Boolean).join(' · '))), irIcono());
}

// ---------------- la tarjeta de una carpeta ----------------

const METODOS = { id: 'metodo_id', ruta: 'metodo_ruta', migas: 'metodo_migas', titulo: 'metodo_titulo', raiz: 'metodo_raiz', elegida: 'metodo_elegida' };

function tarjeta(abs, { etiqueta, oculta, metodo, porTi }) {
  const d = E.datos;
  const clis = (d.launchers && d.launchers.clis) || [];
  const cli = E.cli;
  const pref = (cli && E.prefs[cli.id]) || { modo: '', toggles: [] };
  const seccion = seccionDe(abs, d.sections);
  const lanzador = (seccion && seccion.lanzador) || '';
  const comando = cli ? buildCommand({
    cli, modo: pref.modo, toggles: pref.toggles, abs, vault: E.vault, ambito: d.llaveAmbito || '', seccion,
  }) : '';

  const nodos = [
    oculta ? null : h('span', { class: 'hj-label' }, etiqueta),
    h('div', { class: 'carpeta' }, icono('folder'), h('strong', { title: abs }, nombreDe(abs))),
    h('span', { class: 'hj-chip hj-chip--path', title: abs, 'data-abs': abs }, h('bdi', {}, rutaCorta(abs))),
  ].filter(Boolean);
  const pista = [seccion && seccion.label, metodo && METODOS[metodo] ? t(METODOS[metodo]) : ''].filter(Boolean).join(' · ');
  if (pista || porTi) {
    nodos.push(h('p', { class: 'pista' }, pista, porTi ? h('button', {
      type: 'button', class: 'enlace', 'data-foco': 'otra', onclick: () => { E.eligiendo = true; pintar(); },
    }, t('boton_otra_carpeta')) : null));
  }

  if (!cli) {
    nodos.push(nota('info', t('aviso_sin_clis')));
  } else {
    nodos.push(h('span', { class: 'hj-label', id: 'l-agente' }, t('seccion_agente')));
    nodos.push(h('div', { class: 'hj-cli', role: 'radiogroup', 'aria-labelledby': 'l-agente' }, clis.map((c) => {
      const motivo = porQueNo(c, seccion);
      return h('label', { class: 'hj-cli__opt' + (motivo ? ' hj-cli__opt--off' : ''), title: motivo || null },
        h('input', {
          type: 'radio', name: 'cli', value: c.id, checked: c.id === cli.id, 'data-foco': 'cli-' + c.id,
          'aria-label': motivo ? (c.bin || c.id) + '. ' + motivo : null, onchange: () => elegirCli(c.id),
        }),
        logoCli(c), h('span', { class: 'hj-cli__name' }, c.bin || c.id));
    })));

    if ((cli.modos || []).length) {
      nodos.push(h('span', { class: 'hj-label', id: 'l-sesion' }, t('seccion_sesion')));
      nodos.push(h('div', { class: 'hj-seg', role: 'radiogroup', 'aria-labelledby': 'l-sesion' }, cli.modos.map((m) => h('label', { title: m.desc || '' },
        h('input', { type: 'radio', name: 'modo', value: m.id, checked: m.id === pref.modo, 'data-foco': 'modo-' + m.id, onchange: () => cambiarPrefs({ modo: m.id }) }),
        nombreModo(m)))));
    }

    // Con lanzador propio no van los `warn`: el lanzador trae sus propias confirmaciones (buildCommand no los pone).
    const toggles = (cli.toggles || []).filter((tg) => !(lanzador && tg.warn));
    if (toggles.length) {
      nodos.push(h('div', { class: 'interruptores' }, toggles.map((tg) => [h('label', { class: 'hj-switch' + (tg.warn ? ' hj-switch--warn' : ''), title: tg.desc || '' },
        h('input', {
          type: 'checkbox', role: 'switch', checked: pref.toggles.includes(tg.id), 'data-foco': 'toggle-' + tg.id,
          onchange: (ev) => cambiarPrefs({ toggles: ev.target.checked ? pref.toggles.concat(tg.id) : pref.toggles.filter((x) => x !== tg.id) }),
        }),
        h('span', { class: 'hj-switch__track' }),
        h('span', { class: 'hj-switch__text' }, h('span', { class: 'hj-switch__label' }, nombreToggle(cli, tg)), h('code', {}, tg.args))),
      // La nota del `warn`, justo debajo de su interruptor.
      tg.warn && pref.toggles.includes(tg.id) ? nota('warn', t('aviso_warn')) : null])));
    }
    if (!cliInstalada(cli)) nodos.push(nota('info', t('cli_no_instalada', cli.name || cli.bin || cli.id)));
    if (lanzador) {
      nodos.push(nota('info', cli.bin === 'claude' ? t('aviso_lanzador', lanzador) : t('aviso_lanzador_otra', lanzador)));
    }
    nodos.push(...notasBoveda());

    nodos.push(h('button', {
      type: 'button', class: 'hj-btn hj-btn--primary hj-btn--block hj-launch', 'data-foco': 'lanzar', disabled: !comando,
      title: comando || '', onclick: (ev) => copiar(comando, ev.currentTarget, toggles.some((tg) => tg.warn && pref.toggles.includes(tg.id))),
    }, h('span', { class: 'hj-launch__logo' }, logoCli(cli)),
    h('span', { class: 'hj-launch__label' }, t('boton_copiar_comando'), h('small', {}, frase(cli, pref.modo)))));
    if (comando) nodos.push(bloqueComando(comando, cli, pref.toggles));
  }

  const aliases = (d.aliasByPath && d.aliasByPath[abs]) || [];
  nodos.push(h('div', { class: 'fila-botones' },
    botonCopiar('cd', t('boton_copiar_cd'), cdCommand(abs), 'copiar-cd'),
    botonCopiar('folder', t('boton_copiar_ruta'), abs, 'copiar-ruta'),
    aliases.map((a) => h('button', {
      type: 'button', class: 'hj-chip hj-chip--alias', title: t('boton_copiar_alias', a), 'data-foco': 'alias-' + a,
      onclick: (ev) => copiar(a, ev.currentTarget),
    }, a))));

  return h('section', { class: 'hj-card tarjeta', 'aria-label': etiqueta + ': ' + nombreDe(abs) }, nodos);
}

// La ruta del chip, de carpetas enteras: tantas del final como quepan, nunca un nombre cortado por delante.
function ajustarRutas() {
  for (const chip of document.querySelectorAll('.hj-chip--path[data-abs]')) {
    const bdi = chip.firstElementChild;
    const partes = chip.dataset.abs.split('/').filter(Boolean);
    let mejor = '';
    for (let k = 1; k <= partes.length; k++) {
      const texto = (k < partes.length ? '…/' : '/') + partes.slice(-k).join('/');
      bdi.textContent = texto;
      if (k > 1 && chip.scrollWidth > chip.clientWidth) break;
      mejor = texto;
    }
    bdi.textContent = mejor;
  }
}

function botonCopiar(ic, texto, valor, foco) {
  return h('button', {
    type: 'button', class: 'hj-btn hj-btn--secondary hj-btn--sm hj-copy', 'data-state': 'idle', 'data-foco': foco, title: valor,
    onclick: (ev) => copiar(valor, ev.currentTarget),
  }, h('span', { class: 'hj-copy__idle' }, icono(ic === 'cd' ? 'terminal' : 'copy'), texto),
  h('span', { class: 'hj-copy__done' }, icono('check'), t('boton_copiado')));
}

function nota(tipo, ...cuerpo) {
  return h('div', { class: 'hj-note hj-note--' + tipo }, icono(tipo === 'info' ? 'info' : 'warning'), h('span', {}, cuerpo));
}

function notasBoveda() {
  const a = ambitoBoveda();
  if (!a) return [];
  if (a.estado === 'en-claro') return [nota('danger', t('aviso_boveda_en_claro', a.enClaro, a.total, a.ambito))];
  if (a.estado === 'abierta') {
    return [h('div', { class: 'hj-note' }, icono('lock'), h('span', {}, t('aviso_boveda_abierta', a.ambito),
      h('span', { class: 'notas-boveda' }, ['lock', 'sync'].map((v) => h('button', {
        type: 'button', class: 'hj-chip hj-chip--alias', 'data-foco': 'llave-' + v, onclick: (ev) => copiar(`llave ${v} ${a.ambito}`, ev.currentTarget),
      }, `llave ${v} ${a.ambito}`)))))];
  }
  if (!E.vault.pendrive) return [nota('warn', t('aviso_boveda_sin_pendrive', a.ambito))];
  return [nota('warn', t('aviso_boveda_cerrada', a.ambito))];
}

function bloqueComando(comando, cli, toggles) {
  const pre = h('pre', { class: 'hj-cmd', 'aria-label': t('comando_que_se_copia') }, h('span', { class: 'hj-cmd__prompt', 'aria-hidden': 'true' }, '$ '));
  for (const tr of trozosComando(comando, cli, toggles)) {
    if (tr.tipo === 'texto') {
      tr.texto.split('/').forEach((s, i, todo) => {
        pre.append(s + (i < todo.length - 1 ? '/' : ''));
        if (i < todo.length - 1) pre.append(h('wbr'));
      });
    } else {
      pre.append(h('span', { class: tr.tipo === 'warn' ? 'hj-cmd__flag--warn' : 'hj-cmd__flag' }, tr.texto));
    }
  }
  return pre;
}

// ---------------- vista: buscar ----------------

function vistaBuscar() {
  if (E.seleccion) return conVolver(E.seleccion);
  const entrada = h('input', {
    class: 'hj-input', id: 'q', type: 'search', placeholder: t('buscar_ejemplo'), autocomplete: 'off', spellcheck: 'false',
    'data-foco': 'q', value: E.q,
    oninput: (ev) => {
      E.q = ev.target.value;
      $('resultados').replaceChildren(...resultados());
    },
    onkeydown: (ev) => {
      if (ev.key === 'Escape' && E.q) {
        ev.preventDefault();
        E.q = '';
        ev.target.value = '';
        $('resultados').replaceChildren(...resultados());
      }
    },
  });
  entrada.value = E.q;
  return [
    h('div', { class: 'campo' }, h('label', { class: 'hj-label', for: 'q' }, t('buscar_etiqueta')), entrada),
    h('div', { id: 'resultados', class: 'lista-resultados', 'aria-live': 'polite' }, resultados()),
  ];
}

function resultados() {
  const q = E.q.trim();
  if (!q) return [h('p', { class: 'pista' }, t('buscar_ayuda'))];
  const carpetas = filterFolders(E.datos, q);
  const comandos = filterCommands(E.datos, q);
  if (!carpetas.rows.length && !comandos.rows.length) return [h('p', { class: 'pista' }, t('buscar_nada', q))];
  const out = [];
  if (carpetas.rows.length) {
    out.push(h('ul', { class: 'lista', 'aria-label': t('vista_buscar') }, carpetas.rows.map((r, i) => h('li', {},
      filaCarpeta(r.abs, r.section, 'r-' + i, () => { E.seleccion = r.abs; pintar(); document.querySelector('[data-foco="lanzar"]')?.focus(); })))));
    if (carpetas.capped) out.push(h('p', { class: 'pista' }, t('buscar_mas', SEARCH_CAP)));
  }
  if (comandos.rows.length) {
    out.push(h('span', { class: 'hj-label' }, t('vista_comandos')));
    out.push(h('div', { class: 'comandos' }, comandos.rows.slice(0, 50).map(filaComando)));
  }
  return out;
}

function conVolver(abs) {
  return [
    h('button', {
      type: 'button', class: 'hj-btn hj-btn--ghost hj-btn--sm volver', 'data-foco': 'volver',
      onclick: () => { E.seleccion = null; pintar(); },
    }, t('boton_volver')),
    tarjeta(abs, { etiqueta: t('seccion_elegida') }),
  ];
}

// ---------------- vistas: favoritos y comandos ----------------

function vistaFavoritos() {
  if (E.seleccion) return conVolver(E.seleccion);
  const favs = E.datos.favorites || [];
  if (!favs.length) return [vacio('idle', t('favoritos_vacio_titulo'), t('favoritos_vacio_texto'))];
  return [h('ul', { class: 'lista', 'aria-label': t('vista_favoritos') }, favs.map((f, i) => h('li', {}, h('button', {
    type: 'button', class: 'fila', title: f.abs, 'data-foco': 'fav-' + i,
    onclick: () => { E.seleccion = f.abs; pintar(); document.querySelector('[data-foco="lanzar"]')?.focus(); },
  }, icono('star'), h('span', { class: 'fila__nombre fila__nombre--alias' }, f.alias), h('span', { class: 'fila__ruta' }, h('bdi', {}, f.rel || f.abs)),
  irIcono()))))];
}

function vistaComandos() {
  const cats = (E.datos.commands && E.datos.commands.categories) || [];
  if (!cats.length) return [vacio('idle', t('comandos_vacio_titulo'), '')];
  return [h('div', { class: 'comandos' }, cats.map((cat) => h('section', { class: 'categoria', 'aria-label': cat.name },
    h('span', { class: 'hj-label' }, cat.name),
    (cat.commands || []).map((c) => filaComando({ cmd: c.cmd, desc: c.desc }))))) ];
}

function filaComando(c) {
  const flags = ((E.datos.launchers && E.datos.launchers.clis) || [])
    .flatMap((cli) => (cli.toggles || []).filter((tg) => tg.warn && tg.args).map((tg) => tg.args));
  const warn = flags.some((f) => (' ' + c.cmd + ' ').includes(' ' + f + ' '));
  const titulo = t('boton_copiar_alias', c.cmd) + (warn ? '. ' + t('aviso_warn') : '');
  return h('div', { class: 'comando' + (warn ? ' comando--warn' : '') },
    h('button', { type: 'button', class: 'hj-chip hj-chip--alias', title: titulo, 'aria-label': titulo, onclick: (ev) => copiar(c.cmd, ev.currentTarget) },
      warn ? icono('warning') : null, c.cmd),
    c.desc ? h('p', {}, c.desc) : null);
}

// ---------------- arranque ----------------

function traducir() {
  document.documentElement.lang = chrome.i18n.getUILanguage();
  for (const el of document.querySelectorAll('[data-i18n]')) el.textContent = t(el.dataset.i18n);
  for (const el of document.querySelectorAll('[data-i18n-titulo]')) {
    el.title = t(el.dataset.i18nTitulo);
    el.setAttribute('aria-label', el.title);
  }
  $('version').textContent = 'v' + chrome.runtime.getManifest().version;
}

async function arrancar() {
  traducir();
  E.ventana = (await chrome.windows.getCurrent()).id;
  $('actualizar').addEventListener('click', actualizarIndice);
  $('opciones').addEventListener('click', () => chrome.runtime.openOptionsPage());
  window.addEventListener('resize', ajustarRutas);
  document.fonts.addEventListener('loadingdone', ajustarRutas);
  document.fonts.ready.then(ajustarRutas);
  $('abrir-7777').addEventListener('click', async () => {
    const host = E.host || `127.0.0.1:${(await servidor.ajustes()).puerto}`;
    chrome.tabs.create({ url: `http://${host}/` });
  });
  document.addEventListener('keydown', (ev) => {
    const tag = (document.activeElement && document.activeElement.tagName) || '';
    if (ev.key === '/' && tag !== 'INPUT' && tag !== 'TEXTAREA' && E.datos) {
      ev.preventDefault();
      irA('buscar', { enfocar: true });
    }
  });

  chrome.tabs.onActivated.addListener(({ windowId }) => { if (windowId === E.ventana) programar(); });
  chrome.tabs.onUpdated.addListener((id, cambio, tab) => {
    if (tab.windowId === E.ventana && tab.active && (cambio.url || cambio.title || cambio.status === 'complete')) programar();
  });
  chrome.runtime.onMessage.addListener((msg, sender) => {
    if (msg && msg.tipo === 'pagina-cambio' && sender.tab && E.tab && sender.tab.id === E.tab.id) programar();
  });
  chrome.storage.onChanged.addListener((cambios, area) => {
    if (area === 'local' && 'ajustes' in cambios) cargarDatos().then(mirarPestana);
  });
  // Al volver al panel (p. ej., de desbloquear la bóveda en la terminal), el estado de la bóveda puede haber cambiado.
  window.addEventListener('focus', async () => {
    if (!E.datos) return;
    await refrescarLlave();
    pintar();
  });

  pintar();
  await cargarDatos();
  await mirarPestana();
}

arrancar();
