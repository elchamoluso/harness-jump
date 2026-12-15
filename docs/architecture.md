# Multi-Agent Harness Architecture on Google Drive

*English · [Español](architecture.es.md) · [Português](architecture.pt-PT.md)*

> **In 30 seconds:** Your AI agent (Claude Code, OpenAI Codex or Antigravity `agy`) is only the engine. This harness
> is the **portable office**: your rules, your memory, your projects, your tools and your safety brakes live organised
> on Google Drive and connect in seconds to any new computer through a lightweight kit with zero external dependencies.

---

## 1. What problem does this harness solve?

When you work with several coding and productivity agents (Claude Code, Codex and `agy`) across multiple machines
(Linux, macOS, ChromeOS) and dozens of folders/projects:

1. **Each agent reads differently:** Claude looks for `CLAUDE.md`, Codex truncates `AGENTS.md` at 32 KiB by default,
   and `agy` cuts off at 24 KB and does not walk up folders without `git`.
2. **Context fragments across machines:** when you switch computers you lose rules, memory from past sessions, open
   handoffs and MCP configuration.
3. **Google Drive is not a `git` repo:** writing agent configuration files (`.claude/`, `.gemini/`, `graphify-out/`)
   inside Drive pollutes shared drives with clients or teammates.
4. **Real operational risks:** without deterministic shields, an agent can send a real email without review, run
   `git push` without permission, read local secrets (`~/secrets`) or use the wrong Google account in a client project.

**The harness's solution:** cleanly separate **what travels in the cloud** (rules, memory, MCP catalog, project map)
from **what runs locally** (per-CLI adapters, hooks, shims and firewalls), ensuring that all three agents see the exact
same thing in any folder.

---

## 2. Overview map of the 4 layers

```mermaid
flowchart TB
    subgraph CLOUD["LAYER 1 · THE CLOUD · Google Drive (travels with you to any PC)"]
        direction LR
        CEREBRO["Cerebro Drive\n(Control Plane)\n• AGENTS.md (global rules)\n• proyectos.json (map)\n• mcp.json (MCP catalog)\n• maquinas/*.md (machine cards)\n• memoria/ + handoffs.md"]
        PROJS["Project Drives\n(SharedDrives per project)\n• cascading AGENTS.md\n• memoria/ + handoffs/\n• satellite drives @Proyecto"]
        PERSONAL["My Drive (Personal)\n• AGENTS.md\n• personal memoria/\n• isolated silos"]
    end

    subgraph LOCAL["LAYER 2 · THE LOCAL ENGINE · Minimal install per PC"]
        direction LR
        CONF["~/.config/agentes/\nmaquina.conf\n(machine ID + Drive mount)"]
        AG["harness-jump (Core)<br/>Python 3.9+ · standard library · 0 deps<br/>• sincronizar / hook / revisar / validar<br/>• eval / reflexionar / ledger / demo"]
        GWS["gws-cuentas (Optional · MIT)\nBash\n• 1 Google account per folder\n• 000 traps + CDP browser"]
        GRAF["graphify-global (Optional)\nBash · no LLM\n• AST (40 languages) + .md outside Drive\n• cross-project global graph"]
        RUTAS["rutas-jump (Optional · MIT)\nBash + Node\n• cd-* shortcuts to every folder\n• local dashboard 127.0.0.1:7777"]
        SKS["skillspector (Optional)\nPython 3.13 · uv\n• scans every skill before\n  installing or distributing it"]
        SAU["security-audit (Optional · MIT)\nCloudflare skill · Node 18+\n• security audit of a repo\n• pinned and vetted by the guardian"]
    end

    subgraph SHIELDS["LAYER 3 · SHIELDS AND BRIDGES · Deterministic control"]
        direction LR
        FW["Unified firewall\n• PreToolUse in agy (Bash parser in shell.py)\n• execpolicy in Codex (agentes.rules)\n• deny/ask in Claude\n• blocks ~/secrets, logins, git push and direct sending"]
        SHIMS["Shims in ~/.local/bin\n• cuenta-shim (gws / gcloud / clasp)\n• codex-shim (per-folder MCP)\n• graphify-shim (blocks LLM)\n• figma-puente (agy → Codex/Claude)"]
    end

    subgraph AGENTS["LAYER 4 · THE OPERATORS · Same mind, 3 engines"]
        direction LR
        CLAUDE["Claude Code\n• CLAUDE.md pointer\n• symlinked memory\n• per-folder MCP (--scope local)"]
        CODEX["OpenAI Codex\n• project_root_markers\n• config.toml (256 KiB) + rules\n• MCP enabled via shim"]
        AGY["Antigravity (agy)\n• multi-chunk 45K hook\n• curated skills (quota)\n• PreToolUse firewall"]
    end

    CEREBRO -->|"agentes sincronizar"| AG
    PROJS & PERSONAL <-->|"cascading read + live memory"| AG
    CONF --> AG
    SKS --> AG
    SAU --> SKS
    AG --> FW
    GWS & GRAF & AG --> SHIMS
    FW & SHIMS --> CLAUDE & CODEX & AGY
```

---

## 3. Session lifecycle (< 1 second on start)

```mermaid
sequenceDiagram
    actor U as User (on any PC)
    participant A as Agent (Claude / Codex / agy)
    participant H as Hook SessionStart (agentes + gcuenta + grafo)
    participant D as Google Drive (Cerebro + Project)
    participant S as Shims and Firewalls

    U->>A: Opens the agent in a working folder
    A->>H: Fires SessionStart (offline, zero network latency)
    H->>D: Resolves Project + AGENTS.md Cascade + Memory + Handoffs
    H-->>A: Injects machine, Google account, graph, rules, memory and handoffs
    U->>A: Requests a task
    A->>S: Attempts to run command (gws, git, graphify, bash…)
    alt Safe action within scope
        S-->>A: Picks the folder's Google account / local graph and runs
    else Forbidden or sensitive action (email without --draft, ~/secrets, login, git push)
        S-->>A: BLOCKS (deny/forbidden) or ASKS FOR HUMAN CONFIRMATION
    end
    A->>D: Updates memory / handoff / AGENTS.md per protocol
```

---

## 4. Strict boundary: Google Drive vs. Local Machine

One of the central architectural decisions is **not to pollute Google Drive** with executable files, caches or local
agent configurations.

```mermaid
flowchart LR
    subgraph DRIVE["ON GOOGLE DRIVE (synced across machines and shared)"]
        D1["AGENTS.md (instruction cascade)"]
        D2["CLAUDE.md ('@AGENTS.md' pointer)"]
        D3["memoria/MEMORY.md + notes + handoffs/"]
        D4["Cerebro/proyectos.json + mcp.json + maquinas/*.md"]
        D5["_agentes/*.md (extended documentation)"]
    end

    subgraph LOCAL_ONLY["LOCAL ONLY (never touches Drive)"]
        L1["~/.config/agentes/maquina.conf and mcp-codex.tsv"]
        L2["~/.claude/ (settings.json, memory symlinks)"]
        L3["~/.codex/ (config.toml, hooks.json, rules/agentes.rules, skills/)"]
        L4["~/.gemini/ (config/hooks.json, mcp_config.json, skills-agy/)"]
        L5["~/.local/share/graphify-global/ (AST graphs of Drive folders)"]
        L6["~/.config/gws-<id>, gcloud-<id>, clasp-<id> (secrets and tokens)"]
        L7["~/secrets (blocked by firewall)"]
    end

    DRIVE -. "Reads and syncs to local" .-> LOCAL_ONLY
    LOCAL_ONLY -- "FORBIDDEN to write executables or caches on Drive" x--x DRIVE
```

---

## 5. Multi-CLI parity matrix (Claude Code vs. Codex vs. agy)

| Capability | Claude Code | OpenAI Codex | Antigravity (`agy`) | How the harness equalises them |
|---|---|---|---|---|
| **Folder rules file** | Reads `CLAUDE.md` by default (ignores `AGENTS.md` unless configured) | Reads `AGENTS.md` | Reads `AGENTS.md` (cut off at **24 KB**) | `CLAUDE.md` is a `@AGENTS.md` pointer; `instructionFiles = "claude-md-and-agents-md"` in Claude |
| **Upward cascade** | Walks up automatically via pointers | Walks up to `project_root_markers` | **Does not walk up without a `git` repo** | `codex` uses `memoria/MEMORY.md` markers; for `agy`, the hook injects the full cascade in chunks of **45,000 chars** |
| **Rules context limit** | 4 MiB per file (10K chars in hook) | **32 KiB** silent truncation by default | **24,000 bytes** per file; ~48K per hook message | `agentes` raises Codex's `project_doc_max_bytes` to **256 KiB** and splits messages into chunks in `agy` |
| **Per-project memory** | Native per folder (`~/.claude/projects/.../memory`) | Own (can be disabled) | Own, isolated | In Claude, creates a symlink to `<Proyecto>/memoria/`; in Codex, sets `features.memories = false` and injects via hook; in `agy`, injects via hook |
| **MCP catalog** | Per-folder registration (`--scope local`) | Global `config.toml` + flags | Global `mcp_config.json` (no `.agents/` on Drive) | `mcp.json` in Cerebro → Claude registers by path; `codex-shim` enables with `-c`; `agy` receives the active list in the hook and shortens names (`nombre_agy`) |
| **Global skills** | All global + project skills | `~/.codex/skills/` | Fixed quota + requires `name:` in frontmatter | `instalar.py` curates `~/.local/share/agentes/skills-agy/`, adds missing `name:` fields and excludes incompatible plugins; the guardian (`guardian.py`, with SkillSpector) scans new or changed skills before distributing them to Codex and agy, and those that fail are left out; Codex receives them via links, except `security-audit`, which is copied (`codex.COPIAS`) and refreshed by its fingerprint; installing or removing one (`agentes skill instalar\|quitar`) is done only by the user |
| **Command firewall** | Native `deny` / `ask`, with the guardian's rules (`agentes skill reglas`) | `execpolicy` (`agentes.rules`) | `PreToolUse` hook (`cortafuegos.py`) | Unified rules in Python; `shell.py` parses real Bash in `agy` and blocks even when running under relaxed permissions |

### 5.1 Which agents the kit sets up

- **No agent is required, not even Claude Code:** each one receives a setup only if allowed (`agentes|…` in
  `maquina.conf`; by default, all three) and installed. This is decided by `instalar.aqui(agente, maquina)`: Claude Code
  by `claude.binario()`, on `PATH` or where its installers put it (`~/.local/bin`, `~/.claude/local` and npm's
  folders), because the timer runs with a short `PATH`; agy by its binary on `PATH` or its folder
  (`~/.gemini/antigravity-cli`); Codex by `codex.real()`, not counting its shim. The same check is used by
  `generar.planear()` and `al_dia()` (the rules), `instalar.planear()` (hooks, skills, MCP), skill distribution,
  Claude's MCP registration and `doctor`. An agent that is allowed but not present receives nothing (not even its
  rules, so `~/.gemini` or `~/.codex` is not created), `doctor` notes it as `info`, and the next sync sets it up once
  it appears. `doctor` reports a failure only when none of the allowed agents is installed.
- **The three ways for agy:**
  - no agy;
  - on its own: rules (`plantillas/agente-agy.md`), hooks with the firewall, curated skills and MCP servers from the
    catalog;
  - as Claude's executor (`solo_encargos|agy`, which requires `claude` in `agentes|`): only its rules
    (`plantillas/agente-agy-encargos.md`, a short block) and its hooks. The firewall denies everything outside jobs from
    the agy plugin and, inside them, MCP tools. `doctor` warns if the plugin is missing (`instalar.plugin_agy()`).
- **figma-puente**, only if the catalog (`Cerebro/mcp.json`) gives Figma to Codex or Claude, which are the ones it hands
  off to (`instalar.figma_por_puente()`). Then the Figma section (`plantillas/agente-agy-figma.md`) is appended to agy's
  rules, producing the exact same text as the earlier single-piece template. If the catalog exists but cannot be read,
  it stays as it was: a Drive outage does not change the rules.
- **Chosen at install time:** `agentes init --agentes … --solo-encargos agy --sin-agy …` and the same options in
  `bootstrap.sh`. They go into a new `maquina.conf`; if one already exists, they leave it untouched and say so. A
  combination that `maquina.conf` would reject (`maquina.errores_de_agentes()`) is not written.
- **The timer** (`agentes mantener` every 2 h) runs on launchd (macOS) or user systemd (Linux). Without either
  (`instalar.temporizador_posible()`), `doctor` warns: use cron or run `agentes sincronizar` by hand.

---

## 6. Inventory of components and modules

### 6.1 Control Plane (`Cerebro/`)

| File | Role in the system |
|---|---|
| `AGENTS.md` | Global constitution of the system (~16 KB): protocols for folders, memory, handoffs, Google accounts, graphs and prohibitions. |
| `proyectos.json` | Master registry of drives, local repos (`locales`), delegated memory (`"@Proyecto"`), isolated `silos`, preserved paths and patterns for working vs. material folders. |
| `mcp.json` | Declarative catalog of MCP servers with glob-based `alcance` (`X/**`, `X`, `*`), `excepto`, `registrar`, `despues` and `nombre_agy`. |
| `maquinas/<id>.md` | Auto-generated machine card + hand-written notes for each computer (Drive paths, Google accounts per folder, allowed agents, kits). |
| `handoffs.md` | Aggregated, auto-generated index of open handoffs across projects. |
| `memoria/` | `MEMORY.md` index (<17 KB) and atomic notes on how the system itself works. The notes that only apply to one machine are indexed in `MEMORY-<id>.md`, which only that machine loads. |

### 6.2 Core Engine (`lib/agentes/` and `bin/`, zero dependencies)

| Group | Modules | Responsibility |
|---|---|---|
| **Identity, Surfaces and Map** | `maquina.py`, `ficha.py`, `proyectos.py`, `surface.py`, `util.py`, `toml_simple.py` | Detects the machine, Drive mounts (Linux/ChromeOS/macOS NFC-NFD), project map, declarative `SurfaceSpec` registry (`claude`, `codex`, `agy`) and zero-dependency TOML parser. |
| **Context, Instructions and Atomicity** | `instrucciones.py`, `contexto.py`, `generar.py`, `hook.py`, `comparar.py`, `runmark.py` | Computes the `AGENTS.md` cascade, compact `ContextTree.layout`, compiles global rules, injects `sub_agents/`, runs `SessionStart` and guarantees atomic writes + SHA-256 (`tree_fingerprint`). |
| **Memory, Validation and Maintenance** | `memoria.py`, `iniciar.py`, `revisar.py`, `validar.py`, `mantener.py`, `doctor.py`, `versiones.py` | Links memories (with `harness_fingerprint`), audits Drive (`revisar`), validates hooks/skills/scripts/subagents (`validar.py`), runs scheduled tasks and daily backups; `doctor` warns about CLI versions that have not been tested (`versiones.py`). |
| **Multi-CLI Adaptation, MCP and Onboarding** | `claude.py`, `codex.py`, `instalar.py`, `mcp.py`, `onboarding.py`, `demo.py`, `cli.py`, `actualizar.py`, and `bootstrap.sh` at the root | Adapts `settings.json`, `config.toml`, curated skills, MCP catalog, `agentes init` wizard, `agentes demo` (10 offline checks) and unified CLI. `bootstrap.sh` is the one-command installer: clones or updates the clone (fast-forward only, clean and on its branch), runs `agentes init` if `maquina.conf` is missing, `install.sh`, the requested modules, the machine card if missing, `sincronizar --ensayo` and, with permission, `sincronizar`, and `doctor`. It records the modules it installs in `~/.config/agentes/modulos` (re-running installs them again) and, on completion, the installed commit in `~/.config/agentes/instalado`. `agentes actualizar` (`actualizar.py`) fetches updates via fast-forward, reports what changed and re-runs the new `bootstrap.sh` from the clone; when nothing is new and the last installation completed, it does nothing. |
| **Security, Traceability and Harnessing** | `reglas.py`, `cortafuegos.py`, `procesos.py`, `sin_agy.py`, `guardian.py`, `caminos.py`, `shell.py`, `largas.py`, `envguard.py`, `secretos.py`, `ledger.py`, `evaluar.py`, `reflexionar.py` | Full Bash parser (`shell.py`), `PreToolUse` + `rules.json`, resolution of every path toward `~/secrets` as the OS would open it, refusing on doubt (`caminos.py`), `scrub_env`, redaction of secrets in what is written or displayed (`secretos.py`), `ledger.jsonl`, `agentes eval` (`None` on technical error) and `agentes reflexionar` (*Propose → Probe → Compose* + `EXPERIENCE.md`). The skill guardian (`guardian.py`): scans every skill with SkillSpector before installing or distributing it, and no agent installs skills, plugins or MCP servers on its own |
| **Package** | `__init__.py`, `__main__.py` | `KIT` (the clone, or the copy shipped in the wheel) and the version; `python3 -I -m agentes`. |
| **Binaries / Shims** | `bin/agentes`, `bin/codex-shim`, `bin/figma-puente` | CLI entry point, foreign key scrubbing + dynamic MCP in Codex and external-tool bridge with a scrubbed environment. |

### 6.3 Optional ecosystem modules

| Module | Language | What it brings to the harness | Current OSS status |
|---|---|---|---|
| **`gws-cuentas`** | Bash | Automatic per-folder Google multi-account isolation (`gws`, `gcloud`, `gsutil`, `bq`, `clasp`), `000` traps, blocking of email sends without `--draft` and shared CDP browser (`127.0.0.1:9300`). `gcuenta estado` warns if gcloud keeps logs on disk, and `gcuenta purgar <id>` deletes what the machine keeps for an account (user only). | Included in `modules/gws-cuentas/` (MIT), 0 personal refs; standalone repo retired |
| **`graphify-global`** | Bash | AST graphs (tree-sitter, ~40 languages) + `.md` structure kept outside Drive and with no LLM calls; cross-project global graph. | Included in `modules/graphify-global/`, 0 personal refs |
| **`agy-plugin-cc`** | Claude Plugin | Supervised delegation from Claude Code → `agy` with a scope contract (`alcance.json`). | Public (`elchamoluso/agy-plugin-cc`) |
| **`rutas-jump`** | Bash + Node (pre-built UI) + MV3 extension | `cd-*` shortcuts generated from Drive roots, self-regenerating, local dashboard on `127.0.0.1:7777` and the Chrome extension (side panel and button on the Google Drive web UI; Dropbox and OneDrive, experimental), which finds the local copy of the open folder (`/api/ext/*`, `resolver.js`) and copies the agent command. Never executes anything. | Included in `modules/rutas-jump/` with its history (`git subtree`), MIT; standalone repo retired |
| **`skillspector`** | Python 3.13 (uv) | The guardian's scanner: NVIDIA's SkillSpector, version-pinned and in its own environment, outside `PATH` (`~/.local/share/agentes/bin/skillspector`). Without it there is no guardian and `agentes doctor` warns about it. | Included in `modules/skillspector/` (Apache-2.0 for the scanner; MIT for the module) |
| **`security-audit`** | Skill (Markdown + Node 18+) | Cloudflare's security-audit skill for Claude Code and Codex (not for agy), pinned to a commit (`COMMIT`). `install.sh` installs it with `agentes skill instalar` (run by the user): quarantine, scan and copy with symlinks resolved; Codex gets its own copy. Never runs on its own. | Included in `modules/security-audit/` (MIT); the skill is not copied into the repo: it is fetched from GitHub at the pinned commit |

### 6.4 The identity: the design system (`design/`)

The brand (Phidi, the jumping spider), the tokens (`tokens/harness-jump.json` → layered CSS), the fonts (Lexend and
Martian Mono, OFL), the logos, favicons, icons and banners, and the CSS components. Everything is generated from code
(`design/build/`, standard library only plus Chrome for rasterising) and `tests/test_design.py` checks that generated
files are up to date. It is used by the rutas-jump dashboard (the tokens, when building the bundle) and the extension
(a copy placed by `modules/rutas-jump/marca-extension.sh`).

---

## 7. MIT Sanitisation Audit (Completed in Phases A–D)

Extracting into its own repository removed all **64 personal references** found in the initial audit:

| Category | Original count | Transformation applied in `harness-jump` (MIT) |
|---|---:|---|
| **1. Business rules in code** | 2 rules (6 lines) | Rules specific to an internal messaging channel were extracted to configurable `Cerebro/rules.json` (with safe generic defaults: `git push`, `gws/gcloud/clasp login`, `gmail ... send`). |
| **2. execpolicy self-test** | 2 lines | `codex.py` validates `codex execpolicy check` against a generic rule from the catalog (`gws auth login`). |
| **3. Bridge server list** | 2 lines | `bin/figma-puente` reads account-specific Figma servers from configuration or the `FIGMA_PUENTE_SERVERS` variable, using `envguard.scrub_env()`. |
| **4. Example configs and templates** | 28 lines | Replaced with 100% generic `config/proyectos.json` and `templates/brain/` (`Workspace/ClientA`, `Study`, `Personal`). |
| **5. Comments, docstrings and tests** | ~30 lines | Rewritten to neutral terminology (`ClientA`, `ClientBeta`, `ClientGamma`, `workstation-a`), verified with a scan before publication. |
