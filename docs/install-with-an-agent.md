# Install harness-jump with an agent

*English · [Español](install-with-an-agent.es.md) · [Português](install-with-an-agent.pt-PT.md)*

> For any coding agent with a terminal: Claude Code, Codex, Gemini CLI, OpenCode… The person who wants harness-jump
> tells it: *"Download https://harness-jump.dev/install.md with curl to a temporary folder, read all of it and follow
> it. Interview me before you change anything."* Use `curl`, not a web reader: a reader summarises, and every line
> here counts.

You are going to install harness-jump on this machine for the person you work with, fitted to their system and to the
tools they use. harness-jump gives Claude Code, Codex and agy the same rules, memory and guardrails from one brain
folder, `Cerebro/`. Read this whole page before you run anything.

## 0. Your rules

- Speak the person's language. Change nothing until they say yes to the plan in step 3. Until then, only look: a
  `git fetch` is fine, because it changes no file they work with.
- Ask in batches of two to four questions. With each one, give your recommendation and what each answer changes.
- Never read `~/secrets` or any credential file, never print a token, and never log in for them: logins are theirs.
- If a barrier stops you (a permission you were not given, the kit's guardian, a firewall, your own sandbox), don't
  work around it. Give them the exact command to run in a terminal window of their own, and carry on when they say it
  is done.
- Delete nothing. What has to go is moved aside into a folder named `harness-jump-old-<date>`, and they delete it
  when they choose.
- Don't push, publish or install anything that is not in the plan they approved.
- Each of your commands may run in a new shell: don't count on a variable from an earlier one, and write paths with
  `$HOME` or in full, because inside quotes `~` is not expanded.

## 1. Look first, without changing anything

Run this and keep the answers: they settle most of the questions.

```bash
[ -n "$ZSH_VERSION" ] && setopt null_glob; [ -n "$BASH_VERSION" ] && shopt -s nullglob
uname -srm; sw_vers 2>/dev/null; head -3 /etc/os-release 2>/dev/null
grep -qi microsoft /proc/version 2>/dev/null && echo WSL; ls -d /mnt/chromeos 2>/dev/null && echo ChromeOS
clt=yes; [ "$(uname)" = Darwin ] && ! xcode-select -p >/dev/null 2>&1 && clt=no && echo "no command line tools"
echo "$SHELL"; echo "$PATH"; bash --version | head -1
for c in git python3 node npm uv gh brew claude codex agy agentes gws gcloud clasp; do printf '%-8s ' "$c"; command -v "$c" || echo "not found"; done
for c in python3 node claude codex agy; do p=$(command -v "$c") || continue; [ "$clt$p" = no/usr/bin/python3 ] || echo "$c: $("$c" --version 2>&1 | head -1)"; done
command -v launchctl >/dev/null && echo launchd; systemctl --user is-system-running 2>/dev/null
printf 'mount: %s\n' ~/Library/CloudStorage/*/* /mnt/chromeos/GoogleDrive/* /mnt/shared/GoogleDrive/*
printf 'brain: %s\n' ~/Library/CloudStorage/*/*/Cerebro /mnt/chromeos/GoogleDrive/*/Cerebro /mnt/shared/GoogleDrive/*/Cerebro
ls -ld ~/dev/harness-jump ~/.config/agentes ~/.claude/CLAUDE.md ~/.claude/settings.json ~/.gemini/AGENTS.md ~/.codex/AGENTS.md ~/.codex/config.toml 2>/dev/null
cat ~/.config/agentes/maquina.conf ~/.config/agentes/modulos 2>/dev/null
test -e ~/secrets && echo "~/secrets exists: never read it"; true
```

From that, work out:
- **The system.** macOS, Linux, or ChromeOS (Linux in Crostini). Windows itself is not supported: there, use WSL2,
  which is untested. On macOS without the command line tools, `git` and `python3` are only stubs: they install them
  with `xcode-select --install`. The kit's timer needs launchd (macOS) or systemd for the user (Linux). Without
  either the kit still works, but the agents' rules are updated only when someone runs `agentes sincronizar`.
- **What is installed.** Python 3.9 or later, git and bash are required. Node 20 or later is needed only for
  rutas-jump (and Node 18 for security-audit), and uv only for skillspector. They need at least one agent, any of
  the three. The kit was tested with Claude Code 2.1, Codex 0.163 and agy 1.5: other versions work, and its doctor
  warns about them. Offer to update, and don't without their yes.
- **Where their projects are.** Google Drive for desktop on macOS mounts at `~/Library/CloudStorage/GoogleDrive-<account>/`,
  with two folders inside named in the system's language: "My Drive" and "Shared drives" in English. On ChromeOS it is
  `/mnt/chromeos/GoogleDrive`, once Google Drive is shared with Linux in the Files app. Any other folder works too,
  synced by another service or plain local: its subfolders are the projects. The `brain:` lines show any `Cerebro/`
  found in the mounts.
- **An earlier install.** Its `maquina.conf` and its `modulos` file, the last lines of the look, already answer much
  of the interview. If `~/dev/harness-jump` exists, check whether it can be brought up to date:

  ```bash
  git -C ~/dev/harness-jump status --short --branch
  git -C ~/dev/harness-jump fetch --quiet origin main && git -C ~/dev/harness-jump merge-base --is-ancestor HEAD FETCH_HEAD && echo "can fast-forward" || echo "cannot fast-forward"
  ```

  A clone with changes of its own, on another branch or with a history that has separated from GitHub's cannot simply
  be updated: you will propose starting from scratch (step 4).
- **The PATH.** `~/.local/bin` must be in it, before the folder of any `codex`: the kit puts its Codex wrapper there.
- **What the install touches:**
  - the agents' global rules: `~/.claude/CLAUDE.md`, where the kit writes only a block between its own markers,
    `~/.gemini/AGENTS.md` and `~/.codex/AGENTS.md`. The first time it replaces a hand-written one of the last two, it
    keeps a copy beside it, ending in `.antes-agentes`. If one of those files is a link into a cloud folder, tell them:
    the kit does not write through it;
  - their settings and hooks: `~/.claude/settings.json`, `~/.gemini/config/`, `~/.codex/config.toml`,
    `~/.codex/hooks.json`, `~/.codex/rules/` and `~/.codex/.agentes-*.json`;
  - the brain's skills, in each agent's skills folder;
  - the clone `~/dev/harness-jump`, `~/.config/agentes/`, links in `~/.local/bin/`, a timer, `~/.cache/agentes/`,
    `~/.local/share/agentes/` (a daily copy of the brain, the last 30 kept), memory links in `~/.claude/projects/`
    and Claude Code's MCP registrations in each project folder;
  - in the brain, this machine's card, `Cerebro/maquinas/<id>.md`;
  - with rutas-jump, a block in `~/.zshrc` or `~/.bashrc`.

## 2. The interview: only what you could not see

If step 1 found an earlier `maquina.conf`, propose the same values and ask only about what is new or missing.

**First batch: the brain and the agents.**

1. **Where the projects and the brain live** (`--drive <folder>`): a folder whose subfolders are the projects, with the
   brain in its `Cerebro/`. The installer finds Google Drive by itself when its two folders have the English names;
   with several accounts, give it the mount of the one that holds the brain. When they have names in another language,
   give it the shared drives folder itself, and add `mydrive|<path>` in step 4. Without shared drives, which is usual
   with personal Google accounts, give it the My Drive folder; without Google Drive, any folder. If there is no
   `Cerebro/` in it yet, `--brain-template` starts one from the template, and never overwrites a file.
2. **The agents.** None of the three is required, not even Claude Code, but they need at least one: keep the ones
   that are installed. If they want Claude Code and don't have it, give them Anthropic's installer
   (`curl -fsSL https://claude.ai/install.sh | bash`, or `brew install --cask claude-code`), tell them to run `claude`
   once to log in, and wait. If they want Codex and don't have it, give them
   `npm i -g @openai/codex --prefix ~/.local/opt/codex` (it needs Node), and their own login. agy, Google's
   Antigravity CLI, comes in one of three ways:
   - no agy: `--agentes claude,codex`, or `--agentes claude`;
   - agy on its own, with its rules, hooks, skills and MCP servers: the default once it is installed;
   - agy as Claude's executor: `--solo-encargos agy`. agy works only on the jobs Claude gives it through the agy
     plugin, while Claude plans and checks. Recommend it when they want Claude to supervise every step agy takes.

   The kit sets an agent up only once it is installed, so allowing one they will install later costs nothing.
3. **Only if agy comes in: projects it must never touch** (clients, personal data, GDPR): `--sin-agy "ClientA,Client B"`,
   with the names the brain's project map uses (by default, the folder names). The kit finds their folders and repos
   through that map, `Cerebro/proyectos.json`, and if it cannot read it, agy's firewall denies everything. The kit has
   no such list for Claude Code or Codex.

**Second batch: the rest.**

4. **The modules** (`--modulos`). Recommend only the ones that fit their system:

   | Module | What it does | Needs |
   |---|---|---|
   | `rutas-jump` | `cd-*` shortcuts to every project folder, a local dashboard on 127.0.0.1:7777 and a Chrome extension | Node 20 or later |
   | `skillspector` | The scanner the kit's guardian uses to check every skill before an agent gets it | uv |
   | `security-audit` | A security-audit skill for Claude Code and Codex; it goes after `skillspector` | Node 18 or later; their own terminal, because agents are refused |
   | `gws-cuentas` | The right Google account for each folder with `gws`, `gcloud` and `clasp` | Linux or ChromeOS, bash 4 or later |
   | `graphify-global` | Code graphs of their projects, without LLM calls, kept outside the Drive | Linux or ChromeOS, bash 4 or later, graphify |

   With `rutas-jump`, ask whether they open their projects' folders on the Google Drive website, in Chrome or another
   Chromium browser such as Edge, Brave or a Chromebook's (Dropbox and OneDrive too, as experimental). If they do,
   recommend its extension, "Phidi · harness-jump", free in the
   [Chrome Web Store](https://chromewebstore.google.com/detail/jgcebcpemnbojnlnakmfjkchjpnhahed): on the folder they
   have open, it copies the command that opens their agent in the local copy, and it talks only to rutas-jump, on
   their own computer. If they want it, it goes in the plan, and they add it to their browser at the end, because the
   store asks for their click.

5. **The machine's name** (`--maquina`). If it changes from an earlier install, the old card stays in
   `Cerebro/maquinas/`: offer to carry its hand-written notes to the new one. **And whether this machine maintains
   the shared folders** (`mantenedora|si`). Every 2 hours, the maintainer creates a draft `AGENTS.md`, which lists up
   to 25 of the folder's file names, and a `CLAUDE.md` pointer in each new work folder, plus the brain's index of
   handoffs. With one machine, that one; with several, only one. For a project with private folders, such as family
   photos, `"agents_md": "solo-raiz"` in its entry of `Cerebro/proyectos.json` keeps drafts to its root.
6. **Only with Codex.** With a `python3` older than 3.11, the kit cannot manage Codex's `config.toml`: Codex gets its
   rules, hooks, command rules and skills, but not the chain of `AGENTS.md` files from the project root, nor the MCP
   servers, nor its own memories turned off, and its rules will say otherwise. Recommend installing a newer Python
   that `python3` finds first, before step 4: `brew install python`, the installer from python.org, or their Linux
   distribution's package. And if they use Codex on a Google Drive mount on Linux, its write sandbox may not start
   there: `sandbox_codex|apagar` turns it off, and the kit's rules and hooks stay on guard.
7. **Only if `~/.claude/CLAUDE.md` is a link into a cloud folder:** the kit does not write there, because other
   machines read that file. Its rules go to a local file, `reglas_claude|~/.claude/harness-jump.md`, and that
   `CLAUDE.md` has to import it with a line `@~/.claude/harness-jump.md`, which you add in step 4 with their yes.
8. **Claude's MCP servers** from the brain's catalog: the timer registers them in each project folder by itself, or,
   with `mcp_claude|manual`, only tells them which ones to register.

Their other tools (Cursor, Gemini CLI, OpenCode…) are not managed, but the ones that read `AGENTS.md` get the same
project rules from the same files.

## 3. The plan, and their yes

Download the installer to a temporary folder:

```bash
tmp=$(mktemp -d); echo "$tmp"
curl -fsSL https://harness-jump.dev/install.sh -o "$tmp/bootstrap.sh" ||
  curl -fsSL https://raw.githubusercontent.com/elchamoluso/harness-jump/main/bootstrap.sh -o "$tmp/bootstrap.sh"
```

Read it, and run its dry run with the options you chose, writing the folder that `echo` printed in place of `<tmp>`:

```bash
bash "<tmp>/bootstrap.sh" --ensayo --drive "$HOME/Projects" --brain-template --maquina laptop --agentes claude,codex --modulos rutas-jump
```

- On a machine without the kit, the dry run cannot check much: until it has cloned the kit, it knows neither the
  agents' names (`claude`, `agy`, `codex`) nor the modules. Check them against this page.
- If you will start from scratch (step 4), the dry run would describe the old installation. Run it as if the machine
  were new: put `AGENTES_MAQUINA_CONF="$HOME/.config/agentes-preview/maquina.conf"` in front, and add
  `--dir "$HOME/dev/harness-jump-preview"`. Neither path exists, and neither goes in the real run.

Show them:
- the exact commands;
- the lines `~/.config/agentes/maquina.conf` will have. `agentes init` writes `maquina|`, `drive|`, `compartidas|`
  and `mydrive|` (only where they are not the defaults), `dev|~/dev`, `mantenedora|no`, and one line for each
  `--agentes`, `--solo-encargos` and `--sin-agy` given. Then come the ones you will change or add in step 4;
- what the dry run said, and what you will back up.

Tell them too:
- the install writes this machine's card in the brain and, if their `CLAUDE.md` lives in a cloud folder, the import
  line in it;
- a hand-written `~/.gemini/AGENTS.md` or `~/.codex/AGENTS.md` is replaced, with a copy beside it;
- after the first `agentes sincronizar`, the timer applies the brain to their agents every 2 hours and at login,
  without asking again;
- if they want rutas-jump's extension, that they add it to their browser themselves, from the store, at the end;
- the kit's own blocks of rules and its messages are in Spanish for now.

Wait for a clear yes.

## 4. Install

1. **Back up** what will be touched, in a folder only they can read, and note the path it prints:

   ```bash
   d=~/harness-jump-before-$(date +%Y%m%d-%H%M); mkdir -p "$d" && chmod 700 "$d" && cd ~
   for p in .bashrc .zshrc .claude/CLAUDE.md .claude/harness-jump.md .claude/settings.json .gemini/AGENTS.md .gemini/config/hooks.json .gemini/config/mcp_config.json .gemini/config/skills.json .codex/AGENTS.md .codex/config.toml .codex/hooks.json .codex/rules .config/agentes .config/agy-plugin .local/bin/agentes .local/bin/codex .local/bin/figma-puente .config/systemd/user/agentes-mantener.service .config/systemd/user/agentes-mantener.timer Library/LaunchAgents/com.harness-jump.mantener.plist Library/LaunchAgents/com.agentes-global.mantener.plist; do
     if [ -e "$p" ] || [ -L "$p" ]; then echo "$p" >> "$d/existed.txt"; else echo "$p" >> "$d/new.txt"; fi
   done
   [ ! -s "$d/existed.txt" ] || tar -cf "$d/before.tar" $(cat "$d/existed.txt")
   [ ! -L .claude/CLAUDE.md ] || cat .claude/CLAUDE.md > "$d/CLAUDE.md-content"
   echo "$d"
   ```

   The tar keeps a link as a link: `CLAUDE.md-content` keeps what a `CLAUDE.md` in a cloud folder says.
2. **Only when starting from scratch** (an earlier clone that cannot be updated, or they ask for it), stop the timer,
   keep it from coming back at login, and move the clone and the kit's settings aside. Leave alone the agents' logins,
   `~/.config/gws*`, `~/.config/gcloud`, `~/.config/gh*` and `~/secrets`.

   ```bash
   o=~/harness-jump-old-$(date +%Y%m%d-%H%M%S); mkdir -p "$o"
   systemctl --user disable --now agentes-mantener.timer 2>/dev/null                    # Linux
   for l in com.harness-jump.mantener com.agentes-global.mantener; do                  # macOS
     launchctl bootout gui/$(id -u)/$l 2>/dev/null; [ ! -e ~/Library/LaunchAgents/$l.plist ] || mv ~/Library/LaunchAgents/$l.plist "$o/"
   done
   mv ~/dev/harness-jump "$o/harness-jump"; mv ~/.config/agentes "$o/agentes"; echo "$o"
   ```

3. **Run the installer** with the agreed options, the modules of the old `modulos` file they keep, and
   `--sin-sincronizar`:

   ```bash
   bash "<tmp>/bootstrap.sh" --sin-sincronizar --drive "$HOME/Projects" --brain-template --maquina laptop --agentes claude,codex --modulos rutas-jump
   ```

   `--sin-sincronizar` leaves for the next step everything `agentes sincronizar` does: the agents' rules, hooks and
   deny rules, the Codex wrapper and its command rules, and the timer. So the doctor that closes the install shows `✗`
   for them, and for a `CLAUDE.md` in a cloud folder: that is expected. Without that option, it could also stop to ask
   on a terminal you cannot answer. Leave `security-audit` out: they install it themselves (step 7). If the installer
   says `~/.local/bin` is not in their PATH, use `~/.local/bin/agentes` until it is, and offer to add
   `export PATH="$HOME/.local/bin:$PATH"` at the end of `~/.zshrc` or `~/.bashrc`: at the end, so that it also comes
   before Codex's folder.
4. **Complete the configuration, then review and apply it.** In `~/.config/agentes/maquina.conf` each key goes once:
   change the line `init` wrote (`mantenedora|no`, for example), or add it. Show them each line.
   - From an earlier install, the lines of the old `maquina.conf` that still apply (`diff` it with the new one), such
     as `mydrive|`, `reglas_claude|` and the `unidad|` lines.
   - What the options don't cover: `mydrive|` for a My Drive whose name is in another language, `cerebro|` for a brain
     somewhere else, `mantenedora|si`, `reglas_claude|`, `mcp_claude|manual`, `sandbox_codex|apagar`, and on macOS
     `unidad|<Name>|<path>` for each shared drive mounted under another account.
   - rutas-jump, from an earlier install: copy `custom-aliases.sh` and `commands.local.json` from the old clone's
     `modules/rutas-jump/`. Bring its `rutas.config.sh` only if it is theirs: compare it with `rutas.config.example.sh`
     beside it. If it is the example unchanged, or the folders of its `RUTAS_ROOT_*` lines don't exist on this
     machine, leave it: its roots would replace the new base, and they would be left without shortcuts. The shortcuts
     cover the `--drive` folder; for My Drive or another account's drives, add `RUTAS_ROOT_<n>` lines, with the base
     among them, because once there is a root the base alone no longer counts. Then run
     `bash ~/dev/harness-jump/modules/rutas-jump/install.sh --yes --reiniciar`.
   - A brain started from the template, or one never adapted, brings examples to fit with them to their real projects:
     `Cerebro/AGENTS.md` (generic and in English: offer to translate it and make it theirs), the project map
     `Cerebro/proyectos.json` (with "Study" and "Workspace"), the MCP catalog `Cerebro/mcp.json` (servers at
     example.invalid), the command rules `Cerebro/rules.json` and the example card in `Cerebro/maquinas/`.
   - If `~/.claude/CLAUDE.md` lives in a cloud folder: with their yes, add the line `@~/.claude/harness-jump.md` to it.
   - Run `agentes maquina --escribir`, and write in the card's hand-written notes, in a few lines and in place of its
     example line, what was decided: the agents and how agy comes in, the modules, and the reason for each special line
     of `maquina.conf`. Those notes go into every agent's rules: nothing else goes there.
   - Run `agentes sincronizar --diff` and show them the text that would change in each agent's rules. Apply it with
     `agentes sincronizar` when they agree.

## 5. Check

```bash
agentes doctor
command -v agentes codex
cd "<a folder of each drive or account>" && agentes
echo '{"cwd": "<project folder>"}' | agentes hook claude >/dev/null; echo "claude hook: $?"
echo '{"cwd": "<project folder>"}' | agentes hook codex >/dev/null; echo "codex hook: $?"
echo '{"workspacePaths": ["<project folder>"]}' | agentes hook agy >/dev/null; echo "agy hook: $?"
agentes puerta agy "<a folder of a project in sin_agy>"; echo "agy gate: $?"
launchctl print gui/$(id -u)/com.harness-jump.mantener >/dev/null && echo "timer ok"    # macOS
systemctl --user list-timers agentes-mantener.timer                                       # Linux
curl -fsS http://127.0.0.1:7777/health                                                    # rutas-jump
```

- `agentes doctor` must show no `✗`. Explain each `⚠` in plain words, with its remedy.
- Run `agentes` in one folder of each drive or account: a missing `unidad|` line shows there as no project.
- Check only the hooks of the agents they have. With Codex, `command -v codex` must answer `~/.local/bin/codex`.
- With `sin_agy`, the gate must answer 1 in those projects, and 0 elsewhere.
- rutas-jump's dashboard starts when they run `rutas-jump` in a new terminal: check `/health` after that.

## 6. The way back

Write `UNDO.md` in the backup folder, in their language and with the real paths:
- stop the timer and keep it from coming back: on Linux, `systemctl --user disable --now agentes-mantener.timer`; on
  macOS, `launchctl bootout gui/<uid>/com.harness-jump.mantener`, and move
  `~/Library/LaunchAgents/com.harness-jump.mantener.plist` out of that folder;
- take each module out with `bash ~/dev/harness-jump/modules/<module>/install.sh --desinstalar`. rutas-jump has none:
  remove its block, between `# >>> rutas-jump >>>` and `# <<< rutas-jump <<<`, from the shell's file;
- `bash ~/dev/harness-jump/install.sh --desinstalar` removes the `agentes` link;
- `tar -xf <backup>/before.tar -C ~` puts back the files that existed before. `CLAUDE.md-content` is what a
  `CLAUDE.md` in a cloud folder said: put it back, or remove the import line;
- what stays, to remove by hand if they want: the files listed in `new.txt`, the `.antes-agentes` copies, the brain's
  skills in the agents' skills folders, `~/.codex/.agentes-*.json`, `~/.cache/agentes/`, `~/.local/share/agentes/`,
  the memory links in `~/.claude/projects/`, the MCP servers registered in Claude Code (`claude mcp remove <name>`, in
  their folders), the clone and the brain;
- if you started from scratch, the way back to the earlier install: all of the above, then put back the old clone, the
  old `agentes` folder and the old timer file from `harness-jump-old-<date>`, and load that timer again
  (`launchctl bootstrap gui/<uid> <plist>`, or `systemctl --user enable --now agentes-mantener.timer`).

## 7. The final report

One report, in their language: what you did, what failed, what you did not check, and what is left for them:
- their logins: Claude Code, and Codex and agy if they use them;
- a new session of each agent, because rules and hooks are loaded when a session starts;
- with Codex: `/hooks` inside Codex, to trust the kit's hook once (Codex asks again whenever it changes);
- in a terminal window of their own, outside any agent, because a line that starts with `!` in Claude Code still runs
  as Claude and the kit's guardian refuses it: `security-audit`
  (`bash ~/dev/harness-jump/bootstrap.sh --modulos security-audit --sin-sincronizar`), any `agentes skill …`
  command and, for agy as Claude's executor, the agy plugin, followed by `/agy:setup` in a new Claude Code session:

  ```bash
  claude plugin marketplace add elchamoluso/agy-plugin-cc
  claude plugin install agy@agy-marketplace --scope user
  ```

- rutas-jump: `rutas-help` and `rutas-jump` in a new terminal;
- with the extension, if they wanted it: the link to the
  [Chrome Web Store](https://chromewebstore.google.com/detail/jgcebcpemnbojnlnakmfjkchjpnhahed) and its
  "Add to Chrome" button. With `rutas-jump` running, the extension's side panel, which opens from its icon in the
  toolbar, says "Connected to 127.0.0.1:7777" (on some Chromebooks, `localhost:7777`). If they did not want it, just
  where it is, for later. To try changes to the extension, load `~/dev/harness-jump/modules/rutas-jump/extension/`
  unpacked instead;
- from now on, the timer brings the brain's changes to their agents by itself;
- `UNDO.md`, the backup and the `harness-jump-old-<date>` folder: theirs to delete once everything works.
