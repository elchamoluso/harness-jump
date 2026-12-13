#!/usr/bin/env python3
"""Turns the brand's fixed texts (the wordmark, the banner lines) into SVG outlines: design/build/contornos.json.

The logo and the banners must look the same everywhere, with or without the fonts installed, so their letters are
paths. This is the only build step that needs third-party packages:

    pip install fonttools brotli uharfbuzz
    python3 design/build/contornos.py

Run it only when a text below or a font changes. marca.py reads the JSON with the standard library alone.
Shaping goes through HarfBuzz, so the fonts' own kerning applies; `track` adds spacing on top, in em.
"""
import json
import unicodedata
from io import BytesIO
from pathlib import Path

import uharfbuzz as hb
from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont
from fontTools.varLib import instancer

DESIGN = Path(__file__).resolve().parent.parent
FONTS = DESIGN / "assets" / "fonts"
OUT = Path(__file__).resolve().parent / "contornos.json"

FILES = {"lexend": "lexend-variable.woff2", "mono": "martian-mono-variable.woff2"}

# id: (font, axes, text, track in em, [(name, first char, last char)] to split into pieces, or None)
TEXTS = {
    "wordmark": ("lexend", {"wght": 700}, "harness-jump", -0.03,
                 [("harness", 0, 6), ("hyphen", 7, 7), ("jump", 8, 11)]),
    "tagline-1": ("lexend", {"wght": 400}, "One portable brain for", 0, None),
    "tagline-2": ("lexend", {"wght": 400}, "Claude Code, Codex and agy", 0, None),
    "tagline-short": ("lexend", {"wght": 400}, "One portable brain for your coding agents", 0, None),
    "repo": ("mono", {"wght": 400, "wdth": 100}, "github.com/elchamoluso/harness-jump", 0, None),
    "init": ("mono", {"wght": 500, "wdth": 100}, "agentes init", 0, None),
    "prompt": ("mono", {"wght": 500, "wdth": 100}, "$", 0, None),
    "phidi": ("lexend", {"wght": 700}, "Phidi", -0.02, None),
}

_cache = {}


def font(key, axes):
    k = (key, tuple(sorted(axes.items())))
    if k not in _cache:
        f = TTFont(FONTS / FILES[key])
        loc = {a.axisTag: max(a.minValue, min(a.maxValue, axes.get(a.axisTag, a.defaultValue)))
               for a in f["fvar"].axes}
        f = instancer.instantiateVariableFont(f, loc, inplace=False, updateFontNames=False)
        f.flavor = None
        buf = BytesIO()
        f.save(buf)
        data = buf.getvalue()
        _cache[k] = (TTFont(BytesIO(data)), data)
    return _cache[k]


def shape(key, axes, text, track):
    """Returns [(glyph path in font units, y down, cluster)], the advance and the metrics."""
    st, data = font(key, axes)
    upm = st["head"].unitsPerEm
    face = hb.Face(hb.Blob(data))
    hbf = hb.Font(face)
    buf = hb.Buffer()
    buf.add_str(unicodedata.normalize("NFC", text))
    buf.guess_segment_properties()
    hb.shape(hbf, buf, {"kern": True, "liga": True})
    order, gs = st.getGlyphOrder(), st.getGlyphSet()
    x, out = 0.0, []
    for info, pos in zip(buf.glyph_infos, buf.glyph_positions):
        pen, box = SVGPathPen(gs), BoundsPen(gs)
        # font units have y up; SVG has y down, with the baseline at y = 0
        m = (1, 0, 0, -1, x + pos.x_offset, -pos.y_offset)
        gs[order[info.codepoint]].draw(TransformPen(pen, m))
        gs[order[info.codepoint]].draw(TransformPen(box, m))
        out.append((pen.getCommands(), info.cluster, box.bounds))
        x += pos.x_advance + track * upm
    adv = x - track * upm
    os2, hhea = st["OS/2"], st["hhea"]
    metrics = {"upm": upm, "cap": os2.sCapHeight, "x": os2.sxHeight, "asc": hhea.ascent, "desc": hhea.descent}
    return out, round(adv, 2), metrics


def bbox(boxes):
    """The ink box (x0, y0, x1, y1) of some glyphs, in font units with y down; spaces have none."""
    boxes = [b for b in boxes if b]
    return [round(min(b[0] for b in boxes), 2), round(min(b[1] for b in boxes), 2),
            round(max(b[2] for b in boxes), 2), round(max(b[3] for b in boxes), 2)]


def main():
    res = {}
    for tid, (key, axes, text, track, pieces) in TEXTS.items():
        glyphs, adv, m = shape(key, axes, text, track)
        entry = {"text": text, "font": FILES[key], "axes": axes, "track": track, "advance": adv, "metrics": m,
                 "bbox": bbox([g[2] for g in glyphs]), "d": " ".join(g[0] for g in glyphs if g[0])}
        if pieces:
            entry["pieces"] = {name: {"d": " ".join(g[0] for g in glyphs if a <= g[1] <= b and g[0]),
                                      "bbox": bbox([g[2] for g in glyphs if a <= g[1] <= b])}
                               for name, a, b in pieces}
        res[tid] = entry
    OUT.write_text(json.dumps(res, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"ok: {OUT.relative_to(DESIGN.parent)} ({len(res)} texts)")


if __name__ == "__main__":
    main()
