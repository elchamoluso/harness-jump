"""Lo que el repo dice de sí mismo: que cada archivo de tests se pueda lanzar solo y entero."""

import ast
import os
import unittest

import apoyo  # noqa: F401  (pone lib/ en el path)

TESTS = os.path.join(apoyo.KIT, "tests")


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


if __name__ == "__main__":
    unittest.main()
