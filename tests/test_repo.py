"""Lo que el repo dice de sí mismo: que cada archivo de tests se pueda lanzar solo y entero, que la documentación
no se desfase del código (módulos, superficies, cifras) y que los scripts de shell corran con el bash 3.2 de la Mac."""

import ast
import os
import re
import subprocess
import unittest

import apoyo  # noqa: F401  (pone lib/ en el path)
from agentes import surface

TESTS = os.path.join(apoyo.KIT, "tests")
DOCS = ("README.md", "README.es.md", "README.pt-PT.md", os.path.join("docs", "architecture.md"),
        os.path.join("docs", "architecture.es.md"), os.path.join("docs", "architecture.pt-PT.md"))


def leer(*partes: str) -> str:
    with open(os.path.join(apoyo.KIT, *partes), encoding="utf-8") as fh:
        return fh.read()


def _es_main(nodo: ast.stmt) -> bool:
    """¿Es el «if __name__ == "__main__":» de un archivo?"""
    return (isinstance(nodo, ast.If) and isinstance(nodo.test, ast.Compare)
            and isinstance(nodo.test.left, ast.Name) and nodo.test.left.id == "__name__")


class TestsSueltos(unittest.TestCase):
    def test_unittest_main_va_al_final(self):
        """Con «python3 tests/test_x.py», unittest.main() corre lo que ya está definido: si va a la mitad, lo de
        debajo no corre nunca."""
        for fn in sorted(os.listdir(TESTS)):
            if not (fn.startswith("test_") and fn.endswith(".py")):
                continue
            cuerpo = ast.parse(leer("tests", fn), fn).body
            with self.subTest(archivo=fn):
                for i, nodo in enumerate(cuerpo):
                    if _es_main(nodo):
                        self.assertEqual(i, len(cuerpo) - 1, f"línea {nodo.lineno}: hay código debajo de unittest.main()")


class Documentacion(unittest.TestCase):
    """P3-15 (revisión 4): la arquitectura listaba una superficie que ya no existe (opencode) y le faltaban módulos, y
    los README contaban módulos y líneas a mano («34 módulos», «~12.000 LOC») que ya no eran ciertos."""

    def test_la_arquitectura_nombra_cada_modulo(self):
        texto = leer("docs", "architecture.md")
        for fn in sorted(os.listdir(os.path.join(apoyo.KIT, "lib", "agentes"))):
            if fn.endswith(".py"):
                with self.subTest(modulo=fn):
                    self.assertIn(f"`{fn}`", texto)

    def test_solo_nombra_superficies_que_existen(self):
        existen = {s.name for s in surface.list_surfaces()}
        for doc in DOCS:
            for n, linea in enumerate(leer(doc).splitlines(), 1):
                if "SurfaceSpec" not in linea:
                    continue
                with self.subTest(doc=doc, linea=n):
                    self.assertLessEqual(set(re.findall(r"`([a-z]+)`", linea)), existen)

    def test_sin_cifras_de_modulos_ni_de_lineas_a_mano(self):
        for doc in DOCS:
            texto = leer(doc)
            with self.subTest(doc=doc):
                self.assertEqual(re.findall(r"\d+\s+(?:Python modules|módulos Python)", texto), [])
                self.assertEqual(re.findall(r"[^\n]*\bLOC\b[^\n]*", texto), [])

    def test_los_readme_dicen_que_config_toml_pide_python_311(self):
        for doc in ("README.md", "README.es.md", "README.pt-PT.md"):
            texto = " ".join(leer(doc).split())
            with self.subTest(doc=doc):
                self.assertRegex(texto, r"config\.toml` [^.]*(?:needs|necesita|precisa d[eo]) Python 3\.11")


class Bash32(unittest.TestCase):
    """El bash de la Mac es el 3.2 de /bin/bash, y allí «$RAMA» pegado a «»» se come el primer byte de la comilla como si
    fuera del nombre: el mensaje sale sin la rama y con un byte suelto (los 4 errores de test_bootstrap en la Mac). Con
    llaves, «${RAMA}», no pasa. El bash 5 de la CI no lo nota, por eso se mira el texto. graphify-global y gws-cuentas
    piden bash 4 (arrays asociativos) y solo corren en Linux."""

    SOLO_LINUX = ("modules/graphify-global/", "modules/gws-cuentas/")
    PEGADA = re.compile(rb"\$[A-Za-z_][A-Za-z0-9_]*[\x80-\xff]")

    def test_ninguna_variable_va_pegada_a_un_caracter_no_ascii(self):
        try:
            salida = subprocess.run(["git", "-C", apoyo.KIT, "ls-files", "-z"], capture_output=True, check=True).stdout
        except (OSError, subprocess.CalledProcessError):
            self.skipTest("sin git no sé qué archivos son del repo")
        for rel in sorted(filter(None, salida.decode("utf-8").split("\0"))):
            ruta = os.path.join(apoyo.KIT, rel)
            if rel.startswith(self.SOLO_LINUX) or not os.path.isfile(ruta) or os.path.islink(ruta):
                continue
            with open(ruta, "rb") as fh:
                datos = fh.read()
            if not (rel.endswith(".sh") or re.match(rb"#![^\n]*\b(?:ba)?sh\b", datos)):
                continue
            with self.subTest(archivo=rel):
                malas = [n for n, linea in enumerate(datos.splitlines(), 1) if self.PEGADA.search(linea)]
                self.assertEqual(malas, [], "pon la variable entre llaves: «${VAR}»")


if __name__ == "__main__":
    unittest.main()
