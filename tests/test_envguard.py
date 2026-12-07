"""Tests for subprocess environment scrubbing (`envguard.py` and `agentes env-exec`)."""

import json
import os
import subprocess
import sys
import unittest

import apoyo  # noqa: F401
from agentes import envguard


class EnvGuard(unittest.TestCase):
    def test_scrub_env_strips_secrets_and_preserves_safe_vars(self):
        base = {
            "PATH": "/usr/bin:/bin",
            "HOME": "/tmp/home",
            "OPENAI_API_KEY": "sk-test-1",
            "ANTHROPIC_API_KEY": "sk-ant-2",
            "CUSTOM_SERVICE_API_KEY": "secret-3",
            "MY_PRIVATE_KEY": "pem-4",
            "SERVICE_TOKEN": "tok-5",
            "BILLING_API_TOKEN": "tok-6",
            "DB_PASSWORD": "pw-7",
            "ADMIN_PASSWD": "pw-8",
            "NORMAL_VAR": "ok",
        }
        cleaned = envguard.scrub_env(base)
        self.assertEqual(cleaned["PATH"], "/usr/bin:/bin")
        self.assertEqual(cleaned["NORMAL_VAR"], "ok")
        for key in (
            "OPENAI_API_KEY", "ANTHROPIC_API_KEY", "CUSTOM_SERVICE_API_KEY", "MY_PRIVATE_KEY",
            "SERVICE_TOKEN", "BILLING_API_TOKEN", "DB_PASSWORD", "ADMIN_PASSWD",
        ):
            self.assertNotIn(key, cleaned)
        # Input mapping must not be mutated
        self.assertIn("OPENAI_API_KEY", base)

    def test_scrub_env_respects_channel_and_keep(self):
        base = {
            "PATH": "/usr/bin",
            "OPENAI_API_KEY": "oa",
            "ANTHROPIC_API_KEY": "ak",
            "GITHUB_TOKEN": "gh",
        }
        codex_env = envguard.scrub_env(base, channel="codex", keep=("GITHUB_TOKEN",))
        self.assertIn("OPENAI_API_KEY", codex_env)
        self.assertIn("GITHUB_TOKEN", codex_env)
        self.assertNotIn("ANTHROPIC_API_KEY", codex_env)

    def test_cli_env_exec_scrubs_subprocess(self):
        env = dict(os.environ, OPENAI_API_KEY="sk-drop", ANTHROPIC_API_KEY="ak-keep", CUSTOM_SECRET="drop")
        r = subprocess.run(
            [
                sys.executable,
                "-I",
                f"{apoyo.KIT}/bin/agentes",
                "env-exec",
                "--channel",
                "claude",
                "--",
                sys.executable,
                "-c",
                "import os, json; print(json.dumps({k: k in os.environ for k in ('OPENAI_API_KEY','ANTHROPIC_API_KEY','CUSTOM_SECRET')}))",
            ],
            env=env,
            capture_output=True,
            text=True,
            timeout=20,
        )
        self.assertEqual(r.returncode, 0, r.stderr)
        seen = json.loads(r.stdout)
        self.assertEqual(seen, {"OPENAI_API_KEY": False, "ANTHROPIC_API_KEY": True, "CUSTOM_SECRET": False})
