<picture>
  <source media="(prefers-color-scheme: dark)" srcset="design/assets/banners/readme-dark.svg">
  <img alt="harness-jump: one portable brain for your coding agents" src="design/assets/banners/readme-light.svg">
</picture>

# harness-jump

*English · [Español](README.es.md) · [Português](README.pt-PT.md)*

> **One portable brain on Google Drive for Claude Code, OpenAI Codex, and Antigravity (`agy`).**
> Sign into Google Drive on any machine, run `./install.sh` + `agentes init`, and every CLI shares the same cascading `AGENTS.md` instructions, two-level memory, handoffs, MCP servers, and deterministic security guardrails — with **zero runtime config files polluting Drive**.

[harness-jump.dev](https://harness-jump.dev/) · [Interactive Architecture Map](docs/architecture-map.html) · [Architecture Guide](docs/architecture.md) · [Benchmark vs. Google Research](docs/benchmark-vs-google.md)

---

## Why this exists

Running multiple coding agents across Linux, macOS, and ChromeOS against shared Google Drive folders breaks down quickly:
- **Each CLI reads differently:** Claude ignores `AGENTS.md` when a parent `CLAUDE.md` exists; Codex silently truncates `AGENTS.md` at 32 KiB and stops walking non-git folders; `agy` truncates at 24 KB and never walks parent folders without `.git`.
- **Cloud Drive is not a git repo:** dropping `.claude/`, `.gemini/`, or `graphify-out/` inside Shared Drives syncs local caches and machine-specific tokens to teammates and clients.
- **Prompt rules are not controls:** under relaxed approvals, agents execute risky commands unless enforced by deterministic shims and shell-level pre-tool guards.

`harness-jump` splits **cloud state** (`Cerebro` control plane + per-project `AGENTS.md`, `memoria/`, `handoffs/`) from **local runtime adapters** (pure Python 3.9+ stdlib, zero external dependencies).

---

## One harness, three agents

No agent is required, not even Claude Code: you need at least one of the three. The kit sets up only the agents a
machine allows (`agentes|…` in `~/.config/agentes/maquina.conf`; by default, all three) **and** has installed. One
that is allowed but not installed gets nothing, `agentes doctor` notes it, and the next `agentes sincronizar` sets it
up once it is there. `agentes doctor` reports a failure only when none of them is installed.

| Agent | Role | What the kit gives it |
|---|---|---|
| Claude Code | Optional | Rules, memory, the `SessionStart` hook, the guardian's `permissions.deny` rules and the MCP servers of your catalog |
| OpenAI Codex | Optional | Rules, hooks, `execpolicy` rules, skills and MCP servers (its `config.toml` needs Python 3.11+) |
| agy (Antigravity CLI) | Optional, in one of three ways | See below |

agy comes in one of three ways:

1. **No agy.** Don't install it, or leave it out of `agentes|` (`--agentes claude,codex`).
2. **agy on its own** (the default when it is installed): its rules, hooks with the firewall, curated skills and the
   MCP servers of your catalog. Claude can also hand it work through the
   [agy plugin](https://github.com/elchamoluso/agy-plugin-cc).
3. **agy as Claude's executor** (`solo_encargos|agy`, or `--solo-encargos agy` when installing): agy works only on the
   jobs Claude gives it through the [agy plugin](https://github.com/elchamoluso/agy-plugin-cc), while Claude plans and
   checks. Outside a job its firewall denies every tool; inside one it writes only within the job's folders, and MCP
   tools and `git push` are denied. The kit gives it a short block of rules and its hooks, nothing else. It needs
   `claude` in `agentes|` and the plugin, which you install from your own terminal (agents are not allowed to install
   plugins), and then `/agy:setup` inside Claude Code:

   ```bash
   claude plugin marketplace add elchamoluso/agy-plugin-cc
   claude plugin install agy@agy-marketplace --scope user
   ```

Projects agy must stay out of (for privacy or GDPR reasons) go in `sin_agy|ClientA,ClientB` (`--sin-agy`): no jobs
in their folders, no tools that touch them, and none of their context in its start hook. And agy's rules mention
`figma-puente` (Figma through Codex or Claude) only when your MCP catalog gives Figma to Codex or Claude.

---

## 4-Layer Architecture

1. **Cloud Control Plane (`templates/brain/` → `SharedDrives/Cerebro/`)**
   - `AGENTS.md` (global rules), `proyectos.json` (project map, silos, `@Project` delegated memory), `mcp.json` (glob-scoped MCP servers), `rules.json` (configurable firewall rules), `sub_agents/*/AGENT.md` (declarative subagents), `evals/starter.json`, `maquinas/*.md`, and `memoria/`.
2. **Zero-Dependency Core Engine (`lib/agentes/`; every module is listed in [`docs/architecture.md`](docs/architecture.md))**
   - `surface.py`: declarative `SurfaceSpec` registry (`claude`, `codex`, `agy`).
   - `runmark.py`: atomic writes (`fsync` + `os.replace`) and SHA-256 tree fingerprinting.
   - `envguard.py`: subprocess credential scrubbing (`scrub_env` + `agentes env-exec`).
   - `validar.py`: static validator for `hooks.json` schemas/PascalCase events, `SKILL.md` autotriggers, in-memory Python syntax checks (without `__pycache__`), script refs, and `sub_agents/*/AGENT.md`.
   - `ledger.py`: collision-free JSONL execution, firewall, sync, and eval traceability (`~/.cache/agentes/ledger.jsonl`).
   - `evaluar.py`: decoupled behavioral evaluator (`agentes eval`) with strict `None` on technical errors and multi-rollout discrepancy detection.
   - `reflexionar.py`: *Propose → Probe → Compose* experience loop (`agentes reflexionar`) with sandbox verification; only measured improvements are adopted, and `EXPERIENCE.md` says what was measured.
   - Keep Google Workspace data (anything read through its APIs, `gws` or its MCP servers) out of eval suites, `reflexionar` runs and `EXPERIENCE.md`: Google's Workspace AI Tools Addendum forbids using it to train, fine-tune or evaluate models.
   - `generar.py`, `hook.py`, `memoria.py`, `mcp.py`, `revisar.py`, `mantener.py`, `doctor.py`, `onboarding.py`, `demo.py`.
3. **Deterministic Shields & Shims (`~/.local/bin/`)**
   - `cortafuegos.py` + `shell.py`: full Bash parser (quotes, heredocs, `$(...)`, `eval`, `xargs`, `find -exec`, redirections) enforcing `rules.json` + `~/secrets` blocks. `caminos.py` follows each path to `~/secrets` the way the system would open it (braces, globs, symlinks, `cd` and `-C`) and refuses what it can't follow to the end. `largas.py` (written by `scripts/largas.py` from each tool's `--help`) lists every long option, so an abbreviation such as `cp --target-dir` reads as the tool reads it.
   - `guardian.py`: the skill guardian. [SkillSpector](https://github.com/NVIDIA/SkillSpector) (an optional module) scans every skill before an agent gets it. `agentes skill instalar`, which only you run (an agent that tries is refused), puts it in quarantine, scans it and installs only what passes; a skill that fails goes in only by your hand, from your own terminal. `sincronizar` scans new or changed skills before mirroring them to Codex and agy (as links; a skill that must not be reached through a link, such as security-audit, gets its own copy in Codex, renewed when it changes). No agent installs skills, plugins or MCP servers by itself: the firewall (agy), the `execpolicy` rules (Codex) and `permissions.deny` (Claude) block the install commands and the writes where they live.
   - `codex-shim`: scrubs foreign provider tokens by default (`AGENTES_NO_SCRUB=1` opt-out) and enables folder-scoped MCPs dynamically (`-c mcp_servers.<name>.enabled=true`).
   - `figma-puente`: delegates external MCP calls cleanly with scrubbed environment channels.
4. **Optional Modules (`modules/`)**
   - [`modules/gws-cuentas`](modules/gws-cuentas/README.md): automatic folder-based Google account isolation for `gws`, `gcloud`, `gsutil`, `bq`, and `clasp` (MIT). `gcuenta estado` also warns when gcloud keeps logs on disk, and `gcuenta purgar <id>` deletes what the machine keeps of an account you drop.
   - [`modules/graphify-global`](modules/graphify-global/README.md): AST + Markdown code graphs kept strictly outside Drive and without LLM calls.
   - [`modules/skillspector`](modules/skillspector/README.md): installs the guardian's scanner, NVIDIA's SkillSpector (Apache-2.0), pinned and isolated with uv and Python 3.13, outside your `PATH`.
   - [`modules/security-audit`](modules/security-audit/README.md): Cloudflare's security-audit skill (MIT) for Claude Code and Codex, pinned to a commit and passed through the guardian. It never runs by itself: you ask for an audit, and the skill states the cost first.
   - [`modules/rutas-jump`](modules/rutas-jump/README.md): `cd-*` shortcuts to every folder under your Drive roots, regenerated as folders change, plus a local web dashboard (127.0.0.1 only) to browse the tree and copy the command that opens your agent in any folder, and a Chrome extension that does the same from the Google Drive website (Dropbox and OneDrive, experimental): a side panel and a button on the folder's page. The extension talks only to the dashboard on 127.0.0.1 and never runs anything (bash + Node).

**rutas-jump in use** (demo data): the Chrome extension on a Google Drive folder, with its side panel and the button
on the page, and the local dashboard. In both, agy is grey because it is not installed on this machine.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/screenshots/extension-dark.webp">
  <img alt="The rutas-jump Chrome extension on a Google Drive folder: the side panel builds the command that opens Claude Code in that folder, with agy in grey because it is not installed, and the button on the page copies it" src="docs/screenshots/extension-light.webp" width="880">
</picture>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/screenshots/dashboard-dark.webp">
  <img alt="The rutas-jump dashboard on 127.0.0.1: the folder tree of a Drive, each folder with its cd-* alias and a button that copies the command to open Claude Code there; in the sidebar, agy is grey because it is not installed" src="docs/screenshots/dashboard-light.webp" width="880">
</picture>

---

## Design system

harness-jump has its own identity: **Phidi**, a jumping spider that anchors a safety line before it leaps (a jump with
a harness), Lexend and Martian Mono, and a teal palette measured for contrast (AA or better in light and dark) and for
colour blindness. Everything in [`design/`](design/README.md) is generated from code: the tokens (JSON → CSS), the
logo, the favicons, the extension icons, the banners and the CSS components that the rutas-jump dashboard and the
Chrome extension share. Open `design/index.html` to see it live.

---

## Install it with your agent

Open Claude Code, Codex or any coding agent with a terminal on the machine, and tell it:

> Download https://harness-jump.dev/install.md with curl to a temporary folder, read all of it and follow it.
> Interview me before you change anything.

It looks at your system first (the OS, the agents you have, Google Drive or a plain folder, an earlier install), asks
you only what it could not see, shows you the plan with its exact commands, and changes nothing until you say yes. It
backs up what it touches, and it ends with what is left for you, such as your logins. The prompt it follows is
[docs/install-with-an-agent.md](docs/install-with-an-agent.md); if the site does not answer, it is also at
`https://raw.githubusercontent.com/elchamoluso/harness-jump/main/docs/install-with-an-agent.md`.

---

## Quickstart (30 seconds, zero credentials)

```bash
git clone https://github.com/elchamoluso/harness-jump.git ~/dev/harness-jump
cd ~/dev/harness-jump

# 1. Run the offline sandbox demo (no Google Drive or API keys required)
python3 -I bin/agentes demo

# 2. Inspect declarative CLI SurfaceSpecs
python3 -I bin/agentes surfaces

# 3. Install the `agentes` CLI locally and initialize your machine
./install.sh
agentes init --brain-template
agentes doctor
agentes sincronizar
```

### One command

`bootstrap.sh` does the whole install in one go. It clones the repo into `~/dev/harness-jump`, or brings it up to date
with a fast-forward (only if it is clean and on `main`; if not, it stops and touches nothing). It creates
`maquina.conf` with `agentes init` if there is none, runs `install.sh` and the modules you ask for, and writes this
machine's card (`Cerebro/maquinas/<id>.md`) if it is missing. Then it shows what `agentes sincronizar` would change,
applies it if you say yes, and ends with `agentes doctor`. Run it again whenever you like: it updates the clone, installs
again the modules you already have (it keeps them in `~/.config/agentes/modulos`) and leaves your configuration and your
machine card as they are.

```bash
curl -fsSL https://harness-jump.dev/install.sh | bash -s -- --brain-template
```

The site only redirects to `bootstrap.sh` on GitHub (`main`). If it does not answer, put
`https://raw.githubusercontent.com/elchamoluso/harness-jump/main/bootstrap.sh` in the same command.

- `--brain-template` starts your brain (`Cerebro/`) from `templates/brain`. Leave it out if you already have one: it
  never overwrites a file, but it adds the template files your brain lacks.
- `--ensayo` (dry run) says what it would do and changes nothing.
- `--modulos gws-cuentas,graphify-global` adds modules (`skillspector` always goes before `security-audit`).
- `--drive <folder>` takes a local folder instead of Google Drive (see below).
- `--agentes claude,codex`, `--solo-encargos agy` and `--sin-agy ClientA,ClientB` choose the agents and how agy comes
  in ([One harness, three agents](#one-harness-three-agents)). They go into a new `maquina.conf`: if there is one
  already, it is left as it is, and the installer says which lines to change.
- `--si` applies the agents' rules without asking. With no terminal to ask in, it shows them and leaves them for you.
- `bash bootstrap.sh --ayuda` lists every option. To read it before running it, save it with `curl -o` first.

### Updating

One command, in your terminal:

```bash
agentes actualizar
```

It brings what is new on GitHub into your clone (only as a fast-forward, and only if the clone is clean and on
`main`; if not, it stops and touches nothing), says what changes, and runs the new `bootstrap.sh` again with the
modules this machine already has. If rutas-jump's panel server was running, it comes back with the new code. When
there is nothing new and the last install finished, it does nothing. `--ensayo` says what it would do, `--si` applies
the agents' rules without asking, and `--modulos` adds modules. Installed with pipx? Then it is
`pipx upgrade harness-jump`.

### Install it as a package

`install.sh` links the clone's `bin/agentes` into `~/.local/bin`. If you would rather not keep a clone, install the
package with [pipx](https://pipx.pypa.io/), which keeps it in an environment of its own:

```bash
pipx install git+https://github.com/elchamoluso/harness-jump.git     # or «pipx install .» from a clone
agentes init --brain-template
```

The package has no dependencies (standard library only, Python 3.9+) and carries its templates and shims inside.
Managing Codex's `~/.codex/config.toml` needs Python 3.11+ (`tomllib`); on 3.9 and 3.10 the rest works, and
`agentes sincronizar` and `agentes doctor` say that file was left alone.
Like `python3 -I bin/agentes`, the `agentes` command pipx makes never imports anything from the folder you run it
in, which is often a Drive folder, or from your `PYTHONPATH`: it is a small shell launcher (`bin/agentes-paquete`)
that starts the package's Python with `-I`. If you call the module directly, keep the `-I`: `python3 -I -m agentes`.
The optional modules (`modules/`) install from a clone, with their own `install.sh`.

### Without Google Drive

Google Drive is where the brain lives on the author's machines, not a requirement. `agentes init --drive <folder>`
takes any local folder: when it has no Google Drive layout in it (no `SharedDrives` or `MyDrive`), its subfolders are
your projects and the brain goes in `<folder>/Cerebro`. With `--brain-template`, it starts from `templates/brain`.

```bash
agentes init --drive ~/work --brain-template     # ~/work/Cerebro, and ~/work/<project> for each project
```

---

## Key Commands

| Command | Purpose |
|---|---|
| `agentes demo` | Runs a 10-check offline verification in a temporary sandbox |
| `agentes init [--drive PATH] [--agentes A,B] [--solo-encargos agy] [--sin-agy P,Q] [--brain-template]` | Creates `~/.config/agentes/maquina.conf` and optionally bootstraps `Cerebro/`. `PATH` can be a Google Drive mount or any local folder. It refuses a combination of agents `maquina.conf` would reject, and writes nothing then |
| `agentes doctor [--json]` | Checks the install on this machine: every failure and warning says what to run to fix it, and it warns when a CLI's version is not one the kit was tested with, and when an agent's credential file is not yours alone (it looks at the permissions, never at the contents, and changes nothing) |
| `agentes actualizar [--ensayo] [--si] [--modulos A,B]` | Updates harness-jump with one command: a fast-forward of the clone from GitHub (it stops if the clone has changes of yours), what changed, and the install again with this machine's modules |
| `agentes surfaces [--json]` | Prints the declarative `SurfaceSpec` matrix across supported CLIs |
| `agentes validar [path] [--surface S] [--strict] [--arreglar]` | Validates hooks, skills, in-memory Python scripts, refs, and `sub_agents/*/AGENT.md`; checks that no CLI silently truncates the `AGENTS.md` it always loads (agy per file at 24,000 bytes, Codex on the whole cascade) and that none is empty; warns about anything shaped like a secret in the files the harness loads or keeps as memory. `--arreglar` adds a line to the root `AGENTS.md` for each skill with no clear trigger, showing the diff |
| `agentes ledger [--last N] [--kind K] [--summary]` | Queries the JSONL execution, firewall, sync, and eval ledger |
| `agentes eval [suite] [--harness DIR] [--rollouts N]` | Runs decoupled behavioral evals (`None` on technical errors) with baseline comparison |
| `agentes reflexionar [--harness DIR] [--eval-suite S] [--mode isolated\|sequential] [--aplicar]` | Runs *Propose → Probe → Compose*: a proposal is adopted only when the eval suite measures an improvement (no suite, no adoption), and each run goes to the project's `EXPERIENCE.md` with what was measured and at most one lesson (cue, lesson, evidence, confidence) or `NO_ENTRY`, plus an index of the adopted lessons. Exits 1 when there was something to try and nothing improved. Proposals are probed one after another (`isolated`, formerly called `parallel`); when two or more win alone, they are also measured together and adopted together only if the mix beats the best one, otherwise only the best is adopted. A memory note updates `MEMORY.md` inside the sandbox too, so what is adopted is exactly what was measured |
| `agentes [contexto] [path] [--json]` | Shows resolved project, Drive cascade, memory, handoffs, and MCP status |
| `agentes sincronizar [--ensayo\|--diff]` | Atomically compiles global instructions, hooks, rules, and curated skills; `--diff` shows the text that would change, without writing |
| `agentes skill escanear\|instalar <origin> [--skill N] [--ruta P] [--ref R] [--llm]` | Copies a skill (a local folder or an `https://` git repo) to a quarantine, scans it with SkillSpector and says what it found; `instalar` installs it if it passes, for Claude, Codex and agy. Exit 0 safe, 1 caution (installed), 3 blocked, 2 error. `instalar` is only for you (an agent is refused), and `--forzar` only in your own terminal |
| `agentes skill revisar [names] [--informe F]` · `aceptar <name>` · `quitar <name>` · `reglas` | Scans the skills already installed (Claude's, its plugins', Codex's and agy's) · lets one that failed pass, by your hand · removes one the guardian installed, from Claude, Codex and agy (you only) · prints the guardian's `permissions.deny` for a `settings.json` you keep by hand |
| `agentes revisar [--proyecto P]` | Audits the entire Drive for missing `AGENTS.md`, broken links, stray handoffs, or invalid skills/subagents |
| `agentes iniciar <path>` | Bootstraps a working folder with draft `AGENTS.md` + `CLAUDE.md` pointer |
| `agentes mantener [--ensayo]` | Runs periodic maintenance (drafts, pointers, `handoffs.md`, backups) |
| `agentes env-exec [--channel CH] -- <cmd...>` | Executes a subprocess with host secrets scrubbed |

### Codex's sandbox

`agentes sincronizar` sets a few keys in Codex's global `~/.codex/config.toml` (how far up it reads `AGENTS.md`, the
fallback file name, the project root markers, Codex's own memories off, and the MCP servers of your catalog) and leaves
everything else alone. **By default it does not touch Codex's sandbox.** Where Codex's write sandbox cannot run (on a
Google Drive FUSE mount it may not even start), you can turn it off for that machine with `sandbox_codex|apagar` in
`~/.config/agentes/maquina.conf`: `sincronizar` then sets `sandbox_mode = "danger-full-access"`, and Codex runs
commands with no sandbox, guarded only by the kit's `execpolicy` rules and its hook.

All of this needs Python 3.11 or later, which brings `tomllib`. On Python 3.9 and 3.10 `sincronizar` leaves
`config.toml` untouched (so neither `sandbox_codex|apagar` nor the MCP servers reach Codex) and prints a `⚠ Codex:` line
saying so; `doctor` warns too.

### Claude settings kept in Google Drive

When `~/.claude/settings.json` lives in Google Drive (a symlink, as on the author's Mac), the kit never writes it.
`sincronizar` and `doctor` say what is missing, and you add it by hand once: the `SessionStart` hook
(`agentes hook claude`), the setting that makes Claude read `AGENTS.md`, and the guardian's `permissions.deny`
rules, which `agentes skill reglas` prints.

---

## Testing

```bash
# Core test suite (unit & integration tests in isolated temp dirs; bootstrap.sh in a temporary HOME, too)
bash tests/ejecutar.sh

# Optional module suites
bash modules/gws-cuentas/tests/resolver.sh && bash modules/gws-cuentas/tests/shim.sh && bash modules/gws-cuentas/tests/gcuenta.sh && bash modules/gws-cuentas/tests/alias.sh
bash modules/graphify-global/tests/resolver.sh && bash modules/graphify-global/tests/shim.sh
bash modules/rutas-jump/tests/ejecutar.sh   # every rutas-jump suite, the Chrome extension included; needs node
bash modules/skillspector/tests/ejecutar.sh # the guardian's scanner: install.sh with a fake uv, the real one if installed
bash modules/security-audit/tests/ejecutar.sh # fake agentes, git and node; then the real guardian, if SkillSpector is installed

# The package: build it, install it in a clean environment and use it like a newcomer (needs network for the build)
python3 -m build --outdir dist . && python3 -m venv /tmp/hj && /tmp/hj/bin/pip install dist/*.whl
bash tests/paquete.sh /tmp/hj/bin/agentes
```

---

## License & inspiration

harness-jump is released under the [MIT License](LICENSE).

Its declarative surface specs, atomic completion marks, evaluation that returns `None` instead of `0` on a technical
error, and the *Propose → Probe → Compose* reflection loop are inspired by Google Research's
[`harness2`](https://github.com/google-research/harness2) ([arXiv:2610.14224](https://arxiv.org/abs/2610.14224)) and
[`veriharness`](https://github.com/google-research/veriharness) ([arXiv:2610.00972](https://arxiv.org/abs/2610.00972)).
harness-jump is not affiliated with Google. [docs/benchmark-vs-google.md](docs/benchmark-vs-google.md) compares it with
harness2.

### Third-party notices

A few small portions of three files are derived from harness2's code, at commit `6868817` (Copyright 2026 Google LLC,
Apache License 2.0):

| File | Derived portion | From |
|---|---|---|
| `lib/agentes/runmark.py` | The completion mark and the fingerprints it records | `harness2/core/runmark.py` |
| `lib/agentes/surface.py` | The `SurfaceSpec` fields and `normalize_rel` | `harness2/core/tree.py`, `harness2/substrate/codex.py` |
| `lib/agentes/envguard.py` | `SCRUB_ENV` and the signature of `scrub_env` | `harness2/config.py` |

Those portions remain under the Apache License 2.0: its text, and what was taken and changed in each file, are in
[third_party/harness2/](third_party/harness2/). Each file also says so in its header. Everything else, including the
changes to those files, is under the MIT License.
