# harness-jump and harness2: feature comparison

*English · [Español](benchmark-vs-google.es.md) · [Português](benchmark-vs-google.pt-PT.md)*

This document compares **harness-jump v0.1.0** (this repository) with **[google-research/harness2](https://github.com/google-research/harness2)**
at commit `6868817`, read as text on 12 Dec 2026.

**No affiliation.** harness-jump is a personal project and has no relationship with Google or Google Research. harness2
belongs to Google LLC under the Apache-2.0 licence. Parts of three files in harness-jump are derived from harness2 and
remain under its licence. They are detailed in [`third_party/harness2/README.md`](../third_party/harness2/README.md).

**What each one is.** They do not solve the same problem:

- **harness2** ([arXiv:2610.14224](https://arxiv.org/abs/2610.14224)) improves an agent's harness for each task of a
  benchmark. One model proposes changes and they are tested with rollouts of real agents. Another model picks the best
  output without knowing which candidate produced it, and the tree that produced it is adopted. It is built for
  evaluation (JobBench, LAB, WorkBuddy-Bench) and needs Python 3.12 or 3.13.
- **harness-jump** distributes the same instructions, the same memory and the same rules across Claude Code, agy and
  Codex, on multiple machines and projects, from a cascade of `AGENTS.md` files. Its improvement loop is small and
  deterministic. It runs on Python 3.9 or later, with zero dependencies.

There are no grades or scores. An earlier version of this document had them, but they were the author's own judgement,
with no reproducible method. Now there is a feature table, with the file where each feature lives.

---

## Feature table

**yes** = does it · **partial** = does it in part (explained) · **no** = does not do it.

| Feature | harness-jump | harness2 |
|---|---|---|
| Cascading instructions per folder | **yes**: one `AGENTS.md` per level, with `CLAUDE.md` as a pointer (`generar.py`, `hook.py`) | **partial**: one `AGENTS.md` per harness tree, for a single task |
| Cap on always-loaded text | **yes**: checks it and warns. agy cuts each file at 24,000 bytes. For Codex it checks the sum of the cascade: 32 KiB by default, and `sincronizar` raises `project_doc_max_bytes` to 256 KiB (`validar.check_always_on`, `codex.py`) | **yes**: caps it at 8,000 for Codex, because `AGENTS.md` goes in full on every turn and Codex cuts it at 32,768 bytes (`substrate/codex.py:39-46`) |
| A trigger for every skill | **yes**: `agentes validar` checks it, and `--arreglar` adds a line to `AGENTS.md` for each skill that lacks one, without exceeding the cap and showing the diff (`validar.arreglar_triggers`; the idea comes from harness2) | **yes**: repairs it automatically, without exceeding the cap (`core/tree.py:192-213`) |
| Shell command firewall | **partial**: in agy, a Bash parser reviews every command before running it (`shell.py`, `cortafuegos.py`, `PreToolUse` hook). In Codex, `execpolicy` rules validated with `codex execpolicy check` and a hook. Claude Code uses its own permissions | **no**, it does not ship one. A harness can carry its own hooks, which are validated (`substrate/codex.py:58-59`). In opencode it restricts which folders can be read outside the workspace (`substrate/opencode.py:277-285`). Its README warns that the executor has unrestricted network access (`README.md:166-171`) |
| Codex sandbox | **respects it** by default. It is turned off only on machines that ask for it (`sandbox_codex\|apagar`), leaving the `execpolicy` rules and the hook in place | **turns it off** always: `--dangerously-bypass-approvals-and-sandbox` (`substrate/codex.py:166`) |
| Sensitive environment variables | **yes**: `agentes env-exec` strips them before launching a tool (`envguard.py`, derived from harness2). `figma-puente` uses it. `codex-shim` has its own list in bash, which must be kept in sync | **yes**: `scrub_env` (`config.py`) |
| Cross-session memory | **yes**: two levels (system and per-project), a `MEMORY.md` index and `handoffs/` (`memoria.py`) | **partial**: a library of adopted harnesses per domain, with its `INDEX.md` (`core/library.py:15-24`) |
| Secret filter before writing | **yes**: redacts keys and tokens with known formats in the ledger, the reflector and `EXPERIENCE.md`, and `agentes validar` warns if it finds one (`secretos.py`) | **no**: does not scan for secrets in what it writes. What it checks, before context reaches a model, is that it does not contain the benchmark answer files (`assert_no_leak_paths`, `core/context.py:399-400`). API keys are stripped from the environment (`scrub_env`) |
| Improvement proposals | **partial**: templates, one memory note per signal from the ledger, evals, validation or handoffs (`reflexionar.proponer`). No model proposes changes | **yes**: written by a model (`core/proposer.py`, `core/recursion.py`) |
| Testing each proposal | **partial**: in a copy of the harness, with static validation and a deterministic suite (firewall, hook and validation). Runs no agent | **yes**: agent rollouts on the task, in parallel (`core/recursion.py:314-351`) |
| When a proposal is adopted | **only if the suite measures an improvement**. Everything else stays as «sin efecto observado», «empeora», «sin medir» or «descartada» (`reflexionar._evaluar_sandbox`) | when a model picks its output as the best of the final outputs, without knowing which candidate produced each one (`core/selection.py`) |
| Modes | `isolated` (each proposal alone against the baseline) and `sequential` (each on top of already adopted ones). Both run one after another. `parallel`, the previous name, is now an alias for `isolated` | `parallel`, breadth-first: k general candidates and k domain candidates, and k compositions with the same evidence. `sequential`, depth-first: k steps of proposing, probing and composing, one on top of another (`README.md:141-158`, `core/recursion.py`) |
| Experience log | **yes**: each run goes to `EXPERIENCE.md`, with what was measured and at most one lesson (cue, lesson, evidence and confidence) or `NO_ENTRY`, plus a lesson index at the top (`reflexionar.py`). The idea and schema come from harness2, but the wording is original | **yes**: for each component that changed, a verdict read from the trajectories (*helped*, *hurt*, *no observed effect* or *confounded*), and at most one lesson with the same schema, or `NO_ENTRY`. Saved alongside the adopted tree (`core/prompts.py:1122-1160`, `core/library.py:15-24`) |
| Evaluation | **yes**: `agentes eval`, with deterministic tasks and an optional external judge (`judge_cmd`). A technical failure counts as `None`, never as 0. Supports multiple rollouts and `--compare`. Tasks run sequentially (`evaluar.py`) | **yes**: the judge scores an agent's output, and a judge failure is `None`, never 0 (`core/judge.py:17`) |
| Declarative surfaces (`SurfaceSpec`) | **yes**: claude, agy and codex (`surface.py`; the fields are derived from harness2) | **yes**: codex and opencode (`substrate/codex.py`, `substrate/opencode.py`) |
| Multiple machines and projects | **yes**: one `maquina.conf` per machine and Google Drive paths on ChromeOS and macOS. Normalises names to NFC. `agentes init --drive` also accepts a local folder, without Google Drive (`maquina.py`, `onboarding.py`) | **no**: not its purpose |
| Per-folder MCP | **yes**: an `mcp.json` catalog scoped by folders, adapted to all three CLIs (`nombre_agy` shortens long names for agy) and enabled per folder in Codex (`mcp.py`, `bin/codex-shim`) | **no** |
| Installation diagnostics | **yes**: `agentes doctor [--json]`, with the fix for each issue and the CLI versions it was tested against (`doctor.py`, `versiones.py`) | **partial**: `harness2-check` checks an installed benchmark before running it, and `harness2-setup` installs it (`cli/check.py`, `cli/setup.py`) |
| Demo without credentials | **yes**: `agentes demo`, with 10 checks of the installation in a sandbox (`demo.py`) | **yes**: `harness2-demo` runs both recursion modes with deterministic editors and real Python executions, without model credentials (`cli/demo.py`, `README.md:93-94`) |
| Installation | `bootstrap.sh`, a single command that clones and installs everything; `./install.sh` from a clone, or `pipx install`. Zero dependencies, Python 3.9 or later (`pyproject.toml`) | `pip`, with Python 3.12 or 3.13. Has optional extras (`pyproject.toml`) |
| Codex version | tested with codex-cli 0.163 (`versiones.py`) | pins 0.144.6 (`config.py:159`) |

---

## What harness-jump takes from harness2

- **Derived code, under the Apache-2.0 licence:**
  - the completion run mark (`runmark.py`);
  - the `SurfaceSpec` fields and `normalize_rel` (`surface.py`);
  - the name and signature of `scrub_env` (`envguard.py`).

  Each file states this in its header, and the changes are listed in
  [`third_party/harness2/README.md`](../third_party/harness2/README.md).
- **Ideas, without its code:**
  - a technical evaluation failure is `None` and not 0;
  - whatever a proposal does not touch is inherited from the harness;
  - the *Propose → Probe → Compose* naming;
  - the lesson schema (cue, lesson, evidence, confidence) with `NO_ENTRY`;
  - repairing skill triggers without exceeding the cap.

## What harness2 does that harness-jump does not

- Propose changes with a model and test with real agents: harness-jump runs no agent to measure.
- Launch rollouts and proposals in parallel.
- Save the entire tree adopted for each task, in a per-domain library.
- Pick the best output with a model that does not know which candidate produced each one.
- Record what effect each changed component had on execution by reading the trajectories, and mark as *confounded* what
  cannot be attributed. harness-jump only measures how much the score changes with each proposal, which always touches
  a single file.

## What harness-jump does that harness2 does not

- Review every shell command before running it, in agy, and bring `execpolicy` rules to Codex.
- Keep the same rules, the same memory and the same MCP catalog across three CLIs and multiple machines, from Google
  Drive or a local folder.
- Respect the Codex sandbox by default.

---

## Sources

All consulted on 12 Dec 2026:

- The harness2 codebase, at commit `6868817`, read as text. The paths in the table with `:línea` are from that commit.
- https://github.com/google-research/harness2
- https://github.com/google-research/veriharness ([arXiv:2610.00972](https://arxiv.org/abs/2610.00972)): not compared here.
- https://arxiv.org/abs/2610.14224

**What has been tested.** The harness-jump codebase is tested in CI on Ubuntu 24.04 with Python 3.9, 3.11 and 3.13, and
the package is built and installed with Python 3.9 and 3.13. The tests have also been run on ChromeOS with Linux
(Debian 13, Python 3.13). The macOS paths have tests, but this repository has not been tested on a Mac. The test counts
are in the [CI output](https://github.com/elchamoluso/harness-jump/actions/workflows/ci.yml), not copied by hand.
