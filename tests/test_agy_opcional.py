"""El harness multiagente de siempre, sin ningún agente obligatorio, tampoco Claude Code.

Cada agente recibe algo (reglas, hooks, skills, MCP) solo si se permite («agentes|…») y está instalado: uno que se
permite y no está no recibe nada, el doctor lo dice como «info», y la próxima sincronización lo monta cuando aparezca.
El doctor solo da un fallo si no hay ninguno. agy entra de tres maneras: no está, va por su cuenta (el modo completo) o
trabaja solo en los encargos de Claude («solo_encargos|agy», con el plugin agy), con un bloque de reglas corto.
figma-puente, solo si el catálogo le da Figma a Codex o a Claude, que son a quienes se lo pasa.
"""

import contextlib
import io
import json
import os
import unittest
from unittest import mock

from apoyo import KIT, Entorno, escribir
from agentes import cli, doctor, generar, instalar, maquina, onboarding

FIGMA = {"url": "https://mcp.figma.com/mcp", "alcance": ["*"]}


def plantilla(nombre):
    with open(os.path.join(KIT, "plantillas", f"agente-{nombre}.md"), encoding="utf-8") as fh:
        return fh.read().strip("\n")


class Base(Entorno):
    def setUp(self):
        super().setUp()
        os.environ["AGENTES_GEMINI_DIR"] = os.path.join(self.home, ".gemini")
        self.gemini = os.environ["AGENTES_GEMINI_DIR"]
        self.conf_base = f"maquina|pruebas\ndrive|{self.drive}\ndev|~/dev\n"
        escribir(self.u("Cerebro", "AGENTS.md"), "# Cerebro\n\n- Regla común.\n")

    def conf(self, *lineas):
        escribir(os.environ["AGENTES_MAQUINA_CONF"], self.conf_base + "".join(x + "\n" for x in lineas))
        return maquina.cargar()

    def con_agy(self):
        os.makedirs(os.path.join(self.gemini, "antigravity-cli"), exist_ok=True)   # la carpeta que crea agy al usarse

    def con_codex(self):
        b = os.path.join(self.home, ".local", "opt", "codex", "bin", "codex")
        escribir(b, "#!/bin/sh\nexit 0\n")
        os.chmod(b, 0o755)
        os.environ["AGENTES_CODEX_SIN_VALIDAR"] = "1"

    def figma_para(self, *agentes):
        escribir(self.u("Cerebro", "mcp.json"), json.dumps({"servidores": {"figma": {**FIGMA, "agentes": list(agentes)}}}))

    def con_plugin_agy(self, activo=True):
        escribir(os.path.join(self.home, ".claude", "plugins", "installed_plugins.json"), json.dumps(
            {"version": 2, "plugins": {"agy@agy-marketplace": [{"scope": "user", "installPath": "/x"}]}}))
        escribir(os.path.join(self.home, ".claude", "settings.json"),
                 json.dumps({"enabledPlugins": {"agy@agy-marketplace": activo}}))

    def sincronizar(self):
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(cli.main(["sincronizar"]), 0)

    def reglas(self, agente, m):
        return {c.agente: c for c in generar.planear(m)}[agente].despues

    def lineas(self, m):
        return [x for _, ls in doctor.comprobar(m) for x in ls]

    def rutas_de_instalar(self, m):
        return [ruta for _, ruta, _ in instalar.planear(m)]


class QueAgentes(Base):
    def test_los_tres_instalados_como_siempre(self):
        self.con_agy()
        self.con_codex()
        self.figma_para("codex")
        m = self.conf()
        self.assertEqual([c.agente for c in generar.planear(m)], ["claude", "agy", "codex"])
        # El bloque de agy, con Figma: el de antes, idéntico (plantilla partida en dos, unida con un salto).
        self.assertIn(plantilla("agy") + "\n" + plantilla("agy-figma") + "\n\n" + generar.FIN, self.reglas("agy", m))
        self.assertIn(os.path.join(self.home, ".local", "bin", "figma-puente"), self.rutas_de_instalar(m))

    def test_sin_agy_no_se_le_escribe_nada(self):
        m = self.conf()                                      # se permite (por defecto, los tres), pero no está
        self.assertEqual([c.agente for c in generar.planear(m)], ["claude"])
        self.assertEqual(list(generar.al_dia(m)), ["claude"])
        self.sincronizar()
        self.assertFalse(os.path.exists(self.gemini))       # ni sus reglas: nada crea ~/.gemini
        de_agy = [x for x in self.lineas(maquina.cargar()) if x.texto.startswith("agy")]
        self.assertEqual([x.simbolo for x in de_agy if x.simbolo in ("✗", "⚠")], [])
        self.assertIn("agy no está instalado (es opcional)", [x.texto for x in de_agy])

    def test_sin_codex_no_se_le_escribe_nada_y_se_monta_cuando_aparece(self):
        self.con_agy()
        m = self.conf()
        self.assertEqual([c.agente for c in generar.planear(m)], ["claude", "agy"])
        self.assertNotIn("codex", generar.al_dia(m))
        self.sincronizar()
        self.assertFalse(os.path.exists(os.path.join(os.environ["CODEX_HOME"], "AGENTS.md")))
        self.con_codex()                                     # se instala después: la próxima pasada lo monta
        self.assertEqual([c.agente for c in generar.planear(maquina.cargar())], ["claude", "agy", "codex"])

    def test_agy_instalado_pero_no_permitido_no_recibe_nada(self):
        self.con_agy()
        m = self.conf("agentes|claude,codex")
        self.assertEqual([c.agente for c in generar.planear(m)], ["claude"])
        self.assertFalse([r for r in self.rutas_de_instalar(m) if self.gemini in r])


class ModosDeAgy(Base):
    def test_solo_en_encargos_lleva_el_bloque_corto(self):
        self.con_agy()
        self.figma_para("codex")
        m = self.conf("agentes|claude,agy", "solo_encargos|agy")
        reglas = self.reglas("agy", m)
        self.assertIn(plantilla("agy-encargos"), reglas)
        self.assertNotIn("Tienes a la vez todos los MCP", reglas)
        self.assertNotIn("figma-puente", reglas)
        rutas = self.rutas_de_instalar(m)
        self.assertEqual([r for r in rutas if self.gemini in r or "skills-agy" in r or "figma-puente" in r],
                         [os.path.join(self.gemini, "config", "hooks.json")])

    def test_por_su_cuenta_sin_figma_no_hay_puente(self):
        self.con_agy()
        m = self.conf()                                      # sin catálogo
        self.assertNotIn("**Figma:**", self.reglas("agy", m))
        self.assertNotIn(os.path.join(self.home, ".local", "bin", "figma-puente"), self.rutas_de_instalar(m))
        self.sincronizar()
        self.assertFalse(any("figma-puente" in x.texto for x in self.lineas(maquina.cargar())))
        self.figma_para("agy")                               # Figma solo para agy: el puente no tiene a quién pasarlo
        self.assertFalse(instalar.figma_por_puente(maquina.cargar()))
        for agentes in (("codex",), ("claude",), ("codex", "agy")):
            self.figma_para(*agentes)
            m = maquina.cargar()
            self.assertTrue(instalar.figma_por_puente(m), agentes)
            self.assertIn("**Figma:**", self.reglas("agy", m))

    def test_con_el_catalogo_ilegible_sigue_como_estaba(self):
        """Una caída de la Drive o un JSON a medio editar no cambian Figma: manda lo que dicen las reglas de agy ya
        escritas. Antes daba «sí» solo porque el catálogo existía (codex review del PR #6, P2)."""
        self.con_agy()
        roto = '{"servidores": {"figma": '
        escribir(self.u("Cerebro", "mcp.json"), roto)
        self.assertFalse(instalar.figma_por_puente(self.conf()))           # sin reglas de agy escritas todavía
        self.figma_para("codex")
        self.sincronizar()                                                 # sus reglas, con el punto de Figma
        escribir(self.u("Cerebro", "mcp.json"), roto)
        m = maquina.cargar()
        self.assertTrue(instalar.figma_por_puente(m))
        self.assertIn("**Figma:**", self.reglas("agy", m))
        escribir(self.u("Cerebro", "mcp.json"), json.dumps({"servidores": {}}))
        self.sincronizar()                                                 # sin Figma, y el enlace se queda
        escribir(self.u("Cerebro", "mcp.json"), roto)
        m = maquina.cargar()
        self.assertFalse(instalar.figma_por_puente(m))
        self.assertNotIn("**Figma:**", self.reglas("agy", m))
        self.assertNotIn(os.path.join(self.home, ".local", "bin", "figma-puente"), self.rutas_de_instalar(m))

    def test_solo_encargos_sin_claude_es_un_error(self):
        m = self.conf("agentes|agy", "solo_encargos|agy")
        self.assertTrue(any("necesita «claude»" in e for e in m.errores), m.errores)


class Doctor(Base):
    def avisos_de(self, m, texto):
        return [x for x in self.lineas(m) if x.simbolo == "⚠" and texto in x.texto]

    def test_agy_sin_instalar_es_info_y_en_el_path_falta_es_aviso(self):
        m = self.conf()
        self.assertFalse(self.avisos_de(m, "agy no está en el PATH"))
        self.con_agy()                                       # instalado, pero su programa no está en el PATH
        aviso = self.avisos_de(maquina.cargar(), "agy no está en el PATH")
        self.assertEqual(len(aviso), 1)
        self.assertIn("ponlo en el PATH", aviso[0].remedio)

    def test_solo_encargos_sin_el_plugin_avisa(self):
        self.con_agy()
        m = self.conf("agentes|claude,agy", "solo_encargos|agy")
        aviso = self.avisos_de(m, "sin el plugin agy")
        self.assertEqual(len(aviso), 1)
        self.assertIn("claude plugin install agy@agy-marketplace --scope user", aviso[0].remedio)
        self.con_plugin_agy(activo=False)                    # instalado, pero apagado: lo mismo
        self.assertTrue(self.avisos_de(maquina.cargar(), "sin el plugin agy"))
        self.con_plugin_agy()
        self.assertFalse(self.avisos_de(maquina.cargar(), "sin el plugin agy"))
        self.assertFalse(self.avisos_de(self.conf("agentes|claude,agy"), "sin el plugin agy"))   # modo completo

    def test_sin_launchd_ni_systemd_avisa_del_temporizador(self):
        del os.environ["AGENTES_SIN_TEMPORIZADOR"]
        os.environ["AGENTES_PLATAFORMA"] = "freebsd"
        self.assertFalse(instalar.temporizador_posible())
        self.assertEqual(len(self.avisos_de(self.conf(), "sin temporizador")), 1)
        os.environ["AGENTES_PLATAFORMA"] = "darwin"
        self.assertTrue(instalar.temporizador_posible())
        with mock.patch.object(instalar.shutil, "which", return_value=None):
            os.environ["AGENTES_PLATAFORMA"] = "linux"
            self.assertFalse(instalar.temporizador_posible())


class SinClaude(Base):
    """Claude Code, como agy y Codex: si no está, no recibe nada, y el doctor solo falla si no queda ningún agente."""

    def test_se_encuentra_en_el_path_o_donde_lo_dejan_sus_instaladores(self):
        self.assertTrue(instalar.instalado("claude"))         # el de apoyo, en ~/.local/bin, fuera del PATH
        self.sin_claude()
        self.assertFalse(instalar.instalado("claude"))
        en_el_path = os.path.join(self.tmp, "bin")
        os.environ["PATH"] = en_el_path + ":/usr/bin:/bin"
        for d in (en_el_path, os.path.join(self.home, ".claude", "local"),                  # el «local» de antes
                  os.path.join(self.home, ".nvm", "versions", "node", "v22.1.0", "bin")):   # npm, con nvm
            b = os.path.join(d, "claude")
            escribir(b, "#!/bin/sh\n")
            self.assertFalse(instalar.instalado("claude"), d)       # sin permiso para ejecutarlo, no cuenta
            os.chmod(b, 0o755)
            self.assertTrue(instalar.instalado("claude"), d)
            os.remove(b)

    def test_no_se_le_escribe_nada_y_se_monta_cuando_aparece(self):
        self.con_agy()
        self.sin_claude()
        m = self.conf()
        self.assertEqual([c.agente for c in generar.planear(m)], ["agy"])
        ajustes = os.path.join(self.home, ".claude", "settings.json")
        self.assertNotIn(ajustes, self.rutas_de_instalar(m))
        self.sincronizar()
        self.assertFalse(os.path.exists(ajustes))
        self.assertFalse(os.path.exists(generar.destino("claude", m)))
        self.con_claude()                                    # se instala después: la próxima pasada lo monta
        m = maquina.cargar()
        self.assertEqual([c.agente for c in generar.planear(m)], ["claude", "agy"])
        self.assertIn(ajustes, self.rutas_de_instalar(m))

    def test_el_doctor_lo_da_como_info_si_hay_otro_agente(self):
        self.con_agy()
        self.sin_claude()
        # Los permisos de sus credenciales se miran aunque no esté: el archivo sigue ahí. Aquí, como deben estar.
        os.chmod(os.environ["AGENTES_CLAUDE_JSON"], 0o600)
        self.sincronizar()
        ls = self.lineas(maquina.cargar())
        self.assertEqual([x.texto for x in ls if "claude" in x.texto.lower() and x.simbolo in ("✗", "⚠")], [])
        [linea] = [x for x in ls if x.texto == "Claude Code no está instalado (es opcional)"]
        self.assertEqual(linea.simbolo, "·")
        self.assertIn("curl -fsSL https://claude.ai/install.sh | bash", linea.remedio)
        self.assertFalse([x for x in ls if "ningún agente" in x.texto])

    def test_sin_ningun_agente_el_doctor_da_un_fallo(self):
        self.sin_claude()
        [linea] = [x for x in self.lineas(self.conf()) if "ningún agente" in x.texto]
        self.assertEqual(linea.simbolo, "✗")
        self.con_codex()
        self.assertFalse([x for x in self.lineas(maquina.cargar()) if "ningún agente" in x.texto])

    def test_solo_encargos_sin_claude_avisa(self):
        self.con_agy()
        self.sin_claude()
        m = self.conf("solo_encargos|agy")
        [linea] = [x for x in self.lineas(m) if x.texto.startswith("solo_encargos|agy sin Claude Code")]
        self.assertEqual(linea.simbolo, "⚠")
        self.assertIn("quita «solo_encargos|agy»", linea.remedio)


class Init(Base):
    def leer_conf(self):
        with open(os.environ["AGENTES_MAQUINA_CONF"], encoding="utf-8") as fh:
            return fh.read()

    def test_elige_los_agentes(self):
        res = onboarding.init_maquina(drive=self.drive, agentes="claude,agy", solo_encargos="agy",
                                      sin_agy="Study,Client B", force=True)
        self.assertTrue(res["wrote_conf"])
        conf = self.leer_conf()
        for linea in ("agentes|claude,agy\n", "solo_encargos|agy\n", "sin_agy|Study,Client B\n"):
            self.assertIn(linea, conf)
        m = maquina.cargar()
        self.assertEqual(m.errores, [])
        self.assertTrue(m.solo_en_encargos("agy"))
        self.assertEqual(m.sin_agy, ("Study", "Client B"))

    def test_una_combinacion_que_no_casa_no_escribe_nada(self):
        antes = self.leer_conf()
        with self.assertRaises(ValueError) as e:
            onboarding.init_maquina(drive=self.drive, agentes="agy", solo_encargos="agy", force=True)
        self.assertIn("necesita «claude»", str(e.exception))
        self.assertEqual(self.leer_conf(), antes)
        with contextlib.redirect_stderr(io.StringIO()) as err:
            self.assertEqual(cli.main(["init", "--agentes", "claude", "--solo-encargos", "agy", "--force"]), 2)
        self.assertIn("no está en «agentes»", err.getvalue())
        self.assertEqual(self.leer_conf(), antes)

    def test_con_la_conf_ya_hecha_no_la_cambia_y_lo_dice(self):
        antes = self.leer_conf()
        res = onboarding.init_maquina(agentes="claude", sin_agy="Study")
        self.assertEqual(res["sin_aplicar"], ["agentes|claude", "sin_agy|Study"])
        self.assertEqual(self.leer_conf(), antes)
        with contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(cli.main(["init", "--agentes", "claude"]), 0)
        self.assertIn("no apliqué agentes|claude", out.getvalue())


if __name__ == "__main__":
    unittest.main()
