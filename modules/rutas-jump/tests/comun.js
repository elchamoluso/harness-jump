// tests/comun.js — ayudantes de Node para los tests (sin npm ni empaquetador).
'use strict';
const fs = require('fs');
const path = require('path');

// Carga src/data.js tal cual: es JS puro (sin imports) con `export`. Se quitan los `export` y se
// devuelven sus funciones y constantes. Si algún día importa algo, falla en voz alta.
function dataJs(modulo) {
  const src = fs.readFileSync(path.join(modulo, 'src', 'data.js'), 'utf8');
  if (/^\s*import\s/m.test(src)) throw new Error('src/data.js importa algo: este cargador ya no vale');
  const nombres = [...src.matchAll(/^export\s+(?:function|const|let)\s+([A-Za-z_$][\w$]*)/gm)].map((m) => m[1]);
  return new Function(src.replace(/^export\s+/gm, '') + '\nreturn { ' + nombres.join(', ') + ' };')();
}

// El window.DATA que generate-dashboard.js inyectó en dashboard.html.
function datos(html) {
  const txt = fs.readFileSync(html, 'utf8');
  const i = txt.indexOf('window.DATA = ');
  const f = txt.indexOf(';</script>', i);
  if (i === -1 || f === -1) throw new Error('dashboard.html sin window.DATA');
  return JSON.parse(txt.slice(i + 'window.DATA = '.length, f));
}

module.exports = { dataJs, datos };
