// Astro integration: brings the repo into the site before each build, and checks the result after it.
//   before: the documentation as Starlight pages (src/content/docs), and in public/ the files served as they are
//           (the install prompts, the architecture maps, the design system, the brand files, security.txt…);
//   after:  every internal link and anchor must exist, and _headers gets the hashes of the inline scripts.
// Everything it writes is generated: src/content/docs, src/assets/marca and public/ are not in git.
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { IDIOMAS, DOCS, REPO, GITHUB, RAW, pagina, archivoDe, reescribirEnlaces } from './docs.mjs';
import { escribirCabeceras, htmls } from './cabeceras.mjs';
import { comprobarEnlaces } from './enlaces.mjs';
import { dibujarDiagramas } from './diagramas.mjs';
import { fuentesCSP } from './analitica.mjs';

const SITE = path.resolve(import.meta.dirname, '..');
const URL_SITIO = 'https://harness-jump.dev';
const PUBLICO = path.join(SITE, 'public');
const CONTENIDO = path.join(SITE, 'src', 'content', 'docs');
const MARCA = path.join(SITE, 'src', 'assets', 'marca');
const ESTATICO = path.join(SITE, 'estatico');

const escribir = (destino, datos) => {
	fs.mkdirSync(path.dirname(destino), { recursive: true });
	fs.writeFileSync(destino, datos);
};
const copiar = (origen, destino) => {
	fs.mkdirSync(path.dirname(destino), { recursive: true });
	fs.cpSync(path.join(REPO, origen), destino, { recursive: true });
};

// The architecture maps and the design system explorer are pages of their own: their links, rewritten.
function paginaSuelta(origen, destino, errores) {
	const html = fs.readFileSync(path.join(REPO, origen), 'utf8');
	escribir(path.join(PUBLICO, destino), reescribirEnlaces(html, origen, errores));
}

// RFC 9116: a security.txt that expires in a year less a day, renewed by every build.
function securityTxt(hoy) {
	const caduca = new Date(hoy.getTime() + 364 * 24 * 3600 * 1000);
	return [
		'Contact: mailto:security@harness-jump.dev',
		`Contact: ${GITHUB}/security/advisories/new`,
		`Expires: ${caduca.toISOString().replace(/\.\d{3}Z$/, 'Z')}`,
		'Preferred-Languages: en, es, pt',
		`Canonical: ${URL_SITIO}/.well-known/security.txt`,
		`Policy: ${URL_SITIO}/security/`,
		'',
	].join('\n');
}

// llmstxt.org: what an agent should read, in Markdown, starting with the install prompts.
function llmsTxt() {
	const lineas = [
		'# harness-jump',
		'',
		'> One portable brain for your coding agents: Claude Code at the centre, with Codex and Antigravity (agy) if you',
		'> want them. The same AGENTS.md rules, memory, handoffs, MCP servers and safety guards on every computer.',
		'',
		'To install it with an agent, download the prompt for your language with curl, read all of it and follow it. It',
		'interviews the person before it changes anything.',
		'',
		'## Install with an agent',
		'',
		`- [English](${URL_SITIO}/install.md): the install interview`,
		`- [Español](${URL_SITIO}/es/install.md): la entrevista para instalar`,
		`- [Português](${URL_SITIO}/pt/install.md): a entrevista para instalar`,
		'',
		'## Docs',
		'',
	];
	for (const [base, slug] of DOCS) {
		if (base.startsWith('site/') || base.startsWith('docs/install-with-an-agent')) continue;
		lineas.push(`- [${slug}](${RAW}/${base}.md)`);
	}
	lineas.push('', '## Optional', '', `- [Source code](${GITHUB})`, '');
	return lineas.join('\n');
}

export function generar() {
	const errores = [];
	for (const dir of [CONTENIDO, MARCA, PUBLICO]) fs.rmSync(dir, { recursive: true, force: true });

	for (const [base, slug] of DOCS) {
		for (const idioma of IDIOMAS) {
			escribir(path.join(CONTENIDO, archivoDe(slug, idioma.prefijo)), pagina(base, idioma, errores));
		}
	}

	// The files served as they are.
	fs.cpSync(ESTATICO, PUBLICO, { recursive: true, filter: (f) => !f.endsWith('_headers') });
	copiar('docs/install-with-an-agent.md', path.join(PUBLICO, 'install.md'));
	copiar('docs/install-with-an-agent.es.md', path.join(PUBLICO, 'es', 'install.md'));
	copiar('docs/install-with-an-agent.pt-PT.md', path.join(PUBLICO, 'pt', 'install.md'));
	copiar('design/assets', path.join(PUBLICO, 'brand', 'assets'));
	copiar('design/tokens', path.join(PUBLICO, 'brand', 'tokens'));
	copiar('docs/screenshots', path.join(PUBLICO, 'media', 'screenshots'));
	for (const f of ['favicon.svg', 'favicon.ico', 'apple-touch-icon.png']) {
		copiar(`design/assets/favicon/${f}`, path.join(PUBLICO, f));
	}
	copiar('design/assets/banners/social.png', path.join(PUBLICO, 'og.png'));
	paginaSuelta('docs/architecture-map.html', 'architecture-map/index.html', errores);
	paginaSuelta('docs/architecture-map.es.html', 'es/architecture-map/index.html', errores);
	paginaSuelta('docs/architecture-map.pt-PT.html', 'pt/architecture-map/index.html', errores);
	paginaSuelta('design/index.html', 'design-system/index.html', errores);
	escribir(path.join(PUBLICO, '.well-known', 'security.txt'), securityTxt(new Date()));
	escribir(path.join(PUBLICO, 'llms.txt'), llmsTxt());

	// What the pages import: the logo, Phidi and the fonts, so that Astro fingerprints them.
	for (const f of ['logo/lockup-light.svg', 'logo/lockup-dark.svg', 'logo/symbol.svg']) {
		copiar(`design/assets/${f}`, path.join(MARCA, path.basename(f)));
	}
	copiar('design/assets/mascot', path.join(MARCA, 'phidi'));
	copiar('design/assets/fonts', path.join(MARCA, 'fonts'));
	copiar('design/tokens', path.join(MARCA, 'tokens'));
	copiar('design/assets/icons/ui', path.join(MARCA, 'ui'));

	if (errores.length) throw new Error(`harness-jump: enlaces que no se pueden llevar a la web:\n- ${errores.join('\n- ')}`);
}

// Before everything else (Starlight reads the logo while it sets itself up): the repo, brought into the site.
export function traer() {
	return {
		name: 'harness-jump-traer',
		hooks: {
			'astro:config:setup': async ({ logger }) => {
				generar();
				const diagramas = await dibujarDiagramas(CONTENIDO, PUBLICO);
				logger.info(`documentación del repo, en src/content/docs y public/; ${diagramas} diagrama(s) dibujados`);
			},
		},
	};
}

// After everything else (search and sitemap included): links checked, and _headers with the inline scripts' hashes.
export function comprobar() {
	return {
		name: 'harness-jump-comprobar',
		hooks: {
			'astro:build:done': ({ dir, logger }) => {
				const salida = fileURLToPath(dir);
				const rotos = comprobarEnlaces(salida, path.join(ESTATICO, '_redirects'));
				if (rotos.length) throw new Error(`enlaces rotos (${rotos.length}):\n- ${rotos.join('\n- ')}`);
				// A Mermaid diagram that diagramas.mjs did not draw would show on its page as code.
				const sinDibujar = htmls(salida).filter((f) => fs.readFileSync(f, 'utf8').includes('data-language="mermaid"'));
				if (sinDibujar.length) {
					throw new Error(`diagramas de Mermaid sin dibujar, como código:\n- ${sinDibujar.join('\n- ')}`);
				}
				const hashes = escribirCabeceras(salida, path.join(ESTATICO, '_headers'), fuentesCSP());
				logger.info(`enlaces bien; _headers con ${hashes} script(s) en línea`);
			},
		},
	};
}
