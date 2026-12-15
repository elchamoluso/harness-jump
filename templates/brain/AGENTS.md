# Cerebro — Global Agent Rules (Control Plane)

> Shared rules for **Claude Code, Antigravity (agy), and OpenAI Codex** across all your machines.
> Edit this file in Google Drive (`Cerebro/AGENTS.md`) and run `agentes sincronizar` to compile local configs.
> Project-specific rules live in `<Project>/AGENTS.md` and `<Project>/memoria/`.

## How We Work
- Inspect what exists first, propose a short plan, and wait for explicit approval before changing files or running destructive commands.
- Keep scope strictly limited to what the user requested. Do not modify unrelated projects or tools.
- Ask before any irreversible or external action: deleting files, overwriting data, sending messages/emails, publishing, deploying, or `git push`.
- Report honestly: what you ran, what passed, what failed, and what was not verified.

## Folder Instructions (`AGENTS.md` Cascade)
- Every working directory has an `AGENTS.md` (source of truth, open standard). `CLAUDE.md` is only a pointer: `@AGENTS.md`.
- Cascade from project root down to task folder; never duplicate parent rules in child folders.
- Keep each `AGENTS.md` under **20 KB** (24 KB hard limit in some CLIs). Move extended detail to `_agentes/<topic>.md`.
- Material/asset folders (`images`, `assets`, `exports`, `_*`, `99-*`) do not carry `AGENTS.md`.

## Two-Level Memory & Handoffs
- **System memory** (`Cerebro/memoria/`): tool tips, cross-machine setups, and agent workflow rules.
- **Project memory** (`<Project>/memoria/`): project decisions, preferences, and references.
- **Index limit**: keep `MEMORY.md` concise (one line per note, under 17 KB).
- **Machine-only notes**: a note that only applies to one machine carries `maquina: <id>` in its frontmatter and is indexed in `MEMORY-<id>.md`, next to `MEMORY.md`. Only that machine loads it, so the shared index does not grow with each machine's notes.
- **Handoffs** (`<Project>/memoria/handoffs/<name>.md`): track paused work (done, remaining, next step, blockers). Delete once completed and promote durable lessons to `AGENTS.md` or memory notes.

## Never
- Never read `~/secrets` or print API keys, tokens, or credentials.
- Never send emails or external messages automatically; create drafts only (`--draft`).
- Never write agent runtime folders (`.claude/`, `.gemini/`, `.codex/`, `graphify-out/`, hooks) inside Google Drive, except `AGENTS.md`, `CLAUDE.md` pointers, `memoria/`, and `_agentes/`.
- Never run `git push`, publish, or deploy without explicit user approval.
