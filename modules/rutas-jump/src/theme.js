// theme.js — claro/oscuro y la marca de harness-jump (design/tokens) sobre las variables de React Spectrum.
// Los tokens, las fuentes y el símbolo entran en el bundle al compilar (las fuentes y el SVG, como data: URL): el
// panel sigue sin pedir nada a la red, y para cambiar la marca se cambia el design system y se recompila.
//
// Un RUTAS_ACCENT propio llega como --rutas-accent en :root, puesto por la plantilla antes de montar; sin él, manda
// el turquesa de la marca. Con él, el texto de los chips y los fondos suaves salen de mezclarlo con los del tema, y
// el del botón de arranque, blanco u oscuro, el que más contraste dé (injectTheme).
import { useEffect, useState } from 'react';
import { tokens } from '../../../design/tokens/tokens.js';
import lexend from '../../../design/assets/fonts/lexend-variable.woff2';
import martianMono from '../../../design/assets/fonts/martian-mono-variable.woff2';
import simbolo from '../../../design/assets/logo/symbol.svg';

export const SIMBOLO = simbolo;

const QUERY = '(prefers-color-scheme: dark)';

export function useSystemColorScheme() {
  const [scheme, setScheme] = useState(() =>
    typeof matchMedia === 'function' && matchMedia(QUERY).matches ? 'dark' : 'light'
  );
  useEffect(() => {
    if (typeof matchMedia !== 'function') return;
    const mq = matchMedia(QUERY);
    const handler = (e) => setScheme(e.matches ? 'dark' : 'light');
    mq.addEventListener('change', handler);
    return () => mq.removeEventListener('change', handler);
  }, []);
  return scheme;
}

// Los grises de React Spectrum 3.47 en su tema por defecto (el claro y el «darkest»). De cada paso se guarda su
// luminosidad, que es lo que da el contraste; el tono sale de los neutros de la marca. Al actualizar Spectrum, se
// comprueban en el bundle (--spectrum-gray-*).
const GRISES = {
  light: { 50: '#ffffff', 75: '#fdfdfd', 100: '#f8f8f8', 200: '#e6e6e6', 300: '#d5d5d5', 400: '#b1b1b1', 500: '#909090', 600: '#6d6d6d', 700: '#464646', 800: '#222222', 900: '#000000' },
  dark: { 50: '#000000', 75: '#0e0e0e', 100: '#1d1d1d', 200: '#303030', 300: '#4b4b4b', 400: '#6a6a6a', 500: '#8d8d8d', 600: '#b0b0b0', 700: '#d0d0d0', 800: '#ebebeb', 900: '#ffffff' },
};
// Los roles neutros de la marca que hacen de escala en cada tema.
const NEUTROS = ['surface', 'bg', 'surface-2', 'raised', 'line', 'line-strong', 'muted', 'ink'];

// La luminosidad OKLab (L, de 0 a 1) de un color #rrggbb.
function luz(hex) {
  const n = parseInt(hex.slice(1), 16);
  const [r, g, b] = [n >> 16, (n >> 8) & 255, n & 255].map((v) => {
    const c = v / 255;
    return c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
  });
  const l = Math.cbrt(0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b);
  const m = Math.cbrt(0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b);
  const s = Math.cbrt(0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b);
  return 0.2104542553 * l + 0.793617785 * m - 0.0040720468 * s;
}

// Cada gris de Spectrum, con los neutros de la marca: la mezcla OKLab de los dos que rodean su luminosidad. Más allá
// de la escala, su extremo: el negro de los títulos queda en el «ink» de la marca.
function grises(modo) {
  const roles = tokens.color[modo];
  const escala = [...new Set(NEUTROS.map((r) => roles[r]))]
    .map((hex) => ({ hex, L: luz(hex) }))
    .sort((a, b) => b.L - a.L);
  const ultimo = escala[escala.length - 1];
  return Object.entries(GRISES[modo]).map(([paso, ref]) => {
    const L = luz(ref);
    let valor;
    if (L >= escala[0].L) valor = escala[0].hex;
    else if (L <= ultimo.L) valor = ultimo.hex;
    else {
      const i = escala.findIndex((c) => c.L < L);
      const claro = escala[i - 1];
      const oscuro = escala[i];
      const p = ((L - oscuro.L) / (claro.L - oscuro.L)) * 100;
      valor = `color-mix(in oklab, ${claro.hex} ${p.toFixed(1)}%, ${oscuro.hex})`;
    }
    return `--spectrum-gray-${paso}: ${valor};`;
  }).join('\n    ');
}

// Las variables de un tema. Van en cada raíz de Spectrum (la del panel y las de sus tooltips y avisos, que salen
// fuera): son los elementos con sus clases «spectrum--…». Y el tema se elige con data-rutas-scheme en <html>, porque
// Spectrum pone a la vez todas sus clases de tema en la raíz.
function tema(modo) {
  const c = tokens.color[modo];
  return `
  html[data-rutas-scheme="${modo}"] [class*="spectrum--"] {
    ${grises(modo)}
    --rj-bg: ${c.bg};
    --rj-surface: ${c.surface};
    --rj-surface-2: ${c['surface-2']};
    --rj-raised: ${c.raised};
    --rj-line: ${c.line};
    --rj-ink: ${c.ink};
    --rj-muted: ${c.muted};
    --rj-warn: ${c.warn};
    --rj-warn-text: ${c['warn-text']};
    --rj-shadow-sm: ${tokens.shadow[modo].sm};
    --rj-accent: var(--rutas-accent, ${c.accent});
    --rj-on-accent: var(--rutas-on-accent, ${c['on-accent']});
    /* Sin --rutas-accent, estas mezclas no valen nada y mandan los roles de la marca (el respaldo de var()).
       Con él: al pasar por encima, un 14 % más oscuro, como antes; el texto, legible sobre su tinte en los dos
       temas (AA con colores de todo el círculo); el fondo suave, un tinte de la superficie. */
    --rj-accent-hover-propio: color-mix(in srgb, var(--rutas-accent) 86%, #000);
    --rj-accent-text-propio: color-mix(in oklab, var(--rutas-accent) ${modo === 'dark' ? 70 : 50}%, ${c.ink});
    --rj-accent-soft-propio: color-mix(in oklab, var(--rutas-accent) ${modo === 'dark' ? 25 : 15}%, ${c.surface});
    --rj-accent-hover: var(--rj-accent-hover-propio, ${c['accent-hover']});
    --rj-accent-text: var(--rj-accent-text-propio, ${c['accent-text']});
    --rj-accent-soft: var(--rj-accent-soft-propio, ${c['accent-soft']});
    --rj-warn-soft: ${c['warn-soft']};
    --rj-danger-soft: ${c['danger-soft']};
    --spectrum-accent-background-color-default: var(--rj-accent);
    --spectrum-accent-background-color-hover: var(--rj-accent-hover);
    --spectrum-accent-background-color-down: var(--rj-accent-hover);
    --spectrum-accent-background-color-key-focus: var(--rj-accent-hover);
    --spectrum-accent-content-color-default: var(--rj-accent-text);
    --spectrum-accent-content-color-hover: var(--rj-accent-text);
    --spectrum-accent-color-900: var(--rj-accent);
    --spectrum-accent-color-1000: var(--rj-accent-hover);
    --spectrum-alias-focus-color: ${c.focus};
  }
  html[data-rutas-scheme="${modo}"] .rutas-toast {
    background: ${c.inverse};
    color: ${c['on-inverse']};
    box-shadow: ${tokens.shadow[modo].lg};
  }`;
}

const R = tokens.radius;
const F = tokens.font.family;
const M = tokens.motion;

const CSS = `
  @font-face { font-family: "Lexend"; src: url(${lexend}) format("woff2"); font-weight: 100 900; font-display: block; }
  @font-face {
    font-family: "Martian Mono"; src: url(${martianMono}) format("woff2");
    font-weight: 100 800; font-stretch: 75% 112.5%; font-display: block;
  }
  ${tema('light')}
  ${tema('dark')}

  html[data-rutas-scheme] [class*="spectrum--"] {
    --rj-radius-sm: ${R.sm}px;
    --rj-radius-md: ${R.md}px;
    --spectrum-alias-border-radius-regular: ${R.sm}px;
    --spectrum-alias-border-radius-small: ${R.xs}px;
    --spectrum-global-font-family-base: ${F.ui};
    --spectrum-global-font-family-code: ${F.mono};
  }
  /* La letra: Lexend en todo, Martian Mono (al 87,5 % de ancho) en comandos, rutas y alias (clase rutas-mono). Con
     !important porque Spectrum escribe su familia en muchas de sus clases. */
  html[data-rutas-scheme] [class*="spectrum--"],
  html[data-rutas-scheme] [class*="spectrum--"] *:not(.rutas-mono):not(code):not(kbd):not(samp) {
    font-family: ${F.ui} !important;
  }
  html[data-rutas-scheme] .rutas-mono,
  html[data-rutas-scheme] [class*="spectrum--"] :is(code, kbd, samp) {
    font-family: ${F.mono} !important;
    font-variation-settings: "wdth" 87.5;
  }

  /* Los fondos de la marca: el del panel y, en la barra lateral, la superficie. */
  html[data-rutas-scheme] .rutas-root { background-color: var(--rj-bg); }

  /* Altura de fila del árbol: Spectrum fija cada fila del TreeView a 40px, lo que
     APRETABA el nombre + sus botones (y, al darles aire, se solapaban). El árbol se
     renderiza estático (sin virtualización: filas en flujo normal, position:relative),
     así que dejar la fila crecer a su contenido es seguro y empuja a las siguientes.
     Acotado al treegrid para no tocar las filas planas (búsqueda/comandos). */
  .rutas-root [role="treegrid"] [role="row"] {
    height: auto !important;
    min-height: var(--spectrum-global-dimension-size-500, 40px);
  }

  /* Botones de copiado: "chips" con el color de acento para que se noten y se lean
     como clicables-para-copiar. !important para ganar al CSS de Spectrum; el texto va en
     el color de texto del acento, que es el que tiene contraste sobre el fondo. */
  .rutas-copybtn {
    --copy-accent: var(--rj-accent);
    border: 1px solid color-mix(in srgb, var(--copy-accent) 45%, transparent) !important;
    background: color-mix(in srgb, var(--copy-accent) 12%, transparent) !important;
    border-radius: var(--rj-radius-sm) !important;
    color: var(--rj-accent-text) !important;
    font-weight: 500;
    transition: background 120ms ease, border-color 120ms ease;
  }
  .rutas-copybtn * { color: var(--rj-accent-text) !important; fill: var(--rj-accent-text) !important; }
  .rutas-copybtn:hover {
    background: color-mix(in srgb, var(--copy-accent) 22%, transparent) !important;
    border-color: color-mix(in srgb, var(--copy-accent) 65%, transparent) !important;
  }
  .rutas-copybtn:active {
    background: color-mix(in srgb, var(--copy-accent) 32%, transparent) !important;
  }

  /* Copiar el comando de arranque es LA acción de cada fila: va en relleno sólido para que
     se distinga de un vistazo de los chips de copiar ruta/alias, que son secundarios. El texto,
     oscuro sobre el turquesa de la marca; sobre un RUTAS_ACCENT propio, el que más contraste dé. */
  .rutas-runbtn {
    border: 1px solid var(--rj-accent) !important;
    background: var(--rj-accent) !important;
    border-radius: var(--rj-radius-sm) !important;
    color: var(--rj-on-accent) !important;
    font-weight: 600;
    transition: filter 120ms ease;
  }
  .rutas-runbtn * { color: var(--rj-on-accent) !important; fill: var(--rj-on-accent) !important; }
  .rutas-runbtn:hover { filter: brightness(1.08); }
  .rutas-runbtn:active { filter: brightness(0.92); }
  /* El de una CLI que no está instalada en este equipo: en gris, sin relleno y sin efectos, porque no copia nada. */
  .rutas-runbtn:disabled {
    border-color: var(--rj-line) !important;
    background: transparent !important;
    cursor: not-allowed;
  }
  .rutas-runbtn:disabled * { color: var(--rj-muted) !important; fill: var(--rj-muted) !important; }
  .rutas-runbtn:disabled:hover, .rutas-runbtn:disabled:active { filter: none; }
  /* En la barra lateral, el nombre de la que no está instalada, y en FlagsBar, el aviso que dice por qué. */
  .rutas-cli-off { color: var(--rj-muted) !important; }
  .rutas-cli-aviso { display: block; margin-top: 8px; font-size: 12px; color: var(--rj-muted); }

  /* Las tres selecciones, como sus componentes del design system (design/docs/components.md). Van sobre los
     estados ARIA de los botones de ActionGroup, con !important para ganar al CSS de Spectrum. Su anillo de foco
     va en ::after, así que estas sombras no lo tapan. */
  /* La CLI de la barra lateral (hj-cli): la elegida, en turquesa suave con su borde. */
  .rutas-root .rutas-nav [role="radio"][aria-checked="true"] {
    background: var(--rj-accent-soft) !important;
    border-color: transparent !important;
    box-shadow: inset 0 0 0 1px var(--rj-accent);
    color: var(--rj-ink) !important;
  }
  .rutas-root .rutas-nav [role="radio"][aria-checked="true"] * { color: var(--rj-ink) !important; }
  /* Los modos (hj-seg): un carril, y el elegido, elevado y más claro que él en los dos temas. */
  .rutas-root .rutas-seg {
    --column-gap: 2px;
    padding: 3px;
    border-radius: var(--rj-radius-md);
    background: var(--rj-surface-2);
  }
  .rutas-root .rutas-seg [role="radio"] {
    background: transparent !important;
    border-color: transparent !important;
    border-radius: calc(var(--rj-radius-md) - 3px) !important;
    color: var(--rj-muted) !important;
  }
  .rutas-root .rutas-seg [role="radio"]:hover { color: var(--rj-ink) !important; }
  .rutas-root .rutas-seg [role="radio"][aria-checked="true"] {
    background: var(--rj-raised) !important;
    box-shadow: var(--rj-shadow-sm), inset 0 0 0 1px var(--rj-line);
    color: var(--rj-ink) !important;
  }
  /* Los extras (hj-switch): uno puesto, en turquesa suave; uno con aviso (warn) puesto, en ámbar. */
  .rutas-root .rutas-extras [role="checkbox"][aria-checked="true"] {
    background: var(--rj-accent-soft) !important;
    border-color: var(--rj-accent) !important;
    color: var(--rj-ink) !important;
  }
  .rutas-root .rutas-extras [role="checkbox"][aria-checked="true"]:has(.rutas-warn) {
    background: var(--rj-warn-soft) !important;
    border-color: var(--rj-warn) !important;
  }
  .rutas-root .rutas-extras [role="checkbox"][aria-checked="true"] .rutas-warn { color: var(--rj-warn-text) !important; }

  /* El aviso de copiado, el del design system (hj-toast): inverso, con el símbolo, abajo en el centro. Va en <body>,
     fuera de Spectrum, así que sus colores salen de cada tema (arriba) y no de las --rj-*. Su zona (role="status")
     está siempre, vacía, para que el lector de pantalla anuncie cada aviso que entra en ella. */
  .rutas-toasts {
    position: fixed; left: 0; right: 0; bottom: ${tokens.space[6]}px; z-index: 100000;
    display: flex; justify-content: center;
    pointer-events: none;
  }
  .rutas-toast {
    pointer-events: auto;
    display: inline-flex; align-items: center; gap: ${tokens.space[3]}px;
    max-width: min(420px, calc(100vw - 24px));
    padding: ${tokens.space[2]}px ${tokens.space[4]}px ${tokens.space[2]}px ${tokens.space[2]}px;
    border-radius: ${R.lg}px;
    font: ${tokens.font.weight.medium} ${tokens.font.size.sm}px / 1.35 ${F.ui};
    animation: rutas-toast-in ${M.duration.slow} ${M.easing.jump};
  }
  .rutas-toast__symbol { width: 32px; height: 32px; flex: none; }
  @keyframes rutas-toast-in { from { opacity: 0; transform: translateY(10px) scale(0.98); } }
  @media (prefers-reduced-motion: reduce) { .rutas-toast { animation: none; } }`;

// La luminancia relativa (WCAG) de un color #rgb o #rrggbb; null si no lo es.
function luminancia(color) {
  let h = /^#([0-9a-f]{3}|[0-9a-f]{6})$/i.exec(color);
  if (!h) return null;
  h = h[1].length === 3 ? h[1].replace(/./g, '$&$&') : h[1];
  const [r, g, b] = [0, 2, 4].map((i) => {
    const c = parseInt(h.slice(i, i + 2), 16) / 255;
    return c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
  });
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

// Se inyecta una vez, antes de montar la app (index.jsx), para que el primer pintado ya salga con la marca.
let injected = false;
export function injectTheme() {
  if (injected || typeof document === 'undefined') return;
  injected = true;
  const s = document.createElement('style');
  s.setAttribute('data-rutas-theme', '');
  s.appendChild(document.createTextNode(CSS));
  document.head.appendChild(s);
  // Sobre un acento propio, el texto del botón: blanco u oscuro, el que más contraste dé (blanco si no es #hex).
  const root = document.documentElement;
  const propio = root.style.getPropertyValue('--rutas-accent').trim();
  if (propio) {
    const L = luminancia(propio);
    const oscuro = tokens.color.light['on-accent'];
    const blanco = L === null || 1.05 / (L + 0.05) >= (L + 0.05) / (luminancia(oscuro) + 0.05);
    root.style.setProperty('--rutas-on-accent', blanco ? '#fff' : oscuro);
  }
}

// El tema activo, en <html>: las reglas de arriba lo leen de ahí.
export function setSchemeAttribute(scheme) {
  if (typeof document !== 'undefined') document.documentElement.setAttribute('data-rutas-scheme', scheme);
}
