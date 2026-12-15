// _headers: the template in estatico/, with the SHA-256 of every inline script the build left in the pages, so that
// the Content-Security-Policy can allow exactly those and no others.
import fs from 'node:fs';
import path from 'node:path';
import crypto from 'node:crypto';

export function htmls(dir) {
	return fs
		.readdirSync(dir, { recursive: true, withFileTypes: true })
		.filter((e) => e.isFile() && e.name.endsWith('.html'))
		.map((e) => path.join(e.parentPath, e.name));
}

// Data blocks are not run, so they need no hash.
const DATOS = /\btype\s*=\s*["']?application\/(ld\+)?json/i;

export function hashesDeScripts(salida) {
	const hashes = new Set();
	for (const archivo of htmls(salida)) {
		const html = fs.readFileSync(archivo, 'utf8');
		for (const [, attrs, codigo] of html.matchAll(/<script\b([^>]*)>([\s\S]*?)<\/script>/gi)) {
			if (/\bsrc\s*=/i.test(attrs) || DATOS.test(attrs)) continue;
			hashes.add(`'sha256-${crypto.createHash('sha256').update(codigo, 'utf8').digest('base64')}'`);
		}
		const manejador = html.match(/<[a-z][^>]*\son[a-z]+\s*=/i);
		if (manejador) throw new Error(`${path.relative(salida, archivo)}: un atributo on…= no pasa la CSP (${manejador[0]})`);
	}
	return [...hashes].sort();
}

// fuentes: what else each directive of the CSP allows, as { 'script-src': [...] } (integraciones/analitica.mjs).
export function escribirCabeceras(salida, plantilla, fuentes = {}) {
	const hashes = hashesDeScripts(salida);
	const plantillaTexto = fs.readFileSync(plantilla, 'utf8');
	if (plantillaTexto.split('{{scripts}}').length !== 2) throw new Error('_headers: la plantilla tiene que tener {{scripts}} una sola vez, en la CSP');
	let texto = plantillaTexto.replace('{{scripts}}', hashes.join(' '));
	for (const [directiva, mas] of Object.entries(fuentes)) {
		if (!mas.length) continue;
		const csp = new RegExp(`(Content-Security-Policy:[^\\n]*?[:;] ${directiva} )([^;\\n]*)`);
		if (!csp.test(texto)) throw new Error(`_headers: la CSP no tiene «${directiva}»`);
		texto = texto.replace(csp, (_, antes, valor) => `${antes}${valor} ${mas.join(' ')}`);
	}
	const larga = texto.split('\n').find((l) => l.length > 2000);
	if (larga) throw new Error(`_headers: una línea pasa de 2.000 caracteres, el tope de Cloudflare (${larga.length})`);
	fs.writeFileSync(path.join(salida, '_headers'), texto);
	return hashes.length;
}
