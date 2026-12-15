// The Mermaid diagrams of the docs (docs/architecture*.md), drawn at build time as inline SVG, twice: in light and in
// dark, and marca.css shows the theme's. Visitors get no JavaScript, and the CSP stays as it is.
// They are much wider than the page's column, so the page shows each one whole, as an overview, and links to it alone
// at its own size (public/diagramas/), where it reads well and the browser zooms and pans it.
// It runs on the pages that generar() writes, before Astro reads them: each ```mermaid block becomes an HTML block,
// which Markdown passes as it is. mermaid-isomorphic draws them in a headless Chrome or Chromium of the build machine:
// CHROME_PATH, or where they usually are (GitHub's Ubuntu runners have Google Chrome). Without one the build fails,
// rather than show the diagrams' code on the page.
import fs from 'node:fs';
import path from 'node:path';
import { createMermaidRenderer } from 'mermaid-isomorphic';

const NAVEGADORES = [
	'/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
	'/Applications/Chromium.app/Contents/MacOS/Chromium',
	'/usr/bin/google-chrome',
	'/usr/bin/google-chrome-stable',
	'/usr/bin/chromium',
	'/usr/bin/chromium-browser',
];

// Arial is in Windows and macOS, and Liberation Sans, which has its metrics, comes with Chrome on Linux: the boxes are
// measured with the same widths the visitor's browser draws.
const TEMAS = [
	['claro', { theme: 'neutral', fontFamily: 'arial, sans-serif' }],
	['oscuro', { theme: 'dark', fontFamily: 'arial, sans-serif' }],
];

const ENLACE = {
	en: 'View the diagram full size',
	es: 'Ver el diagrama a tamaño completo',
	'pt-PT': 'Ver o diagrama em tamanho real',
};

const BLOQUE = /^```mermaid[ \t]*\n([\s\S]*?)\n```[ \t]*$/gm;

function navegador() {
	const elegido = process.env.CHROME_PATH;
	if (elegido && !fs.existsSync(elegido)) throw new Error(`harness-jump: CHROME_PATH es ${elegido}, que no existe`);
	const ruta = elegido || NAVEGADORES.find((r) => fs.existsSync(r));
	if (!ruta) {
		throw new Error(
			'harness-jump: los diagramas de Mermaid se dibujan con Chrome o Chromium, y no hay ninguno: instala uno, o ' +
				'pon su ruta en CHROME_PATH',
		);
	}
	return ruta;
}

// An HTML block in Markdown ends at the first blank line, so the SVG must not have one.
const enUnBloque = (svg) => svg.replace(/\n[ \t]*\n/g, '\n');

// The diagram alone, at its own size and on white: the light one, which reads on any browser's background.
const suelto = ({ svg, width, height }) =>
	svg.replace(/^<svg([^>]*)>/, (_, attrs) => {
		const sin = attrs.replace(/\s(?:width|height|style)="[^"]*"/g, '');
		return `<svg${sin} width="${width}" height="${height}" style="background-color: #fff">`;
	});

export async function dibujarDiagramas(contenido, publico) {
	const paginas = fs
		.readdirSync(contenido, { recursive: true })
		.filter((f) => f.endsWith('.md') && fs.readFileSync(path.join(contenido, f), 'utf8').includes('```mermaid'));
	if (!paginas.length) return 0;
	const dibujar = createMermaidRenderer({ launchOptions: { executablePath: navegador() } });
	let total = 0;
	for (const relativa of paginas) {
		const pagina = path.join(contenido, relativa);
		const slug = relativa.split(path.sep).join('/').replace(/(\/index)?\.md$/, '');
		const idioma = slug.startsWith('es/') ? 'es' : slug.startsWith('pt/') ? 'pt-PT' : 'en';
		const texto = fs.readFileSync(pagina, 'utf8');
		const fuentes = [...texto.matchAll(BLOQUE)].map((m) => m[1]);
		// Both themes at once, so that they share one browser.
		const [claros, oscuros] = await Promise.all(
			TEMAS.map(async ([tema, mermaidConfig]) => {
				const resultados = await dibujar(fuentes, { prefix: `diagrama-${tema}`, mermaidConfig });
				return resultados.map((r, i) => {
					if (r.status === 'rejected') {
						throw new Error(`harness-jump: el diagrama ${i + 1} de ${relativa} no se dibuja: ${r.reason?.message}`);
					}
					return r.value;
				});
			}),
		);
		let i = 0;
		const nuevo = texto.replace(BLOQUE, () => {
			const archivo = `diagramas/${slug}-${i + 1}.svg`;
			fs.mkdirSync(path.dirname(path.join(publico, archivo)), { recursive: true });
			fs.writeFileSync(path.join(publico, archivo), suelto(claros[i]));
			const html =
				`<figure class="hj-diagrama"><div class="hj-diagrama-claro">${enUnBloque(claros[i].svg)}</div>` +
				`<div class="hj-diagrama-oscuro">${enUnBloque(oscuros[i].svg)}</div>` +
				`<figcaption><a href="/${archivo}">${ENLACE[idioma]}</a></figcaption></figure>`;
			i += 1;
			return html;
		});
		fs.writeFileSync(pagina, nuevo);
		total += fuentes.length;
	}
	return total;
}
