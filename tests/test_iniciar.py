"""«agentes iniciar» y «agentes mantener»: AGENTS.md y punteros en las carpetas de trabajo, sin pisar nada."""

import os

from apoyo import PUNTERO, Entorno, escribir
from agentes import iniciar, instrucciones as ins, mantener
from agentes.maquina import cargar


def leer(ruta):
    with open(ruta, encoding="utf-8") as fh:
        return fh.read()


class Iniciar(Entorno):
    def setUp(self):
        super().setUp()
        self.maquina = cargar()
        self.ufcd = self.u("Study", "04-Track", "1001 - Course One")

    def test_borrador_con_lo_que_hay_y_su_puntero(self):
        r = iniciar.iniciar(self.ufcd, self.maquina, mcp_claude=False)
        self.assertEqual(r.hechos, ["AGENTS.md (borrador)", "CLAUDE.md puntero"])
        texto = leer(os.path.join(self.ufcd, "AGENTS.md"))
        self.assertTrue(texto.startswith("# 1001 - Course One\n" + ins.MARCA_BORRADOR))
        self.assertIn("| `2026-10-12-ficha/` | |", texto)
        self.assertTrue(ins.nivel(self.ufcd).borrador)
        self.assertTrue(ins.es_puntero(leer(os.path.join(self.ufcd, "CLAUDE.md"))))
        self.assertEqual(iniciar.iniciar(self.ufcd, self.maquina, mcp_claude=False).hechos, [])   # ya está

    def test_un_claude_md_completo_pasa_tal_cual(self):
        team_a = self.u("Organization", "02-teams", "team-a")
        r = iniciar.iniciar(team_a, self.maquina, mcp_claude=False)
        self.assertEqual(leer(os.path.join(team_a, "AGENTS.md")), "# Team-A\nreglas\n")
        self.assertEqual(leer(os.path.join(team_a, "CLAUDE.md")), iniciar.PUNTERO)
        self.assertIn("mismo contenido", r.hechos[0])

    def test_no_pisa_un_agents_y_un_claude_completos(self):
        raiz = self.u("Organization")
        r = iniciar.iniciar(raiz, self.maquina, mcp_claude=False)
        self.assertEqual(r.hechos, [])
        self.assertIn("fúndelos a mano", r.avisos[0])
        self.assertEqual(leer(os.path.join(raiz, "CLAUDE.md")), "# Organization\nversión B, distinta\n")

    def test_material_fuera_de_la_drive_y_carpetas_nuevas(self):
        imagens = os.path.join(self.ufcd, "2026-10-12-ficha", "imagens")
        with self.assertRaises(ValueError):
            iniciar.iniciar(imagens, self.maquina, mcp_claude=False)
        self.assertIn("AGENTS.md (borrador)", iniciar.iniciar(imagens, self.maquina, mcp_claude=False, forzar=True).hechos)
        with self.assertRaises(ValueError):
            iniciar.iniciar(os.path.join(self.home, "otra"), self.maquina, mcp_claude=False)
        nueva = self.u("Workspace", "07-nueva-area")
        r = iniciar.iniciar(nueva, self.maquina, mcp_claude=False)
        self.assertEqual(r.hechos[0], "carpeta creada")
        self.assertIn("(Vacía por ahora.)", leer(os.path.join(nueva, "AGENTS.md")))

    def test_un_proyecto_que_lo_quiere_solo_en_la_raiz(self):
        # ClientRestricted: su AGENTS.md prohíbe AGENTS.md en subcarpetas (proyectos.json, «solo-raiz»).
        with self.assertRaises(ValueError):
            iniciar.iniciar(self.u("ClientRestricted", "00-direccion"), self.maquina, mcp_claude=False)
        from agentes import hook, revisar
        hallazgos = [h.ruta for h in revisar.revisar(self.maquina)["hallazgos"] if h.tipo == "sin_agents"]
        self.assertNotIn(self.u("ClientRestricted", "00-direccion"), hallazgos)
        texto = hook.principal("claude", '{"cwd": "%s"}' % self.u("ClientRestricted", "00-direccion"))
        self.assertNotIn("no tiene AGENTS.md", texto)

    def test_puntero_solo_si_no_hay_claude_md(self):
        may = self.u("ClientRestricted")
        self.assertTrue(iniciar.poner_puntero(may))
        self.assertEqual(leer(os.path.join(may, "CLAUDE.md")), PUNTERO.replace(PUNTERO, iniciar.PUNTERO))
        self.assertFalse(iniciar.poner_puntero(may))


class Mantener(Entorno):
    def setUp(self):
        super().setUp()
        escribir(os.environ["AGENTES_MAQUINA_CONF"], f"maquina|pruebas\ndrive|{self.drive}\ndev|~/dev\nmantenedora|si\n")
        escribir(self.u("Cerebro", "AGENTS.md"), "# Cerebro\n")
        escribir(self.u("Study", "memoria", "handoffs", "HANDOFF-x.md"), "# El handoff de x\n")
        self.maquina = cargar()

    def test_ensayo_no_toca_y_despues_deja_borradores_punteros_e_indice(self):
        lineas, _ = mantener.mantener(self.maquina, ensayo=True)
        self.assertTrue(any("borrador de AGENTS.md" in x for x in lineas))
        self.assertFalse(os.path.exists(self.u("Study", "04-Track",
                                               "1001 - Course One", "AGENTS.md")))
        mantener.mantener(self.maquina)
        ufcd = self.u("Study", "04-Track", "1001 - Course One")
        self.assertTrue(ins.nivel(ufcd).borrador)
        self.assertTrue(os.path.exists(self.u("ClientRestricted", "CLAUDE.md")))           # el puntero que faltaba
        self.assertFalse(os.path.exists(self.u("Organization", "02-teams", "team-a", "AGENTS.md")))  # no convierte solo
        indice = leer(self.u("Cerebro", "handoffs.md"))
        self.assertIn("## Study", indice)
        self.assertIn("HANDOFF-x.md", indice)
        self.assertEqual(len(os.listdir(os.path.join(self.home, ".local", "share", "agentes", "cerebro"))), 1)
        lineas, _ = mantener.mantener(self.maquina, ensayo=True)
        self.assertFalse(any("borrador de AGENTS.md" in x for x in lineas))              # ya está todo

    def test_una_maquina_que_no_mantiene_no_escribe_en_la_drive(self):
        escribir(os.environ["AGENTES_MAQUINA_CONF"], f"maquina|pruebas\ndrive|{self.drive}\ndev|~/dev\nmantenedora|no\n")
        lineas, _ = mantener.mantener(cargar())
        self.assertIn("· esta máquina no mantiene la Drive (mantenedora|no): solo lo local", lineas)
        self.assertFalse(os.path.exists(self.u("ClientRestricted", "CLAUDE.md")))
