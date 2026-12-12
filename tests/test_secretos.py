"""La trampa de secretos: el ledger los tacha, el reflector no los escribe y «agentes validar» avisa.

Los secretos de mentira se montan al ejecutar (por partes), para que ningún escáner tome este archivo por una fuga.
"""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

import apoyo  # noqa: F401
from agentes import ledger, reflexionar, secretos, validar

OPENAI = "sk" + "-proj-" + "Ab3" * 12
GITHUB = "gh" + "p_" + "x7Y" * 12
GOOGLE = "AI" + "za" + "S" * 35
AWS = "AK" + "IA" + "ABCDEFGHIJKLMNOP"
PEM = "-----BEGIN " + "OPENSSH PRIVATE KEY-----"
BEARER = "Authorization: " + "Bearer " + "abc.DEF-ghi_" * 3


class Buscar(unittest.TestCase):
    def test_reconoce_las_formas_conocidas(self):
        for secreto, tipo in ((OPENAI, "clave de OpenAI"), (GITHUB, "token de GitHub"), (GOOGLE, "clave de Google"),
                              (AWS, "clave de AWS"), (PEM, "clave privada PEM"), (BEARER, "token Bearer")):
            with self.subTest(tipo=tipo):
                hallados = secretos.buscar(f"línea uno\nantes {secreto} después\n")
                self.assertEqual([(h.tipo, h.linea) for h in hallados], [(tipo, 2)])

    def test_no_ve_secretos_en_texto_normal(self):
        for texto in ("usa scikit-learn y sk-learn", "skeleton key", "el token de sesión caduca", "Bearer corto",
                      "la skill sk-review-pull-requests-rapido-y-limpio",
                      "ghp_corto", "AKIA en minúsculas akiaabcdefghijklmnop", "eyJ.no.es"):
            with self.subTest(texto=texto):
                self.assertEqual(secretos.buscar(texto), [])

    def test_tachar_quita_el_secreto_y_deja_lo_demas(self):
        t = secretos.tachar(f"cat ~/x {OPENAI} y {GITHUB}")
        self.assertNotIn(OPENAI, t)
        self.assertNotIn(GITHUB, t)
        self.assertEqual(t, "cat ~/x [secreto tachado: clave de OpenAI] y [secreto tachado: token de GitHub]")
        self.assertEqual(secretos.tachar_todo({"a": [f"x {AWS}"], "n": 3}), {"a": ["x [secreto tachado: clave de AWS]"], "n": 3})


class Escrituras(unittest.TestCase):
    def setUp(self):
        self.tmp = os.path.realpath(tempfile.mkdtemp(prefix="secretos-test-"))
        self.env_antes = dict(os.environ)
        self.harness = os.path.join(self.tmp, "brain")
        shutil.copytree(os.path.join(apoyo.KIT, "templates", "brain"), self.harness)
        self.ledger_path = os.path.join(self.tmp, "ledger.jsonl")
        os.environ["AGENTES_LEDGER_PATH"] = self.ledger_path

    def tearDown(self):
        os.environ.clear()
        os.environ.update(self.env_antes)
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_el_ledger_no_guarda_el_secreto(self):
        ledger.registrar("firewall", "deny", target="run_command", detail=f"curl -H '{BEARER}'",
                         extra={"orden": f"echo {OPENAI}"})
        with open(self.ledger_path, encoding="utf-8") as fh:
            linea = fh.read()
        self.assertNotIn("abc.DEF-ghi_", linea)
        self.assertNotIn(OPENAI, linea)
        evento = json.loads(linea)
        self.assertIn("[secreto tachado: token Bearer]", evento["detail"])
        self.assertIn("[secreto tachado: clave de OpenAI]", evento["extra"]["orden"])

    def test_el_reflector_no_escribe_secretos_en_la_memoria(self):
        handoff = os.path.join(self.harness, "memoria", "handoffs", "HANDOFF-fuga.md")
        with open(handoff, "w", encoding="utf-8") as fh:
            fh.write(f"# Pendiente: rotar {GITHUB}\n")
        inf = reflexionar.reflexionar(harness_dir=self.harness, ledger_path=self.ledger_path, aplicar=True)
        self.assertTrue(inf.propuestas)
        for p in inf.propuestas:
            self.assertNotIn(GITHUB, p.contenido)
        self.assertTrue(os.path.isfile(os.path.join(self.harness, "memoria", "EXPERIENCE.md")))
        for dirpath, _, filenames in os.walk(os.path.join(self.harness, "memoria")):
            for fn in filenames:
                if fn == "HANDOFF-fuga.md":
                    continue
                with open(os.path.join(dirpath, fn), encoding="utf-8") as fh:
                    self.assertNotIn(GITHUB, fh.read(), fn)

    def test_una_propuesta_con_un_secreto_no_se_escribe_ni_se_promueve(self):
        prop = reflexionar.Propuesta(id="p1", tipo="nota_memoria", titulo="t", ruta_rel="memoria/nota.md",
                                     modo_edicion="crear", contenido=f"clave: {GOOGLE}\n", razon="r", evidencia="e",
                                     harness_fp="x")
        with self.assertRaises(reflexionar.SecretoEnPropuesta):
            reflexionar.aplicar_parche_en_dir(self.harness, prop)
        self.assertFalse(os.path.exists(os.path.join(self.harness, "memoria", "nota.md")))
        for modo in ("parallel", "sequential"):
            [probe] = reflexionar.probar_propuestas(self.harness, [prop], modo=modo)
            self.assertFalse(probe.promovible)
            self.assertIn("secreto", probe.razon)
            self.assertNotIn(GOOGLE, probe.razon)

    def test_experience_md_sale_tachado(self):
        ruta = os.path.join(self.tmp, "EXPERIENCE.md")
        reflexionar._escribir_experience(ruta, f"- algo con {AWS}\n")
        with open(ruta, encoding="utf-8") as fh:
            self.assertNotIn(AWS, fh.read())

    def test_validar_avisa_y_con_strict_falla(self):
        self.assertFalse([p for p in validar.validar_arbol(self.harness).problemas if p.codigo == "secreto_en_archivo"])
        nota = os.path.join(self.harness, "memoria", "nota-con-clave.md")
        with open(nota, "w", encoding="utf-8") as fh:
            fh.write(f"---\nname: x\n---\nmi clave {OPENAI}\n")
        res = validar.validar_arbol(self.harness)
        [p] = [p for p in res.problemas if p.codigo == "secreto_en_archivo"]
        self.assertEqual((p.nivel, p.ruta), ("aviso", nota))
        self.assertIn("clave de OpenAI (línea 4)", p.mensaje)
        self.assertNotIn(OPENAI, p.mensaje)
        agentes = [sys.executable, "-I", os.path.join(apoyo.KIT, "bin", "agentes"), "validar", self.harness]
        r = subprocess.run(agentes + ["--strict"], capture_output=True, text=True, timeout=60)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("secreto_en_archivo", r.stdout)
        self.assertNotIn(OPENAI, r.stdout + r.stderr)


if __name__ == "__main__":
    unittest.main()
