"""bootstrap.sh, el instalador de un comando, y «agentes actualizar», que lo repite con lo nuevo, en un HOME temporal y
con un repo local que hace de GitHub.

Nada de esto toca la máquina: el HOME, la Drive y el «GitHub» viven en una carpeta temporal, el temporizador de systemd
está apagado (AGENTES_SIN_TEMPORIZADOR) y las variables que apuntan a la configuración de verdad no pasan. Cada
bootstrap corre en una sesión nueva, sin terminal: no puede preguntar, como en «curl … | bash» desde un programa.
"""

import os
import shutil
import subprocess
import sys
import tempfile
import unittest

import apoyo

BOOTSTRAP = os.path.join(apoyo.KIT, "bootstrap.sh")
GIT = shutil.which("git")
# Lo que apunta a la configuración de verdad de la máquina (o cambia cómo se comportan git y Python) no pasa.
FUERA = ("AGENTES_", "GCUENTAS_", "CODEX_HOME", "CLAUDE_CONFIG_DIR", "GH_", "GIT_", "XDG_", "PYTHON")
MODULO_FALSO = '#!/usr/bin/env bash\necho "$(basename "$(dirname "$0")")${*:+ $*}" >>"$HOME/modulos.log"\n'
TIENDA_EXTENSION = "https://chromewebstore.google.com/detail/jgcebcpemnbojnlnakmfjkchjpnhahed"   # la de rutas-jump


def git(*args, cwd=None):
    r = subprocess.run([GIT, "-c", "user.name=pruebas", "-c", "user.email=pruebas@example.invalid",
                        "-c", "init.defaultBranch=main", "-c", "commit.gpgsign=false", *args],
                       cwd=cwd, capture_output=True, text=True, timeout=60, stdin=subprocess.DEVNULL)
    if r.returncode:
        raise AssertionError(f"git {' '.join(args)}: {r.stderr}")
    return r.stdout


@unittest.skipUnless(GIT, "hace falta git")
class Bootstrap(unittest.TestCase):
    def setUp(self):
        self.tmp = os.path.realpath(tempfile.mkdtemp(prefix="bootstrap-test-"))
        self.home = os.path.join(self.tmp, "home")
        self.origen = os.path.join(self.tmp, "origen")              # hace de GitHub
        self.dir = os.path.join(self.home, "dev", "harness-jump")
        self.trabajo = os.path.join(self.tmp, "trabajo")            # una Drive local
        self.conf = os.path.join(self.home, ".config", "agentes", "maquina.conf")
        self.enlace = os.path.join(self.home, ".local", "bin", "agentes")
        os.makedirs(self.home)
        self._origen()

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _origen(self):
        # Este árbol tal como está (lo que sigue git y lo nuevo que no ignora), en un repo con una sola rama, main.
        try:
            lista = git("ls-files", "-z", "--cached", "--others", "--exclude-standard", cwd=apoyo.KIT)
        except AssertionError:
            self.skipTest("el kit no es un clon de git")
        for rel in filter(None, lista.split("\0")):
            src = os.path.join(apoyo.KIT, rel)
            if not os.path.lexists(src):                             # borrado, pero aún sin guardar
                continue
            dst = os.path.join(self.origen, rel)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copy2(src, dst, follow_symlinks=False)
        git("init", "-q", cwd=self.origen)
        # Tras cada commit, git lanza su mantenimiento en segundo plano (maintenance run --auto --detach), que puede
        # reempaquetar los objetos justo cuando bootstrap.sh clona: el clon sale roto. En el origen, apagado.
        git("config", "maintenance.auto", "false", cwd=self.origen)
        git("config", "gc.auto", "0", cwd=self.origen)
        git("add", "-A", cwd=self.origen)
        git("commit", "-q", "-m", "origen", cwd=self.origen)

    def con_claude(self):
        """Claude Code donde lo deja su instalador nativo: el kit solo le escribe sus reglas si lo encuentra."""
        apoyo.escribir(os.path.join(self.home, ".local", "bin", "claude"), "#!/bin/sh\n")
        os.chmod(os.path.join(self.home, ".local", "bin", "claude"), 0o755)

    def commit_en_origen(self, rel, texto):
        apoyo.escribir(os.path.join(self.origen, rel), texto)
        if rel.endswith(".sh"):
            os.chmod(os.path.join(self.origen, rel), 0o755)
        git("add", "-A", cwd=self.origen)
        git("commit", "-q", "-m", f"cambia {rel}", cwd=self.origen)
        return self.head(self.origen)

    @staticmethod
    def head(repo):
        return git("rev-parse", "HEAD", cwd=repo).strip()

    def entorno(self):
        env = {k: v for k, v in os.environ.items() if not k.startswith(FUERA)}
        rutas = [os.path.dirname(sys.executable), os.path.dirname(GIT), "/usr/bin", "/bin"]
        env.update(HOME=self.home, PATH=os.pathsep.join(dict.fromkeys(rutas)), AGENTES_SIN_TEMPORIZADOR="1")
        return env

    def bootstrap(self, *args, tuberia=False):
        orden = ["--repo", self.origen, "--dir", self.dir, *args]
        if tuberia:     # como «curl … | bash -s -- <opciones>»: el script llega por la entrada estándar
            with open(BOOTSTRAP, encoding="utf-8") as fh:
                script = fh.read()
            return subprocess.run(["bash", "-s", "--", *orden], input=script, env=self.entorno(), cwd=self.tmp,
                                  capture_output=True, text=True, timeout=300, start_new_session=True)
        return subprocess.run(["bash", BOOTSTRAP, *orden], env=self.entorno(), cwd=self.tmp,
                              stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=300,
                              start_new_session=True)

    def instalar(self, *args):
        r = self.bootstrap("--drive", self.trabajo, "--maquina", "prueba", "--brain-template", "--si", *args)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return r

    def foto(self):
        """Cada archivo del HOME y de la Drive, con su tamaño y su hora: lo que el ensayo no puede cambiar."""
        salida = []
        for raiz in (self.home, self.trabajo):
            for d, carpetas, archivos in os.walk(raiz):
                carpetas.sort()
                for n in sorted(carpetas + archivos):
                    st = os.lstat(os.path.join(d, n))
                    salida.append((os.path.relpath(os.path.join(d, n), self.tmp), st.st_size, st.st_mtime_ns))
        return salida

    def ficha(self):
        return os.path.join(self.trabajo, "Cerebro", "maquinas", "prueba.md")

    def actualizar(self, *args):
        """«agentes actualizar» del clon instalado, como lo lanzarías tú, pero sin terminal: no puede preguntar."""
        return subprocess.run([sys.executable, "-I", os.path.join(self.dir, "bin", "agentes"), "actualizar", *args],
                              env=self.entorno(), cwd=self.tmp, stdin=subprocess.DEVNULL, capture_output=True,
                              text=True, timeout=300, start_new_session=True)

    def con_modulos_falsos(self, *modulos):
        for m in modulos:
            self.commit_en_origen(f"modules/{m}/install.sh", MODULO_FALSO)

    def junto_a_la_conf(self, nombre):
        return os.path.join(os.path.dirname(self.conf), nombre)

    def modulos_log(self, borrar=False):
        """Lo que instalaron los módulos falsos (y, con borrar, se empieza de nuevo)."""
        ruta = os.path.join(self.home, "modulos.log")
        lineas = self.leer(ruta).splitlines() if os.path.exists(ruta) else []
        if borrar and lineas:
            os.remove(ruta)
        return lineas

    def leer(self, ruta):
        with open(ruta, encoding="utf-8") as fh:
            return fh.read()

    # --- Los casos ---

    def test_instala_de_cero_con_un_solo_comando(self):
        self.con_claude()
        r = self.instalar()
        self.assertEqual(self.head(self.dir), self.head(self.origen))
        self.assertEqual(git("symbolic-ref", "--short", "HEAD", cwd=self.dir).strip(), "main")
        self.assertEqual(os.readlink(self.enlace), os.path.join(self.dir, "bin", "agentes"))
        conf = self.leer(self.conf)
        self.assertIn("maquina|prueba\n", conf)
        self.assertIn(f"drive|{self.trabajo}\n", conf)
        self.assertTrue(os.path.isfile(os.path.join(self.trabajo, "Cerebro", "AGENTS.md")))     # --brain-template
        self.assertTrue(os.path.isfile(self.ficha()))                                           # la ficha que faltaba
        reglas = self.leer(os.path.join(self.home, ".claude", "CLAUDE.md"))                     # sincronizar, de verdad
        self.assertIn("«prueba»", reglas)                         # y en la misma pasada ya llevan la ficha
        self.assertIn("agentes sincronizar --ensayo", r.stdout)
        self.assertIn("Instalación:", r.stdout)                                                 # y doctor
        self.assertNotIn("✗ falta la ficha", r.stdout)                        # el fallo de doctor
        self.assertNotIn("✗ agy", r.stdout)                       # C34: sin agy, nada de agy que arreglar
        self.assertNotIn("Traceback", r.stdout + r.stderr)

    def test_por_una_tuberia_como_curl(self):
        # Con «curl … | bash», lo que lanza el script no puede comerse el resto del script por la entrada estándar.
        self.con_claude()
        r = self.bootstrap("--drive", self.trabajo, "--maquina", "prueba", "--brain-template", "--si", tuberia=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(os.readlink(self.enlace), os.path.join(self.dir, "bin", "agentes"))
        self.assertTrue(os.path.isfile(os.path.join(self.home, ".claude", "CLAUDE.md")))
        self.assertIn("Instalación:", r.stdout)

    def test_ensayo_en_una_maquina_vacia_no_cambia_nada(self):
        r = self.bootstrap("--ensayo", "--drive", self.trabajo, "--modulos", "security-audit,skillspector")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(os.listdir(self.home), [])
        self.assertFalse(os.path.exists(self.trabajo))
        self.assertIn(f"clonaría {self.origen} (rama main) en {self.dir}", r.stdout)
        self.assertLess(r.stdout.index("módulo skillspector"), r.stdout.index("módulo security-audit"))

    def test_una_tilde_entre_comillas_es_el_home_y_una_carpeta_que_no_existe_se_dice(self):
        # Un agente suele escribir --drive "~/Proyectos", entre comillas: antes salía una carpeta llamada «~».
        destino = os.path.join(self.home, "Proyectos")
        r = self.bootstrap("--ensayo", "--drive", "~/Proyectos", "--brain-template")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn(f"--drive {destino} --brain-template", r.stdout)
        self.assertNotIn("/~/", r.stdout)
        self.assertIn(f"{destino} no existe; --brain-template la creará", r.stdout)
        os.makedirs(destino)
        r = self.bootstrap("--ensayo", "--drive", "~/Proyectos")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertNotIn("no existe", r.stdout)

    def test_el_ensayo_se_copia_tal_cual_y_no_dice_instalado(self):
        # Lo que imprime el ensayo se puede pegar en una terminal: lo que lleva espacios, entre comillas.
        trabajo = os.path.join(self.tmp, "Mi Drive")
        r = self.bootstrap("--ensayo", "--drive", trabajo, "--sin-agy", "Iglesia,Cliente Ana")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn(f"--drive '{trabajo}'", r.stdout)
        self.assertIn("--sin-agy 'Iglesia,Cliente Ana'", r.stdout)
        self.instalar()
        r = self.bootstrap("--ensayo", "--drive", self.trabajo)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertNotIn("instalado", r.stdout.splitlines()[-1])
        self.assertNotIn("rellenaría el Cerebro", r.stdout)       # sin --brain-template no lo rellena

    def test_repetir_pone_al_dia_el_clon_y_no_toca_la_configuracion(self):
        self.instalar()
        conf = self.leer(self.conf)
        antes = self.head(self.dir)
        nuevo = self.commit_en_origen("NUEVO.md", "algo nuevo\n")
        # El ensayo dice que lo pondría al día, y no cambia nada: ni el clon ni el HOME.
        foto = self.foto()
        r = self.bootstrap("--ensayo")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn(f"pondría al día {self.dir} ({antes[:7]} → {nuevo[:7]})", r.stdout)
        self.assertEqual(self.head(self.dir), antes)
        self.assertEqual(self.foto(), foto)
        # De verdad: avance rápido hasta el commit nuevo, y la configuración de la máquina, como estaba.
        r = self.bootstrap("--si", "--maquina", "otra")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(self.head(self.dir), nuevo)
        self.assertEqual(self.leer(self.conf), conf)
        self.assertIn("--maquina no se aplica", r.stdout)
        self.assertEqual(os.readlink(self.enlace), os.path.join(self.dir, "bin", "agentes"))

    def test_elige_los_agentes_al_instalar_y_no_los_cambia_al_repetir(self):
        r = self.instalar("--agentes", "claude,agy", "--solo-encargos", "agy", "--sin-agy", "Cliente A,Cliente B")
        conf = self.leer(self.conf)
        for linea in ("agentes|claude,agy\n", "solo_encargos|agy\n", "sin_agy|Cliente A,Cliente B\n"):
            self.assertIn(linea, conf)
        self.assertNotIn("Traceback", r.stdout + r.stderr)
        r = self.bootstrap("--si", "--agentes", "claude")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(self.leer(self.conf), conf)
        self.assertIn("--agentes, --solo-encargos y --sin-agy no se aplican", r.stdout)

    def test_una_combinacion_de_agentes_que_no_casa_para_sin_escribir_la_conf(self):
        r = self.bootstrap("--drive", self.trabajo, "--agentes", "agy", "--solo-encargos", "agy", "--si")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("necesita «claude»", r.stderr)
        self.assertIn("agentes init falló", r.stderr)
        self.assertFalse(os.path.exists(self.conf))

    def test_la_ficha_se_escribe_solo_si_falta(self):
        self.instalar()
        # Si ya está, se queda como está: las notas a mano y el bloque generado.
        with open(self.ficha(), "a", encoding="utf-8") as fh:
            fh.write("- Una nota a mano.\n")
        ficha = self.leer(self.ficha())
        self.assertEqual(self.instalar().returncode, 0)
        self.assertEqual(self.leer(self.ficha()), ficha)
        # Si falta, el ensayo dice que la escribiría y no la escribe; la instalación, sí.
        os.remove(self.ficha())
        r = self.bootstrap("--ensayo")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn(f"escribiría la ficha de esta máquina: {self.ficha()}", r.stdout)
        self.assertFalse(os.path.exists(self.ficha()))
        self.instalar()
        self.assertTrue(os.path.isfile(self.ficha()))

    def test_no_toca_un_clon_con_cambios_sin_guardar(self):
        self.instalar()
        antes = self.head(self.dir)
        readme = os.path.join(self.dir, "README.md")
        apoyo.escribir(readme, "mis cambios\n")
        self.commit_en_origen("NUEVO.md", "algo nuevo\n")
        r = self.bootstrap("--si")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("cambios sin guardar", r.stderr)
        self.assertEqual(self.head(self.dir), antes)
        self.assertEqual(self.leer(readme), "mis cambios\n")

    def test_no_toca_un_clon_en_otra_rama(self):
        self.instalar()
        git("switch", "-q", "-c", "mi-rama", cwd=self.dir)
        self.commit_en_origen("NUEVO.md", "algo nuevo\n")
        r = self.bootstrap("--si")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("está en «mi-rama», no en «main»", r.stderr)
        self.assertEqual(git("symbolic-ref", "--short", "HEAD", cwd=self.dir).strip(), "mi-rama")
        self.assertFalse(os.path.exists(os.path.join(self.dir, "NUEVO.md")))

    def test_un_modulo_que_no_existe_para_antes_de_instalar_nada(self):
        r = self.bootstrap("--drive", self.trabajo, "--modulos", "skillspector,no-existe", "--si")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("no hay módulo «no-existe»", r.stderr)
        self.assertFalse(os.path.lexists(self.enlace))
        self.assertFalse(os.path.exists(self.conf))

    def test_los_modulos_van_en_orden_y_rutas_jump_sin_preguntar(self):
        for m in ("skillspector", "security-audit", "rutas-jump"):
            self.commit_en_origen(f"modules/{m}/install.sh", MODULO_FALSO)
        self.instalar("--modulos", "security-audit,rutas-jump,skillspector,rutas-jump")
        self.assertEqual(self.leer(os.path.join(self.home, "modulos.log")).splitlines(),
                         [f"rutas-jump --yes --reiniciar --base {self.trabajo}", "skillspector", "security-audit"])

    def test_apunta_los_modulos_y_al_repetir_los_vuelve_a_instalar(self):
        self.con_modulos_falsos("rutas-jump", "skillspector")
        self.instalar("--modulos", "skillspector,rutas-jump")
        apuntados = [m for m in self.leer(self.junto_a_la_conf("modulos")).splitlines() if not m.startswith("#")]
        self.assertEqual(apuntados, ["rutas-jump", "skillspector"])
        self.assertEqual(self.leer(self.junto_a_la_conf("instalado")).strip(), self.head(self.dir))
        self.modulos_log(borrar=True)
        self.instalar()                                         # sin --modulos: los que tiene la máquina
        self.assertEqual(self.modulos_log(), [f"rutas-jump --yes --reiniciar --base {self.trabajo}", "skillspector"])

    def test_con_rutas_jump_acaba_con_el_enlace_de_su_extension(self):
        # La extensión de Chrome la instala la persona, porque la tienda pide su clic: el instalador le dice dónde, al
        # final, después de doctor, y solo si instaló rutas-jump, que es con quien habla. Ni en el ensayo ni al
        # actualizar.
        self.con_modulos_falsos("rutas-jump", "skillspector")
        sin = self.instalar("--modulos", "skillspector")
        self.assertNotIn(TIENDA_EXTENSION, sin.stdout + sin.stderr)
        ensayo = self.bootstrap("--ensayo", "--drive", self.trabajo, "--modulos", "rutas-jump")
        self.assertNotIn(TIENDA_EXTENSION, ensayo.stdout + ensayo.stderr)
        con = self.instalar("--modulos", "rutas-jump")
        self.assertGreater(con.stdout.rfind(TIENDA_EXTENSION), con.stdout.rfind("→ agentes doctor"), con.stdout[-800:])
        self.commit_en_origen("NUEVO.md", "algo nuevo\n")
        r = self.actualizar("--si")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertNotIn(TIENDA_EXTENSION, r.stdout + r.stderr)

    def test_un_modulo_apuntado_que_ya_no_existe_se_salta(self):
        self.con_modulos_falsos("rutas-jump")
        apoyo.escribir(self.junto_a_la_conf("modulos"), "# a mano\nya-no-existe\nrutas-jump\n")
        r = self.instalar()
        self.assertIn("el módulo «ya-no-existe», apuntado en", r.stdout)
        self.assertEqual(self.modulos_log(), [f"rutas-jump --yes --reiniciar --base {self.trabajo}"])

    def test_actualizar_trae_lo_nuevo_y_repite_la_instalacion_con_sus_modulos(self):
        self.con_modulos_falsos("rutas-jump")
        self.instalar("--modulos", "rutas-jump")
        self.modulos_log(borrar=True)
        antes = self.head(self.dir)
        nuevo = self.commit_en_origen("NUEVO.md", "algo nuevo\n")
        r = self.actualizar("--si")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(self.head(self.dir), nuevo)
        self.assertIn(f"({antes[:7]} → {nuevo[:7]})", r.stdout)
        self.assertIn("  - cambia NUEVO.md\n", r.stdout)                   # lo que cambia
        self.assertEqual(self.modulos_log(), ["rutas-jump --yes --reiniciar"])
        self.assertEqual(self.leer(self.junto_a_la_conf("instalado")).strip(), nuevo)
        self.assertIn("Instalación:", r.stdout)                             # y doctor
        self.assertNotIn("para ponerlo al día más adelante", r.stdout)      # eso, solo al instalar
        self.assertNotIn("Traceback", r.stdout + r.stderr)

    def test_actualizar_sin_nada_nuevo_no_hace_nada(self):
        self.con_modulos_falsos("rutas-jump")
        r = self.instalar("--modulos", "rutas-jump")
        self.assertIn("para ponerlo al día más adelante: agentes actualizar", r.stdout)
        self.modulos_log(borrar=True)
        r = self.actualizar()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("ya está al día: no hay nada que hacer", r.stdout)
        self.assertEqual(self.modulos_log(), [])

    def test_actualizar_termina_una_instalacion_a_medias(self):
        self.con_modulos_falsos("rutas-jump")
        self.instalar("--modulos", "rutas-jump")
        os.remove(self.junto_a_la_conf("instalado"))      # como si la última vez se hubiera parado en un módulo
        self.modulos_log(borrar=True)
        r = self.actualizar("--si")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("su instalación no consta como terminada: la repito", r.stdout)
        self.assertEqual(self.modulos_log(), ["rutas-jump --yes --reiniciar"])
        self.assertEqual(self.leer(self.junto_a_la_conf("instalado")).strip(), self.head(self.dir))

    def test_actualizar_con_modulos_los_instala_y_los_apunta(self):
        self.con_modulos_falsos("skillspector")
        r = self.instalar()
        self.assertNotIn("instalaría el módulo", r.stdout)
        r = self.actualizar("--modulos", "skillspector")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("ya está al día: instalo los módulos que pides", r.stdout)
        self.assertEqual(self.modulos_log(), ["skillspector"])
        self.assertIn("\nskillspector\n", self.leer(self.junto_a_la_conf("modulos")))

    def test_actualizar_en_ensayo_no_cambia_nada(self):
        self.instalar()
        r = self.actualizar("--ensayo")   # también deja los .pyc de Python, para que la foto de abajo no los cuente
        self.assertIn("ya está al día: no haría nada", r.stdout)
        antes = self.head(self.dir)
        nuevo = self.commit_en_origen("NUEVO.md", "algo nuevo\n")
        foto = self.foto()
        r = self.actualizar("--ensayo")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn(f"pondría al día {self.dir} ({antes[:7]} → {nuevo[:7]})", r.stdout)
        self.assertIn("ensayo: no cambio nada", r.stdout)
        self.assertEqual(self.head(self.dir), antes)
        self.assertEqual(self.foto(), foto)

    def test_actualizar_no_toca_un_clon_que_se_ha_separado(self):
        # Como un clon que se quedó con una historia que GitHub ya no tiene (la reescrita al publicar el repo).
        self.instalar()
        antes = self.head(self.dir)
        git("checkout", "-q", "--orphan", "nueva", cwd=self.origen)
        git("commit", "-q", "-m", "historia nueva", cwd=self.origen)
        git("branch", "-D", "main", cwd=self.origen)
        git("branch", "-m", "main", cwd=self.origen)
        r = self.actualizar("--si")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("se han separado", r.stderr)
        self.assertEqual(self.head(self.dir), antes)

    def test_actualizar_no_toca_un_clon_con_cambios_sin_guardar(self):
        self.instalar()
        antes = self.head(self.dir)
        readme = os.path.join(self.dir, "README.md")
        apoyo.escribir(readme, "mis cambios\n")
        self.commit_en_origen("NUEVO.md", "algo nuevo\n")
        r = self.actualizar("--si")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("cambios sin guardar", r.stderr)
        self.assertEqual(self.head(self.dir), antes)
        self.assertEqual(self.leer(readme), "mis cambios\n")

    def test_actualizar_sin_clon_dice_como_ponerlo_al_dia(self):
        # Instalado con pip o pipx no hay clon que poner al día: lo dice, con su orden.
        self.instalar()
        paquete = os.path.join(self.tmp, "paquete")
        shutil.copytree(self.dir, paquete, symlinks=True, ignore=shutil.ignore_patterns(".git"))
        r = subprocess.run([sys.executable, "-I", os.path.join(paquete, "bin", "agentes"), "actualizar"],
                           env=self.entorno(), cwd=self.tmp, stdin=subprocess.DEVNULL, capture_output=True,
                           text=True, timeout=60, start_new_session=True)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("pipx upgrade harness-jump", r.stderr)

    def test_sin_terminal_ni_si_no_escribe_las_reglas_de_los_agentes(self):
        self.con_claude()
        r = self.bootstrap("--drive", self.trabajo, "--maquina", "prueba", "--brain-template")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("~/.claude/CLAUDE.md cambiaría", r.stdout)          # el ensayo, sí
        self.assertIn("no hay terminal para preguntarte", r.stdout)
        self.assertFalse(os.path.exists(os.path.join(self.home, ".claude", "CLAUDE.md")))
        self.assertTrue(os.path.islink(self.enlace))                        # lo demás, hecho

    def test_sin_cerebro_lo_explica_y_sigue_con_doctor(self):
        # Sin --brain-template y sin Cerebro, sincronizar no tiene reglas comunes que repartir: el bootstrap lo dice,
        # no escribe nada en los agentes, y lo demás queda hecho.
        self.con_claude()
        r = self.bootstrap("--drive", self.trabajo, "--maquina", "prueba", "--si")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("repite con --brain-template", r.stdout)
        self.assertNotIn("\n→ agentes sincronizar\n", "\n" + r.stdout)     # el paso, no el remedio de doctor
        self.assertFalse(os.path.exists(os.path.join(self.home, ".claude", "CLAUDE.md")))
        self.assertTrue(os.path.islink(self.enlace))
        self.assertIn("Instalación:", r.stdout)

    def test_un_repo_que_no_se_clona_no_enseña_el_token_y_sugiere_gh(self):
        # 127.0.0.1:9 rechaza la conexión al momento: sin red de verdad. El «usuario:token@» de la URL no sale.
        r = subprocess.run(["bash", BOOTSTRAP, "--repo", "https://yo:token-secreto@127.0.0.1:9/harness-jump.git",
                            "--dir", self.dir, "--si"], env=self.entorno(), cwd=self.tmp, stdin=subprocess.DEVNULL,
                           capture_output=True, text=True, timeout=60, start_new_session=True)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("no puedo clonar https://127.0.0.1:9/harness-jump.git (si el repo es privado, repite con --gh)",
                      r.stderr)
        self.assertNotIn("✗ no puedo clonar https://yo:", r.stderr)
        self.assertFalse(os.path.lexists(self.enlace))

    def test_opciones_mal_dadas(self):
        for args, error in ((["--no-existe"], "no conozco «--no-existe»"),
                            (["--modulos"], "--modulos necesita un valor"),
                            (["--agentes"], "--agentes necesita un valor"),
                            (["--sin-agy", ""], "--sin-agy necesita un valor"),
                            (["--dir", ""], "--dir necesita un valor")):
            r = subprocess.run(["bash", BOOTSTRAP, *args], env=self.entorno(), cwd=self.tmp,
                               stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=60,
                               start_new_session=True)
            self.assertNotEqual(r.returncode, 0, args)
            self.assertIn(error, r.stderr)
        self.assertEqual(os.listdir(self.home), [])


if __name__ == "__main__":
    unittest.main()
