# harness-jump: notes for coding agents

harness-jump gives Claude Code, Codex and agy one set of rules, memory and guardrails from a brain folder, `Cerebro/`.
This file is for agents working **on this repository**. What the kit does is in `README.md`; how it is built, in
`docs/architecture.md`.

## Where things are

| Path | What |
|---|---|
| `bin/agentes`, `lib/agentes/` | The `agentes` CLI: Python standard library only, Python 3.9 or later |
| `bootstrap.sh`, `install.sh` | The one-command installer, and the installer of the `agentes` link |
| `modules/` | The optional modules, each with its own installer and README |
| `templates/brain/` | The brain template (`--brain-template`) |
| `plantillas/` | The blocks the kit writes into each agent's rules |
| `config/` | Example configuration (`maquina.example.conf`) |
| `design/` | The design system: tokens, assets, docs and their generator (`design/build/`) |
| `docs/` | The architecture, the benchmark and the install interview (`install-with-an-agent`) |
| `tests/` | The suite: `bash tests/ejecutar.sh` |
| `third_party/` | Vendored code with its licences: leave it as it is |

## Rules

- Run `bash tests/ejecutar.sh` before a commit: it must end in `OK`. Each fix comes with a test that fails without it.
- The kit stays on the Python standard library, and its shell scripts on bash 3.2, the `/bin/bash` of macOS: write
  `${VAR}`, with braces, when a non-ASCII character follows (`test_repo.Bash32` checks it). `modules/gws-cuentas` and
  `modules/graphify-global` need bash 4, and run only on Linux and ChromeOS.
- Generated files change through their generator: `design/build/explorador.py` writes `design/index.html`,
  `design/docs/components*.md` and `design/docs/color*.md`, and `--check` says whether they are up to date.
- Nothing personal goes into this repository: no real names, e-mail addresses, machine names, Drive paths or client
  names. Examples use `example.com`, `example.invalid` and made-up projects.
- Commits are written in English. The program's messages are in Spanish for now.

## Three languages

Every document a person reads has three versions: English, the base, in `name.md`; Spanish, in `name.es.md`; and
Portuguese from Portugal, in `name.pt-PT.md` (likewise for the pages in `docs/*.html`). `tests/test_idiomas.py` checks
them; `python3 -I tests/test_idiomas.py --familia <name.md>` checks one document and its siblings.

- Change the three together. A new document needs its two siblings, or the test fails.
- The language line goes right under the title. In English, `*English · [Español](name.es.md) · [Português](name.pt-PT.md)*`;
  in the other two, the same line, with their own language unlinked and English linked.
- Links go to pages in the same language: a Spanish page links to `docs/architecture.es.md`.
- Keep the structure: the same headings at the same levels, and the same tables, lists and code blocks. A translated
  heading gets a new anchor: update the links to it.
- Translate the prose, the headings, the text in tables, the `alt` text of images and the comments in code blocks.
  Never translate code, inline code, commands, options, `maquina.conf` directives, paths, file names, link targets, or
  the program's output, which stays in Spanish.
- These names stay as they are: harness-jump, `agentes`, Claude Code, Codex, agy, Antigravity, `Cerebro/`, rutas-jump,
  skillspector, security-audit, gws-cuentas, graphify-global, Phidi, Google Drive, `AGENTS.md`.
- Spanish from Spain, speaking to the reader as `tú`: `ordenador`, not `computadora`.
- Portuguese from Portugal, speaking to the reader as `tu`: `estar a` + infinitive, never the gerund; `contacto`,
  `equipa`, `aplicação`, `gerir`, `ecrã`, `telemóvel`. The test rejects Brazilian forms such as `arquivo`, `usuário`,
  `tela`, `você` and `registrar`.

Not translated: the `CHANGELOG.md` files (history); the instructions for agents (`AGENTS.md`, `CLAUDE.md`,
`SKILL.md`); `templates/`, `plantillas/`, `third_party/` and `tests/`; and the store listing in
`modules/rutas-jump/tienda/`, which has its languages inside.

| English | Español | Português |
|---|---|---|
| brain | cerebro | cérebro |
| file | archivo | ficheiro |
| folder | carpeta | pasta |
| screen | pantalla | ecrã |
| user | usuario | utilizador |
| shared drive | unidad compartida | unidade partilhada |
| My Drive | Mi unidad | O meu disco |
| machine card | ficha de la máquina | ficha da máquina |
| timer | temporizador | temporizador |
| guardian | guardián | guardião |
| firewall | cortafuegos | firewall |
| wrapper | envoltorio | invólucro |
| default | por defecto | por omissão |
| to save | guardar | guardar |
| to download | descargar | descarregar |
| to register | registrar | registar |
| handoff, hook, skill, MCP server | handoff, hook, skill, servidor MCP | handoff, hook, skill, servidor MCP |
