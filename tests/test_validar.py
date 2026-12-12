"""Tests for `validar.py`: hooks, skills, autotrigger, Python syntax check, script refs, and subagents."""

import dataclasses
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

import apoyo  # noqa: F401
from agentes import surface, validar


class ValidarTest(unittest.TestCase):
    def setUp(self):
        self.tmp = os.path.realpath(tempfile.mkdtemp(prefix="validar-test-"))

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _w(self, rel, content):
        p = os.path.join(self.tmp, rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w", encoding="utf-8") as fh:
            fh.write(content)
        return p

    def test_check_hooks_detects_bad_json_lowercase_and_unknown_event(self):
        bad_json = self._w("broken.json", "{not json")
        probs = validar.check_hooks(bad_json, surface.get_surface("claude"))
        self.assertEqual([p.codigo for p in probs], ["hook_json_invalido"])

        bad_claude = self._w(
            ".claude/settings.json",
            json.dumps(
                {
                    "hooks": {
                        "sessionStart": [{"hooks": [{"type": "command", "command": "echo hi"}]}],
                        "MadeUpEvent": [{"hooks": [{"type": "command", "command": "", "timeout": -1}]}],
                    }
                }
            ),
        )
        probs = validar.check_hooks(bad_claude, surface.get_surface("claude"))
        codigos = {p.codigo for p in probs}
        self.assertIn("hook_evento_invalido", codigos)
        self.assertIn("hook_evento_desconocido", codigos)
        self.assertIn("hook_command_vacio", codigos)
        self.assertIn("hook_timeout_invalido", codigos)

        good_agy = self._w(
            ".gemini/config/hooks.json",
            json.dumps(
                {
                    "harness-jump": {
                        "SessionStart": [{"type": "command", "command": "agentes hook agy", "timeout": 30}],
                        "PreToolUse": [{"matcher": "*", "hooks": [{"type": "command", "command": "agentes cortafuegos agy"}]}],
                    }
                }
            ),
        )
        self.assertEqual(validar.check_hooks(good_agy, surface.get_surface("agy")), [])

        good_codex = self._w(
            ".codex/hooks.json",
            json.dumps({"hooks": {"SessionStart": [{"hooks": [{"type": "command", "command": "agentes hook codex"}]}]}}),
        )
        self.assertEqual(validar.check_hooks(good_codex, surface.get_surface("codex")), [])

    def test_check_skills_must_match_autotrigger_py_compiles_without_pycache_and_refs(self):
        # 1. Skill without name: error on agy (must_match), allowed on claude (optional)
        self._w(
            "skills/no-name/SKILL.md",
            "---\ndescription: \"Valid description longer than fifteen chars.\"\n---\nBody\n",
        )
        # 2. Orphan skill: short description and not in AGENTS.md
        self._w(
            "skills/orphan/SKILL.md",
            "---\nname: orphan\ndescription: \"short\"\n---\nBody\n",
        )
        # 3. Skill with broken Python script and missing/escaping script refs
        self._w(
            "skills/broken-scripts/SKILL.md",
            "---\nname: broken-scripts\ndescription: \"Checks script references and compilation.\"\n---\n"
            "Run `scripts/ok.py` and [missing](scripts/missing.sh) and [escape](../secret.txt).\n"
            "```bash\n# ignored inside code fence: [fake](no-such.sh) `scripts/fake.py`\n```\n",
        )
        self._w("skills/broken-scripts/scripts/ok.py", "def bad(:\n    pass\n")

        skills_dir = os.path.join(self.tmp, "skills")
        ps_agy, count = validar.check_skills(skills_dir, surface.get_surface("agy"), always_on_text="")
        self.assertEqual(count, 3)
        codigos_agy = {p.codigo for p in ps_agy}
        self.assertIn("skill_nombre_faltante", codigos_agy)
        self.assertIn("skill_sin_trigger", codigos_agy)
        self.assertIn("py_syntax_error", codigos_agy)
        self.assertIn("script_ref_rota", codigos_agy)
        self.assertIn("script_ref_escape", codigos_agy)
        # Crucial: in-memory compile() must never create __pycache__
        self.assertFalse(os.path.exists(os.path.join(skills_dir, "broken-scripts", "scripts", "__pycache__")))

        # With claude surface + AGENTS.md mentioning orphan, skill_nombre_faltante & skill_sin_trigger disappear
        ps_claude, _ = validar.check_skills(
            skills_dir,
            surface.get_surface("claude"),
            always_on_text="Use the orphan skill when needed.",
        )
        codigos_claude = {p.codigo for p in ps_claude}
        self.assertNotIn("skill_nombre_faltante", codigos_claude)
        self.assertNotIn("skill_sin_trigger", codigos_claude)

    def test_check_subagents_contract_and_discovery(self):
        self._w(
            "sub_agents/reviewer/AGENT.md",
            "---\nname: reviewer\ndescription: \"Reviews PRs safely.\"\nmode: subagent\n---\nInstructions.\n",
        )
        self._w(
            "sub_agents/bad-agent/AGENT.md",
            "---\nname: wrong-name\nmode: bogus\n---\n",
        )
        self._w(
            "sub_agents/no-mode/AGENT.md",
            "---\nname: no-mode\ndescription: \"Works without mode on claude.\"\n---\nBody.\n",
        )
        sub_dir = os.path.join(self.tmp, "sub_agents")
        ps_claude, count = validar.check_subagents(sub_dir, surface.get_surface("claude"))
        self.assertEqual(count, 3)
        codigos_claude = {p.codigo for p in ps_claude}
        self.assertIn("subagente_nombre_distinto", codigos_claude)
        self.assertIn("subagente_sin_descripcion", codigos_claude)
        self.assertIn("subagente_mode_invalido", codigos_claude)
        self.assertIn("subagente_sin_cuerpo", codigos_claude)
        self.assertNotIn("subagente_sin_mode", codigos_claude)

        con_mode = dataclasses.replace(surface.get_surface("claude"), subagent_requires_mode=True)
        ps_con_mode, _ = validar.check_subagents(sub_dir, con_mode)
        self.assertIn("subagente_sin_mode", {p.codigo for p in ps_con_mode})

        specs = validar.descubrir_subagentes(self.tmp)
        self.assertEqual([s.nombre for s in specs], ["wrong-name", "no-mode", "reviewer"])

    def test_cli_validar_json_and_strict(self):
        self._w(
            "skills/good/SKILL.md",
            "---\nname: good\ndescription: \"A valid skill description with enough context.\"\n---\nRun `scripts/ok.py`.\n",
        )
        self._w("skills/good/scripts/ok.py", "x = 1 + 1\n")
        self._w(
            "sub_agents/reviewer/AGENT.md",
            "---\nname: reviewer\ndescription: \"Valid declarative subagent.\"\nmode: subagent\n---\nReview.\n",
        )
        r = subprocess.run(
            [sys.executable, "-I", f"{apoyo.KIT}/bin/agentes", "validar", self.tmp, "--surface", "all", "--json"],
            capture_output=True,
            text=True,
            timeout=20,
        )
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        data = json.loads(r.stdout)
        self.assertTrue(data["ok"])
        self.assertEqual(data["skills"], 1)
        self.assertEqual(data["subagentes"], 1)

        # Add a warning-only skill (short description) and confirm --strict returns exit 1
        self._w("skills/warn-only/SKILL.md", "---\nname: warn-only\ndescription: \"short\"\n---\nBody.\n")
        r_strict = subprocess.run(
            [sys.executable, "-I", f"{apoyo.KIT}/bin/agentes", "validar", self.tmp, "--strict"],
            capture_output=True,
            text=True,
            timeout=20,
        )
        self.assertEqual(r_strict.returncode, 1)
        self.assertIn("skill_sin_trigger", r_strict.stdout)

    def test_c9_a_linked_skills_folder_keeps_its_surface(self):
        """C9: with .gemini/skills linked to .claude/skills, agy still sees and checks the skills; they count once."""
        self._w(".claude/skills/mi-skill/SKILL.md",
                '---\nname: mi-skill\ndescription: "Una skill de prueba para las dos superficies."\n---\nCuerpo.\n')
        os.makedirs(os.path.join(self.tmp, ".gemini"))
        os.symlink(os.path.join(self.tmp, ".claude", "skills"), os.path.join(self.tmp, ".gemini", "skills"))
        for surfaces in (["agy"], ["claude"], ["claude", "agy", "codex"]):
            self.assertEqual(validar.validar_arbol(self.tmp, surfaces=surfaces).skills, 1, surfaces)
        # What only agy requires (name:) is checked on the shared folder, and only for agy.
        self._w(".claude/skills/sin-nombre/SKILL.md", '---\ndescription: "Sin nombre: vale para Claude."\n---\nx\n')
        self.assertTrue(validar.validar_arbol(self.tmp, surfaces=["claude"]).ok)
        agy = validar.validar_arbol(self.tmp, surfaces=["agy"])
        self.assertIn("skill_nombre_faltante", {p.codigo for p in agy.errores})

    def test_k7_k8_k9_no_false_positives_on_claude_skills_backticks_and_events(self):
        # K7: .claude/skills without name: is valid for claude; backticks with application/json or src/index.ts are prose (K8)
        self._w(
            ".claude/skills/my-skill/SKILL.md",
            "---\ndescription: \"Valid Claude skill without explicit name field.\"\n---\n"
            "Send `application/json`, inspect `owner/repo`, edit `src/index.ts`, run `scripts/ok.py`.\n",
        )
        self._w(".claude/skills/my-skill/scripts/ok.py", "print('ok')\n")
        # K9: Claude UserPromptSubmit is valid; unknown PascalCase event is only a warning
        self._w(
            ".claude/settings.json",
            json.dumps(
                {
                    "hooks": {
                        "UserPromptSubmit": [{"hooks": [{"type": "command", "command": "echo ok"}]}],
                        "CustomFutureEvent": [{"hooks": [{"type": "command", "command": "echo future"}]}],
                    }
                }
            ),
        )
        res = validar.validar_arbol(self.tmp, surfaces=["claude", "agy", "codex"])
        self.assertTrue(res.ok, [p.__dict__ for p in res.errores])
        self.assertNotIn("script_ref_rota", {p.codigo for p in res.problemas})
        self.assertIn("hook_evento_desconocido", {p.codigo for p in res.avisos})
