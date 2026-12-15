# Logos de las CLIs

*[English](README.md) · Español · [Português](README.pt-PT.md)*

Los símbolos de Claude Code, Codex y agy (Antigravity) que salen en el dashboard en lugar de sus emojis.

- **De dónde:** [Lobe Icons](https://github.com/lobehub/lobe-icons), paquete `@lobehub/icons-static-svg` 1.107.0, en
  su versión en color (`claudecode-color.svg`, `codex-color.svg` y `antigravity-color.svg`), sin cambios. Licencia MIT:
  `LICENSE`, en esta carpeta.
- **Las marcas** son de Anthropic (Claude Code), OpenAI (Codex) y Google (Antigravity). Aquí solo identifican cada CLI;
  no indican que ninguna de esas empresas respalde este proyecto.
- **Cómo se usan:** `build.js` los mete en el bundle como `data:` URL, así que el dashboard sigue sin pedir nada a la
  red. En `launchers.json` y `commands.json`, el campo `logo` dice cuál va (`claudecode`, `codex` o `antigravity`); sin
  él, o con uno que no está aquí, sale el emoji de `icon`.
