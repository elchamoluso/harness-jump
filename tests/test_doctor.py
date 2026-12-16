"""«agentes doctor»: cada fallo dice cómo se arregla, avisa de versiones no probadas, y Codex sale también del PATH."""

import contextlib
import io
import json
import os
import subprocess
import sys
import unittest
from unittest import mock

from apoyo import KIT, Entorno, escribir
from agentes import cli, codex, doctor, instalar, toml_simple, versiones
from agentes.maquina import cargar
from agentes.util import bonita


def lineas(maquina):
    return [linea for _, ls in doctor.comprobar(maquina) for linea in ls]


class Remedios(Entorno):
    def test_cada_fallo_y_cada_aviso_dice_como_se_arregla(self):
        malas = [x for x in lineas(cargar()) if x.simbolo in ("✗", "⚠")]
        self.assertTrue(malas)                                  # en una máquina recién creada, algo falta
        self.assertEqual([x.texto for x in malas if not x.remedio], [])

    def test_sin_jerga_interna(self):
        salida, _ = doctor.texto(doctor.comprobar(cargar()))
        for jerga in ("fase 2", "(fase", "G-3"):
            self.assertNotIn(jerga, salida)
        self.assertIn("      → agentes sincronizar", salida)

    def test_json(self):
        r = subprocess.run([sys.executable, "-I", os.path.join(KIT, "bin", "agentes"), "doctor", "--json"],
                           capture_output=True, text=True, timeout=60, env=os.environ.copy())
        datos = json.loads(r.stdout)
        self.assertEqual(r.returncode, 1 if datos["fallos"] else 0)
        self.assertEqual([s["titulo"] for s in datos["secciones"]],
                         ["Instalación", "Drive", "Reglas globales", "Agentes y kits", "Credenciales de los agentes",
                          "Hooks", "Codex", "MCP", "Guardián de skills"])
        for s in datos["secciones"]:
            for x in s["lineas"]:
                self.assertIn(x["estado"], ("ok", "fallo", "aviso", "info"))
                if x["estado"] in ("fallo", "aviso"):
                    self.assertTrue(x["remedio"], x["texto"])


class Credenciales(Entorno):
    """Los archivos de credenciales de los agentes: solo se miran sus permisos, nunca se abren ni se cambian."""

    def setUp(self):
        super().setUp()
        self.agy = os.path.join(self.home, ".gemini", "antigravity-cli", "mcp_oauth_tokens.json")
        self.codex = os.path.join(self.home, ".codex", "auth.json")
        for ruta in (self.agy, self.codex):
            escribir(ruta, "{}")
            os.chmod(ruta, 0o600)
        os.chmod(os.environ["AGENTES_CLAUDE_JSON"], 0o600)

    def test_una_abierta_se_avisa_y_no_se_toca(self):
        os.chmod(self.agy, 0o644)
        avisos = [x for x in doctor._credenciales() if x.simbolo == "⚠"]
        self.assertEqual(len(avisos), 1)
        self.assertIn("agy: ~/.gemini/antigravity-cli/mcp_oauth_tokens.json no es solo tuya (permisos 644", avisos[0].texto)
        self.assertEqual(avisos[0].remedio, "chmod 600 ~/.gemini/antigravity-cli/mcp_oauth_tokens.json")
        self.assertEqual(os.stat(self.agy).st_mode & 0o777, 0o644, "el doctor solo avisa")
        os.chmod(self.codex, 0o620)                                   # escribirla otro también cuenta
        self.assertEqual(len([x for x in doctor._credenciales() if x.simbolo == "⚠"]), 2)

    def test_cerradas(self):
        (linea,) = doctor._credenciales()
        self.assertEqual((linea.simbolo, linea.texto), ("✓", "las credenciales de los agentes solo las lees tú (3 archivos)"))

    def test_sin_archivos(self):
        for ruta in (self.agy, self.codex, os.environ["AGENTES_CLAUDE_JSON"]):
            os.remove(ruta)
        (linea,) = doctor._credenciales()
        self.assertEqual(linea.simbolo, "·")


class Versiones(unittest.TestCase):
    def test_se_compara_el_major_minor(self):
        self.assertTrue(versiones.probada("codex", "0.163.0"))
        self.assertFalse(versiones.probada("codex", "0.170.2"))
        self.assertIsNone(versiones.probada("codex", None))
        self.assertIsNone(versiones.probada("otra", "1.0"))
        self.assertEqual(versiones.de_texto("codex-cli 0.163.0\n"), "0.163.0")
        self.assertEqual(versiones.de_texto("2.1.346 (Claude Code)"), "2.1.346")
        self.assertIn("0.163.x", versiones.aviso("codex", "0.170.2"))
        self.assertIsNone(versiones.aviso("codex", "0.163.9"))
        self.assertIsNone(versiones.probada("claude", "cli.js"))       # lo que no es una versión no se compara
        self.assertIsNone(versiones.aviso("claude", "cli.js"))


def ejecutable(ruta, texto):
    escribir(ruta, texto)
    os.chmod(ruta, 0o755)
    return ruta


class VersionDeClaude(Entorno):
    """P2-8 (revisión 4): con nvm, la ruta lleva «/versions/» y salía «Claude Code cli.js»; y un --version que falla
    daba por versión cualquier número de su error."""

    def setUp(self):
        super().setUp()
        self.bin = os.path.join(self.tmp, "bin")
        os.makedirs(self.bin)
        os.environ["PATH"] = f"{self.bin}:/usr/bin:/bin"

    def enlazar(self, destino):
        os.symlink(destino, os.path.join(self.bin, "claude"))

    def test_con_nvm_se_pregunta_la_version(self):
        cli = os.path.join(self.home, ".nvm", "versions", "node", "v22.11.0", "lib", "node_modules", "@anthropic-ai",
                           "claude-code", "cli.js")
        self.enlazar(ejecutable(cli, '#!/bin/sh\necho "2.1.346 (Claude Code)"\n'))
        self.assertEqual(doctor._version_claude(), "2.1.346")
        self.assertNotIn("cli.js", " ".join(x.texto for x in doctor._agentes(cargar())))

    def test_con_el_instalador_nativo_la_version_es_el_nombre(self):
        # Sale con 1: si se le preguntara, no habría versión.
        nativo = ejecutable(os.path.join(self.home, ".local", "share", "claude", "versions", "2.1.346"),
                            "#!/bin/sh\nexit 1\n")
        self.enlazar(nativo)
        self.assertEqual(doctor._version_claude(), "2.1.346")

    def test_un_version_que_falla_no_da_version(self):
        roto = ejecutable(os.path.join(self.bin, "roto"),
                          '#!/bin/sh\necho "Error: node v20.11.0 no vale; mira /usr/lib/python3.13" >&2\nexit 1\n')
        self.assertIsNone(versiones.preguntar(roto))
        self.enlazar(roto)
        self.assertIsNone(doctor._version_claude())


class RemediosQueSirven(Entorno):
    """P2-9 (revisión 4): instalado con pipx, KIT no trae install.sh ni modules/ y los remedios los nombraban; una
    carpeta local necesita también «compartidas|»; y los hooks llaman a ~/.local/bin/agentes aunque «agentes» esté en
    otro sitio del PATH."""

    def remedios(self):
        return " | ".join(x.remedio or "" for _, ls in doctor.comprobar(cargar()) for x in ls)

    def con_avisos_de_graphify(self):
        escribir(os.path.join(self.home, ".claude", "settings.json"), json.dumps({"hooks": {"PreToolUse": [
            {"matcher": "*", "hooks": [{"type": "command", "command": "graphify hook-guard"}]}]}}))

    def test_instalado_como_paquete_no_nombra_lo_que_no_trae(self):
        kit = os.path.join(self.tmp, "site-packages", "agentes", "_kit")      # como en el wheel: sin install.sh
        os.makedirs(os.path.join(kit, "bin"))
        self.con_avisos_de_graphify()
        with mock.patch.object(doctor, "KIT", kit):
            remedios = self.remedios()
        self.assertIn("pipx ensurepath", remedios)
        for falta in ("install.sh", "modules", "pyproject.toml"):
            self.assertNotIn(os.path.join(bonita(kit), falta), remedios)
        self.assertNotIn(f"pipx install {bonita(kit)}", remedios)
        self.assertIn("desde un clon del repo", remedios)

    def test_desde_un_clon_se_nombra_su_ruta(self):
        self.con_avisos_de_graphify()
        with mock.patch.object(doctor.sys, "platform", "linux"):
            remedios = self.remedios()
        self.assertIn(bonita(os.path.join(KIT, "modules", "gws-cuentas", "install.sh")), remedios)
        self.assertIn(bonita(os.path.join(KIT, "modules", "graphify-global", "install.sh")), remedios)
        self.assertIn(f"./install.sh desde {bonita(KIT)}", remedios)

    def test_una_carpeta_local_necesita_tambien_compartidas(self):
        local = os.path.join(self.tmp, "proyectos")
        os.makedirs(local)
        escribir(os.environ["AGENTES_MAQUINA_CONF"], f"maquina|pruebas\ndrive|{local}\n")
        [linea] = [x for x in doctor._drive(cargar()) if x.simbolo == "✗"]
        self.assertIn("compartidas|<carpeta>", linea.remedio)
        self.assertIn("drive|<carpeta>", linea.remedio)

    def test_en_el_path_pero_no_donde_lo_llaman_los_hooks(self):
        otra = ejecutable(os.path.join(self.tmp, "venv", "bin", "agentes"), "#!/bin/sh\nexit 0\n")
        os.environ["PATH"] = f"{os.path.dirname(otra)}:/usr/bin:/bin"
        [linea] = [x for x in doctor._instalacion(cargar()) if "«agentes»" in x.texto]
        self.assertEqual(linea.simbolo, "⚠")
        self.assertIn(f"ln -sf {otra} ~/.local/bin/agentes", linea.remedio)
        enlace = os.path.join(self.home, ".local", "bin", "agentes")
        os.makedirs(os.path.dirname(enlace), exist_ok=True)
        os.symlink(otra, enlace)
        [linea] = [x for x in doctor._instalacion(cargar()) if "«agentes»" in x.texto]
        self.assertEqual(linea.simbolo, "✓")


class ParaCadaSistema(Entorno):
    """Lo que el doctor propone depende del sistema: en macOS no hay módulos de Linux que instalar."""

    def de_modulos(self, plataforma):
        os.environ["PATH"] = "/usr/bin:/bin"
        with mock.patch.object(doctor.sys, "platform", plataforma):
            return [x for x in lineas(cargar()) if "«gcuenta»" in x.texto or "«grafo»" in x.texto]

    def test_en_linux_se_proponen_gws_cuentas_y_graphify_global(self):
        self.assertEqual([x.simbolo for x in self.de_modulos("linux")], ["⚠", "⚠"])

    def test_en_macos_no(self):
        ls = self.de_modulos("darwin")
        self.assertEqual([x.simbolo for x in ls], ["·", "·"])
        for x in ls:
            self.assertIn("Linux y ChromeOS", x.texto)

    def test_sin_ningun_agente_el_remedio_empieza_por_el_instalador_de_anthropic(self):
        os.environ["PATH"] = "/usr/bin:/bin"
        self.sin_claude()
        [linea] = [x for x in lineas(cargar()) if "ningún agente" in x.texto]
        self.assertEqual(linea.simbolo, "✗")
        self.assertIn("curl -fsSL https://claude.ai/install.sh | bash", linea.remedio)
        self.assertNotIn("@anthropic-ai/claude-code", linea.remedio)      # el paquete de npm ya no es el camino


def codex_de_mentira(ruta, version="0.163.0"):
    escribir(ruta, f'#!/bin/sh\necho "codex-cli {version}"\n')
    os.chmod(ruta, 0o755)


class CodexEnElPath(Entorno):
    def setUp(self):
        super().setUp()
        self.bin = os.path.join(self.tmp, "bin")
        self.real = os.path.join(self.bin, "codex")
        codex_de_mentira(self.real)
        # El shim del kit, como «codex», va antes en el PATH: nunca cuenta como el Codex de verdad.
        self.shim = os.path.join(self.home, ".local", "bin", "codex")
        os.makedirs(os.path.dirname(self.shim), exist_ok=True)
        os.symlink(os.path.join(KIT, "bin", "codex-shim"), self.shim)
        os.environ["PATH"] = f"{os.path.dirname(self.shim)}:{self.bin}:/usr/bin:/bin"

    def test_sin_el_prefijo_vale_el_del_path_y_no_el_shim(self):
        self.assertEqual(codex.real(), self.real)
        self.assertEqual(codex.version(), "0.163.0")              # sin package.json: «codex --version»
        r = subprocess.run([self.shim, "--version"], capture_output=True, text=True, timeout=30,
                           env=os.environ.copy())
        self.assertEqual((r.returncode, r.stdout.strip()), (0, "codex-cli 0.163.0"))   # el shim lanza ese

    def test_el_prefijo_manda(self):
        en_opt = os.path.join(self.home, ".local", "opt", "codex", "bin", "codex")
        codex_de_mentira(en_opt, "0.164.0")
        self.assertEqual(codex.real(), en_opt)
        os.environ["AGENTES_CODEX_PREFIJO"] = os.path.join(self.tmp, "no-hay-nada")
        self.assertIsNone(codex.real())                           # un prefijo dado no se cambia por el PATH
        r = subprocess.run([self.shim, "--version"], capture_output=True, text=True, timeout=30,
                           env=os.environ.copy())
        self.assertEqual(r.returncode, 127)

    def test_sin_ninguno_el_shim_lo_dice(self):
        os.remove(self.real)
        self.assertIsNone(codex.real())
        r = subprocess.run([self.shim], capture_output=True, text=True, timeout=30, env=os.environ.copy())
        self.assertEqual(r.returncode, 127)
        self.assertIn("ni en el PATH", r.stderr)

    def test_si_el_codex_del_path_no_es_el_shim_lo_avisa(self):
        def de_path():
            return [x for x in dict(doctor.comprobar(cargar()))["Codex"] if "en el PATH es" in x.texto]
        self.assertEqual(de_path(), [])                           # el shim va delante
        os.environ["PATH"] = f"{self.bin}:{os.path.dirname(self.shim)}:/usr/bin:/bin"
        [linea] = de_path()
        self.assertEqual(linea.simbolo, "⚠")
        self.assertIn(bonita(self.real), linea.texto)
        self.assertIn("~/.local/bin", linea.remedio)

    def test_el_doctor_dice_donde_esta_y_si_la_version_es_de_las_probadas(self):
        primera = dict(doctor.comprobar(cargar()))["Codex"][0]
        self.assertEqual(primera.simbolo, "✓")
        self.assertIn(self.real.replace(self.home, "~"), primera.texto)
        codex_de_mentira(self.real, "0.999.1")
        primera = dict(doctor.comprobar(cargar()))["Codex"][0]
        self.assertEqual(primera.simbolo, "⚠")
        self.assertIn("0.999.1", primera.texto)
        self.assertTrue(primera.remedio)

    def test_sin_tomllib_lo_avisa_en_vez_de_dar_el_config_por_bueno(self):
        with mock.patch.object(toml_simple, "disponible", return_value=False):
            seccion = dict(doctor.comprobar(cargar()))["Codex"]
        self.assertTrue(any(x.simbolo == "⚠" and "tomllib" in x.texto for x in seccion))
        self.assertFalse([x for x in seccion if "config.toml con las claves" in x.texto])

    def test_sin_tomllib_el_config_no_esta_al_dia_sino_sin_saber(self):
        # P2-13 (revisión 4): sin tomllib, planear_config() no planea nada y estado() lo daba por bueno (True).
        with mock.patch.object(toml_simple, "disponible", return_value=False):
            self.assertIsNone(codex.estado(cargar())["config"])
        if toml_simple.disponible():                   # con tomllib (3.11 o más), sí se sabe
            self.assertIn(codex.estado(cargar())["config"], (True, False))

    def test_sin_tomllib_sincronizar_avisa_de_que_no_toca_el_config(self):
        for ensayo in (True, False):
            with self.subTest(ensayo=ensayo):
                salida = io.StringIO()
                with mock.patch.object(toml_simple, "disponible", return_value=False), \
                        contextlib.redirect_stdout(salida):
                    cli._sincronizar(cargar(), ensayo)
                [aviso] = [ln for ln in salida.getvalue().splitlines() if "tomllib" in ln]
                self.assertTrue(aviso.startswith("⚠ Codex:"), aviso)
                self.assertIn("config.toml", aviso)
                self.assertIn("3.11", aviso)
        if toml_simple.disponible():                   # con tomllib (3.11 o más), ni una palabra
            salida = io.StringIO()
            with contextlib.redirect_stdout(salida):
                cli._sincronizar(cargar(), True)
            self.assertNotIn("tomllib", salida.getvalue())


class AgySinInstalar(Entorno):
    """C34: lo de agy se decide por agy (su programa en el PATH o ~/.gemini/antigravity-cli), no por ~/.gemini.

    Antes, en una máquina sin agy, la primera pasada de sincronizar escribía ~/.gemini/AGENTS.md y con eso creaba
    ~/.gemini; doctor daba entonces cuatro fallos de agy con el remedio «agentes sincronizar», y la segunda pasada le
    ponía los hooks, las skills, los MCP y figma-puente de un agy que no estaba. Lo mismo con solo Gemini CLI."""

    def setUp(self):
        super().setUp()
        os.environ["AGENTES_GEMINI_DIR"] = os.path.join(self.home, ".gemini")
        escribir(self.u("Cerebro", "AGENTS.md"), "# Cerebro\n\n- Una regla común.\n")
        self.gemini = os.environ["AGENTES_GEMINI_DIR"]

    def sincronizar(self):
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(cli.main(["sincronizar"]), 0)

    def fallos_de_agy(self):
        return [x.texto for x in lineas(cargar()) if x.simbolo == "✗" and x.texto.startswith("agy")]

    def test_sin_agy_una_pasada_basta_y_no_le_pone_nada(self):
        self.sincronizar()
        self.assertEqual([que for que, _, _ in instalar.planear(cargar())], [])     # nada para una segunda pasada
        self.assertFalse(os.path.exists(os.path.join(self.gemini, "config")))
        self.assertFalse(os.path.lexists(os.path.join(self.home, ".local", "bin", "figma-puente")))
        self.assertEqual(self.fallos_de_agy(), [])
        self.assertIn("agy no está instalado aquí: cuando lo esté, «agentes sincronizar» le pone sus reglas, sus hooks, "
                      "sus skills y sus MCP", [x.texto for x in lineas(cargar())])

    def test_con_gemini_cli_y_sin_agy_tampoco(self):
        escribir(os.path.join(self.gemini, "oauth_creds.json"), "{}")      # la carpeta de Gemini CLI, sin agy
        self.sincronizar()
        self.assertEqual([que for que, _, _ in instalar.planear(cargar())], [])
        self.assertFalse(os.path.exists(os.path.join(self.gemini, "config", "hooks.json")))
        self.assertEqual(self.fallos_de_agy(), [])

    def test_con_agy_una_pasada_lo_deja_todo(self):
        os.makedirs(os.path.join(self.gemini, "antigravity-cli"))           # la carpeta que crea agy al usarse
        escribir(self.u("Cerebro", "mcp.json"), json.dumps({"servidores": {    # Figma para Codex: figma-puente
            "figma": {"url": "https://mcp.figma.com/mcp", "alcance": ["*"], "agentes": ["codex"]}}}))
        self.sincronizar()
        self.assertEqual([que for que, _, _ in instalar.planear(cargar())], [])
        self.assertTrue(os.path.isfile(os.path.join(self.gemini, "config", "hooks.json")))
        self.assertTrue(os.path.islink(os.path.join(self.home, ".local", "bin", "figma-puente")))
        self.assertEqual(self.fallos_de_agy(), [])


if __name__ == "__main__":
    unittest.main()
