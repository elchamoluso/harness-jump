"""«sin_agy|…» (RGPD): los proyectos con los que agy no trabaja en una máquina (la Mac: Organization y los clientes)."""

import io
import json
import os
import sys
import unittest
from contextlib import redirect_stderr
from unittest import mock

from apoyo import Entorno, escribir
from agentes import cortafuegos, doctor, hook, instalar, maquina, sin_agy

VETADOS = "sin_agy|Organization,ClientBeta"


class Base(Entorno):
    def setUp(self):
        super().setUp()
        os.environ["AGENTES_GEMINI_DIR"] = os.path.join(self.home, ".gemini")
        os.environ["AGY_PLUGIN_CONFIG_DIR"] = os.path.join(self.home, ".config", "agy-plugin")
        escribir(self.u("Cerebro", "AGENTS.md"), "# Cerebro\n")
        escribir(self.u("Cerebro", "proyectos.json"), json.dumps({"locales": [
            {"patron": "dev/org-*", "proyecto": "Organization"},
            {"patron": "dev/clientbeta-app", "proyecto": "ClientBeta"},
            {"patron": "dev/workspace-*", "proyecto": "Workspace"}]}))
        self.dev = os.path.join(self.home, "dev")
        self.org = os.path.join(self.dev, "org-web")
        self.beta = os.path.join(self.dev, "clientbeta-app")
        self.mio = os.path.join(self.dev, "personal")
        for d in (self.org, os.path.join(self.org, "sub"), self.beta, self.mio):
            os.makedirs(d, exist_ok=True)
        os.symlink(os.path.join(self.org, "sub"), os.path.join(self.mio, "enlace"))

    def conf(self, *lineas):
        with open(os.environ["AGENTES_MAQUINA_CONF"], "a", encoding="utf-8") as fh:
            fh.write("".join(linea + "\n" for linea in lineas))
        return maquina.cargar()


class Vetadas(Base):
    def test_que_carpetas_son(self):
        v = sin_agy.Vetadas(self.conf(VETADOS))
        self.assertEqual(v.de(os.path.join(self.org, "a", "b")), "Organization")
        self.assertEqual(v.de(self.beta), "ClientBeta")
        self.assertEqual(v.de(os.path.join(self.dev, "org-nuevo")), "Organization")     # aún no existe: el patrón
        self.assertEqual(v.de(self.u("Organization", "02-teams")), "Organization")    # la Unidad de la Drive
        self.assertEqual(v.de(os.path.join(self.mio, "enlace", "..")), "Organization")   # enlace/.. no es «.»
        self.assertIsNone(v.de(self.mio))
        self.assertIsNone(v.de(self.u("Workspace", "x")))
        self.assertEqual(v.contiene(self.dev), "Organization")
        self.assertEqual(v.contiene(self.home), "Organization")
        self.assertIsNone(v.contiene(self.org))                                          # es suya, no la contiene
        self.assertIsNone(v.contiene(self.mio))

    def test_otro_montaje_de_la_drive(self):
        otro = os.path.join(self.home, "Library", "CloudStorage", "GoogleDrive-otra@x.pt", "Discos partilhados")
        os.makedirs(os.path.join(otro, "ClientBeta"))
        v = sin_agy.Vetadas(self.conf(VETADOS))
        self.assertEqual(v.de(os.path.join(otro, "ClientBeta", "a")), "ClientBeta")
        self.assertEqual(v.contiene(otro), "ClientBeta")
        self.assertEqual(v.de(os.path.join(otro, "Organization", "x")), "Organization")   # aún no estaba

    def test_sin_la_directiva_no_hay_nada(self):
        v = sin_agy.Vetadas(self.conf())
        self.assertFalse(v)
        self.assertIsNone(v.de(self.org))

    def test_sin_el_mapa_del_cerebro_no_se_sabe(self):
        os.remove(self.u("Cerebro", "proyectos.json"))            # se quedaría con la copia del kit, incompleta
        with self.assertRaises(sin_agy.ErrorSinMapa):
            sin_agy.Vetadas(self.conf(VETADOS))

    def test_la_puerta(self):
        self.conf(VETADOS)
        limpia = os.path.join(self.dev, "limpia")
        os.makedirs(os.path.join(limpia, "src"))
        err = io.StringIO()
        with redirect_stderr(err):
            self.assertEqual(sin_agy.puerta(["agy", limpia]), 0)
            self.assertEqual(sin_agy.puerta(["agy", limpia, os.path.join(self.org, "x")]), 1)
            self.assertEqual(sin_agy.puerta(["agy", self.dev]), 1)
            self.assertEqual(sin_agy.puerta(["codex", limpia]), 2)
            os.remove(self.u("Cerebro", "proyectos.json"))
            self.assertEqual(sin_agy.puerta(["agy", limpia]), 2)
        self.assertIn("«Organization»", err.getvalue())

    def test_la_puerta_busca_enlaces_dentro(self):
        self.conf(VETADOS)
        hondo = os.path.join(self.dev, "con-enlace", "a", "b")
        os.makedirs(hondo)
        os.symlink(self.dev, os.path.join(hondo, "arriba"))                # uno a ~/dev, que las contiene
        err = io.StringIO()
        with redirect_stderr(err), mock.patch.dict(os.environ, {"AGY_GATE_ACTION": "exec"}):
            self.assertEqual(sin_agy.puerta(["agy", self.mio]), 1)                     # mio/enlace → Organization
            self.assertEqual(sin_agy.puerta(["agy", os.path.join(self.dev, "con-enlace")]), 1)
        self.assertIn("enlace", err.getvalue())
        with redirect_stderr(io.StringIO()), mock.patch.dict(os.environ, {"AGY_GATE_ACTION": "ask"}):
            self.assertEqual(sin_agy.puerta(["agy", self.mio]), 0)                     # una pregunta, sin herramientas
        with redirect_stderr(io.StringIO()) as e, mock.patch.object(sin_agy, "MAX_ENTRADAS", 1):
            for n in range(1200):
                open(os.path.join(self.dev, "con-enlace", f"f{n}"), "w").close()
            self.assertEqual(sin_agy.puerta(["agy", os.path.join(self.dev, "con-enlace")]), 2)
        self.assertIn("demasiado grande", e.getvalue())

    def test_que_ordenes_miran_dentro(self):
        si = ("rg x", "grep -rn x", "grep -R x", "grep --recursive x", "find .", "cp -a a b", "cp -R a b", "tar czf a",
              "ls -laR", "du -sh")
        no = ("ls -la", "grep x a", "cp a b", "cat a", "git status")
        for linea in si:
            self.assertTrue(sin_agy.recursiva(linea.split()), linea)
        for linea in no:
            self.assertFalse(sin_agy.recursiva(linea.split()), linea)


class Cortafuegos(Base):
    def setUp(self):
        super().setUp()
        self.conf(VETADOS)
        self.vetadas = sin_agy.Vetadas(maquina.cargar())
        self.enc = {"trabajo": "t1", "raices": [self.mio], "cwd": self.mio, "aprobar": "ordenes", "tmp": False}

    def decide(self, nombre, enc=None, **args):
        return cortafuegos.por_sin_agy(self.vetadas, nombre, args, enc or self.enc)

    def orden(self, linea, **mas):
        return self.decide("run_command", CommandLine=linea, **mas)

    def test_lo_del_encargo(self):
        for enc in ({**self.enc, "cwd": self.org}, {**self.enc, "raices": [self.dev]},
                    {**self.enc, "cwd": self.dev}, {**self.enc, "raices": [self.mio, self.beta]}):
            r = cortafuegos.por_sin_agy(self.vetadas, "read_file", {"Path": "a"}, enc)
            self.assertEqual(r[0], "deny", enc)
            self.assertIn("esta sesión es de una de sus carpetas", r[1])
        self.assertIsNone(self.decide("read_file", Path="a"))

    def test_las_herramientas(self):
        no = [("read_file", {"Path": os.path.join(self.org, "README.md")}),
              ("view_file", {"AbsolutePath": f"file://{self.beta}/a"}),
              ("list_dir", {"DirectoryPath": "../org-web"}),
              ("grep_search", {"SearchPath": self.dev, "Query": "x"}),
              ("find_by_name", {"SearchDirectory": "~/dev"}),
              ("write_file", {"Path": os.path.join(self.mio, "enlace", "x.md"), "Content": "x"}),
              ("grep_search", {"SearchPath": ".", "Query": "x"}),            # mio/enlace → Organization: la seguiría
              ("run_command", {"CommandLine": "ls", "Cwd": self.dev})]
        for nombre, args in no:
            r = self.decide(nombre, **args)
            self.assertEqual(r and r[0], "deny", (nombre, args))
        si = [("read_file", {"Path": os.path.join(self.mio, "a")}),
              ("list_dir", {"DirectoryPath": self.dev}),                     # los nombres, no lo de dentro
              ("write_file", {"Path": "nota.md", "Content": f"ver {self.org}"}),   # el contenido no es una ruta
              ("grep_search", {"SearchPath": "src", "Query": "org-web"})]
        os.makedirs(os.path.join(self.mio, "src"), exist_ok=True)
        for nombre, args in si:
            self.assertIsNone(self.decide(nombre, **args), (nombre, args))

    def test_nombres_sueltos_comodines_llaves_y_variables(self):
        os.makedirs(os.path.join(self.mio, "src"))
        open(os.path.join(self.mio, "src", "a.md"), "w").close()
        limpia = os.path.join(self.dev, "limpia")
        os.makedirs(limpia)
        open(os.path.join(limpia, "a.md"), "w").close()
        en_limpia = {**self.enc, "raices": [limpia], "cwd": limpia}
        for linea in ("rg secreto enlace", "cat enlace/../a", "cat ~/dev/*/README.md", "ls ~/dev/o*", "ls -R ~/d*",
                      "cat ~/dev/{org-web,x}/a", "cat ~/dev/{x,org-web/sub}", "X=dev; cat ~/$X/org-web/a",
                      "cat ~/${X}/a", "cat $(pwd)/../org-web/a", "cat */../x", "rg x *", "cat ~/dev/[o]rg*/a",
                      "cat ~/dev/org-?eb/a", "cat $PWD/enlace/x", "cp -a ~/dev/** /tmp/x"):
            r = self.orden(linea)
            self.assertEqual(r and r[0], "deny", linea)
        for linea in ("ls ~/d*", "ls ~/dev/p*", "cat src/*.md", "cat {a,b}.txt", "cat $F", "grep x ~/.config/$X/a",
                      "echo enlace-no", "grep 'a*b' src/a.md"):
            self.assertIsNone(self.orden(linea), linea)
        for linea in ("rg x *", "cat *.md", "ls ../l*"):
            self.assertIsNone(cortafuegos.por_sin_agy(self.vetadas, "run_command", {"CommandLine": linea}, en_limpia),
                              linea)
        self.assertEqual(self.decide("read_file", Path="enlace")[0], "deny")
        self.assertEqual(self.decide("view_file", AbsolutePath=os.path.join(self.dev, "*", "README.md"))[0], "deny")

    @unittest.skipUnless(sys.platform == "darwin", "solo donde el disco no distingue mayúsculas (la Mac)")
    def test_mayusculas_en_la_mac(self):
        for linea in ("cat ~/dev/ORG-WEB/README.md", "cat ~/DEV/Clientbeta-App/a", "ls ~/dev/ORG*"):
            r = self.orden(linea)
            self.assertEqual(r and r[0], "deny", linea)
        self.assertEqual(self.decide("read_file", Path=os.path.join(self.dev, "Org-Web", "a"))[0], "deny")
        self.assertEqual(self.vetadas.de(os.path.join(self.dev, "ORG-NUEVO")), "Organization")   # por el patrón

    def test_las_ordenes(self):
        for linea in (f"cat {self.org}/README.md", "cat ../org-web/a", "rg secreto ~/dev",
                      "grep -rn x $HOME/dev", "cd .. && ls", "cd ~/dev/clientbeta-app", "tar czf /tmp/a.tgz ..",
                      f"git -C {self.beta} log", "cat enlace/../a", f"sed -n 1p --file={self.org}/x",
                      "ls ~/dev/org-web/*", "cp -a ~/dev /tmp/copia"):
            r = self.orden(linea)
            self.assertEqual(r and r[0], "deny", linea)
        for linea in ("ls ~/dev", "git status", "rg x .", "cat a.txt", "ls ..", "echo org-web"):
            self.assertIsNone(self.orden(linea), linea)

    def test_el_hook_entero(self):
        proc = os.path.join(self.tmp, "proc")

        def proceso(pid, ppid, *argv, cwd=None):
            os.makedirs(os.path.join(proc, str(pid)))
            with open(os.path.join(proc, str(pid), "cmdline"), "wb") as fh:
                fh.write(b"\0".join(a.encode() for a in argv) + b"\0")
            with open(os.path.join(proc, str(pid), "stat"), "w", encoding="utf-8") as fh:
                fh.write(f"{pid} (x) S {ppid} 1 1 0\n")
            if cwd:
                os.symlink(cwd, os.path.join(proc, str(pid), "cwd"))
        proceso(30, 20, "/bin/sh", "-c", "agentes cortafuegos agy")
        proceso(20, 1, "agy", cwd=self.org)                           # agy a secas, en Organization
        proceso(31, 21, "/bin/sh", "-c", "agentes cortafuegos agy")
        proceso(21, 1, "agy", cwd=self.mio)

        def hook_(pid, nombre, **args):
            salida = cortafuegos.principal(json.dumps({"toolCall": {"name": nombre, "args": args}}), pid, proc)
            return json.loads(salida) if salida else None
        self.assertEqual(hook_(30, "read_file", Path="a")["decision"], "deny")
        self.assertIsNone(hook_(31, "read_file", Path="a"))
        self.assertEqual(hook_(31, "read_file", Path=os.path.join(self.beta, "a"))["decision"], "deny")
        os.remove(self.u("Cerebro", "proyectos.json"))                # sin el mapa: tampoco fuera de un encargo
        self.assertEqual(hook_(31, "read_file", Path="a")["reason"], cortafuegos.POR_QUE_FALLO)


class HookEInstalar(Base):
    def test_el_hook_de_inicio_no_da_su_contexto(self):
        escribir(os.path.join(self.org, "AGENTS.md"), "# Reglas de Organization con datos\n")
        self.conf(VETADOS)
        salida = json.loads(hook.principal("agy", json.dumps({"workspacePaths": [f"file://{self.org}"]})))
        pasos = [p["systemMessage"]["systemMessage"] for p in salida["injectSteps"]]
        self.assertEqual(len(pasos), 1)
        self.assertIn("RGPD: en esta máquina agy no trabaja con «Organization»", pasos[0])
        self.assertNotIn("Reglas de Organization", pasos[0])
        normal = json.loads(hook.principal("agy", json.dumps({"workspacePaths": [self.mio]})))
        self.assertNotIn("RGPD", normal["injectSteps"][0]["systemMessage"]["systemMessage"])
        claude = hook.principal("claude", json.dumps({"cwd": self.org}))            # a Claude no le toca
        self.assertNotIn("RGPD", claude)
        os.remove(self.u("Cerebro", "proyectos.json"))
        salida = json.loads(hook.principal("agy", json.dumps({"workspacePaths": [self.mio]})))
        self.assertIn("No puedo comprobar", salida["injectSteps"][0]["systemMessage"]["systemMessage"])

    def test_el_doctor(self):
        m = self.conf("agentes|claude,agy", VETADOS)
        salida, _ = doctor.texto(doctor.comprobar(m))
        self.assertIn("✓ agy: RGPD, nada con Organization, ClientBeta (sin_agy)", salida)
        self.assertIn("✗ plugin agy: le falta la puerta de sin_agy", salida)
        os.remove(self.u("Cerebro", "proyectos.json"))
        salida, _ = doctor.texto(doctor.comprobar(m))
        self.assertIn("✗ agy: RGPD (sin_agy), sin saber qué carpetas son", salida)

    def test_la_puerta_del_plugin(self):
        ruta = os.path.join(os.environ["AGY_PLUGIN_CONFIG_DIR"], "gate.json")
        m = self.conf("agentes|claude,agy", "solo_encargos|agy", VETADOS)
        cambio = instalar.puerta_plugin_agy(m)
        cambio[2]()
        with open(ruta, encoding="utf-8") as fh:
            datos = json.load(fh)
        self.assertEqual(datos["command"][1:], ["puerta", "agy"])
        self.assertTrue(os.path.isabs(datos["command"][0]))
        self.assertIsNone(instalar.puerta_plugin_agy(m))
        self.assertIn(ruta, [r for _, r, _ in instalar.planear(m)] + [ruta])
        sin = maquina.cargar()
        sin.sin_agy = ()
        instalar.puerta_plugin_agy(sin)[2]()                          # sin la directiva, se quita la del kit
        self.assertFalse(os.path.exists(ruta))
        escribir(ruta, json.dumps({"command": ["otra"]}))
        self.assertIsNone(instalar.puerta_plugin_agy(sin))            # la de otro, sin la directiva, se queda
        with self.assertRaises(RuntimeError):
            instalar.puerta_plugin_agy(m)[2]()                        # y con ella, no se pisa


class CarpetasYEnlaces(Base):
    """La 2.ª ronda del codex review: los cd de la línea, los destinos de ln y los enlaces que se siguen."""

    def setUp(self):
        super().setUp()
        self.conf(VETADOS)
        self.vetadas = sin_agy.Vetadas(maquina.cargar())
        os.makedirs(os.path.join(self.mio, "src"), exist_ok=True)
        self.limpia = os.path.join(self.dev, "limpia")
        os.makedirs(os.path.join(self.limpia, "src"))
        self.mid = os.path.join(self.tmp, "mid")                       # fuera de ~/dev
        os.makedirs(self.mid)

    def orden(self, linea, carpeta=None):
        carpeta = carpeta or self.mio
        enc = {"trabajo": "t1", "raices": [carpeta], "cwd": carpeta, "aprobar": "ordenes", "tmp": False}
        return cortafuegos.por_sin_agy(self.vetadas, "run_command", {"CommandLine": linea}, enc)

    def test_los_cd_de_la_linea(self):
        for linea in ("cd src && cat ../../org-web/README.md", "(cd src; cat ../../clientbeta-app/a)",
                      "pushd src; cat ../../org-web/a; popd", "cd $X && ls", "cd - && ls", "cd", "cd ..",
                      "cd src/.. && cd .. && ls", "git -C src diff --no-index ../../org-web/a b",
                      "env -C src cat ../../org-web/a", "tar -C .. -czf /tmp/x.tgz org-web",
                      "make -C$X", "git --git-dir=$X log"):
            r = self.orden(linea)
            self.assertEqual(r and r[0], "deny", linea)
        self.assertIn("no se sabe adónde llega", self.orden("cd $X && ls")[1])
        for linea in ("cd src && cat ../a", "cd src && ls", "git -C src log", "tar -C src -czf /tmp/x.tgz ."):
            self.assertIsNone(self.orden(linea), linea)
        # Las carpetas se acumulan (un cd puede fallar): si «cd src» fallara, «cd ..» iría a ~/dev.
        self.assertEqual(self.orden("cd src; cd ..; ls")[0], "deny")

    def test_los_destinos_de_ln(self):
        for linea in ("ln -s ~/dev e2", "ln -s ../.. e2", "ln -s ../../org-web src/e2", "ln -s / raiz",
                      "cd src && ln -s ../.. e", "ln -sf ~/dev/clientbeta-app/a b"):
            r = self.orden(linea)
            self.assertEqual(r and r[0], "deny", linea)
        for linea in ("ln -s a.md b.md", "ln -s src/a.md b.md", "ln -s ../a.md src/b.md"):
            self.assertIsNone(self.orden(linea), linea)

    def test_los_destinos_de_las_opciones_como_un_cd(self):
        """La 4.ª ronda: «env -C dir rg x» recorre dir igual que «cd dir; rg x». Si dir es una de sus carpetas o las
        contiene, se niega igual que el cd (antes se tomaba como base sin mirarla)."""
        for linea in (f"env -C {self.dev} rg SECRET", "env -C .. rg SECRET", f"git -C {self.dev} grep SECRET",
                      f"make -C {self.dev}", f"tar -C {self.dev} -czf /tmp/x.tgz .", f"env -C {self.org} ls",
                      f"cd {self.dev}; rg SECRET"):
            r = self.orden(linea)
            self.assertEqual(r and r[0], "deny", linea)
        for linea in ("env -C src rg SECRET", "git -C src log", f"env -C {self.limpia} rg SECRET"):
            self.assertIsNone(self.orden(linea), linea)

    def test_las_ordenes_que_siguen_enlaces(self):
        siguen = ("rg -L x .", "grep -R x .", "find -L . -name y", "zip -r /tmp/o.zip .", "cp -RL . /tmp/x",
                  "tar -czhf /tmp/x.tgz .", "rsync -aL . /tmp/x", "rg --follow x src", "7z a /tmp/x.7z .")
        no_siguen = ("rg x .", "zip -ry /tmp/o.zip .", "find . -name y", "cp -R . /tmp/x", "tar -czf /tmp/x.tgz .")
        for linea in siguen + no_siguen:                                 # sin enlaces: todo pasa
            self.assertIsNone(self.orden(linea, self.limpia), linea)
        os.symlink(self.mid, os.path.join(self.limpia, "src", "a"))     # limpia/src/a → mid, mid/b → Organization
        os.symlink(self.org, os.path.join(self.mid, "b"))
        for linea in siguen:
            r = self.orden(linea, self.limpia)
            self.assertEqual(r and r[0], "deny", linea)
        for linea in no_siguen:
            self.assertIsNone(self.orden(linea, self.limpia), linea)
        enc = {"trabajo": "t1", "raices": [self.limpia], "cwd": self.limpia, "aprobar": "ordenes", "tmp": False}
        r = cortafuegos.por_sin_agy(self.vetadas, "grep_search", {"SearchPath": "src", "Query": "x"}, enc)
        self.assertEqual(r[0], "deny")

    def test_el_patron_no_es_una_ruta(self):
        """La 3.ª ronda: en rg, grep -r, ag, ack y fd, el primer argumento suelto es el patrón; sin una ruta detrás,
        recorren la carpeta actual, aunque el patrón se llame como una de sus carpetas («rg -L src»)."""
        os.symlink(self.mid, os.path.join(self.limpia, "a"))           # limpia/a → mid, fuera de src
        os.symlink(self.org, os.path.join(self.mid, "b"))
        for linea in ("rg -L src", "rg -L -g '*.py' src", "rg -Le src", "rg -L -- src", "rg --follow --hidden src",
                      "grep -R src", "grep -R --include x.py src", "ag -f src", "fd -L src", "fd -L -x cat {} a b"):
            r = self.orden(linea, self.limpia)
            self.assertEqual(r and r[0], "deny", linea)
        for linea in ("rg -L x src", "rg -L -e src src", "grep -R -e x src", "rg -L -g '*.py' x src",
                      "rg -L -- -x src", "rg --follow x src", "grep -rS -m1 x src"):
            self.assertIsNone(self.orden(linea, self.limpia), linea)

    def test_el_valor_de_una_opcion_tambien_se_recorre(self):
        """«--search-path=dir» (fd): esa carpeta también se recorre, aunque esté fuera de la de la orden."""
        otra = os.path.join(self.tmp, "otra")
        os.makedirs(otra)
        os.symlink(self.org, os.path.join(otra, "a"))
        for linea in (f"fd -L --search-path={otra} x", f"fd -L --search-path {otra} x"):
            r = self.orden(linea, self.limpia)
            self.assertEqual(r and r[0], "deny", linea)

    def test_un_comodin_con_demasiadas_carpetas(self):
        """La 3.ª ronda: un comodín que nombra más carpetas de las que se miran no se deja (antes se miraban las 200
        primeras, y un enlace en la 201 pasaba)."""
        carpetas = os.path.join(self.limpia, "dirs")
        for n in range(sin_agy.MAX_CARPETAS_ORDEN):
            os.makedirs(os.path.join(carpetas, f"d{n}"))
        self.assertIsNone(self.orden("rg -L x dirs/*", self.limpia))      # 200: se miran todas
        os.symlink(self.org, os.path.join(carpetas, "d199", "a"))
        self.assertEqual(self.orden("rg -L x dirs/*", self.limpia)[0], "deny")
        os.remove(os.path.join(carpetas, "d199", "a"))
        os.makedirs(os.path.join(carpetas, "d200"))                       # 201: no se pueden mirar todas
        r = self.orden("rg -L x dirs/*", self.limpia)
        self.assertEqual(r[0], "deny")
        self.assertIn(f"más de {sin_agy.MAX_CARPETAS_ORDEN}", r[1])
        self.assertIsNone(self.orden("rg x dirs/*", self.limpia))         # sin seguir enlaces, no hace falta

    def test_una_carpeta_demasiado_grande_para_mirarla(self):
        for n in range(1200):
            open(os.path.join(self.limpia, f"f{n}"), "w").close()
        with mock.patch.object(sin_agy, "MAX_ENTRADAS_ORDEN", 10):
            r = self.orden("rg -L x .", self.limpia)
        self.assertEqual(r[0], "deny")
        self.assertIn("demasiado grande", r[1])
        self.assertIsNone(self.orden("rg x .", self.limpia))            # sin seguir enlaces, no hace falta mirar

    def test_la_puerta_sigue_los_enlaces_en_cadena(self):
        os.symlink(self.mid, os.path.join(self.limpia, "src", "a"))
        os.symlink(self.org, os.path.join(self.mid, "b"))
        os.symlink(self.mid, os.path.join(self.mid, "bucle"))           # un ciclo no la cuelga
        err = io.StringIO()
        with redirect_stderr(err), mock.patch.dict(os.environ, {"AGY_GATE_ACTION": "review"}):
            self.assertEqual(sin_agy.puerta(["agy", self.limpia]), 1)
        self.assertIn(os.path.join(self.limpia, "src", "a"), err.getvalue())
        os.remove(os.path.join(self.mid, "b"))
        with redirect_stderr(io.StringIO()), mock.patch.dict(os.environ, {"AGY_GATE_ACTION": "review"}):
            self.assertEqual(sin_agy.puerta(["agy", self.limpia]), 0)
