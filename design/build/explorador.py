#!/usr/bin/env python3
"""Writes the design system's explorer (design/index.html), and the component reference and the colour page
(design/docs/components.md and color.md) in English, Spanish and Portuguese from Portugal.

Standard library only (Python 3.9+). From the repo root:

    python3 design/build/explorador.py            write the files
    python3 design/build/explorador.py --check    exit 1 if any is stale, or a translation is missing
    python3 design/build/explorador.py --textos   add the texts still to translate to build/textos.json, empty

The texts of the two pages come in English, from here and from the tokens; build/textos.json gives each of them, by its
English text, in Spanish and in Portuguese.

The explorer is one self-contained page: the token CSS and the fonts go inside it, so it opens straight from disk.
Images stay as files under design/assets. Each component's markup lives once, in SNIPPETS: the page renders it in light
and in dark, and components.md prints it.
"""
import base64
import html
import json
import re
import sys
import textwrap
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import color as C  # noqa: E402
import marca  # noqa: E402

DESIGN = Path(__file__).resolve().parent.parent
REPO = DESIGN.parent
T = marca.T
LOGOS = REPO / "modules" / "rutas-jump" / "src" / "logos"

# ---------------------------------------------------------------- the components, once

SNIPPETS = [
    ("buttons", "Buttons",
     "Primary for the one main action of a view; secondary for the rest; ghost inside toolbars. Icons at 16 px. A "
     "disabled button turns neutral.",
     '''<div class="demo-row">
  <button class="hj-btn hj-btn--primary">{icon:copy} Copy command</button>
  <button class="hj-btn hj-btn--secondary">{icon:folder} Copy path</button>
  <button class="hj-btn hj-btn--ghost">{icon:refresh} Refresh</button>
  <button class="hj-btn hj-btn--secondary hj-btn--icon" aria-label="More">{icon:more}</button>
  <button class="hj-btn hj-btn--primary" disabled>Disabled</button>
</div>'''),
    ("copy", "Copy button",
     "Set data-state=\"copied\" for about 1.5 s after writing to the clipboard: the label turns into a check, with a "
     "small jump.",
     '''<div class="demo-row">
  <button class="hj-btn hj-btn--secondary hj-btn--sm hj-copy" data-state="idle">
    <span class="hj-copy__idle">{icon:copy} Copy cd</span>
    <span class="hj-copy__done">{icon:check} Copied</span>
  </button>
  <button class="hj-btn hj-btn--secondary hj-btn--sm hj-copy" data-state="copied">
    <span class="hj-copy__idle">{icon:copy} Copy cd</span>
    <span class="hj-copy__done">{icon:check} Copied</span>
  </button>
</div>'''),
    ("launch", "Launch button",
     "The main action: it copies the whole command that opens the chosen agent in that folder. It never runs anything, "
     "so the label starts with Copy; the line below says what the command will do. The agent's logo sits on a white "
     "plate, so every logo keeps its own colours.",
     '''<button class="hj-btn hj-btn--primary hj-btn--block hj-launch">
  <span class="hj-launch__logo"><img src="{logo:claudecode}" alt=""></span>
  <span class="hj-launch__label">Copy command<small>Continue in Claude Code</small></span>
</button>'''),
    ("agents", "Agent picker",
     "A radio group of the CLIs in launchers.json, as tiles: the CLI's own logo, on the white plate in both themes, "
     "over its command name. Three fit side by side even in a side panel at its narrowest (320 px).",
     '''<div class="hj-cli" role="radiogroup" aria-label="Agent">
  <label class="hj-cli__opt"><input type="radio" name="cli-{t}" checked><img src="{logo:claudecode}" alt=""><span class="hj-cli__name">claude</span></label>
  <label class="hj-cli__opt"><input type="radio" name="cli-{t}"><img src="{logo:codex}" alt=""><span class="hj-cli__name">codex</span></label>
  <label class="hj-cli__opt"><input type="radio" name="cli-{t}"><img src="{logo:antigravity}" alt=""><span class="hj-cli__name">agy</span></label>
</div>'''),
    ("modes", "Session mode",
     "A segmented control: start a new session, continue the last one, or pick one to resume. The selected segment "
     "is raised: lighter than its track in both themes.",
     '''<div class="hj-seg" role="radiogroup" aria-label="Session">
  <label><input type="radio" name="mode-{t}">New</label>
  <label><input type="radio" name="mode-{t}" checked>Continue</label>
  <label><input type="radio" name="mode-{t}">Resume</label>
</div>'''),
    ("switches", "Switches",
     "One per launcher toggle. A toggle marked warn in launchers.json uses hj-switch--warn: amber when on, with a note "
     "that says what it allows. Warn toggles are never saved: they start on, every time.",
     '''<div class="demo-stack">
  <label class="hj-switch">
    <input type="checkbox" role="switch">
    <span class="hj-switch__track"></span>
    <span class="hj-switch__text"><span class="hj-switch__label">Opus</span><code>--model opus</code></span>
  </label>
  <label class="hj-switch hj-switch--warn">
    <input type="checkbox" role="switch" checked>
    <span class="hj-switch__track"></span>
    <span class="hj-switch__text"><span class="hj-switch__label">Skip permissions</span><code>--dangerously-skip-permissions</code></span>
  </label>
  <p class="hj-note hj-note--warn">{icon:warning}<span>The agent will run commands without asking. Use it only in folders you trust.</span></p>
</div>'''),
    ("chips", "Chips",
     "Aliases in teal; paths in grey. The renderer shortens a long path at a / so the folder name always shows, and "
     "puts the whole path in title; the CSS ellipsis, from the start, is only a safety net. Both are buttons when they "
     "copy something.",
     '''<div class="demo-row">
  <button class="hj-chip hj-chip--alias">cd-harness</button>
  <span class="hj-chip hj-chip--path" style="max-width: 240px" title="/Users/you/Drive/Projects/harness-jump/design"><bdi>…/harness-jump/design</bdi></span>
</div>'''),
    ("status", "Connection status",
     "One line at the top of the panel. data-state: ok, busy, locked (the vault), off (the local server) or error.",
     '''<div class="demo-stack">
  <span class="hj-status" data-state="ok">Connected to 127.0.0.1:7777</span>
  <span class="hj-status" data-state="busy">Finding this folder…</span>
  <span class="hj-status" data-state="locked">Vault locked</span>
  <span class="hj-status" data-state="off">Local server off</span>
  <span class="hj-status" data-state="error">Something went wrong</span>
</div>'''),
    ("toast", "Toast",
     "The confirmation after a copy: inverse colours and the symbol, Phidi's face, coming in with a small jump; gone "
     "after about 2 s. role=\"status\" so screen readers hear it.",
     '''<div class="hj-toast" role="status">
  <img class="hj-toast__symbol" src="{asset:logo/symbol.svg}" alt="">
  <span><strong>Copied.</strong> Paste it in your terminal.</span>
</div>'''),
    ("command", "Command block",
     "The exact command the button copies: one line, single quotes, no trailing newline. Risky flags in amber. The "
     "renderer puts a <wbr> after each / of the path, so a long command wraps between folders; continuation lines "
     "hang past the prompt. A flag moves to the next line whole, and breaks at its own hyphens only in a panel "
     "narrower than the flag.",
     '''<pre class="hj-cmd"><span class="hj-cmd__prompt">$ </span>cd '/<wbr>Users/<wbr>you/<wbr>Drive/<wbr>Projects/<wbr>harness-jump' && claude -c <span class="hj-cmd__flag--warn">--dangerously-skip-permissions</span></pre>'''),
    ("notes", "Notes",
     "Short messages inside a view: info in iris, warnings in amber, errors in rose. One sentence, two at most.",
     '''<div class="demo-stack">
  <p class="hj-note hj-note--info">{icon:info}<span>This folder is deeper than the index goes. Search for it instead.</span></p>
  <p class="hj-note hj-note--warn">{icon:warning}<span>Two folders share this name. Pick the right one.</span></p>
  <p class="hj-note hj-note--danger">{icon:warning}<span>The local server did not answer. Is rutas-jump running?</span></p>
</div>'''),
    ("fields", "Search field and keys",
     "Inputs take the strong line (3:1) and the iris focus ring.",
     '''<div class="demo-stack">
  <div>
    <label class="hj-label" for="q-{t}">Search folders</label>
    <input class="hj-input" id="q-{t}" placeholder="harness, design, notes…">
  </div>
  <p class="demo-small">Press <kbd class="hj-kbd">/</kbd> to search.</p>
</div>'''),
    ("empty", "Empty states",
     "Phidi carries the empty and waiting states: asleep when the local server is off, unsure when two folders "
     "match.",
     '''<div class="demo-row demo-row--top">
  <div class="hj-empty"><img src="{asset:mascot/phidi-asleep.svg}" alt=""><strong>The local server is off</strong><span>Start rutas-jump on this computer and try again.</span></div>
  <div class="hj-empty"><img src="{asset:mascot/phidi-unsure.svg}" alt=""><strong>Two folders match</strong><span>Choose one; this browser will remember it.</span></div>
</div>'''),
    ("brand", "Brand header",
     "The symbol and the name at the top of a view. The hyphen takes the brand teal, as in the logo.",
     '''<a class="hj-brand" href="#top"><img class="hj-brand__symbol" src="{asset:logo/symbol.svg}" alt=""><span class="hj-brand__name">harness<b>-</b>jump</span></a>'''),
]

PANEL = '''<div class="demo-panel">
  <header class="demo-panel__head">
    <a class="hj-brand" href="#top"><img class="hj-brand__symbol" src="{asset:logo/symbol.svg}" alt=""><span class="hj-brand__name">harness<b>-</b>jump</span></a>
    <button class="hj-btn hj-btn--ghost hj-btn--icon hj-btn--sm" aria-label="Refresh">{icon:refresh}</button>
  </header>
  <span class="hj-status" data-state="ok">Connected to 127.0.0.1:7777</span>
  <section class="hj-card demo-panel__card">
    <span class="hj-label">This folder</span>
    <div class="demo-panel__folder">{icon:folder}<strong>harness-jump</strong></div>
    <span class="hj-chip hj-chip--path" title="/Users/you/Drive/Projects/harness-jump"><bdi>…/Drive/Projects/harness-jump</bdi></span>
    <span class="hj-label">Agent</span>
    <div class="hj-cli" role="radiogroup" aria-label="Agent">
      <label class="hj-cli__opt"><input type="radio" name="p-cli-{t}" checked><img src="{logo:claudecode}" alt=""><span class="hj-cli__name">claude</span></label>
      <label class="hj-cli__opt"><input type="radio" name="p-cli-{t}"><img src="{logo:codex}" alt=""><span class="hj-cli__name">codex</span></label>
      <label class="hj-cli__opt"><input type="radio" name="p-cli-{t}"><img src="{logo:antigravity}" alt=""><span class="hj-cli__name">agy</span></label>
    </div>
    <div class="hj-seg" role="radiogroup" aria-label="Session">
      <label><input type="radio" name="p-mode-{t}">New</label>
      <label><input type="radio" name="p-mode-{t}" checked>Continue</label>
      <label><input type="radio" name="p-mode-{t}">Resume</label>
    </div>
    <label class="hj-switch hj-switch--warn">
      <input type="checkbox" role="switch" checked>
      <span class="hj-switch__track"></span>
      <span class="hj-switch__text"><span class="hj-switch__label">Skip permissions</span><code>--dangerously-skip-permissions</code></span>
    </label>
    <button class="hj-btn hj-btn--primary hj-btn--block hj-launch">
      <span class="hj-launch__logo"><img src="{logo:claudecode}" alt=""></span>
      <span class="hj-launch__label">Copy command<small>Continue in Claude Code</small></span>
    </button>
    <pre class="hj-cmd"><span class="hj-cmd__prompt">$ </span>cd '/<wbr>Users/<wbr>you/<wbr>Drive/<wbr>Projects/<wbr>harness-jump' && claude -c <span class="hj-cmd__flag--warn">--dangerously-skip-permissions</span></pre>
    <div class="demo-row">
      <button class="hj-btn hj-btn--secondary hj-btn--sm hj-copy" data-state="idle"><span class="hj-copy__idle">{icon:copy} cd</span><span class="hj-copy__done">{icon:check} Copied</span></button>
      <button class="hj-btn hj-btn--secondary hj-btn--sm hj-copy" data-state="idle"><span class="hj-copy__idle">{icon:copy} Path</span><span class="hj-copy__done">{icon:check} Copied</span></button>
      <button class="hj-chip hj-chip--alias">cd-harness</button>
    </div>
  </section>
</div>'''


def data_uri(path, mime):
    return f"data:{mime};base64," + base64.b64encode(Path(path).read_bytes()).decode()


def expand(snippet, theme, for_docs=False):
    def sub(m):
        kind, arg = m.group(1), m.group(2)
        if kind == "t":
            return theme
        if kind == "icon":
            return f"<!-- icon: {arg} -->" if for_docs else marca.ui_icon(arg, 16)
        if kind == "logo":
            return f"logos/{arg}.svg" if for_docs else data_uri(LOGOS / f"{arg}.svg", "image/svg+xml")
        if kind == "asset":
            return f"assets/{arg}"
        raise KeyError(kind)
    return re.sub(r"\{(t|icon|logo|asset)(?::([^}]+))?\}", sub, snippet)


# ---------------------------------------------------------------- page sections

def swatch(name, hexv, note=""):
    on = "#15161A" if C.contrast("#15161A", hexv) >= C.contrast("#FFFFFF", hexv) else "#FFFFFF"
    return (f'<figure class="sw"><div class="sw__chip" style="background:{hexv};color:{on}">{hexv}</div>'
            f'<figcaption><b>{html.escape(name)}</b><span>{html.escape(note)}</span></figcaption></figure>')


def badge(r, need):
    ok = r >= need
    return f'<span class="ratio{"" if ok else " ratio--bad"}">{r:.2f}<em>{"pass" if ok else "fail"}</em></span>'


def sec_color():
    th = {m: marca.T["theme"][m] for m in ("light", "dark")}
    res = {m: {k: marca.col(v) for k, v in th[m].items()} for m in th}
    brand = [("Teal", "teal.500", "The brand colour"), ("Ink", "neutral.925", "Text; the symbol's head"),
             ("Iris", "iris.500", "Support, focus"), ("Mist", "neutral.25", "Light background"),
             ("Night", "neutral.950", "Dark background"), ("Glint", "teal.glint", "Gradient start")]
    s = '<div class="sw-grid">' + "".join(swatch(n, marca.col(r), u) for n, r, u in brand) + "</div>"
    s += ('<div class="grad"></div><p class="grad-note">Iridescent gradient: Glint → Iris, only for Phidi\'s '
          'chelicerae. Never a background, a button or text.</p>')
    rows = ""
    for rule in T["contrast_checks"]:
        for on in rule["on"]:
            cells = ""
            for m in ("light", "dark"):
                fg, bg = res[m][rule["fg"]], res[m][on]
                cells += (f'<td><span class="pair" style="background:{bg};color:{fg}">Aa</span>'
                          f'{badge(C.contrast(fg, bg), rule["min"])}</td>')
            rows += f'<tr><th><code>{rule["fg"]}</code> on <code>{on}</code></th><td>{rule["min"]}:1</td>{cells}</tr>'
    s += ('<h3>Contrast, measured</h3><p class="lead">Every pair the components use, in both themes (WCAG 2.2). '
          'The test suite fails if one drops under its minimum.</p>'
          f'<div class="tbl"><table><thead><tr><th>Pair</th><th>Needs</th><th>Light</th><th>Dark</th></tr></thead>'
          f'<tbody>{rows}</tbody></table></div>')
    lay = ""
    for m in ("light", "dark"):
        cols = {k: marca.col(v) for k, v in T["layer"][m].items()}
        bg = res[m]["bg"]
        row = "<span></span>" + "".join(f'<div class="layer"><i style="background:{v}"></i><b>{k}</b><code>{v}</code>'
                                        f'</div>' for k, v in cols.items())
        sims = ""
        for kind in ("deutan", "protan", "tritan"):
            sims += (f'<span class="sim">{kind}</span>'
                     + "".join(f'<i class="sim" style="background:{C.cvd(v, kind)}"></i>' for v in cols.values()))
        lay += f'<div class="layers" style="background:{bg}" data-theme="{m}">{row}{sims}</div>'
    s += ('<h3>The four layers</h3><p class="lead">For diagrams of the architecture: cloud, local, shield and agent. '
          'They stay apart for normal vision and for the three colour-vision deficiencies.</p>' + lay)
    ans = T["ansi"]
    names = ["black", "red", "green", "yellow", "blue", "magenta", "cyan", "white"]
    term = "".join(f'<span style="color:{ans[n]}">{n}</span> ' for n in names[1:])
    term2 = "".join(f'<span style="color:{ans["bright_" + n]}">{n}</span> ' for n in names[1:])
    dim = ans["bright_black"]
    s += ('<h3>Terminal (ANSI)</h3><p class="lead">For terminal themes and screenshots, on its own dark background in '
          'both themes; never for the interface.</p>'
          f'<pre class="term" style="background:{ans["background"]};color:{ans["foreground"]}">'
          f'<span style="color:{ans["cursor"]}">$</span> agentes doctor\n<span style="color:{dim}">normal </span>{term}'
          f'\n<span style="color:{dim}">bright </span>{term2}</pre>')
    return s


def sec_type():
    F = T["font"]
    sizes = "".join(f'<div class="ts"><code>{k} · {v}px</code><span style="font-size:{v}px">Copy the command, '
                    f'jump to the folder</span></div>' for k, v in F["size"].items() if v <= 36)
    return (f'<div class="type-pair"><div><p class="type-name">Lexend</p><p class="type-sample" '
            f'style="font-weight:700;letter-spacing:-0.03em">harness-jump</p><p>Display and interface. Designed to '
            f'read easily; variable weight from 100 to 900. SIL OFL 1.1.</p></div>'
            f'<div><p class="type-name">Martian Mono</p><p class="type-sample mono">claude -c</p><p>Commands, paths and '
            f'aliases. Variable weight and width; commands use the 87.5 % width to fit more. SIL OFL 1.1.</p></div>'
            f'</div><h3>Scale</h3>{sizes}')


def sec_logo():
    a = "assets/logo/"
    return (f'<div class="logo-grid">'
            f'<figure class="lg lg--light"><img src="{a}lockup-light.svg" alt="" style="height:64px"><figcaption>'
            f'lockup-light.svg</figcaption></figure>'
            f'<figure class="lg lg--dark"><img src="{a}lockup-dark.svg" alt="" style="height:64px"><figcaption>'
            f'lockup-dark.svg</figcaption></figure>'
            f'<figure class="lg lg--light"><img src="{a}symbol.svg" alt="" style="height:96px"><figcaption>symbol.svg'
            f'</figcaption></figure>'
            f'<figure class="lg lg--light"><img src="{a}symbol-small.svg" alt="" style="height:96px"><figcaption>'
            f'symbol-small.svg · for 16 px</figcaption></figure>'
            f'<figure class="lg lg--light"><img src="{a}lockup-mono-black.svg" alt="" style="height:44px"><figcaption>'
            f'lockup-mono-black.svg</figcaption></figure>'
            f'<figure class="lg lg--dark"><img src="{a}lockup-mono-white.svg" alt="" style="height:44px"><figcaption>'
            f'lockup-mono-white.svg</figcaption></figure></div>'
            f'<div class="sizes">' + "".join(
                f'<figure><img src="assets/favicon/favicon-{n}.png" alt="" width="{n}" height="{n}">'
                f'<figcaption>{n}</figcaption></figure>' for n in (16, 32, 48))
            + '<figure><img src="assets/icons/extension/icon-128.png" alt="" width="128" height="128" '
              'style="margin:-16px"><figcaption>extension 128 · 96 of art</figcaption></figure>'
              '<figure><img src="assets/icons/app/icon-192.png" alt="" width="192" height="192"><figcaption>app 192'
              '</figcaption></figure></div>'
              '<p class="lead">At real size. Under 24 px the small symbol, drawn pixel by pixel for 16 px; under 64 px '
              'no chelicerae.</p>')


def sec_mascot():
    uses = {"idle": "Default; about pages", "hanging": "Loading; welcome", "jump": "Copied; success",
            "search": "Resolving the folder", "unsure": "Two folders match", "asleep": "Local server off"}
    return '<div class="poses">' + "".join(
        f'<figure class="pose-{p}"><img src="assets/mascot/phidi-{p}.svg" alt="{html.escape(marca.POSES[p][1])}">'
        f'<figcaption><b>{p}</b><span>{uses[p]}</span></figcaption></figure>' for p in marca.POSES) + "</div>"


def sec_components():
    out = ('<div class="panels"><div class="hj-app panel-demo" data-theme="light">' + expand(PANEL, "pl")
           + '</div><div class="hj-app panel-demo" data-theme="dark">' + expand(PANEL, "pd") + "</div></div>")
    for sid, title, desc, snip in SNIPPETS:
        out += (f'<section class="comp" id="c-{sid}"><h3>{html.escape(title)}</h3><p class="lead">{html.escape(desc)}'
                f'</p><div class="comp__demos"><div class="hj-app comp__demo" data-theme="light">{expand(snip, "l")}'
                f'</div><div class="hj-app comp__demo" data-theme="dark">{expand(snip, "d")}</div></div>'
                f'<details><summary>Markup</summary><pre><code>{html.escape(expand(snip, "x", True))}</code></pre>'
                f'</details></section>')
    return out


def sec_tokens():
    sp = "".join(f'<div class="spc"><code>space-{k.replace(".", "-")} · {v}px</code><i style="width:{v}px"></i></div>'
                 for k, v in T["space"].items() if v)
    rd = "".join(f'<div class="rad"><i style="border-radius:{v if isinstance(v, str) else str(v) + "px"}"></i>'
                 f'<code>{k}</code></div>' for k, v in T["radius"].items())
    sh = "".join(f'<div class="shd" style="box-shadow:var(--hj-shadow-{k})"><code>shadow-{k}</code></div>'
                 for k in T["shadow"]["light"])
    mo = "".join(f'<tr><th><code>{k}</code></th><td>{v}</td></tr>' for k, v in T["motion"]["duration"].items())
    mo += "".join(f'<tr><th><code>ease-{k}</code></th><td><code>{v}</code></td></tr>'
                  for k, v in T["motion"]["easing"].items())
    return (f'<h3>Space</h3><div class="spcs">{sp}</div><h3>Radius</h3><div class="rads">{rd}</div>'
            f'<h3>Shadow</h3><div class="shds hj-app">{sh}</div>'
            f'<h3>Motion</h3><div class="tbl"><table><tbody>{mo}</tbody></table></div>'
            f'<p class="lead">{code_ticks(html.escape(T["motion"]["about"]))}</p>')


def code_ticks(text):
    """`x` → <code>x</code>."""
    return re.sub(r"`([^`]+)`", r"<code>\1</code>", text)


def sec_banners():
    return ('<figure class="ban"><img src="assets/banners/readme-light.svg" alt=""><figcaption>readme-light.svg · '
            '1280 × 320</figcaption></figure><figure class="ban"><img src="assets/banners/readme-dark.svg" alt="">'
            '<figcaption>readme-dark.svg · 1280 × 320</figcaption></figure><figure class="ban"><img src="assets/banners/social.png" '
            'alt=""><figcaption>social.png · 1280 × 640, for GitHub\'s social preview</figcaption></figure>')


PAGE_CSS = """
body{margin:0}
.wrap{max-width:1160px;margin:0 auto;padding:0 28px 96px}
.top{position:sticky;top:0;z-index:5;display:flex;align-items:center;gap:20px;padding:12px 28px;
  background:color-mix(in srgb,var(--hj-bg) 88%,transparent);backdrop-filter:blur(10px);border-bottom:1px solid var(--hj-line)}
.top nav{display:flex;gap:16px;flex-wrap:wrap;font-size:13px}
.top nav a{color:var(--hj-muted);text-decoration:none}.top nav a:hover{color:var(--hj-ink)}
.top .hj-seg{margin-left:auto}
.hero{display:grid;grid-template-columns:1.1fr .9fr;gap:32px;align-items:center;padding:56px 0 24px}
.hero h1{font:700 clamp(40px,6vw,64px)/1 var(--hj-font-display);letter-spacing:-.03em;margin:0 0 16px}
.hero h1 b{color:var(--hj-accent);font-weight:inherit}
.hero p{font-size:18px;color:var(--hj-muted);max-width:52ch;margin:0 0 12px}
.hero img{width:100%;max-width:360px;justify-self:center}
h2{font:700 30px/1.1 var(--hj-font-display);letter-spacing:-.02em;margin:72px 0 8px;scroll-margin-top:72px}
h3{font:600 18px/1.3 var(--hj-font-ui);margin:36px 0 6px}
.lead{color:var(--hj-muted);margin:0 0 16px;max-width:75ch}
.sw-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(160px,1fr));gap:12px}
.sw{margin:0}.sw__chip{height:84px;border-radius:12px;display:flex;align-items:flex-end;padding:10px;font:500 12px var(--hj-font-mono);
  box-shadow:inset 0 0 0 1px var(--hj-line)}
.sw figcaption{display:grid;padding:8px 2px;font-size:13px}.sw figcaption span{color:var(--hj-muted)}
.grad{margin:16px 0 6px;height:40px;border-radius:12px;background:var(--hj-gradient-iridescent)}
.grad-note{margin:0 0 8px;font-size:13px;color:var(--hj-muted)}
.tbl{overflow-x:auto;border:1px solid var(--hj-line);border-radius:12px;background:var(--hj-surface)}
table{border-collapse:collapse;width:100%;font-size:13px}
th,td{text-align:left;padding:8px 12px;border-bottom:1px solid var(--hj-line);vertical-align:middle;white-space:nowrap}
th{font-weight:500}tr:last-child th,tr:last-child td{border-bottom:0}
.pair{display:inline-grid;place-items:center;width:44px;height:28px;border-radius:6px;margin-right:8px;font-weight:600;
  box-shadow:inset 0 0 0 1px rgb(127 127 127/.25)}
.ratio{font:500 12px var(--hj-font-mono)}.ratio em{font-style:normal;margin-left:6px;padding:2px 6px;border-radius:4px;
  background:var(--hj-accent-soft);color:var(--hj-accent-text)}
.ratio--bad em{background:var(--hj-danger-soft);color:var(--hj-danger-text)}
.layers{border-radius:12px;padding:16px;margin:0 0 12px;display:grid;grid-template-columns:72px repeat(4,minmax(0,1fr));gap:10px 12px;align-items:center;
  color:var(--hj-ink);border:1px solid var(--hj-line)}
.layer{display:grid;gap:4px;font-size:13px}.layer i{height:40px;border-radius:8px}.layer code{color:var(--hj-muted);font-size:11px}
span.sim{font-size:12px;color:var(--hj-muted)}i.sim{display:block;height:14px;border-radius:4px}
.term{padding:16px 18px;border-radius:12px;font:14px/1.7 var(--hj-font-mono);overflow-x:auto;border:1px solid var(--hj-line)}
.type-pair{display:grid;grid-template-columns:1fr 1fr;gap:20px}
.type-pair>div{background:var(--hj-surface);border:1px solid var(--hj-line);border-radius:14px;padding:20px}
.type-name{margin:0;color:var(--hj-muted);font-size:13px}.type-sample{font-size:48px;margin:8px 0;line-height:1.1}
.type-sample.mono{font-family:var(--hj-font-mono);font-weight:500;font-stretch:87.5%}
.ts{display:grid;grid-template-columns:120px 1fr;align-items:baseline;gap:16px;padding:6px 0;border-bottom:1px solid var(--hj-line)}
.ts code{color:var(--hj-muted);font-size:12px}
.sizes+.lead,.tbl+.lead{margin-top:12px}
.logo-grid{display:grid;grid-template-columns:repeat(2,1fr);gap:12px}
.lg{margin:0;border-radius:14px;padding:28px;display:grid;place-items:center;gap:14px;border:1px solid var(--hj-line)}
.lg--light{background:#F3FAF8;color:#56605E}.lg--dark{background:#111316;color:#9AA7A4}
.lg figcaption{font:12px var(--hj-font-mono)}
.sizes{display:flex;gap:28px;align-items:flex-end;margin-top:16px;flex-wrap:wrap}
.sizes figure{margin:0;display:grid;justify-items:center;gap:6px;font:12px var(--hj-font-mono);color:var(--hj-muted)}
.sizes img{image-rendering:auto}
.poses{display:grid;grid-template-columns:repeat(3,1fr);gap:12px}
.poses figure{margin:0;background:var(--hj-surface);border:1px solid var(--hj-line);border-radius:14px;padding:16px;display:grid;justify-items:center;gap:12px}
.poses img{width:180px;height:180px}.poses .pose-hanging img{margin-top:-17px}.poses figcaption{display:grid;justify-items:center;font-size:13px}
.poses figcaption span{color:var(--hj-muted)}
.panels{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:16px;margin-bottom:12px}
.panel-demo{border-radius:16px;padding:20px;display:grid;grid-template-columns:minmax(0,1fr);place-items:center;min-width:0;border:1px solid var(--hj-line)}
.demo-panel{width:min(360px,100%);display:grid;gap:12px}
.demo-panel__head{display:flex;align-items:center;justify-content:space-between}
.demo-panel__card{display:grid;gap:12px}
.demo-panel__folder{display:flex;align-items:center;gap:8px;font-size:16px}.demo-panel__folder svg{width:18px;height:18px;color:var(--hj-accent-text)}
.demo-panel .hj-label{margin:4px 0 -4px}
.comp{border-top:1px solid var(--hj-line);padding-top:4px;margin-top:28px}
.comp__demos{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px}
.comp__demo{border-radius:14px;padding:20px;border:1px solid var(--hj-line);min-width:0;overflow:hidden}
.comp__demo:has(.hj-toast){padding-bottom:48px}
.comp details{margin-top:10px}.comp summary{cursor:pointer;color:var(--hj-muted);font-size:13px}
.comp details pre{background:var(--hj-surface-2);padding:14px;border-radius:10px;overflow-x:auto;font:12px/1.6 var(--hj-font-mono)}
.demo-row{display:flex;flex-wrap:wrap;gap:10px;align-items:center}.demo-row--top{display:grid;grid-template-columns:1fr 1fr;align-items:start}
.demo-row--top .hj-empty{padding:12px 4px}
.demo-stack{display:grid;gap:12px}.demo-small{margin:0;font-size:13px;color:var(--hj-muted)}
.hj-note{margin:0}
.spcs{display:grid;gap:6px}.spc{display:grid;grid-template-columns:132px 1fr;align-items:center;gap:12px}.spc i{justify-self:start}.spc i{height:12px;background:var(--hj-accent);border-radius:3px}
.spc code,.rad code{font-size:12px;color:var(--hj-muted)}
.rads{display:flex;gap:16px;flex-wrap:wrap}.rad{display:grid;gap:6px;justify-items:center}
.rad i{width:64px;height:64px;background:var(--hj-surface);border:2px solid var(--hj-accent)}
.shds{display:flex;gap:20px;flex-wrap:wrap;background:transparent}.shd{width:150px;height:84px;border-radius:12px;background:var(--hj-surface);display:grid;place-items:center}
.ban{margin:0 0 16px}.ban img{width:100%;border-radius:12px;border:1px solid var(--hj-line)}
.ban figcaption{font:12px var(--hj-font-mono);color:var(--hj-muted);padding:6px 2px}
.foot{margin-top:72px;color:var(--hj-muted);font-size:13px}
@media (max-width:860px){.hero,.type-pair,.panels,.comp__demos,.logo-grid{grid-template-columns:minmax(0,1fr)}.poses{grid-template-columns:1fr 1fr}
  .top nav{display:none}}
"""

SCRIPT = """
document.querySelectorAll('input[name=theme]').forEach(r => r.addEventListener('change', () => {
  const v = document.querySelector('input[name=theme]:checked').value;
  if (v === 'auto') document.documentElement.removeAttribute('data-theme');
  else document.documentElement.setAttribute('data-theme', v);
}));
document.querySelectorAll('.hj-copy').forEach(b => b.addEventListener('click', () => {
  b.dataset.state = 'copied';
  clearTimeout(b._t); b._t = setTimeout(() => { b.dataset.state = 'idle'; }, 1500);
}));
"""


def fonts_inline():
    css = (DESIGN / "assets" / "fonts" / "fonts.css").read_text(encoding="utf-8")
    for f in ("lexend-variable.woff2", "martian-mono-variable.woff2"):
        css = css.replace(f'url("{f}")', f'url("{data_uri(DESIGN / "assets" / "fonts" / f, "font/woff2")}")')
    return css


def page():
    bundle = (DESIGN / "tokens" / "harness-jump.css").read_text(encoding="utf-8")
    nav = [("logo", "Logo"), ("phidi", "Phidi"), ("color", "Colour"), ("type", "Type"), ("components", "Components"),
           ("tokens", "Tokens"), ("banners", "Banners")]
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>harness-jump · design system</title>
<link rel="icon" href="assets/favicon/favicon.svg" type="image/svg+xml">
<meta name="theme-color" content="{marca.col('teal.500')}">
<style>
{fonts_inline()}
{bundle}
{PAGE_CSS}
</style>
</head>
<body class="hj-app" id="top">
<div class="top">
  <a class="hj-brand" href="#top"><img class="hj-brand__symbol" src="assets/logo/symbol.svg" alt=""><span class="hj-brand__name">harness<b>-</b>jump</span></a>
  <nav>{"".join(f'<a href="#{i}">{t}</a>' for i, t in nav)}</nav>
  <div class="hj-seg" role="radiogroup" aria-label="Theme">
    <label><input type="radio" name="theme" value="auto" checked>Auto</label>
    <label><input type="radio" name="theme" value="light">Light</label>
    <label><input type="radio" name="theme" value="dark">Dark</label>
  </div>
</div>
<main class="wrap">
<section class="hero">
  <div>
    <h1>harness<b>-</b>jump</h1>
    <p>The design system of harness-jump: the brand, Phidi, the tokens and the components that the 7777 panel and the
    Chrome extension share. Version {T['version']}.</p>
    <p>{html.escape(T['brand']['story'])}</p>
  </div>
  <img src="assets/mascot/phidi-jump.svg" alt="Phidi jumping, tied to its safety line">
</section>
<h2 id="logo">Logo</h2><p class="lead">Phidi's face on a teal tile, and the name in Lexend Bold with a teal hyphen.
Below 24 px, use symbol-small.svg.</p>{sec_logo()}
<h2 id="phidi">Phidi</h2><p class="lead">A jumping spider. Six poses, one per state of the interface.</p>{sec_mascot()}
<h2 id="color">Colour</h2><p class="lead">Teal with ink, and iris as support. Measured against the logos that share the
screen: Claude, OpenAI and Google stay at a CIEDE2000 of 10 or more.</p>{sec_color()}
<h2 id="type">Type</h2><p class="lead">Lexend for every word of the interface; Martian Mono for anything you
could paste in a terminal.</p>{sec_type()}
<h2 id="components">Components</h2><p class="lead">The pieces of the 7777 panel and the extension, live, in light and dark.
All the CSS is in tokens/harness-jump.css.</p>{sec_components()}
<h2 id="tokens">Tokens</h2><p class="lead">Space, radius, shadow and motion, as custom properties:
<code>--hj-space-4</code>, <code>--hj-radius-md</code>, <code>--hj-shadow-sm</code>, <code>--hj-duration-fast</code>.</p>{sec_tokens()}
<h2 id="banners">Banners</h2><p class="lead">The README banner, which follows the reader's theme on
GitHub, and the social preview.</p>{sec_banners()}
<p class="foot">Generated by design/build/explorador.py from tokens/harness-jump.json. Code and tokens: MIT. The name,
the logo and Phidi: see design/README.md, «Using the brand».</p>
</main>
<script>{SCRIPT}</script>
</body>
</html>
"""


# ---------------------------------------------------------------- the docs, in three languages

LANGS = ("en", "es", "pt-PT")
LANG_NAMES = {"en": "English", "es": "Español", "pt-PT": "Português"}
TEXTS_PATH = Path(__file__).resolve().parent / "textos.json"
TEXTS = json.loads(TEXTS_PATH.read_text(encoding="utf-8")) if TEXTS_PATH.exists() else {}
USED = {lang: {} for lang in LANGS[1:]}       # every English text asked for, in order
MISSING = {lang: {} for lang in LANGS[1:]}    # the ones with no translation yet


def tr(text, lang):
    """The text in that language, from build/textos.json, where the English text is the key."""
    if lang == "en":
        return text
    USED[lang][text] = None
    done = TEXTS.get(lang, {}).get(text)
    if not done:
        MISSING[lang][text] = None
        return text
    return done


def para(lines, lang, **values):
    """A paragraph: in English, its lines as they are; translated, wrapped again at 116 columns."""
    if lang == "en":
        return [line.format(**values) if values else line for line in lines]
    text = tr(" ".join(lines), lang)
    return textwrap.wrap(text.format(**values) if values else text, 116, break_long_words=False,
                         break_on_hyphens=False)


def doc_name(stem, lang):
    return f"{stem}.md" if lang == "en" else f"{stem}.{lang}.md"


def lang_line(stem, lang):
    """The line of languages, under the title (tests/test_idiomas.py checks it)."""
    return "*" + " · ".join(LANG_NAMES[x] if x == lang else f"[{LANG_NAMES[x]}]({doc_name(stem, x)})"
                            for x in LANGS) + "*"


def components_md(lang="en"):
    out = [f"# {tr('Components', lang)}", "", lang_line("components", lang), ""]
    out += para(["The pieces the 7777 panel and the Chrome extension share. They live in `tokens/components/components.css`",
                 "(and in the bundle, `tokens/harness-jump.css`), use only semantic tokens, and work in light and dark with no",
                 "extra code. Wrap a view in `.hj-app` for the base styles. See them live in `design/index.html`."], lang)
    out += [""]
    out += para(["This file is generated by `design/build/explorador.py` from the same markup the explorer renders.",
                 "Icons are the files in `assets/icons/ui/`, inlined at 16 px; the agents' logos come from",
                 "`modules/rutas-jump/src/logos/` (Lobe Icons, MIT)."], lang)
    out += [""]
    for sid, title, desc, snip in SNIPPETS:
        out += [f"## {tr(title, lang)}", "", tr(desc, lang), "", "```html", expand(snip, "x", True), "```", ""]
    out += [f"## {tr('The side panel, put together', lang)}", "",
            tr("How the pieces combine in the extension's side panel (also in the explorer).", lang), "",
            "```html", expand(PANEL, "x", True), "```", ""]
    return "\n".join(out)


# Brand colours of the logos that share the screen with ours (the agent picker, Google Drive).
NEIGHBOURS = {"Claude (Anthropic)": "#D97757", "OpenAI green": "#10A37F", "Google blue": "#4285F4",
              "Google red": "#EA4335", "Google yellow": "#FBBC04", "Google green": "#34A853",
              "Gemini and agy blue": "#3186FF"}


def color_md(lang="en"):
    L = lambda hx: "L {:.2f} · C {:.3f} · H {:.0f}".format(*C.oklch(hx))  # noqa: E731
    t = lambda text: tr(text, lang)  # noqa: E731
    out = [f"# {t('Colour')}", "", lang_line("color", lang), ""]
    out += para(["Generated by `design/build/explorador.py` from `tokens/harness-jump.json` (v{version}): edit the JSON,",
                 "then run the build. The test suite checks every number on this page."], lang, version=T["version"])
    out += [""]
    out += para(["Teal with ink, and iris as support. Teal is Phidi's chelicerae; ink is its body; iris is where the",
                 "iridescence ends. Everything else is quiet: neutrals with a hint of teal, and amber and rose only for",
                 "warnings and errors."], lang)
    out += [""]
    for group, title in (("teal", "Teal"), ("iris", "Iris"), ("neutral", "Neutrals"), ("amber", "Amber (warnings)"),
                         ("rose", "Rose (errors)"), ("sky", "Sky (the cloud layer)")):
        out += [f"## {t(title)}", "", f"| Token | {t('Name')} | Hex | OKLCH | {t('Use')} |", "|---|---|---|---|---|"]
        for step, c in T["color"][group].items():
            out.append(f"| `--hj-{group}-{step}` | {c['name']} | `{c['hex']}` | {L(c['hex'])} | {t(c['use'])} |")
        out.append("")
    res = {m: {k: marca.col(v) for k, v in T["theme"][m].items()} for m in ("light", "dark")}
    out += [f"## {t('Roles')}", ""]
    out += para(["Use these in components, never the raw colours above. Light follows the system; set",
                 "`data-theme=\"light\"` or `\"dark\"` on any element to pin it."], lang)
    out += ["", f"| Token | {t('Use')} | {t('Light')} | {t('Dark')} |", "|---|---|---|---|"]
    for k in T["theme"]["light"]:
        out.append(f"| `--hj-{k}` | {t(T['role_use'][k])} | `{T['theme']['light'][k]}` · `{res['light'][k]}` | "
                   f"`{T['theme']['dark'][k]}` · `{res['dark'][k]}` |")
    out += ["", f"## {t('Contrast')}", "", t("WCAG 2.2 ratios of every pair the components use."), "",
            f"| {t('Text')} | {t('On')} | {t('Needs')} | {t('Light')} | {t('Dark')} |", "|---|---|---|---|---|"]
    for rule in T["contrast_checks"]:
        for on in rule["on"]:
            vals = [C.contrast(res[m][rule["fg"]], res[m][on]) for m in ("light", "dark")]
            out.append(f"| `{rule['fg']}` | `{on}` | {rule['min']}:1 | {vals[0]:.2f} | {vals[1]:.2f} |")
    out += ["", f"## {t('Next to other logos')}", ""]
    out += para(["The agent picker shows the logos of Claude Code, Codex and agy, and the extension lives inside Google",
                 "Drive. Our colours keep a CIEDE2000 distance of 10 or more from theirs (under 5 reads as the same colour)."],
                lang)
    out += ["", f"| {t('Ours')} | {t('Closest')} | {t('Distance')} |", "|---|---|---|"]
    for name, ref_ in (("Teal", "teal.500"), ("Iris", "iris.500"), ("Amber", "amber.500"), ("Rose", "rose.500"),
                       ("Sky", "sky.200")):
        hx = marca.col(ref_)
        d, n = min((C.de2000(hx, v), k) for k, v in NEIGHBOURS.items())
        out.append(f"| {t(name)} `{hx}` | {t(n)} `{NEIGHBOURS[n]}` | {d:.1f} |")
    out += ["", f"## {t('The four layers')}", "", t(T["layer"]["about"]), "",
            f"| {t('Layer')} | {t('Light')} | {t('Dark')} |", "|---|---|---|"]
    for k in T["layer"]["light"]:
        out.append(f"| {t(k)} | `{marca.col(T['layer']['light'][k])}` | `{marca.col(T['layer']['dark'][k])}` |")
    out.append("")
    for m in ("light", "dark"):
        cols = {k: marca.col(v) for k, v in T["layer"][m].items()}
        mins = []
        for kind in (None, "deutan", "protan", "tritan"):
            d = min(C.de2000(C.cvd(a, kind), C.cvd(b, kind)) if kind else C.de2000(a, b)
                    for a, b in __import__("itertools").combinations(cols.values(), 2))
            mins.append(f"{kind or 'normal'} {d:.1f}")
        out.append(t("- **{mode}**, smallest distance: {values}.").format(mode=t(m.capitalize()),
                                                                          values=" · ".join(mins)))
    A = T["ansi"]
    out += ["", f"## {t('Terminal (ANSI)')}", "", t(A["about"]), "",
            f"| {t('Slot')} | {t('Normal')} | {t('Bright')} |", "|---|---|---|"]
    for k in ("black", "red", "green", "yellow", "blue", "magenta", "cyan", "white"):
        out.append(f"| {k} | `{A[k]}` | `{A['bright_' + k]}` |")
    out += [""] + para(["Background `{background}`, foreground `{foreground}`, cursor `{cursor}`, selection `{selection}`."],
                       lang, **{k: A[k] for k in ("background", "foreground", "cursor", "selection")}) + [""]
    return "\n".join(out)


def save_texts():
    """build/textos.json with every text the docs ask for, in order: the translations it had, and the new ones empty."""
    new = {lang: {text: TEXTS.get(lang, {}).get(text, "") for text in USED[lang]} for lang in LANGS[1:]}
    TEXTS_PATH.write_text(json.dumps(new, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return sum(1 for lang in new for v in new[lang].values() if not v)


def main(argv):
    check = "--check" in argv
    files = {DESIGN / "index.html": page()}
    for lang in LANGS:
        files[DESIGN / "docs" / doc_name("components", lang)] = components_md(lang)
        files[DESIGN / "docs" / doc_name("color", lang)] = color_md(lang)
    if "--textos" in argv:
        empty = save_texts()
        print(f"ok, {TEXTS_PATH.relative_to(REPO)}: {empty} text(s) to translate")
        return 0
    missing = [f"{lang}: {text}" for lang in MISSING for text in MISSING[lang]]
    unused = [f"{lang}: {text}" for lang in LANGS[1:] for text in TEXTS.get(lang, {}) if text not in USED[lang]]
    if missing or unused:
        print("explorador: build/textos.json is not up to date, run --textos and fill it:\n  "
              + "\n  ".join((["missing " + m for m in missing] + ["unused " + u for u in unused])[:20]), file=sys.stderr)
        return 1
    stale = []
    for path, txt in files.items():
        if check:
            if not path.exists() or path.read_text(encoding="utf-8") != txt:
                stale.append(str(path.relative_to(REPO)))
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(txt, encoding="utf-8")
    if stale:
        print("explorador: stale, run python3 design/build/explorador.py: " + ", ".join(stale), file=sys.stderr)
        return 1
    print(("ok, up to date: " if check else "ok, written: ") + ", ".join(str(p.relative_to(REPO)) for p in files))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
