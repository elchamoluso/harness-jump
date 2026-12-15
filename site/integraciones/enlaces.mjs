// Every link and resource inside the built site must exist: the page, the file and, when there is one, the anchor.
// Links to other sites are not checked here (the build runs without the network).
import fs from 'node:fs';
import path from 'node:path';
import { htmls } from './cabeceras.mjs';

const FUERA = /^(?:[a-z][a-z0-9+.-]*:|\/\/)/i;
const ENTIDADES = { '&amp;': '&', '&quot;': '"', '&#39;': "'", '&lt;': '<', '&gt;': '>' };
const desentidad = (s) => s.replace(/&(amp|quot|#39|lt|gt);/g, (e) => ENTIDADES[e]);

export function comprobarEnlaces(salida, redirects) {
	const desvios = new Set(
		fs
			.readFileSync(redirects, 'utf8')
			.split('\n')
			.filter((l) => l.trim() && !l.trim().startsWith('#'))
			.map((l) => l.trim().split(/\s+/)[0]),
	);
	const ids = new Map();
	const idsDe = (archivo) => {
		if (!ids.has(archivo)) {
			const html = fs.readFileSync(archivo, 'utf8');
			ids.set(archivo, new Set([...html.matchAll(/\s(?:id|name)="([^"]+)"/g)].map((m) => desentidad(m[1]))));
		}
		return ids.get(archivo);
	};
	const rotos = [];
	for (const archivo of htmls(salida)) {
		// Scripts and styles may hold strings that look like links: they are not links.
		const html = fs.readFileSync(archivo, 'utf8').replace(/<(script|style)\b[\s\S]*?<\/\1>/gi, '');
		const urls = [];
		for (const [, attr, valor] of html.matchAll(/\s(href|src|srcset)="([^"]*)"/g)) {
			if (attr === 'srcset') urls.push(...valor.split(',').map((v) => v.trim().split(/\s+/)[0]));
			else urls.push(valor);
		}
		for (const bruto of urls) {
			const url = desentidad(bruto);
			if (!url || FUERA.test(url)) continue;
			const [ruta, ancla = ''] = url.split('#');
			const limpia = decodeURIComponent(ruta.split('?')[0]);
			if (desvios.has(limpia) || limpia.startsWith('/cdn-cgi/')) continue;
			let destino = !limpia ? archivo : limpia.startsWith('/') ? path.join(salida, limpia) : path.join(path.dirname(archivo), limpia);
			if (fs.existsSync(destino) && fs.statSync(destino).isDirectory()) destino = path.join(destino, 'index.html');
			const donde = `${path.relative(salida, archivo)} → ${url}`;
			if (!fs.existsSync(destino)) {
				rotos.push(donde);
				continue;
			}
			if (ancla && destino.endsWith('.html') && !idsDe(destino).has(decodeURIComponent(ancla))) {
				rotos.push(`${donde} (no hay ancla «${ancla}»)`);
			}
		}
	}
	return [...new Set(rotos)].sort();
}
