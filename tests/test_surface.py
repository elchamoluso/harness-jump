"""Tests for declarative SurfaceSpec registry and CLI wiring."""

import json
import subprocess
import sys
import unittest

import apoyo  # noqa: F401
from agentes import generar, hook, surface


class SurfaceRegistry(unittest.TestCase):
    def test_known_surfaces_exist_and_are_immutable(self):
        names = [s.name for s in surface.list_surfaces()]
        self.assertEqual(names, ["claude", "agy", "codex", "opencode"])
        agy_spec = surface.get_surface("agy")
        self.assertEqual(agy_spec.always_on_max, 24_000)
        self.assertEqual(agy_spec.hook_max_chars, 45_000)
        self.assertTrue(agy_spec.hook_multi_chunk)
        self.assertEqual(agy_spec.mcp_tool_name_max, 64)
        with self.assertRaises(Exception):
            agy_spec.always_on_max = 100  # type: ignore[misc]

    def test_unknown_surface_raises(self):
        with self.assertRaises(KeyError):
            surface.get_surface("nonexistent-cli")

    def test_normalize_rel_rejects_escapes(self):
        self.assertEqual(surface.normalize_rel("./skills/demo/SKILL.md"), "skills/demo/SKILL.md")
        for bad in ("/etc/passwd", "../secret", "skills/../../escape"):
            with self.assertRaises(ValueError):
                surface.normalize_rel(bad)

    def test_generar_and_hook_read_limits_from_surface(self):
        self.assertEqual(generar.LIMITE["agy"], surface.get_surface("agy").always_on_max)
        self.assertEqual(hook.TOPE_MENSAJE_AGY, surface.get_surface("agy").hook_max_chars)

    def test_cli_surfaces_json(self):
        r = subprocess.run(
            [sys.executable, "-I", f"{apoyo.KIT}/bin/agentes", "surfaces", "--json"],
            capture_output=True,
            text=True,
            timeout=20,
        )
        self.assertEqual(r.returncode, 0, r.stderr)
        data = json.loads(r.stdout)
        self.assertEqual([d["name"] for d in data], ["claude", "agy", "codex", "opencode"])
        self.assertIn("SURFACE", surface.format_surfaces_table())
