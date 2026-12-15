// IndexNow: after a deploy, tells Bing and the other IndexNow search engines (Google does not use it) about the site's
// pages. The site is small and deploys only when the docs change, so it sends every page in the sitemap.
// Usage, from site/ after `npm run build`:
//   node indexnow.mjs             checks the build and lists the URLs, without sending anything (the CI does this)
//   INDEXNOW=1 node indexnow.mjs  sends them, in one request (web.yml does this after the deploy)
// The key is public by design: IndexNow checks it at https://harness-jump.dev/<key>.txt, which comes from
// estatico/<key>.txt. Without that file, IndexNow refuses the requests.
import { readdirSync, readFileSync } from 'node:fs';

const KEY = '126628f6c8007c6ffc58cd342f7763e1';
const HOST = 'harness-jump.dev';
const SITE = `https://${HOST}`;

const fail = (message) => {
	console.error(`IndexNow: ${message}`);
	process.exit(1);
};

let served = '';
try {
	served = readFileSync(`dist/${KEY}.txt`, 'utf8').trim();
} catch {
	fail(`dist/${KEY}.txt is missing: build the site first, and keep estatico/${KEY}.txt`);
}
if (served !== KEY) fail(`dist/${KEY}.txt does not hold the key`);

const sitemaps = readdirSync('dist').filter((f) => /^sitemap-\d+\.xml$/.test(f));
const urls = [
	...new Set(
		sitemaps.flatMap((f) => [...readFileSync(`dist/${f}`, 'utf8').matchAll(/<loc>([^<]+)<\/loc>/g)].map((m) => m[1])),
	),
].filter((u) => u.startsWith(`${SITE}/`));
if (!urls.length) fail('no URLs of the site in dist/sitemap-*.xml');

console.log(`IndexNow: ${urls.length} URLs, from ${sitemaps.join(', ')}`);
for (const u of urls) console.log(`  ${u}`);

if (process.env.INDEXNOW === '1') {
	let r;
	try {
		r = await fetch('https://api.indexnow.org/indexnow', {
			method: 'POST',
			headers: { 'Content-Type': 'application/json; charset=utf-8' },
			body: JSON.stringify({ host: HOST, key: KEY, keyLocation: `${SITE}/${KEY}.txt`, urlList: urls }),
		});
	} catch (e) {
		fail(`could not send (${e.message})`);
	}
	// 200 or 202: received. 403: the key file does not match. 422: a URL is not of the host. 429: too many requests.
	console.log(`IndexNow answered ${r.status}`);
	if (r.status >= 400) process.exit(1);
}
