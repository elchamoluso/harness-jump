"""Tests for `reflexionar.py`: signals, omitted-is-inherited, parallel/sequential probing, and EXPERIENCE.md."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

import apoyo  # noqa: F401
from agentes import ledger, memoria, reflexionar


class ReflexionarTest(unittest.TestCase):
    def setUp(self):
        self.tmp = os.path.realpath(tempfile.mkdtemp(prefix="reflex-test-"))
        self.env_antes = dict(os.environ)
        self.harness = os.path.join(self.tmp, "brain")
        shutil.copytree(os.path.join(apoyo.KIT, "templates", "brain"), self.harness)
        self.ledger_path = os.path.join(self.tmp, "ledger.jsonl")
        os.environ["AGENTES_LEDGER_PATH"] = self.ledger_path

    def tearDown(self):
        os.environ.clear()
        os.environ.update(self.env_antes)
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_collects_signals_and_respects_read_only_by_default(self):
        ledger.registrar("firewall", "deny", agent="agy", target="run_command", detail="cat ~/secrets/key")
        handoff_file = os.path.join(self.harness, "memoria", "handoffs", "HANDOFF-demo.md")
        with open(handoff_file, "w", encoding="utf-8") as fh:
            fh.write("# Handoff pendiente de prueba\n\nFalta revisar hooks.\n")
        eval_rep = {
            "suite": "test",
            "tareas": [{"id": "hook-check", "status": "fail", "mean_score": 0.5, "discrepancia": False}],
        }

        inf = reflexionar.reflexionar(
            harness_dir=self.harness,
            ledger_path=self.ledger_path,
            eval_report=eval_rep,
            eval_suite=os.path.join(self.harness, "evals", "starter.json"),
            modo="parallel",
        )
        fuentes = {s.fuente for s in inf.senales}
        self.assertEqual(fuentes, {"ledger", "eval", "handoff"})
        self.assertEqual(len(inf.promovidas), len(inf.propuestas))
        # Read-only default must NOT mutate harness_dir
        self.assertEqual(inf.aplicadas, [])
        self.assertFalse(os.path.exists(os.path.join(self.harness, "memoria", "EXPERIENCE.md")))
        self.assertFalse(any(fn.startswith("leccion-") for fn in os.listdir(os.path.join(self.harness, "memoria"))))

    def test_omitted_is_inherited_and_sequential_reverts_bad_proposals(self):
        bad_escape = reflexionar.Propuesta(
            id="p-escape",
            tipo="nota_memoria",
            titulo="Escape",
            ruta_rel="../outside.md",
            modo_edicion="crear",
            contenido="x",
            razon="test",
            evidencia="test",
            harness_fp="000",
        )
        with self.assertRaises(ValueError):
            reflexionar.aplicar_parche_en_dir(self.harness, bad_escape)

        good = reflexionar.Propuesta(
            id="p-good",
            tipo="nota_memoria",
            titulo="Good lesson",
            ruta_rel="memoria/leccion-good.md",
            modo_edicion="crear",
            contenido="---\nname: good\ndescription: \"Valid lesson.\"\n---\nBody\n",
            razon="good",
            evidencia="ev",
            harness_fp="111",
        )
        breaks_validator = reflexionar.Propuesta(
            id="p-bad-sub",
            tipo="ajuste_skill",
            titulo="Broken subagent",
            ruta_rel="sub_agents/broken/AGENT.md",
            modo_edicion="crear",
            contenido="Sin frontmatter ni nada",
            razon="broken",
            evidencia="ev",
            harness_fp="111",
        )
        probes = reflexionar.probar_propuestas(
            self.harness,
            [breaks_validator, good],
            eval_suite=os.path.join(self.harness, "evals", "starter.json"),
            modo="sequential",
        )
        by_id = {p.propuesta_id: p for p in probes}
        self.assertFalse(by_id["p-bad-sub"].promovible)
        self.assertTrue(by_id["p-good"].promovible)
        # In sequential mode, reverting p-bad-sub ensured p-good passed validar_arbol cleanly
        self.assertTrue(by_id["p-good"].validar_ok)

    def test_aplicar_writes_promoted_and_experience_md_and_cli_json(self):
        ledger.registrar("firewall", "force_ask", agent="agy", target="run_command", detail="git push")
        inf = reflexionar.reflexionar(
            harness_dir=self.harness,
            ledger_path=self.ledger_path,
            eval_suite=os.path.join(self.harness, "evals", "starter.json"),
            aplicar=True,
        )
        self.assertGreaterEqual(len(inf.aplicadas), 1)
        exp = os.path.join(self.harness, "memoria", "EXPERIENCE.md")
        self.assertTrue(os.path.isfile(exp))
        with open(exp, encoding="utf-8") as fh:
            txt = fh.read()
        self.assertIn("Experience Library", txt)
        self.assertIn("Promovidas:", txt)
        # K13: applied notes must be indexed in MEMORY.md and EXPERIENCE.md ignored by NO_SON_NOTAS
        rev = memoria.revisar(os.path.join(self.harness, "memoria"))
        self.assertEqual(rev.sin_indice, [])
        self.assertEqual(rev.sin_frontmatter, [])
        self.assertEqual(rev.problemas, 0)

    def test_k6_baseline_validation_error_does_not_block_valid_proposal(self):
        bad_skill = os.path.join(self.harness, ".gemini", "skills", "broken", "SKILL.md")
        os.makedirs(os.path.dirname(bad_skill), exist_ok=True)
        with open(bad_skill, "w", encoding="utf-8") as fh:
            fh.write("---\ndescription: \"Missing name for agy.\"\n---\nBody\n")
        ledger.registrar("firewall", "deny", agent="agy", target="run_command", detail="cat ~/secrets/k")
        inf = reflexionar.reflexionar(harness_dir=self.harness, ledger_path=self.ledger_path)
        self.assertGreaterEqual(len(inf.promovidas), 1)

        r = subprocess.run(
            [
                sys.executable,
                "-I",
                f"{apoyo.KIT}/bin/agentes",
                "reflexionar",
                "--harness",
                self.harness,
                "--ledger",
                self.ledger_path,
                "--json",
            ],
            capture_output=True,
            text=True,
            timeout=20,
        )
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        data = json.loads(r.stdout)
        self.assertEqual(data["modo"], "parallel")
        self.assertEqual(data["aplicadas"], [])

    def test_k5_cli_rejects_home_and_root_as_harness(self):
        for orden in ("eval", "reflexionar"):
            r = subprocess.run(
                [sys.executable, "-I", f"{apoyo.KIT}/bin/agentes", orden, "--harness", os.path.expanduser("~")],
                capture_output=True,
                text=True,
                timeout=15,
            )
            self.assertEqual(r.returncode, 2)
            self.assertIn("secrets", r.stderr)


class SandboxSymlinks(unittest.TestCase):
    """R4: la sandbox no copia lo que hay detrás de un symlink que sale del harness."""

    def test_copiar_sandbox_salta_los_symlinks_que_salen(self):
        tmp = os.path.realpath(tempfile.mkdtemp(prefix="sandbox-links-"))
        try:
            harness = os.path.join(tmp, "harness")
            secretos = os.path.join(tmp, "secretos")
            os.makedirs(os.path.join(harness, "docs"))
            os.makedirs(secretos)
            with open(os.path.join(secretos, "clave.txt"), "w", encoding="utf-8") as fh:
                fh.write("no-copiar\n")
            with open(os.path.join(harness, "docs", "guia.md"), "w", encoding="utf-8") as fh:
                fh.write("# guía\n")
            os.symlink(secretos, os.path.join(harness, "claves"))
            os.symlink(os.path.join(secretos, "clave.txt"), os.path.join(harness, "clave.txt"))
            os.symlink(os.path.join(harness, "docs", "guia.md"), os.path.join(harness, "guia.md"))

            dest = reflexionar._copiar_sandbox(harness)
            try:
                self.assertFalse(os.path.lexists(os.path.join(dest, "claves")))
                self.assertFalse(os.path.lexists(os.path.join(dest, "clave.txt")))
                self.assertTrue(os.path.isfile(os.path.join(dest, "guia.md")))        # dentro del harness: sí
                self.assertTrue(os.path.isfile(os.path.join(dest, "docs", "guia.md")))
            finally:
                shutil.rmtree(os.path.dirname(dest), ignore_errors=True)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


class PromocionPorEnlaces(unittest.TestCase):
    """C6 (revisión del 12-dic): la escritura sigue los enlaces, así que la contención se mira también resuelta."""

    def setUp(self):
        self.tmp = os.path.realpath(tempfile.mkdtemp(prefix="promocion-enlaces-"))
        self.harness = os.path.join(self.tmp, "harness")
        self.fuera = os.path.join(self.tmp, "fuera")
        os.makedirs(os.path.join(self.harness, "docs"))
        os.makedirs(self.fuera)
        with open(os.path.join(self.fuera, "ajeno.txt"), "w", encoding="utf-8") as fh:
            fh.write("de otro\n")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def propuesta(self, ruta_rel, modo="crear"):
        return reflexionar.Propuesta(id="p1", tipo="nota_memoria", titulo="t", ruta_rel=ruta_rel, modo_edicion=modo,
                                     contenido="nuevo\n", razon="r", evidencia="e", harness_fp="x")

    def test_no_escribe_fuera_por_un_enlace(self):
        os.symlink(os.path.join(self.fuera, "ajeno.txt"), os.path.join(self.harness, "nota.md"))
        os.symlink(self.fuera, os.path.join(self.harness, "enlace"))
        for rel, modo in (("nota.md", "crear"), ("nota.md", "anexar"), ("enlace/otra.md", "crear"),
                          ("enlace/ajeno.txt", "anexar")):
            with self.assertRaises(ValueError, msg=rel):
                reflexionar.aplicar_parche_en_dir(self.harness, self.propuesta(rel, modo))
        with open(os.path.join(self.fuera, "ajeno.txt"), encoding="utf-8") as fh:
            self.assertEqual(fh.read(), "de otro\n")
        self.assertFalse(os.path.exists(os.path.join(self.fuera, "otra.md")))

    def test_un_enlace_que_se_queda_dentro_si_se_escribe(self):
        os.symlink(os.path.join(self.harness, "docs", "guia.md"), os.path.join(self.harness, "guia.md"))
        destino = reflexionar.aplicar_parche_en_dir(self.harness, self.propuesta("guia.md"))
        with open(os.path.join(self.harness, "docs", "guia.md"), encoding="utf-8") as fh:
            self.assertEqual(fh.read(), "nuevo\n")
        self.assertEqual(destino, os.path.join(self.harness, "guia.md"))

