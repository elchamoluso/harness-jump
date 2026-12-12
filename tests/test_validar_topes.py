"""«agentes validar»: el tope de lo que carga siempre cada CLI, el AGENTS.md vacío y --arreglar para las skills."""

import os
import shutil
import subprocess
import sys
import tempfile
import unittest

import apoyo  # noqa: F401
from agentes import validar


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


if __name__ == "__main__":
    unittest.main()
