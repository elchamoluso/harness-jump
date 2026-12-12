"""Tests for `evaluar.py`: decoupled judge, None on technical errors, multi-rollout, compare, and CLI."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

import apoyo  # noqa: F401
from agentes import evaluar, ledger


class EvaluarTest(unittest.TestCase):
    def setUp(self):
        self.tmp = os.path.realpath(tempfile.mkdtemp(prefix="eval-test-"))
        self.env_antes = dict(os.environ)
        os.environ["AGENTES_LEDGER_PATH"] = os.path.join(self.tmp, "ledger.jsonl")

    def tearDown(self):
        os.environ.clear()
        os.environ.update(self.env_antes)
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _w(self, rel, content):
        p = os.path.join(self.tmp, rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w", encoding="utf-8") as fh:
            fh.write(content)
        return p

    def test_starter_suite_passes_on_brain_template(self):
        brain = os.path.join(apoyo.KIT, "templates", "brain")
        suite = os.path.join(brain, "evals", "starter.json")
        inf = evaluar.ejecutar_suite(suite, harness_dir=brain)
        self.assertEqual(inf.evaluadas, 6)
        self.assertEqual(inf.aprobadas, 6)
        self.assertEqual(inf.fallidas, 0)
        self.assertEqual(inf.errores_tecnicos, 0)
        self.assertEqual(inf.score_medio, 1.0)
        self.assertEqual(len(ledger.leer(kind="eval")), 1)

    def test_technical_failures_return_none_never_zero_and_are_excluded_from_mean(self):
        # Broken judge script returns invalid JSON; missing command raises OSError; passing task scores 1.0
        bad_judge = self._w("bad_judge.py", "print('not-json')\n")
        good_judge = self._w("good_judge.py", "import json; print(json.dumps({'score': 0.8, 'reason': 'ok'}))\n")
        suite = self._w(
            "suite.json",
            json.dumps(
                {
                    "name": "tech-err-suite",
                    "tasks": [
                        {"id": "missing-bin", "type": "command", "cmd": ["no-such-binary-xyz-999"]},
                        {
                            "id": "broken-judge",
                            "type": "command",
                            "cmd": [sys.executable, "-c", "print('hi')"],
                            "judge_cmd": [sys.executable, bad_judge],
                        },
                        {
                            "id": "valid-judge",
                            "type": "command",
                            "cmd": [sys.executable, "-c", "print('hello')"],
                            "judge_cmd": [sys.executable, good_judge],
                        },
                        {
                            "id": "fw-mismatch",
                            "type": "firewall",
                            "tool": "run_command",
                            "args": {"CommandLine": "ls"},
                            "expect": "deny",
                        },
                    ],
                }
            ),
        )
        inf = evaluar.ejecutar_suite(suite, harness_dir=self.tmp, registrar_ledger=False)
        by_id = {t.id: t for t in inf.tareas}
        self.assertIsNone(by_id["missing-bin"].mean_score)
        self.assertEqual(by_id["missing-bin"].status, "error")
        self.assertIsNone(by_id["broken-judge"].mean_score)
        self.assertEqual(by_id["broken-judge"].status, "error")
        self.assertEqual(by_id["valid-judge"].mean_score, 0.8)
        self.assertEqual(by_id["valid-judge"].status, "pass")
        self.assertEqual(by_id["fw-mismatch"].mean_score, 0.0)
        self.assertEqual(by_id["fw-mismatch"].status, "fail")
        # Mean only averages non-None tasks: (0.8 + 0.0) / 2 = 0.4
        self.assertEqual(inf.errores_tecnicos, 2)
        self.assertEqual(inf.fallidas, 1)
        self.assertEqual(inf.aprobadas, 1)
        self.assertAlmostEqual(inf.score_medio, 0.4, places=4)

    def test_command_scrubs_host_secrets_and_detects_multi_rollout_discrepancy(self):
        os.environ["ANTHROPIC_API_KEY"] = "sk-ant-host-secret"
        os.environ["OPENAI_API_KEY"] = "sk-openai-host"
        counter = os.path.join(self.tmp, "count.txt")
        script = self._w(
            "flaky.py",
            f"import os, pathlib\n"
            f"assert 'ANTHROPIC_API_KEY' not in os.environ\n"
            f"assert os.environ.get('OPENAI_API_KEY') == 'sk-openai-host'\n"
            f"p = pathlib.Path({counter!r})\n"
            f"n = int(p.read_text()) + 1 if p.exists() else 1\n"
            f"p.write_text(str(n))\n"
            f"print('PASS' if n % 2 == 1 else 'FAIL')\n",
        )
        suite = self._w(
            "flaky.json",
            json.dumps(
                {
                    "name": "multi-rollout",
                    "tasks": [
                        {
                            "id": "flaky-task",
                            "type": "command",
                            "channel": "codex",
                            "cmd": [sys.executable, script],
                            "checks": {"exit_code": 0, "stdout_contains": ["PASS"]},
                        }
                    ],
                }
            ),
        )
        inf = evaluar.ejecutar_suite(suite, harness_dir=self.tmp, rollouts=3, registrar_ledger=False)
        self.assertEqual(inf.discrepancias, 1)
        t = inf.tareas[0]
        self.assertTrue(t.discrepancia)
        self.assertEqual([r.score for r in t.rollouts], [1.0, 0.5, 1.0])

    def test_c14_a_rollout_that_fails_counts_as_a_technical_error(self):
        """C14: one rollout down and another scoring 1.0 used to give pass with zero technical errors."""
        counter = os.path.join(self.tmp, "judge-count.txt")
        judge = self._w(
            "flaky_judge.py",
            f"import json, pathlib, sys\n"
            f"p = pathlib.Path({counter!r})\n"
            f"n = int(p.read_text()) + 1 if p.exists() else 1\n"
            f"p.write_text(str(n))\n"
            f"sys.exit(3) if n == 1 else print(json.dumps({{'score': 1.0}}))\n",
        )
        suite = self._w("partial.json", json.dumps({"name": "partial", "tasks": [
            {"id": "half-down", "type": "command", "cmd": [sys.executable, "-c", "print(1)"],
             "judge_cmd": [sys.executable, judge]}]}))
        inf = evaluar.ejecutar_suite(suite, harness_dir=self.tmp, rollouts=2, registrar_ledger=False)
        t = inf.tareas[0]
        self.assertEqual([r.score for r in t.rollouts], [None, 1.0])
        self.assertEqual((t.status, t.mean_score), ("pass", 1.0))     # the mean still skips the None
        self.assertEqual(inf.errores_tecnicos, 1)
        self.assertIn("1/2 rollouts con error técnico", evaluar.formatear_informe(inf))

    def test_c15_nonfinite_judge_scores_and_thresholds_are_technical_errors(self):
        """C15: json.loads accepts NaN and Infinity; NaN slipped through both range checks."""
        tareas = []
        for i, salida in enumerate(('{"score": NaN}', '{"score": Infinity}', '{"score": -Infinity}',
                                    '{"score": 0.9, "pass_threshold": NaN}',
                                    '{"score": 0.1, "pass_threshold": -Infinity}')):
            judge = self._w(f"judge_{i}.py", f"print({salida!r})\n")
            tareas.append({"id": f"j{i}", "type": "command", "cmd": [sys.executable, "-c", "print(1)"],
                           "judge_cmd": [sys.executable, judge]})
        tareas.append({"id": "spec-threshold", "type": "firewall", "tool": "run_command",
                       "args": {"CommandLine": "ls"}, "expect": "deny", "pass_threshold": float("-inf")})
        suite = self._w("nonfinite.json", json.dumps({"name": "nonfinite", "tasks": tareas}))
        inf = evaluar.ejecutar_suite(suite, harness_dir=self.tmp, registrar_ledger=False)
        for t in inf.tareas:
            self.assertEqual((t.status, t.mean_score), ("error", None), t.id)
        self.assertEqual((inf.errores_tecnicos, inf.score_medio), (len(tareas), None))

    def test_comparar_informes_and_cli_save_compare(self):
        base = {
            "score_medio": 0.5,
            "tareas": [
                {"id": "a", "mean_score": 0.0},
                {"id": "b", "mean_score": 1.0},
                {"id": "c", "mean_score": 1.0},
            ],
        }
        actual = {
            "score_medio": 0.5,
            "tareas": [
                {"id": "a", "mean_score": 1.0},
                {"id": "b", "mean_score": 0.0},
                {"id": "c", "mean_score": None},
            ],
        }
        comp = evaluar.comparar_informes(base, actual)
        self.assertEqual(comp["mejoradas"], ["a"])
        self.assertEqual(comp["regresiones"], ["b"])
        self.assertEqual(comp["nuevos_errores"], ["c"])

        brain = os.path.join(apoyo.KIT, "templates", "brain")
        suite = os.path.join(brain, "evals", "starter.json")
        out_json = os.path.join(self.tmp, "baseline.json")
        r = subprocess.run(
            [
                sys.executable,
                "-I",
                f"{apoyo.KIT}/bin/agentes",
                "eval",
                suite,
                "--harness",
                brain,
                "--save",
                out_json,
                "--json",
            ],
            capture_output=True,
            text=True,
            timeout=20,
        )
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        self.assertTrue(os.path.isfile(out_json))
        r2 = subprocess.run(
            [
                sys.executable,
                "-I",
                f"{apoyo.KIT}/bin/agentes",
                "eval",
                suite,
                "--harness",
                brain,
                "--compare",
                out_json,
                "--json",
            ],
            capture_output=True,
            text=True,
            timeout=20,
        )
        self.assertEqual(r2.returncode, 0, r2.stderr + r2.stdout)
        payload = json.loads(r2.stdout)
        self.assertEqual(payload["comparacion"]["delta_score_medio"], 0.0)

        # K4: calling `agentes eval --harness ...` without suite argument must work (no NameError on KIT)
        r_default = subprocess.run(
            [sys.executable, "-I", f"{apoyo.KIT}/bin/agentes", "eval", "--harness", brain, "--json"],
            capture_output=True,
            text=True,
            timeout=20,
        )
        self.assertEqual(r_default.returncode, 0, r_default.stderr + r_default.stdout)

    def test_k11_paths_with_spaces_and_m1_malformed_spec_as_tech_error(self):
        spaced_dir = os.path.join(self.tmp, "My Drive", "Workspace One")
        self._w(os.path.join("My Drive", "Workspace One", "check.py"), "print('SPACED_OK')\n")
        suite = self._w(
            "spaced.json",
            json.dumps(
                {
                    "name": "spaced-and-malformed",
                    "tasks": [
                        {
                            "id": "spaced-cmd",
                            "type": "command",
                            "cmd": f"{sys.executable} {{harness_dir}}/check.py",
                            "checks": {"exit_code": 0, "stdout_contains": ["SPACED_OK"]},
                        },
                        {
                            "id": "malformed-timeout",
                            "type": "command",
                            "cmd": [sys.executable, "-c", "print(1)"],
                            "timeout": "not-a-number",
                        },
                        {
                            "id": "malformed-threshold",
                            "type": "firewall",
                            "tool": "run_command",
                            "args": {"CommandLine": "ls"},
                            "expect": "allow",
                            "pass_threshold": "bad-float",
                        },
                    ],
                }
            ),
        )
        inf = evaluar.ejecutar_suite(suite, harness_dir=spaced_dir, registrar_ledger=False)
        by_id = {t.id: t for t in inf.tareas}
        self.assertEqual(by_id["spaced-cmd"].status, "pass")
        self.assertEqual(by_id["malformed-timeout"].status, "error")
        self.assertIsNone(by_id["malformed-timeout"].mean_score)
        self.assertEqual(by_id["malformed-threshold"].status, "error")
        self.assertIsNone(by_id["malformed-threshold"].mean_score)
