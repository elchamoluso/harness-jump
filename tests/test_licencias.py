"""Lo que deriva de harness2 lleva su licencia (Apache-2.0, §4): su texto, la cabecera de cada archivo y el aviso."""

import os
import unittest

import apoyo  # noqa: F401  (pone lib/ en el path)

DERIVADOS = ("lib/agentes/runmark.py", "lib/agentes/surface.py", "lib/agentes/envguard.py")


def leer(rel: str, cuanto: int = -1) -> str:
    with open(os.path.join(apoyo.KIT, rel), encoding="utf-8") as fh:
        return fh.read(cuanto)


class Licencias(unittest.TestCase):
    def test_el_texto_de_la_licencia_va_con_el_repo(self):
        texto = leer("third_party/harness2/LICENSE")
        self.assertIn("Apache License", texto)
        self.assertIn("Version 2.0, January 2004", texto)
        self.assertIn("END OF TERMS AND CONDITIONS", texto)

    def test_cada_archivo_derivado_lo_dice_en_su_cabecera(self):
        for rel in DERIVADOS:
            cabecera = leer(rel, 900)
            with self.subTest(rel=rel):
                self.assertTrue(cabecera.startswith("# Portions of this file"))
                for trozo in ("google-research/harness2", "commit 6868817", "Copyright 2026 Google LLC",
                              "Apache License, Version 2.0", "third_party/harness2/LICENSE", "Changed in 2026"):
                    self.assertIn(trozo, cabecera)

    def test_el_aviso_nombra_los_tres_archivos(self):
        for rel in ("third_party/harness2/README.md", "README.md", "README.es.md"):
            texto = leer(rel)
            with self.subTest(rel=rel):
                for derivado in DERIVADOS:
                    self.assertIn(derivado, texto)
                if rel != "third_party/harness2/README.md":
                    self.assertIn("third_party/harness2/", texto)


if __name__ == "__main__":
    unittest.main()
