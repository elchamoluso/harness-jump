"""El nombre de la carpeta de proyecto de Claude Code, contra ejemplos reales de esta máquina."""

import json
import os
import unittest

import apoyo  # noqa: F401  (pone lib/ en el path)
from agentes import claude

# Pares (ruta, carpeta) copiados de ~/.claude/projects y ~/.claude.json el 2026-10-17.
EJEMPLOS = [
    ("/home/workspace", "-home-workspace"),
    ("/home/workspace/.local/share/claude-figma-skills/src", "-home-workspace--local-share-claude-figma-skills-src"),
    ("/mnt/shared/GoogleDrive/SharedDrives/Study", "-mnt-shared-GoogleDrive-SharedDrives-Study"),
    ("/mnt/shared/GoogleDrive/SharedDrives/Study/03-Instituto-Biblico-ALT-ORG/Nivel 1/Introducción a la Teología - Área Teológica",
     "-mnt-shared-GoogleDrive-SharedDrives-Study-03-Instituto-Biblico-ALT-ORG-Nivel-1-Introducci-n-a-la-Teolog-a----rea-Teol-gica"),
    ("/mnt/shared/GoogleDrive/SharedDrives/Study/04-Track/10786 - Prototipagem para a Web",
     "-mnt-shared-GoogleDrive-SharedDrives-Study-04-Track-10786---Prototipagem-para-a-Web"),
    ("/mnt/shared/GoogleDrive/SharedDrives/Organization/02-teams/decom/03-org.pt-design-system",
     "-mnt-shared-GoogleDrive-SharedDrives-Organization-02-teams-decom-03-org-pt-design-system"),
]


class NombresClaude(unittest.TestCase):
    def test_ejemplos(self):
        for ruta, carpeta in EJEMPLOS:
            with self.subTest(ruta=ruta):
                self.assertEqual(claude.nombre_proyecto(ruta), carpeta)

    def test_fuera_del_plano_basico_cuenta_doble(self):
        # Claude trabaja con UTF-16: un emoji son dos unidades, dos guiones.
        self.assertEqual(claude.nombre_proyecto("/a/🎓b"), "-a---b")   # «/», «🎓» (2) y «b»


@unittest.skipUnless(os.path.isdir(os.path.expanduser("~/.claude/projects")) and
                     os.path.isfile(os.path.expanduser("~/.claude.json")),
                     "solo en una máquina con Claude Code y sesiones")
class NombresDeEstaMaquina(unittest.TestCase):
    """Cada carpeta de ~/.claude/projects que tenga su ruta en ~/.claude.json sale con la misma regla."""

    def test_todas_las_que_se_pueden_comprobar(self):
        carpetas = set(os.listdir(os.path.expanduser("~/.claude/projects")))
        with open(os.path.expanduser("~/.claude.json"), encoding="utf-8") as f:
            rutas = list((json.load(f).get("projects") or {}).keys())
        por_nombre = {claude.nombre_proyecto(r): r for r in rutas}
        comprobadas = [c for c in carpetas if c in por_nombre]
        self.assertTrue(comprobadas, "no hay ninguna carpeta que se pueda comprobar")
        # Ninguna ruta de ~/.claude.json produce un nombre que choque con otra distinta.
        self.assertEqual(len(por_nombre), len(set(rutas)))
