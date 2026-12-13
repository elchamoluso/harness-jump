"""El design system (design/): que lo generado esté al día y que la marca cumpla sus propias reglas.

Solo lee: los scripts de design/build corren con --check, que no escribe nada. Lo que necesita Chrome (los PNG y el
ICO) no se regenera aquí: se comprueba que existan y que tengan el tamaño que piden los scripts.
"""

import json
import os
import re
import struct
import subprocess
import sys
import unittest
import xml.etree.ElementTree as ET

KIT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DESIGN = os.path.join(KIT, "design")
BUILD = os.path.join(DESIGN, "build")


def check(script):
    return subprocess.run([sys.executable, "-I", os.path.join(BUILD, script), "--check"],
                          capture_output=True, text=True, cwd=KIT)


def png_size(ruta):
    with open(ruta, "rb") as f:
        cabecera = f.read(24)
    assert cabecera[:8] == b"\x89PNG\r\n\x1a\n", ruta
    return struct.unpack(">II", cabecera[16:24])


class AlDia(unittest.TestCase):
    """Lo generado coincide con su fuente; si no, el mensaje dice qué script volver a ejecutar."""

    def test_tokens(self):
        r = check("tokens.py")
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_svg(self):
        r = check("marca.py")
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_explorador_y_docs(self):
        r = check("explorador.py")
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_cada_rol_dice_su_uso(self):
        """docs/color.md y Claude Design explican cada rol con role_use: ni roles sin uso ni usos de roles que ya no
        existen."""
        with open(os.path.join(DESIGN, "tokens", "harness-jump.json"), encoding="utf-8") as f:
            T = json.load(f)
        roles = set(T["theme"]["light"]) | set(T["theme"]["dark"])
        self.assertEqual(roles, set(T["role_use"]))


class Raster(unittest.TestCase):
    def setUp(self):
        sys.path.insert(0, BUILD)
        import marca  # noqa: E402
        self.marca = marca

    def tearDown(self):
        sys.path.remove(BUILD)

    def test_png_con_su_tamano(self):
        for _, ruta, tam in self.marca.raster_jobs():
            w, h = tam if isinstance(tam, tuple) else (tam, tam)
            self.assertTrue(os.path.exists(ruta), f"falta {ruta}: python3 design/build/raster.py")
            self.assertEqual(png_size(ruta), (w, h), ruta)

    def test_favicon_ico(self):
        with open(os.path.join(DESIGN, "assets", "favicon", "favicon.ico"), "rb") as f:
            datos = f.read()
        reservado, tipo, n = struct.unpack("<HHH", datos[:6])
        self.assertEqual((reservado, tipo, n), (0, 1, 3))
        tams = [datos[6 + 16 * i] for i in range(n)]
        self.assertEqual(tams, [16, 32, 48])


class Svg(unittest.TestCase):
    """Cada SVG de assets se sostiene solo: XML válido, letras en trazos y nada que cargar de fuera."""

    def test_autonomos(self):
        vistos = 0
        for raiz, _, archivos in os.walk(os.path.join(DESIGN, "assets")):
            for nombre in archivos:
                if not nombre.endswith(".svg"):
                    continue
                ruta = os.path.join(raiz, nombre)
                with open(ruta, encoding="utf-8") as f:
                    texto = f.read()
                ET.fromstring(texto)
                sin_ns = texto.replace('xmlns="http://www.w3.org/2000/svg"', "")
                self.assertNotRegex(sin_ns, r"https?://", ruta)
                self.assertNotIn("<text", texto, f"{ruta}: las letras van en trazos (contornos.py)")
                self.assertNotIn("<image", texto, ruta)
                self.assertNotIn("@import", texto, ruta)
                vistos += 1
        self.assertGreaterEqual(vistos, 30)


class Fuentes(unittest.TestCase):
    def test_archivos_y_licencias(self):
        fuentes = os.path.join(DESIGN, "assets", "fonts")
        with open(os.path.join(fuentes, "fonts.css"), encoding="utf-8") as f:
            css = f.read()
        urls = re.findall(r'url\("([^"]+)"\)', css)
        self.assertEqual(len(urls), 2)
        for u in urls:
            self.assertTrue(os.path.exists(os.path.join(fuentes, u)), u)
        for lic in ("OFL-lexend.txt", "OFL-martian-mono.txt"):
            with open(os.path.join(fuentes, lic), encoding="utf-8") as f:
                self.assertIn("SIL Open Font License", f.read())

    def test_tokens_nombran_los_archivos(self):
        with open(os.path.join(DESIGN, "tokens", "harness-jump.json"), encoding="utf-8") as f:
            tokens = json.load(f)
        for fam in tokens["font"]["family"].values():
            self.assertTrue(os.path.exists(os.path.join(DESIGN, "assets", "fonts", fam["file"])), fam["file"])



def tokens_js():
    """Los tokens resueltos (hex) de design/tokens/tokens.js, el archivo que importa el panel."""
    with open(os.path.join(DESIGN, "tokens", "tokens.js"), encoding="utf-8") as f:
        js = f.read()
    inicio = js.index("export const tokens = ") + len("export const tokens = ")
    return json.loads(js[inicio:js.index("};", inicio) + 1])


class Panel(unittest.TestCase):
    """El panel 7777 (modules/rutas-jump) importa la marca al compilar; lo que su plantilla lleva copiado, al día."""

    def setUp(self):
        with open(os.path.join(KIT, "modules", "rutas-jump", "dashboard.template.html"), encoding="utf-8") as f:
            self.html = f.read()

    def test_favicon_en_linea(self):
        """El servidor solo sirve «/»: el favicon va en línea y es design/assets/favicon/favicon.svg."""
        from urllib.parse import unquote
        m = re.search(r'<link id="favicon" rel="icon" type="image/svg\+xml" href="data:image/svg\+xml,([^"]+)">',
                      self.html)
        self.assertIsNotNone(m, "la plantilla no lleva el favicon en línea")
        with open(os.path.join(DESIGN, "assets", "favicon", "favicon.svg"), encoding="utf-8") as f:
            self.assertEqual(unquote(m.group(1)), f.read().strip(),
                             "favicon desactualizado: vuelve a copiar design/assets/favicon/favicon.svg, codificado")

    def test_fondo_antes_de_montar(self):
        """theme-color y el fondo previo al montaje son el «bg» de cada tema."""
        color = tokens_js()["color"]
        for modo in ("light", "dark"):
            bg = color[modo]["bg"]
            self.assertIn(f'<meta name="theme-color" content="{bg}" media="(prefers-color-scheme: {modo})">',
                          self.html, modo)
        self.assertIn(f"body {{ background: {color['dark']['bg']}; }}", self.html)
        self.assertIn(f"@media (prefers-color-scheme: light) {{ body {{ background: {color['light']['bg']}; }} }}",
                      self.html)


if __name__ == "__main__":
    unittest.main()
