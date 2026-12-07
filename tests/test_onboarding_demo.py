"""Tests for `agentes init` onboarding wizard and `agentes demo` offline workflow."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

import apoyo  # noqa: F401
from agentes import demo, onboarding


class OnboardingAndDemo(unittest.TestCase):
    def setUp(self):
        self.tmp = os.path.realpath(tempfile.mkdtemp(prefix="onboard-test-"))
        self.env_antes = dict(os.environ)

    def tearDown(self):
        os.environ.clear()
        os.environ.update(self.env_antes)
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_init_creates_machine_conf_and_brain_template(self):
        home = os.path.join(self.tmp, "home")
        drive = os.path.join(self.tmp, "GoogleDrive")
        os.makedirs(os.path.join(drive, "SharedDrives"), exist_ok=True)
        os.environ["HOME"] = home
        os.environ["AGENTES_MAQUINA_CONF"] = os.path.join(home, ".config", "agentes", "maquina.conf")

        res = onboarding.init_maquina(
            drive=drive,
            maquina_id="test-box",
            mantenedora=True,
            brain_template=True,
        )
        self.assertTrue(res["wrote_conf"])
        self.assertTrue(os.path.isfile(res["conf_path"]))
        with open(res["conf_path"], encoding="utf-8") as fh:
            conf_txt = fh.read()
        self.assertIn("maquina|test-box", conf_txt)
        self.assertIn(f"drive|{drive}", conf_txt)

        cerebro = os.path.join(drive, "SharedDrives", "Cerebro")
        self.assertTrue(os.path.isfile(os.path.join(cerebro, "AGENTS.md")))
        self.assertTrue(os.path.isfile(os.path.join(cerebro, "rules.json")))
        self.assertTrue(os.path.isfile(os.path.join(cerebro, "proyectos.json")))
        self.assertTrue(os.path.isfile(os.path.join(cerebro, "sub_agents", "reviewer", "AGENT.md")))
        self.assertTrue(os.path.isfile(os.path.join(cerebro, "evals", "starter.json")))
        with open(os.path.join(cerebro, "rules.json"), encoding="utf-8") as fh:
            self.assertEqual(json.load(fh)["version"], 1)

    def test_demo_runs_offline_and_restores_environ(self):
        os.environ["SENTINEL_VAR"] = "keep-me"
        rc, report = demo.run_demo()
        self.assertEqual(rc, 0, report)
        self.assertIn("Result: PASS (10/10 checks passed)", report)
        self.assertEqual(os.environ.get("SENTINEL_VAR"), "keep-me")

    def test_cli_demo_command(self):
        r = subprocess.run(
            [sys.executable, "-I", f"{apoyo.KIT}/bin/agentes", "demo"],
            capture_output=True,
            text=True,
            timeout=30,
        )
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        self.assertIn("PASS (10/10 checks passed)", r.stdout)
