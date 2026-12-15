"""Qué proyecto es cada carpeta, globs por tramos y carpetas de material."""

import contextlib
import io
import json
import os
import unittest

from apoyo import Entorno, escribir
from agentes import claude, cli, hook, mantener, maquina
from agentes.proyectos import Mapa, casa_glob, casa_prefijo, raiz_git


class Globs(unittest.TestCase):
    def test_asterisco_no_cruza_barras(self):
        self.assertTrue(casa_glob("a/b", "a/*"))
        self.assertFalse(casa_glob("a/b/c", "a/*"))

    def test_doble_asterisco(self):
        self.assertTrue(casa_glob("x/y/2026-10-12-ficha", "**/[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]-*"))
        self.assertTrue(casa_glob("2026-10-12-ficha", "**/[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]-*"))
        self.assertFalse(casa_glob("x/ficha", "**/[0-9][0-9][0-9][0-9]-*"))

    def test_prefijo(self):
        self.assertTrue(casa_prefijo("dev/study/study-cli/lib", "dev/study/*"))
        self.assertTrue(casa_prefijo("dev/study", "dev/study"))
        self.assertFalse(casa_prefijo("dev/studyx", "dev/study"))


class Resolver(Entorno):
    def mapa(self):
        return Mapa(maquina.cargar())

    def test_unidad(self):
        u = self.mapa().resolver(self.u("Study", "04-Track"))
        self.assertEqual(u.proyecto.nombre, "Study")
        self.assertEqual(u.proyecto.memoria, self.u("Study", "memoria"))
        self.assertTrue(u.en_drive)
        self.assertEqual(u.relativa, "04-Track")

    def test_memoria_propia_de_workspace(self):
        u = self.mapa().resolver(self.u("Workspace", "01-marketing"))
        self.assertEqual(u.proyecto.memoria, self.u("Workspace", ".claude", "memory"))

    def test_cerebro(self):
        os.makedirs(self.u("Cerebro", "memoria"))
        u = self.mapa().resolver(self.u("Cerebro", "memoria"))
        self.assertEqual(u.proyecto.nombre, "Cerebro")
        self.assertEqual(u.proyecto.tipo, "cerebro")

    def test_mydrive(self):
        u = self.mapa().resolver(os.path.join(self.drive, "MyDrive"))
        self.assertEqual(u.proyecto.tipo, "mydrive")

    def test_repos_del_mapa(self):
        repo = os.path.join(self.home, "dev", "study", "study-cli")
        os.makedirs(os.path.join(repo, ".git"))
        u = self.mapa().resolver(os.path.join(repo))
        self.assertEqual(u.proyecto.nombre, "Study")
        self.assertEqual(u.git, repo)

    def test_lo_demas_del_home_es_del_cerebro(self):
        os.makedirs(os.path.join(self.home, "dev", "graphify-global"))
        for ruta in (self.home, os.path.join(self.home, "dev", "graphify-global")):
            with self.subTest(ruta=ruta):
                self.assertEqual(self.mapa().resolver(ruta).proyecto.nombre, "Cerebro")

    def test_git_en_la_drive(self):
        programa = self.u("Study", "05-Program")
        os.makedirs(os.path.join(programa, ".git"))
        os.makedirs(os.path.join(programa, "2o-ano"))
        self.assertEqual(raiz_git(os.path.join(programa, "2o-ano")), programa)

    def test_material(self):
        m = self.mapa()
        for nombre in ("imagens", "imagens-loja", "evidencias-2026-09-21", "_v4_archivo", "99-archivo",
                       "2026-10-15-capturas", "04-arquivo-fotografico", "90-tipografia", "memory", "Fotos workshop"):
            with self.subTest(nombre=nombre):
                self.assertTrue(m.es_material(nombre))
        for nombre in ("1001 - Course One", "2026-10-12-ficha", "01-sistema-visual", "marca",
                       "Nivel 1", "curriculum"):
            with self.subTest(nombre=nombre):
                self.assertFalse(m.es_material(nombre))

    def test_mapa_del_cerebro_manda(self):
        escribir(self.u("Cerebro", "proyectos.json"),
                 '{"memoria": "mem", "locales": [], "trabajo": {}, "material": "^zz$"}')
        m = self.mapa()
        self.assertEqual(m.resolver(self.u("Study")).proyecto.memoria, self.u("Study", "mem"))
        self.assertTrue(m.es_material("zz"))


class MemoriaPrestada(Entorno):
    """«@<Proyecto>»: una Unidad satélite (TeamProject, la del grupo del Program) usa la memoria de su proyecto."""

    def setUp(self):
        super().setUp()
        escribir(self.u("TeamProject", "AGENTS.md"), "# TeamProject\n")
        escribir(self.u("TeamProject", "Marca", "logo.svg"), "x")
        escribir(self.u("Study", "memoria", "MEMORY.md"), "# Memoria — Study\n")
        escribir(self.u("Study", "memoria", "handoffs", "HANDOFF-prueba.md"), "# Handoff de prueba\n")
        self.proyectos({"TeamProject": {"memoria": "@Study", "agents_md": "solo-raiz"}})

    def proyectos(self, proyectos):
        escribir(self.u("Cerebro", "proyectos.json"),
                 json.dumps({"memoria": "memoria", "proyectos": proyectos, "locales": [], "trabajo": {}},
                            ensure_ascii=False))

    def mapa(self):
        return Mapa(maquina.cargar())

    def test_la_unidad_usa_la_memoria_de_su_proyecto(self):
        u = self.mapa().resolver(self.u("TeamProject", "Marca"))
        self.assertEqual(u.proyecto.nombre, "TeamProject")
        self.assertEqual(u.proyecto.memoria, self.u("Study", "memoria"))
        self.assertEqual(u.proyecto.memoria_de, "Study")
        self.assertTrue(u.proyecto.solo_raiz)

    def test_el_dueno_no_cambia(self):
        p = self.mapa().resolver(self.u("Study")).proyecto
        self.assertEqual(p.memoria, self.u("Study", "memoria"))
        self.assertIsNone(p.memoria_de)

    def test_el_indice_de_handoffs_no_los_repite(self):
        m = maquina.cargar()
        texto = mantener.indice_handoffs(m, Mapa(m))
        # Una sola entrada (el nombre sale dos veces en ella: en el texto del enlace y en la ruta).
        self.assertEqual(texto.count("[HANDOFF-prueba.md]"), 1)
        self.assertIn("## Study", texto)
        self.assertNotIn("## TeamProject", texto)

    def test_memoria_revisar_no_la_repite(self):
        salida = io.StringIO()
        with contextlib.redirect_stdout(salida):
            cli._memoria_revisar(maquina.cargar(), None, False)
        self.assertIn("Study", salida.getvalue())
        self.assertNotIn("TeamProject", salida.getvalue())
        self.assertNotIn("de máquina", salida.getvalue())

    def test_memoria_revisar_cuenta_los_indices_de_maquina(self):
        escribir(self.u("Study", "memoria", "MEMORY-pruebas.md"), "# Solo aquí\n")
        salida = io.StringIO()
        with contextlib.redirect_stdout(salida):
            cli._memoria_revisar(maquina.cargar(), None, False)
        self.assertIn("1 índice(s) de máquina", salida.getvalue())

    def test_el_hook_enlaza_la_memoria_de_su_proyecto(self):
        texto = hook.principal("claude", json.dumps({"cwd": self.u("TeamProject"), "source": "startup"}))
        self.assertIn("Handoffs abiertos en «Study»", texto)
        enlace = os.path.join(self.home, ".claude", "projects", claude.nombre_proyecto(self.u("TeamProject")), "memory")
        self.assertEqual(os.path.realpath(enlace), os.path.realpath(self.u("Study", "memoria")))

    def test_un_ciclo_no_se_cuelga(self):
        self.proyectos({"TeamProject": {"memoria": "@Study"}, "Study": {"memoria": "@TeamProject"}})
        m = self.mapa()
        for unidad in ("TeamProject", "Study"):
            with self.subTest(unidad=unidad):
                self.assertIsNotNone(m.resolver(self.u(unidad)).proyecto.memoria)

    def test_un_dueno_que_aqui_no_se_monta(self):
        self.proyectos({"TeamProject": {"memoria": "@Ausente"}})
        p = self.mapa().resolver(self.u("TeamProject")).proyecto
        self.assertIsNone(p.memoria)
        self.assertEqual(p.memoria_de, "Ausente")
