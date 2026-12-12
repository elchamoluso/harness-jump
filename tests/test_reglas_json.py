"""Tests for configurable `rules.json` loading in `reglas.py`, `codex.py`, and `cortafuegos.py`."""

import json
import os
import shutil
import tempfile
import unittest

from apoyo import Entorno, escribir
from agentes import codex, cortafuegos, reglas


class ReglasJson(Entorno):
    def setUp(self):
        super().setUp()
        self.tmp_rules = tempfile.mkdtemp(prefix="rules-json-")
        self.rules_file = os.path.join(self.tmp_rules, "rules.json")

    def tearDown(self):
        shutil.rmtree(self.tmp_rules, ignore_errors=True)
        super().tearDown()

    def test_extend_mode_adds_custom_rule_to_defaults(self):
        escribir(
            self.rules_file,
            json.dumps(
                {
                    "version": 1,
                    "extend": True,
                    "rules": [
                        {
                            "pattern": ["deploy-prod", "now"],
                            "decision": "forbidden",
                            "reason": "Production deploy is blocked in agent mode.",
                            "match": ["deploy-prod now"],
                            "not_match": ["deploy-prod status"],
                        }
                    ],
                }
            ),
        )
        os.environ["AGENTES_RULES_JSON"] = self.rules_file
        cargadas = reglas.cargar_reglas()
        # las de fábrica, la nueva y las de instalación, que van siempre
        self.assertEqual(len(cargadas), len(reglas.REGLAS_DEFECTO) + 1 + len(reglas.REGLAS_INSTALACION))
        self.assertEqual(cortafuegos.decidir("run_command", {"CommandLine": "deploy-prod now"})[0], "deny")
        self.assertEqual(cortafuegos.decidir("run_command", {"CommandLine": "git push"})[0], "force_ask")

    def test_replace_mode_and_codex_rules_rendering(self):
        escribir(
            self.u("Cerebro", "rules.json"),
            json.dumps(
                {
                    "version": 1,
                    "rules": [
                        {
                            "pattern": ["custom-tool", "send"],
                            "decision": "forbidden",
                            "reason": "Custom send blocked.",
                            "match": ["custom-tool send"],
                            "not_match": ["custom-tool list"],
                        }
                    ],
                }
            ),
        )
        os.environ.pop("AGENTES_RULES_JSON", None)
        cargadas = reglas.cargar_reglas(self.u("Cerebro"))
        # la suya sustituye las de fábrica, pero las de instalación siguen: son una barrera, no una opción
        self.assertEqual(len(cargadas), 1 + len(reglas.REGLAS_INSTALACION))
        txt = codex.texto_reglas(cargadas)
        self.assertIn('pattern = ["custom-tool", "send"]', txt)
        self.assertNotIn('pattern = ["git", "push"]', txt)
        self.assertIn('pattern = ["claude", "mcp", ["add", "add-json", "add-from-claude-desktop"]]', txt)

    def test_k12_drive_caida_o_ilegible_no_degrada_reglas_codex(self):
        from unittest import mock
        from agentes import maquina
        m = maquina.cargar()
        with mock.patch("os.stat", side_effect=OSError(107, "Transport endpoint is not connected")):
            self.assertIsNone(reglas.cargar_reglas_seguro(m.cerebro))
            self.assertIsNone(codex.planear_reglas(validar=False, cerebro=m.cerebro, maquina=m))

    def test_k14_replace_without_forbidden_uses_prompt_example(self):
        prompt_only = [
            (["git", "push"], "prompt", "Confirmar push.", ["git push origin main"], ["git pull"]),
        ]
        self.assertEqual(codex._comando_prueba_reglas(prompt_only), (["git", "push", "origin", "main"], "prompt"))
        self.assertIsNone(codex._comando_prueba_reglas([]))
        self.assertIsNone(codex._comprueba_reglas("dummy.rules", []))

    def test_r1_rules_json_ilegible_usa_la_ultima_copia(self):
        os.environ.pop("AGENTES_RULES_JSON", None)
        cerebro = self.u("Cerebro")
        regla = {"pattern": ["canal-cli", "send"], "decision": "forbidden", "reason": "Bloqueado"}
        escribir(os.path.join(cerebro, "rules.json"), json.dumps({"version": 1, "extend": True, "rules": [regla]}))
        self.assertIn(["canal-cli", "send"], [r[0] for r in reglas.cargar_reglas(cerebro)])
        with open(reglas.ruta_copia(), encoding="utf-8") as fh:
            self.assertIn("canal-cli", fh.read())
        escribir(os.path.join(cerebro, "rules.json"), "{ a medio escribir")     # ilegible: se queda la copia
        self.assertIn(["canal-cli", "send"], [r[0] for r in reglas.cargar_reglas(cerebro)])
        self.assertIn(["canal-cli", "send"], [r[0] for r in reglas.cargar_reglas(cerebro, drive_legible=False)])
        os.remove(os.path.join(cerebro, "rules.json"))                          # sin rules.json: las de fábrica
        self.assertNotIn(["canal-cli", "send"], [r[0] for r in reglas.cargar_reglas(cerebro)])

