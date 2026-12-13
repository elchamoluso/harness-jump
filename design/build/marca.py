#!/usr/bin/env python3
"""Draws every brand asset as SVG: the symbol, the wordmark and lockups, the favicon and icon masters, the README
banners, the social preview and Phidi in six poses.

Standard library only (Python 3.9+). From the repo root:

    python3 design/build/marca.py            write design/assets/**.svg
    python3 design/build/marca.py --check    exit 1 if an SVG on disk is stale

The letters come from contornos.json (see contornos.py), so no SVG here depends on an installed font. The PNG and ICO
files come from these SVGs through raster.py.
"""
import json
import sys
from pathlib import Path

DESIGN = Path(__file__).resolve().parent.parent
ASSETS = DESIGN / "assets"
T = json.loads((DESIGN / "tokens" / "harness-jump.json").read_text(encoding="utf-8"))
TXT = json.loads((Path(__file__).resolve().parent / "contornos.json").read_text(encoding="utf-8"))


def col(r):
    g, s = r.split(".", 1)
    return T["color"][g][s]["hex"]


TEAL, INK, NIGHT, SNOW, MIST = col("teal.500"), col("neutral.925"), col("neutral.950"), col("neutral.50"), col("neutral.25")
GLINT, IRIS = col("teal.glint"), col("iris.500")
WHITE, EYE, EYE_RIM = "#FFFFFF", "#050507", "#3A3E47"
# Phidi's body is Basalt, not Ink, with a Slate rim: still a black spider on light grounds, and solid (not an
# outline) on dark ones. The symbol keeps the Ink head.
BODY, BODY_RIM, ABDOMEN = col("neutral.850"), col("neutral.500"), col("neutral.800")
BAND = "#F7F7F7"


def svg(w, h, body, label, extra=""):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w:g} {h:g}" width="{w:g}" height="{h:g}" '
            f'role="img" aria-label="{label}"{extra}><title>{label}</title>{body}</svg>\n')


def grad(gid):
    return (f'<linearGradient id="{gid}" x1="0" y1="0" x2="1" y2="1">'
            f'<stop offset="0" stop-color="{GLINT}"/><stop offset="1" stop-color="{IRIS}"/></linearGradient>')


# ---------------------------------------------------------------- the symbol (64 × 64)

def symbol(gid="hj-iri", chelicerae=True):
    """Phidi's face on the teal tile: the square black head, white brows, the two big front eyes and the
    iridescent chelicerae. Under 64 px the chelicerae blur into a smudge: icons that small leave them out."""
    fangs = (f'<defs>{grad(gid)}</defs>'
             f'<rect x="27" y="49" width="4.6" height="10" rx="2.3" fill="url(#{gid})"/>'
             f'<rect x="32.4" y="49" width="4.6" height="10" rx="2.3" fill="url(#{gid})"/>') if chelicerae else ""
    return (f'<rect width="64" height="64" rx="15" fill="{TEAL}"/>' + fangs +
                        f'<rect x="6" y="14" width="52" height="41" rx="19" fill="{INK}"/>'
            f'<path d="M13 22 q7 -6 14 -1 M37 21 q7 -5 14 1" stroke="{BAND}" stroke-width="2.8" fill="none" '
            f'stroke-linecap="round"/>'
            f'<circle cx="23" cy="36" r="9" fill="{EYE}" stroke="{EYE_RIM}" stroke-width="1.4"/>'
            f'<circle cx="41" cy="36" r="9" fill="{EYE}" stroke="{EYE_RIM}" stroke-width="1.4"/>'
            f'<circle cx="20" cy="32.6" r="3.3" fill="{WHITE}"/><circle cx="38" cy="32.6" r="3.3" fill="{WHITE}"/>'
            f'<circle cx="25.6" cy="39.4" r="1.3" fill="{WHITE}" opacity=".75"/>'
            f'<circle cx="43.6" cy="39.4" r="1.3" fill="{WHITE}" opacity=".75"/>'
            f'<ellipse cx="17" cy="54" rx="4.2" ry="3.2" fill="{BAND}"/>'
            f'<ellipse cx="47" cy="54" rx="4.2" ry="3.2" fill="{BAND}"/>')


def symbol_small():
    """The face drawn for 16 px, pixel by pixel (64 / 16 = 4 units a pixel): the head, and two 3 x 3 px eyes with a
    pupil each. No brows: at 16 px they blur into a grey band."""
    return (f'<rect width="64" height="64" rx="15" fill="{TEAL}"/>'
            f'<rect x="4" y="12" width="56" height="44" rx="20" fill="{INK}"/>'
            f'<rect x="16" y="28" width="12" height="12" rx="3" fill="{WHITE}"/>'
            f'<rect x="36" y="28" width="12" height="12" rx="3" fill="{WHITE}"/>'
            f'<rect x="20" y="32" width="4" height="4" fill="{INK}"/><rect x="40" y="32" width="4" height="4" fill="{INK}"/>')


def symbol_mono(fill, mid="hj-mono"):
    """One colour: the tile, the head cut out of it, and the brows and eyes inside."""
    return (f'<defs><mask id="{mid}"><rect width="64" height="64" fill="#fff"/>'
            f'<rect x="5" y="13" width="54" height="45" rx="21" fill="#000"/></mask></defs>'
            f'<g fill="{fill}">'
            f'<rect width="64" height="64" rx="15" mask="url(#{mid})"/>'
            f'<circle cx="21" cy="36" r="6"/><circle cx="43" cy="36" r="6"/></g>'
            f'<path d="M12 22 q8 -7 16 -1 M36 21 q8 -6 16 1" stroke="{fill}" stroke-width="5" fill="none" '
            f'stroke-linecap="round"/>')


# ---------------------------------------------------------------- letters

def text_path(tid, x, y, size, fill, piece=None):
    """An outlined text with its baseline origin at (x, y), at `size` px a em."""
    t = TXT[tid]
    d = t["pieces"][piece]["d"] if piece else t["d"]
    k = size / t["metrics"]["upm"]
    return f'<path transform="translate({x:g} {y:g}) scale({k:g})" fill="{fill}" d="{d}"/>'


def text_width(tid, size):
    t = TXT[tid]
    return t["advance"] * size / t["metrics"]["upm"]


def wordmark(x, y, size, ink, hyphen):
    return (text_path("wordmark", x, y, size, ink, "harness") + text_path("wordmark", x, y, size, hyphen, "hyphen")
            + text_path("wordmark", x, y, size, ink, "jump"))


def wordmark_box(size):
    """The wordmark's ink box at `size`: (x0, y0, x1, y1) around a baseline origin at 0, 0."""
    k = size / TXT["wordmark"]["metrics"]["upm"]
    return [v * k for v in TXT["wordmark"]["bbox"]]


# ---------------------------------------------------------------- Phidi (256 × 256)

def _leg(pts, w, banded):
    d = "M" + " L".join(f"{x:g} {y:g}" for x, y in pts)
    s = (f'<path d="{d}" fill="none" stroke="{BODY_RIM}" stroke-width="{w + 5}" stroke-linecap="round" '
         f'stroke-linejoin="round"/>'
         f'<path d="{d}" fill="none" stroke="{BODY}" stroke-width="{w}" stroke-linecap="round" stroke-linejoin="round"/>')
    if banded:
        s += (f'<path d="{d}" fill="none" stroke="{BAND}" stroke-width="{w}" stroke-dasharray="4 18" '
              f'stroke-dashoffset="-12"/>')
    return s


def _legs(pairs):
    """pairs: four ([(x, y) × 3], width) for the left side, front pair first; the right side mirrors them."""
    s = ""
    for i, (pts, w) in enumerate(pairs):
        for mirror in (False, True):
            q = [(256 - x if mirror else x, y) for x, y in pts]
            s += _leg(q, w, banded=(i == 0))
    return s


def _legs_free(left, right):
    """Legs that do not mirror: two lists of four ([(x, y) × 3], width), front pair first."""
    s = ""
    for side in (left, right):
        for i, (pts, w) in enumerate(side):
            s += _leg(pts, w, banded=(i == 0))
    return s


def _abdomen():
    """Behind the head, with the white triangle of Phidippus. No pair of spots: with the triangle they read as a
    second face."""
    return (f'<ellipse cx="128" cy="70" rx="60" ry="44" fill="{ABDOMEN}" stroke="{BODY_RIM}" stroke-width="4"/>'
            f'<path d="M118 40 L138 40 L128 56 Z" fill="{BAND}" opacity=".9"/>')


def _head(gid, brows="calm", eyes="open", look=(0, 0)):
    s = f'<rect x="50" y="72" width="156" height="128" rx="58" fill="{BODY}" stroke="{BODY_RIM}" stroke-width="4"/>'
    if brows == "calm":
        s += (f'<path d="M74 96 q22 -18 46 -4 M136 92 q24 -14 46 4" stroke="{BAND}" stroke-width="7" fill="none" '
              f'stroke-linecap="round"/>')
    elif brows == "raised":      # one brow up: not sure
        s += (f'<path d="M74 92 q22 -24 46 -10 M136 94 q24 -8 46 6" stroke="{BAND}" stroke-width="7" fill="none" '
              f'stroke-linecap="round"/>')
    elif brows == "happy":
        s += (f'<path d="M74 92 q22 -22 46 -6 M136 86 q24 -16 46 6" stroke="{BAND}" stroke-width="7" fill="none" '
              f'stroke-linecap="round"/>')
    elif brows == "sleep":
        s += (f'<path d="M76 104 q20 -8 42 -2 M138 102 q22 -6 42 2" stroke="{BAND}" stroke-width="7" fill="none" '
              f'stroke-linecap="round"/>')
    s += (f'<defs>{grad(gid)}</defs>'
          f'<rect x="108" y="170" width="19" height="38" rx="9.5" fill="url(#{gid})"/>'
          f'<rect x="129" y="170" width="19" height="38" rx="9.5" fill="url(#{gid})"/>'
          f'<ellipse cx="86" cy="190" rx="15" ry="12" fill="{BAND}"/>'
          f'<ellipse cx="170" cy="190" rx="15" ry="12" fill="{BAND}"/>')
    lx, ly = look
    if eyes == "closed":
        s += (f'<circle cx="66" cy="132" r="11" fill="{EYE}" stroke="{EYE_RIM}" stroke-width="3"/>'
              f'<circle cx="190" cy="132" r="11" fill="{EYE}" stroke="{EYE_RIM}" stroke-width="3"/>'
              f'<circle cx="99" cy="136" r="29" fill="{EYE}" stroke="{EYE_RIM}" stroke-width="4"/>'
              f'<circle cx="157" cy="136" r="29" fill="{EYE}" stroke="{EYE_RIM}" stroke-width="4"/>'
              f'<path d="M58 132 q8 6 16 0 M182 132 q8 6 16 0" stroke="{BAND}" stroke-width="3.5" fill="none" '
              f'stroke-linecap="round"/>'
              f'<path d="M80 134 q19 16 38 0 M138 134 q19 16 38 0" stroke="{BAND}" stroke-width="6" fill="none" '
              f'stroke-linecap="round"/>')
        return s
    s += (f'<circle cx="66" cy="132" r="11" fill="{EYE}" stroke="{EYE_RIM}" stroke-width="3"/>'
          f'<circle cx="190" cy="132" r="11" fill="{EYE}" stroke="{EYE_RIM}" stroke-width="3"/>'
          f'<circle cx="{63 + lx / 3:g}" cy="{128 + ly / 3:g}" r="3.6" fill="{WHITE}"/>'
          f'<circle cx="{187 + lx / 3:g}" cy="{128 + ly / 3:g}" r="3.6" fill="{WHITE}"/>'
          f'<circle cx="99" cy="136" r="29" fill="{EYE}" stroke="{EYE_RIM}" stroke-width="4"/>'
          f'<circle cx="157" cy="136" r="29" fill="{EYE}" stroke="{EYE_RIM}" stroke-width="4"/>'
          f'<circle cx="{89 + lx:g}" cy="{124 + ly:g}" r="10.5" fill="{WHITE}"/>'
          f'<circle cx="{147 + lx:g}" cy="{124 + ly:g}" r="10.5" fill="{WHITE}"/>'
          f'<circle cx="{108 + lx / 2:g}" cy="{147 + ly / 2:g}" r="4.3" fill="{WHITE}" opacity=".7"/>'
          f'<circle cx="{166 + lx / 2:g}" cy="{147 + ly / 2:g}" r="4.3" fill="{WHITE}" opacity=".7"/>')
    return s


IDLE_LEGS = (([(70, 136), (34, 116), (16, 152)], 15), ([(62, 154), (22, 150), (8, 194)], 13),
             ([(66, 170), (34, 196), (30, 236)], 12), ([(82, 184), (66, 222), (74, 250)], 12))


def pose_idle(gid):
    return _abdomen() + _legs(IDLE_LEGS) + _head(gid)


def pose_hanging(gid):
    thread = f'<path d="M128 0 V 40" stroke="{TEAL}" stroke-width="3"/>'  # off the top edge: no knob, no antenna
    legs = (([(70, 128), (40, 92), (50, 48)], 15), ([(62, 148), (24, 128), (10, 160)], 13),
            ([(64, 166), (28, 182), (18, 222)], 12), ([(80, 182), (58, 214), (62, 246)], 12))
    return thread + _abdomen() + _legs(legs) + _head(gid, brows="happy")


def pose_jump(gid):
    """Mid-leap: every leg stretched out, the safety line running back to where Phidi took off."""
    line = (f'<path d="M30 250 C 60 244, 96 226, 116 196" fill="none" stroke="{TEAL}" stroke-width="4" '
            f'stroke-linecap="round"/>'
            f'<circle cx="30" cy="250" r="6" fill="{TEAL}"/>')
    legs = (([(72, 128), (36, 84), (30, 34)], 15), ([(62, 146), (16, 126), (4, 92)], 13),
            ([(64, 166), (20, 184), (4, 214)], 12), ([(82, 184), (52, 226), (40, 254)], 12))
    body = _abdomen() + _legs(legs) + _head(gid, brows="happy", look=(4, -4))
    return line + f'<g transform="translate(14 4) scale(.86) rotate(-8 128 140)">{body}</g>'


def pose_search(gid):
    """Looking for the folder: a magnifier over one big eye."""
    left = [IDLE_LEGS[0], IDLE_LEGS[1], IDLE_LEGS[2], IDLE_LEGS[3]]
    right = [([(186, 136), (226, 108), (204, 152)], 15)] + [([(256 - x, y) for x, y in pts], w)
                                                         for pts, w in IDLE_LEGS[1:]]
    lens = (f'<circle cx="157" cy="136" r="38" fill="{TEAL}" fill-opacity=".18" stroke="{TEAL}" stroke-width="9"/>'
            f'<path d="M184 164 L214 196" stroke="{BODY_RIM}" stroke-width="19" stroke-linecap="round"/>'
            f'<path d="M184 164 L214 196" stroke="{BODY}" stroke-width="14" stroke-linecap="round"/>'
            f'<path d="M140 116 q10 -8 22 -4" stroke="{WHITE}" stroke-width="5" fill="none" stroke-linecap="round" '
            f'opacity=".8"/>')
    return _abdomen() + _legs_free(left, right) + _head(gid, look=(10, 2)) + lens


def pose_unsure(gid):
    """Two folders match: head tilted, one brow up, a question mark."""
    left = [([(66, 124), (26, 84), (52, 64)], 15)] + list(IDLE_LEGS[1:])
    right = [([(256 - x, y) for x, y in pts], w) for pts, w in IDLE_LEGS]
    q = (f'<circle cx="214" cy="40" r="30" fill="{IRIS}"/>'
         f'<path d="M203 32 q0 -12 11 -12 q11 0 11 10 q0 7 -8 10 q-3 1.5 -3 6 v2" stroke="{WHITE}" stroke-width="6.5" '
         f'fill="none" stroke-linecap="round" stroke-linejoin="round"/>'
         f'<circle cx="214" cy="59" r="4" fill="{WHITE}"/>')
    body = _abdomen() + _legs_free(left, right) + _head(gid, brows="raised", look=(-6, -6))
    return f'<g transform="rotate(7 128 150)">{body}</g><g transform="translate(8 -8)">{q}</g>'


def pose_asleep(gid):
    """The local server is off: Phidi naps with its legs tucked in."""
    legs = (([(72, 150), (40, 150), (36, 186)], 15), ([(64, 162), (28, 176), (26, 210)], 13),
            ([(70, 176), (44, 204), (48, 232)], 12), ([(86, 188), (74, 222), (86, 244)], 12))
    z = (f'<g fill="none" stroke="{IRIS}" stroke-width="6" stroke-linecap="round" stroke-linejoin="round">'
         f'<path d="M182 30 h18 l-18 20 h18"/><path d="M212 6 h14 l-14 15 h14"/></g>')
    body = _abdomen() + _legs(legs) + _head(gid, brows="sleep", eyes="closed")
    return f'<g transform="translate(0 14)">{body}</g>' + z


POSES = {
    "idle": (pose_idle, "Phidi, sitting still"),
    "hanging": (pose_hanging, "Phidi hanging from its safety line"),
    "jump": (pose_jump, "Phidi jumping, tied to its safety line"),
    "search": (pose_search, "Phidi looking through a magnifier"),
    "unsure": (pose_unsure, "Phidi tilting its head, not sure"),
    "asleep": (pose_asleep, "Phidi asleep"),
}


def phidi(pose, gid=None):
    fn, _ = POSES[pose]
    return fn(gid or f"hj-iri-{pose}")


# ---------------------------------------------------------------- compositions

def place(inner, x, y, size, box=64):
    return f'<g transform="translate({x:g} {y:g}) scale({size / box:g})">{inner}</g>'


def lockup(mode, tile=64):
    """Symbol plus wordmark. The wordmark's x-height centres on the tile; the gap is a quarter of the tile."""
    ink = INK if mode == "light" else SNOW
    size = tile * 0.62
    x0, y0, x1, y1 = wordmark_box(size)
    xh = TXT["wordmark"]["metrics"]["x"] * size / 1000
    base = tile / 2 + xh / 2
    gap = tile * 0.25
    tx = tile + gap - x0
    w = tx + x1
    top = min(0, base + y0)
    bottom = max(tile, base + y1)
    body = place(symbol(f"hj-iri-lockup-{mode}"), 0, -top, tile) + wordmark(tx, base - top, size, ink, TEAL)
    return svg(round(w, 2), round(bottom - top, 2), body, "harness-jump")


def lockup_mono(fill, tile=64):
    size = tile * 0.62
    x0, y0, x1, y1 = wordmark_box(size)
    xh = TXT["wordmark"]["metrics"]["x"] * size / 1000
    base = tile / 2 + xh / 2
    tx = tile + tile * 0.25 - x0
    top, bottom = min(0, base + y0), max(tile, base + y1)
    body = place(symbol_mono(fill, "hj-mono-l"), 0, -top, tile) + wordmark(tx, base - top, size, fill, fill)
    return svg(round(tx + x1, 2), round(bottom - top, 2), body, "harness-jump")


def wordmark_file(mode, size=64):
    ink = INK if mode == "light" else SNOW
    x0, y0, x1, y1 = wordmark_box(size)
    body = wordmark(-x0, -y0, size, ink, TEAL)
    return svg(round(x1 - x0, 2), round(y1 - y0, 2), body, "harness-jump")


def banner(mode):
    """The README banner, 1280 × 320: the lockup on the left, Phidi jumping on the right."""
    bg = MIST if mode == "light" else NIGHT
    ink = INK if mode == "light" else SNOW
    mut = col("neutral.600") if mode == "light" else col("neutral.300")
    s = f'<rect width="1280" height="320" fill="{bg}"/>'
    s += place(symbol(f"hj-iri-banner-{mode}"), 88, 72, 112)
    s += wordmark(236 - wordmark_box(76)[0], 158, 76, ink, TEAL)
    s += text_path("tagline-short", 238, 218, 26, mut)
    s += place(phidi("jump", f"hj-iri-bj-{mode}"), 930, 18, 290, 256)
    return svg(1280, 320, s, "harness-jump: one portable brain for your coding agents")


def social():
    """GitHub's social preview, 1280 × 640, always dark."""
    mut = col("neutral.300")
    s = f'<rect width="1280" height="640" fill="{INK}"/>'
    s += f'<circle cx="1010" cy="330" r="250" fill="{TEAL}" opacity=".08"/>'
    k = 460 / 256    # Phidi's own thread starts at the top of its box: carry it up to the edge of the canvas
    s += f'<path d="M{780 + 128 * k:g} 0 V {90 + 20 * k:g}" stroke="{TEAL}" stroke-width="{3 * k:g}"/>'
    s += place(phidi("hanging", "hj-iri-social"), 780, 90, 460, 256)
    s += place(symbol("hj-iri-social-s"), 90, 96, 112)
    s += wordmark(88 - wordmark_box(84)[0], 340, 84, SNOW, TEAL)
    s += text_path("tagline-1", 92, 410, 38, mut) + text_path("tagline-2", 92, 460, 38, mut)
    s += text_path("repo", 92, 556, 22, mut)
    return svg(1280, 640, s, "harness-jump on GitHub")


def icon(size, small=False, pad=0):
    inner = symbol_small() if small else symbol(f"hj-iri-icon-{size}", chelicerae=size - 2 * pad >= 64)
    art = size - 2 * pad
    return svg(size, size, place(inner, pad, pad, art), "harness-jump")


def mascot(pose):
    _, label = POSES[pose]
    return svg(256, 256, phidi(pose), label)


def mascot_sheet():
    names = list(POSES)
    s = ""
    for i, p in enumerate(names):
        s += place(phidi(p, f"hj-iri-sheet-{p}"), (i % 3) * 272 + 8, (i // 3) * 272 + 8, 256, 256)
    return svg(824, 552, s, "Phidi in six poses")


# ---------------------------------------------------------------- interface icons (24 × 24, stroke = currentColor)

UI_ICONS = {
    "copy": '<rect x="8.5" y="8.5" width="11.5" height="11.5" rx="2.5"/>'
            '<path d="M15.5 8.5V6.5A2.5 2.5 0 0 0 13 4H6.5A2.5 2.5 0 0 0 4 6.5V13a2.5 2.5 0 0 0 2.5 2.5h2"/>',
    "check": '<path d="M5 12.5l4.5 4.5L19 7.5"/>',
    "warning": '<path d="M10.4 4.6L3.1 17.3A1.8 1.8 0 0 0 4.7 20h14.6a1.8 1.8 0 0 0 1.6-2.7L13.6 4.6a1.8 1.8 0 0 0-3.2 0z"/>'
               '<path d="M12 9.5v4.5"/><path d="M12 17.2v.1"/>',
    "info": '<circle cx="12" cy="12" r="8.5"/><path d="M12 11v5.5"/><path d="M12 7.7v.1"/>',
    "search": '<circle cx="11" cy="11" r="6.5"/><path d="M20 20l-4.3-4.3"/>',
    "folder": '<path d="M3.5 7.5A2.5 2.5 0 0 1 6 5h3.2l2 2.5H18a2.5 2.5 0 0 1 2.5 2.5v7.5A2.5 2.5 0 0 1 18 20H6a2.5 2.5 0 0 '
              '1-2.5-2.5z"/>',
    "terminal": '<path d="M5 7l5 5-5 5"/><path d="M12.5 17.5H19"/>',
    "chevron-down": '<path d="M6 9.5l6 6 6-6"/>',
    "more": '<path d="M6 12h.01M12 12h.01M18 12h.01" stroke-width="3"/>',
    "refresh": '<path d="M19.5 11.5a7.5 7.5 0 1 0-2.2 5.3"/><path d="M19.5 5v6.5H13"/>',
    "star": '<path d="M12 4l2.4 5 5.4.7-4 3.8 1 5.4-4.8-2.6-4.8 2.6 1-5.4-4-3.8 5.4-.7z"/>',
    "lock": '<rect x="5" y="11" width="14" height="9" rx="2.2"/><path d="M8.5 11V8a3.5 3.5 0 0 1 7 0v3"/>',
}


def ui_icon(name, size=24):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" width="{size}" height="{size}" fill="none" '
            f'stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" '
            f'aria-hidden="true">{UI_ICONS[name]}</svg>')


def everything():
    A = ASSETS
    files = {
        A / "logo" / "symbol.svg": svg(64, 64, symbol(), "harness-jump"),
        A / "logo" / "symbol-small.svg": svg(64, 64, symbol_small(), "harness-jump"),
        A / "logo" / "symbol-mono-black.svg": svg(64, 64, symbol_mono(INK, "hj-mono-b"), "harness-jump"),
        A / "logo" / "symbol-mono-white.svg": svg(64, 64, symbol_mono(WHITE, "hj-mono-w"), "harness-jump"),
        A / "logo" / "wordmark-light.svg": wordmark_file("light"),
        A / "logo" / "wordmark-dark.svg": wordmark_file("dark"),
        A / "logo" / "lockup-light.svg": lockup("light"),
        A / "logo" / "lockup-dark.svg": lockup("dark"),
        A / "logo" / "lockup-mono-black.svg": lockup_mono(INK),
        A / "logo" / "lockup-mono-white.svg": lockup_mono(WHITE),
        A / "favicon" / "favicon.svg": svg(64, 64, symbol_small(), "harness-jump"),
        A / "banners" / "readme-light.svg": banner("light"),
        A / "banners" / "readme-dark.svg": banner("dark"),
        A / "banners" / "social.svg": social(),
        A / "mascot" / "phidi-sheet.svg": mascot_sheet(),
    }
    for p in POSES:
        files[A / "mascot" / f"phidi-{p}.svg"] = mascot(p)
    for n in UI_ICONS:
        files[A / "icons" / "ui" / f"{n}.svg"] = ui_icon(n) + "\n"
    return files


# What raster.py turns into PNG (and ICO): (svg source, out path, size in px).
def raster_jobs():
    A = ASSETS
    jobs = []
    for n in (16, 32, 48):
        jobs.append((icon(n, small=(n == 16)), A / "favicon" / f"favicon-{n}.png", n))
    jobs.append((icon(180), A / "favicon" / "apple-touch-icon.png", 180))
    for n in (16, 32, 48):
        jobs.append((icon(n, small=(n == 16)), A / "icons" / "extension" / f"icon-{n}.png", n))
    jobs.append((icon(128, pad=16), A / "icons" / "extension" / "icon-128.png", 128))
    for n in (180, 192, 512, 1024):
        jobs.append((icon(n), A / "icons" / "app" / f"icon-{n}.png", n))
    jobs.append((social(), A / "banners" / "social.png", (1280, 640)))
    for p in POSES:
        jobs.append((svg(512, 512, place(phidi(p), 0, 0, 512, 256), POSES[p][1]), A / "mascot" / f"phidi-{p}.png", 512))
    return jobs


def main(argv):
    check = "--check" in argv
    stale = []
    for path, txt in everything().items():
        if check:
            if not path.exists() or path.read_text(encoding="utf-8") != txt:
                stale.append(str(path.relative_to(DESIGN.parent)))
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(txt, encoding="utf-8")
    if stale:
        print("marca: stale, run python3 design/build/marca.py: " + ", ".join(stale), file=sys.stderr)
        return 1
    print(("ok, up to date: " if check else "ok, written: ") + f"{len(everything())} SVG files")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
