"""Tests for `ledger.py`: collision-free IDs, filtering, malformed lines, summary, and callers."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

import apoyo  # noqa: F401
from agentes import cortafuegos, ledger, mantener
from agentes.maquina import cargar


class LedgerTest(unittest.TestCase):
    def setUp(self):
        self.tmp = os.path.realpath(tempfile.mkdtemp(prefix="ledger-test-"))
        self.env_antes = dict(os.environ)
        self.ledger_path = os.path.join(self.tmp, "ledger.jsonl")
        os.environ["AGENTES_LEDGER_PATH"] = self.ledger_path

    def tearDown(self):
        os.environ.clear()
        os.environ.update(self.env_antes)
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_unique_ids_and_filtering(self):
        ids = {ledger.nuevo_id() for _ in range(50)}
        self.assertEqual(len(ids), 50)

        ledger.registrar("firewall", "deny", agent="agy", target="run_command", detail="cat ~/secrets/a", duration_ms=5)
        ledger.registrar("sync", "ok", agent="system", detail="synced", duration_ms=120)
        ledger.registrar(
            "eval",
            "pass",
            agent="claude",
            target="task-1",
            duration_ms=300,
            tokens_in=100,
            tokens_out=50,
            cost_usd=0.012,
        )
        # Inject a malformed JSON line and blank line to verify tolerant reading
        with open(self.ledger_path, "a", encoding="utf-8") as fh:
            fh.write("\n{corrupt-json\n")

        todos = ledger.leer()
        self.assertEqual(len(todos), 3)
        self.assertEqual(len(ledger.leer(kind="firewall")), 1)
        self.assertEqual(len(ledger.leer(agent="claude")), 1)
        self.assertEqual(len(ledger.leer(last=2)), 2)

        res = ledger.resumen(todos)
        self.assertEqual(res["total"], 3)
        self.assertEqual(res["bloqueos"], 1)
        self.assertEqual(res["errores"], 0)
        self.assertEqual(res["duration_ms_total"], 425)
        self.assertEqual(res["tokens_in_total"], 100)
        self.assertEqual(res["tokens_out_total"], 50)
        self.assertAlmostEqual(res["cost_usd_total"], 0.012, places=6)

    def test_cortafuegos_records_block_in_ledger(self):
        salida = cortafuegos.principal(
            json.dumps({"toolCall": {"name": "run_command", "args": {"CommandLine": "cat ~/secrets/api.key"}}})
        )
        self.assertEqual(json.loads(salida)["decision"], "deny")
        evts = ledger.leer(kind="firewall")
        self.assertEqual(len(evts), 1)
        self.assertEqual(evts[0]["action"], "deny")
        self.assertEqual(evts[0]["agent"], "agy")
        self.assertEqual(evts[0]["target"], "run_command")

    def test_cli_ledger_summary_json(self):
        ledger.registrar("firewall", "force_ask", agent="agy", target="run_command", detail="git push")
        ledger.registrar("maintain", "error", agent="system", detail="1 fallo", duration_ms=15)
        r = subprocess.run(
            [sys.executable, "-I", f"{apoyo.KIT}/bin/agentes", "ledger", "--summary", "--json"],
            capture_output=True,
            text=True,
            timeout=20,
        )
        self.assertEqual(r.returncode, 0, r.stderr)
        data = json.loads(r.stdout)
        self.assertEqual(data["total"], 2)
        self.assertEqual(data["bloqueos"], 1)
        self.assertEqual(data["errores"], 1)


class MantenerLedgerTest(apoyo.Entorno):
    def test_mantener_records_event_when_not_ensayo(self):
        lp = os.path.join(self.tmp, "mantener-ledger.jsonl")
        os.environ["AGENTES_LEDGER_PATH"] = lp
        m = cargar()
        mantener.mantener(m, ensayo=True)
        self.assertEqual(ledger.leer(lp), [])
        mantener.mantener(m, ensayo=False)
        evts = ledger.leer(lp, kind="maintain")
        self.assertEqual(len(evts), 1)
        self.assertIn(evts[0]["action"], ("ok", "error"))
