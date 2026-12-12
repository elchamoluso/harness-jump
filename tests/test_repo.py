"""Lo que el repo dice de sí mismo: que cada archivo de tests se pueda lanzar solo y entero, y que la documentación
no se desfase del código (módulos, superficies, cifras)."""

import ast
import os
import re
import unittest

import apoyo  # noqa: F401  (pone lib/ en el path)
from agentes import surface

TESTS = os.path.join(apoyo.KIT, "tests")
DOCS = ("README.md", "README.es.md", os.path.join("docs", "architecture.md"))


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
        for doc in ("README.md", "README.es.md"):
            texto = " ".join(leer(doc).split())
            with self.subTest(doc=doc):
                self.assertRegex(texto, r"config\.toml` [^.]*(?:needs|necesita) Python 3\.11")


if __name__ == "__main__":
    unittest.main()
