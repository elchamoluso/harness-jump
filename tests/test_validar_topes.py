"""«agentes validar»: el tope de lo que carga siempre cada CLI, el AGENTS.md vacío y --arreglar para las skills."""

import contextlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

import apoyo  # noqa: F401
from agentes import cli, reflexionar, validar


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = os.path.realpath(tempfile.mkdtemp(prefix="validar-topes-"))

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def w(self, rel, texto):
        ruta = os.path.join(self.tmp, rel)
        os.makedirs(os.path.dirname(ruta), exist_ok=True)
        with open(ruta, "w", encoding="utf-8") as fh:
            fh.write(texto)
        return ruta

    def codigos(self, surfaces=None, codigo=None):
        res = validar.validar_arbol(self.tmp, surfaces=surfaces)
        return [(p.codigo, p.nivel, os.path.relpath(p.ruta, self.tmp), p.superficie) for p in res.problemas
                if codigo is None or p.codigo == codigo]


class Topes(Base):
    def test_agy_corta_cada_agents_md_a_los_24000_bytes(self):
        self.w("AGENTS.md", "# Reglas\n" + "x" * 25_000)
        self.assertEqual(self.codigos(["claude", "agy"], "tope_superado"), [("tope_superado", "error", "AGENTS.md", "agy")])
        self.w("AGENTS.md", "# Reglas\n" + "x" * 20_000)
        self.assertEqual(self.codigos(["claude", "agy"], "tope_superado"), [])

    def test_codex_suma_la_cascada(self):
        self.w("AGENTS.md", "# Raíz\n" + "x" * 20_000)
        self.w("sub/AGENTS.md", "# Sub\n" + "y" * 20_000)
        self.assertEqual(self.codigos(["codex"], "tope_por_defecto"),
                         [("tope_por_defecto", "aviso", "sub/AGENTS.md", "codex")])   # 40 KB > 32 KiB, solo abajo
        self.w("sub/AGENTS.md", "# Sub\n" + "y" * 300_000)
        self.assertEqual(self.codigos(["codex"], "tope_superado"), [("tope_superado", "error", "sub/AGENTS.md", "codex")])

    def test_un_agents_md_vacio(self):
        self.w("AGENTS.md", "  \n")
        self.assertEqual(self.codigos(codigo="agents_vacio"), [("agents_vacio", "error", "AGENTS.md", "")])
        self.w("AGENTS.md", "# Reglas\n")
        self.w("sub/AGENTS.md", "")
        self.assertEqual(self.codigos(codigo="agents_vacio"), [("agents_vacio", "aviso", "sub/AGENTS.md", "")])

    @unittest.skipIf(hasattr(os, "geteuid") and os.geteuid() == 0, "root lee cualquier archivo")
    def test_un_agents_md_que_no_se_puede_leer_no_esta_vacio(self):
        """P2-11 (revisión 4): sin permiso de lectura, leer_texto() da None y se decía «vacío». (Un AGENTS.md que no es
        UTF-8 sí se lee, con caracteres de sustitución: no es este caso.)"""
        self.w("AGENTS.md", "# Reglas\n")
        sub = self.w("sub/AGENTS.md", "# Reglas de sub\n")
        os.chmod(sub, 0)
        try:
            self.assertEqual(self.codigos(codigo="agents_vacio"), [])
            self.assertEqual(self.codigos(codigo="agents_ilegible"), [("agents_ilegible", "aviso", "sub/AGENTS.md", "")])
        finally:
            os.chmod(sub, 0o644)


SKILL_CORTA = "---\nname: corta\ndescription: x\n---\nCuerpo.\n"


class Arreglar(Base):
    def test_anade_una_linea_por_skill_y_no_la_repite(self):
        self.w("AGENTS.md", "# Reglas\n")
        self.w(".claude/skills/corta/SKILL.md", SKILL_CORTA)
        self.assertTrue(self.codigos(codigo="skill_sin_trigger"))
        nuevo, diff = validar.arreglar_triggers(self.tmp)
        self.assertIn("+- `corta` (.claude/skills/corta/SKILL.md): x", diff)
        validar.escribir_triggers(self.tmp, nuevo)
        self.assertEqual(self.codigos(codigo="skill_sin_trigger"), [])
        self.assertEqual(validar.arreglar_triggers(self.tmp), (None, ""))
        self.w(".claude/skills/otra/SKILL.md", "---\nname: otra\n---\nCuerpo.\n")
        nuevo, _ = validar.arreglar_triggers(self.tmp)
        self.assertEqual(nuevo.count(validar.INICIO_SKILLS), 1)          # la nueva entra en el mismo bloque
        self.assertIn("- `otra` (.claude/skills/otra/SKILL.md): sin descripción", nuevo)

    def test_no_escribe_si_se_pasa_del_tope(self):
        agents = self.w("AGENTS.md", "# Reglas\n" + "r" * 23_980)
        self.w(".claude/skills/corta/SKILL.md", SKILL_CORTA)
        nuevo, motivo = validar.arreglar_triggers(self.tmp)
        self.assertIsNone(nuevo)
        self.assertIn("no cabe", motivo)
        with open(agents, encoding="utf-8") as fh:
            self.assertEqual(len(fh.read()), len("# Reglas\n") + 23_980)

    def test_por_la_linea_de_ordenes(self):
        agents = self.w("AGENTS.md", "# Reglas\n")
        self.w(".claude/skills/corta/SKILL.md", SKILL_CORTA)
        r = subprocess.run([sys.executable, "-I", os.path.join(apoyo.KIT, "bin", "agentes"), "validar", self.tmp,
                            "--arreglar"], capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("+- `corta`", r.stdout)
        self.assertIn("→ escrito", r.stdout)
        with open(agents, encoding="utf-8") as fh:
            self.assertIn(validar.FIN_SKILLS, fh.read())

    def test_respeta_la_cascada_de_codex(self):
        """P2-11 (revisión 4): el tope de Codex es la suma de los AGENTS.md hasta cada carpeta, y --arreglar no lo
        miraba: con 'codex' no había ningún tope, y con las superficies por defecto, solo el de agy."""
        agents = self.w("AGENTS.md", "# Reglas\n")
        self.w("sub/AGENTS.md", "# Sub\n" + "y" * (256 * 1024 - 100))       # cabe, pero por poco
        self.w(".claude/skills/corta/SKILL.md", SKILL_CORTA)
        self.w(".codex/skills/corta/SKILL.md", SKILL_CORTA)                    # la que ve Codex
        for surfaces in (["codex"], None, ["all"]):
            with self.subTest(surfaces=surfaces):
                nuevo, motivo = validar.arreglar_triggers(self.tmp, surfaces=surfaces)
                self.assertIsNone(nuevo)
                self.assertIn("no cabe", motivo)
                self.assertIn("codex", motivo)
        with open(agents, encoding="utf-8") as fh:
            self.assertEqual(fh.read(), "# Reglas\n")
        nuevo, _ = validar.arreglar_triggers(self.tmp, surfaces=["claude", "agy"])      # sin Codex, cabe
        self.assertIsNotNone(nuevo)

    def test_con_json_la_salida_sigue_siendo_json(self):
        self.w("AGENTS.md", "# Reglas\n")
        self.w(".claude/skills/corta/SKILL.md", SKILL_CORTA)
        agentes = [sys.executable, "-I", os.path.join(apoyo.KIT, "bin", "agentes"), "validar", self.tmp, "--json"]
        r = subprocess.run(agentes + ["--arreglar"], capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("ok", json.loads(r.stdout))
        self.assertIn("+- `corta`", r.stderr)
        self.assertIn("→ escrito", r.stderr)
        r = subprocess.run(agentes + ["--arreglar"], capture_output=True, text=True, timeout=60)   # ya no queda nada
        self.assertIn("ok", json.loads(r.stdout))
        self.assertIn("nada que cambiar", r.stderr)

    def test_marcadores_descolocados_no_revientan(self):
        """Un AGENTS.md editado a mano con el cierre antes que la apertura (o un marcador suelto): no se toca."""
        self.w(".claude/skills/corta/SKILL.md", SKILL_CORTA)
        for texto in (f"# Reglas\n{validar.FIN_SKILLS}\n- x\n{validar.INICIO_SKILLS}\n",
                      f"# Reglas\n{validar.INICIO_SKILLS}\n- x\n",
                      f"# Reglas\n{validar.INICIO_SKILLS}\n{validar.FIN_SKILLS}\n{validar.INICIO_SKILLS}\n"):
            with self.subTest(texto=texto):
                agents = self.w("AGENTS.md", texto)
                nuevo, motivo = validar.arreglar_triggers(self.tmp)
                self.assertIsNone(nuevo)
                self.assertIn("marcadores", motivo)
                r = subprocess.run([sys.executable, "-I", os.path.join(apoyo.KIT, "bin", "agentes"), "validar",
                                    self.tmp, "--arreglar"], capture_output=True, text=True, timeout=60)
                self.assertEqual(r.returncode, 1)
                self.assertIn("marcadores", r.stderr)
                self.assertNotIn("Traceback", r.stderr)
                with open(agents, encoding="utf-8") as fh:
                    self.assertEqual(fh.read(), texto)

    def test_experience_md_con_el_indice_descolocado(self):
        """Lo mismo en EXPERIENCE.md, que sí es nuestro: se rehace la cabecera y no se pierde lo que había."""
        exp = self.w("EXPERIENCE.md", f"# Experiencia de este proyecto\n\n{reflexionar.INDICE_FIN}\n- vieja\n"
                                      f"{reflexionar.INDICE_INICIO}\n\n## 2026-12-01 · vuelta anterior\n")
        leccion = {"cue": "c", "lesson": "l", "evidence": "e", "confidence": "baja", "ruta": "r"}
        reflexionar._escribir_experience(exp, "## nueva\n", leccion)
        with open(exp, encoding="utf-8") as fh:
            txt = fh.read()
        self.assertEqual((txt.count(reflexionar.INDICE_INICIO), txt.count(reflexionar.INDICE_FIN)), (1, 1))
        indice = txt.split(reflexionar.INDICE_INICIO, 1)[1].split(reflexionar.INDICE_FIN, 1)[0]
        self.assertIn("cue: c → lesson: l (baja)", indice)
        self.assertIn("## 2026-12-01 · vuelta anterior", txt)
        self.assertIn("- vieja", txt)
        self.assertTrue(txt.rstrip().endswith("## nueva"))


class Ayuda(unittest.TestCase):
    def test_la_ayuda_general_nombra_todas_las_opciones_de_validar(self):
        # P3-15 (revisión 4): «agentes --help» no decía que validar tiene --arreglar.
        salida = io.StringIO()
        with contextlib.redirect_stdout(salida), self.assertRaises(SystemExit):
            cli.main(["validar", "--help"])
        opciones = set(re.findall(r"--[a-z][a-z-]*", salida.getvalue())) - {"--help"}
        self.assertIn("--arreglar", opciones)
        lineas = cli.AYUDA.splitlines()
        i = next(n for n, ln in enumerate(lineas) if ln.strip().startswith("agentes validar"))
        for opcion in sorted(opciones):
            with self.subTest(opcion=opcion):
                self.assertIn(f"[{opcion}", lineas[i])


if __name__ == "__main__":
    unittest.main()
