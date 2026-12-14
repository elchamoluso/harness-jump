# gws-cuentas

*English · [Español](README.es.md) · [Português](README.pt-PT.md)*

Multiple Google accounts signed in **at the same time** on the same machine, each in its own
space. The account used by [`gws`](https://github.com/googleworkspace/cli),
[`gcloud`](https://cloud.google.com/cli) (including `gsutil` and `bq`), and
[`clasp`](https://github.com/google/clasp) **is decided by the folder** you are working in.

```
~/Drive/SharedDrives/Asociación/…   → admin@asociacion.example
~/Drive/SharedDrives/Estudios/…     → yo@gmail.com
~/dev/asociacion/…                  → admin@asociacion.example
*                                   → admin@empresa.example   # any other folder: the default account
```

You enter a folder, run `gws gmail users getProfile --params '{"userId":"me"}'`, and that
folder's account responds. There is no `login` or `switch`. If you open
[Claude Code](https://claude.com/claude-code) in that folder, a hook tells it which account
applies at session start.

This is the evolution of [gws-dos-cuentas](https://github.com/elchamoluso/gws-dos-cuentas): it
scales from two accounts to N, adds gcloud and clasp, and makes account selection automatic and
verifiable.

## Why it is needed

- **gws** has had no multi-account support since v0.7.0. The only thing that switches accounts is
  the `GOOGLE_WORKSPACE_CLI_CONFIG_DIR` variable. In addition:
  - if the directory is empty, it silently falls back to the ADC in `~/.config/gcloud`;
  - it loads any `.env` file it finds walking up from the current folder;
  - it writes credentials **before** knowing which account you signed in with.
- **gcloud** stores all accounts in a single place, with one global active account: signing in
  for one project switches the account for every other project.
- **clasp** stores its tokens in `~/.clasprc.json`, which is also global.

## How it works

1. **One space per account and tool** (permissions 700/600):
   - `~/.config/gws-<id>/`, with `client_secret.json`, `credentials.enc`, and `.encryption_key`.
   - `~/.config/gcloud-<id>/`, via `CLOUDSDK_CONFIG`, with file logging disabled
     (`CLOUDSDK_CORE_DISABLE_FILE_LOGGING=true`).
   - `~/.config/clasp-<id>/.clasprc.json`, via `clasp_config_auth`.
2. **A shim** (`bin/cuenta-shim`) installed in `~/.local/bin` as `gws`, `gcloud`, `gsutil`,
   `bq`, and `clasp`. On every call:
   - it resolves the account: `GCUENTA` if set; otherwise the longest matching prefix from the
     rules on `pwd -P`; if the folder has no rule (`~`, `/tmp`, the scratchpad) and an agent
     (Claude Code, Codex, or agy) is calling it, the account of the folder where its session was
     opened — the working directory of the closest agent process in the chain (`/proc`);
     otherwise, the default account;
   - it sets up that account's environment and runs the real binary;
   - it writes nothing to stdout.

   It also **blocks**:
   - direct logins (`gws auth login`, `gcloud auth login`, `gcloud init`, `clasp login`…);
   - `gws auth export --unmasked`;
   - `.env` files with `GOOGLE_*` or proxy variables;
   - sending email when invoked by an agent (Claude Code, Codex, or agy): `gmail +send`,
     `+reply`, `+reply-all`, and `+forward` without `--draft`, as well as
     `gmail users messages send` or `users drafts send`. Calls with `--draft` or `--dry-run` go
     through, as do calls from your own terminal. It recognizes an agent by the variables it sets
     on its commands (`CLAUDECODE`, `CODEX_THREAD_ID`, `ANTIGRAVITY_AGENT`) or, if those are
     absent, by the process chain.
3. **Tripwires.** `~/.config/gws` and `~/.config/gcloud` are empty files with mode 000. If
   anything bypasses the shim, it fails loudly instead of silently using another account.
4. **`gcuenta`**, the protocol's CLI tool:

   | Command | What it does |
   |---|---|
   | `gcuenta` | shows the current folder's account and why |
   | `gcuenta lista` | lists accounts and rules |
   | `gcuenta estado [--todas]` | checks gws, gcloud, and clasp live, and warns if gcloud is keeping logs on disk |
   | `gcuenta login <id> <gws\|gcloud\|clasp>` | signs in using that account's browser, **verifying the email before saving** |
   | `gcuenta entrar <id>` | opens a tab to sign in with that account in the shared browser |
   | `gcuenta nav <id> …` | runs [agent-browser](https://github.com/vercel-labs/agent-browser) attached to the shared browser; `open` adds the account to the URL |
   | `gcuenta url <id> <url>` | returns the URL with the account set (`authuser` / `login_hint`) |
   | `gcuenta cerrar` | closes the shared browser |
   | `gcuenta env [id]` | prints the account's environment variables, for `eval` |
   | `gcuenta hook` | outputs the text for the Claude Code hook (offline) |
   | `gcuenta doctor` | checks the installation |
   | `gcuenta purgar <id> [--ensayo]` | deletes everything the machine keeps for an account: its gws, gcloud, and clasp spaces (credentials, configuration, and logs) and its cached status. Only you, in your terminal, by typing its email; `--ensayo` shows what it would delete |

5. **A shared browser.** A single Chromium instance (profile `~/.agent-browser/perfiles/google`)
   holds the Google sessions for all accounts and **stays open**. agent-browser **attaches** to
   it over CDP (`127.0.0.1:9300`) and never launches it: with the automation flags agent-browser
   uses to start Chromium, Google revokes the sessions. Each page opens with the right account
   (`authuser=<email>`, or `login_hint` on accounts.google.com). Logins open the consent screen
   there, not in the system's default browser.
6. **Claude Code**:
   - a `SessionStart` hook tells Claude which account applies in the session's folder;
   - the `google-cuentas` skill explains the protocol.

## Installing on a new machine

Tested on ChromeOS (Crostini, Debian 13, arm64). It should work on any Linux system with bash,
python3, and Chromium.

### 1. Tools

```bash
# Basics + Chromium + Node.js (Debian; on Ubuntu, see the note below)
sudo apt-get install -y ca-certificates gnupg curl python3 chromium nodejs npm

# Google Cloud CLI (official apt repo). Do NOT run "gcloud init": it is done per account.
curl -fsSL https://packages.cloud.google.com/apt/doc/apt-key.gpg | sudo gpg --dearmor -o /usr/share/keyrings/cloud.google.gpg
echo "deb [signed-by=/usr/share/keyrings/cloud.google.gpg] https://packages.cloud.google.com/apt cloud-sdk main" \
  | sudo tee /etc/apt/sources.list.d/google-cloud-sdk.list
sudo apt-get update && sudo apt-get install -y google-cloud-cli

# gws: verified static (musl) release binary, outside PATH (called through the shim).
# The glibc x86_64 build requires glibc >= 2.39 and will not start on Debian 12 or Ubuntu 22.04.
V=0.22.5; A=google-workspace-cli-$(uname -m)-unknown-linux-musl.tar.gz
mkdir -p ~/.local/opt/gws/$V && cd "$(mktemp -d)"
curl -fsSLO https://github.com/googleworkspace/cli/releases/download/v$V/$A
curl -fsSLO https://github.com/googleworkspace/cli/releases/download/v$V/$A.sha256
sha256sum -c <(awk -v f="$A" '{print $1"  "f}' $A.sha256) && tar -xzf "$A" ./gws \
  && install -m 755 gws ~/.local/opt/gws/$V/gws && ln -sfn $V ~/.local/opt/gws/actual

# clasp (outside PATH) and agent-browser
npm i -g --prefix ~/.local/opt/clasp @google/clasp
npm i -g --prefix ~/.local agent-browser     # No need for "agent-browser install": the kit uses your Chromium

# Skills for Claude Code (optional)
npx skills add https://github.com/googleworkspace/cli --skill '*' -g -a claude-code -y
npx skills add vercel-labs/agent-browser -g -a claude-code -y
```

- **Node.js ≥ 20** for clasp (and ≥ 22 for `npx skills`). Debian 13 ships 20. On Debian 12 or
  Ubuntu, install a newer one with [NodeSource](https://github.com/nodesource/distributions) or
  nvm.
- **Chromium without snap.** The kit looks for `chromium`, `chromium-browser`,
  `google-chrome-stable`, or `google-chrome`, and skips snap builds, which cannot use a profile
  inside a hidden folder under `$HOME`. On Ubuntu, install Google Chrome from its official
  `.deb`. To use another binary: `export GCUENTAS_CHROMIUM=/ruta/al/navegador`.
- **`~/.local/bin` must come first in PATH.** On Debian and Ubuntu, `~/.profile` adds it at
  login, but only if the folder already existed. On a new machine, run `. ~/.profile` after this
  step (or open a new login shell). After `install.sh`, `command -v gcloud` must return
  `~/.local/bin/gcloud`.

### 2. Kit

This is a harness-jump module: its `bootstrap.sh` installs it with `--modulos gws-cuentas`, or
you can install it manually from a harness-jump clone:

```bash
cd ~/dev/harness-jump/modules/gws-cuentas
./install.sh             # the first run creates ~/.config/gws-cuentas/cuentas.conf from the example
$EDITOR ~/.config/gws-cuentas/cuentas.conf
./install.sh             # creates spaces, tripwires, shims, skill, and hook
bash tests/resolver.sh && bash tests/shim.sh && bash tests/gcuenta.sh && bash tests/alias.sh
```

The configuration (`config/cuentas.example.conf` has a commented example):

```
maquina|<nombre>                     # the OAuth credential is named gws-<nombre> across all accounts
cuenta|<id>|<email>|<proyecto_gcp>|<workspace|personal>
alias|<id>|<email>                   # optional: another address for the same account, also accepted
defecto|<id>
ruta|<carpeta>|<id>
conectores|<id>                      # optional
navegador|<perfil>|<puerto>          # optional: defaults to ~/.agent-browser/perfiles/google and 9300
```

**`alias`, for an account whose address changed.** When a Google account changes its address,
Google reports the new one to its own clients (gcloud), while continuing to report the old one
to custom OAuth clients such as gws and clasp. `gcuenta estado` and `gcuenta login` compare the
signed-in address against the account's address, so without the alias one of the two always
fails. Put the new address in `cuenta` and the old one in `alias` (observed on 2026-11-15).

## Per-account protocol

For each account, in this order.

### 1. Sign in to the shared browser

```bash
gcuenta entrar <id>
```

Opens (or reuses) the shared Chromium **without automation**, so Google does not block it as an
"unsecure browser", and adds a tab with the email prefilled. Sign in with 2FA. Repeat for each
account: all of them stay in the same browser. **Do not close it** while working in consoles or
running logins; that browser is only needed for those. If you close it (or reboot the machine),
Google ends those sessions and you will have to sign in again with `gcuenta entrar <id>` the
next time you need a console. Credentials for gws, gcloud, and clasp do **not** depend on the
browser.

### 2. gcloud

```bash
gcuenta login <id> gcloud
```

This is that account's `gcloud init`, inside its own space. `gcloud auth login <email>` rejects
any other account before saving anything.

gcloud logs every command and its output under `<espacio>/logs`, where tokens can end up. The
shim always disables it (`CLOUDSDK_CORE_DISABLE_FILE_LOGGING=true` for gcloud, gsutil, and bq,
and also in what `gcuenta env` prints). To keep any gcloud call that does not go through the
shim from writing logs too, disable it on the account:

```bash
GCUENTA=<id> gcloud config set core/disable_file_logging true
```

`gcuenta estado` warns as long as the account still has file logging enabled.

### 3. Project and OAuth credential in the console

In the account's GCP project (existing or new):

Every `gcloud` command in this section runs with the account **of the folder you are currently
in**. Prefix them with `GCUENTA=<id>` (or run them from a folder belonging to that account),
otherwise they will use the default account.

1. **APIs**:
   - all accounts: `GCUENTA=<id> gcloud services enable drive.googleapis.com sheets.googleapis.com gmail.googleapis.com calendar-json.googleapis.com docs.googleapis.com slides.googleapis.com tasks.googleapis.com people.googleapis.com forms.googleapis.com meet.googleapis.com classroom.googleapis.com script.googleapis.com pubsub.googleapis.com workspaceevents.googleapis.com --project <proyecto>`
   - Workspace only: `chat.googleapis.com admin.googleapis.com alertcenter.googleapis.com groupssettings.googleapis.com cloudidentity.googleapis.com licensing.googleapis.com vault.googleapis.com`
2. **Google Auth Platform → Audience**:
   - Workspace account: **Internal**, if the project belongs to that organization. That avoids
     verification, test users, and 7-day expiry;
   - @gmail.com account: **External, published to production**. In testing mode, the refresh
     token expires after 7 days. An "unverified app" warning appears once and you accept it.
3. **Chat** (Workspace only): the Chat API requires configuring the Chat app listing, even when
   used with user authentication.
4. **Clients → Create client → Desktop app**, named **`gws-<maquina>`**: the **same name across
   all accounts**, because it identifies the machine using the credential (`gws-portatil-casa`,
   `gws-macmini-oficina`…), not the account or the project. That way, when cleaning up
   credentials, you can tell at a glance which machine each one belongs to. Download the JSON
   from the creation dialog and save it to `~/.config/gws-<id>/client_secret.json` with mode
   600.
5. `gcloud config set project <proyecto>` (from a folder for that account, or with
   `GCUENTA=<id>`), and record the project in `cuentas.conf`.

You can do this manually or with agent-browser: `gcuenta nav <id> open https://console.cloud.google.com/auth/clients?project=<proyecto>`.

### 4. gws and clasp

```bash
gcuenta login <id> gws      # scopes from scopes/workspace.txt or scopes/personal.txt
gcuenta login <id> clasp    # uses the same gws-<maquina> client for that account
gcuenta estado --todas
```

- Before signing in to clasp, turn on "Google Apps Script API" at
  https://script.google.com/home/usersettings with that account.
- The gws login runs in a staging directory and is only copied into the real space if the email
  matches the account's email.

## Daily use

```bash
cd ~/Drive/SharedDrives/Estudios/curso && gws classroom courses list   # personal account
cd ~/dev/asociacion && gcloud projects list                            # association account
GCUENTA=empresa gws drive files list --params '{"pageSize": 5}'        # another account, just this command
gcuenta                                                                # which account applies here?
```

### Claude Code

`install.sh` adds to `~/.claude/settings.json`:

```json
"hooks": { "SessionStart": [ { "hooks": [ { "type": "command", "command": "~/.local/bin/gcuenta hook", "timeout": 10 } ] } ] }
```

- The hook is **offline**: it reads the cache left by `gcuenta estado`, so it never slows down
  startup. With that, Claude knows which account applies without signing in, and whether
  anything needs re-authentication.
- gws skills work out of the box because they call `gws`, which is the shim.
- clasp is used via Bash (`clasp push`, `clasp pull`…), and the shim gives it the folder's
  account on every call. The clasp MCP server is **not** registered at user scope: it fixes the
  account at startup and accepts projects from any folder in `$HOME`, so it could push code
  under the wrong account.

## Security

- Credentials never leave their space: the shim never moves or prints them.
- gws's `.encryption_key` and `credentials.enc` are copied **together** on every login.
- Real configuration (emails, paths, projects) lives outside the repo, in
  `~/.config/gws-cuentas/cuentas.conf`.
- The shared browser profile holds active Google sessions: treat it as a credential
  (`~/.agent-browser/perfiles`, mode 700).
- While open, the CDP port (`127.0.0.1:9300`) lets any **local** process control that browser.
  On a single-user machine this is acceptable; close it with `gcuenta cerrar` when you do not
  need it.
- Python always runs with `-I` (isolated mode): a `json.py` in the project folder will not be
  imported.

## Known issues

| Symptom | Cause and fix |
|---|---|
| A 403 with a valid token | Missing scope or API on the project. `gws auth status` shows the scopes. |
| After changing scopes, the old token is still used | `token_cache.json` does not distinguish scopes. `gcuenta login` deletes it. |
| `unauthorized_client` / "access blocked" with a @gmail account | The client belongs to a project with Internal audience. Personal accounts need an External project. |
| Login opens in ChromeOS's Chrome | Crostini exports `BROWSER=garcon-url-handler`. Use `gcuenta login`, which opens the URL in the account's profile. |
| `agent-browser install` fails on arm64 | Expected. Use Debian's `chromium`, which agent-browser finds automatically. |
| Google says "this browser is not secure" | Sign in with `gcuenta entrar <id>` (Chromium without automation). |
| Browser sessions disappear when used with agent-browser | Do not let agent-browser launch Chromium (`--profile`, `--config` with a profile). Use `gcuenta nav`, which connects over CDP to the shared browser. |
| Google sessions are lost when closing or restarting Chromium | Happens on Crostini with Debian's Chromium: Google revokes the session when the browser restarts. Root cause unresolved (disabling Device Bound Session Credentials, DBSC, did not prevent it). As long as the browser stays open, sessions hold. After restarting it: `gcuenta entrar <id>`. CLI credentials are unaffected. |
| Automated click on "Allow" on the OAuth consent screen does nothing | Google does not accept automated clicks on that screen. A person clicks it; everything else (opening the URL with the right account, verifying the email, saving) is handled by `gcuenta login`. |
| The console asks "Verify it's you" | That is the Workspace organization's re-authentication policy. Enter the password in the shared browser and repeat the action. |
| `--output` does not write the file for JSON responses | gws prints JSON responses to stdout even when `--output` is passed. Redirect with `> fichero`. For binary content (PDFs, images, exports) it does write the file, including on 9p-mounted Drive. |
| `--upload` or `--output` outside the folder | gws requires paths under the current folder. Work from inside the project folder. |
| A Workspace organization asks to re-authenticate every X days | That is its session policy. `gcuenta estado` detects it and `gcuenta login` fixes it. |

## Uninstall

```bash
./install.sh --desinstalar   # removes shims, hook, and skill; leaves credentials and tripwires
```

To drop an account, first run `gcuenta purgar <id>`: it deletes what the machine keeps for it,
and tells you what remains to do by hand — revoking access in Google
(myaccount.google.com/permissions), its session in the shared browser, and its line in the
configuration.

## License

MIT
