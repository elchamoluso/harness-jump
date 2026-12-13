#!/usr/bin/env python3
"""Renders the PNG icons, the social preview PNG, Phidi's PNGs and favicon.ico from the SVGs that marca.py draws.

Standard library plus a local Chrome or Chromium (headless). From the repo root:

    python3 design/build/raster.py

Every image goes into one page as a data: URL, Chrome takes a single screenshot with a transparent background, and
each image is cut out of it. favicon.ico holds the 16, 32 and 48 px PNGs (PNG-in-ICO, read by every current browser).
Set CHROME to the browser's path if it is not in a usual place.
"""
import base64
import os
import shutil
import struct
import subprocess
import sys
import tempfile
import zlib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import marca  # noqa: E402

CANDIDATES = [
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/Applications/Chromium.app/Contents/MacOS/Chromium",
    "google-chrome", "google-chrome-stable", "chromium", "chromium-browser",
]


def chrome():
    for c in [os.environ.get("CHROME")] + CANDIDATES:
        if c and (Path(c).exists() or shutil.which(c)):
            return c
    sys.exit("raster: no Chrome or Chromium found; set CHROME")


# ---------------------------------------------------------------- PNG, standard library only

def read_png(path):
    data = Path(path).read_bytes()
    assert data[:8] == b"\x89PNG\r\n\x1a\n", "not a PNG"
    pos, idat, w = 8, b"", None
    while pos < len(data):
        n, kind = struct.unpack(">I4s", data[pos:pos + 8])
        body = data[pos + 8:pos + 8 + n]
        if kind == b"IHDR":
            w, h, depth, ctype, _, _, interlace = struct.unpack(">IIBBBBB", body)
            assert depth == 8 and ctype in (2, 6) and interlace == 0, f"unsupported PNG ({depth}, {ctype}, {interlace})"
        elif kind == b"IDAT":
            idat += body
        pos += 12 + n
    bpp = 4 if ctype == 6 else 3
    raw, stride = zlib.decompress(idat), w * bpp
    rows, prev, i = [], bytearray(stride), 0
    for _ in range(h):
        f, line = raw[i], bytearray(raw[i + 1:i + 1 + stride])
        i += 1 + stride
        for x in range(stride):
            a = line[x - bpp] if x >= bpp else 0
            b = prev[x]
            c = prev[x - bpp] if x >= bpp else 0
            if f == 1:
                line[x] = (line[x] + a) & 255
            elif f == 2:
                line[x] = (line[x] + b) & 255
            elif f == 3:
                line[x] = (line[x] + (a + b) // 2) & 255
            elif f == 4:
                p = a + b - c
                pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                line[x] = (line[x] + (a if pa <= pb and pa <= pc else b if pb <= pc else c)) & 255
        rows.append(bytes(line) if bpp == 4 else bytes(v for px in zip(line[0::3], line[1::3], line[2::3], [255] * w)
                                                         for v in px))
        prev = line
    return w, h, rows


def write_png(path, w, h, rows):
    def chunk(kind, body):
        return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body) & 0xFFFFFFFF)
    raw = b"".join(b"\x00" + r for r in rows)
    png = (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_bytes(png)
    return png


def crop(rows, x, y, w, h):
    return [r[x * 4:(x + w) * 4] for r in rows[y:y + h]]


def write_ico(path, pngs):
    """pngs: [(size, png bytes)]. Each entry holds a whole PNG file."""
    head = struct.pack("<HHH", 0, 1, len(pngs))
    offset, dirs, blobs = 6 + 16 * len(pngs), b"", b""
    for size, png in pngs:
        dim = 0 if size >= 256 else size
        dirs += struct.pack("<BBBBHHII", dim, dim, 0, 0, 1, 32, len(png), offset)
        offset += len(png)
        blobs += png
    Path(path).write_bytes(head + dirs + blobs)


# ---------------------------------------------------------------- the page and the screenshot

def main():
    jobs = marca.raster_jobs()
    width, gap, x, y, row_h, slots = 2400, 8, 0, 0, 0, []
    for svg_txt, out, size in jobs:
        w, h = size if isinstance(size, tuple) else (size, size)
        if x + w > width:
            x, y, row_h = 0, y + row_h + gap, 0
        slots.append((svg_txt, out, x, y, w, h))
        x, row_h = x + w + gap, max(row_h, h)
    height = y + row_h
    imgs = "".join(
        f'<img style="position:absolute;left:{x}px;top:{y}px;width:{w}px;height:{h}px" '
        f'src="data:image/svg+xml;base64,{base64.b64encode(s.encode()).decode()}">'
        for s, _, x, y, w, h in slots)
    page = ("<!doctype html><html><head><style>html,body{margin:0;background:transparent}</style></head>"
            f"<body>{imgs}</body></html>")
    with tempfile.TemporaryDirectory() as tmp:
        html, shot = Path(tmp) / "raster.html", Path(tmp) / "shot.png"
        html.write_text(page, encoding="utf-8")
        subprocess.run([chrome(), "--headless", "--disable-gpu", "--hide-scrollbars", "--force-device-scale-factor=1",
                        "--default-background-color=00000000", f"--user-data-dir={Path(tmp) / 'profile'}",
                        f"--window-size={width},{height}", f"--screenshot={shot}", html.as_uri()],
                       check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=120)
        W, H, rows = read_png(shot)
    assert W >= width and H >= height, f"screenshot too small: {W}×{H}"
    pngs = {}
    for _, out, x, y, w, h in slots:
        pngs[out] = write_png(out, w, h, crop(rows, x, y, w, h))
    fav = marca.ASSETS / "favicon"
    write_ico(fav / "favicon.ico", [(n, pngs[fav / f"favicon-{n}.png"]) for n in (16, 32, 48)])
    print(f"ok: {len(slots)} PNG files and favicon.ico")


if __name__ == "__main__":
    main()
