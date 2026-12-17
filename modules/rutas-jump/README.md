# <img src="../../design/assets/logo/symbol.svg" width="32" height="32" alt=""> rutas-jump

*English · [Español](README.es.md) · [Português](README.pt-PT.md)*

**Jump to any folder in your Google Drive (or anywhere else) from the terminal — without
memorising paths — and browse them in a local web dashboard.**

> Optional module of [harness-jump](../../README.md): it lives in `modules/rutas-jump/`, installs from there
> and does not depend on the rest of the harness.

`rutas-jump` scans one or more **roots** (e.g. My Drive, Shared drives and folders in your
home directory) and generates terminal shortcuts (`cd-proyectos`, `cd-sd-cliente`, `cd-home-dev`, …) automatically.
When you create, move or rename folders, the shortcuts regenerate themselves. It includes a **local web
dashboard** that groups each root into its own section, so you can see the whole tree, copy paths and commands, and
search instantly.

Built for people who work with a large Drive and do not want to memorise commands that also change
every time they reorganise their folders — and for anyone who does not feel comfortable navigating folders by hand
in the terminal.

> Cross-platform: **ChromeOS (Crostini) · macOS · Linux**. **Zero-dependency runtime**: only `bash`
> and, for the dashboard, `node` — the UI bundle comes **precompiled and versioned** in the repo.
> (You only need `npm` to *develop* the UI; see [Developing the UI](#-developing-the-ui).)

---

## ✨ What it does

- **Auto-generated `cd-*` shortcuts** — one alias per level-1 and level-2 folder under your base folder.
  `cd-drive` takes you to the root; `cd-proyectos-cliente` to `proyectos/cliente`.
- **They regenerate on their own** — when you create, move or rename folders, the dashboard's **🔄 Actualizar** button,
  `rutas-refresh` (or a cron job) updates the shortcuts. You never memorise a path that is going to change.
- **Local web dashboard** — UI built with **Adobe React Spectrum**. Each **root** (My Drive · Shared
  drives · Home) is a **top-level node** in the tree, with its alias (`cd-drive`/`cd-sd`/…)
  and *Copiar ruta* / *cd* buttons, expanding to its folder tree. ⭐ Favourites, instant
  search, light/dark theme and configurable accent colour. A single self-contained, offline HTML file.
- **Launchers per CLI** — the sidebar lists your CLIs (Claude Code, agy, codex…). You pick how it
  starts in the top bar and each folder gives you **a single copyable command**:
  `cd '<ruta>' && claude -c`. Defined in `launchers.json`, with no rebuild needed. None is required: one that is not
  installed on this computer shows in grey, without a command to copy, and the dashboard opens with the first one
  that is.
- **Command directory** — sections of copyable commands (Claude Code, git, etc.), completely
  configurable by you.
- **Configurable** — your base folder, port and title in a single file; with the harness-jump brand or with your own
  emoji and colour.
- **Chrome extension** — the same thing from the Google Drive website: on a folder page, a side panel and a
  button copy the command that opens your agent in its local copy. Dropbox and OneDrive as experimental. See
  [The Chrome extension](#-the-chrome-extension).

---

## 🚀 Installation

```bash
git clone https://github.com/elchamoluso/harness-jump.git
cd harness-jump/modules/rutas-jump
bash install.sh
```

The installer:
1. Detects your base folder (your Google Drive, if found) or asks you for it.
2. Writes your `rutas.config.sh`. If you already have one, it only changes what you pass (`--base`, `--port`,
   `--title`, `--emoji`, `--accent`): your roots, launchers, vault and comments stay as they are.
3. Generates the shortcuts by scanning that folder.
4. Wires up your `~/.bashrc` or `~/.zshrc` to load them in every new terminal.

Open a new terminal and try:

```bash
rutas-help     # lists all cd-* shortcuts
cd-drive       # jumps to the root of your base folder
rutas-jump      # opens the dashboard in the browser
```

### Non-interactive installation

```bash
bash install.sh --base "$HOME/Projects" --yes
```

Flags: `--base DIR · --port N · --title T · --emoji E · --accent "#RRGGBB" · --yes · --no-shell · --reiniciar`.
With `--reiniciar`, if the dashboard server is running, it restarts it with the new code (it does not start it if
it is stopped). harness-jump's `bootstrap.sh` passes it when installing and updating (`agentes actualizar`).

---

## ⚙️ Configuration

Everything lives in `rutas.config.sh` (created by `install.sh`; it is yours and is in `.gitignore`). It is read the way
bash reads it, with its quotes and `$HOME`, but without executing anything else: one assignment per line.

```sh
# Multi-root: one line per root  →  RUTAS_ROOT_N="label|path|prefix|maxdepth|filter"
#   empty prefix = My Drive (alias cd-*, var $DRIVE) · "sd"/"home" = cd-sd-*/cd-home-* and $DRIVE_SD/$DRIVE_HOME
#   filter: "" (all of level 1) | "whitelist:dev,secrets" (only those folders)
RUTAS_ROOT_1="My Drive|/mnt/chromeos/GoogleDrive/MyDrive||40|"
RUTAS_ROOT_2="Unidades Compartidas|/mnt/chromeos/GoogleDrive/SharedDrives|sd|6|"
RUTAS_ROOT_3="Linux (home)|$HOME|home|2|whitelist:dev"

RUTAS_BASE="$HOME"      # backwards-compat: single root if there is NO RUTAS_ROOT_*
RUTAS_START_DIR=""      # terminal starting dir (empty = $HOME)
RUTAS_PORT="7777"       # dashboard port
RUTAS_TITLE="Rutas"     # panel title
RUTAS_EMOJI=""          # empty = the harness-jump symbol; an emoji replaces it (also in the favicon)
RUTAS_ACCENT=""         # empty = the brand teal; or your colour, e.g. "#7c3aed"
```

After editing it, reload with `rutas-refresh` or open a new terminal.

The panel uses the harness-jump brand (the design system in `design/`, at the root of the repo): Phidi's symbol in
the sidebar and as the favicon, its teal, its neutrals and the Lexend and Martian Mono fonts, all inside the bundle.
`🗂️` and `#0070f3`, the defaults the installer used to write, count as "not customised".

### Personal shortcuts

Copy `custom-aliases.example.sh` to `custom-aliases.sh` (gitignored) and add your short aliases. They are
loaded **after** the auto-generated ones, so you can shorten long names. Always use
`$DRIVE/...` so it works on any machine:

```sh
alias cd-cli='cd "$DRIVE/proyectos/cliente-importante/entregables"'
```

### Adding command sections to the dashboard

Edit `commands.json`. Each object in `categories` is a **section** of the dashboard. Add yours:

```json
{
  "name": "Mis comandos",
  "icon": "🔧",
  "commands": [
    { "cmd": "docker compose up -d", "desc": "Levanta los servicios en segundo plano." }
  ]
}
```

Run `rutas-jump` (or `rutas-jump-build`) to reflect the change.

### Adding a CLI to the sidebar

Edit `launchers.json`. Each CLI has its `modos` (mutually exclusive, placed right after the binary and
able to be a subcommand) and its `toggles` (cumulative):

```json
{
  "id": "midcli", "name": "mi-cli", "icon": "🔧", "bin": "mi-cli",
  "modos":   [ { "id": "nueva", "label": "Nueva", "args": "" } ],
  "toggles": [ { "id": "yolo", "label": "Sin confirmar", "args": "--yes", "warn": true } ]
}
```

Check the flags against the binary's `--help`: **they are not interchangeable between CLIs** (in codex
`-c` is `--config`, not "continue"). Anything marked with `"warn": true` is not remembered across reloads.

Claude Code, agy and codex appear with their logo instead of their emoji: this is controlled by their `"logo"` field
(`claudecode`, `antigravity` or `codex`), in `launchers.json` and in the sections of `commands.json`.
A CLI without `logo`, or with one not included in the bundle, falls back to the `"icon"` emoji. The logos live
in `src/logos/` and are bundled at build time.

The dashboard checks whether each CLI is installed: its `bin` on the `PATH` or in the usual install folders
(`~/.local/bin`, `~/bin`, Homebrew, `~/.npm-global/bin`, nvm, Bun and Volta), because the server runs under launchd or
systemd with a short `PATH`. A `bin` given with its full path is checked right there. A `<bin>-shim` does not count, and
the optional `buscar` list says where else to look (codex uses it for the real binary behind harness-jump's shim). Each
entry must be an executable file and may start with `~` or with a `$VARIABLE`, such as `$AGENTES_CODEX_PREFIJO`; if
the variable has no value, that entry is skipped. A CLI that is not installed shows in grey: you can still pick it, but
it has no command to copy. If yours lives somewhere else, give its full path in `bin`, or add its folder to the server's
`PATH` (`EnvironmentVariables` in the plist, `Environment=` in the systemd unit).

### Machine-specific command sections

Anything that only makes sense on **this** computer goes in `commands.local.json` (same format,
in `.gitignore`). The generator merges it after `commands.json`, so the repo stays
generic and each environment adds its own without cluttering the project.

### Machine-specific CLIs and launchers

- `RUTAS_CLIS="claude"`: the sidebar shows only those CLIs from `launchers.json` (comma-separated
  ids; empty = all).
- `RUTAS_LANZADOR_<PREFIJO>`: a root opened with your own wrapper instead of `cd && claude`.
  With `RUTAS_ROOT_5="Cliente Acme|/ruta/a/Acme|acme|6|"` and `RUTAS_LANZADOR_ACME="mi-lanzador acme"`,
  the 📋 button on its folders copies:

  ```
  mi-lanzador acme 'subcarpeta/relativa' -c
  ```

  Without `cd` and only with Claude Code: the other CLIs show in grey there. It also omits toggles marked `warn`, because the launcher brings
  its own confirmations. The wrapper must accept `[subcarpeta] [argumentos de claude…]`.

### Environments that encrypt their credentials

If the machine keeps its tokens in a vault — for example with
`llave`, which encrypts them on a USB key with a PIN and
decrypts them into RAM — set the scope in `RUTAS_LLAVE_AMBITO` (in `rutas.config.sh`). From then on, the
dashboard **adapts automatically**:

- A banner at the top showing the real state of the vault: open, locked, USB key missing, or with
  **unencrypted** credentials on disk.
- While the scope is not open, the command you copy comes prefixed with the unlock step —
  CLIs read their tokens **on startup**, not afterwards:

  ```
  llave unlock personal && cd '/ruta/al/proyecto' && claude -c
  ```

  If unlocking fails, `&&` stops the chain and the CLI does not start blind without credentials.

With `RUTAS_LLAVE_AMBITO` empty (the default), no banner or prefix appears:
it is a normal paths dashboard. The PIN is always typed in your terminal; the app never asks for it,
runs nothing and never touches your secrets: to check the status it only tests **whether the manifest
files exist**, never their contents.

---

## 🖥️ The dashboard

| Command | Action |
|---|---|
| `rutas-jump` | Regenerates, serves and opens the dashboard in the browser |
| `rutas-jump-stop` | Stops the server |
| `rutas-jump-reiniciar` | If running, restarts it with the new code through its owner (the systemd unit, the LaunchAgent or nohup mode); if stopped, does not start it |
| `rutas-jump-build` | Only regenerates the HTML (without serving) — **node only** |
| `rutas-jump-rebuild` | Rebuilds the React Spectrum bundle from `src/` — **for developing the UI only (requires npm)** |

It is served at `http://localhost:7777`, **loopback only** (127.0.0.1), and there is no way to expose it to
the network: it has no authentication or TLS. It uses HTTP rather than `file://` because the ChromeOS host
browser cannot open files from the Linux container; on macOS/Linux it works the same way. `localhost`
is also a *secure context*, which the clipboard API requires. Requires `node`.

Every page load regenerates the dashboard, so **reloading = up-to-date folders**. The
**🔄 Actualizar** button in the sidebar also regenerates the `cd-*` aliases (`regenerate-rutas.sh`) and reloads.
Already-open terminals pick up the new aliases with `rutas-refresh`.

If a `rutas-jump.service` unit exists (user systemd), **it** owns the server and
`rutas-jump`/`rutas-jump-stop` run `systemctl --user start|stop`. On macOS, a LaunchAgent
`~/Library/LaunchAgents/com.rutas-jump.plist` (`launchctl`) does the same. Without either, it falls back to the usual
`nohup`+`pkill` mode.

### The Chrome extension API

The server also exposes an API for the rutas-jump Chrome extension (`extension/`), which brings the panel to
Google Drive, Dropbox and OneDrive. It only answers requests from a Chrome extension with permission for 127.0.0.1:
Chrome sets `Sec-Fetch-Site: none` and `Sec-Fetch-Mode: cors` on them, and no web page can set or spoof those headers.
Neither the dashboard nor any website can reach it, and it sends no CORS headers.

| Route | What it does |
|---|---|
| `GET /api/ext/datos` | Regenerates (fast path) and returns `datos.json`: the same data as the panel |
| `GET /api/ext/resolver?url=…&titulo=…&miga=…` | The folder from the index that is open on that page (one `miga` per breadcrumb) |
| `GET /api/ext/llave` | The state of the vault, same as `/api/llave` |
| `POST /api/ext/actualizar` | Refreshes aliases and panel, like the «Actualizar» button (with header `X-Rutas: 1`) |

`resolver.js` looks up the folder in this order: the Google Drive ID (on macOS, Drive stores it on each folder and
`xattr` reads it), the path from the URL (Dropbox, OneDrive and SharePoint) or from the breadcrumbs, and the tab name.
It only returns folders from the index. Each root's cloud comes from its path or from `RUTAS_NUBE_<PREFIJO>`
(`rutas.config.example.sh`).

### Persistent server on macOS (optional)

To make the server start automatically at login, create `~/Library/LaunchAgents/com.rutas-jump.plist`
with this content. Replace `/ruta/a/node` with the path to your `node` (`command -v node`; with Homebrew on Apple
Silicon it is usually `/opt/homebrew/bin/node`) and `/ruta/a/rutas-jump` with the repo path:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key><string>com.rutas-jump</string>
  <key>ProgramArguments</key>
  <array>
    <string>/ruta/a/node</string>
    <string>/ruta/a/rutas-jump/serve-dashboard.js</string>
  </array>
  <key>WorkingDirectory</key><string>/ruta/a/rutas-jump</string>
  <key>RunAtLoad</key><true/>
  <!-- Like Restart=on-failure: when the port is busy the server exits with 0 and should not retry -->
  <key>KeepAlive</key><dict><key>SuccessfulExit</key><false/></dict>
  <key>StandardOutPath</key><string>/ruta/a/rutas-jump/.serve.log</string>
  <key>StandardErrorPath</key><string>/ruta/a/rutas-jump/.serve.log</string>
</dict>
</plist>
```

Load it with `launchctl bootstrap gui/$(id -u) ~/Library/LaunchAgents/com.rutas-jump.plist`. From then on,
`rutas-jump` and `rutas-jump-stop` use it automatically.

- If your roots are in Google Drive, macOS asks for permission so `node` can read its files. Without it,
  regeneration waits until it times out and serves the last version.
- After updating `serve-dashboard.js`, restart it: `launchctl kickstart -k gui/$(id -u)/com.rutas-jump`.

---

## 🧩 The Chrome extension

The "Phidi · harness-jump" extension (`extension/`, Manifest V3) brings the dashboard to your cloud's web interface. On
a Google Drive folder page, it finds its local copy in the rutas-jump index and gives you the command that opens your
agent there, with your usual CLI, mode and modifiers:

- **A side panel** (the extension icon): "This folder", with its path and how it was found; "Search",
  "Favorites" and "Commands", just like in the dashboard; the status of the server and the vault. The agents that are
  not installed, or that have no command in that root, show in grey.
- **A button in the page**, at the bottom right (88 px from the edge, so it does not cover Drive's sidebar): collapsed,
  it shows only Phidi (with an amber dot if the command will not ask permission), and opens on hover or when reached by
  keyboard; on a touchscreen it stays open. It copies the command with one click and, if a modifier skips permission,
  says so in words. "⋯" opens the panel. Drag it by Phidi, and a click on Phidi (or Enter, or the
  arrow keys) moves it to another corner; when it opens, it grows inwards onto the screen. If there is no command to
  copy, the button explains why and opens the panel. You can turn it off in the options.

The folder is matched by Google Drive ID on macOS (exact) and, where that is unavailable (ChromeOS), by the page's
breadcrumbs or by its name. If several folders match, you pick one and the extension remembers it in that browser. A
shared drive that Google Drive mounts with a number ("Team (1)") is matched by the name the web shows, "Team". If the
folder is not in the index (deeper than its root's `maxdepth`, or outside your roots), it tells you and offers to search
for it.

**Installing it:**

1. Start rutas-jump (`rutas-jump`): the extension talks to it.
2. Install it from the [Chrome Web Store](https://chromewebstore.google.com/detail/jgcebcpemnbojnlnakmfjkchjpnhahed).
   To try changes from your clone, load it unpacked instead (no npm): `chrome://extensions` → "Developer mode" →
   "Load unpacked" → the `modules/rutas-jump/extension/` folder. Keep only one of the two, or you will have two
   identical panels.
3. If your rutas-jump is not on port 7777, set it in the extension's options ("Test" checks the connection).
4. Dropbox and OneDrive are enabled in the options: Chrome asks you for permission to read that site.

After an update (the store's comes by itself; the unpacked one, with ↻ in `chrome://extensions`), also reload any
open Drive tabs: the button comes back with them. Until then, the old version removes itself cleanly.

It has the same ID on every computer (the `key` in its manifest), so it keeps your settings even if you load it from
another folder. **Privacy:** it talks only to rutas-jump on 127.0.0.1 and sends nothing outside the computer. It never
runs anything: it copies the command to the clipboard when you click. Modifiers with a warning (such as
`--dangerously-skip-permissions`) stay in browser memory and reset to their default when you close it.

`python3 empaquetar-extension.py` outputs the zip for the Chrome Web Store in `dist/` (without the `key`, which the
store does not accept). Installed from the store, the store assigns the ID, and rutas-jump accepts it just the same.
The store listing text is in [`tienda/ficha.md`](tienda/ficha.md), and its privacy policy is in
[`tienda/privacy.md`](tienda/privacy.md). Notes for agents are in `extension/AGENTS.md`.

---

## 🎨 Developing the UI

The dashboard interface is a **React + Adobe React Spectrum** app in `src/`. It is compiled with
**esbuild** into a single self-contained bundle `ui/dashboard.bundle.js` (all Spectrum CSS is
inlined; zero CDN, 100% offline). **That bundle is versioned in the repo**: that is why normal use only
needs `node` — `generate-dashboard.js` simply injects the committed bundle + the scan data
(`window.DATA`) into `dashboard.template.html`.

```bash
npm install        # once (pulls react + @adobe/react-spectrum + esbuild)
npm run build      # rebuilds ui/dashboard.bundle.js   (or: rutas-jump-rebuild)
npm run build:watch  # incremental rebuild while you edit src/
```

After editing `src/`, **rebuild and commit `ui/dashboard.bundle.js`** — editing `src/` without rebuilding
changes nothing (the dashboard uses the committed bundle). Never edit `dashboard.html` (generated) or
`ui/dashboard.bundle.js` (compiled) by hand.

---

## 🔄 Keeping it updated automatically (optional)

Add this to your `crontab -e` (Linux/ChromeOS) to regenerate every 30 minutes:

```cron
*/30 * * * * /bin/bash "/ruta/a/harness-jump/modules/rutas-jump/regenerate-rutas.sh" >/dev/null 2>&1
```

Without cron (on macOS, for instance), simply use the dashboard's **🔄 Actualizar** button or run
`rutas-refresh` whenever you reorganise folders.

---

## 🧭 Platform notes

- **ChromeOS (Crostini):** usual base `/mnt/chromeos/GoogleDrive/MyDrive`. The dashboard opens in
  the **container's** Chromium via `localhost`. To have it as an app with its own window and icon
  in the launcher: a `systemd --user` unit that keeps the server up and a `.desktop` file that
  waits for `/health` and opens `chromium --app=http://localhost:7777`. A PWA installed from the
  host's Chrome will **not** work: if the container is off, that window does not start it.
- **macOS:** usual base `~/Library/CloudStorage/GoogleDrive-<cuenta>/<Mi unidad>` (the root's
  name depends on the system language). `install.sh` detects it automatically.
- **Linux:** any folder or a Drive mounted with rclone/insync.

---

## 📁 Project structure

```
install.sh              # Cross-platform installer
loader.sh               # Entry point (sourced by your shell rc)
regenerate-rutas.sh     # Scans the base → generates the cd-* aliases
rutas.lib.sh            # Functions (rutas-jump, rutas-help, rutas-refresh…)
config.js               # Shared reader for rutas.config.sh with bash rules (Node, no-npm runtime)
generate-dashboard.js   # Injects data + bundle into dashboard.html (Node, no-npm runtime)
serve-dashboard.js      # Serves the dashboard over HTTP, and the extension API (Node, no-npm runtime)
resolver.js             # Maps the open folder in Google Drive, Dropbox or OneDrive to the index (for the extension)
extension/              # The Chrome extension (MV3): side panel, in-page button, options and languages
marca-extension.sh      # Copies the brand from design/ to extension/ (--comprobar: check it is up to date)
tienda/                 # The Chrome Web Store listing and the extension's privacy policy
empaquetar-extension.py # The extension zip for the Chrome Web Store, in dist/
dashboard.template.html # Minimal shell: #root + /*__DATA__*/ and /*__BUNDLE__*/ markers
src/                    # React + React Spectrum UI (edit it here)
src/logos/              # The CLI logos (Lobe Icons, MIT) bundled inside
build.js                # esbuild: src/ → ui/dashboard.bundle.js (build-time, npm)
ui/dashboard.bundle.js  # Precompiled, VERSIONED bundle (what is actually served)
package.json            # Build-time deps (react, @adobe/react-spectrum, esbuild)
commands.json           # Copyable command sections (edit it)
launchers.json          # Sidebar CLIs and their modifiers (edit it)
rutas.config.example.sh # Configuration template
custom-aliases.example.sh # Personal shortcuts template
AGENTS.md               # Notes for AI agents
VERSION                 # Module version
tests/         # One suite per area (bash, offline, never touches your $HOME); ejecutar.sh runs them all, as does CI
```

Run the tests from the root of the harness (all suites, or a single one):

```bash
bash modules/rutas-jump/tests/ejecutar.sh
bash modules/rutas-jump/tests/alias.sh
```

---

## 📝 Licence

[MIT](LICENSE) · Made by **Jesús Ferreira** ([@elchamoluso](https://github.com/elchamoluso)).

The Claude Code, Codex and agy (Antigravity) logos are from [Lobe Icons](https://github.com/lobehub/lobe-icons)
(MIT, `src/logos/LICENSE`). The trademarks belong to Anthropic, OpenAI and Google: here they only identify
each CLI and do not imply that any of those companies endorses this project.

The bundle includes the Lexend and Martian Mono fonts under the SIL Open Font License 1.1: their licence texts are in
`design/assets/fonts/`.
