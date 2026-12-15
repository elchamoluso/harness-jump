// en-pagina.js — el botón de harness-jump dentro de Google Drive (y de Dropbox y OneDrive, si les das permiso): copia
// con un clic el comando que abre tu agente en la copia local de la carpeta que tienes abierta, y «⋯» abre el panel
// lateral. Vive en un shadow root cerrado: ni la página lo toca ni él toca la página. No llama a ningún servidor: le
// pide el estado y el comando al service worker (fondo.js), que es quien habla con rutas-jump en 127.0.0.1. Nunca
// ejecuta nada: copia texto con tu clic.
//
// Es un content script clásico (sin import): lo que comparte con el panel lo calcula fondo.js.
(() => {
  'use strict';
  if (globalThis.__phidiHarnessJump) return;
  globalThis.__phidiHarnessJump = true;

  // Al recargar o quitar la extensión, este script sigue en las pestañas que ya estaban abiertas, pero huérfano: cada
  // llamada a chrome.* lanza «Extension context invalidated». Lo comprueba vivo(); sin ella, el botón se quita y no vuelve.
  const vivo = () => !!(globalThis.chrome && chrome.runtime && chrome.runtime.id);
  const t = (clave, ...subs) => (vivo() && chrome.i18n.getMessage(clave, subs.map(String))) || clave;
  const CLAVE_POS = 'posicion:' + location.hostname;
  const SVG = 'http://www.w3.org/2000/svg';

  let host = null;
  let caja = null;
  let partes = {};
  let recursos = null;
  let estado = null;
  let firma = '';
  let pedidos = 0;
  // A 88 px del borde derecho: deja libre la barra lateral de Drive (Calendar, Keep, Tasks…) y su botón de abajo.
  const INICIO = { derecha: 88, abajo: 24 };
  let pos = { ...INICIO };
  let esquina = 0;
  let reloj = 0;
  let espera = 0;
  let huerfano = false;

  const mandar =(msg) => (vivo() ? chrome.runtime.sendMessage(msg).catch(() => null) : Promise.resolve(null));

  // ---------------- la página ----------------

  function pagina() {
    return { url: location.href, titulo: document.title, migas: leerMigas() };
  }

  // Las migas (Mi unidad › Proyectos › design), si se encuentran. Google cambia su HTML, así que se buscan por su nombre
  // accesible («Breadcrumb», «Migas»…) y nunca por sus clases. Si no aparecen, el servidor se apaña con el ID de la
  // carpeta (en la Mac) o con el título de la pestaña.
  const NOMBRE_MIGAS = /breadcrumb|migas|ruta de navega|caminho|trilha|chemin|pfad|percorso/i;
  const RELLENO = /^(chevron_right|keyboard_arrow_right|arrow_right|arrow_drop_down|›|»|>|\/)$/;

  function leerMigas() {
    const nav = [...document.querySelectorAll('[aria-label]')]
      .find((el) => NOMBRE_MIGAS.test(el.getAttribute('aria-label') || '') && el.getClientRects().length);
    if (!nav) return [];
    const hojas = [...nav.querySelectorAll('[role="link"], [role="button"], a, button, li')]
      .filter((el) => !el.querySelector('[role="link"], [role="button"], a, button, li') && el.getClientRects().length);
    const out = [];
    for (const el of hojas) {
      const s = (el.innerText || el.textContent || el.getAttribute('aria-label') || '').trim().replace(/\s+/g, ' ');
      if (s && !RELLENO.test(s) && s !== out[out.length - 1]) out.push(s);
    }
    return out.slice(0, 64);
  }

  // Drive cambia de carpeta sin recargar: se mira la URL y el título cada poco, y solo se pide cuando cambian.
  function revisar() {
    if (!vivo()) return desmontar();
    if (document.hidden) return undefined;
    const f = location.href + '\n' + document.title;
    if (f === firma) return undefined;
    firma = f;
    clearTimeout(espera);
    espera = setTimeout(() => {
      pedirEstado();
      mandar({ tipo: 'pagina-cambio' }); // para el panel lateral, si está abierto
    }, 350);
    return undefined;
  }

  async function pedirEstado() {
    if (!vivo()) return desmontar();
    const n = ++pedidos;
    const r = await mandar({ tipo: 'estado-boton', pagina: pagina() });
    if (n !== pedidos) return;
    estado = r || { estado: 'error' };
    pintar();
  }

  // ---------------- el botón ----------------

  function el(tag, attrs, ...hijos) {
    const e = document.createElement(tag);
    for (const [k, v] of Object.entries(attrs || {})) if (v != null) e.setAttribute(k, v);
    for (const h of hijos) if (h != null) e.append(h);
    return e;
  }

  // Los SVG de la extensión (los suyos, no los de la página), como nodos. Si la página no deja, el botón va sin icono.
  function svg(texto) {
    try {
      const doc = new DOMParser().parseFromString(String(texto || ''), 'image/svg+xml');
      const raiz = doc.documentElement;
      if (!raiz || raiz.namespaceURI !== SVG || doc.querySelector('parsererror')) return null;
      for (const s of raiz.querySelectorAll('script, foreignObject')) s.remove();
      raiz.setAttribute('aria-hidden', 'true');
      raiz.setAttribute('focusable', 'false');
      return document.importNode(raiz, true);
    } catch (e) {
      return null;
    }
  }

  async function montar() {
    if (huerfano) return false;
    if (caja) return true;
    if (!recursos) recursos = await mandar({ tipo: 'recursos-boton' });
    if (huerfano || !recursos || caja) return !!caja;

    // La letra de la marca, con un nombre propio: la página no la usa.
    try {
      const bytes = Uint8Array.from(atob(recursos.fuente), (c) => c.charCodeAt(0));
      const fuente = new FontFace('Phidi Lexend', bytes.buffer, { weight: '100 900', style: 'normal', display: 'swap' });
      document.fonts.add(fuente);
      fuente.load().catch(() => {});
    } catch (e) { /* sin la letra de la marca: la del sistema */ }

    host = document.createElement('phidi-harness-jump');
    const raiz = host.attachShadow({ mode: 'closed' });
    const hoja = new CSSStyleSheet();
    hoja.replaceSync(recursos.css);
    raiz.adoptedStyleSheets = [hoja];

    // El agarre: se arrastra, y un clic (o Intro, o las flechas) lo lleva a otra esquina sin arrastrar.
    const agarre = el('span', { class: 'agarre', role: 'button', tabindex: '0', title: t('boton_arrastrar'),
      'aria-label': t('boton_arrastrar') }, svg(recursos.simbolo));
    const logo = el('span', { class: 'hj-launch__logo' });
    const accion = el('small');
    const principal = el('button', { type: 'button', class: 'hj-btn hj-btn--primary hj-launch principal' },
      logo, el('span', { class: 'hj-launch__label' }, t('boton_copiar_comando'), accion));
    // En los demás estados, el botón abre el panel, que explica qué pasa: el verbo arriba y el estado debajo.
    const estadoTexto = el('small');
    const aviso = el('button', { type: 'button', class: 'hj-btn hj-btn--secondary aviso' },
      el('span', { class: 'aviso__texto' }, t('boton_pagina_abrir'), estadoTexto));
    const mas = el('button', { type: 'button', class: 'hj-btn hj-btn--ghost hj-btn--icon hj-btn--sm mas',
      'aria-label': t('boton_abrir_panel'), title: t('boton_abrir_panel') }, svg(recursos.mas));
    const tostada = el('div', { class: 'hj-toast', role: 'status', hidden: '' }, svg(recursos.simbolo), el('span'));
    caja = el('div', { class: 'hj-app boton', role: 'group', 'aria-label': 'harness-jump', hidden: '', 'data-plegado': '' },
      agarre, principal, aviso, mas, tostada);
    partes = { agarre, logo, accion, principal, aviso, estadoTexto, mas, tostada };
    raiz.append(caja);

    // Plegado hasta que el ratón pasa por encima o llega el teclado (en-pagina.css); se pliega un poco después de irse.
    let relojPliegue = 0;
    const desplegar = () => {
      clearTimeout(relojPliegue);
      if (caja) delete caja.dataset.plegado;
    };
    const plegar = () => {
      clearTimeout(relojPliegue);
      relojPliegue = setTimeout(() => {
        if (caja && !caja.matches(':hover, :focus-within')) caja.dataset.plegado = '';
      }, 400);
    };
    caja.addEventListener('pointerenter', desplegar);
    caja.addEventListener('pointerleave', plegar);
    caja.addEventListener('focusin', desplegar);
    caja.addEventListener('focusout', plegar);

    principal.addEventListener('click', copiar);
    principal.addEventListener('pointerenter', () => { if (estado && estado.estado === 'listo') pedirEstado(); });
    aviso.addEventListener('click', abrirPanel);
    mas.addEventListener('click', abrirPanel);
    arrastrable(agarre);

    document.documentElement.append(host);
    const guardada = await chrome.storage.local.get(CLAVE_POS).catch(() => ({}));
    if (guardada && guardada[CLAVE_POS]) pos = guardada[CLAVE_POS];
    window.addEventListener('resize', colocar);
    return true;
  }

  function desmontar() {
    huerfano = true;
    clearInterval(reloj);
    clearTimeout(espera);
    if (host) host.remove();
    host = null;
    caja = null;
  }

  const TEXTOS = {
    'sin-comando': 'boton_pagina_solo_claude',
    'sin-instalar': 'boton_pagina_sin_instalar',
    varias: 'boton_pagina_elegir',
    'no-encontrada': 'boton_pagina_fuera',
    'sin-raices': 'boton_pagina_sin_raices',
    apagado: 'boton_pagina_apagado',
    origen: 'boton_pagina_origen',
    antiguo: 'boton_pagina_antiguo',
    error: 'boton_pagina_error',
  };

  async function pintar() {
    if (!vivo()) return desmontar();
    const e = estado ? estado.estado : 'oculto';
    if (!TEXTOS[e] && e !== 'listo') {
      if (caja) caja.hidden = true;
      return;
    }
    if (!(await montar())) return;
    const { logo, accion, principal, aviso, estadoTexto, mas } = partes;
    caja.dataset.estado = e;
    principal.hidden = e !== 'listo';
    aviso.hidden = e === 'listo';
    mas.hidden = e !== 'listo'; // en los otros estados, el propio botón ya abre el panel
    if (e === 'listo') {
      const cli = estado.cli || {};
      logo.replaceChildren(svg(recursos.logos[cli.logo]) || document.createTextNode(cli.icon || (cli.bin || '?').slice(0, 1)));
      const modo = estado.modo;
      const frase = modo && /^[A-Za-z0-9_]+$/.test(modo.id) && chrome.i18n.getMessage('accion_' + modo.id, [cli.name || cli.bin || '']);
      // Con un flag `warn`, se dice con palabras (no solo con el punto ámbar): la CLI y que no pedirá permiso.
      accion.textContent = estado.warn ? t('boton_pagina_warn', cli.name || cli.bin || '')
        : frase || [modo && modo.label, cli.name].filter(Boolean).join(' · ');
      principal.title = estado.comando;
      principal.setAttribute('aria-label', t('boton_copiar_comando') + '. ' + (frase || accion.textContent)
        + (estado.warn ? '. ' + t('aviso_warn') : ''));
      principal.toggleAttribute('data-warn', !!estado.warn);
    } else {
      estadoTexto.textContent = e === 'varias' ? t(TEXTOS[e], estado.n + (estado.mas ? '+' : '')) : t(TEXTOS[e]);
      aviso.setAttribute('aria-label', t('boton_pagina_abrir') + '. ' + estadoTexto.textContent);
    }
    caja.toggleAttribute('data-warn', e === 'listo' && !!estado.warn);
    caja.hidden = false;
    colocar();
  }

  // El hueco de la ventana sin las barras de desplazamiento: `right` y `bottom` se miden desde ahí.
  const ancho = () => document.documentElement.clientWidth || innerWidth;
  const alto = () => document.documentElement.clientHeight || innerHeight;

  // El tamaño del botón plegado (Phidi y su marco): la posición se cuenta siempre con él, esté plegado o abierto.
  function plegado() {
    const cs = getComputedStyle(caja);
    const marco = (...p) => p.reduce((n, k) => n + (parseFloat(cs[k]) || 0), 0);
    return {
      w: (partes.agarre.offsetWidth || 44) + marco('paddingLeft', 'paddingRight', 'borderLeftWidth', 'borderRightWidth'),
      h: (partes.agarre.offsetHeight || 44) + marco('paddingTop', 'paddingBottom', 'borderTopWidth', 'borderBottomWidth'),
    };
  }

  function colocar() {
    if (!caja || caja.hidden) return;
    const { w, h } = plegado();
    pos = {
      derecha: Math.round(Math.min(Math.max(8, Number(pos.derecha) || INICIO.derecha), Math.max(8, ancho() - w - 8))),
      abajo: Math.round(Math.min(Math.max(8, Number(pos.abajo) || INICIO.abajo), Math.max(8, alto() - h - 8))),
    };
    // Phidi se queda donde lo dejaste y el botón, al abrirse, crece hacia dentro de la pantalla: en la mitad izquierda
    // se ancla por la izquierda y en la derecha, por la derecha (con Phidi al final, en-pagina.css); igual arriba y
    // abajo. El aviso de copiado sale también hacia dentro.
    const izquierda = pos.derecha + w / 2 > ancho() / 2;
    const arriba = pos.abajo + h / 2 > alto() / 2;
    caja.style.left = izquierda ? ancho() - pos.derecha - w + 'px' : 'auto';
    caja.style.right = izquierda ? 'auto' : pos.derecha + 'px';
    caja.style.top = arriba ? alto() - pos.abajo - h + 'px' : 'auto';
    caja.style.bottom = arriba ? 'auto' : pos.abajo + 'px';
    caja.dataset.lado = izquierda ? 'izquierda' : 'derecha';
    caja.dataset.alto = arriba ? 'arriba' : 'abajo';
  }

  const guardarPos = () => { if (vivo()) chrome.storage.local.set({ [CLAVE_POS]: pos }).catch(() => {}); };

  // Las cuatro esquinas, en el sentido de las agujas del reloj desde la de abajo a la derecha.
  function otraEsquina() {
    const { w, h } = plegado();
    const lejos = { derecha: ancho() - w - 24, abajo: alto() - h - 24 };
    esquina = (esquina + 1) % 4;
    pos = [INICIO, { derecha: lejos.derecha, abajo: INICIO.abajo }, lejos, { derecha: INICIO.derecha, abajo: lejos.abajo }][esquina];
    colocar();
    guardarPos();
  }

  function arrastrable(agarre) {
    agarre.addEventListener('pointerdown', (ev) => {
      if (ev.button !== 0) return;
      ev.preventDefault();
      agarre.setPointerCapture(ev.pointerId);
      const x0 = ev.clientX;
      const y0 = ev.clientY;
      const inicio = { ...pos };
      let movido = false;
      const mover = (m) => {
        if (Math.abs(m.clientX - x0) + Math.abs(m.clientY - y0) > 4) movido = true;
        pos = { derecha: inicio.derecha - (m.clientX - x0), abajo: inicio.abajo - (m.clientY - y0) };
        colocar();
      };
      const soltar = (u) => {
        agarre.removeEventListener('pointermove', mover);
        agarre.removeEventListener('pointerup', soltar);
        agarre.removeEventListener('pointercancel', soltar);
        if (!movido && u.type === 'pointerup') otraEsquina(); // un clic, sin arrastrar
        else guardarPos();
      };
      agarre.addEventListener('pointermove', mover);
      agarre.addEventListener('pointerup', soltar);
      agarre.addEventListener('pointercancel', soltar);
    });
    agarre.addEventListener('keydown', (ev) => {
      const paso = ev.shiftKey ? 64 : 16;
      const flechas = { ArrowLeft: [paso, 0], ArrowRight: [-paso, 0], ArrowUp: [0, paso], ArrowDown: [0, -paso] };
      if (ev.key === 'Enter' || ev.key === ' ') {
        ev.preventDefault();
        otraEsquina();
      } else if (flechas[ev.key]) {
        ev.preventDefault();
        pos = { derecha: pos.derecha + flechas[ev.key][0], abajo: pos.abajo + flechas[ev.key][1] };
        colocar();
        guardarPos();
      }
    });
  }

  // ---------------- acciones ----------------

  function abrirPanel() {
    // Sin await delante: Chrome solo abre el panel lateral dentro del gesto de este clic.
    if (vivo()) chrome.runtime.sendMessage({ tipo: 'abrir-panel' }).catch(() => {});
  }

  async function copiar() {
    if (!vivo()) return desmontar();
    const texto = estado && estado.estado === 'listo' ? estado.comando : '';
    if (!texto) return;
    let ok = false;
    try {
      await navigator.clipboard.writeText(texto);
      ok = true;
    } catch (e) {
      ok = copiarALaAntigua(texto);
    }
    avisar(!ok ? t('toast_no_copiado') : estado.warn ? t('toast_copiado_warn') : t('toast_copiado'));
  }

  function copiarALaAntigua(texto) {
    const area = el('textarea', { readonly: '', 'aria-hidden': 'true' });
    area.value = texto;
    area.style.position = 'fixed';
    area.style.opacity = '0';
    caja.append(area);
    area.select();
    let ok = false;
    try { ok = document.execCommand('copy'); } catch (e) { ok = false; }
    area.remove();
    return ok;
  }

  let relojAviso = 0;
  function avisar(texto) {
    const { tostada } = partes;
    tostada.lastChild.textContent = texto;
    tostada.hidden = false;
    clearTimeout(relojAviso);
    relojAviso = setTimeout(() => { tostada.hidden = true; }, 1800);
  }

  // ---------------- arranque ----------------

  chrome.runtime.onMessage.addListener((msg, sender, responder) => {
    if (sender.id !== chrome.runtime.id || !msg) return undefined;
    if (msg.tipo === 'pagina') {
      responder(pagina());
      return undefined;
    }
    if (msg.tipo === 'refrescar') pedirEstado();
    return undefined;
  });

  chrome.storage.onChanged.addListener((cambios, area) => {
    if (area !== 'local') return;
    if (['prefs', 'cli', 'ajustes', 'elegidas'].some((k) => k in cambios)) pedirEstado();
  });

  document.addEventListener('visibilitychange', () => {
    if (!document.hidden) {
      revisar();
      pedirEstado();
    }
  });

  reloj = setInterval(revisar, 800);
  revisar();
})();
