# Logo

*[English](logo.md) · Español · [Português](logo.pt-PT.md)*

El logo es **la cara de Phidi sobre un recuadro Teal (turquesa)** (el símbolo) y el nombre **harness-jump** en Lexend
Bold, con el guion en Teal (la marca tipográfica). Juntos forman la composición (*lockup*). El guion lleva el Teal del
recuadro, `#14C3B1`, tanto en fondos claros como en oscuros.

## Archivos

| Archivo | Uso |
|---|---|
| `assets/logo/lockup-light.svg` | El de por defecto: sobre fondos claros |
| `assets/logo/lockup-dark.svg` | Sobre fondos oscuros |
| `assets/logo/symbol.svg` | El símbolo solo, a partir de 24 px: avatares, iconos de aplicación, la cabecera del panel |
| `assets/logo/symbol-small.svg` | El símbolo por debajo de 24 px: favicons, la barra de herramientas del navegador. Dibujado píxel a píxel para 16 px |
| `assets/logo/wordmark-light.svg`, `wordmark-dark.svg` | El nombre solo, cuando el símbolo ya está en pantalla |
| `assets/logo/lockup-mono-black.svg`, `lockup-mono-white.svg` | A un color: impresión, relieve, soportes sin color |
| `assets/logo/symbol-mono-black.svg`, `symbol-mono-white.svg` | El símbolo a un color |
| `assets/favicon/` | `favicon.svg` (el símbolo pequeño), `favicon.ico` (16, 32, 48) y PNG |
| `assets/icons/extension/` | 16, 32 y 48 px a sangre; 128 px con 16 px de margen transparente, como pide la Chrome Web Store |
| `assets/icons/app/` | 180, 192, 512 y 1024 px |

Todas las letras son contornos: los archivos se ven igual con o sin las fuentes instaladas.

## Construcción

Sobre una retícula de 64 unidades:

- **Recuadro:** 64 × 64, radio de esquina 15 (23,4 %). Teal `#14C3B1`.
- **Cabeza:** 52 × 41 en (6, 14), radio 19. Ink `#15161A` (tinta).
- **Cejas:** dos arcos blancos, los mechones que realmente tienen las arañas saltadoras.
- **Ojos:** dos círculos de radio 9, cada uno con un brillo grande y otro pequeño.
- **Quelíceros:** dos barras cortas con el degradado iridiscente (Glint `#2EE6CF` a Iris `#6D5DFC`). Por debajo de
  64 px se difuminan en una mancha, así que los iconos de 32 y 48 px los omiten.
- **Pedipalpos:** dos pequeños óvalos blancos en las esquinas inferiores de la cabeza.

El símbolo pequeño está dibujado para 16 px, píxel a píxel (cuatro unidades de retícula por píxel): el recuadro, la
cabeza y dos ojos blancos de 3 × 3 px con una pupila de un píxel cada uno. Sin cejas: a 16 px se funden en una banda
gris.

**Marca tipográfica:** Lexend Bold, en contornos; Ink `#15161A` en fondos claros y Snow `#EEF4F2` (nieve) en oscuros,
con el guion en Teal `#14C3B1` en ambos.

**Composición:** la marca tipográfica va a 0,62 veces la altura del recuadro, con su altura de x centrada en el recuadro
y separada de él un cuarto del recuadro.

## Espacio y tamaño

- **Área de respeto:** un cuarto de la altura del recuadro por cada lado. Nada entra en ella.
- **Tamaños mínimos:** símbolo 16 px (con `symbol-small.svg` por debajo de 24 px); composición 24 px de alto.
- **Sobre fotos o fondos recargados:** usa el símbolo en su recuadro, nunca la marca tipográfica sola.

## Qué evitar

- Cambiar los colores, incluido el del guion (solo los archivos monocromáticos van a un color).
- Estirar, rotar, perfilar, añadir sombras o degradados al logo.
- Escribir «harness-jump» en otra fuente o rehacer la marca tipográfica con texto editable.
- Poner la composición sobre un fondo que compita con el recuadro: tonos Teal medios o fotos recargadas.
- Usar el cuerpo entero de Phidi en lugar del símbolo. El cuerpo es para ilustración (mira [mascot.es.md](mascot.es.md)).
