"""Tests for `agentes init` onboarding wizard and `agentes demo` offline workflow."""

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
from agentes import cli, demo, onboarding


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
        self.assertTrue(os.path.isfile(os.path.join(cerebro, "memoria", "MEMORY.md")))
        self.assertTrue(os.path.isfile(os.path.join(cerebro, "maquinas", "example-workstation.md")))
        self.assertTrue(os.path.isfile(os.path.join(cerebro, "sub_agents", "reviewer", "AGENT.md")))
        self.assertTrue(os.path.isfile(os.path.join(cerebro, "evals", "starter.json")))
        with open(os.path.join(cerebro, "rules.json"), encoding="utf-8") as fh:
            self.assertEqual(json.load(fh)["version"], 1)

    def test_init_sin_maquina_toma_el_id_de_gws_cuentas_como_install_sh(self):
        # bootstrap.sh crea maquina.conf con init: sin --maquina, init tiene que llamar a la máquina como install.sh,
        # por el id de gws-cuentas, y no por el hostname, que en una Chromebook es «penguin».
        home = os.path.join(self.tmp, "home")
        os.environ["HOME"] = home
        os.environ["AGENTES_MAQUINA_CONF"] = os.path.join(home, ".config", "agentes", "maquina.conf")
        os.environ["GCUENTAS_CONF"] = os.path.join(home, ".config", "gws-cuentas", "cuentas.conf")
        with mock.patch("socket.gethostname", return_value="penguin"):
            res = onboarding.init_maquina(drive=os.path.join(self.tmp, "trabajo"))
            self.assertEqual(res["maquina"], "penguin")                    # sin gws-cuentas, el hostname
            os.makedirs(os.path.dirname(os.environ["GCUENTAS_CONF"]))
            with open(os.environ["GCUENTAS_CONF"], "w", encoding="utf-8") as fh:
                fh.write("# cuentas\nmaquina|chromebook-negocio\n")
            res = onboarding.init_maquina(drive=os.path.join(self.tmp, "trabajo"), force=True)
        self.assertEqual(res["maquina"], "chromebook-negocio")
        with open(res["conf_path"], encoding="utf-8") as fh:
            self.assertIn("maquina|chromebook-negocio\n", fh.read())

    def test_init_guarda_rutas_absolutas_aunque_le_den_una_relativa(self):
        # P3-15 (revisión 4): «agentes init --drive ./trabajo» guardaba la ruta relativa en maquina.conf, y luego se
        # leía desde cualquier otra carpeta.
        home = os.path.join(self.tmp, "home")
        conf = os.path.join(home, ".config", "agentes", "maquina.conf")
        os.environ["HOME"] = home
        os.environ["AGENTES_MAQUINA_CONF"] = conf
        trabajo = os.path.join(self.tmp, "trabajo")
        os.makedirs(os.path.join(trabajo, "Proyecto A"))

        def lineas():
            with open(conf, encoding="utf-8") as fh:
                return fh.read().splitlines()

        antes = os.getcwd()
        os.chdir(self.tmp)
        try:
            res = onboarding.init_maquina(drive="./trabajo", maquina_id="rel")
            self.assertEqual(res["drive"], trabajo)
            self.assertIn(f"drive|{trabajo}", lineas())
            self.assertIn(f"compartidas|{trabajo}", lineas())
            with open(conf, "w", encoding="utf-8") as fh:
                fh.write("maquina|rel\n")              # la que deja install.sh cuando no encuentra la Drive
            from agentes import maquina as mod_maquina
            # Sin el montaje de ChromeOS (esta máquina puede tener el de verdad): solo vale la carpeta que se le da.
            with mock.patch.object(mod_maquina, "detectar_drive", return_value=None):
                self.assertTrue(onboarding.init_maquina(drive="trabajo")["drive_added"])
            self.assertIn(f"drive|{trabajo}", lineas())
            self.assertIn(f"compartidas|{trabajo}", lineas())
            onboarding.init_maquina(drive="~/carpeta", maquina_id="rel", force=True)
            self.assertIn(f"drive|{os.path.join(home, 'carpeta')}", lineas())
        finally:
            os.chdir(antes)

    def test_la_ayuda_de_init_habla_tambien_de_una_carpeta_local(self):
        salida = io.StringIO()
        with contextlib.redirect_stdout(salida), self.assertRaises(SystemExit):
            cli.main(["init", "--help"])
        texto = " ".join(salida.getvalue().split())
        self.assertIn("o una carpeta local", texto)
        self.assertIn("<carpeta>/Cerebro", texto)

    def test_c3_init_preserves_existing_drive_and_m6_shared_drives_name(self):
        home = os.path.join(self.tmp, "home2")
        drive_mac = os.path.join(self.tmp, "GoogleDriveMac")
        os.makedirs(os.path.join(drive_mac, "Shared drives"), exist_ok=True)
        os.environ["HOME"] = home
        conf_path = os.path.join(home, ".config", "agentes", "maquina.conf")
        os.environ["AGENTES_MAQUINA_CONF"] = conf_path
        os.makedirs(os.path.dirname(conf_path), exist_ok=True)
        with open(conf_path, "w", encoding="utf-8") as fh:
            fh.write(f"maquina|mac-box\ndrive|{drive_mac}\ncompartidas|{drive_mac}/Shared drives\n")

        res = onboarding.init_maquina(brain_template=True, force=False)
        self.assertFalse(res["wrote_conf"])
        self.assertEqual(res["drive"], drive_mac)
        self.assertEqual(res["cerebro"], os.path.join(drive_mac, "Shared drives", "Cerebro"))
        self.assertTrue(os.path.isfile(os.path.join(drive_mac, "Shared drives", "Cerebro", "memoria", "MEMORY.md")))

    def test_init_new_mac_conf_records_shared_drives_folder(self):
        # Codex P2: a fresh init on a Mac layout must write «compartidas|» so cargar() finds the same Cerebro.
        from agentes import maquina as mod_maquina

        home = os.path.join(self.tmp, "home3")
        drive_mac = os.path.join(self.tmp, "GoogleDriveMac3")
        os.makedirs(os.path.join(drive_mac, "Shared drives"), exist_ok=True)
        os.environ["HOME"] = home
        os.environ["AGENTES_MAQUINA_CONF"] = os.path.join(home, ".config", "agentes", "maquina.conf")

        res = onboarding.init_maquina(drive=drive_mac, maquina_id="mac-new", brain_template=True)
        self.assertTrue(res["wrote_conf"])
        with open(res["conf_path"], encoding="utf-8") as fh:
            self.assertIn(f"compartidas|{drive_mac}/Shared drives", fh.read())
        esperado = os.path.join(drive_mac, "Shared drives", "Cerebro")
        self.assertEqual(res["cerebro"], esperado)
        self.assertEqual(mod_maquina.cargar().cerebro, esperado)
        self.assertTrue(os.path.isfile(os.path.join(esperado, "memoria", "MEMORY.md")))
        self.assertFalse(os.path.exists(os.path.join(drive_mac, "SharedDrives")))

    def _drive_mac(self, nombre):
        drive_mac = os.path.join(self.tmp, nombre)
        os.makedirs(os.path.join(drive_mac, "Shared drives"))
        os.makedirs(os.path.join(drive_mac, "My Drive"))
        return drive_mac

    def test_c12_init_saves_the_drive_it_finds_in_an_installer_conf(self):
        """C12: install.sh leaves no drive| off ChromeOS; init found the Drive, filled it, and did not save it."""
        from agentes import maquina as mod_maquina

        home = os.path.join(self.tmp, "home4")
        drive_mac = self._drive_mac("GoogleDrive-mac")
        os.environ["HOME"] = home
        conf_path = os.path.join(home, ".config", "agentes", "maquina.conf")
        os.environ["AGENTES_MAQUINA_CONF"] = conf_path
        os.makedirs(os.path.dirname(conf_path))
        with open(conf_path, "w", encoding="utf-8") as fh:                  # what install.sh writes on a Mac
            fh.write("maquina|mac-box\n\ndev|~/dev\nmantenedora|no\n")
        # No ChromeOS mount (this machine may have the real one): only init's own detection finds the Mac Drive.
        with mock.patch.object(mod_maquina, "detectar_drive", return_value=None), \
                mock.patch.object(onboarding, "detectar_drive", return_value=drive_mac):
            res = onboarding.init_maquina(brain_template=True)
            esperado = os.path.join(drive_mac, "Shared drives", "Cerebro")
            self.assertTrue(os.path.isfile(os.path.join(esperado, "memoria", "MEMORY.md")))
            m = mod_maquina.cargar()                                         # the other commands see it too
            self.assertEqual((m.id, m.drive, m.cerebro), ("mac-box", drive_mac, esperado))
            self.assertEqual(m.mydrive, os.path.join(drive_mac, "My Drive"))
            self.assertEqual(res["cerebro"], esperado)
            self.assertEqual((res["wrote_conf"], res["drive_added"], res["drive"]), (False, True, drive_mac))
            with open(conf_path, encoding="utf-8") as fh:
                antes = fh.read()
            self.assertFalse(onboarding.init_maquina(brain_template=True)["drive_added"])   # once is enough
            with open(conf_path, encoding="utf-8") as fh:
                self.assertEqual(fh.read(), antes)

    def test_c13_init_records_the_mac_my_drive_folder(self):
        """C13: a Drive for Desktop mount has «My Drive»; cargar() looked for <drive>/MyDrive."""
        from agentes import maquina as mod_maquina

        os.environ["HOME"] = os.path.join(self.tmp, "home5")
        os.environ["AGENTES_MAQUINA_CONF"] = os.path.join(self.tmp, "home5", ".config", "agentes", "maquina.conf")
        drive_mac = self._drive_mac("GoogleDrive-mac5")
        with mock.patch.object(mod_maquina, "detectar_drive", return_value=None):
            onboarding.init_maquina(drive=drive_mac, maquina_id="mac5")
            self.assertEqual(mod_maquina.cargar().mydrive, os.path.join(drive_mac, "My Drive"))
            chromeos = os.path.join(self.tmp, "GoogleDrive-chromeos")
            os.makedirs(os.path.join(chromeos, "SharedDrives"))
            os.makedirs(os.path.join(chromeos, "MyDrive"))
            res = onboarding.init_maquina(drive=chromeos, maquina_id="cros", force=True)
            with open(res["conf_path"], encoding="utf-8") as fh:
                conf = fh.read()
            self.assertNotIn("mydrive|", conf)                               # the defaults need no line
            self.assertNotIn("compartidas|", conf)
            self.assertEqual(mod_maquina.cargar().mydrive, os.path.join(chromeos, "MyDrive"))

    def test_demo_runs_offline_and_restores_environ(self):
        os.environ["SENTINEL_VAR"] = "keep-me"
        os.environ["PATH"] = "/usr/bin:/bin"        # whatever agents this computer has, the demo brings its own
        rc, report = demo.run_demo()
        self.assertEqual(rc, 0, report)
        self.assertIn("Result: PASS (10/10 checks passed)", report)
        self.assertEqual(os.environ.get("SENTINEL_VAR"), "keep-me")

    def test_cli_demo_command(self):
        r = subprocess.run(
            [sys.executable, "-I", f"{apoyo.KIT}/bin/agentes", "demo"],
            env={**os.environ, "PATH": "/usr/bin:/bin"},
            capture_output=True,
            text=True,
            timeout=30,
        )
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        self.assertIn("PASS (10/10 checks passed)", r.stdout)
