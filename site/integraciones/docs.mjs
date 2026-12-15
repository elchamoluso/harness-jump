// The repo's documentation, as Starlight pages: what goes where, and how one Markdown file becomes a page.
// The repo is the only source: nothing here is written by hand twice.
import fs from 'node:fs';
import path from 'node:path';

export const REPO = path.resolve(import.meta.dirname, '..', '..');
export const GITHUB = 'https://github.com/elchamoluso/harness-jump';
export const RAW = 'https://raw.githubusercontent.com/elchamoluso/harness-jump/main';

// The base file is English (name.md); its siblings are name.es.md and name.pt-PT.md.
export const IDIOMAS = [
	{ codigo: 'en', sufijo: '', prefijo: '' },
	{ codigo: 'es', sufijo: '.es', prefijo: 'es/' },
	{ codigo: 'pt-PT', sufijo: '.pt-PT', prefijo: 'pt/' },
];

// Repo document (without the language suffix and .md) → page slug.
export const DOCS = [
	['README', 'guide'],
	['docs/install-with-an-agent', 'install-with-an-agent'],
	['docs/architecture', 'architecture'],
	['docs/benchmark-vs-google', 'benchmark-vs-google'],
	['SECURITY', 'security'],
	['site/paginas/privacy', 'privacy'],
	['modules/gws-cuentas/README', 'modules/gws-cuentas'],
	['modules/graphify-global/README', 'modules/graphify-global'],
	['modules/rutas-jump/README', 'modules/rutas-jump'],
	['modules/rutas-jump/src/logos/README', 'modules/rutas-jump/logos'],
	['modules/skillspector/README', 'modules/skillspector'],
	['modules/security-audit/README', 'modules/security-audit'],
	['design/README', 'design'],
	['design/docs/brand-guidelines', 'design/brand-guidelines'],
	['design/docs/logo', 'design/logo'],
	['design/docs/mascot', 'design/mascot'],
	['design/docs/typography', 'design/typography'],
	['design/docs/voice', 'design/voice'],
	['design/docs/color', 'design/color'],
	['design/docs/components', 'design/components'],
];
const SLUG = new Map(DOCS);

// A few titles say more on the site than the H1 of their file.
const TITULOS = {
	guide: { en: 'Overview', es: 'Visión general', 'pt-PT': 'Visão geral' },
};

// The extension's privacy policy lives with the store listing, in one file with three parts.
const POLITICA_EXTENSION = 'modules/rutas-jump/tienda/privacy.md';

const idiomaDe = (sufijo) => IDIOMAS.find((i) => i.sufijo === (sufijo ?? '')) ?? IDIOMAS[0];

// Where a link in a repo file (`desde`, a repo path) should point on the site. Returns [url, error].
export function destino(objetivo, desde) {
	if (/^[a-z][a-z0-9+.-]*:/i.test(objetivo) || objetivo.startsWith('//') || objetivo.startsWith('#')) {
		return [objetivo, null];
	}
	const corte = objetivo.indexOf('#');
	const ruta = corte < 0 ? objetivo : objetivo.slice(0, corte);
	const fragmento = corte < 0 ? '' : objetivo.slice(corte);
	let rel = path.posix.normalize(path.posix.join(path.posix.dirname(desde), decodeURI(ruta)));
	if (rel.startsWith('../')) return [objetivo, `${desde}: ${objetivo} sale del repo`];
	if (rel.endsWith('/')) rel = rel.slice(0, -1);
	const doc = rel.match(/^(.*?)(\.es|\.pt-PT)?\.md$/);
	if (doc && SLUG.has(doc[1])) return [`/${idiomaDe(doc[2]).prefijo}${SLUG.get(doc[1])}/${fragmento}`, null];
	const mapa = rel.match(/^docs\/architecture-map(\.es|\.pt-PT)?\.html$/);
	if (mapa) return [`/${idiomaDe(mapa[1]).prefijo}architecture-map/${fragmento}`, null];
	if (rel === 'design/index.html') return [`/design-system/${fragmento}`, null];
	if (rel.startsWith('design/assets/') || rel.startsWith('design/tokens/')) {
		return [`/brand/${rel.slice('design/'.length)}${fragmento}`, null];
	}
	if (rel.startsWith('docs/screenshots/')) return [`/media/${rel.slice('docs/'.length)}${fragmento}`, null];
	const abs = path.join(REPO, rel);
	if (!fs.existsSync(abs)) return [objetivo, `${desde}: ${objetivo} no existe en el repo`];
	const tipo = fs.statSync(abs).isDirectory() ? 'tree' : 'blob';
	return [`${GITHUB}/${tipo}/main/${rel}${fragmento}`, null];
}

// The parts of a line that are not code: links are rewritten only there.
function fueraDelCodigo(linea, cambiar) {
	return linea
		.split(/(`+[^`]*`+)/)
		.map((trozo, i) => (i % 2 ? trozo : cambiar(trozo)))
		.join('');
}

// Rewrites every link target in a Markdown or HTML text, outside fenced code. Collects errors.
export function reescribirEnlaces(texto, desde, errores) {
	const cambiar = (objetivo) => {
		const [url, error] = destino(objetivo, desde);
		if (error) errores.push(error);
		return url;
	};
	const enLinea = (trozo) =>
		trozo
			.replace(/(\]\()(<[^>]+>|[^)\s]+)/g, (_, a, obj) =>
				obj.startsWith('<') ? `${a}<${cambiar(obj.slice(1, -1))}>` : a + cambiar(obj),
			)
			.replace(/\b(href|src|srcset)="([^"]+)"/g, (_, attr, obj) => `${attr}="${cambiar(obj)}"`);
	let valla = null;
	return texto
		.split('\n')
		.map((linea) => {
			const m = linea.match(/^\s*(`{3,}|~{3,})/);
			if (m) {
				if (!valla) valla = m[1];
				else if (m[1][0] === valla[0] && m[1].length >= valla.length) valla = null;
				return linea;
			}
			return valla ? linea : fueraDelCodigo(linea, enLinea);
		})
		.join('\n');
}

const sinMarcas = (s) =>
	s
		.replace(/!?\[([^\]]*)\]\([^)]*\)/g, '$1')
		.replace(/[`*_]/g, '')
		.replace(/<[^>]+>/g, '')
		.replace(/\s+/g, ' ')
		.trim();

// The first paragraph of prose, for the page's meta description.
function descripcion(cuerpo) {
	let valla = false;
	const parrafo = [];
	for (const linea of cuerpo.split('\n')) {
		if (/^\s*(`{3,}|~{3,})/.test(linea)) {
			valla = !valla;
			continue;
		}
		if (valla) continue;
		const limpia = linea.replace(/^>\s?/, '').trim();
		if (!limpia) {
			if (parrafo.length) break;
			continue;
		}
		if (/^(#|\||<|---|- |\d+\.|\*\w)/.test(limpia) && !parrafo.length) continue;
		parrafo.push(limpia);
	}
	const texto = sinMarcas(parrafo.join(' '));
	if (texto.length <= 160) return texto;
	return texto.slice(0, texto.lastIndexOf(' ', 157)).replace(/[,;:·—-]+$/, '') + '…';
}

// One repo document in one language → the Markdown of its page.
export function pagina(base, idioma, errores) {
	const desde = `${base}${idioma.sufijo}.md`;
	let texto = fs.readFileSync(path.join(REPO, desde), 'utf8').replace(/\r\n/g, '\n');
	texto = texto.replace(/^\s*<picture>[\s\S]*?<\/picture>\s*/, '');
	const h1 = texto.match(/^# (.+)\n/m);
	if (!h1) {
		errores.push(`${desde}: sin título`);
		return '';
	}
	let cuerpo = texto.slice(h1.index + h1[0].length);
	cuerpo = cuerpo.replace(/^\s*\*[^\n]*(English|\[English\])[^\n]*\*\s*\n/, '');
	if (base === 'site/paginas/privacy') cuerpo += politicaDeLaExtension(idioma, errores);
	cuerpo = reescribirEnlaces(cuerpo, desde, errores);
	const slug = SLUG.get(base);
	const titulo = TITULOS[slug]?.[idioma.codigo] ?? sinMarcas(h1[1]);
	const cabecera = ['---', `title: ${JSON.stringify(titulo)}`];
	const desc = descripcion(cuerpo);
	if (desc) cabecera.push(`description: ${JSON.stringify(desc)}`);
	cabecera.push('---', '');
	return cabecera.join('\n') + cuerpo.replace(/^\n+/, '');
}

// The extension's policy, in this language, with its headings one level down.
function politicaDeLaExtension(idioma, errores) {
	const texto = fs.readFileSync(path.join(REPO, POLITICA_EXTENSION), 'utf8').replace(/\r\n/g, '\n');
	const es = texto.indexOf('\n## Política de privacidad\n');
	const pt = texto.indexOf('\n## Política de privacidade\n');
	if (es < 0 || pt < 0) {
		errores.push(`${POLITICA_EXTENSION}: no encuentro sus partes en español y en portugués`);
		return '';
	}
	let parte;
	if (idioma.codigo === 'en') {
		parte = texto.slice(texto.indexOf('\n'), es); // after the H1, the file's first line
		parte = parte.replace(/^Last updated: ([^·\n]+?)\s*·[^\n]*$/m, 'Last updated: $1.').replace(/^## /gm, '### ');
	} else {
		parte = texto.slice(idioma.codigo === 'es' ? es : pt, idioma.codigo === 'es' ? pt : texto.length);
		parte = parte.replace(/^## [^\n]*\n/, '');
	}
	parte = parte.replace(/\n---\s*$/, '\n').trim();
	// Links in the policy are relative to its own file.
	return '\n\n' + reescribirEnlaces(parte, POLITICA_EXTENSION, errores) + '\n';
}

// Where each page goes under src/content/docs: a slug that others hang from is an index.
export function archivoDe(slug, prefijo) {
	const padre = DOCS.some(([, otro]) => otro.startsWith(`${slug}/`));
	return `${prefijo}${slug}${padre ? '/index' : ''}.md`;
}
