// harness-jump.dev on Cloudflare: a Worker with static files only, no code. The files are the Astro build in dist/,
// deployed with `npx cf deploy ./dist`, which takes the name and the settings from here.
// The account comes from CLOUDFLARE_ACCOUNT_ID when deploying (in CI, a variable of the production environment).
import { defineConfig } from 'cf/config';

export default defineConfig({
	worker: {
		name: 'harness-jump-web',
		compatibilityDate: '2026-12-14',
		assets: {
			htmlHandling: 'auto-trailing-slash',
			notFoundHandling: '404-page',
		},
		domains: ['harness-jump.dev'],
		// Only the domain: no workers.dev address and no preview URLs.
		workersDev: false,
		previewUrls: false,
	},
});
