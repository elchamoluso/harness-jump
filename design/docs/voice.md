# Voice

*English · [Español](voice.es.md) · [Português](voice.pt-PT.md)*

harness-jump talks like a careful colleague at the next desk: short, plain and specific. It says what will happen,
names the risk when there is one, and gets out of the way.

## Rules

- **Say what happens.** "Copies the command. Nothing runs." Not "Launch your agent!".
- **One sentence; two at most.** A note that needs more belongs in the docs.
- **Verbs first on buttons,** in sentence case: "Copy command", "Copy path", "Choose this folder".
- **Name the risk.** Show the flag and say what it allows: "The agent will run commands without asking."
- **No hype:** no exclamation marks, no emoji in the interface, no "magic", "seamless" or "supercharge". Phidi carries
  the feeling; the words stay calm.
- **You, present tense.** "Paste it in your terminal." Not "The user may now paste…".
- **Errors say what to do next.** "The local server did not answer. Is rutas-jump running?"

## Interface text

The extension ships in English, Spanish and European Portuguese. These are the reference strings; the extension's
`_locales` start from them.

| Where | English | Español | Português (PT) |
|---|---|---|---|
| Main button | `Copy command · Continue in Claude Code` | `Copiar comando · Continuar en Claude Code` | `Copiar comando · Continuar no Claude Code` |
| Modes | `New · Continue · Resume` | `Nueva · Continuar · Reanudar` | `Nova · Continuar · Retomar` |
| Copy | `Copy command` | `Copiar comando` | `Copiar comando` |
| Copy | `Copy path` | `Copiar ruta` | `Copiar caminho` |
| Toast | `Copied. Paste it in your terminal.` | `Copiado. Pégalo en tu terminal.` | `Copiado. Cole-o no terminal.` |
| Section | `This folder` | `Esta carpeta` | `Esta pasta` |
| Status | `Connected to 127.0.0.1:7777` | `Conectado a 127.0.0.1:7777` | `Ligado a 127.0.0.1:7777` |
| Status | `Finding this folder…` | `Buscando esta carpeta…` | `A procurar esta pasta…` |
| Status | `Vault locked` | `Bóveda cerrada` | `Cofre bloqueado` |
| Empty | `The local server is off` | `El servidor local está apagado` | `O servidor local está desligado` |
| Empty | `Start rutas-jump on this computer and try again.` | `Arranca rutas-jump en este equipo y vuelve a intentarlo.` | `Inicie o rutas-jump neste computador e tente novamente.` |
| Choose | `Two folders match. Choose one; this browser will remember it.` | `Hay dos carpetas que coinciden. Elige una; este navegador la recordará.` | `Há duas pastas que coincidem. Escolha uma; este navegador vai lembrar-se dela.` |
| Switch | `Skip permissions` | `Saltar permisos` | `Ignorar permissões` |
| Warning | `The agent will run commands without asking. Use it only in folders you trust.` | `El agente ejecutará comandos sin preguntar. Úsalo solo en carpetas de confianza.` | `O agente vai executar comandos sem perguntar. Use-o apenas em pastas de confiança.` |
| Search | `Search folders` | `Buscar carpetas` | `Pesquisar pastas` |
| Info | `This folder is deeper than the index goes. Search for it instead.` | `Esta carpeta está más honda de lo que llega el índice. Búscala.` | `Esta pasta está mais funda do que o índice alcança. Pesquise-a.` |

## Words

| Use | Avoid |
|---|---|
| copy | launch, run, execute (the extension never runs anything) |
| folder | directory (except in code) |
| local server | backend, daemon |
| agent, or its name (Claude Code, Codex, agy) | AI, bot, assistant |
| session | conversation, chat |
