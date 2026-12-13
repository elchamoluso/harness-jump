---
name: harness-jump-design
description: Use this skill to make on-brand interfaces, pages, images and docs for harness-jump, the open-source kit that gives Claude Code, Codex and agy one portable brain with guardrails. It covers the 7777 panel (rutas-jump), the Chrome extension «Phidi · harness-jump», READMEs and banners. Brand 1.0.0 (2026-12-13): Phidi, a jumping spider that anchors a safety line before it leaps; teal #14C3B1 with ink and iris; Lexend and Martian Mono. Contains layered tokens (JSON, CSS, ES module), the fonts, the logo, favicons and icons, Phidi in six poses, components in CSS, and the guidelines.
user-invocable: true
---

Read `README.md` for the overview and `docs/brand-guidelines.md` for the principles. Open `index.html` to see
everything live.

## Rules that matter most

- Use the semantic tokens (`--hj-bg`, `--hj-surface`, `--hj-ink`, `--hj-muted`, `--hj-accent`, `--hj-accent-text`,
  `--hj-focus`…), never hex values. Light and dark come from the same tokens; `data-theme` pins one.
- One primary (teal) action per view. The extension and the panel copy commands; they never run them. Labels start
  with "Copy".
- Commands, paths, aliases and flags in Martian Mono (`--hj-font-mono`); commands at 87.5 % width. Everything else in
  Lexend. Sentence case.
- Risky flags (`--dangerously-skip-permissions`) are amber (`--hj-warn`, `.hj-switch--warn`, `.hj-cmd__flag--warn`)
  with one sentence that says what they allow.
- Phidi appears only in empty, waiting and success states, one per screen, at 48 px or more, and never speaks. Pick
  the pose by state: idle, hanging (loading), jump (copied), search (resolving), unsure (choose), asleep (server off).
- The logo: `assets/logo/lockup-light.svg` or `lockup-dark.svg`; under 24 px, `symbol-small.svg`. Never rebuild the
  wordmark from live text in an image, never recolour it.
- Never edit a generated file. Change `tokens/harness-jump.json` or a script in `build/`, run it, and run
  `python3 -I -m unittest tests/test_design.py` from the repo root.

## Files

- `tokens/harness-jump.json`: the source of truth (colour with uses, theme roles, contrast rules, layer and ANSI
  palettes, type, space, radius, shadow, motion).
- `tokens/index.css` (with `@import`s) or `tokens/harness-jump.css` (one file); `tokens/tokens.js` (ES module).
- `tokens/components/components.css`: `.hj-btn` (`--primary`, `--secondary`, `--ghost`, `--sm`, `--icon`,
  `--block`), `.hj-copy`, `.hj-launch`, `.hj-cli`, `.hj-seg`, `.hj-switch` (`--warn`), `.hj-chip` (`--alias`,
  `--path`), `.hj-status` (`data-state`), `.hj-toast`, `.hj-cmd`, `.hj-note` (`--info`, `--warn`, `--danger`),
  `.hj-card`, `.hj-label`, `.hj-input`, `.hj-kbd`, `.hj-brand`, `.hj-empty`. Markup: `docs/components.md`.
- `assets/fonts/fonts.css` and the woff2; `assets/logo/`, `assets/favicon/`, `assets/icons/{extension,app,ui}/`,
  `assets/mascot/`, `assets/banners/`.
- `docs/`: `brand-guidelines.md`, `logo.md`, `mascot.md`, `color.md`, `typography.md`, `components.md`, `voice.md`
  (interface strings in English, Spanish and European Portuguese).
