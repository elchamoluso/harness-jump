"""El paquete (pyproject.toml, para pipx) y el uso sin Google Drive.

Sin red: el wheel de verdad lo construye la CI (tests/paquete.sh). Aquí, que el kit encuentre sus datos en la copia que
lleva el wheel, que pyproject.toml empaquete todo lo que el código lee del kit, y que «agentes init --drive» acepte una
carpeta local cualquiera.
"""

import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

import apoyo  # noqa: F401
import agentes
from agentes import maquina, onboarding

LIB = os.path.join(apoyo.KIT, "lib")
# Lo que el código nombra del kit y no hace falta en un wheel: bin/ entero (el cortafuegos protege la carpeta; lo que se
# lee de ella se mira archivo a archivo), el enlace que mira doctor, los textos de remedio de los módulos (se instalan
# desde un clon), install.sh (doctor solo mira si está, para saber si corre desde un clon), tests/ (solo en un test
# del cortafuegos) y .git y bootstrap.sh («agentes actualizar» los busca para saber si hay un clon que poner al día).
NO_VA_EN_EL_WHEEL = {".git", "bin", "bin/agentes", "bootstrap.sh", "install.sh", "modules", "tests"}


def _python(codigo, *args, cwd=None):
    return subprocess.run([sys.executable, "-I", "-c", codigo, *args], capture_output=True, text=True, timeout=60,
                          cwd=cwd)


class Kit(unittest.TestCase):
    def setUp(self):
        self.tmp = os.path.realpath(tempfile.mkdtemp(prefix="empaquetado-"))

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_en_un_clon_el_kit_es_el_repo(self):
        self.assertEqual(agentes.KIT, apoyo.KIT)
        with open(os.path.join(apoyo.KIT, "VERSION"), encoding="utf-8") as fh:
            self.assertEqual(agentes.version(), fh.read().strip())

    def test_instalado_el_kit_es_la_copia_del_paquete(self):
        site = os.path.join(self.tmp, "site-packages")
        shutil.copytree(os.path.join(LIB, "agentes"), os.path.join(site, "agentes"),
                        ignore=shutil.ignore_patterns("__pycache__"))
        os.makedirs(os.path.join(site, "agentes", "_kit"))
        with open(os.path.join(site, "agentes", "_kit", "VERSION"), "w", encoding="utf-8") as fh:
            fh.write("9.9.9\n")
        r = _python("import sys; sys.path.insert(0, sys.argv[1]); import agentes; print(agentes.KIT); "
                    "print(agentes.version())", site)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(r.stdout.split(), [os.path.join(site, "agentes", "_kit"), "9.9.9"])

    def test_python_m_agentes(self):
        r = _python("import runpy, sys; sys.path.insert(0, sys.argv[1]); sys.argv = ['agentes', 'version']; "
                    "runpy.run_module('agentes', run_name='__main__')", LIB)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(r.stdout.strip(), agentes.version())

    def test_el_wheel_lleva_lo_que_el_codigo_lee_del_kit(self):
        with open(os.path.join(apoyo.KIT, "pyproject.toml"), encoding="utf-8") as fh:
            pyproject = fh.read()
        bloque = pyproject.split("[tool.hatch.build.targets.wheel.force-include]", 1)[1].split("\n[", 1)[0]
        empaquetado = set(re.findall(r'^"([^"]+)" = "agentes/_kit/\1"$', bloque, re.M))
        self.assertTrue(empaquetado)
        leidos = set()
        for fn in os.listdir(os.path.join(LIB, "agentes")):
            if fn.endswith(".py"):
                with open(os.path.join(LIB, "agentes", fn), encoding="utf-8") as fh:
                    for partes in re.findall(r'os\.path\.join\(KIT, ((?:(?:"[^"]+"|\'[^\']+\'),\s*)*(?:"[^"]+"|\'[^\']+\'))',
                                             fh.read()):
                        trozos = [t.strip("\"'") for t in re.findall(r'"[^"]+"|\'[^\']+\'', partes)]
                        leidos.add("/".join(trozos[:2]) if trozos[0] == "bin" else trozos[0])
        self.assertIn("templates", leidos)            # que la búsqueda encuentra algo
        faltan = {r for r in leidos - NO_VA_EN_EL_WHEEL
                  if not any(r == e or r.startswith(e + "/") for e in empaquetado)}
        self.assertEqual(faltan, set(), "el código lee esto del kit y el wheel no lo lleva")
        for e in empaquetado:
            self.assertTrue(os.path.exists(os.path.join(apoyo.KIT, e)), e)


class SinDrive(unittest.TestCase):
    def setUp(self):
        self.tmp = os.path.realpath(tempfile.mkdtemp(prefix="sin-drive-"))
        self.env_antes = dict(os.environ)
        os.environ["HOME"] = os.path.join(self.tmp, "home")
        os.environ["AGENTES_MAQUINA_CONF"] = os.path.join(self.tmp, "home", ".config", "agentes", "maquina.conf")

    def tearDown(self):
        os.environ.clear()
        os.environ.update(self.env_antes)
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_init_con_una_carpeta_local(self):
        trabajo = os.path.join(self.tmp, "trabajo")
        os.makedirs(os.path.join(trabajo, "Proyecto A"))
        res = onboarding.init_maquina(drive=trabajo, maquina_id="sin-drive", brain_template=True)
        self.assertEqual(res["cerebro"], os.path.join(trabajo, "Cerebro"))
        self.assertIn("AGENTS.md", res["brain_files"])
        self.assertFalse(os.path.exists(os.path.join(trabajo, "SharedDrives")))
        m = maquina.cargar()
        self.assertEqual((m.compartidas, m.cerebro), (trabajo, os.path.join(trabajo, "Cerebro")))
        self.assertEqual(list(m.unidades()), ["Proyecto A"])

    def test_una_drive_de_verdad_sigue_igual(self):
        drive = os.path.join(self.tmp, "GoogleDrive")
        os.makedirs(os.path.join(drive, "SharedDrives"))
        res = onboarding.init_maquina(drive=drive, maquina_id="con-drive", brain_template=True)
        self.assertEqual(res["cerebro"], os.path.join(drive, "SharedDrives", "Cerebro"))
        with open(res["conf_path"], encoding="utf-8") as fh:
            self.assertNotIn("compartidas|", fh.read())


class Lanzador(unittest.TestCase):
    """C29: el «agentes» que instalan pip y pipx arranca Python con -I, como bin/agentes en un clon. El lanzador que
    escribe pip para un [project.scripts] arranca sin -I, y un sitecustomize.py del PYTHONPATH corría antes que el
    cortafuegos."""

    def setUp(self):
        self.tmp = os.path.realpath(tempfile.mkdtemp(prefix="lanzador-"))
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def test_pyproject_no_usa_el_lanzador_de_pip(self):
        with open(os.path.join(apoyo.KIT, "pyproject.toml"), encoding="utf-8") as fh:
            texto = fh.read()
        self.assertNotRegex(texto, r"(?m)^\[project\.(?:gui-)?scripts\]",
                            "pip escribiría un lanzador que arranca sin -I")
        self.assertRegex(texto, r'(?m)^\[tool\.hatch\.build\.targets\.wheel\.shared-scripts\]\n'
                                r'"bin/agentes-paquete" = "agentes"$')

    def test_el_lanzador_arranca_python_con_menos_i(self):
        # Un entorno como el que dejan pip y pipx: un venv con el paquete en su site-packages y el lanzador en su bin
        # y, en otra carpeta, un enlace hasta él (el de ~/.local/bin que pone pipx).
        env = os.path.join(self.tmp, "env")
        subprocess.run([sys.executable, "-m", "venv", "--without-pip", env], check=True, timeout=120)
        python = os.path.join(env, "bin", "python")
        site = subprocess.run([python, "-I", "-c", "import sysconfig; print(sysconfig.get_paths()['purelib'])"],
                              capture_output=True, text=True, check=True, timeout=60).stdout.strip()
        shutil.copytree(os.path.join(LIB, "agentes"), os.path.join(site, "agentes"),
                        ignore=shutil.ignore_patterns("__pycache__"))
        os.makedirs(os.path.join(site, "agentes", "_kit"))
        with open(os.path.join(site, "agentes", "_kit", "VERSION"), "w", encoding="utf-8") as fh:
            fh.write("9.9.9\n")
        lanzador = os.path.join(env, "bin", "agentes")
        shutil.copy2(os.path.join(apoyo.KIT, "bin", "agentes-paquete"), lanzador)
        os.makedirs(os.path.join(self.tmp, "bin"))
        enlace = os.path.join(self.tmp, "bin", "agentes")
        os.symlink(lanzador, enlace)
        # La trampa: un sitecustomize.py en el PYTHONPATH y un json.py en la carpeta actual.
        veneno = os.path.join(self.tmp, "veneno")
        marca = os.path.join(self.tmp, "MARCA")
        os.makedirs(veneno)
        for m in ("sitecustomize", "json"):
            with open(os.path.join(veneno, m + ".py"), "w", encoding="utf-8") as fh:
                fh.write(f"open({marca!r}, 'w').write({m!r})\n")
        entorno = dict(os.environ, PYTHONPATH=veneno)
        subprocess.run([python, "-c", "pass"], env=entorno, check=True, timeout=60)
        self.assertTrue(os.path.exists(marca), "la trampa no salta sin -I: el test no probaría nada")
        os.remove(marca)
        for orden in (lanzador, enlace):
            r = subprocess.run([orden, "version"], env=entorno, cwd=veneno, capture_output=True, text=True,
                               timeout=60)
            self.assertEqual((r.returncode, r.stdout.strip()), (0, "9.9.9"), r.stderr)
            self.assertFalse(os.path.exists(marca), f"{orden} cargó lo que había en el PYTHONPATH o la carpeta actual")


if __name__ == "__main__":
    unittest.main()
