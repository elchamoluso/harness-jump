"""Tests for `reflexionar.py`: signals, omitted-is-inherited, isolated/sequential probing, the measured-improvement
rule, and EXPERIENCE.md with its lessons (or NO_ENTRY) and index."""

import contextlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

import apoyo  # noqa: F401
from agentes import cli, evaluar, ledger, memoria, reflexionar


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

    def test_una_suite_que_no_existe_o_no_es_json_sale_con_2_sin_traza(self):
        # P3-15 (revisión 4): «agentes eval» ya lo hacía; «agentes reflexionar» enseñaba la traza de Python.
        for _ in range(2):
            ledger.registrar("sync", "error", detail="fallo de prueba")
        mala = os.path.join(self.tmp, "mala.json")
        with open(mala, "w", encoding="utf-8") as fh:
            fh.write("no es json")
        for suite in (os.path.join(self.tmp, "no-existe.json"), mala):
            with self.subTest(suite=os.path.basename(suite)):
                err = io.StringIO()
                with contextlib.redirect_stderr(err), contextlib.redirect_stdout(io.StringIO()):
                    codigo = cli.main(["reflexionar", "--harness", self.harness, "--ledger", self.ledger_path,
                                       "--eval-suite", suite])
                self.assertEqual(codigo, 2)
                self.assertTrue(err.getvalue().startswith("agentes reflexionar: "), err.getvalue())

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
        # A memory note does not change what the starter suite measures: nothing is adoptable.
        self.assertTrue(inf.propuestas)
        self.assertEqual(inf.promovidas, [])
        self.assertEqual({pr.veredicto for pr in inf.probes}, {reflexionar.SIN_EFECTO})
        self.assertIsNone(inf.leccion)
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
        self.assertEqual(by_id["p-bad-sub"].veredicto, reflexionar.DESCARTADA)
        # In sequential mode, reverting p-bad-sub ensured p-good passed validar_arbol cleanly; it is valid, but it
        # changes no measure, so it is not adoptable.
        self.assertTrue(by_id["p-good"].validar_ok)
        self.assertEqual(by_id["p-good"].veredicto, reflexionar.SIN_EFECTO)
        self.assertFalse(by_id["p-good"].promovible)

    def test_aplicar_writes_promoted_and_experience_md_and_cli_json(self):
        ledger.registrar("firewall", "force_ask", agent="agy", target="run_command", detail="git push")
        inf = reflexionar.reflexionar(
            harness_dir=self.harness,
            ledger_path=self.ledger_path,
            eval_suite=os.path.join(self.harness, "evals", "starter.json"),
            aplicar=True,
        )
        self.assertEqual(inf.aplicadas, [])          # nothing improved a measure
        exp = os.path.join(self.harness, "memoria", "EXPERIENCE.md")
        self.assertTrue(os.path.isfile(exp))
        with open(exp, encoding="utf-8") as fh:
            txt = fh.read()
        self.assertIn(reflexionar.EXPERIENCE_TITULO, txt)
        self.assertIn("## Índice de lecciones", txt)
        self.assertIn("NO_ENTRY: ninguna propuesta mejoró la medida de la suite", txt)
        self.assertNotIn("contrastad", txt.lower())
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
        # The broken skill that was already there does not discard the proposal; with no suite, it is not measured.
        self.assertTrue(inf.probes)
        self.assertTrue(all(pr.validar_ok and pr.veredicto == reflexionar.SIN_MEDIR for pr in inf.probes))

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
        self.assertEqual(r.returncode, 1, r.stderr + r.stdout)   # proposals, and none improved a measure
        data = json.loads(r.stdout)
        self.assertEqual(data["modo"], "isolated")
        self.assertEqual(data["aplicadas"], [])
        self.assertEqual(data["leccion"], reflexionar.NO_ENTRY)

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



class MedidaHonesta(unittest.TestCase):
    """Hueco 5: solo se adopta lo que la suite mide como mejora, y EXPERIENCE.md lo cuenta tal cual."""

    def setUp(self):
        self.tmp = os.path.realpath(tempfile.mkdtemp(prefix="medida-honesta-"))
        self.env_antes = dict(os.environ)
        os.environ["AGENTES_LEDGER_PATH"] = os.path.join(self.tmp, "ledger.jsonl")
        os.environ.pop("AGENTES_RULES_JSON", None)
        self.harness = os.path.join(self.tmp, "brain")
        shutil.copytree(os.path.join(apoyo.KIT, "templates", "brain"), self.harness)
        with open(os.path.join(self.harness, "rules.example.json"), encoding="utf-8") as fh:
            self.reglas = json.load(fh)
        # Sin la regla del correo, «fw-gmail-send-deny» falla: la suite da 5/6.
        sin_correo = dict(self.reglas, rules=[r for r in self.reglas["rules"] if "Emails" not in r["reason"]])
        self.escribir("rules.json", json.dumps(sin_correo))
        self.suite = os.path.join(self.harness, "evals", "starter.json")

    def tearDown(self):
        os.environ.clear()
        os.environ.update(self.env_antes)
        shutil.rmtree(self.tmp, ignore_errors=True)

    def escribir(self, rel, texto):
        with open(os.path.join(self.harness, rel), "w", encoding="utf-8") as fh:
            fh.write(texto)

    def prop(self, pid, ruta, contenido):
        return reflexionar.Propuesta(id=pid, tipo="ajuste", titulo=pid, ruta_rel=ruta, modo_edicion="crear",
                                     contenido=contenido, razon="faltaba la regla del correo", evidencia="e",
                                     harness_fp="x", fuente="ledger", codigo="firewall:allow")

    def arreglo(self):
        return self.prop("arreglo", "rules.json", json.dumps(self.reglas))

    def nota(self):
        return self.prop("nota", "memoria/leccion-x.md", "---\nname: leccion-x\ndescription: \"Una nota.\"\n---\nB\n")

    def peor(self):
        # Sin la del correo ni la de git push (una lista vacía no vale: se usarían las reglas por defecto).
        quedan = [r for r in self.reglas["rules"] if "Emails" not in r["reason"] and "git push" not in r["reason"]]
        return self.prop("peor", "rules.json", json.dumps(dict(self.reglas, rules=quedan)))

    def test_solo_se_adopta_lo_que_mejora_la_medida(self):
        for modo in ("isolated", "sequential"):
            with self.subTest(modo=modo):
                probes = reflexionar.probar_propuestas(self.harness, [self.nota(), self.arreglo(), self.peor()],
                                                       eval_suite=self.suite, modo=modo)
                v = {pr.propuesta_id: (pr.veredicto, pr.promovible) for pr in probes}
                self.assertEqual(v, {"nota": (reflexionar.SIN_EFECTO, False), "arreglo": (reflexionar.MEJORA, True),
                                     "peor": (reflexionar.EMPEORA, False)})
                [arreglo] = [pr for pr in probes if pr.propuesta_id == "arreglo"]
                self.assertEqual((arreglo.score_antes, arreglo.score_despues, arreglo.delta), (0.8333, 1.0, 0.1667))

    def test_mide_las_reglas_del_sandbox_aunque_haya_unas_globales(self):
        globales = os.path.join(self.tmp, "reglas-globales.json")
        with open(globales, "w", encoding="utf-8") as fh:
            json.dump(self.reglas, fh)
        os.environ["AGENTES_RULES_JSON"] = globales          # como en la demo: completas, fuera del harness
        [pr] = reflexionar.probar_propuestas(self.harness, [self.arreglo()], eval_suite=self.suite)
        self.assertEqual((pr.veredicto, pr.score_antes), (reflexionar.MEJORA, 0.8333))
        self.assertEqual(os.environ["AGENTES_RULES_JSON"], globales)

    def test_sin_suite_nada_se_mide_ni_se_adopta(self):
        [pr] = reflexionar.probar_propuestas(self.harness, [self.arreglo()])
        self.assertEqual((pr.veredicto, pr.promovible), (reflexionar.SIN_MEDIR, False))

    def test_parallel_es_el_nombre_antiguo_de_isolated(self):
        with mock.patch.object(reflexionar, "proponer", return_value=[]):
            inf = reflexionar.reflexionar(harness_dir=self.harness, modo="parallel", registrar_ledger=False)
        self.assertEqual(inf.modo, "isolated")
        with self.assertRaises(ValueError):
            reflexionar.probar_propuestas(self.harness, [self.nota()], modo="aggregate")

    def test_experience_md_lleva_la_leccion_y_su_indice(self):
        exp = os.path.join(self.harness, "memoria", "EXPERIENCE.md")
        with mock.patch.object(reflexionar, "proponer", return_value=[self.arreglo()]):
            inf = reflexionar.reflexionar(harness_dir=self.harness, eval_suite=self.suite, aplicar=True,
                                          registrar_ledger=False)
        self.assertEqual(inf.aplicadas, ["rules.json"])
        self.assertEqual(inf.leccion["ruta"], "rules.json")
        with open(exp, encoding="utf-8") as fh:
            txt = fh.read()
        indice = txt.split(reflexionar.INDICE_INICIO, 1)[1].split(reflexionar.INDICE_FIN, 1)[0]
        self.assertIn("cue: vuelve a aparecer la señal «firewall:allow» (ledger) → lesson: faltaba la regla del correo",
                      indice)
        self.assertIn("- evidence: starter.json: 0.833 → 1.000 (+0.167) con 1 rollout", txt)
        self.assertIn("- confidence: media (1 rollout, +0.167)", txt)
        self.assertNotIn("**Lección:** " + reflexionar.NO_ENTRY, txt)
        # Una segunda vuelta sin mejora: su entrada dice NO_ENTRY y el índice sigue con una sola lección.
        with mock.patch.object(reflexionar, "proponer", return_value=[self.nota()]):
            inf2 = reflexionar.reflexionar(harness_dir=self.harness, eval_suite=self.suite, aplicar=True,
                                           registrar_ledger=False)
        self.assertEqual((inf2.aplicadas, inf2.leccion), ([], None))
        with open(exp, encoding="utf-8") as fh:
            txt = fh.read()
        indice = txt.split(reflexionar.INDICE_INICIO, 1)[1].split(reflexionar.INDICE_FIN, 1)[0]
        self.assertEqual(indice.count("· cue:"), 1)
        self.assertIn("NO_ENTRY: ninguna propuesta mejoró la medida de la suite", txt)
        self.assertEqual(txt.count("\n## 20"), 2)

    def test_un_experience_md_antiguo_se_pone_al_dia(self):
        exp = os.path.join(self.tmp, "EXPERIENCE.md")
        with open(exp, "w", encoding="utf-8") as fh:
            fh.write("# Experience Library\n\n> Lecciones contrastadas por `agentes reflexionar` (Propose -> Probe -> "
                     "Compose).\n\n## Reflexión 2026-12-01 10:00 UTC (harness_fp=abc · modo=parallel)\n- ✓ **x**\n")
        reflexionar._escribir_experience(exp, "## nueva\n")
        with open(exp, encoding="utf-8") as fh:
            txt = fh.read()
        self.assertTrue(txt.startswith(reflexionar.EXPERIENCE_TITULO))
        self.assertIn(reflexionar.INDICE_VACIO, txt)
        self.assertIn("## Reflexión 2026-12-01 10:00 UTC", txt)
        self.assertTrue(txt.rstrip().endswith("## nueva"))
        self.assertNotIn("Experience Library", txt)
        self.assertNotIn("contrastad", txt.lower())

    def test_la_cli_sale_con_0_si_no_hay_nada_que_probar(self):
        r = subprocess.run([sys.executable, "-I", f"{apoyo.KIT}/bin/agentes", "reflexionar", "--harness", self.harness,
                            "--ledger", os.path.join(self.tmp, "vacio.jsonl"), "--mode", "parallel", "--json"],
                           capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        data = json.loads(r.stdout)
        self.assertEqual((data["propuestas"], data["modo"], data["leccion"]), ([], "isolated", reflexionar.NO_ENTRY))


class Composicion(unittest.TestCase):
    """P1-5 (revisión 4): en «isolated», dos propuestas que ganan por separado se aplicaban juntas sin medir la
    mezcla, y el índice de la memoria se arreglaba fuera del sandbox. Lo que se adopta tiene que dar, en el harness de
    verdad, la medida que se tomó."""

    NO_AMBAS = '! { test -f "$HARNESS_DIR/memoria/leccion-a.md" && test -f "$HARNESS_DIR/memoria/leccion-b.md"; }'
    INDICE_LIMPIO = '! grep -q "Sin clasificar" "$HARNESS_DIR/memoria/MEMORY.md"'

    def setUp(self):
        self.tmp = os.path.realpath(tempfile.mkdtemp(prefix="composicion-"))
        self.env_antes = dict(os.environ)
        os.environ["AGENTES_LEDGER_PATH"] = os.path.join(self.tmp, "ledger.jsonl")
        os.environ.pop("AGENTES_RULES_JSON", None)
        self.harness = os.path.join(self.tmp, "brain")
        shutil.copytree(os.path.join(apoyo.KIT, "templates", "brain"), self.harness)

    def tearDown(self):
        os.environ.clear()
        os.environ.update(self.env_antes)
        shutil.rmtree(self.tmp, ignore_errors=True)

    def suite(self, *tareas):
        """Una suite de órdenes sobre el harness que se mide; cada tarea pasa si su orden sale con 0."""
        ruta = os.path.join(self.tmp, "suite.json")
        with open(ruta, "w", encoding="utf-8") as fh:
            json.dump({"name": "composicion", "tasks": [{"id": i, "type": "command", "cmd": ["sh", "-c", c]}
                                                        for i, c in tareas]}, fh)
        return ruta

    @staticmethod
    def existe(rel):
        return f'test -f "$HARNESS_DIR/{rel}"'

    def nota(self, letra):
        return reflexionar.Propuesta(
            id=letra, tipo="nota_memoria", titulo=letra, ruta_rel=f"memoria/leccion-{letra}.md", modo_edicion="crear",
            contenido=f"---\nname: leccion-{letra}\ndescription: \"La nota {letra}.\"\n---\nCuerpo.\n", razon=letra,
            evidencia="e", harness_fp="x", fuente="ledger", codigo=f"cod-{letra}")

    def archivo(self, rel):
        return reflexionar.Propuesta(id=rel, tipo="ajuste", titulo=rel, ruta_rel=rel, modo_edicion="crear",
                                     contenido="hecho\n", razon=rel, evidencia="e", harness_fp="x")

    def vuelta(self, propuestas, suite, modo):
        with mock.patch.object(reflexionar, "proponer", return_value=propuestas):
            return reflexionar.reflexionar(harness_dir=self.harness, eval_suite=suite, modo=modo, aplicar=True,
                                           registrar_ledger=False)

    def medida_real(self, suite):
        return evaluar.ejecutar_suite(suite, harness_dir=self.harness, registrar_ledger=False).score_medio

    def test_dos_ganadoras_que_juntas_empeoran_solo_se_adopta_la_mejor(self):
        suite = self.suite(("a", self.existe("memoria/leccion-a.md")), ("b", self.existe("memoria/leccion-b.md")),
                           ("no-ambas-1", self.NO_AMBAS), ("no-ambas-2", self.NO_AMBAS))
        inf = self.vuelta([self.nota("a"), self.nota("b")], suite, "isolated")
        self.assertEqual(inf.aplicadas, ["memoria/leccion-a.md"])
        self.assertEqual(self.medida_real(suite), 0.75)                 # la medida que se tomó, no la de la mezcla
        v = {pr.propuesta_id: (pr.veredicto, pr.promovible, pr.score_despues) for pr in inf.probes}
        self.assertEqual(v, {"a": (reflexionar.MEJORA, True, 0.75), "b": (reflexionar.MEJORA, False, 0.75)})
        self.assertFalse(inf.composicion.adoptada)
        self.assertEqual((inf.composicion.propuestas, inf.composicion.score_despues), (["a", "b"], 0.5))
        self.assertEqual(inf.leccion["ruta"], "memoria/leccion-a.md")
        self.assertIn("- Juntas (a, b): no mejoran a la mejor sola (0.500 frente a 0.750)", inf.experience_md)
        [b] = [pr for pr in inf.probes if pr.propuesta_id == "b"]
        self.assertIn("no se adopta: juntas no mejoran a la mejor sola (0.500 frente a 0.750), así que se queda solo "
                      "«a»", b.razon)
        self.assertEqual(inf.a_json()["composicion"]["adoptada"], False)

    def test_dos_ganadoras_que_juntas_mejoran_se_adoptan_juntas(self):
        suite = self.suite(("a", self.existe("memoria/leccion-a.md")), ("b", self.existe("memoria/leccion-b.md")))
        inf = self.vuelta([self.nota("a"), self.nota("b")], suite, "isolated")
        self.assertEqual(inf.aplicadas, ["memoria/leccion-a.md", "memoria/leccion-b.md"])
        self.assertEqual(self.medida_real(suite), 1.0)
        self.assertTrue(inf.composicion.adoptada)
        self.assertEqual((inf.composicion.score_mejor_sola, inf.composicion.score_despues), (0.5, 1.0))

    def test_en_sequential_la_mezcla_ya_se_mide(self):
        suite = self.suite(("a", self.existe("memoria/leccion-a.md")), ("b", self.existe("memoria/leccion-b.md")),
                           ("no-ambas-1", self.NO_AMBAS), ("no-ambas-2", self.NO_AMBAS))
        inf = self.vuelta([self.nota("a"), self.nota("b")], suite, "sequential")
        self.assertEqual(inf.aplicadas, ["memoria/leccion-a.md"])
        self.assertEqual(self.medida_real(suite), 0.75)
        self.assertIsNone(inf.composicion)

    def test_el_indice_de_la_memoria_se_mide_con_la_nota(self):
        """Adoptar una nota pone al día MEMORY.md: eso también tiene que pasar por el sandbox y por la suite."""
        suite = self.suite(("a", self.existe("memoria/leccion-a.md")), ("indice-limpio", self.INDICE_LIMPIO))
        for modo in ("isolated", "sequential"):
            with self.subTest(modo=modo):
                shutil.rmtree(self.harness)
                shutil.copytree(os.path.join(apoyo.KIT, "templates", "brain"), self.harness)
                inf = self.vuelta([self.nota("a")], suite, modo)
                self.assertEqual(inf.aplicadas, [])
                self.assertEqual(self.medida_real(suite), 0.5)
                [pr] = inf.probes
                self.assertEqual(pr.archivos_tocados, ["memoria/MEMORY.md", "memoria/leccion-a.md"])
                self.assertEqual((pr.veredicto, pr.score_antes, pr.score_despues), (reflexionar.SIN_EFECTO, 0.5, 0.5))

    def test_el_indice_de_una_maquina_tambien_es_indice(self):
        """Adoptar una nota pone al día todos los índices, también el MEMORY-<id>.md de cada máquina (le quita sus
        líneas rotas): eso no es tocar más de lo que se propone."""
        suite = self.suite(("a", self.existe("memoria/leccion-a.md")))
        for modo in ("isolated", "sequential"):
            with self.subTest(modo=modo):
                shutil.rmtree(self.harness)
                shutil.copytree(os.path.join(apoyo.KIT, "templates", "brain"), self.harness)
                with open(os.path.join(self.harness, "memoria", "MEMORY-pruebas.md"), "w", encoding="utf-8") as fh:
                    fh.write("# Solo en «pruebas»\n- [Se fue](se-fue.md) — ya no está\n")
                inf = self.vuelta([self.nota("a")], suite, modo)
                [pr] = inf.probes
                self.assertEqual(pr.archivos_tocados,
                                 ["memoria/MEMORY-pruebas.md", "memoria/MEMORY.md", "memoria/leccion-a.md"])
                self.assertEqual(inf.aplicadas, ["memoria/leccion-a.md"])        # sin tocar de más: se adopta
                with open(os.path.join(self.harness, "memoria", "MEMORY-pruebas.md"), encoding="utf-8") as fh:
                    self.assertNotIn("se-fue.md", fh.read())

    def test_sequential_permite_y_deshace_el_indice_de_maquina_que_crea(self):
        """Una nota sin índice que dice «maquina: otra» hace que adoptar cualquier nota cree MEMORY-otra.md. En
        «sequential» eso no es tocar de más, y si la propuesta empeora se deshace también: la siguiente se mide sin él."""
        with open(os.path.join(self.harness, "memoria", "de-otra.md"), "w", encoding="utf-8") as fh:
            fh.write("---\nname: de-otra\ndescription: \"solo en otra\"\nmaquina: otra\n---\n")
        suite = self.suite(("b", self.existe("memoria/leccion-b.md")),
                           ("sin-a", '! test -f "$HARNESS_DIR/memoria/leccion-a.md"'))
        inf = self.vuelta([self.nota("a"), self.nota("b")], suite, "sequential")
        self.assertEqual({pr.propuesta_id: pr.veredicto for pr in inf.probes},
                         {"a": reflexionar.EMPEORA, "b": reflexionar.MEJORA})
        [tocados_b] = [pr.archivos_tocados for pr in inf.probes if pr.propuesta_id == "b"]
        self.assertIn("memoria/MEMORY-otra.md", tocados_b)     # deshecha la a, el índice de otra se vuelve a crear
        self.assertEqual(inf.aplicadas, ["memoria/leccion-b.md"])

    def test_sequential_deshace_tambien_el_indice(self):
        """Una nota que empeora se deshace con su línea del índice: la siguiente se mide sobre la base limpia."""
        suite = self.suite(("b", self.existe("b.txt")), ("indice-limpio", self.INDICE_LIMPIO))
        inf = self.vuelta([self.nota("a"), self.archivo("b.txt")], suite, "sequential")
        self.assertEqual(inf.aplicadas, ["b.txt"])
        self.assertEqual(self.medida_real(suite), 1.0)
        v = {pr.propuesta_id: (pr.veredicto, pr.score_despues) for pr in inf.probes}
        self.assertEqual(v, {"a": (reflexionar.EMPEORA, 0.0), "b.txt": (reflexionar.MEJORA, 1.0)})
