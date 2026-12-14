# harness-jump · design system

*English · [Español](README.es.md) · [Português](README.pt-PT.md)*

The brand and the interface kit of **harness-jump**: the logo, Phidi the mascot, the design tokens, the fonts and the
components that the 7777 panel (rutas-jump) and the Chrome extension share.

Open [`index.html`](index.html) in a browser to see all of it, live, in light and dark.

<p>
  <img src="assets/logo/lockup-light.svg#gh-light-mode-only" alt="harness-jump" height="56">
  <img src="assets/logo/lockup-dark.svg#gh-dark-mode-only" alt="harness-jump" height="56">
</p>

## At a glance

| | |
|---|---|
| Version | 1.0.0 (see [`CHANGELOG.md`](CHANGELOG.md)) |
| Symbol | Phidi's face, a jumping spider, on a teal tile |
| Story | Before a jumping spider leaps, it anchors a silk safety line. A jump with a harness: what the kit does for your agents. |
| Brand colour | Teal `#14C3B1`, with ink `#15161A` and iris `#6D5DFC` |
| Type | Lexend (interface and wordmark) and Martian Mono (commands), both SIL OFL 1.1 |
| Themes | Light and dark, from the same tokens; every text pair measured (AA or better) |

## What is here

| Path | What |
|---|---|
| `tokens/harness-jump.json` | The source of truth: colour, type, space, radius, shadow, motion, the layer and ANSI palettes, and the contrast rules |
| `tokens/primitives/`, `tokens/semantic/` | The CSS layers, generated from the JSON (`--hj-*` custom properties) |
| `tokens/components/` | `base.css` and `components.css`, hand-written, using only the semantic tokens |
| `tokens/index.css` | One entry point with `@import`s, in cascade order |
| `tokens/harness-jump.css` | Every layer in one file, for the extension and shadow roots |
| `tokens/tokens.js` | The same tokens as an ES module, for the React panel |
| `assets/fonts/` | Lexend and Martian Mono as variable woff2, `fonts.css` and their licences |
| `assets/logo/` | Symbol (full, small for 16 px, one colour), wordmark and lockups for light and dark backgrounds |
| `assets/favicon/` | `favicon.svg`, `favicon.ico` (16, 32, 48), PNGs and `apple-touch-icon.png` |
| `assets/icons/extension/`, `assets/icons/app/` | Chrome extension icons (16, 32, 48, 128) and app icons (180, 192, 512, 1024) |
| `assets/icons/ui/` | Twelve interface icons, 24 × 24, stroked in `currentColor` |
| `assets/mascot/` | Phidi in six poses, SVG and 512 px PNG |
| `assets/banners/` | The README banners (light and dark) and GitHub's social preview |
| `docs/` | The guidelines: [brand](docs/brand-guidelines.md), [logo](docs/logo.md), [Phidi](docs/mascot.md), [colour](docs/color.md), [type](docs/typography.md), [components](docs/components.md), [voice](docs/voice.md) |
| `build/` | The scripts that make everything above |
| `SKILL.md` | The short version, for coding agents |

## Use it

In a page, link the fonts and the tokens, and wrap your view in `.hj-app`:

```html
<link rel="stylesheet" href="design/assets/fonts/fonts.css">
<link rel="stylesheet" href="design/tokens/index.css">

<body class="hj-app">
  <button class="hj-btn hj-btn--primary">Copy command</button>
</body>
```

Components only read semantic tokens (`--hj-bg`, `--hj-ink`, `--hj-accent`…), so they follow the system's light or
dark mode. To pin a theme, set `data-theme="light"` or `data-theme="dark"` on any element. In React:

```js
import { tokens } from '../../design/tokens/tokens.js';
tokens.color.dark.accent; // "#14C3B1"
```

## Build

Everything under `tokens/` and `assets/` comes from code. Edit the JSON or a script, never a generated file.

```sh
python3 design/build/tokens.py        # CSS, tokens.js and fonts.css from the JSON
python3 design/build/marca.py         # every SVG: logo, favicon, banners, Phidi, UI icons
python3 design/build/raster.py        # PNG and favicon.ico from those SVGs (needs Chrome or Chromium)
python3 design/build/explorador.py    # index.html, docs/components.md and docs/color.md
```

The four use the standard library only. One more script, `contornos.py`, turns the brand's fixed texts into outlines
so no SVG depends on an installed font. It needs `pip install fonttools brotli uharfbuzz`, and you only run it when
one of those texts or a font changes.

`tokens.py`, `marca.py` and `explorador.py` take `--check`: they exit with an error if a generated file is out of
date. `tokens.py --check` also fails if a text colour drops under its contrast minimum, or if two layer colours get
too close for someone with a colour-vision deficiency. The test suite (`tests/test_design.py`) runs these checks.

## Using the brand

- **Code, tokens, CSS and scripts** are MIT, like the rest of the repository.
- **The fonts** are under the SIL Open Font License 1.1: see `assets/fonts/OFL-*.txt`. Lexend has a Reserved Font
  Name, so it ships whole, as published, and is never subset here.
- **The agents' logos** in the panel come from [Lobe Icons](https://github.com/lobehub/lobe-icons) (MIT). They are
  trademarks of Anthropic, OpenAI and Google, used only to name each CLI.
- **The name, the logo and Phidi** identify this project. Use them freely to talk about harness-jump: in articles,
  talks, tutorials or a fork that says it is a fork. Please don't use them as the name or logo of another project or
  product, change the logo, or suggest that the project endorses something it doesn't. The MIT licence covers the
  code; it doesn't hand over the name.
