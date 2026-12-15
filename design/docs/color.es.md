# Color

*[English](color.md) · Español · [Português](color.pt-PT.md)*

Generado por `design/build/explorador.py` a partir de `tokens/harness-jump.json` (v1.0.0): edita el JSON y después
lanza la generación. La suite de pruebas comprueba todos los números de esta página.

Teal (turquesa) con Ink (tinta), e Iris como apoyo. Teal es el color de los quelíceros de Phidi; Ink es su cuerpo;
Iris es donde termina la iridiscencia. Todo lo demás es sobrio: neutros con un matiz de Teal, y Amber (ámbar) y Rose
(rosa) solo para avisos y errores.

## Teal

| Token | Nombre | Hex | OKLCH | Uso |
|---|---|---|---|---|
| `--hj-teal-glint` | Glint | `#2EE6CF` | L 0.83 · C 0.142 · H 182 | Inicio del degradado iridiscente (los quelíceros de Phidi) |
| `--hj-teal-300` | Teal 300 | `#3FE0CD` | L 0.82 · C 0.132 · H 183 | Texto de acento y el prompt en modo oscuro |
| `--hj-teal-400` | Teal 400 | `#35D5C3` | L 0.79 · C 0.129 · H 184 | Hover de acento en modo oscuro |
| `--hj-teal-500` | Teal | `#14C3B1` | L 0.74 · C 0.128 · H 183 | El color de marca: el recuadro del símbolo, botones principales, éxito |
| `--hj-teal-550` | Teal 550 | `#14B3A2` | L 0.69 · C 0.120 · H 183 | Hover de acento en modo claro |
| `--hj-teal-600` | Teal 600 | `#159F90` | L 0.63 · C 0.109 · H 183 | La capa local en diagramas claros |
| `--hj-teal-700` | Teal 700 | `#0B766B` | L 0.51 · C 0.088 · H 183 | Texto de acento en modo claro |
| `--hj-teal-950` | Deep teal | `#0D1F1C` | L 0.22 · C 0.025 · H 182 | Texto e iconos sobre Teal |
| `--hj-teal-soft-light` | Teal wash | `#D4F5EF` | L 0.94 · C 0.035 · H 183 | Chips tintados en modo claro |
| `--hj-teal-soft-dark` | Teal deep wash | `#042D29` | L 0.27 · C 0.044 · H 185 | Chips tintados en modo oscuro |

## Iris

| Token | Nombre | Hex | OKLCH | Uso |
|---|---|---|---|---|
| `--hj-iris-300` | Iris 300 | `#A59CFF` | L 0.74 · C 0.141 · H 287 | Texto informativo y enlaces en modo oscuro |
| `--hj-iris-400` | Iris 400 | `#8F84FF` | L 0.68 · C 0.176 · H 285 | El anillo de foco en modo oscuro |
| `--hj-iris-500` | Iris | `#6D5DFC` | L 0.59 · C 0.227 · H 281 | El color de apoyo: anillo de foco en modo claro, la capa de agente, final del degradado |
| `--hj-iris-600` | Iris 600 | `#5546E0` | L 0.51 · C 0.223 · H 279 | Texto informativo y enlaces en modo claro |
| `--hj-iris-soft-light` | Iris wash | `#E9EBFF` | L 0.94 · C 0.027 · H 281 | Notas informativas en modo claro |
| `--hj-iris-soft-dark` | Iris deep wash | `#23243C` | L 0.27 · C 0.044 · H 281 | Notas informativas en modo oscuro |

## Neutros

| Token | Nombre | Hex | OKLCH | Uso |
|---|---|---|---|---|
| `--hj-neutral-0` | White | `#FFFFFF` | L 1.00 · C 0.000 · H 90 | Superficies en modo claro |
| `--hj-neutral-25` | Mist | `#F3FAF8` | L 0.98 · C 0.008 · H 177 | El fondo claro |
| `--hj-neutral-50` | Snow | `#EEF4F2` | L 0.96 · C 0.007 · H 174 | Texto en modo oscuro; la superficie invertida |
| `--hj-neutral-75` | Frost | `#E8F3F0` | L 0.96 · C 0.012 · H 178 | Zonas hundidas y hovers en modo claro |
| `--hj-neutral-100` | Rime | `#DCEBE7` | L 0.93 · C 0.017 · H 178 | Líneas finas en modo claro |
| `--hj-neutral-300` | Lichen | `#9AA7A4` | L 0.72 · C 0.015 · H 181 | Texto secundario en modo oscuro |
| `--hj-neutral-400` | Pebble | `#879190` | L 0.65 · C 0.012 · H 190 | Bordes de campos en modo claro (3:1) |
| `--hj-neutral-500` | Slate | `#626B6C` | L 0.52 · C 0.011 · H 205 | Bordes de campos en modo oscuro (3:1); el contorno del cuerpo de Phidi |
| `--hj-neutral-600` | Moss | `#56605E` | L 0.48 · C 0.013 · H 182 | Texto secundario en modo claro |
| `--hj-neutral-800` | Shale | `#2A3035` | L 0.31 · C 0.012 · H 243 | Líneas finas y el segmento elevado en modo oscuro; el abdomen de Phidi |
| `--hj-neutral-850` | Basalt | `#23272D` | L 0.27 · C 0.013 · H 258 | Zonas hundidas y hovers en modo oscuro; el cuerpo de Phidi |
| `--hj-neutral-900` | Coal | `#1B1E23` | L 0.23 · C 0.011 · H 261 | Superficies en modo oscuro |
| `--hj-neutral-925` | Ink | `#15161A` | L 0.20 · C 0.008 · H 275 | Texto en modo claro; la cabeza del símbolo |
| `--hj-neutral-950` | Night | `#111316` | L 0.19 · C 0.007 · H 258 | El fondo oscuro |
| `--hj-neutral-990` | Pit | `#0B0C0E` | L 0.15 · C 0.005 · H 264 | El bloque de comando en modo oscuro |

## Amber (avisos)

| Token | Nombre | Hex | OKLCH | Uso |
|---|---|---|---|---|
| `--hj-amber-500` | Amber | `#E19916` | L 0.74 · C 0.151 · H 74 | Avisos: flags de riesgo como --dangerously-skip-permissions; la capa de escudo; texto de aviso en modo oscuro |
| `--hj-amber-600` | Amber 600 | `#BF8111` | L 0.65 · C 0.134 · H 74 | La capa de escudo en diagramas claros |
| `--hj-amber-700` | Amber 700 | `#946206` | L 0.54 · C 0.112 · H 74 | Texto de aviso en modo claro |
| `--hj-amber-950` | Deep amber | `#241A05` | L 0.22 · C 0.038 · H 84 | Texto sobre Amber |
| `--hj-amber-soft-light` | Amber wash | `#FFEFDC` | L 0.96 · C 0.031 · H 72 | Notas de aviso en modo claro |
| `--hj-amber-soft-dark` | Amber deep wash | `#33230A` | L 0.27 · C 0.045 · H 76 | Notas de aviso en modo oscuro |

## Rose (errores)

| Token | Nombre | Hex | OKLCH | Uso |
|---|---|---|---|---|
| `--hj-rose-400` | Rose 400 | `#F47B88` | L 0.72 · C 0.148 · H 15 | Texto de error en modo oscuro |
| `--hj-rose-500` | Rose | `#EF5B6B` | L 0.67 · C 0.182 · H 17 | Errores y acciones destructivas |
| `--hj-rose-700` | Rose 700 | `#C7344B` | L 0.56 · C 0.183 · H 17 | Texto de error en modo claro |
| `--hj-rose-950` | Deep rose | `#2A0A0F` | L 0.20 · C 0.053 · H 14 | Texto sobre Rose |
| `--hj-rose-soft-light` | Rose wash | `#FFEDED` | L 0.96 · C 0.020 · H 17 | Notas de error en modo claro |
| `--hj-rose-soft-dark` | Rose deep wash | `#3A1D1E` | L 0.27 · C 0.046 · H 18 | Notas de error en modo oscuro |

## Sky (la capa en la nube)

| Token | Nombre | Hex | OKLCH | Uso |
|---|---|---|---|---|
| `--hj-sky-200` | Sky | `#A6DCFF` | L 0.87 · C 0.074 · H 237 | La capa en la nube en diagramas oscuros |
| `--hj-sky-700` | Steel | `#467A89` | L 0.55 · C 0.060 · H 218 | La capa en la nube en diagramas claros |

## Roles

Úsalos en los componentes, nunca los colores en bruto de arriba. El modo claro sigue al sistema; pon
`data-theme="light"` o `"dark"` en cualquier elemento para fijarlo.

| Token | Uso | Claro | Oscuro |
|---|---|---|---|
| `--hj-bg` | El fondo de la página o del panel, debajo de todo lo demás. | `neutral.25` · `#F3FAF8` | `neutral.950` · `#111316` |
| `--hj-surface` | Tarjetas, campos de entrada y botones secundarios, sobre bg. | `neutral.0` · `#FFFFFF` | `neutral.900` · `#1B1E23` |
| `--hj-surface-2` | Rellenos de hover, notas neutras, botones deshabilitados y el carril del control segmentado. | `neutral.75` · `#E8F3F0` | `neutral.850` · `#23272D` |
| `--hj-raised` | El segmento seleccionado, elevado sobre su carril surface-2: más claro que el carril en ambos temas. | `neutral.0` · `#FFFFFF` | `neutral.800` · `#2A3035` |
| `--hj-line` | Líneas finas y bordes de tarjeta: decorativos, por debajo de 3:1. | `neutral.100` · `#DCEBE7` | `neutral.800` · `#2A3035` |
| `--hj-line-strong` | Bordes de campos, botones secundarios y otros controles: 3:1 o más sobre surface. | `neutral.400` · `#879190` | `neutral.500` · `#626B6C` |
| `--hj-ink` | Texto de cuerpo, títulos e iconos. | `neutral.925` · `#15161A` | `neutral.50` · `#EEF4F2` |
| `--hj-muted` | Texto secundario: pistas, pies, marcadores de posición, el flag de un interruptor. | `neutral.600` · `#56605E` | `neutral.300` · `#9AA7A4` |
| `--hj-inverse` | El toast: la única superficie invertida. | `neutral.925` · `#15161A` | `neutral.50` · `#EEF4F2` |
| `--hj-on-inverse` | Texto sobre inverse. | `neutral.50` · `#EEF4F2` | `neutral.925` · `#15161A` |
| `--hj-accent` | Rellenos Teal: el botón principal (uno por vista), un interruptor activado, el punto de ok; el guion en el nombre de la marca. | `teal.500` · `#14C3B1` | `teal.500` · `#14C3B1` |
| `--hj-accent-hover` | El botón principal en hover. | `teal.550` · `#14B3A2` | `teal.400` · `#35D5C3` |
| `--hj-on-accent` | Texto e iconos sobre accent. | `teal.950` · `#0D1F1C` | `teal.950` · `#0D1F1C` |
| `--hj-accent-text` | Texto Teal: alias y el icono de carpeta. | `teal.700` · `#0B766B` | `teal.300` · `#3FE0CD` |
| `--hj-accent-soft` | Rellenos Teal suaves: chips de alias, el agente seleccionado, la selección de texto. | `teal.soft-light` · `#D4F5EF` | `teal.soft-dark` · `#042D29` |
| `--hj-iris` | Rellenos Iris: el punto de ocupado y la capa de agente en diagramas. | `iris.500` · `#6D5DFC` | `iris.500` · `#6D5DFC` |
| `--hj-iris-text` | Enlaces y notas informativas. | `iris.600` · `#5546E0` | `iris.300` · `#A59CFF` |
| `--hj-iris-soft` | El fondo de la nota informativa. | `iris.soft-light` · `#E9EBFF` | `iris.soft-dark` · `#23243C` |
| `--hj-focus` | El anillo de foco, de 2 px con una separación de 2 px, en todos los controles. | `iris.500` · `#6D5DFC` | `iris.400` · `#8F84FF` |
| `--hj-warn` | Rellenos Amber: un interruptor de riesgo activado, el punto de bloqueado. | `amber.500` · `#E19916` | `amber.500` · `#E19916` |
| `--hj-on-warn` | Texto sobre warn. | `amber.950` · `#241A05` | `amber.950` · `#241A05` |
| `--hj-warn-text` | Texto de aviso y el flag del interruptor de riesgo cuando está activado. | `amber.700` · `#946206` | `amber.500` · `#E19916` |
| `--hj-warn-soft` | El fondo de la nota de aviso. | `amber.soft-light` · `#FFEFDC` | `amber.soft-dark` · `#33230A` |
| `--hj-danger` | Rellenos Rose: el punto de error y los botones destructivos. | `rose.500` · `#EF5B6B` | `rose.500` · `#EF5B6B` |
| `--hj-on-danger` | Texto sobre danger. | `rose.950` · `#2A0A0F` | `rose.950` · `#2A0A0F` |
| `--hj-danger-text` | Texto de error. | `rose.700` · `#C7344B` | `rose.400` · `#F47B88` |
| `--hj-danger-soft` | El fondo de la nota de error. | `rose.soft-light` · `#FFEDED` | `rose.soft-dark` · `#3A1D1E` |
| `--hj-code-bg` | Bloques de comando: oscuros en ambos temas, como una terminal. | `neutral.925` · `#15161A` | `neutral.990` · `#0B0C0E` |
| `--hj-code-ink` | Texto de comando. | `neutral.50` · `#EEF4F2` | `neutral.50` · `#EEF4F2` |
| `--hj-code-muted` | Flags y comentarios en comandos. | `neutral.300` · `#9AA7A4` | `neutral.300` · `#9AA7A4` |
| `--hj-code-prompt` | El prompt $. | `teal.300` · `#3FE0CD` | `teal.300` · `#3FE0CD` |
| `--hj-code-warn` | Flags de riesgo en comandos, como --dangerously-skip-permissions. | `amber.500` · `#E19916` | `amber.500` · `#E19916` |
| `--hj-logo-plate` | La base blanca detrás del logo de un agente (el botón de lanzamiento, el selector de agente), en ambos temas, para que cada logo conserve sus colores. | `neutral.0` · `#FFFFFF` | `neutral.0` · `#FFFFFF` |

## Contraste

Relaciones WCAG 2.2 de todos los pares que usan los componentes.

| Texto | Sobre | Necesita | Claro | Oscuro |
|---|---|---|---|---|
| `ink` | `bg` | 7:1 | 17.08 | 16.71 |
| `ink` | `surface` | 7:1 | 18.08 | 15.01 |
| `ink` | `surface-2` | 7:1 | 15.94 | 13.47 |
| `ink` | `raised` | 7:1 | 18.08 | 11.99 |
| `muted` | `bg` | 4.5:1 | 6.14 | 7.48 |
| `muted` | `surface` | 4.5:1 | 6.50 | 6.71 |
| `muted` | `surface-2` | 4.5:1 | 5.73 | 6.03 |
| `accent-text` | `bg` | 4.5:1 | 5.20 | 11.30 |
| `accent-text` | `surface` | 4.5:1 | 5.50 | 10.15 |
| `accent-text` | `surface-2` | 4.5:1 | 4.85 | 9.11 |
| `accent-text` | `accent-soft` | 4.5:1 | 4.74 | 9.03 |
| `iris-text` | `bg` | 4.5:1 | 5.94 | 7.80 |
| `iris-text` | `surface` | 4.5:1 | 6.29 | 7.00 |
| `iris-text` | `surface-2` | 4.5:1 | 5.54 | 6.29 |
| `iris-text` | `iris-soft` | 4.5:1 | 5.33 | 6.33 |
| `warn-text` | `bg` | 4.5:1 | 4.95 | 7.77 |
| `warn-text` | `surface` | 4.5:1 | 5.24 | 6.98 |
| `warn-text` | `warn-soft` | 4.5:1 | 4.65 | 6.33 |
| `danger-text` | `bg` | 4.5:1 | 4.93 | 7.12 |
| `danger-text` | `surface` | 4.5:1 | 5.22 | 6.39 |
| `danger-text` | `danger-soft` | 4.5:1 | 4.62 | 5.85 |
| `on-accent` | `accent` | 4.5:1 | 7.70 | 7.70 |
| `on-accent` | `accent-hover` | 4.5:1 | 6.50 | 9.32 |
| `on-warn` | `warn` | 4.5:1 | 7.16 | 7.16 |
| `on-danger` | `danger` | 4.5:1 | 5.55 | 5.55 |
| `on-inverse` | `inverse` | 7:1 | 16.23 | 16.23 |
| `code-ink` | `code-bg` | 7:1 | 16.23 | 17.57 |
| `code-prompt` | `code-bg` | 4.5:1 | 10.98 | 11.89 |
| `code-muted` | `code-bg` | 4.5:1 | 7.26 | 7.86 |
| `code-warn` | `code-bg` | 4.5:1 | 7.55 | 8.17 |
| `focus` | `bg` | 3:1 | 4.29 | 6.12 |
| `focus` | `surface` | 3:1 | 4.54 | 5.50 |
| `focus` | `surface-2` | 3:1 | 4.00 | 4.94 |
| `line-strong` | `surface` | 3:1 | 3.24 | 3.06 |

## Junto a otros logos

El selector de agente muestra los logos de Claude Code, Codex y agy, y la extensión vive dentro de Google Drive.
Nuestros colores mantienen una distancia CIEDE2000 de 10 o más respecto a los suyos (por debajo de 5 se perciben
como el mismo color).

| Nuestro | Más cercano | Distancia |
|---|---|---|
| Teal `#14C3B1` | Verde de OpenAI `#10A37F` | 11.4 |
| Iris `#6D5DFC` | Azul de Google `#4285F4` | 15.6 |
| Amber `#E19916` | Amarillo de Google `#FBBC04` | 10.3 |
| Rose `#EF5B6B` | Rojo de Google `#EA4335` | 11.8 |
| Sky `#A6DCFF` | Azul de Gemini y agy `#3186FF` | 23.7 |

## Las cuatro capas

Las cuatro capas de la arquitectura, para diagramas. Cada conjunto se mantiene diferenciado (CIEDE2000 de 10 o más) en visión normal y en deuteranopía, protanopía y tritanopía (Machado 2009, severidad 1).

| Capa | Claro | Oscuro |
|---|---|---|
| nube | `#467A89` | `#A6DCFF` |
| local | `#159F90` | `#14C3B1` |
| escudo | `#BF8111` | `#E19916` |
| agente | `#6D5DFC` | `#6D5DFC` |

- **Claro**, distancia mínima: normal 19.0 · deutan 12.6 · protan 16.7 · tritan 12.3.
- **Oscuro**, distancia mínima: normal 24.6 · deutan 15.3 · protan 20.2 · tritan 11.5.

## Terminal (ANSI)

Una paleta de terminal para fondos oscuros (neutral.950). Los colores normales alcanzan 5.5:1 y los brillantes 9:1 sobre ese fondo; black y bright black son para texto atenuado.

| Ranura | Normal | Brillante |
|---|---|---|
| black | `#2A3035` | `#6B7674` |
| red | `#E75F66` | `#FF9898` |
| green | `#30A054` | `#70C784` |
| yellow | `#B18509` | `#D8AF54` |
| blue | `#528ED9` | `#84B8FA` |
| magenta | `#987BE1` | `#BDA8FE` |
| cyan | `#019D91` | `#58C6B9` |
| white | `#C9D3D0` | `#F7FBFA` |

Fondo `#111316`, primer plano `#EEF4F2`, cursor `#3FE0CD`, selección `#1E3F3B`.
