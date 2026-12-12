"""Qué carga cada agente de la cascada de instrucciones."""

import os
import unittest

from apoyo import PUNTERO, Entorno, escribir
from agentes import instrucciones as ins


class Puntero(unittest.TestCase):
    def test_puntero(self):
        self.assertTrue(ins.es_puntero(PUNTERO))
        self.assertTrue(ins.es_puntero("@./AGENTS.md\n"))
        self.assertFalse(ins.es_puntero("# Título\nregla de verdad\n@AGENTS.md\n"))
        self.assertFalse(ins.es_puntero(""))


class Vistas(Entorno):
    def cadena(self, *partes):
        ruta = self.u(*partes)
        os.makedirs(ruta, exist_ok=True)
        return ruta, ins.cadena(ruta)

    def test_claude_por_defecto_no_lee_agents_sin_puntero_bajo_un_claude(self):
        ruta, niveles = self.cadena("Study", "04-Track", "1001 - Course One")
        escribir(os.path.join(ruta, "AGENTS.md"), "# Course\n")
        niveles = ins.cadena(ruta)
        v = ins.vista_claude(niveles, "claude-md-or-agents-md")
        self.assertIn(("AGENTS.md", "no"), v[ruta])
        self.assertIn(("AGENTS.md", "carga (por el puntero)"), v[self.u("Study")])
        v2 = ins.vista_claude(niveles, "claude-md-and-agents-md")
        self.assertIn(("AGENTS.md", "carga"), v2[ruta])

    def test_claude_sin_ningun_claude_lee_agents(self):
        ruta, niveles = self.cadena("ClientRestricted")
        v = ins.vista_claude(niveles, "claude-md-or-agents-md")
        self.assertIn(("AGENTS.md", "carga"), v[ruta])

    def test_agy_sin_git_solo_la_carpeta(self):
        ruta, niveles = self.cadena("Study", "04-Track")
        v = ins.vista_agy(niveles, ruta, None)
        self.assertEqual(v[ruta], [("AGENTS.md", "carga")])
        self.assertIn(("AGENTS.md", "no"), v[self.u("Study")])
        con_hook = ins.vista_agy(niveles, ruta, None, por_hook=True)
        self.assertIn(("AGENTS.md", "por el hook"), con_hook[self.u("Study")])

    def test_agy_corta_a_24_kb(self):
        ruta, niveles = self.cadena("Study")
        self.assertIn(("AGENTS.md", "cortado"), ins.vista_agy(niveles, ruta, None)[ruta])

    def test_agy_con_git_sube_hasta_la_raiz_del_repo(self):
        programa = self.u("Study", "05-Program")
        os.makedirs(os.path.join(programa, ".git"))
        ruta, niveles = self.cadena("Study", "05-Program", "2o-ano")
        v = ins.vista_agy(niveles, ruta, programa)
        self.assertEqual(v[programa], [("AGENTS.md", "carga")])
        self.assertIn(("AGENTS.md", "no"), v[self.u("Study")])

    def test_codex_limite_acumulado(self):
        programa = self.u("Study", "05-Program")
        ruta, niveles = self.cadena("Study", "05-Program")
        # Con la raíz del repo en Study, el AGENTS.md grande de arriba se come el límite.
        v = ins.vista_codex(niveles, ruta, self.u("Study"), max_bytes=1000)
        self.assertEqual(v[self.u("Study")], [("AGENTS.md", "cortado")])
        self.assertEqual(v[programa], [("AGENTS.md", "fuera")])

    def test_codex_lee_claude_md_si_se_lo_dicen(self):
        ruta, niveles = self.cadena("Organization", "02-teams", "team-a")
        self.assertEqual(ins.vista_codex(niveles, ruta, None)[ruta], [("CLAUDE.md", "no")])
        con = ins.vista_codex(niveles, ruta, None, alternativos=["CLAUDE.md"])
        self.assertEqual(con[ruta], [("CLAUDE.md", "carga")])

    def test_borrador(self):
        ruta, _ = self.cadena("ClientBeta")
        escribir(os.path.join(ruta, "AGENTS.md"), "# ClientBeta\n" + ins.MARCA_BORRADOR + "\n")
        self.assertTrue(ins.nivel(ruta).borrador)

    def test_el_claude_md_de_usuario_no_cuenta(self):
        escribir(os.path.join(self.home, ".claude", "CLAUDE.md"), "# global\n")
        self.assertIsNone(ins.nivel(self.home).claude_punto)
