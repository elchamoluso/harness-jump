# Logótipos das CLIs

*[English](README.md) · [Español](README.es.md) · Português*

Os símbolos do Claude Code, do Codex e do agy (Antigravity) que aparecem no dashboard em vez dos respetivos emojis.

- **De onde vêm:** [Lobe Icons](https://github.com/lobehub/lobe-icons), pacote `@lobehub/icons-static-svg` 1.107.0, na
  versão a cores (`claudecode-color.svg`, `codex-color.svg` e `antigravity-color.svg`), sem alterações. Licença MIT:
  `LICENSE`, nesta pasta.
- **As marcas** pertencem à Anthropic (Claude Code), à OpenAI (Codex) e à Google (Antigravity). Aqui servem apenas para
  identificar cada CLI; não indicam que nenhuma dessas empresas apoie este projeto.
- **Como são usados:** o `build.js` inclui-os no bundle como URLs `data:`, para que o dashboard continue sem pedir nada
  à rede. Em `launchers.json` e `commands.json`, o campo `logo` indica qual aparece (`claudecode`, `codex` ou
  `antigravity`); sem ele, ou com um que não esteja aqui, aparece o emoji de `icon`.
