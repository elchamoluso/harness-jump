# CLI logos

*English · [Español](README.es.md) · [Português](README.pt-PT.md)*

The symbols for Claude Code, Codex and agy (Antigravity) shown in the dashboard instead of their emojis.

- **Where they come from:** [Lobe Icons](https://github.com/lobehub/lobe-icons), package `@lobehub/icons-static-svg`
  1.107.0, in their colour version (`claudecode-color.svg`, `codex-color.svg` and `antigravity-color.svg`), unchanged.
  MIT licence: `LICENSE`, in this folder.
- **The trademarks** belong to Anthropic (Claude Code), OpenAI (Codex) and Google (Antigravity). Here they only identify
  each CLI; they do not imply that any of those companies endorses this project.
- **How they are used:** `build.js` embeds them in the bundle as `data:` URLs, so the dashboard still makes no network
  requests. In `launchers.json` and `commands.json`, the `logo` field sets which one to show (`claudecode`, `codex` or
  `antigravity`); without it, or with one not listed here, the `icon` emoji is shown.
