// harness-jump.dev: Astro + Starlight, built from the repo's documentation (integraciones/repo.mjs).
import { defineConfig, passthroughImageService } from 'astro/config';
import starlight from '@astrojs/starlight';
import { traer, comprobar } from './integraciones/repo.mjs';

// Cloudflare Web Analytics, without cookies: its token is public and comes from the build's environment. Without it,
// the pages carry no beacon (local builds, forks).
const analitica = process.env.CF_WEB_ANALYTICS_TOKEN;

const grupo = (en, es, pt, items) => ({ label: en, translations: { es, 'pt-PT': pt }, items });

export default defineConfig({
	site: 'https://harness-jump.dev',
	trailingSlash: 'always',
	image: { service: passthroughImageService() },
	integrations: [
		traer(),
		starlight({
			title: 'harness-jump',
			description: 'One portable brain for your coding agents: Claude Code, Codex and agy, whichever you use.',
			defaultLocale: 'root',
			locales: {
				root: { label: 'English', lang: 'en' },
				es: { label: 'Español', lang: 'es' },
				pt: { label: 'Português', lang: 'pt-PT' },
			},
			logo: {
				light: './src/assets/marca/lockup-light.svg',
				dark: './src/assets/marca/lockup-dark.svg',
				alt: 'harness-jump',
				replacesTitle: true,
			},
			favicon: '/favicon.svg',
			social: [{ icon: 'github', label: 'GitHub', href: 'https://github.com/elchamoluso/harness-jump' }],
			customCss: ['./src/styles/marca.css'],
			components: { Hero: './src/components/Hero.astro', Footer: './src/components/Pie.astro' },
			lastUpdated: false,
			head: [
				{ tag: 'link', attrs: { rel: 'icon', href: '/favicon.ico', sizes: '32x32' } },
				{ tag: 'link', attrs: { rel: 'apple-touch-icon', href: '/apple-touch-icon.png' } },
				{ tag: 'meta', attrs: { property: 'og:image', content: 'https://harness-jump.dev/og.png' } },
				{ tag: 'meta', attrs: { name: 'twitter:card', content: 'summary_large_image' } },
				...(analitica
					? [
							{
								tag: 'script',
								attrs: {
									defer: true,
									src: 'https://static.cloudflareinsights.com/beacon.min.js',
									'data-cf-beacon': JSON.stringify({ token: analitica }),
								},
							},
						]
					: []),
			],
			sidebar: [
				grupo('Start here', 'Empieza aquí', 'Começa aqui', [{ slug: 'guide' }, { slug: 'install-with-an-agent' }]),
				grupo('How it works', 'Cómo funciona', 'Como funciona', [
					{ slug: 'architecture' },
					{ slug: 'benchmark-vs-google' },
				]),
				grupo('Modules', 'Módulos', 'Módulos', [
					{ slug: 'modules/gws-cuentas' },
					{ slug: 'modules/graphify-global' },
					{ slug: 'modules/rutas-jump' },
					{ slug: 'modules/rutas-jump/logos' },
					{ slug: 'modules/skillspector' },
					{ slug: 'modules/security-audit' },
				]),
				grupo('Design system', 'Sistema de diseño', 'Sistema de design', [
					{ slug: 'design' },
					{ slug: 'design/brand-guidelines' },
					{ slug: 'design/logo' },
					{ slug: 'design/mascot' },
					{ slug: 'design/typography' },
					{ slug: 'design/color' },
					{ slug: 'design/components' },
					{ slug: 'design/voice' },
				]),
				grupo('Project', 'Proyecto', 'Projeto', [{ slug: 'security' }, { slug: 'privacy' }]),
			],
		}),
		comprobar(),
	],
});
