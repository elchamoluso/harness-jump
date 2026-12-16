# harness-jump: notes for coding agents

harness-jump gives Claude Code, Codex and agy one set of rules, memory and guardrails from a brain folder, `Cerebro/`.
This file is for agents working **on this repository**. What the kit does is in `README.md`; how it is built, in
`docs/architecture.md`.

## Where things are

| Path | What |
|---|---|
| `bin/agentes`, `lib/agentes/` | The `agentes` CLI: Python standard library only, Python 3.9 or later |
| `bootstrap.sh`, `install.sh` | The one-command installer, and the installer of the `agentes` link |
| `modules/` | The optional modules, each with its own installer and README |
| `templates/brain/` | The brain template (`--brain-template`) |
| `plantillas/` | The blocks the kit writes into each agent's rules |
| `config/` | Example configuration (`maquina.example.conf`) |
| `design/` | The design system: tokens, assets, docs and their generator (`design/build/`) |
| `docs/` | The architecture, the benchmark and the install interview (`install-with-an-agent`) |
| `site/` | The website, harness-jump.dev: Astro + Starlight, built from the docs above (see [The website](#the-website)) |
| `tests/` | The suite: `bash tests/ejecutar.sh` |
| `third_party/` | Vendored code with its licences: leave it as it is |

## Rules

- Run `bash tests/ejecutar.sh` before a commit: it must end in `OK`. Each fix comes with a test that fails without it.
- The kit stays on the Python standard library, and its shell scripts on bash 3.2, the `/bin/bash` of macOS: write
  `${VAR}`, with braces, when a non-ASCII character follows (`test_repo.Bash32` checks it). `modules/gws-cuentas` and
  `modules/graphify-global` need bash 4, and run only on Linux and ChromeOS.
- Generated files change through their generator: `design/build/explorador.py` writes `design/index.html`,
  `design/docs/components*.md` and `design/docs/color*.md`, and `--check` says whether they are up to date.
- Nothing personal goes into this repository: no real names, e-mail addresses, machine names, Drive paths or client
  names. Examples use `example.com`, `example.invalid` and made-up projects.
- Commits are written in English. The program's messages are in Spanish for now.

## Three languages

Every document a person reads has three versions: English, the base, in `name.md`; Spanish, in `name.es.md`; and
Portuguese from Portugal, in `name.pt-PT.md` (likewise for the pages in `docs/*.html`). `tests/test_idiomas.py` checks
them; `python3 -I tests/test_idiomas.py --familia <name.md>` checks one document and its siblings.

- Change the three together. A new document needs its two siblings, or the test fails.
- The language line goes right under the title. In English, `*English · [Español](name.es.md) · [Português](name.pt-PT.md)*`;
  in the other two, the same line, with their own language unlinked and English linked.
- Links go to pages in the same language: a Spanish page links to `docs/architecture.es.md`, and to
  `https://harness-jump.dev/es/…` on the website (English at `/`, Portuguese at `/pt/`). The same goes for an image with
  a version per language, named like the documents (`docs/screenshots/extension-light.es.webp`); one without versions
  serves all three. Every link into the repo must go to something that exists.
- Keep the structure: the same headings at the same levels, and the same tables, lists and code blocks. A translated
  heading gets a new anchor: update the links to it.
- Translate the prose, the headings, the text in tables, the `alt` text of images and the comments in code blocks.
  Never translate code, inline code, commands, options, `maquina.conf` directives, paths, file names, link targets, or
  the program's output, which stays in Spanish.
- These names stay as they are: harness-jump, `agentes`, Claude Code, Codex, agy, Antigravity, `Cerebro/`, rutas-jump,
  skillspector, security-audit, gws-cuentas, graphify-global, Phidi, Google Drive, `AGENTS.md`.
- Spanish from Spain, speaking to the reader as `tú`: `ordenador`, not `computadora`.
- Portuguese from Portugal, speaking to the reader as `tu`: `estar a` + infinitive, never the gerund; `contacto`,
  `equipa`, `aplicação`, `gerir`, `ecrã`, `telemóvel`. The test rejects Brazilian forms such as `arquivo`, `usuário`,
  `tela`, `você` and `registrar`.

## The website

`site/` builds harness-jump.dev with Astro and Starlight. The repo's documents are its only source: the build copies
them into the site, so a page changes in its document, never in `site/`. Node is for the website only; the kit stays on
the Python standard library, and `site/` never goes into the Python package (`tests/paquete.sh` checks it).

- Build it with `cd site && npm ci && npm run build`; `npm run dev` serves it on `localhost:4321`. The build fails on a
  broken internal link or anchor.
- Which documents become pages, and at which address, is the `DOCS` list in `site/integraciones/docs.mjs`. A new
  document for people goes there too, in its three languages.
- Generated, never edited and never committed: `site/public/`, `site/src/content/docs/`, `site/src/assets/marca/` and
  `site/dist/`. The rest of `site/` is source.
- The landing page's texts are in `site/src/i18n/portada.json`, in the three languages; `tests/test_idiomas.py` checks
  them like a document.
- The Mermaid diagrams of the docs are drawn at build time, as inline SVG in light and in dark, with a headless Chrome
  or Chromium (`site/integraciones/diagramas.mjs`; `CHROME_PATH` if it is not where it usually is). Each one links to
  itself alone, full size, in `/diagramas/`. Without a browser the build fails.
- The security headers are in `site/estatico/_headers`. The build adds the hash of each inline script to the CSP, so an
  inline script needs no change there, but an inline event handler (`onclick=…`) fails the build.
- Google Analytics 4 and Microsoft Clarity load only with the visitor's consent, from the site's own notice
  (`site/src/components/Aviso.astro`, texts in `site/src/i18n/aviso.json`). Their ids, `GA4_ID` and `CLARITY_ID`, are
  variables of the `production` environment; without them the build leaves out the notice, the scripts and their CSP
  sources (`site/integraciones/analitica.mjs`). Anything new that sets cookies or sends data out waits for the notice
  and goes into the privacy page (`site/paginas/privacy*.md`) in the same change.
- It deploys only from `main`, through `.github/workflows/web.yml` and its `production` environment. Pull requests
  build it in the `web` job of `ci.yml`, with no secrets.
- After each deploy, `site/indexnow.mjs` tells IndexNow (Bing and others) about every page in the sitemap. Its key is
  public by design and is served from `site/estatico/<key>.txt`: keep that file, or IndexNow refuses the pings.

Not translated: the `CHANGELOG.md` files (history); the instructions for agents (`AGENTS.md`, `CLAUDE.md`,
`SKILL.md`); `templates/`, `plantillas/`, `third_party/` and `tests/`; and the store listing in
`modules/rutas-jump/tienda/`, which has its languages inside.

| English | Español | Português |
|---|---|---|
| brain | cerebro | cérebro |
| file | archivo | ficheiro |
| folder | carpeta | pasta |
| screen | pantalla | ecrã |
| user | usuario | utilizador |
| shared drive | unidad compartida | unidade partilhada |
| My Drive | Mi unidad | O meu disco |
| machine card | ficha de la máquina | ficha da máquina |
| timer | temporizador | temporizador |
| guardian | guardián | guardião |
| firewall | cortafuegos | firewall |
| wrapper | envoltorio | invólucro |
| default | por defecto | por omissão |
| to save | guardar | guardar |
| to download | descargar | descarregar |
| to register | registrar | registar |
| handoff, hook, skill, MCP server | handoff, hook, skill, servidor MCP | handoff, hook, skill, servidor MCP |
