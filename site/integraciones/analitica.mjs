// Google Analytics 4 and Microsoft Clarity, only with the visitor's consent (src/components/Aviso.astro). Their ids come
// from the build's environment, like Cloudflare Web Analytics' token: GA4_ID and CLARITY_ID, set as variables of the
// production environment. Without them (local builds, forks, or until they are set) the pages carry no notice, no
// script of theirs and no opening in the CSP.
const id = (nombre, forma) => {
	const valor = (process.env[nombre] || '').trim();
	if (valor && !forma.test(valor)) throw new Error(`harness-jump: ${nombre} no tiene la forma de un id (${valor})`);
	return valor;
};

export const GA4 = id('GA4_ID', /^G-[A-Z0-9]{6,16}$/);
export const CLARITY = id('CLARITY_ID', /^[a-z0-9]{6,16}$/);

// What the CSP opens for each one, from Google's and Microsoft's own pages:
// https://developers.google.com/tag-platform/security/guides/csp («Google Analytics without any Ads features»)
// https://learn.microsoft.com/en-us/clarity/setup-and-installation/clarity-csp (it puts Clarity's hosts in default-src;
// here they go only to the three directives its tag uses, so the rest of the policy stays closed)
export function fuentesCSP() {
	const fuentes = { 'script-src': [], 'img-src': [], 'connect-src': [] };
	if (GA4) {
		fuentes['script-src'].push('https://www.googletagmanager.com');
		fuentes['img-src'].push('https://www.googletagmanager.com', 'https://*.google-analytics.com');
		fuentes['connect-src'].push('https://www.googletagmanager.com', 'https://*.google-analytics.com', 'https://*.google.com');
	}
	if (CLARITY) {
		fuentes['script-src'].push('https://*.clarity.ms');
		fuentes['img-src'].push('https://*.clarity.ms', 'https://c.bing.com');
		fuentes['connect-src'].push('https://*.clarity.ms', 'https://c.bing.com');
	}
	return fuentes;
}
