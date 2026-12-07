"""Las reglas globales de cada agente, generadas desde el Cerebro, y la ficha de la máquina."""

import os

from apoyo import Entorno, escribir
from agentes import ficha, generar, maquina

GRAPHIFY = ("<!-- graphify-global:inicio (lo gestiona ~/dev/graphify-global/install.sh) -->\n"
            "# Grafos\nbloque de graphify\n<!-- graphify-global:fin -->\n")


class Generar(Entorno):
    def setUp(self):
        super().setUp()
        os.environ["AGENTES_GEMINI_DIR"] = os.path.join(self.home, ".gemini")
        self.cerebro = self.u("Cerebro")
        escribir(os.path.join(self.cerebro, "AGENTS.md"), "# Cerebro\n\n## Cómo trabajo contigo\n- Regla común.\n")
        escribir(os.path.join(self.cerebro, "maquinas", "pruebas.md"),
                 "# Máquina «pruebas»\n\n" + ficha.INICIO + "\n- **Sistema:** x\n\n### Agentes y herramientas\n\n"
                 "| claude | 1 |\n\n**Kits** en `~/dev`: ninguno.\n\n" + ficha.FIN + "\n\n## Notas (a mano)\n\n- Nota.\n")

    def test_compone_comun_ficha_y_bloque(self):
        m = maquina.cargar()
        t = generar.componer("agy", m, generar.leer_fuentes(m))
        self.assertIn("- Regla común.", t)
        self.assertIn("## Esta máquina: «pruebas»", t)
        self.assertIn("### Notas (a mano)", t)            # los títulos de la ficha bajan un nivel
        self.assertNotIn("Agentes y herramientas", t)     # la tabla de versiones no pasa a las reglas
        self.assertNotIn(ficha.INICIO, t)
        self.assertIn("## Si eres agy", t)
        self.assertNotIn("## Si eres Codex", t)

    def test_claude_respeta_el_bloque_de_graphify_y_es_idempotente(self):
        escribir(generar.destino("claude"), GRAPHIFY)
        m = maquina.cargar()
        cambios = {c.agente: c for c in generar.planear(m)}
        primero = cambios["claude"].despues
        self.assertTrue(primero.startswith(generar.INICIO))
        self.assertIn("bloque de graphify", primero)
        generar.escribir(cambios["claude"])
        segundo = {c.agente: c for c in generar.planear(m)}["claude"]
        self.assertFalse(segundo.cambia)
        self.assertTrue(os.path.exists(generar.destino("claude") + ".antes-agentes"))

    def test_sin_reglas_comunes_no_escribe(self):
        os.remove(os.path.join(self.cerebro, "AGENTS.md"))
        for c in generar.planear(maquina.cargar()):
            self.assertIsNotNone(c.error)

    def test_agy_no_pasa_de_24_kb(self):
        escribir(os.path.join(self.cerebro, "AGENTS.md"), "# Cerebro\n" + "regla larga\n" * 3000)
        c = {c.agente: c for c in generar.planear(maquina.cargar())}["agy"]
        self.assertIsNotNone(c.error)
        self.assertIn("24000", c.error)

    def test_symlink_se_conserva(self):
        real = os.path.join(self.tmp, "cerebro-mac", "CLAUDE.md")
        escribir(real, "a mano\n")
        os.makedirs(os.path.dirname(generar.destino("claude")), exist_ok=True)
        os.symlink(real, generar.destino("claude"))
        c = {c.agente: c for c in generar.planear(maquina.cargar())}["claude"]
        generar.escribir(c)
        self.assertTrue(os.path.islink(generar.destino("claude")))
        with open(real, encoding="utf-8") as fh:
            self.assertIn("Regla común", fh.read())

    def test_al_dia(self):
        m = maquina.cargar()
        self.assertIsNone(generar.al_dia(m)["codex"])
        for c in generar.planear(m):
            generar.escribir(c)
        self.assertTrue(all(generar.al_dia(m).values()))
        escribir(os.path.join(self.cerebro, "AGENTS.md"), "# Cerebro\n- Otra regla.\n")
        self.assertFalse(generar.al_dia(m)["agy"])


class Ficha(Entorno):
    def test_fusionar_conserva_las_notas(self):
        bloque = f"{ficha.INICIO}\nnuevo\n{ficha.FIN}"
        actual = f"# Máquina «x»\n\n{ficha.INICIO}\nviejo\n{ficha.FIN}\n\n## Notas (a mano)\n\n- mía\n"
        r = ficha.fusionar(actual, "x", bloque)
        self.assertIn("nuevo", r)
        self.assertNotIn("viejo", r)
        self.assertIn("- mía", r)

    def test_fusionar_sin_ficha(self):
        r = ficha.fusionar(None, "x", f"{ficha.INICIO}\nb\n{ficha.FIN}")
        self.assertTrue(r.startswith("# Máquina «x»"))
        self.assertIn("## Notas (a mano)", r)

    def test_marca_suelta(self):
        with self.assertRaises(ValueError):
            ficha.fusionar(f"# M\n{ficha.INICIO}\nsin fin\n", "x", "b")

    def test_cuentas_por_carpeta(self):
        escribir(os.environ["GCUENTAS_CONF"],
                 "maquina|pruebas\ncuenta|a|a@x.com|p|workspace\ncuenta|b|b@x.com|p|personal\n"
                 "defecto|a\nruta|/d/Study|b\nconectores|b\n")
        reglas, defecto, conectores, emails = ficha.cuentas_por_carpeta()
        self.assertEqual(reglas, [("/d/Study", "b")])
        self.assertEqual((defecto, conectores, emails["b"]), ("a", "b", "b@x.com"))
        self.assertEqual(maquina.cargar().id, "pruebas")
        texto = ficha.generar(maquina.cargar(), versiones=False)
        self.assertIn("| `/d/Study` | `b` = b@x.com |", texto)
        self.assertIn("todo lo demás | `a` = a@x.com", texto)
