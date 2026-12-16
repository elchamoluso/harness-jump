// instalados.js — qué agentes de launchers.json están instalados en este equipo. El panel y la extensión enseñan en
// gris los que no, y no copian su comando: la terminal no lo encontraría.
//
// Se busca como lo haría la terminal: su programa en el PATH. Pero el servidor del 7777 corre bajo launchd o systemd,
// con un PATH corto (/usr/bin:/bin…), así que también se mira en las carpetas donde los dejan sus instaladores, npm,
// Homebrew, nvm, Bun y Volta. Un `<bin>-shim` no cuenta, porque el del kit para Codex solo lanza el de verdad, si lo
// hay; lo que dice `buscar` en launchers.json, sí, si es un ejecutable: dónde deja ese agente su programa de verdad.
'use strict';
const fs = require('fs');
const os = require('os');
const path = require('path');

const CARPETAS = [
  '~/.local/bin', '~/bin', '/opt/homebrew/bin', '/usr/local/bin', '/home/linuxbrew/.linuxbrew/bin', '~/.npm-global/bin',
  '~/.bun/bin', '~/.volta/bin', '~/.nvm/versions/node/*/bin',
];

// Una ruta de launchers.json: «~» al principio es tu carpeta personal, y una «$VARIABLE», su valor (una ruta absoluta).
// Sin ese valor da null y la ruta no se mira: con «$X/bin/codex» y X vacía se miraría /bin/codex.
function expandir(p, home, env) {
  const m = /^\$([A-Za-z_][A-Za-z0-9_]*)(?=\/|$)/.exec(p);
  if (m) return env[m[1]] && path.isAbsolute(env[m[1]]) ? env[m[1]] + p.slice(m[0].length) : null;
  return p === '~' ? home : p.startsWith('~/') ? path.join(home, p.slice(2)) : p;
}

// Las carpetas de un patrón con «*» en un tramo entero (las versiones de nvm), sin glob: un readdir por tramo.
function abrir(patron) {
  let rutas = [path.sep];
  for (const tramo of patron.split(path.sep).filter(Boolean)) {
    rutas = tramo !== '*' ? rutas.map((r) => path.join(r, tramo)) : rutas.flatMap((r) => {
      try { return fs.readdirSync(r).sort().map((n) => path.join(r, n)); } catch (e) { return []; }
    });
  }
  return rutas;
}

function ejecutable(f) {
  try {
    const st = fs.statSync(f);
    return st.isFile() && (st.mode & 0o111) !== 0;
  } catch (e) {
    return false;
  }
}

const esShim = (f, bin) => {
  try { return path.basename(fs.realpathSync(f)) === bin + '-shim'; } catch (e) { return false; }
};

function instalada(cli, { env = process.env, home = env.HOME || os.homedir(), carpetas = CARPETAS } = {}) {
  const bin = (cli && cli.bin) || '';
  if (!bin) return false;
  const ejecutableEn = (p) => { const f = expandir(p, home, env); return !!f && ejecutable(f); };
  if (bin.includes('/')) return ejecutableEn(bin);
  // Solo las entradas absolutas del PATH: una relativa (como «.») depende de dónde se abra la terminal.
  const dirs = new Set((env.PATH || '').split(path.delimiter).filter((d) => path.isAbsolute(d)));
  for (const c of carpetas) {
    const e = expandir(c, home, env);
    if (e) for (const d of abrir(e)) dirs.add(d);
  }
  for (const d of dirs) {
    const f = path.join(d, bin);
    if (ejecutable(f) && !esShim(f, bin)) return true;
  }
  return (cli.buscar || []).some(ejecutableEn);
}

module.exports = { instalada, CARPETAS };
