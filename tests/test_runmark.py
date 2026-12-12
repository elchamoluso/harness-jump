"""Tests for atomic writes, stable tree fingerprints, and completion markers."""

import os
import shutil
import tempfile
import unittest
from unittest import mock

import apoyo
from agentes import runmark


class Runmark(unittest.TestCase):
    def setUp(self):
        self.tmp = os.path.realpath(tempfile.mkdtemp(prefix="runmark-test-"))

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_atomic_write_text_leaves_no_tmp_and_sets_mode(self):
        target = os.path.join(self.tmp, "nested", "file.txt")
        runmark.atomic_write_text(target, "hello\n", mode=0o640)
        with open(target, encoding="utf-8") as fh:
            self.assertEqual(fh.read(), "hello\n")
        self.assertEqual(os.stat(target).st_mode & 0o777, 0o640)
        leftovers = [f for f in os.listdir(os.path.dirname(target)) if f.endswith(".tmp")]
        self.assertEqual(leftovers, [])

        # M3: a new file gets the umask's mode (not mkstemp's 0o600), preserves existing mode, and writes through symlinks
        default_file = os.path.join(self.tmp, "default.txt")
        antes = os.umask(0o022)
        try:
            runmark.atomic_write_text(default_file, "a\n")
        finally:
            os.umask(antes)
        self.assertEqual(os.stat(default_file).st_mode & 0o777, 0o644)
        os.chmod(default_file, 0o640)
        link = os.path.join(self.tmp, "link.txt")
        os.symlink(default_file, link)
        runmark.atomic_write_text(link, "b\n")
        self.assertTrue(os.path.islink(link))
        self.assertEqual(os.stat(default_file).st_mode & 0o777, 0o640)
        with open(default_file, encoding="utf-8") as fh:
            self.assertEqual(fh.read(), "b\n")

    def test_new_file_honors_restrictive_umask(self):
        # Codex P1: with a restrictive umask a new file must not become world-readable.
        target = os.path.join(self.tmp, "privado.txt")
        antes = os.umask(0o077)
        try:
            runmark.atomic_write_text(target, "x\n")
        finally:
            os.umask(antes)
        self.assertEqual(os.stat(target).st_mode & 0o777, 0o600)

    def test_tree_fingerprint_ignores_noise_and_detects_edits(self):
        self.assertEqual(runmark.tree_fingerprint(None), "base")
        self.assertEqual(runmark.tree_fingerprint(os.path.join(self.tmp, "missing")), "absent")

        tree_dir = os.path.join(self.tmp, "tree")
        runmark.atomic_write_text(os.path.join(tree_dir, "AGENTS.md"), "# Root\n")
        runmark.atomic_write_text(os.path.join(tree_dir, "__pycache__", "x.pyc"), "ignored")
        runmark.atomic_write_text(os.path.join(tree_dir, "secrets", "token.txt"), "secret-ignored")
        runmark.atomic_write_text(os.path.join(tree_dir, ".ssh", "id_rsa"), "secret-ignored")
        runmark.atomic_write_text(os.path.join(tree_dir, ".DS_Store"), "ignored")
        fp1 = runmark.tree_fingerprint(tree_dir)
        self.assertEqual(len(fp1), 16)
        self.assertEqual(fp1, runmark.tree_fingerprint(tree_dir))
        # Modifying files inside secrets/ or .ssh/ must not affect tree_fingerprint
        runmark.atomic_write_text(os.path.join(tree_dir, "secrets", "token.txt"), "changed-secret")
        self.assertEqual(fp1, runmark.tree_fingerprint(tree_dir))

        runmark.atomic_write_text(os.path.join(tree_dir, "AGENTS.md"), "# Root v2\n")
        fp2 = runmark.tree_fingerprint(tree_dir)
        self.assertNotEqual(fp1, fp2)

    def test_c8_a_tree_under_cache_or_local_is_fingerprinted(self):
        """C8: the exclusions apply inside the tree, not to its ancestors (~/.cache, ~/.local/share…)."""
        for padre in (".cache", os.path.join(".local", "share"), ".config"):
            tree_dir = os.path.join(self.tmp, padre, "harness")
            runmark.atomic_write_text(os.path.join(tree_dir, "AGENTS.md"), "# v1\n")
            runmark.atomic_write_text(os.path.join(tree_dir, ".cache", "ruido"), "x")
            fp1 = runmark.tree_fingerprint(tree_dir)
            self.assertNotEqual(fp1, runmark.tree_fingerprint(os.path.join(self.tmp, "vacio-que-no-hay")), padre)
            runmark.atomic_write_text(os.path.join(tree_dir, ".cache", "ruido"), "y")     # dentro: ruido
            self.assertEqual(fp1, runmark.tree_fingerprint(tree_dir), padre)
            runmark.atomic_write_text(os.path.join(tree_dir, "AGENTS.md"), "# v2\n")
            self.assertNotEqual(fp1, runmark.tree_fingerprint(tree_dir), padre)
            self.assertNotEqual(runmark.inputs_fingerprint("p", tree_dir), runmark.inputs_fingerprint("p", None))

    def test_c16_symlinks_out_of_the_tree_are_not_read(self):
        """C16: a symlink that leaves the tree, or leads into ~/secrets, is hashed by where it points: never read."""
        home = os.path.join(self.tmp, "home")
        tree_dir = os.path.join(self.tmp, "tree")
        runmark.atomic_write_text(os.path.join(home, "secrets", "key"), "s1")
        runmark.atomic_write_text(os.path.join(self.tmp, "fuera", "x.md"), "f1")
        runmark.atomic_write_text(os.path.join(tree_dir, "AGENTS.md"), "# Root\n")
        runmark.atomic_write_text(os.path.join(tree_dir, "docs", "guia.md"), "g1")
        os.symlink(os.path.join(home, "secrets", "key"), os.path.join(tree_dir, "key"))
        os.symlink(os.path.join(self.tmp, "fuera", "x.md"), os.path.join(tree_dir, "x.md"))
        os.symlink(os.path.join(tree_dir, "docs", "guia.md"), os.path.join(tree_dir, "guia.md"))
        with mock.patch.dict(os.environ, {"HOME": home}):
            leidos = []
            leer = runmark.Path.read_bytes

            def espia(p):
                leidos.append(os.path.realpath(p))
                return leer(p)

            with mock.patch.object(runmark.Path, "read_bytes", espia):
                fp1 = runmark.tree_fingerprint(tree_dir)
            self.assertNotIn(os.path.join(home, "secrets", "key"), leidos)
            self.assertNotIn(os.path.join(self.tmp, "fuera", "x.md"), leidos)
            self.assertIn(os.path.join(tree_dir, "docs", "guia.md"), leidos)         # dentro del árbol: sí
            runmark.atomic_write_text(os.path.join(home, "secrets", "key"), "s2")
            runmark.atomic_write_text(os.path.join(self.tmp, "fuera", "x.md"), "f2")
            self.assertEqual(fp1, runmark.tree_fingerprint(tree_dir))
            runmark.atomic_write_text(os.path.join(tree_dir, "docs", "guia.md"), "g2")
            self.assertNotEqual(fp1, runmark.tree_fingerprint(tree_dir))
            # Un árbol dentro de ~/secrets no se lee: da la huella de uno vacío.
            runmark.atomic_write_text(os.path.join(home, "secrets", "harness", "AGENTS.md"), "# x\n")
            os.makedirs(os.path.join(self.tmp, "vacio"))
            leidos.clear()
            with mock.patch.object(runmark.Path, "read_bytes", espia):
                dentro = runmark.tree_fingerprint(os.path.join(home, "secrets", "harness"))
            self.assertEqual(dentro, runmark.tree_fingerprint(os.path.join(self.tmp, "vacio")))
            self.assertEqual(leidos, [])

    def test_c23_an_internal_symlink_to_a_fifo_is_not_read(self):
        """C23: a symlink inside the tree that ends in a FIFO (or a device) is hashed by where it points; reading it
        would block until a writer appears, and the fingerprint comes before any rollout timeout."""
        tree_dir = os.path.join(self.tmp, "tree")
        runmark.atomic_write_text(os.path.join(tree_dir, "AGENTS.md"), "# Root\n")
        os.mkfifo(os.path.join(tree_dir, "tuberia"))
        os.symlink("tuberia", os.path.join(tree_dir, "enlace"))
        leidos = []
        leer = runmark.Path.read_bytes

        def espia(p):
            leidos.append(os.path.realpath(p))
            if not os.path.isfile(os.path.realpath(p)):
                raise AssertionError(f"read_bytes de algo que no es un archivo: {p}")   # sin esto, se colgaría
            return leer(p)

        with mock.patch.object(runmark.Path, "read_bytes", espia):
            fp1 = runmark.tree_fingerprint(tree_dir)
        self.assertEqual(leidos, [os.path.join(tree_dir, "AGENTS.md")])
        os.remove(os.path.join(tree_dir, "enlace"))
        os.symlink("otra", os.path.join(tree_dir, "enlace"))              # adónde apunta, cuenta
        self.assertNotEqual(fp1, runmark.tree_fingerprint(tree_dir))

    def test_mark_complete_and_invalidation(self):
        tree_dir = os.path.join(self.tmp, "harness")
        run_dir = os.path.join(self.tmp, "run1")
        src_dir = os.path.join(self.tmp, "src")
        runmark.atomic_write_text(os.path.join(tree_dir, "AGENTS.md"), "v1")
        runmark.atomic_write_text(os.path.join(src_dir, "data.csv"), "a,b\n1,2\n")

        inp1 = runmark.inputs_fingerprint("task prompt", src_dir)
        runmark.mark_complete(run_dir, run_id="r1", harness_dir=tree_dir, inputs=inp1)
        self.assertTrue(runmark.is_complete(run_dir, harness_dir=tree_dir, inputs=inp1))
        self.assertEqual(runmark.read_mark(run_dir)["run_id"], "r1")

        # Changing either harness or inputs invalidates reuse
        runmark.atomic_write_text(os.path.join(tree_dir, "AGENTS.md"), "v2")
        self.assertFalse(runmark.is_complete(run_dir, harness_dir=tree_dir, inputs=inp1))
        self.assertTrue(runmark.is_complete(run_dir, match_harness=False, inputs=inp1))

        inp2 = runmark.inputs_fingerprint("changed prompt", src_dir)
        self.assertFalse(runmark.is_complete(run_dir, match_harness=False, inputs=inp2))


class RunmarkDrive(apoyo.Entorno):
    """M3: en la Drive no se crean temporales; fuera de ella, la escritura sigue siendo atómica."""

    def test_en_la_drive_escribe_en_su_sitio_sin_temporales(self):
        destino = self.u("Cerebro", "memoria", "MEMORY.md")
        enlace = os.path.join(self.home, "MEMORY.md")      # de local a la Drive, como en la Mac
        with mock.patch.object(runmark.tempfile, "mkstemp", wraps=tempfile.mkstemp) as m:
            runmark.atomic_write_text(destino, "# Memoria\n")
            os.symlink(destino, enlace)
            runmark.atomic_write_text(enlace, "# Memoria\nlinea\n")
        self.assertEqual(m.call_count, 0)
        self.assertTrue(os.path.islink(enlace))
        with open(destino, encoding="utf-8") as fh:
            self.assertEqual(fh.read(), "# Memoria\nlinea\n")
        self.assertEqual([f for f in os.listdir(os.path.dirname(destino)) if f.endswith(".tmp")], [])

    def test_fuera_de_la_drive_sigue_siendo_atomica(self):
        destino = os.path.join(self.home, "fuera.txt")
        with mock.patch.object(runmark.tempfile, "mkstemp", wraps=tempfile.mkstemp) as m:
            runmark.atomic_write_text(destino, "x\n")
        self.assertEqual(m.call_count, 1)
        with open(destino, encoding="utf-8") as fh:
            self.assertEqual(fh.read(), "x\n")
