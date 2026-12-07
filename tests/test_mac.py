"""Lo de la Mac: la memoria de My Drive en el Cerebro, los silos, las rutas de otro montaje y los MCP a mano."""

import json
import os

from apoyo import KIT, Entorno, escribir
from agentes import claude, generar, hook, mantener, mcp, memoria, util
from agentes.maquina import cargar
from agentes.proyectos import Mapa
from test_mcp import EntornoMCP

SILO = os.path.join("20-areas", "22-finanzas", "cuentas")


def mapa_con(entorno, **my_drive):
    """El mapa de proyectos del kit, con una entrada «My Drive», copiado al Cerebro de la prueba."""
    with open(os.path.join(KIT, "config", "proyectos.json"), encoding="utf-8") as fh:
        datos = json.load(fh)
    datos.setdefault("proyectos", {})["My Drive"] = my_drive
    escribir(entorno.u("Cerebro", "proyectos.json"), json.dumps(datos, ensure_ascii=False))


class MyDriveEnElCerebro(Entorno):
    def setUp(self):
        super().setUp()
        self.mydrive = os.path.join(self.drive, "MyDrive")
        self.comun = self.u("Cerebro", "memoria")
        self.silo = os.path.join(self.mydrive, SILO)
        os.makedirs(self.comun)
        os.makedirs(os.path.join(self.silo, ".claude", "memory"))
        os.makedirs(os.path.join(self.mydrive, "20-areas", "23-salud"))
        mapa_con(self, memoria="@Cerebro", silos=[SILO])

    def test_la_memoria_de_my_drive_es_la_comun(self):
        u = Mapa(cargar()).resolver(os.path.join(self.mydrive, "20-areas", "23-salud"))
        self.assertEqual(u.proyecto.nombre, "My Drive")
        self.assertEqual(u.proyecto.memoria, self.comun)

    def test_un_silo_conserva_su_memoria(self):
        mapa = Mapa(cargar())
        u = mapa.resolver(os.path.join(self.silo, "informes"))
        self.assertEqual(u.proyecto.nombre, "My Drive")                        # sigue siendo de My Drive…
        self.assertEqual(u.proyecto.memoria, os.path.join(self.silo, ".claude", "memory"))   # …con su memoria
        self.assertEqual(u.relativa, os.path.join(SILO, "informes"))
        p = memoria.proyecto_de_carpeta_claude(claude.nombre_proyecto(self.silo), mapa)
        self.assertEqual(p.memoria, os.path.join(self.silo, ".claude", "memory"))
        p = memoria.proyecto_de_carpeta_claude(claude.nombre_proyecto(self.mydrive), mapa)
        self.assertEqual(p.memoria, self.comun)

    def test_el_hook_no_toca_el_enlace_del_silo(self):
        carpeta = os.path.join(self.home, ".claude", "projects", claude.nombre_proyecto(self.silo))
        os.makedirs(carpeta)
        destino = os.path.join(self.silo, ".claude", "memory")
        os.symlink(destino, os.path.join(carpeta, "memory"))
        hook.principal("claude", json.dumps({"cwd": self.silo, "source": "startup"}))
        self.assertEqual(os.readlink(os.path.join(carpeta, "memory")), destino)
        self.assertEqual([e.estado for e in memoria.plan_enlaces(Mapa(cargar())) if e.carpeta == carpeta],
                         ["ya enlazada"])

    def test_el_hook_enlaza_my_drive_con_la_comun(self):
        hook.principal("claude", json.dumps({"cwd": self.mydrive, "source": "startup"}))
        enlace = os.path.join(self.home, ".claude", "projects", claude.nombre_proyecto(self.mydrive), "memory")
        self.assertEqual(os.path.realpath(enlace), os.path.realpath(self.comun))

    def test_el_cerebro_no_se_apunta_a_si_mismo(self):
        with open(self.u("Cerebro", "proyectos.json"), encoding="utf-8") as fh:
            datos = json.loads(fh.read())
        datos["proyectos"]["Cerebro"] = {"memoria": "@Cerebro"}
        escribir(self.u("Cerebro", "proyectos.json"), json.dumps(datos))
        self.assertEqual(Mapa(cargar()).cerebro().memoria, self.comun)


class OtroMontaje(Entorno):
    """En la Mac, una Unidad se ve por varias cuentas; la conf fija un montaje por Unidad (H7)."""

    def setUp(self):
        super().setUp()
        nube = os.path.join(self.home, "Library", "CloudStorage")
        self.a = os.path.join(nube, "GoogleDrive-a", "Discos partilhados")
        self.b = os.path.join(nube, "GoogleDrive-b", "Discos partilhados")
        for base in (self.a, self.b):
            os.makedirs(os.path.join(base, "Workspace", "01-marketing"))
        os.makedirs(os.path.join(self.a, "Cerebro", "memoria"))
        escribir(os.environ["AGENTES_MAQUINA_CONF"],
                 f"maquina|pruebas\ncompartidas|{self.a}\nunidad|Workspace|{os.path.join(self.b, 'Workspace')}\n")
        self.otra = os.path.join(self.a, "Workspace", "01-marketing")     # la misma Unidad, por el otro montaje

    def test_una_ruta_de_otro_montaje_queda_sin_proyecto(self):
        mapa = Mapa(cargar())
        u = mapa.resolver(self.otra)
        self.assertIsNone(u.proyecto)                                       # antes caía en «Cerebro»
        self.assertTrue(u.en_drive)
        self.assertEqual(mapa.resolver(os.path.join(self.b, "Workspace", "01-marketing")).proyecto.nombre,
                         "Workspace")
        self.assertIsNone(memoria.proyecto_de_carpeta_claude(claude.nombre_proyecto(self.otra), mapa))

    def test_el_hook_no_le_pone_la_memoria_comun(self):
        hook.principal("claude", json.dumps({"cwd": self.otra, "source": "startup"}))
        enlace = os.path.join(self.home, ".claude", "projects", claude.nombre_proyecto(self.otra), "memory")
        self.assertFalse(os.path.lexists(enlace))

    def test_lo_del_home_sigue_siendo_del_cerebro(self):
        os.makedirs(os.path.join(self.home, "dev", "graphify-global"))
        u = Mapa(cargar()).resolver(os.path.join(self.home, "dev", "graphify-global"))
        self.assertEqual(u.proyecto.nombre, "Cerebro")


class McpAMano(EntornoMCP):
    def test_con_mcp_claude_manual_el_temporizador_solo_avisa(self):
        conf = os.environ["AGENTES_MAQUINA_CONF"]
        escribir(conf, f"maquina|pruebas\ndrive|{self.drive}\ndev|~/dev\nmcp_claude|manual\n")
        m = cargar()
        self.assertEqual(m.errores, [])
        antes = [(s.nombre, len(c)) for s, c in mcp.huecos_claude(m)]
        self.assertTrue(antes)
        lineas, fallos = mantener.mantener(m)
        self.assertEqual([(s.nombre, len(c)) for s, c in mcp.huecos_claude(cargar())], antes)   # nada registrado
        self.assertTrue(any(x.startswith("· MCP") and "mcp_claude|manual" in x for x in lineas))
        self.assertFalse(any(x.startswith(("✓ MCP", "✗ MCP")) for x in lineas))

    def test_un_valor_raro_es_un_error(self):
        escribir(os.environ["AGENTES_MAQUINA_CONF"], f"maquina|pruebas\ndrive|{self.drive}\nmcp_claude|a-veces\n")
        self.assertTrue(any("mcp_claude" in e and "auto" in e and "manual" in e for e in cargar().errores))


class SinDescargar(Entorno):
    """Drive para ordenador deja ficheros sin descargar, y el temporizador (launchd) puede no poder leerlos: lo que no
    se lee no puede acabar en unas reglas a medias ni en una copia rota. Se simula con chmod 000."""

    def setUp(self):
        super().setUp()
        if os.geteuid() == 0:
            self.skipTest("como root, chmod 000 no impide leer")
        escribir(self.u("Cerebro", "AGENTS.md"), "# Cerebro\n\n- Regla común.\n")
        self.ficha = self.u("Cerebro", "maquinas", "pruebas.md")
        escribir(self.ficha, "# Máquina «pruebas»\n\n## Notas (a mano)\n\n- G-3 rige aquí.\n")
        m = cargar()
        for c in generar.planear(m):
            generar.escribir(c)
        self.reglas = {c.agente: c.ruta for c in generar.planear(m)}["claude"]
        with open(self.reglas, encoding="utf-8") as fh:
            self.antes = fh.read()
        self.assertIn("G-3 rige aquí", self.antes)

    def test_una_ficha_ilegible_no_toca_las_reglas(self):
        os.chmod(self.ficha, 0)
        m = cargar()
        c = {c.agente: c for c in generar.planear(m)}["claude"]
        self.assertIn("no pude leer", c.error or "")
        self.assertFalse(c.cambia)
        _, fallos = mantener.mantener(m)
        self.assertTrue(fallos)
        with open(self.reglas, encoding="utf-8") as fh:
            self.assertEqual(fh.read(), self.antes)                      # intactas, con la ficha

    def test_una_copia_fallida_no_deja_el_temporal(self):
        os.chmod(self.ficha, 0)
        with self.assertRaises(OSError):
            mantener.copia_cerebro(cargar())
        destino = os.path.expanduser(mantener.COPIAS)
        self.assertEqual([f for f in os.listdir(destino) if f.endswith(".tmp")], [])

    def test_materializar_no_revienta(self):
        self.assertIsInstance(util.materializar_drive(), bool)
