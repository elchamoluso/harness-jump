# harness-jump · sistema de diseño

*[English](README.md) · Español · [Português](README.pt-PT.md)*

La marca y el kit de interfaz de **harness-jump**: el logo, Phidi la mascota, los tokens de diseño, las fuentes y los
componentes que comparten el panel 7777 (rutas-jump) y la extensión de Chrome.

Abre [`index.html`](index.html) en un navegador para verlo todo, en vivo, en claro y en oscuro.

<p>
  <img src="assets/logo/lockup-light.svg#gh-light-mode-only" alt="harness-jump" height="56">
  <img src="assets/logo/lockup-dark.svg#gh-dark-mode-only" alt="harness-jump" height="56">
</p>

## De un vistazo

| | |
|---|---|
| Versión | 1.0.0 (mira [`CHANGELOG.md`](CHANGELOG.md)) |
| Símbolo | La cara de Phidi, una araña saltadora, sobre un recuadro Teal (turquesa) |
| Historia | Antes de saltar, una araña saltadora ancla un hilo de seguridad de seda. Un salto con arnés: lo que el kit hace por tus agentes. |
| Color de marca | Teal `#14C3B1`, con Ink `#15161A` (tinta) e Iris `#6D5DFC` |
| Tipografía | Lexend (interfaz y marca tipográfica) y Martian Mono (comandos), ambas bajo SIL OFL 1.1 |
| Temas | Claro y oscuro, a partir de los mismos tokens; todos los pares de texto medidos (AA o superior) |

## Qué hay aquí

| Ruta | Qué es |
|---|---|
| `tokens/harness-jump.json` | La fuente de verdad: color, tipografía, espaciado, radios, sombras, movimiento, las paletas de capas y ANSI, y las reglas de contraste |
| `tokens/primitives/`, `tokens/semantic/` | Las capas CSS, generadas desde el JSON (propiedades personalizadas `--hj-*`) |
| `tokens/components/` | `base.css` y `components.css`, escritos a mano usando solo los tokens semánticos |
| `tokens/index.css` | Un único punto de entrada con `@import`, en orden de cascada |
| `tokens/harness-jump.css` | Todas las capas en un solo archivo, para la extensión y los shadow roots |
| `tokens/tokens.js` | Los mismos tokens como módulo ES, para el panel de React |
| `assets/fonts/` | Lexend y Martian Mono en woff2 variable, `fonts.css` y sus licencias |
| `assets/logo/` | Símbolo (completo, pequeño para 16 px, a un color), marca tipográfica y composiciones para fondos claros y oscuros |
| `assets/favicon/` | `favicon.svg`, `favicon.ico` (16, 32, 48), PNG y `apple-touch-icon.png` |
| `assets/icons/extension/`, `assets/icons/app/` | Iconos de la extensión de Chrome (16, 32, 48, 128) e iconos de aplicación (180, 192, 512, 1024) |
| `assets/icons/ui/` | Doce iconos de interfaz, de 24 × 24, con trazo en `currentColor` |
| `assets/mascot/` | Phidi en seis poses, en SVG y en PNG de 512 px |
| `assets/banners/` | Los banners del README (claro y oscuro) y la vista previa social de GitHub |
| `docs/` | Las guías: [marca](docs/brand-guidelines.es.md), [logo](docs/logo.es.md), [Phidi](docs/mascot.es.md), [color](docs/color.es.md), [tipografía](docs/typography.es.md), [componentes](docs/components.es.md), [voz](docs/voice.es.md) |
| `build/` | Los scripts que generan todo lo anterior |
| `SKILL.md` | La versión corta, para agentes de código |

## Úsalo

En una página, enlaza las fuentes y los tokens, y envuelve tu vista en `.hj-app`:

```html
<link rel="stylesheet" href="design/assets/fonts/fonts.css">
<link rel="stylesheet" href="design/tokens/index.css">

<body class="hj-app">
  <button class="hj-btn hj-btn--primary">Copy command</button>
</body>
```

Los componentes solo leen tokens semánticos (`--hj-bg`, `--hj-ink`, `--hj-accent`…), así que siguen el modo claro u
oscuro del sistema. Para fijar un tema, pon `data-theme="light"` o `data-theme="dark"` en cualquier elemento. En React:

```js
import { tokens } from '../../design/tokens/tokens.js';
tokens.color.dark.accent; // "#14C3B1"
```

## Generación

Todo lo que hay bajo `tokens/` y `assets/` sale de código. Edita el JSON o un script, nunca un archivo generado.

```sh
python3 design/build/tokens.py        # CSS, tokens.js y fonts.css desde el JSON
python3 design/build/marca.py         # todos los SVG: logo, favicon, banners, Phidi, iconos de interfaz
python3 design/build/raster.py        # PNG y favicon.ico desde esos SVG (necesita Chrome o Chromium)
python3 design/build/explorador.py    # index.html, docs/components.md y docs/color.md
```

Los cuatro usan solo la biblioteca estándar. Un script más, `contornos.py`, convierte los textos fijos de la marca en
contornos para que ningún SVG dependa de una fuente instalada. Necesita `pip install fonttools brotli uharfbuzz`, y
solo lo ejecutas cuando cambia uno de esos textos o una fuente.

`tokens.py`, `marca.py` y `explorador.py` aceptan `--check`: salen con error si algún archivo generado está
desactualizado. `tokens.py --check` también falla si un color de texto baja de su contraste mínimo o si dos colores de
capa quedan demasiado cerca para alguien con deficiencia en la visión del color. La suite de pruebas
(`tests/test_design.py`) ejecuta estas comprobaciones.

## Uso de la marca

- **Código, tokens, CSS y scripts** están bajo licencia MIT, igual que el resto del repositorio.
- **Las fuentes** están bajo la SIL Open Font License 1.1: mira `assets/fonts/OFL-*.txt`. Lexend tiene un nombre de
  fuente reservado (*Reserved Font Name*), así que se incluye entera, tal cual se publica, y aquí nunca se recorta.
- **Los logos de los agentes** del panel proceden de [Lobe Icons](https://github.com/lobehub/lobe-icons) (MIT). Son
  marcas registradas de Anthropic, OpenAI y Google, usadas solo para nombrar cada CLI.
- **El nombre, el logo y Phidi** identifican este proyecto. Úsalos libremente para hablar de harness-jump: en artículos,
  charlas, tutoriales o en un fork que diga que es un fork. Por favor, no los uses como nombre o logo de otro proyecto
  o producto, no modifiques el logo ni sugieras que el proyecto respalda algo que no respalda. La licencia MIT cubre el
  código; no cede el nombre.
