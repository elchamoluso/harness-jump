"""El kit en las otras máquinas: los agentes que se permiten (G-3), ~/.claude en la Drive, launchd en la Mac y el
systemd de usuario en Linux."""

import json
import os
import plistlib
from unittest import mock

from apoyo import Entorno, escribir
from agentes import doctor, ficha, generar, hook, instalar, maquina


class OtrasMaquinas(Entorno):
    def setUp(self):
        super().setUp()
        os.environ["AGENTES_GEMINI_DIR"] = os.path.join(self.home, ".gemini")
        os.makedirs(os.environ["AGENTES_GEMINI_DIR"])          # hay un ~/.gemini, aunque agy no se permita
        escribir(self.u("Cerebro", "AGENTS.md"), "# Cerebro\n\n- Regla común.\n")
        self.conf = os.environ["AGENTES_MAQUINA_CONF"]

    def conf_mas(self, *lineas):
        with open(self.conf, "a", encoding="utf-8") as fh:
            fh.write("".join(linea + "\n" for linea in lineas))
        return maquina.cargar()

    def test_con_g3_solo_se_sincroniza_claude(self):
        m = self.conf_mas("agentes|claude")
        self.assertTrue(m.permite("claude"))
        self.assertFalse(m.permite("agy"))
        self.assertEqual([c.agente for c in generar.planear(m)], ["claude"])
        self.assertEqual(list(generar.al_dia(m)), ["claude"])
        rutas = [ruta for _, ruta, _ in instalar.planear(m)]
        self.assertFalse(any(".gemini" in r or ".codex" in r for r in rutas))
        salida = json.loads(hook.principal("agy", json.dumps({"workspacePaths": [self.home]})))
        self.assertIn("En esta máquina no se permite agy", salida["injectSteps"][0]["systemMessage"]["systemMessage"])

    def test_un_agente_que_no_existe_es_un_error(self):
        m = self.conf_mas("agentes|claude,gemini")
        self.assertTrue(any("gemini" in e for e in m.errores))
        self.assertEqual(m.agentes, ("claude",))

    def test_las_reglas_de_claude_en_otro_archivo(self):
        m = self.conf_mas("reglas_claude|~/.claude/harness-jump.md")
        c = {c.agente: c for c in generar.planear(m)}["claude"]
        self.assertEqual(c.ruta, os.path.join(self.home, ".claude", "harness-jump.md"))
        generar.escribir(c)
        self.assertFalse(os.path.exists(os.path.join(self.home, ".claude", "CLAUDE.md")))
        self.assertTrue(generar.al_dia(m)["claude"])

    def test_el_doctor_mira_que_el_claude_md_importe_las_reglas(self):
        # Con reglas_claude en otro archivo, Claude Code solo las lee si su CLAUDE.md las importa.
        m = self.conf_mas("reglas_claude|~/.claude/harness-jump.md")
        generar.escribir({c.agente: c for c in generar.planear(m)}["claude"])
        claude_md = os.path.join(self.home, ".claude", "CLAUDE.md")

        def importa():
            return [x for x in dict(doctor.comprobar(m))["Reglas globales"] if "importa" in x.texto]

        [sin] = importa()                                      # no hay CLAUDE.md
        self.assertEqual(sin.simbolo, "✗")
        self.assertIn("@~/.claude/harness-jump.md", sin.remedio)
        escribir(claude_md, "# Mis reglas\n\n```\n@~/.claude/harness-jump.md\n```\n")   # en un bloque de código no vale
        self.assertEqual([x.simbolo for x in importa()], ["✗"])
        escribir(claude_md, "# Mis reglas\n\n@~/.claude/harness-jump.md\n")
        self.assertEqual([x.simbolo for x in importa()], ["✓"])
        escribir(claude_md, "@~/.claude/otras.md\n")           # importado desde otro archivo importado
        escribir(os.path.join(self.home, ".claude", "otras.md"), "- otra\n@harness-jump.md\n")
        self.assertEqual([x.simbolo for x in importa()], ["✓"])
        m = maquina.cargar()
        with open(self.conf, encoding="utf-8") as fh:
            sin_reglas = fh.read().replace("reglas_claude|~/.claude/harness-jump.md\n", "")
        with open(self.conf, "w", encoding="utf-8") as fh:
            fh.write(sin_reglas)
        m = maquina.cargar()                                   # en su sitio de siempre, no hay nada que importar
        self.assertEqual([x for x in dict(doctor.comprobar(m))["Reglas globales"] if "importa" in x.texto], [])

    def test_el_doctor_no_cuenta_lo_que_va_en_codigo(self):
        # Claude Code no lee importaciones dentro del código de Markdown: ni en los bloques con ``` o con ~~~, ni en el
        # código en línea, que puede seguir en la línea siguiente de su párrafo (codex review del PR #7, P2).
        m = self.conf_mas("reglas_claude|~/.claude/harness-jump.md")
        generar.escribir({c.agente: c for c in generar.planear(m)}["claude"])
        claude_md = os.path.join(self.home, ".claude", "CLAUDE.md")
        linea = "@~/.claude/harness-jump.md"
        casos = [
            (f"~~~\n{linea}\n~~~\n", "✗"),                                       # bloque con ~~~
            (f"~~~~ md\n~~~\n{linea}\n~~~~\n", "✗"),                             # se cierra con ~~~~, no con ~~~
            (f"Pon `ver {linea} para las reglas` en tu CLAUDE.md.\n", "✗"),      # código en línea
            (f"Pon ``a ` {linea} b`` aquí.\n", "✗"),                             # con dos acentos graves
            (f"Pon `la línea\n{linea} y más` aquí.\n", "✗"),                     # sigue en la línea siguiente
            (f"````\n```\n````\n{linea}\n", "✓"),                                # ``` no cierra un bloque de ````
            (f"~~~\nx\n~~~\n{linea}\n", "✓"),                                     # después del bloque, sí
            (f"Una ` suelta.\n\n{linea}\n\nOtra ` suelta.\n", "✓"),              # no cruza de un párrafo a otro
            (f"`código` y después\n{linea}\n", "✓"),
        ]
        for texto, simbolo in casos:
            with self.subTest(texto=texto):
                escribir(claude_md, texto)
                self.assertEqual([x.simbolo for x in dict(doctor.comprobar(m))["Reglas globales"]
                                  if "importa" in x.texto], [simbolo])

    def test_nada_de_los_agentes_se_escribe_en_la_drive(self):
        # La Mac enlaza ~/.claude/CLAUDE.md y settings.json al cerebro de su My Drive, que leen otras máquinas.
        cerebro_mac = os.path.join(self.drive, "MyDrive", ".claude")
        escribir(os.path.join(cerebro_mac, "CLAUDE.md"), "a mano\n")
        escribir(os.path.join(cerebro_mac, "settings.json"), "{}\n")
        for nombre in ("CLAUDE.md", "settings.json"):
            os.symlink(os.path.join(cerebro_mac, nombre), os.path.join(self.home, ".claude", nombre))
        m = maquina.cargar()
        c = {c.agente: c for c in generar.planear(m)}["claude"]
        self.assertIn("está en la Drive", c.error)
        self.assertIn("reglas_claude|", c.error)
        aplicar = next(a for q, _, a in instalar.planear(m) if "agentes hook claude" in q)
        with self.assertRaises(RuntimeError):
            aplicar()
        with open(os.path.join(cerebro_mac, "settings.json"), encoding="utf-8") as fh:
            self.assertEqual(fh.read(), "{}\n")                    # intacto
        m = self.conf_mas("reglas_claude|~/.claude/harness-jump.md")
        self.assertIsNone({c.agente: c for c in generar.planear(m)}["claude"].error)

    def test_el_doctor_no_mira_agy_ni_codex_si_no_se_permiten(self):
        escribir(self.u("Cerebro", "mcp.json"),
                 json.dumps({"servidores": {"figma": {"url": "https://mcp.figma.com/mcp", "alcance": ["*"]}}}))
        m = self.conf_mas("agentes|claude")
        lineas = [linea for _, ls in doctor.comprobar(m) for linea in ls]
        self.assertFalse([x.texto for x in lineas if "mcp_config.json" in x.texto])
        self.assertIn(("·", "Codex no se permite en esta máquina (agentes|claude)"), [x[:2] for x in lineas])
        self.assertFalse([x.texto for x in lineas if x.simbolo == "✗" and ("agy" in x.texto or "Codex" in x.texto)])

    def test_la_ficha_no_ejecuta_los_agentes_que_no_se_permiten(self):
        # Un «agy» y un «codex» que dejan huella si alguien los ejecuta.
        huella = os.path.join(self.tmp, "ejecutados")
        bin_ = os.path.join(self.tmp, "bin")
        for nombre in ("agy", "codex"):
            escribir(os.path.join(bin_, nombre), f'#!/bin/sh\necho {nombre} >> "{huella}"\necho 9.9\n')
            os.chmod(os.path.join(bin_, nombre), 0o755)
        os.environ["PATH"] = bin_ + ":/usr/bin:/bin"
        texto = ficha.generar(self.conf_mas("agentes|claude"))
        self.assertFalse(os.path.exists(huella))
        self.assertIn("| agy | no se permite aquí |", texto)
        self.assertIn("| codex | no se permite aquí |", texto)

    def test_la_ficha_de_la_mac_dice_donde_esta_la_drive(self):
        # En la Mac no hay «drive|»: un montaje por cuenta y una línea «unidad|» por Unidad.
        escribir(self.conf, "maquina|pruebas\n"
                 f"compartidas|{self.compartidas}\n"
                 f"mydrive|{os.path.join(self.drive, 'MyDrive')}\n"
                 f"unidad|Workspace|{self.u('Workspace')}\n")
        lineas = ficha.generar(maquina.cargar(), versiones=False).splitlines()
        i = next((n for n, linea in enumerate(lineas) if linea.startswith("- **Drive:**")), None)
        self.assertIsNotNone(i, "la ficha no tiene la línea de la Drive")
        self.assertIn(self.compartidas, lineas[i])
        self.assertTrue(lineas[i + 1].startswith("  - Workspace: "))


class Launchd(Entorno):
    def setUp(self):
        super().setUp()
        del os.environ["AGENTES_SIN_TEMPORIZADOR"]
        os.environ["AGENTES_PLATAFORMA"] = "darwin"
        os.environ["AGENTES_LAUNCHD_DIR"] = os.path.join(self.home, "Library", "LaunchAgents")
        self.registro = os.path.join(self.tmp, "launchctl.log")
        self.cargados = os.path.join(self.tmp, "cargados")            # un archivo por etiqueta cargada
        bin_ = os.path.join(self.tmp, "bin")
        escribir(os.path.join(bin_, "launchctl"),
                 f'#!/bin/sh\necho "$@" >> "{self.registro}"\n'
                 f'case $1 in print) [ -f "{self.cargados}/$(basename "$2")" ] ;;\n'
                 f'  bootstrap) mkdir -p "{self.cargados}"; touch "{self.cargados}/$(basename "$3" .plist)" ;;\n'
                 f'  bootout) rm -f "{self.cargados}/$(basename "$2")" ;; esac\n')
        os.chmod(os.path.join(bin_, "launchctl"), 0o755)
        os.environ["PATH"] = bin_ + ":/usr/bin:/bin"

    def test_el_agente_de_launchd_de_la_mac(self):
        que, ruta, aplicar = instalar.temporizador()
        self.assertIn("launchd", que)
        aplicar()
        with open(ruta, "rb") as fh:
            plist = plistlib.load(fh)
        self.assertEqual(plist["ProgramArguments"], [os.path.join(self.home, ".local", "bin", "agentes"), "mantener"])
        self.assertEqual(plist["StartInterval"], 7200)
        self.assertTrue(plist["RunAtLoad"])
        with open(self.registro, encoding="utf-8") as fh:
            self.assertIn(f"bootstrap gui/{os.getuid()} {ruta}", fh.read())
        self.assertIsNone(instalar.temporizador())                  # escrito y cargado: nada que hacer

    def test_el_agente_con_la_etiqueta_de_antes_sale(self):
        """El agente de launchd que dejó el kit con su nombre de antes (com.agentes-global.mantener) sale: con los dos,
        «agentes mantener» correría dos veces."""
        viejo = os.path.join(os.environ["AGENTES_LAUNCHD_DIR"], "com.agentes-global.mantener.plist")
        escribir(viejo, "<plist/>\n")
        escribir(os.path.join(self.cargados, "com.agentes-global.mantener"), "")
        que, ruta, aplicar = instalar.temporizador()
        aplicar()
        self.assertEqual(os.path.basename(ruta), "com.harness-jump.mantener.plist")
        self.assertFalse(os.path.exists(viejo))
        with open(self.registro, encoding="utf-8") as fh:
            self.assertIn(f"bootout gui/{os.getuid()}/com.agentes-global.mantener", fh.read())
        self.assertIsNone(instalar.temporizador())


class Systemd(Entorno):
    """El timer del systemd de usuario, con un systemctl de mentira: apunta las órdenes, recuerda si el timer está
    activado y contesta «show» con lo que le dejen en un archivo."""

    def setUp(self):
        super().setUp()
        del os.environ["AGENTES_SIN_TEMPORIZADOR"]
        os.environ["AGENTES_PLATAFORMA"] = "linux"
        os.environ["AGENTES_SYSTEMD_DIR"] = os.path.join(self.home, ".config", "systemd", "user")
        posible = mock.patch.object(instalar, "temporizador_posible", return_value=True)    # haya o no systemd aquí
        posible.start()
        self.addCleanup(posible.stop)
        self.registro = os.path.join(self.tmp, "systemctl.log")
        self.activado = os.path.join(self.tmp, "activado")
        self.estado = os.path.join(self.tmp, "timer.show")              # lo que contesta «systemctl --user show»
        self.en_marcha = os.path.join(self.tmp, "en-marcha.show")       # un timer que espera su próxima vez
        escribir(self.en_marcha, "ActiveState=active\nSubState=waiting\nNextElapseUSecMonotonic=8h 17min\n"
                                 "NextElapseUSecRealtime=\n")
        bin_ = os.path.join(self.tmp, "bin")
        escribir(os.path.join(bin_, "systemctl"),
                 f'#!/bin/sh\nshift\necho "$@" >> "{self.registro}"\ncase $1 in\n'
                 f'  is-enabled) if [ -f "{self.activado}" ]; then echo enabled; else echo disabled; exit 1; fi ;;\n'
                 f'  enable) touch "{self.activado}"; [ "$2" = --now ] && cp "{self.en_marcha}" "{self.estado}" ;;\n'
                 f'  start|restart) cp "{self.en_marcha}" "{self.estado}" ;;\n'
                 f'  show) cat "{self.estado}" 2>/dev/null || printf "ActiveState=inactive\\nSubState=dead\\n" ;;\n'
                 f'esac\nexit 0\n')
        os.chmod(os.path.join(bin_, "systemctl"), 0o755)
        os.environ["PATH"] = bin_ + ":/usr/bin:/bin"

    def ordenes(self):
        """Las órdenes a systemctl que cambian algo, por orden."""
        with open(self.registro, encoding="utf-8") as fh:
            return [o for o in fh.read().splitlines() if not o.startswith(("is-enabled", "show"))]

    def atascar(self, **cambios):
        """Lo que da systemd de un timer activado de nuevo con el arranque ya pasado y sin una pasada del servicio de
        la que contar: en marcha, pero «elapsed» y sin próxima vez."""
        v = {"ActiveState": "active", "SubState": "elapsed", "NextElapseUSecMonotonic": "infinity",
             "NextElapseUSecRealtime": ""}
        v.update(cambios)
        escribir(self.estado, "".join(f"{k}={x}\n" for k, x in v.items()))

    def instalado(self):
        que, ruta, aplicar = instalar.temporizador()
        aplicar()
        return ruta

    def test_el_timer_cuenta_desde_que_se_pone_en_marcha(self):
        """OnActiveSec, y no OnBootSec: activado con la máquina ya encendida (al reinstalar, o tras un «disable --now»),
        tiene así su primera vuelta a los 5 min. Con OnBootSec ya pasado, systemd lo dejaba sin próxima vez."""
        with open(self.instalado(), encoding="utf-8") as fh:
            timer = fh.read()
        self.assertIn("OnActiveSec=5min", timer)
        self.assertNotIn("OnBootSec", timer)
        self.assertIn("OnUnitActiveSec=2h", timer)
        self.assertEqual(self.ordenes(), ["daemon-reload", "enable agentes-mantener.timer",
                                          "restart agentes-mantener.timer"])
        self.assertIsNone(instalar.temporizador())          # escrito, activado y con próxima vez: nada que hacer
        self.assertIsNone(instalar.temporizador_atascado())

    def test_sin_proxima_vez_se_vuelve_a_poner_en_marcha(self):
        self.instalado()
        self.atascar()
        cambio = instalar.temporizador()
        self.assertIsNotNone(cambio, "un timer sin próxima vez no se puede quedar así")
        self.assertIn("sin próxima vez", cambio[0])
        cambio[2]()
        self.assertEqual(self.ordenes()[-1], "restart agentes-mantener.timer")
        self.assertIsNone(instalar.temporizador())

    def test_parado_tambien(self):
        self.instalado()
        self.atascar(ActiveState="inactive", SubState="dead")
        cambio = instalar.temporizador()
        self.assertIsNotNone(cambio, "un timer activado pero parado no se puede quedar así")
        self.assertIn("parado", cambio[0])

    def test_mientras_corre_el_mantenimiento_no_se_toca(self):
        """Con el servicio en marcha, lanzado por el timer, systemd tampoco le da próxima vez (SubState=running). No es
        un atasco: «agentes mantener» pasa por temporizador(), y reiniciarlo ahí adelantaría la vuelta siguiente."""
        self.instalado()
        self.atascar(SubState="running")
        self.assertIsNone(instalar.temporizador())
        self.assertIsNone(instalar.temporizador_atascado())

    def test_el_doctor_avisa_del_timer_sin_proxima_vez(self):
        self.instalado()
        self.atascar()
        lineas = [x for _, ls in doctor.comprobar(maquina.cargar()) for x in ls]
        avisos = [x.texto for x in lineas if x.simbolo == "⚠" and "agentes-mantener" in x.texto]
        self.assertEqual(len(avisos), 1, avisos)
        self.assertIn("sin próxima vez", avisos[0])
