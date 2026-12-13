// tests/comun.js — ayudantes de Node para los tests (sin npm ni empaquetador).
'use strict';
const fs = require('fs');
const path = require('path');

// La lógica pura de la UI, cargada tal cual en Node, sin empaquetador: se quitan los `export` y se devuelven sus funciones
// y constantes. extension/lib/rutas.js (la que comparten el panel y la extensión) no importa nada; src/data.js solo la
// importa a ella. Si alguno importa otra cosa, falla en voz alta: este cargador ya no valdría.
const LIB = '../extension/lib/rutas.js';
const exportados = (src) => [...src.matchAll(/^export\s+(?:function|const|let)\s+([A-Za-z_$][\w$]*)/gm)].map((m) => m[1]);

function libJs(modulo) {
  const src = fs.readFileSync(path.join(modulo, 'extension', 'lib', 'rutas.js'), 'utf8');
  if (/^\s*(import\s|export\s*\{)/m.test(src)) throw new Error('extension/lib/rutas.js importa algo: este cargador ya no vale');
  return new Function(src.replace(/^export\s+/gm, '') + '\nreturn { ' + exportados(src).join(', ') + ' };')();
}

function dataJs(modulo) {
  const lib = libJs(modulo);
  let src = fs.readFileSync(path.join(modulo, 'src', 'data.js'), 'utf8');
  const reexportados = [...src.matchAll(/^export\s*\{([^}]*)\}\s*from\s*'([^']*)'/gm)]
    .flatMap((m) => (m[2] === LIB ? m[1].split(',').map((s) => s.trim()).filter(Boolean) : ['?' + m[2]]));
  src = src.replace(/^(?:import|export)\s*\{[^}]*\}\s*from\s*'([^']*)';?[ \t]*$/gm, (todo, de) => (de === LIB ? '' : todo));
  if (/^\s*(import\s|export\s*\{)/m.test(src) || reexportados.some((n) => n.startsWith('?'))) {
    throw new Error('src/data.js importa algo más que ' + LIB + ': este cargador ya no vale');
  }
  const nombres = Object.keys(lib);
  const propios = new Function(...nombres, src.replace(/^export\s+/gm, '') + '\nreturn { ' + exportados(src).join(', ') + ' };')(
    ...nombres.map((n) => lib[n]));
  for (const n of reexportados) {
    if (!(n in lib)) throw new Error('src/data.js reexporta ' + n + ', que no está en ' + LIB);
    propios[n] = lib[n];
  }
  return propios;
}

// El window.DATA que generate-dashboard.js inyectó en dashboard.html.
function datos(html) {
  const txt = fs.readFileSync(html, 'utf8');
  const i = txt.indexOf('window.DATA = ');
  const f = txt.indexOf(';</script>', i);
  if (i === -1 || f === -1) throw new Error('dashboard.html sin window.DATA');
  return JSON.parse(txt.slice(i + 'window.DATA = '.length, f));
}

module.exports = { dataJs, libJs, datos };
