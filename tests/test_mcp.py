"""Los MCP de cada carpeta en los tres agentes: alcance, Codex (config.toml, tabla y shim), agy, hook y Claude."""

import contextlib
import io
import json
import os
import subprocess
import unittest
from unittest import mock

from apoyo import KIT, Entorno, escribir
from agentes import cli, codex, hook, iniciar, mantener, mcp, toml_simple
from agentes.maquina import cargar
from agentes.proyectos import Mapa

CON_TOML = unittest.skipUnless(toml_simple.disponible(), "sin tomllib (Python < 3.11)")
NC = "Study/04-Track"
CATALOGO = {"servidores": {
    "study-cli": {"command": "study-cli", "alcance": [NC + "/**"], "registrar": "study-cli registrar",
                    "excepto": [NC + "/recursos-ailink/**"]},
    "baserow-study-org": {"command": "baserow-study-org", "alcance": [NC, NC + "/1001 - Course One/**"]},
    "canal-teamproject": {"command": "canal-teamproject", "alcance": ["Study/05-Program"],
                        "herramientas_fuera": ["canal_enviar"], "agentes": ["claude", "codex"]},
    "notion-lab-org": {"url": "https://mcp.notion.com/mcp", "oauth": True, "alcance": ["Workspace/**"]},
    "figma": {"url": "https://mcp.figma.com/mcp", "alcance": ["*"], "agentes": ["codex", "agy"]},
    "no-instalado": {"command": "no-existe-aqui", "alcance": ["Study/**"]},
}}


class EntornoMCP(Entorno):
    def setUp(self):
        super().setUp()
        self.bin = os.path.join(self.tmp, "bin")
        for orden in ("study-cli", "baserow-study-org", "canal-teamproject"):
            escribir(os.path.join(self.bin, orden), "#!/bin/sh\nexit 0\n")
            os.chmod(os.path.join(self.bin, orden), 0o755)
        os.environ["PATH"] = self.bin + ":/usr/bin:/bin"
        os.environ["AGENTES_GEMINI_DIR"] = os.path.join(self.home, ".gemini")
        os.environ["AGENTES_MCP_CODEX"] = os.path.join(self.home, ".config", "agentes", "mcp-codex.tsv")
        escribir(self.u("Cerebro", "mcp.json"), json.dumps(CATALOGO))
        self.maquina = cargar()
        self.ufcd = self.u(NC, "10945 - Introdução à Programação Visual No-Code")
        self.bd = self.u(NC, "1001 - Course One")
        for d in (self.ufcd, self.bd, self.u("Workspace", "01-marketing"), self.u("Study", "05-Program", "2o-ano")):
            os.makedirs(d, exist_ok=True)

    def servidor(self, nombre):
        return next(s for s in mcp.cargar(self.maquina) if s.nombre == nombre)


class Alcance(EntornoMCP):
    def test_cada_servidor_vale_donde_dice(self):
        c = self.maquina.compartidas
        self.assertTrue(self.servidor("study-cli").vale_en(self.ufcd, c))
        self.assertFalse(self.servidor("study-cli").vale_en(self.u(NC, "recursos-ailink", "x"), c))   # su excepción
        self.assertTrue(self.servidor("baserow-study-org").vale_en(self.u(NC), c))           # la carpeta exacta
        self.assertTrue(self.servidor("baserow-study-org").vale_en(os.path.join(self.bd, "2026-10-12-ficha"), c))
        self.assertFalse(self.servidor("baserow-study-org").vale_en(self.ufcd, c))
        self.assertTrue(self.servidor("canal-teamproject").vale_en(self.u("Study", "05-Program"), c))
        self.assertFalse(self.servidor("canal-teamproject").vale_en(self.u("Study", "05-Program", "2o-ano"), c))
        self.assertTrue(self.servidor("figma").vale_en(self.home, c))
        self.assertFalse(self.servidor("no-instalado").disponible)
        self.assertEqual(self.servidor("study-cli").command, os.path.join(self.bin, "study-cli"))


@CON_TOML
class Codex(EntornoMCP):
    def setUp(self):
        super().setUp()
        b = os.path.join(self.home, ".local", "opt", "codex", "bin", "codex")
        escribir(b, "#!/bin/sh\nexit 0\n")
        os.chmod(b, 0o755)
        os.environ["AGENTES_CODEX_SIN_VALIDAR"] = "1"

    def config(self):
        codex.planear_config(self.maquina, Mapa(self.maquina))[2]()
        with open(os.path.join(os.environ["CODEX_HOME"], "config.toml"), encoding="utf-8") as fh:
            return toml_simple.cargar(fh.read())["mcp_servers"]

    def test_todos_apagados_menos_los_globales(self):
        m = self.config()
        self.assertEqual(m["study-cli"], {"command": os.path.join(self.bin, "study-cli"), "args": [], "enabled": False})
        self.assertEqual(m["canal-teamproject"]["disabled_tools"], ["canal_enviar"])
        self.assertEqual(m["notion-lab-org"], {"url": "https://mcp.notion.com/mcp", "enabled": False})
        self.assertTrue(m["figma"]["enabled"])
        self.assertNotIn("no-instalado", m)
        # Si un servidor sale del catálogo, sale también de config.toml (solo los nuestros).
        cat = json.loads(json.dumps(CATALOGO))
        del cat["servidores"]["notion-lab-org"]
        escribir(self.u("Cerebro", "mcp.json"), json.dumps(cat))
        self.assertNotIn("notion-lab-org", self.config())

    def test_el_shim_enciende_los_de_la_carpeta(self):
        codex.planear_tsv(self.maquina)[2]()
        falso = os.path.join(self.tmp, "codex-falso")
        escribir(os.path.join(falso, "bin", "codex"), '#!/bin/sh\nprintf "%s\\n" "$@"\n')
        os.chmod(os.path.join(falso, "bin", "codex"), 0o755)
        entorno = dict(os.environ, AGENTES_CODEX_PREFIJO=falso)

        def args(cwd, *extra):
            r = subprocess.run([os.path.join(KIT, "bin", "codex-shim"), *extra], cwd=cwd, env=entorno,
                               capture_output=True, text=True, timeout=30)
            return r.stdout.split("\n")
        en_bd = args(os.path.join(self.bd))
        self.assertIn("mcp_servers.study-cli.enabled=true", en_bd)
        self.assertIn("mcp_servers.baserow-study-org.enabled=true", en_bd)
        self.assertNotIn("mcp_servers.notion-lab-org.enabled=true", en_bd)
        self.assertIn("mcp_servers.notion-lab-org.enabled=true", args(self.u("Workspace", "01-marketing")))
        desde_casa = args(self.home, "-C", self.u("Workspace", "01-marketing"), "exec", "hola")
        self.assertIn("mcp_servers.notion-lab-org.enabled=true", desde_casa)       # manda el -C
        self.assertEqual(desde_casa[-3:-1], ["exec", "hola"])                     # sus argumentos, intactos y al final
        self.assertIn("mcp_servers.figma.enabled=true", args(self.home, "mcp", "login", "figma"))
        self.assertNotIn("-c", args(self.home))                                   # en casa no enciende nada
        os.makedirs(self.u(NC, "recursos-ailink"))
        en_ailink = args(self.u(NC, "recursos-ailink"))
        self.assertNotIn("mcp_servers.study-cli.enabled=true", en_ailink)      # la excepción manda
        self.assertIn("mcp_servers.study-cli.enabled=false", en_ailink)


class Agy(EntornoMCP):
    def test_mcp_config_con_los_suyos_y_respetando_los_ajenos(self):
        ruta = mcp.ruta_agy()
        escribir(ruta, json.dumps({"mcpServers": {"mio": {"command": "algo"}}}))
        mcp.planear_agy(self.maquina)[2]()
        with open(ruta, encoding="utf-8") as fh:
            servidores = json.load(fh)["mcpServers"]
        self.assertEqual(sorted(servidores), ["baserow-study-org", "figma", "mio", "notion-lab-org", "study-cli"])
        self.assertNotIn("canal-teamproject", servidores)                          # agy no deja quitar canal_enviar
        self.assertEqual(servidores["notion-lab-org"], {"url": "https://mcp.notion.com/mcp"})
        self.assertIsNone(mcp.planear_agy(self.maquina))

    def test_el_hook_le_dice_cuales_valen_aqui(self):
        salida = hook.principal("agy", json.dumps({"workspacePaths": [self.ufcd]}))
        texto = json.loads(salida)["injectSteps"][0]["systemMessage"]["systemMessage"]
        self.assertIn("MCP de esta carpeta: figma, study-cli.", texto)

    def test_un_nombre_mas_corto_en_agy(self):
        """agy compone «mcp_<servidor>_<herramienta>» con un máximo de 64 caracteres: con «vercel-workspace», dos
        herramientas de Vercel se quedaban fuera (2026-10-20). «nombre_agy» le da otro nombre solo en agy."""
        mcp.planear_agy(self.maquina)[2]()                     # antes: con su nombre de siempre
        cat = json.loads(json.dumps(CATALOGO))
        cat["servidores"]["notion-lab-org"]["nombre_agy"] = "notion"
        escribir(self.u("Cerebro", "mcp.json"), json.dumps(cat))
        mcp.planear_agy(self.maquina)[2]()
        with open(mcp.ruta_agy(), encoding="utf-8") as fh:
            servidores = json.load(fh)["mcpServers"]
        self.assertEqual(servidores["notion"], {"url": "https://mcp.notion.com/mcp"})
        self.assertNotIn("notion-lab-org", servidores)             # el de antes sale: era nuestro
        self.assertIsNone(mcp.planear_agy(self.maquina))
        salida = hook.principal("agy", json.dumps({"workspacePaths": [self.u("Workspace", "01-marketing")]}))
        texto = json.loads(salida)["injectSteps"][0]["systemMessage"]["systemMessage"]
        self.assertIn("notion (en Claude y Codex, notion-lab-org)", texto)


class SinCatalogo(EntornoMCP):
    """El 2026-10-20, con la Drive caída, cargar() daba [] y «agentes mantener» dejó a agy y a Codex sin MCP.
    Sin catálogo legible no se toca nada; un catálogo vacío, en cambio, sí los quita."""

    def leer(self, ruta):
        with open(ruta, encoding="utf-8") as fh:
            return fh.read()

    def test_agy_no_pierde_sus_mcp(self):
        mcp.planear_agy(self.maquina)[2]()
        antes = self.leer(mcp.ruta_agy())
        os.remove(self.u("Cerebro", "mcp.json"))             # lo que ve el kit cuando la Drive no responde
        que, _, aplicar = mcp.planear_agy(self.maquina)
        self.assertIn("no puedo leer el catálogo", que)
        with self.assertRaises(RuntimeError):
            aplicar()
        self.assertEqual(self.leer(mcp.ruta_agy()), antes)

    def test_un_catalogo_a_medio_escribir_tampoco_los_quita(self):
        mcp.planear_agy(self.maquina)[2]()
        escribir(self.u("Cerebro", "mcp.json"), '{"servidores": {"figma": ')
        self.assertIn("no puedo leer el catálogo", mcp.planear_agy(self.maquina)[0])

    def test_sin_nada_nuestro_no_hay_nada_que_avisar(self):
        os.remove(self.u("Cerebro", "mcp.json"))
        self.assertIsNone(mcp.planear_agy(self.maquina))

    def test_un_catalogo_vacio_si_los_quita(self):
        escribir(mcp.ruta_agy(), json.dumps({"mcpServers": {"mio": {"command": "algo"}}}))
        mcp.planear_agy(self.maquina)[2]()
        escribir(self.u("Cerebro", "mcp.json"), json.dumps({"servidores": {}}))
        mcp.planear_agy(self.maquina)[2]()
        self.assertEqual(json.loads(self.leer(mcp.ruta_agy()))["mcpServers"], {"mio": {"command": "algo"}})

    @CON_TOML
    def test_codex_no_pierde_sus_mcp_ni_la_tabla_del_shim(self):
        b = os.path.join(self.home, ".local", "opt", "codex", "bin", "codex")
        escribir(b, "#!/bin/sh\nexit 0\n")
        os.chmod(b, 0o755)
        os.environ["AGENTES_CODEX_SIN_VALIDAR"] = "1"
        config = os.path.join(os.environ["CODEX_HOME"], "config.toml")
        registro = os.path.join(os.environ["CODEX_HOME"], ".agentes-mcp.json")
        for cambio in codex.planear(self.maquina):
            cambio[2]()
        mcp_antes = toml_simple.cargar(self.leer(config))["mcp_servers"]
        registro_antes, tsv_antes = self.leer(registro), self.leer(mcp.ruta_tsv())
        self.assertIn("figma", mcp_antes)
        os.remove(self.u("Cerebro", "mcp.json"))
        self.assertIsNone(codex.planear_tsv(self.maquina))
        cambios = codex.planear(self.maquina)
        self.assertEqual([c[0] for c in cambios if "catálogo" in c[0]],
                         ["Codex: no puedo leer el catálogo de MCP; no toco sus mcp_servers ni la tabla del shim"])
        for cambio in cambios:
            try:
                cambio[2]()
            except RuntimeError:
                pass
        self.assertEqual(toml_simple.cargar(self.leer(config))["mcp_servers"], mcp_antes)
        self.assertEqual(self.leer(registro), registro_antes)
        self.assertEqual(self.leer(mcp.ruta_tsv()), tsv_antes)


class SinClaude(EntornoMCP):
    """Sin Claude Code, nadie intenta registrarle los MCP: ni el temporizador, ni «agentes iniciar», ni la orden."""

    def setUp(self):
        super().setUp()
        self.sin_claude()

    def test_el_temporizador_no_le_registra_nada(self):
        self.assertTrue(mcp.huecos_claude(self.maquina))                  # le faltarían...
        lineas, _ = mantener.mantener(self.maquina, ensayo=True)
        self.assertEqual([x for x in lineas if "en Claude" in x], [])     # ...pero no está

    def test_iniciar_no_le_registra_nada(self):
        with mock.patch.object(mcp, "registrar_claude", return_value=[]) as registrar:
            iniciar.iniciar(self.ufcd, self.maquina)
        registrar.assert_not_called()

    def test_la_orden_lo_dice(self):
        err = io.StringIO()
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(err):
            self.assertEqual(cli.main(["mcp", "claude"]), 1)
        self.assertIn("Claude Code no está instalado", err.getvalue())


class Claude(EntornoMCP):
    def test_huecos_en_las_carpetas_que_conoce(self):
        os.makedirs(os.path.join(self.ufcd, "imagens"))
        os.makedirs(self.u(NC, "recursos-ailink"))
        escribir(os.environ["AGENTES_CLAUDE_JSON"], json.dumps({"projects": {
            self.ufcd: {"mcpServers": {}},
            os.path.join(self.ufcd, "imagens"): {"mcpServers": {}},          # de material: no cuenta
            self.u(NC, "recursos-ailink"): {"mcpServers": {}},               # excepción de study-cli
            self.bd: {"mcpServers": {"study-cli": {}, "baserow-study-org": {}}},
            self.u("Workspace"): {"mcpServers": {}},
            self.u("Workspace", "01-marketing"): {"mcpServers": {}},
        }}))
        # La raíz de Workspace ya lo tiene por su .mcp.json aprobado.
        escribir(self.u("Workspace", ".mcp.json"), json.dumps({"mcpServers": {"notion-lab-org": {"url": "x"}}}))
        escribir(self.u("Workspace", ".claude", "settings.json"), json.dumps({"enabledMcpjsonServers": ["notion-lab-org"]}))
        huecos = {s.nombre: carpetas for s, carpetas in mcp.huecos_claude(self.maquina)}
        self.assertEqual(huecos["study-cli"], [self.u(NC), self.ufcd])
        self.assertEqual(huecos["notion-lab-org"], [self.u("Workspace", "01-marketing")])
        self.assertNotIn("figma", huecos)                                         # Claude lo tiene por su plugin
        self.assertEqual(mcp.orden_claude_add(self.servidor("notion-lab-org")),
                         ["claude", "mcp", "add", "--scope", "local", "--transport", "http", "notion-lab-org",
                          "https://mcp.notion.com/mcp"])
        con_env = mcp.Servidor("nlm", "nlm", "/x/nlm", [], {"NLM_PROFILE": "personal"}, None, ["*"], ["claude"])
        self.assertEqual(mcp.orden_claude_add(con_env),          # el nombre, antes que el «-e» de varios valores
                         ["claude", "mcp", "add", "--scope", "local", "nlm", "-e", "NLM_PROFILE=personal", "--", "/x/nlm"])


class Despues(EntornoMCP):
    """Lo que completa el registro en Claude (activar-subcarpetas en los Study-MCP): una vez por orden, tras
    registrar y, en la mantenedora, en cada vuelta del temporizador."""

    def setUp(self):
        super().setUp()
        self.marca = os.path.join(self.tmp, "despues.log")
        self.pendiente = os.path.join(self.tmp, "pendiente")
        herramienta = os.path.join(self.home, "dev", "plugins", "activar")        # va con «~» en el catálogo
        escribir(herramienta, f'#!/bin/sh\necho "$@" >> "{self.marca}"\n'
                              f'[ -f "{self.pendiente}" ] && echo "✔ una carpeta"\necho\necho "N carpetas · resumen"\n')
        os.chmod(herramienta, 0o755)
        # El registrador da de alta la Course en el ~/.claude.json falso.
        registrado = os.path.join(self.tmp, "registrado.json")
        escribir(registrado, json.dumps({"projects": {self.ufcd: {"mcpServers": {"study-cli": {}}}}}))
        escribir(os.path.join(self.bin, "registrador"), f'#!/bin/sh\ncp "{registrado}" "$AGENTES_CLAUDE_JSON"\n')
        os.chmod(os.path.join(self.bin, "registrador"), 0o755)
        cat = json.loads(json.dumps(CATALOGO))
        cat["servidores"]["study-cli"].update(registrar="registrador", despues="~/dev/plugins/activar --aplicar")
        cat["servidores"]["baserow-study-org"]["despues"] = "~/dev/plugins/activar --aplicar"
        escribir(self.u("Cerebro", "mcp.json"), json.dumps(cat))

    def veces(self):
        if not os.path.exists(self.marca):
            return 0
        with open(self.marca, encoding="utf-8") as fh:
            return len(fh.read().splitlines())

    def test_una_vez_por_orden_y_dice_si_ha_hecho_algo(self):
        dos = [self.servidor("study-cli"), self.servidor("baserow-study-org")]
        self.assertEqual(mcp.despues_claude(dos), [("~/dev/plugins/activar --aplicar", True, False, "N carpetas · resumen")])
        self.assertEqual(self.veces(), 1)                                         # la misma orden, una vez
        escribir(self.pendiente)
        self.assertTrue(mcp.despues_claude(dos)[0][2])
        self.assertEqual(mcp.corta("~/dev/plugins/activar --aplicar"), "activar --aplicar")
        self.assertEqual(mcp.despues_claude([self.servidor("canal-teamproject")]), [])   # sin «despues», nada
        con_fallo = mcp.Servidor("x", "x", "/x", [], {}, None, ["*"], ["claude"], despues="~/no/existe --aplicar")
        self.assertFalse(mcp.despues_claude([con_fallo])[0][1])

    def test_iniciar_lo_lanza_tras_registrar(self):
        from agentes import iniciar
        r = iniciar.iniciar(self.ufcd, self.maquina)
        self.assertIn("MCP study-cli en Claude", r.hechos)
        self.assertIn("activar --aplicar: N carpetas · resumen", r.hechos)
        self.assertEqual(self.veces(), 1)
        iniciar.iniciar(self.ufcd, self.maquina)                                  # ya registrado: no lo relanza
        self.assertEqual(self.veces(), 1)

    def test_el_temporizador_lo_relanza_en_cada_vuelta_solo_en_la_mantenedora(self):
        from agentes import mantener
        conf = os.environ["AGENTES_MAQUINA_CONF"]
        escribir(conf, f"maquina|pruebas\ndrive|{self.drive}\ndev|~/dev\nmantenedora|no\n")
        mantener.mantener(cargar())
        self.assertEqual(self.veces(), 0)                                         # escribe en la Drive
        escribir(conf, f"maquina|pruebas\ndrive|{self.drive}\ndev|~/dev\nmantenedora|si\n")
        lineas, _ = mantener.mantener(cargar(), ensayo=True)
        self.assertIn("~ lanzaría «activar --aplicar»", lineas)
        self.assertEqual(self.veces(), 0)
        lineas, fallos = mantener.mantener(cargar())
        self.assertEqual(self.veces(), 1)
        self.assertFalse(any("activar" in x for x in lineas))                     # sin nada que hacer, calla
        escribir(self.pendiente)                                                   # una carpeta registrada a mano
        lineas, _ = mantener.mantener(cargar())
        self.assertEqual(self.veces(), 2)
        self.assertIn("✓ activar --aplicar: N carpetas · resumen", lineas)
