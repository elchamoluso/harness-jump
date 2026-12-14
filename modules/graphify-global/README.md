# graphify-global

*English · [Español](README.es.md) · [Português](README.pt-PT.md)*

[graphify](https://github.com/Graphify-Labs/graphify) across **all** my projects at once: repos in
`~/dev` and Google Drive folders. It runs **without an LLM** and **without writing anything inside
Drive**.

```
~/dev/<repo>/…                          → grafo en <repo>/graphify-out (ignorado por git)
/mnt/shared/GoogleDrive/…/<carpeta>/…   → grafo en ~/.local/share/graphify-global/<slug>
todos juntos                            → ~/.graphify/global-graph.json
```

Agents use it without you asking: at session start, a hook reports whether the folder has a graph,
how many nodes it has, and how to query it. In Claude this is the SessionStart hook (`grafo hook`);
agy and Codex receive it inside harness-jump's hook. Since 2026-10-17 **there are no reminders
before every tool call**: the "MANDATORY: run graphify query" notice before every Read, Grep, or
search was making the model take extra steps, and on Drive the graph does not cover PDFs or Google
Docs. The usage rules live in the shared rules of the brain (`Cerebro/AGENTS.md`, harness-jump's
core).

## Why graphify out of the box is not enough

- **`graphify claude install` works project by project.** It writes each project's `CLAUDE.md` and
  `.claude/settings.json`, and leaves `graphify-out/` inside the folder. In a Drive shared drive,
  that gets synced to and seen by every member.
- **The `/graphify` skill triggers on its own** on any question about the project. It writes
  `graphify-out/` into the current folder and extracts documents with LLM subagents, which burn
  through your plan.
- **`graphify cluster-only` and `graphify label` call `claude -p` on their own** if they find it in
  PATH (`llm.generate_community_labels`).
- **`graphify update .` from a subfolder** overwrites the graph with just that subfolder.

## How it works

1. **graphify** lives in its venv, `~/.venvs/graphify`, pinned to the version in `VERSION` and
   installed from wheels only. It includes the `sql` extra, which is local analysis.
2. **The shim** `bin/graphify-shim` is installed as `~/.local/bin/graphify` and sits first in PATH.
   On every call:
   - It picks the project from the command's path, the current folder, or the agent's session
     folder. For Claude Code, the session folder is `CLAUDE_PROJECT_DIR`; for Codex and agy, it is
     their process's working directory read from `/proc`, as in gws-cuentas. The longest registered
     prefix wins.
   - It exports that project's absolute `GRAPHIFY_OUT`, so `graphify query` works from any
     subfolder.
   - It ensures `update` always operates on the project root.
   - It strips graphify's access to any LLM: removes `claude` from PATH and clears API keys. It
     also rejects `label`, `add`, `provider`, `extract` without `--code-only`, `cluster-only`
     without `--no-label`, `prs --triage`, and graphify's own `install`/`uninstall`.
   - It only allows building (`update`, `extract`, `watch`) inside registered projects. Outside
     them, an `extract` from `~` would index the entire home directory.
   - It refuses to write under Google Drive outside a registered project.
   - `hook-guard` (what PreToolUse hooks used to run) still exists, but is no longer installed.
3. **`grafo`** (`bin/grafo`) maintains the project registry and builds and updates the graphs with
   `graphify update`: code with tree-sitter and the structure of `.md` files, **without an LLM**.
   In repos, it also:
   - installs graphify's git hooks (they rebuild on every commit);
   - removes its merge driver;
   - ignores `graphify-out/` in `.git/info/exclude`.

   It then merges each graph into the global one and feeds the SessionStart hook. If a graph is
   older than 24 h, it refreshes it in the background at session start.
4. **Claude Code** gets the SessionStart hook in `~/.claude/settings.json`. The rules block that
   used to live in `~/.claude/CLAUDE.md` is removed: those rules now live in the brain's rules.

## What goes into the graph

- **Included:**
  - code (around 40 languages);
  - configuration JSON files;
  - the structure of `.md`/`.mdx` files: pages, headings, links, wikilinks, and code mentions.
- **Not included**, because it would require an LLM:
  - PDFs;
  - Google Docs, Sheets, and Slides;
  - `.docx`, `.txt`, and `.html`;
  - images and audio.
- In `drive` folders, media, binaries, and noisy JSON files are also excluded (list in
  `lib/grafos.sh`).

## Installation

```bash
./install.sh                    # the first run creates ~/.config/graphify-global/proyectos.conf
grafo añadir ~/dev/mi-repo      # or edit proyectos.conf (see config/proyectos.example.conf)
./install.sh                    # venv, shim, grafo, SessionStart hook, and ~/.bashrc
grafo construir todos
```

`install.sh` can be re-run safely. It leaves `.bak-graphify-global` backups of `settings.json` and
`CLAUDE.md`, and `.bashrc.graphify-global.bak`, with what was there before the first install.

## Usage

```bash
grafo lista                     # projects, nodes, and age of each graph
grafo actualizar                # the current folder's project (or: <slug…> | todos)
grafo construir <slug>          # rebuilds the graph; in repos, also installs git hooks
grafo añadir <ruta> [slug]      # registers a folder: repo if it is a git repo root; otherwise drive
grafo quitar <slug>             # unregisters it (archived project or deleted folder)
grafo cual [ruta]               # which project applies and where its graph lives
grafo doctor                    # checks the installation

graphify query "<pregunta>"     # without LLM, from any subfolder of the project
graphify explain "<concepto>"
graphify path "<A>" "<B>"
graphify query "<pregunta>" --graph ~/.graphify/global-graph.json   # across projects
```

`grafo quitar` removes the project from the registry (its `proyecto`, `avisos`, and `excluir`
lines) and from the global graph, and in repos removes the git hooks installed by
`grafo construir`. It deletes nothing: its previous graph and configuration stay in
`~/.cache/graphify-global/quitados/<slug>-<fecha>/`. It works even if the folder no longer exists.

## Configuration

`~/.config/graphify-global/proyectos.conf` has one directive per line:

```
proyecto|<slug>|<ruta>|<repo|drive>
avisos|<slug>|<completo|busqueda|ninguno>   # default: repo=completo, drive=busqueda
excluir|<slug>|<patrón>                     # .gitignore syntax
refresco|<horas>                            # refresh on session start (default 24; 0 = never)
```

`avisos` controls when the hook reminds the agent:
- `completo`: before searching and before reading code or `.md`. This is what graphify does.
- `busqueda`: only before a grep. This is the sensible setting for document folders, where reading
  `.md` files is the normal work.

## Tests

```bash
bash tests/resolver.sh && bash tests/shim.sh && bash tests/hook.sh   # with a fake graphify
bash tests/integracion.sh    # end to end with the real graphify, in a sandbox
```

## Uninstall

`./install.sh --desinstalar` removes the shim, `grafo`, the hooks, the `CLAUDE.md` block, and the
`.bashrc` line. Remove these manually:
- the graphs: `~/.local/share/graphify-global`, `~/.graphify`, and `<repo>/graphify-out`;
- each repo's git hooks: `~/.venvs/graphify/bin/graphify hook uninstall` inside each one;
- the venv.
