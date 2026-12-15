"""Las reglas globales de cada agente, generadas desde el Cerebro, y la ficha de la máquina."""

import contextlib
import io
import os

from apoyo import Entorno, escribir
from agentes import cli, ficha, generar, maquina

GRAPHIFY = ("<!-- graphify-global:inicio (lo gestiona ~/dev/graphify-global/install.sh) -->\n"
            "# Grafos\nbloque de graphify\n<!-- graphify-global:fin -->\n")


class Generar(Entorno):
    def setUp(self):
        super().setUp()
        os.environ["AGENTES_GEMINI_DIR"] = os.path.join(self.home, ".gemini")
        os.makedirs(os.path.join(self.home, ".gemini", "antigravity-cli"))    # agy está instalado: sus reglas van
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

    def test_claude_importa_el_indice_de_su_maquina(self):
        # Las notas comunes que solo valen en una máquina (MEMORY-<id>.md): Claude las carga por import, solo las suyas.
        m = maquina.cargar()
        mem = os.path.join(self.cerebro, "memoria")
        sin = generar.componer("claude", m, generar.leer_fuentes(m))
        self.assertIn(f"@{os.path.join(mem, 'MEMORY.md')}", sin)
        self.assertNotIn("MEMORY-pruebas.md", sin)                    # sin el archivo, no hay import
        escribir(os.path.join(mem, "MEMORY-pruebas.md"), "- [M](m.md) — solo aquí\n")
        escribir(os.path.join(mem, "MEMORY-otra.md"), "- [O](o.md) — en otra\n")
        con = generar.componer("claude", m, generar.leer_fuentes(m))
        self.assertIn(f"@{os.path.join(mem, 'MEMORY-pruebas.md')}", con)
        self.assertNotIn("MEMORY-otra.md", con)
        self.assertNotIn("MEMORY-pruebas.md", generar.componer("agy", m, generar.leer_fuentes(m)))   # agy: por el hook

    def test_el_ensayo_con_diff_enseña_el_texto_y_no_escribe(self):
        # Para revisar las reglas antes de aplicarlas: el texto que cambia, no solo los bytes.
        m = maquina.cargar()
        salida = io.StringIO()
        with contextlib.redirect_stdout(salida):
            cli.main(["sincronizar", "--ensayo", "--diff"])
        self.assertIn("+- Regla común.", salida.getvalue())
        self.assertIn("+## Esta máquina: «pruebas»", salida.getvalue())
        self.assertFalse(os.path.exists(generar.destino("claude", m)))
        self.assertFalse(os.path.exists(generar.destino("agy", m)))
        salida = io.StringIO()
        with contextlib.redirect_stdout(salida):
            cli.main(["sincronizar", "--diff"])                       # --diff solo no escribe: es un ensayo
        self.assertIn("+- Regla común.", salida.getvalue())
        self.assertFalse(os.path.exists(generar.destino("claude", m)))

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

    def test_el_bloque_con_el_nombre_de_antes_se_sustituye(self):
        """Un CLAUDE.md con el bloque de antes del cambio de nombre (las marcas «agentes-global»): el bloque nuevo va en
        su sitio, sin dejar las reglas dos veces ni guardar una copia como si fuera un archivo hecho a mano."""
        viejo = ("<!-- agentes-global:inicio · GENERADO por «agentes sincronizar»: no lo edites aquí, se edita en el "
                 "Cerebro -->\n<!-- agentes-global:huella 0123456789ab -->\n\nreglas viejas\n\n<!-- agentes-global:fin -->\n")
        escribir(generar.destino("claude"), viejo + "\n" + GRAPHIFY)
        m = maquina.cargar()
        self.assertFalse(generar.al_dia(m)["claude"])
        c = {c.agente: c for c in generar.planear(m)}["claude"]
        self.assertTrue(c.despues.startswith(generar.INICIO))
        self.assertNotIn("agentes-global", c.despues)
        self.assertNotIn("reglas viejas", c.despues)
        self.assertIn("bloque de graphify", c.despues)
        generar.escribir(c)
        self.assertFalse(os.path.exists(generar.destino("claude") + ".antes-agentes"))
        self.assertTrue(generar.al_dia(m)["claude"])
        self.assertFalse({c.agente: c for c in generar.planear(m)}["claude"].cambia)
        # Con los dos bloques (el nuevo y uno viejo que volvió), el viejo sale.
        with open(generar.destino("claude"), encoding="utf-8") as fh:
            ahora = fh.read()
        escribir(generar.destino("claude"), viejo + "\n" + ahora)
        c = {c.agente: c for c in generar.planear(m)}["claude"]
        self.assertNotIn("agentes-global", c.despues)
        self.assertEqual(c.despues, ahora)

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
        self.assertNotIn("codex", generar.al_dia(m))       # Codex no está instalado: no hay nada que mirar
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

    def test_ruta_dice_donde_va_sin_escribir_nada(self):
        # bootstrap.sh la usa para escribir la ficha solo cuando falta.
        os.makedirs(self.u("Cerebro"), exist_ok=True)
        with contextlib.redirect_stdout(io.StringIO()) as salida:
            self.assertEqual(cli.main(["maquina", "--ruta"]), 0)
        self.assertEqual(salida.getvalue(), self.u("Cerebro", "maquinas", "pruebas.md") + "\n")
        self.assertFalse(os.path.exists(self.u("Cerebro", "maquinas")))

    def test_ruta_sin_cerebro_sale_con_1(self):
        with contextlib.redirect_stderr(io.StringIO()) as error:
            self.assertEqual(cli.main(["maquina", "--ruta"]), 1)
        self.assertIn("no encuentro la Unidad Cerebro", error.getvalue())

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
