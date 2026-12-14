# security-audit (optional module)

*English · [Español](README.es.md) · [Português](README.pt-PT.md)*

Cloudflare's [security-audit](https://github.com/cloudflare/security-audit-skill) skill (MIT) turns Claude Code or
Codex into a security auditor for a repository. It reads the code, looks for flaws that cross a real trust boundary,
and for each one provides the attack path, impact, fix, and the verdict of an independent second review. This module
installs it pinned to a commit and passed through the skill guardian
([`modules/skillspector`](../skillspector/README.md)).

## Install

Requires git, Node 18 or later (for its scripts), and SkillSpector (`bash modules/skillspector/install.sh`).

```bash
bash modules/security-audit/install.sh
```

Run it yourself, in your terminal: the guardian does not let an agent install or remove skills.

- It fetches the commit in `COMMIT` into a quarantine folder and copies `skills/security-audit` with symlinks resolved
  (the `cp -rL` from its README). It scans it with SkillSpector and places it in `~/.claude/skills/security-audit`.
- Codex gets its own copy in its skills folder (`agentes sincronizar`), not a symlink like the rest: the skill warns
  when it is reached through a symlink. That copy is refreshed when Claude's copy changes, or if someone alters it. agy
  does not receive it: it is not among the agents Cloudflare tested (OpenCode, Claude Code, Codex, and Pi).
- It runs nothing and adds no rules to any `AGENTS.md`.

### SkillSpector flags it

The pinned commit (`b76cf16`, from 9 Dec 2026) comes back «no instalar», with risk 100/100 and 81 findings. They were
reviewed on 12 Dec 2026: they are what you would expect from a security skill, not an attack.

- Its reference texts describe attacks (credential theft, hidden instructions, MCP tool poisoning) so the auditor knows
  what to look for.
- Its tests load scripts with `exec(compile(…))` and include test fixtures with `/etc/passwd`, `.npmrc`, and
  right-to-left override characters (U+202E).
- `deps/scan-deps.cjs` reads the audited repo's `.npmrc` files so private packages are not sent to OSV. It queries
  api.osv.dev, api.nuget.org, and api.github.com only with your permission: without `--yes`, it prints what it would
  send and exits.

So the installer stops and shows you the report. If you still want it after reading the report, run in your terminal
(not an agent):

```bash
bash modules/security-audit/install.sh --forzar
```

The guardian asks you to type the skill's name. That version stays accepted: re-running the installer will no longer
prompt. A new version will.

## Update and remove

- `install.sh --actualizar` fetches the latest commit on its main branch, scans it, and, if installed, records it in
  `COMMIT` (commit that change). If it fails, it gives you the retry command with that exact commit
  (`--commit <sha> --forzar`), matching the report you read.
- `install.sh --desinstalar` (or `agentes skill quitar security-audit`) removes it from Claude and Codex. Also run this
  in your terminal.

## Using it

It never runs on its own: you ask the agent for it, inside the repository you want to review.

| What you ask | What it does |
|---|---|
| `security audit this codebase` | The full audit: reviews every unit, verifies each finding with a second agent, and cross-checks across units |
| `security review of this branch against main` | Reviews a change (a branch, a PR): one agent, a few minutes |
| `write a threat model file for this repository` | A draft `THREAT-MODEL.md` |
| A specific security question | Guidance mode: reads the relevant parts of the skill, with no audit files |

**What it costs** (according to its README, at `medium` effort):

- a small repository, 20–40 minutes;
- a medium one, 1–2.5 hours and $17–51;
- reviewing a change, a few minutes.

Before spawning agents, it tells you how many, how long it will take, and what it will cost, and asks you. It also asks
before sending package names to OSV or downloading a dependency's source code.

It is most useful before shipping anything that takes external input: an app, a client's website, an agent that reads
messages.

- **Reports** stay local, in `~/security-audit-skill/<repo>/run-<N>`. Do not upload them to a public repo or a client's
  Drive: they describe how to attack the code.
- **They are leads, not proof.** The audit does not execute code by default. Confirm every finding before acting on it.
- **Two passes find different things.** For important code, ask for two and have them merged.

## Limits

- In Codex, to spawn reviewers, the full audit requires the driver with `--sandbox danger-full-access` (explained in its
  `DELEGATION.md`). Otherwise it stops at the self-check and explains why. You decide that per session: the module does
  not change it.
- Claude's copy only changes with `install.sh`, and Codex's with the next `agentes sincronizar`: do not reinstall it in
  the middle of an audit.
- SkillSpector's scan is static. It is not a guarantee.

## Tests

```bash
bash modules/security-audit/tests/ejecutar.sh
```

`instalar.sh` uses a fake agentes, git, and node. `real.sh` uses the real guardian and SkillSpector in a temporary HOME,
and downloads the pinned commit from GitHub. It is skipped if SkillSpector is not installed. If launched by an agent, it
only checks that the guardian refuses: the installation part runs in CI or in your terminal.
