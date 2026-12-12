/*
 * config.js — Lector compartido de rutas.config.sh (CommonJS, sin dependencias).
 *
 * Lee rutas.config.sh SIN ejecutarlo, pero con las reglas de comillas de bash, para leer lo mismo que
 * loader.sh y regenerate-rutas.sh, que lo sourcean: entre comillas dobles, \" \$ \` \\ y $HOME o ${HOME};
 * entre simples, todo tal cual ('\'' mete una); sin comillas, \x es x, y un # a principio de palabra
 * empieza un comentario. Admite export delante y varias asignaciones por línea (con ; o espacios). Las
 * demás expansiones ($(…), `…`, $OTRA) no se hacen: se quedan como texto.
 */
'use strict';
const fs = require('fs');

const HOME_RE = /^\$(?:\{HOME\}|HOME(?![A-Za-z0-9_]))/;

function readConfig(file) {
  const cfg = {};
  let txt;
  try { txt = fs.readFileSync(file, 'utf8'); } catch (e) { return cfg; }
  const home = process.env.HOME || process.env.USERPROFILE || '';
  const corta = (c) => c === ' ' || c === '\t' || c === ';';
  for (const raw of txt.split('\n')) {
    const line = raw.replace(/\r$/, '');
    let i = 0;
    for (;;) {
      while (i < line.length && corta(line[i])) i++;
      const m = /^(?:export[ \t]+)?(RUTAS_[A-Z0-9_]+)=/.exec(line.slice(i));
      if (!m) break;
      i += m[0].length;
      let v = '';
      while (i < line.length && !corta(line[i])) {
        const c = line[i];
        const h = c === '$' && HOME_RE.exec(line.slice(i));
        if (h) { v += home; i += h[0].length; }
        else if (c === "'") {
          const fin = line.indexOf("'", i + 1) === -1 ? line.length : line.indexOf("'", i + 1);
          v += line.slice(i + 1, fin);
          i = fin + 1;
        } else if (c === '"') {
          for (i++; i < line.length && line[i] !== '"';) {
            const hd = line[i] === '$' && HOME_RE.exec(line.slice(i));
            if (hd) { v += home; i += hd[0].length; }
            else if (line[i] === '\\' && i + 1 < line.length && '"$`\\'.includes(line[i + 1])) { v += line[i + 1]; i += 2; }
            else { v += line[i]; i++; }
          }
          i++;
        } else if (c === '\\') { v += line.slice(i + 1, i + 2); i += 2; }
        else { v += c; i++; }
      }
      cfg[m[1]] = v;
    }
  }
  return cfg;
}

module.exports = { readConfig };
