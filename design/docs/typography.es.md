# Tipografía

*[English](typography.md) · Español · [Português](typography.pt-PT.md)*

Dos familias, ambas variables y ambas bajo la SIL Open Font License 1.1. Se incluyen en `assets/fonts/` como woff2, con
`fonts.css`; nada se carga desde la red.

| Familia | Papel | Ejes | CSS |
|---|---|---|---|
| **Lexend** | La marca tipográfica, los títulos y todo el texto de la interfaz | peso 100–900 | `var(--hj-font-display)`, `var(--hj-font-ui)` |
| **Martian Mono** | Todo lo que puedas pegar en una terminal: comandos, rutas, alias, flags | peso 100–800, ancho 75–112,5 % | `var(--hj-font-mono)` |

Lexend se diseñó para leerse con facilidad, con un espaciado generoso que encaja bien en un panel lateral denso.
Martian Mono es ancha y clara; los comandos usan su ancho del 87,5 % (`--hj-mono-stretch-command`) para que quepa más
en una línea sin reducir el tamaño.

## Pesos

| Token | Valor | Uso |
|---|---|---|
| `--hj-weight-regular` | 400 | Texto de cuerpo |
| `--hj-weight-medium` | 500 | Etiquetas, opciones, chips |
| `--hj-weight-semibold` | 600 | Botones, etiquetas de campo, texto destacado |
| `--hj-weight-bold` | 700 | La marca tipográfica y los títulos grandes |

## Escala

| Token | Tamaño | Uso |
|---|---|---|
| `--hj-text-2xs` | 11 px | Etiquetas de campo en mayúsculas (con `--hj-tracking-caps`) |
| `--hj-text-xs` | 12 px | Chips, líneas de estado, el flag del interruptor |
| `--hj-text-sm` | 13 px | Texto secundario, bloques de comando, controles segmentados |
| `--hj-text-base` | 14 px | Texto de cuerpo en el panel y la extensión |
| `--hj-text-md` | 16 px | El botón de lanzamiento, nombres de carpeta |
| `--hj-text-lg` | 18 px | El nombre de la marca en cabeceras |
| `--hj-text-xl` a `--hj-text-6xl` | 20–64 px | Títulos en documentación y páginas |

Interlineado: `--hj-leading-tight` 1,1 para títulos grandes, `snug` 1,25 para texto corto de interfaz, `normal` 1,5 para
párrafos y `code` 1,6 para bloques de comando.

## Reglas

- **Mayúscula solo inicial** en todas partes: «Copiar comando», no «Copiar Comando». Mayúsculas solo en las etiquetas
  pequeñas de campo, con espaciado entre letras.
- **Comandos en monoespaciada, siempre,** incluso dentro de una frase: `claude -c`.
- **La marca tipográfica es un dibujo.** Usa los SVG de `assets/logo/`, no texto editable; en una cabecera, `.hj-brand`
  la compone con texto editable a tamaños pequeños con el mismo peso y el mismo espaciado entre letras (−0,03 em).
- **Ninguna otra familia.** Las fuentes del sistema son solo respaldo mientras carga el woff2.
