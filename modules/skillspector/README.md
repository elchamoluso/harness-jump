# skillspector

*English · [Español](README.es.md) · [Português](README.pt-PT.md)*

The scanner for harness-jump's **skill guardian**: [SkillSpector](https://github.com/NVIDIA/SkillSpector), by
NVIDIA (Apache-2.0). With it, no skill reaches Claude, Codex, or agy without someone having looked at it first.

> Optional module of [harness-jump](../../README.md). The guardian itself lives in the core (`lib/agentes/guardian.py`);
> this module only installs the scanner. Without it there is no guardian: skills are distributed as before and
> `agentes doctor` warns about it.

## Install

Requires [uv](https://docs.astral.sh/uv/getting-started/installation/).

```bash
bash modules/skillspector/install.sh                # installs the version in VERSION, or updates it
bash modules/skillspector/install.sh --desinstalar  # keeps the registry and reports
agentes skill revisar                               # scans the skills you already have
```

`install.sh` installs `skillspector==<VERSION>` with `uv tool install`, in its own environment and with Python 3.13 (if
missing, uv downloads it). It only accepts packages published on PyPI by the day the version was pinned
(`--exclude-newer`): if a malicious release of one of its ~76 dependencies comes out tomorrow, it will not get in here.
It takes about 230 MB.

## Where things are

| What | Where |
|---|---|
| The scanner | `~/.local/share/agentes/bin/skillspector`, outside `PATH`. The guardian calls it by that path, and no environment variable can swap it for another |
| Its environment | `~/.local/share/agentes/uv-tools/` |
| The registry (scans, installed, accepted) | `~/.local/share/agentes/guardian/registro.json` (readable only by the user: 0600). With its lockfile, `registro.lock`, concurrent commands can write to it without overwriting each other: each writes only its own entry |
| SkillSpector reports | `~/.local/share/agentes/guardian/informes/` |
| Quarantine | `~/.cache/agentes/cuarentena/`: downloaded skills are scanned here, and deleted when done |

None of this goes into Drive.

## Commands

```bash
agentes skill escanear <origen>   # scans it and reports what it found; installs nothing
agentes skill instalar <origen>   # scans it and, if it passes, installs it for Claude, Codex, and agy (you, not an agent)
agentes skill revisar [nombre…] [--informe F.md]   # scans skills already present
agentes skill aceptar <nombre>    # keeps an installed skill that did not pass (you, in your terminal)
agentes skill quitar <nombre>     # removes one installed by the guardian, from Claude, Codex, and agy (you, not an agent)
agentes skill reglas              # Claude's permissions.deny rules, to add by hand
```

The source is a folder containing `SKILL.md` or a git repository over `https://`. On GitHub URLs, `/tree/<rama>/<ruta>`
is parsed automatically. If the source contains several skills, pick one with `--skill <nombre>`. To pin a version, use
`--ref`.

| Verdict | `instalar` | Exit code |
|---|---|---|
| «segura» (safe) | copies it to `~/.claude/skills/<nombre>`, with symlinks resolved, records where it came from, and distributes it to Codex and agy | 0 |
| «con precaución» (caution) | same, and shows what it found | 1 |
| «no instalar» (do not install) | does not install it: shows the report and leaves the decision to you | 3 |
| «escaneo incompleto» (incomplete scan) | same as «no instalar» | 3 |
| does not pass, but you force it (`--forzar`) or already accepted that same version | installs it and records that it was your decision | 0 |

An error (missing source, a symlink escaping the repository, an unusual name) exits with 2.

- **Incomplete** means the scan failed, left some file unexamined, or one of its analyzers crashed. If there are only
  parts it could not fully resolve, SkillSpector already turns «segura» into «con precaución», and it stays that way.
- **`--forzar`** installs a skill that fails. It only works for you: the guardian refuses it if an agent asks for it
  (Claude Code, Codex, or agy, in the process chain) or if there is no terminal attached, and asks you to type the
  skill's name. The same applies to `aceptar`. That version (its content fingerprint) stays accepted: an installer that
  requests it again will no longer prompt. A new version goes through you again.
- **What gets scanned is what gets installed:** the skill alone, copied with symlinks resolved, including from git. The
  copy inspects everything it follows, including anything under a symlinked folder: nothing can escape its repository
  (or its folder, if it is not in one), and a broken symlink, a cycle, or a non-regular file (a FIFO, a device) stops
  it. The same holds for the copy Codex receives, which cannot escape Claude's skill.
- **`--llm`** adds LLM analysis through Claude's CLI (`claude_cli`). It uses your Claude plan and takes longer. It never
  uses the NVIDIA provider enabled by default. Without `--llm`, it calls no LLM.

## With `agentes sincronizar`

Before distributing skills to Codex and agy, `sincronizar` scans new or changed ones (by their content fingerprint), at
most 8 per run: around 8 s per skill.

- Those that fail do not reach Codex or agy. If they were already there, they are removed.
- New ones that have not been scanned yet wait.
- Ones already being distributed stay until they are scanned.

`agentes mantener` (the timer) does not scan: it only applies what the registry already says.

## What agents cannot do

No agent installs skills, plugins, or MCP servers through paths that bypass the guardian. The same rules reach all three
agents from `lib/agentes/reglas.py` (`REGLAS_INSTALACION`), and hold even if the brain overrides the built-in ones with
its `rules.json`.

| Agent | How |
|---|---|
| agy | its firewall (`PreToolUse`) denies install commands (`npx skills`, `claude plugin install`, `claude mcp add`, `codex mcp add`, `agy plugin install`, `agy mcp add`…) and any write where the skills, plugins, and MCP configs of all three live, or the guardian's files |
| Codex | the same commands, as `execpolicy` rules (`~/.codex/rules/agentes.rules`) |
| Claude Code | `permissions.deny` in `~/.claude/settings.json`: the commands (`Bash(…)`) and writes through its file tools (`Edit(…)`, which also covers `Write`) |

Protected writes include `~/.claude/settings.json`, where these rules and Claude's hooks live: neither Claude nor agy
can remove them on their own. If you want Claude to change something in that file, do it yourself (by hand or with
`/config`). The `Edit` rules only stop its file tools: a shell command writing there is not blocked by
`permissions.deny`, which is why the rules for install commands are separate.

A new skill enters through `agentes skill instalar`, which only you run: if an agent tries (Claude Code, Codex, or agy,
detected via its variables or the process chain), the guardian refuses and tells it which command to hand you. It scans
the skill and only installs it if it passes; if it fails, only you can force it, from your terminal (`--forzar` or
`aceptar`). `quitar` is also yours alone. An agent can scan (`agentes skill escanear`) to propose one to you. A plugin
or MCP server is proposed to you, and you install it.

A `!` inside Claude Code also counts as the agent (Claude is in the process chain): run those commands in your own
terminal.

## Limits

This is a barrier against slip-ups and the obvious stuff, not a sandbox.

- It cannot see what a skill does at runtime: SkillSpector reads its code and text.
- It queries `api.osv.dev` with the names and versions of the dependencies declared by the skill, never with its code.
- In Claude Code, `Edit(…)` rules do not apply to the shell. A `cp` into `~/.claude/skills` via `Bash` is not blocked by
  any rule; `sincronizar` will catch it by its fingerprint before distributing it.
- A skill's own installer (`./instalar`, `make install`) is not inspected internally. Whatever it places in the skills
  folders is scanned by `sincronizar` before being distributed.

## Changing version

Update all three together:

1. `VERSION`;
2. `HASTA` in `install.sh`, which is the cutoff date for accepted releases;
3. `VERSION_SKILLSPECTOR` in `lib/agentes/guardian.py`.

`tests/test_guardian.py` checks that `VERSION` and `guardian.py` agree. With a new version, previous scans no longer
apply and are run again.

## Tests

```bash
bash modules/skillspector/tests/ejecutar.sh
```

- `instalar.sh` tests `install.sh` with a fake uv.
- `real.sh` tests the whole guardian with the real SkillSpector, in a temporary HOME: it scans and installs the two
  skills in `tests/fixtures`. The "malicious" one is never executed, and its domain (`.invalid`) does not exist. If the
  scanner is not installed, it is skipped. If launched by an agent, it checks that the guardian refuses to install and
  skips the rest, which runs in CI or in your terminal.
