"""«agentes comparar»: que al ordenar un AGENTS.md no se pierda ningún párrafo."""

import unittest

from apoyo import KIT  # noqa: F401  (pone lib/ en el path)
from agentes import comparar

VIEJO = """# Título

> Una cita de dos
> líneas que se mueve tal cual.

## Reglas

1. **Primera regla:** se queda.
   - con una viñeta debajo
2. **Segunda regla:** se va al detalle.

| Columna | Otra |
|---|---|
| fila uno | dato |

```bash
echo hola
```
"""


class Comparar(unittest.TestCase):
    def test_unidades(self):
        us = comparar.unidades(VIEJO)
        self.assertIn("Una cita de dos líneas que se mueve tal cual.", us)
        self.assertIn("1. **Primera regla:** se queda.", us)
        self.assertIn("- con una viñeta debajo", us)
        self.assertIn("| fila uno | dato |", us)
        self.assertIn("```bash echo hola ```", us)
        self.assertFalse(any(u.startswith("#") for u in us))            # los títulos son forma
        self.assertNotIn("|---|---|", us)

    def test_nada_se_pierde_aunque_cambie_el_sitio_y_el_corte_de_linea(self):
        agents = ("# Otro título\n\n1. **Primera regla:** se queda.\n   - con una viñeta debajo\n\n"
                  "| Columna | Otra |\n|---|---|\n| fila uno | dato |\n")
        detalle = ("Una cita de dos líneas\nque se mueve tal cual.\n\n2. **Segunda regla:** se va al detalle.\n\n"
                   "```bash\necho hola\n```\n")
        total, faltan = comparar.comparar(VIEJO, [agents, detalle])
        self.assertEqual(faltan, [])
        self.assertEqual(total, 7)

    def test_lo_reescrito_sale(self):
        _, faltan = comparar.comparar(VIEJO, ["1. **Primera regla:** se queda, pero distinta."])
        self.assertIn("1. **Primera regla:** se queda.", faltan)

    def test_los_enlaces_cuentan_por_su_texto(self):
        viejo = "Ver [`../AGENTS.md`](../AGENTS.md) y [el hub](2o-ano/README.md).\n"
        _, faltan = comparar.comparar(viejo, ["Ver [`../AGENTS.md`](../../AGENTS.md) y [el hub](../2o-ano/README.md).\n"])
        self.assertEqual(faltan, [])                                     # al bajar a _agentes/ cambia la ruta
        _, faltan = comparar.comparar(viejo, ["Ver [`AGENTS.md`](../AGENTS.md) y [el hub](2o-ano/README.md).\n"])
        self.assertEqual(len(faltan), 1)                                 # el texto del enlace sí cuenta
