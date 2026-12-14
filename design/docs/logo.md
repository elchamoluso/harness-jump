# Logo

*English · [Español](logo.es.md) · [Português](logo.pt-PT.md)*

The logo is **Phidi's face on a teal tile** (the symbol) and the name **harness-jump** in Lexend Bold, with the
hyphen in teal (the wordmark). Together they form the lockup. The hyphen is the tile's teal, `#14C3B1`, on light and
dark backgrounds alike.

## Files

| File | Use |
|---|---|
| `assets/logo/lockup-light.svg` | The default: on light backgrounds |
| `assets/logo/lockup-dark.svg` | On dark backgrounds |
| `assets/logo/symbol.svg` | The symbol alone, from 24 px up: avatars, app icons, the panel's header |
| `assets/logo/symbol-small.svg` | The symbol under 24 px: favicons, the browser toolbar. Drawn pixel by pixel for 16 px |
| `assets/logo/wordmark-light.svg`, `wordmark-dark.svg` | The name alone, when the symbol is already on screen |
| `assets/logo/lockup-mono-black.svg`, `lockup-mono-white.svg` | One colour: print, embossing, places with no colour |
| `assets/logo/symbol-mono-black.svg`, `symbol-mono-white.svg` | The symbol in one colour |
| `assets/favicon/` | `favicon.svg` (the small symbol), `favicon.ico` (16, 32, 48) and PNGs |
| `assets/icons/extension/` | 16, 32 and 48 px full bleed; 128 px with 16 px of transparent padding, as the Chrome Web Store asks |
| `assets/icons/app/` | 180, 192, 512 and 1024 px |

All the letters are outlines: the files look the same with or without the fonts installed.

## Construction

On a 64-unit grid:

- **Tile:** 64 × 64, corner radius 15 (23.4 %). Teal `#14C3B1`.
- **Head:** 52 × 41 at (6, 14), radius 19. Ink `#15161A`.
- **Brows:** two white arcs, the tufts that jumping spiders really have.
- **Eyes:** two circles of radius 9, each with one large and one small highlight.
- **Chelicerae:** two short bars with the iridescent gradient (Glint `#2EE6CF` to Iris `#6D5DFC`). Under 64 px they
  blur into a smudge, so the 32 and 48 px icons leave them out.
- **Pedipalps:** two small white ovals at the bottom corners of the head.

The small symbol is drawn for 16 px, pixel by pixel (four grid units a pixel): the tile, the head and two 3 × 3 px
white eyes with a one-pixel pupil each. No brows: at 16 px they blur into a grey band.

**Wordmark:** Lexend Bold, as outlines; Ink `#15161A` on light backgrounds and Snow `#EEF4F2` on dark ones, the hyphen
in teal `#14C3B1` on both.

**Lockup:** the wordmark is set at 0.62 times the tile's height, its x-height centred on the tile, a quarter of the
tile away from it.

## Space and size

- **Clear space:** a quarter of the tile's height on every side. Nothing enters it.
- **Smallest sizes:** symbol 16 px (with `symbol-small.svg` under 24 px); lockup 24 px high.
- **On photos or busy backgrounds:** use the symbol on its tile, never the bare wordmark.

## Don't

- Change the colours, the hyphen's included (only the mono files are one colour).
- Stretch, rotate, outline, add shadows or gradients to the logo.
- Set "harness-jump" in another font, or rebuild the wordmark from live text.
- Put the lockup on a background that fights the tile: mid teals, busy photos.
- Use Phidi's full body in place of the symbol. The body is for illustration (see [mascot.md](mascot.md)).
