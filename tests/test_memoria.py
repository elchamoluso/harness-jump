"""La memoria por proyecto: índices, handoffs y el enlace de la memoria de Claude."""

import os

from apoyo import Entorno, escribir
from agentes import claude, maquina, memoria
from agentes.proyectos import Mapa

NOTA = "---\nname: {n}\ndescription: \"{d}\"\nmetadata:\n  type: feedback\n---\n\nCuerpo.\n"


class Indices(Entorno):
    def setUp(self):
        super().setUp()
        self.mem = self.u("Study", "memoria")
        escribir(os.path.join(self.mem, "a.md"), NOTA.format(n="a", d="la nota a"))
        escribir(os.path.join(self.mem, "b.md"), NOTA.format(n="b", d="la nota b"))
        escribir(os.path.join(self.mem, "context", "c.md"), "# Sin frontmatter\n")
        escribir(os.path.join(self.mem, "handoffs", "HANDOFF-x.md"), "# El handoff de x\nEstado: a medias\n")
        escribir(os.path.join(self.mem, "MEMORY.md"),
                 "# Memoria\n\n## Notas\n- [A](a.md) — la a\n- [Rota](no-existe.md) — se borró\n")

    def test_revisar(self):
        r = memoria.revisar(self.mem)
        self.assertEqual(r.notas, 3)
        self.assertEqual(sorted(r.sin_indice), ["b.md", "context/c.md"])
        self.assertEqual(r.rotas, ["no-existe.md"])
        self.assertEqual(r.sin_frontmatter, ["context/c.md"])
        self.assertEqual(r.handoffs, ["HANDOFF-x.md"])

    def test_arreglar(self):
        self.assertEqual(memoria.arreglar(self.mem), (2, 1))
        r = memoria.revisar(self.mem)
        self.assertEqual((r.sin_indice, r.rotas), ([], []))
        with open(os.path.join(self.mem, "MEMORY.md"), encoding="utf-8") as fh:
            texto = fh.read()
        self.assertIn("## Sin clasificar", texto)
        self.assertIn("- [b](b.md) — la nota b", texto)
        self.assertNotIn("no-existe.md", texto)

    def test_agents_y_claude_no_son_notas(self):
        # El protocolo pone un AGENTS.md y su puntero CLAUDE.md en cada carpeta memoria/: no son notas sin índice.
        escribir(os.path.join(self.mem, "AGENTS.md"), "# memoria\n")
        escribir(os.path.join(self.mem, "CLAUDE.md"), "@AGENTS.md\n")
        escribir(os.path.join(self.mem, "context", "AGENTS.md"), "# context\n")
        r = memoria.revisar(self.mem)
        self.assertEqual(r.notas, 3)
        self.assertEqual(sorted(r.sin_indice), ["b.md", "context/c.md"])
        self.assertEqual(memoria.arreglar(self.mem), (2, 1))
        with open(os.path.join(self.mem, "MEMORY.md"), encoding="utf-8") as fh:
            texto = fh.read()
        self.assertNotIn("AGENTS.md", texto)
        self.assertNotIn("CLAUDE.md", texto)

    def test_el_indice_de_una_maquina_indexa_y_no_es_nota(self):
        # Las notas que solo valen en una máquina van en su MEMORY-<id>.md, junto al índice: no en el común.
        escribir(os.path.join(self.mem, "MEMORY-pruebas.md"),
                 "# Solo en «pruebas»\n- [B](b.md) — la b\n- [Rota](se-fue.md) — tampoco está\n")
        r = memoria.revisar(self.mem)
        self.assertEqual(r.notas, 3)                                  # el MEMORY-<id>.md no es una nota
        self.assertEqual(r.sin_indice, ["context/c.md"])              # la b está en el índice de su máquina
        self.assertEqual(r.rotas, ["no-existe.md", "se-fue.md"])
        self.assertEqual(r.de_maquina, ["MEMORY-pruebas.md"])
        self.assertEqual(memoria.arreglar(self.mem), (1, 2))
        with open(os.path.join(self.mem, "MEMORY.md"), encoding="utf-8") as fh:
            comun = fh.read()
        with open(os.path.join(self.mem, "MEMORY-pruebas.md"), encoding="utf-8") as fh:
            de_maquina = fh.read()
        self.assertNotIn("b.md", comun)                               # no se repite en el común
        self.assertIn("- [B](b.md) — la b", de_maquina)
        self.assertNotIn("se-fue.md", de_maquina)                     # la línea rota sale de donde estaba

    def test_arreglar_lleva_la_nota_de_una_maquina_a_su_indice(self):
        # Una nota nueva que dice «maquina: <id>» va al MEMORY-<id>.md de su máquina, no al índice que cargan todas.
        escribir(os.path.join(self.mem, "solo-alli.md"),
                 "---\nname: solo-alli\ndescription: \"solo en otra\"\nmaquina: otra\n---\n")
        self.assertEqual(memoria.arreglar(self.mem), (3, 1))
        with open(os.path.join(self.mem, "MEMORY.md"), encoding="utf-8") as fh:
            comun = fh.read()
        with open(os.path.join(self.mem, "MEMORY-otra.md"), encoding="utf-8") as fh:
            de_maquina = fh.read()
        self.assertIn("- [b](b.md) — la nota b", comun)
        self.assertNotIn("solo-alli.md", comun)
        self.assertTrue(de_maquina.startswith("# "))
        self.assertIn("- [solo-alli](solo-alli.md) — solo en otra", de_maquina)
        self.assertEqual(memoria.revisar(self.mem).sin_indice, [])

    def test_handoffs(self):
        self.assertEqual(memoria.handoffs(self.mem), [("HANDOFF-x.md", "El handoff de x")])

    def test_frontmatter_con_maquina_y_fingerprint(self):
        fm = memoria.frontmatter(
            "---\nname: x\ndescription: \"d\"\nmaquina: workstation-a\n"
            "harness_fingerprint: abcdef0123456789\nevidencia: \"test_hook passed\"\n---\n"
        )
        self.assertEqual(fm["maquina"], "workstation-a")
        self.assertEqual(fm["harness_fingerprint"], "abcdef0123456789")
        self.assertEqual(fm["evidencia"], "test_hook passed")

    def test_revisar_cuenta_notas_con_fingerprint(self):
        escribir(
            os.path.join(self.mem, "con-fp.md"),
            "---\nname: con-fp\ndescription: \"con huella\"\nharness_fingerprint: 1122334455667788\n---\n",
        )
        r = memoria.revisar(self.mem)
        self.assertEqual(r.con_fingerprint, 1)


class EnlacesClaude(Entorno):
    def mapa(self):
        return Mapa(maquina.cargar())

    def test_proyecto_por_el_nombre_aunque_la_carpeta_se_renombrara(self):
        m = self.mapa()
        vieja = claude.nombre_proyecto(self.u("Study", "02-Escuela-Musica-ALT-ORG", "Nivel 1"))
        self.assertEqual(memoria.proyecto_de_carpeta_claude(vieja, m).nombre, "Study")
        self.assertEqual(memoria.proyecto_de_carpeta_claude(claude.nombre_proyecto(self.home), m).nombre, "Cerebro")
        repo = claude.nombre_proyecto(os.path.join(self.home, "dev", "study", "study-cli"))
        self.assertEqual(memoria.proyecto_de_carpeta_claude(repo, m).nombre, "Study")
        luso = claude.nombre_proyecto(os.path.join(self.home, "dev", "workspace-web"))
        self.assertEqual(memoria.proyecto_de_carpeta_claude(luso, m).nombre, "Workspace")
        otro = claude.nombre_proyecto(os.path.join(self.home, "dev", "graphify-global"))
        self.assertEqual(memoria.proyecto_de_carpeta_claude(otro, m).nombre, "Cerebro")
        # «ClientRestricted» no se confunde con «ClientGamma».
        may = claude.nombre_proyecto(self.u("ClientRestricted", "05-tecnologia"))
        self.assertEqual(memoria.proyecto_de_carpeta_claude(may, m).nombre, "ClientRestricted")

    def test_los_recuentos_no_cuentan_agents_ni_claude(self):
        ruta = self.u("Study", "04-Track")
        d = claude.dir_memoria(ruta)
        for n in ("vieja.md", "MEMORY.md", "MEMORY-pruebas.md", "AGENTS.md", "CLAUDE.md"):
            escribir(os.path.join(d, n), "x")
        self.assertEqual(claude.estado_memoria(ruta)["notas"], 1)
        planes = {os.path.basename(e.carpeta): e for e in memoria.plan_enlaces(self.mapa())}
        self.assertEqual(planes[os.path.basename(os.path.dirname(d))].estado, "sustituir (1 notas)")

    def test_enlazar_mueve_lo_que_habia_y_deja_el_symlink(self):
        os.makedirs(self.u("Study", "memoria"))
        carpeta = os.path.join(self.home, ".claude", "projects",
                               claude.nombre_proyecto(self.u("Study", "04-Track")))
        escribir(os.path.join(carpeta, "memory", "vieja.md"), "x")
        planes = {os.path.basename(e.carpeta): e for e in memoria.plan_enlaces(self.mapa())}
        e = planes[os.path.basename(carpeta)]
        self.assertEqual(e.estado, "sustituir (1 notas)")
        respaldo = os.path.join(self.tmp, "respaldo")
        memoria.enlazar(e, respaldo)
        mem = os.path.join(carpeta, "memory")
        self.assertTrue(os.path.islink(mem))
        self.assertEqual(os.path.realpath(mem), os.path.realpath(self.u("Study", "memoria")))
        movidas = [os.path.join(r, f) for r, _, fs in os.walk(respaldo) for f in fs]
        self.assertTrue(any(m.endswith("vieja.md") for m in movidas))
        again = {os.path.basename(x.carpeta): x for x in memoria.plan_enlaces(self.mapa())}
        self.assertEqual(again[os.path.basename(carpeta)].estado, "ya enlazada")
