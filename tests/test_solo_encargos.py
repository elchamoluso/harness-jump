"""agy en la Mac: los procesos sin /proc y «solo_encargos|agy».

- procesos.py lee la línea de órdenes, el padre y la carpeta de un proceso en /proc o, en la Mac, con sysctl y libproc;
- con «solo_encargos|agy» en maquina.conf, el cortafuegos niega todo fuera de un encargo del plugin agy (su alcance.json
  en ~/.cache/agy-plugin) y, dentro, las herramientas MCP; el kit solo le pone a agy sus reglas y sus hooks;
- en la Mac, «tmp» vale también para la carpeta temporal del usuario (la de mktemp), que no mueve TMPDIR.
"""

import json
import os
import subprocess
import sys
import textwrap
import unittest
from unittest import mock

from apoyo import KIT, Entorno, escribir
from agentes import cortafuegos, doctor, ficha, generar, hook, instalar, maquina, procesos

ESCRIBIR = {"name": "write_file", "args": {"Path": "{repo}/nota.md", "Content": "x"}}


def llamada(nombre, **args):
    return json.dumps({"toolCall": {"name": nombre, "args": args}})


class Procesos(Entorno):
    """/proc falso (Linux y las pruebas) y, en la Mac, los procesos de verdad."""

    def test_proc_falso(self):
        proc = os.path.join(self.tmp, "proc")
        os.makedirs(os.path.join(proc, "20"))
        with open(os.path.join(proc, "20", "cmdline"), "wb") as fh:
            fh.write(b"agy\0acp\0\0--log-file=/a b/agy.log\0")
        with open(os.path.join(proc, "20", "stat"), "w", encoding="utf-8") as fh:
            fh.write("20 (agy (raro)) S 10 1 1 0\n")
        os.symlink(self.tmp, os.path.join(proc, "20", "cwd"))
        self.assertEqual(procesos.argv(20, proc), ["agy", "acp", "--log-file=/a b/agy.log"])
        self.assertEqual(procesos.padre(20, proc), 10)
        self.assertEqual(procesos.carpeta(20, proc), self.tmp)
        self.assertIsNone(procesos.carpeta(99, proc))
        with self.assertRaises(OSError):
            procesos.argv(99, proc)
        self.assertFalse(procesos.es_mac(proc))                  # un /proc falso se lee siempre como /proc

    @unittest.skipUnless(sys.platform == "darwin", "solo en la Mac")
    def test_mac_lee_los_procesos_de_verdad(self):
        self.assertTrue(procesos.es_mac())
        carpeta = os.path.join(self.tmp, "una carpeta")
        os.makedirs(carpeta)
        hijo = subprocess.Popen(["/bin/sleep", "30"], cwd=carpeta)
        try:
            self.assertEqual(procesos.argv(hijo.pid), ["/bin/sleep", "30"])
            self.assertEqual(procesos.padre(hijo.pid), os.getpid())
            self.assertEqual(procesos.carpeta(hijo.pid), os.path.realpath(carpeta))
        finally:
            hijo.kill()
            hijo.wait()
        with self.assertRaises(OSError):
            procesos.argv(1)                                     # launchd es de root: no se deja leer
        with self.assertRaises(OSError):
            procesos.padre(2 ** 22)                              # no existe
        self.assertIsNone(procesos.carpeta(2 ** 22))
        with self.assertRaises(OSError):
            procesos.argv(0)


class SoloEncargosProcFalso(Entorno):
    """El modo «solo encargos», con un /proc falso (vale en cualquier máquina)."""

    def setUp(self):
        super().setUp()
        self.proc = os.path.join(self.tmp, "proc")
        self.repo = os.path.join(self.tmp, "repo")
        self.trabajo = os.path.join(self.home, ".cache", "agy-plugin", "jobs", "t1")
        self.otro = os.path.join(self.tmp, "otro-trabajo")
        for d in (self.repo, self.trabajo, self.otro):
            os.makedirs(d)
        for d in (self.trabajo, self.otro):
            escribir(os.path.join(d, "alcance.json"), json.dumps({"trabajo": "t1", "raices": [self.repo], "tmp": False}))
        self.proceso(30, 20, "/bin/sh", "-c", "agentes cortafuegos agy")             # encargo del plugin
        self.proceso(20, 10, "agy", "acp", f"--log-file={self.trabajo}/agy.log", cwd=self.repo)
        self.proceso(31, 21, "/bin/sh", "-c", "agentes cortafuegos agy")             # agy a secas
        self.proceso(21, 10, "agy", cwd=self.repo)
        self.proceso(32, 22, "/bin/sh", "-c", "agentes cortafuegos agy")             # alcance.json fuera del plugin
        self.proceso(22, 10, "agy", "acp", f"--log-file={self.otro}/agy.log", cwd=self.repo)
        self.proceso(33, 23, "/bin/sh", "-c", "agentes cortafuegos agy")             # /agy:ask: una consulta suelta
        self.proceso(23, 10, "agy", "--print-timeout=60s", "--print=¿qué es ACP?", cwd=self.repo)
        self.proceso(10, 1, "node", "broker.mjs")

    def proceso(self, pid, ppid, *argv, cwd=None):
        os.makedirs(os.path.join(self.proc, str(pid)))
        with open(os.path.join(self.proc, str(pid), "cmdline"), "wb") as fh:
            fh.write(b"\0".join(a.encode() for a in argv) + b"\0")
        with open(os.path.join(self.proc, str(pid), "stat"), "w", encoding="utf-8") as fh:
            fh.write(f"{pid} ({os.path.basename(argv[0])}) S {ppid} 1 1 0\n")
        if cwd:
            os.symlink(cwd, os.path.join(self.proc, str(pid), "cwd"))

    def solo(self):
        with open(os.environ["AGENTES_MAQUINA_CONF"], "a", encoding="utf-8") as fh:
            fh.write("agentes|claude,agy\nsolo_encargos|agy\n")

    def hook(self, pid, entrada):
        salida = cortafuegos.principal(entrada, pid, self.proc)
        return json.loads(salida) if salida else None

    def test_sin_el_modo_nada_cambia(self):
        self.assertIsNone(self.hook(31, llamada("read_file", Path=f"{self.repo}/a")))     # agy a secas: lee
        self.assertIsNone(self.hook(31, llamada("call_mcp_tool", ToolName="query")))
        self.assertIsNone(self.hook(30, llamada("write_file", Path=f"{self.repo}/a", Content="x")))
        self.assertIsNone(self.hook(30, llamada("call_mcp_tool", ToolName="list_x")))    # MCP de lectura

    def test_fuera_de_un_encargo_se_niega_todo(self):
        self.solo()
        for entrada in (llamada("read_file", Path=f"{self.repo}/a"), llamada("run_command", CommandLine="ls"),
                        llamada("update_steps"), ""):
            for pid in (31, 32):                     # agy a secas y un alcance.json fuera de ~/.cache/agy-plugin
                r = self.hook(pid, entrada)
                self.assertEqual(r["decision"], "deny", (pid, entrada))
                self.assertEqual(r["reason"], cortafuegos.POR_QUE_SOLO_ENCARGOS)
        self.assertEqual(self.hook(99, llamada("read_file", Path="/x"))["decision"], "deny")   # sin agy encima

    def test_la_consulta_suelta_no_tiene_herramientas(self):
        self.solo()
        self.assertTrue(cortafuegos.consulta_suelta(33, self.proc))
        self.assertFalse(cortafuegos.consulta_suelta(31, self.proc))          # agy a secas
        self.assertFalse(cortafuegos.consulta_suelta(30, self.proc))          # un encargo
        self.assertFalse(cortafuegos.consulta_suelta(99, self.proc))          # sin agy encima
        r = self.hook(33, llamada("read_file", Path=f"{self.repo}/a"))
        self.assertEqual((r["decision"], r["reason"]), ("deny", cortafuegos.POR_QUE_SOLO_ENCARGOS))

    def test_en_un_encargo_del_plugin_trabaja_sin_mcp(self):
        self.solo()
        self.assertIsNone(self.hook(30, llamada("read_file", Path=f"{self.repo}/a")))
        self.assertIsNone(self.hook(30, llamada("write_file", Path=f"{self.repo}/a", Content="x")))
        self.assertIsNone(self.hook(30, llamada("run_command", CommandLine="git status")))
        self.assertEqual(self.hook(30, llamada("write_file", Path=f"{self.otro}/a", Content="x"))["decision"], "deny")
        for nombre, args in (("call_mcp_tool", {"ToolName": "list_x"}), ("call_mcp_tool", {"ToolName": "run"}),
                             ("mcp_notebooks_list", {}), ("MCP_algo", {})):
            r = self.hook(30, llamada(nombre, **args))
            self.assertEqual((r["decision"], r["reason"]), ("deny", cortafuegos.POR_QUE_SIN_MCP), nombre)
        self.assertEqual(self.hook(30, llamada("run_command", CommandLine="git push"))["decision"], "deny")

    def test_si_falla_tambien_se_niega(self):
        self.solo()
        with mock.patch.object(cortafuegos, "encargo", side_effect=RuntimeError("roto")):
            self.assertEqual(self.hook(30, llamada("read_file", Path="/x"))["reason"], cortafuegos.POR_QUE_FALLO)
        with mock.patch.object(cortafuegos, "decidir", side_effect=RuntimeError("roto")):
            self.assertEqual(self.hook(30, llamada("read_file", Path="/x"))["reason"], cortafuegos.POR_QUE_FALLO)

    def test_la_configuracion_del_kit_y_los_candados_no_se_escriben(self):
        self.solo()
        for ruta in (os.path.join(self.home, ".config", "agentes", "maquina.conf"),
                     os.path.join(self.home, ".config", "claude-entidades", "clientes.settings.json")):
            enc = {**cortafuegos.encargo(30, self.proc), "raices": [self.home]}     # aunque estuviera en las raíces
            r = cortafuegos.decidir("write_file", {"Path": ruta, "Content": "x"}, enc=enc, sin_mcp=True)
            self.assertEqual(r[0], "deny", ruta)


class SoloEncargosKit(Entorno):
    """La directiva, lo que se sincroniza, el hook de inicio, el doctor y la ficha."""

    def setUp(self):
        super().setUp()
        os.environ["AGENTES_GEMINI_DIR"] = os.path.join(self.home, ".gemini")
        os.makedirs(os.environ["AGENTES_GEMINI_DIR"])
        os.makedirs(os.path.join(os.environ["AGENTES_GEMINI_DIR"], "antigravity-cli"))   # agy instalado (C34)
        escribir(self.u("Cerebro", "AGENTS.md"), "# Cerebro\n\n- Regla común.\n")
        escribir(self.u("Cerebro", "mcp.json"), json.dumps({"servidores": {"uno": {
            "command": "true", "agentes": ["claude", "agy", "codex"]}}}))

    def conf_mas(self, *lineas):
        with open(os.environ["AGENTES_MAQUINA_CONF"], "a", encoding="utf-8") as fh:
            fh.write("".join(linea + "\n" for linea in lineas))
        return maquina.cargar()

    def test_la_directiva(self):
        m = self.conf_mas("agentes|claude,agy", "solo_encargos|agy")
        self.assertEqual(m.errores, [])
        self.assertTrue(m.permite("agy") and m.solo_en_encargos("agy"))
        self.assertFalse(m.solo_en_encargos("claude"))

    def test_la_directiva_mal_puesta(self):
        m = self.conf_mas("agentes|claude", "solo_encargos|agy,codex")
        self.assertEqual(len(m.errores), 2)                       # codex no vale; agy no está en «agentes»
        self.assertFalse(m.solo_en_encargos("agy"))
        self.assertEqual(m.solo_encargos, ())

    def test_de_agy_solo_se_ponen_las_reglas_y_los_hooks(self):
        m = self.conf_mas("agentes|claude,agy", "solo_encargos|agy")
        self.assertEqual([c.agente for c in generar.planear(m)], ["claude", "agy"])
        cambios = [ruta for _, ruta, _ in instalar.planear(m)]
        de_agy = [r for r in cambios if ".gemini" in r or "skills-agy" in r or "figma-puente" in r]
        self.assertEqual(de_agy, [os.path.join(self.home, ".gemini", "config", "hooks.json")])
        completo = maquina.cargar()
        completo.solo_encargos = ()                              # la misma máquina, sin el modo: también lo demás
        self.assertGreater(len([r for _, r, _ in instalar.planear(completo) if ".gemini" in r]), 1)

    def test_el_hook_de_inicio_avisa(self):
        self.conf_mas("agentes|claude,agy", "solo_encargos|agy")
        salida = json.loads(hook.principal("agy", json.dumps({"workspacePaths": [self.home]})))
        texto = salida["injectSteps"][0]["systemMessage"]["systemMessage"]
        self.assertIn("En esta máquina agy solo trabaja en encargos de Claude", texto)
        self.assertIn("No trabajes aquí", texto)
        with mock.patch.object(cortafuegos, "del_plugin", return_value=True):
            salida = json.loads(hook.principal("agy", json.dumps({"workspacePaths": [self.home]})))
        texto = salida["injectSteps"][0]["systemMessage"]["systemMessage"]
        self.assertIn("solo trabaja en encargos de Claude, como este, y sin MCP", texto)
        self.assertNotIn("No trabajes aquí", texto)
        with mock.patch.object(cortafuegos, "consulta_suelta", return_value=True):
            salida = json.loads(hook.principal("agy", json.dumps({"workspacePaths": [self.home]})))
        texto = salida["injectSteps"][0]["systemMessage"]["systemMessage"]
        self.assertIn("esta es una consulta suelta (--print, como /agy:ask)", texto)
        self.assertNotIn("No trabajes aquí", texto)

    def test_el_doctor_y_la_ficha(self):
        m = self.conf_mas("agentes|claude,agy", "solo_encargos|agy")
        lineas = [x for _, ls in doctor.comprobar(m) for x in ls]
        self.assertTrue(any("solo en encargos de Claude (solo_encargos|agy)" in x.texto for x in lineas))
        self.assertFalse(any("carpeta curada" in x.texto or "figma-puente»" in x.texto for x in lineas))
        self.assertIn("- **Agentes que se permiten aquí:** claude, agy (agy, solo en encargos de Claude)",
                      ficha.generar(m, versiones=False))


@unittest.skipUnless(sys.platform == "darwin", "solo en la Mac")
class SoloEncargosMac(Entorno):
    """El cortafuegos de verdad, colgado de un «agy» de verdad (un enlace a /bin/bash), sin /proc."""

    def setUp(self):
        super().setUp()
        self.repo = os.path.join(self.tmp, "el repo")
        self.trabajo = os.path.join(self.home, ".cache", "agy-plugin", "jobs", "t1")
        os.makedirs(self.repo)
        escribir(os.path.join(self.trabajo, "alcance.json"),
                 json.dumps({"trabajo": "t1", "raices": [self.repo], "aprobar": "ordenes", "tmp": True}))
        with open(os.environ["AGENTES_MAQUINA_CONF"], "a", encoding="utf-8") as fh:
            fh.write("agentes|claude,agy\nsolo_encargos|agy\n")
        self.agy = os.path.join(self.tmp, "bin", "agy")
        os.makedirs(os.path.dirname(self.agy))
        os.symlink("/bin/bash", self.agy)
        self.hook_py = os.path.join(self.tmp, "hook.py")
        escribir(self.hook_py, textwrap.dedent(f"""\
            import json, sys
            sys.path.insert(0, {os.path.join(KIT, "lib")!r})
            from agentes import cortafuegos
            enc = cortafuegos.encargo()
            print(json.dumps({{"enc": enc and {{k: enc.get(k) for k in ("trabajo", "raices", "cwd", "roto")}},
                               "salidas": [cortafuegos.principal(l) for l in json.load(open(sys.argv[1]))]}}))
            """))

    def colgado_de_agy(self, llamadas, *args_agy):
        """Lanza el hook como hijo de «agy» (bash -c), igual que agy lanza sus hooks, y devuelve lo que vio."""
        entradas = os.path.join(self.tmp, "entradas.json")
        escribir(entradas, json.dumps(llamadas))
        orden = f"{sys.executable} -I {self.hook_py} {entradas!r}; true"     # «; true»: bash no hace exec
        r = subprocess.run([self.agy, "-c", orden, *args_agy], cwd=self.repo, capture_output=True, text=True,
                           timeout=60, env=dict(os.environ))
        self.assertEqual(r.returncode, 0, r.stderr)
        datos = json.loads(r.stdout)
        datos["salidas"] = [json.loads(s) if s else None for s in datos["salidas"]]
        return datos

    def test_en_un_encargo_del_plugin(self):
        log = f"--log-file={self.trabajo}/agy.log"
        tmp_usuario = cortafuegos._temporales()[-1]
        datos = self.colgado_de_agy([
            llamada("write_file", Path=os.path.join(self.repo, "nota.md"), Content="x"),
            llamada("run_command", CommandLine="mktemp -d"),
            llamada("write_file", Path=os.path.join(tmp_usuario, "agy-x"), Content="x"),
            llamada("write_file", Path="/opt/agy-prueba-fuera/a.md", Content="x"),   # self.tmp está en el temporal
            llamada("write_file", Path=os.path.join(tmp_usuario, "claude-x", "a"), Content="x"),
            llamada("call_mcp_tool", ToolName="list_x"),
        ], "acp", log)
        self.assertEqual(datos["enc"], {"trabajo": "t1", "raices": [os.path.realpath(self.repo)],
                                        "cwd": os.path.realpath(self.repo), "roto": None})
        dentro, mktemp, tmp, fuera, claude_tmp, mcp = datos["salidas"]
        self.assertIsNone(dentro)
        self.assertIsNone(mktemp)                                # mktemp, en /var/folders/…/T
        self.assertIsNone(tmp)
        self.assertEqual(fuera["decision"], "deny")
        self.assertEqual(claude_tmp["decision"], "deny")
        self.assertEqual(mcp["reason"], cortafuegos.POR_QUE_SIN_MCP)

    def test_agy_a_secas(self):
        datos = self.colgado_de_agy([llamada("read_file", Path=os.path.join(self.repo, "a"))])
        self.assertIsNone(datos["enc"])
        self.assertEqual(datos["salidas"][0]["reason"], cortafuegos.POR_QUE_SOLO_ENCARGOS)

    def test_tmpdir_no_mueve_el_temporal(self):
        antes = cortafuegos._temporales()
        with mock.patch.dict(os.environ, {"TMPDIR": "/"}):
            self.assertEqual(cortafuegos._temporales(), antes)
        self.assertEqual(len(antes), 2)
        self.assertTrue(antes[1].startswith("/private/var/folders/"), antes)


if __name__ == "__main__":
    unittest.main()
