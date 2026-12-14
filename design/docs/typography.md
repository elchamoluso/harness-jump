# Type

*English · [Español](typography.es.md) · [Português](typography.pt-PT.md)*

Two families, both variable and both under the SIL Open Font License 1.1. They ship in `assets/fonts/` as woff2,
with `fonts.css`; nothing loads from the network.

| Family | Role | Axes | CSS |
|---|---|---|---|
| **Lexend** | The wordmark, titles and every interface text | weight 100–900 | `var(--hj-font-display)`, `var(--hj-font-ui)` |
| **Martian Mono** | Anything you could paste in a terminal: commands, paths, aliases, flags | weight 100–800, width 75–112.5 % | `var(--hj-font-mono)` |

Lexend was designed to read easily, with generous spacing, which suits a dense side panel. Martian Mono is wide and
clear; commands use its 87.5 % width (`--hj-mono-stretch-command`) to fit more on a line without going smaller.

## Weights

| Token | Value | Use |
|---|---|---|
| `--hj-weight-regular` | 400 | Body text |
| `--hj-weight-medium` | 500 | Labels, options, chips |
| `--hj-weight-semibold` | 600 | Buttons, the field labels, strong text |
| `--hj-weight-bold` | 700 | The wordmark and big titles |

## Scale

| Token | Size | Use |
|---|---|---|
| `--hj-text-2xs` | 11 px | Field labels in caps (with `--hj-tracking-caps`) |
| `--hj-text-xs` | 12 px | Chips, status lines, the switch's flag |
| `--hj-text-sm` | 13 px | Secondary text, command blocks, segmented controls |
| `--hj-text-base` | 14 px | Body text in the panel and the extension |
| `--hj-text-md` | 16 px | The launch button, folder names |
| `--hj-text-lg` | 18 px | The brand name in headers |
| `--hj-text-xl` to `--hj-text-6xl` | 20–64 px | Titles in docs and pages |

Line heights: `--hj-leading-tight` 1.1 for big titles, `snug` 1.25 for short UI text, `normal` 1.5 for paragraphs and
`code` 1.6 for command blocks.

## Rules

- **Sentence case** everywhere: "Copy command", not "Copy Command". Caps only for the small field labels, with
  tracking.
- **Commands in mono, always,** even inside a sentence: `claude -c`.
- **The wordmark is a drawing.** Use the SVGs in `assets/logo/`, not live text; in a header, `.hj-brand` sets it from
  live text at small sizes with the same weight and tracking (−0.03 em).
- **No other families.** System fonts are only the fallback while the woff2 loads.
