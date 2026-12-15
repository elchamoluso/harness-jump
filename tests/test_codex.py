"""Codex: su config.toml, su hook, sus reglas, sus skills y su shim; y la cascada con sus marcas de raíz."""

import json
import os
import shutil
import subprocess
import unittest

from apoyo import KIT, Entorno, contexto_codex, escribir
from agentes import codex, envguard, hook, instrucciones as ins, toml_simple
from agentes.maquina import cargar
from agentes.proyectos import Mapa

CON_TOML = unittest.skipUnless(toml_simple.disponible(), "sin tomllib (Python < 3.11)")


@CON_TOML
class Toml(unittest.TestCase):
    def test_ida_y_vuelta(self):
        texto = (
            'model = "gpt-5.5"\n'
            'notify = ["a", "b"]\n'
            '[projects."/mnt/x/Study"]\n'
            'trust_level = "trusted"\n'
            '[hooks.state."/h/.codex/hooks.json:session_start:0:0"]\n'
            'trusted_hash = "sha256:abc"\n'
            '[mcp_servers.study-mcp]\n'
            'command = "study-mcp"\n'
            'args = ["--x", "comillas \\" y \\\\ barra", "ñ"]\n'
            'env = { A = "1" }\n'
            '[[skills.config]]\n'
            'path = "/a"\n'
            'enabled = false\n'
            '[tui]\n'
        )
        datos = toml_simple.cargar(texto)
        vuelta = toml_simple.volcar(datos, ["una cabecera"])
        self.assertTrue(vuelta.startswith("# una cabecera\n"))
        self.assertEqual(toml_simple.cargar(vuelta), datos)


class EntornoCodex(Entorno):
    """Con un Codex «instalado» de mentira en ~/.local/opt/codex, que no valida nada."""

    def setUp(self):
        super().setUp()
        b = os.path.join(self.home, ".local", "opt", "codex", "bin", "codex")
        escribir(b, "#!/bin/sh\nexit 0\n")
        os.chmod(b, 0o755)
        os.environ["AGENTES_CODEX_SIN_VALIDAR"] = "1"
        self.maquina = cargar()
        self.mapa = Mapa(self.maquina)
        self.codex_home = os.environ["CODEX_HOME"]


@CON_TOML
class Config(EntornoCodex):
    def test_marcadores_salen_del_mapa(self):
        self.assertEqual(codex.marcadores(self.mapa), [".git", ".claude/memory/MEMORY.md", "memoria/MEMORY.md"])

    def test_fija_lo_suyo_y_respeta_lo_demas(self):
        ruta = os.path.join(self.codex_home, "config.toml")
        escribir(ruta, 'model = "gpt-5.5"\nproject_doc_max_bytes = 1000\n\n[projects."/x"]\ntrust_level = "trusted"\n\n'
                       '[hooks.state."k"]\ntrusted_hash = "sha256:abc"\n\n[features]\nhooks = true\n\n'
                       '[sandbox_workspace_write]\nwritable_roots = ["/mnt/shared/GoogleDrive"]\n')
        que, _, aplicar = codex.planear_config(self.maquina, self.mapa)
        self.assertIn("project_doc_max_bytes", que)
        aplicar()
        with open(ruta, encoding="utf-8") as fh:
            d = toml_simple.cargar(fh.read())
        self.assertEqual(d["model"], "gpt-5.5")                               # lo de Codex y el usuario se queda
        self.assertEqual(d["projects"]["/x"]["trust_level"], "trusted")
        self.assertEqual(d["hooks"]["state"]["k"]["trusted_hash"], "sha256:abc")
        self.assertEqual(d["features"], {"hooks": True, "memories": False})
        self.assertEqual(d["project_doc_max_bytes"], codex.MAX_BYTES_DOCS)
        self.assertEqual(d["project_doc_fallback_filenames"], ["CLAUDE.md"])
        # Sin «sandbox_codex|apagar», el sandbox es cosa del usuario: ni se apaga ni se le quitan sus raíces.
        self.assertNotIn("sandbox_mode", d)
        self.assertEqual(d["sandbox_workspace_write"], {"writable_roots": ["/mnt/shared/GoogleDrive"]})
        self.assertIsNone(codex.planear_config(self.maquina, self.mapa))      # idempotente
        self.assertTrue(os.path.exists(ruta + ".antes-agentes"))

    def test_respeta_el_sandbox_que_puso_el_usuario(self):
        ruta = os.path.join(self.codex_home, "config.toml")
        escribir(ruta, 'sandbox_mode = "workspace-write"\n')
        _, _, aplicar = codex.planear_config(self.maquina, self.mapa)
        aplicar()
        with open(ruta, encoding="utf-8") as fh:
            self.assertEqual(toml_simple.cargar(fh.read())["sandbox_mode"], "workspace-write")

    def test_con_sandbox_codex_apagar_lo_apaga(self):
        escribir(os.environ["AGENTES_MAQUINA_CONF"], f"maquina|pruebas\ndrive|{self.drive}\nsandbox_codex|apagar\n")
        maquina = cargar()
        self.assertEqual(maquina.errores, [])
        self.assertTrue(maquina.apaga_sandbox_codex)
        ruta = os.path.join(self.codex_home, "config.toml")
        escribir(ruta, '[sandbox_workspace_write]\nwritable_roots = ["/mnt/shared/GoogleDrive"]\n')
        que, _, aplicar = codex.planear_config(maquina, Mapa(maquina))
        self.assertIn("sandbox_mode", que)
        aplicar()
        with open(ruta, encoding="utf-8") as fh:
            d = toml_simple.cargar(fh.read())
        self.assertEqual(d["sandbox_mode"], "danger-full-access")
        self.assertEqual(d["sandbox_workspace_write"], {"network_access": True})   # sin las raíces de antes
        self.assertIsNone(codex.planear_config(maquina, Mapa(maquina)))

    def test_config_ilegible_no_se_toca(self):
        ruta = os.path.join(self.codex_home, "config.toml")
        escribir(ruta, "esto = no es toml [\n")
        que, _, aplicar = codex.planear_config(self.maquina, self.mapa)
        self.assertIn("no se puede leer", que)
        with self.assertRaises(RuntimeError):
            aplicar()
        with open(ruta, encoding="utf-8") as fh:
            self.assertEqual(fh.read(), "esto = no es toml [\n")


class SandboxEnLaConf(EntornoCodex):
    """Lo que no lee ni escribe config.toml no se salta sin tomllib (Python 3.9 y 3.10)."""

    def test_sandbox_codex_con_un_valor_que_no_existe(self):
        escribir(os.environ["AGENTES_MAQUINA_CONF"], f"maquina|pruebas\ndrive|{self.drive}\nsandbox_codex|nunca\n")
        maquina = cargar()
        self.assertFalse(maquina.apaga_sandbox_codex)
        self.assertTrue(any("sandbox_codex" in e and "respetar" in e and "apagar" in e for e in maquina.errores))


class Hooks(EntornoCodex):
    def test_anade_el_suyo_y_respeta_los_demas(self):
        ruta = os.path.join(self.codex_home, "hooks.json")
        otro = {"matcher": "startup", "hooks": [{"type": "command", "command": "echo hola"}]}
        escribir(ruta, json.dumps({"hooks": {"SessionStart": [otro], "Stop": [otro]}}))
        codex.planear_hooks()[2]()
        with open(ruta, encoding="utf-8") as fh:
            d = json.load(fh)
        self.assertEqual(d["hooks"]["Stop"], [otro])
        self.assertEqual(d["hooks"]["SessionStart"][0], otro)               # en su sitio: su confianza no se pierde
        nuestro = d["hooks"]["SessionStart"][1]["hooks"][0]
        self.assertEqual(nuestro["command"], codex.ORDEN_HOOK)
        self.assertEqual(nuestro["additionalContextLimit"], codex.LIMITE_CONTEXTO)
        self.assertIsNone(codex.planear_hooks())

    @CON_TOML
    def test_sabe_si_esta_confiado(self):
        codex.planear_hooks()[2]()
        self.assertIs(codex.hook_confiado(), False)
        escribir(os.path.join(self.codex_home, "config.toml"),
                 f'[hooks.state."{self.codex_home}/hooks.json:session_start:0:0"]\ntrusted_hash = "sha256:x"\n')
        self.assertIs(codex.hook_confiado(), True)


class Reglas(EntornoCodex):
    def test_reglas(self):
        codex.planear_reglas()[2]()
        with open(os.path.join(self.codex_home, "rules", "agentes.rules"), encoding="utf-8") as fh:
            t = fh.read()
        self.assertIn('pattern = ["gws", "auth", "login"],\n    decision = "forbidden"', t)
        self.assertIn('pattern = ["git", "push"],\n    decision = "prompt"', t)
        self.assertNotIn('"+send"', t)                       # los atajos de gws hacen borradores con --draft
        self.assertIsNone(codex.planear_reglas())


class Skills(EntornoCodex):
    def test_un_enlace_por_skill_sin_las_de_claude_ai_ni_pisar_otras(self):
        sk = os.path.join(self.home, ".claude", "skills")
        for n in ("una", "otra", os.path.join("synced", "x", "remota")):
            escribir(os.path.join(sk, n, "SKILL.md"), "---\nname: x\n---\n")
        ajena = os.path.join(self.home, ".codex", "skills", "otra")
        escribir(os.path.join(ajena, "SKILL.md"), "hecha a mano")
        que, _, aplicar = codex.planear_skills()
        self.assertIn("ocupadas por otras: otra", que)
        aplicar()
        una = os.path.join(self.home, ".codex", "skills", "una")
        self.assertEqual(os.readlink(una), os.path.join(sk, "una"))
        self.assertFalse(os.path.islink(ajena))                               # la ajena sigue igual
        self.assertFalse(os.path.lexists(os.path.join(self.home, ".codex", "skills", "synced")))
        self.assertIsNone(codex.planear_skills())
        shutil.rmtree(os.path.join(sk, "una"))                                # si la skill se va, su enlace también
        codex.planear_skills()[2]()
        self.assertFalse(os.path.lexists(una))

    def test_se_mudan_desde_agents_skills_sin_tocar_lo_ajeno(self):
        """Hasta el 2026-10-20 iban en ~/.agents/skills, que agy abierto en ~ toma por skills del proyecto."""
        sk = os.path.join(self.home, ".claude", "skills")
        escribir(os.path.join(sk, "una", "SKILL.md"), "---\nname: una\n---\n")
        vieja = os.path.join(self.home, ".agents", "skills")
        os.makedirs(vieja)
        os.symlink(os.path.join(sk, "una"), os.path.join(vieja, "una"))
        escribir(os.path.join(vieja, "de-npx", "SKILL.md"), "de npx skills")
        escribir(os.path.join(self.home, ".codex", ".agentes-skills.json"),
                 json.dumps({"enlaces": {"una": os.path.join(sk, "una")}}))      # el registro de antes, sin «dir»
        que, _, aplicar = codex.planear_skills()
        self.assertIn("1 se mudan desde ~/.agents/skills", que)
        aplicar()
        self.assertFalse(os.path.lexists(os.path.join(vieja, "una")))
        self.assertTrue(os.path.isfile(os.path.join(vieja, "de-npx", "SKILL.md")))
        self.assertEqual(os.readlink(os.path.join(self.home, ".codex", "skills", "una")), os.path.join(sk, "una"))
        self.assertIsNone(codex.planear_skills())

    def test_security_audit_va_copiada_y_al_dia(self):
        """Avisa cuando se llega a su carpeta por un enlace (modules/security-audit): Codex lleva su propia copia."""
        sk = os.path.join(self.home, ".claude", "skills")
        origen = os.path.join(sk, "security-audit")
        escribir(os.path.join(origen, "SKILL.md"), "---\nname: security-audit\n---\n")
        escribir(os.path.join(origen, "scripts", "advise.cjs"), "v1\n")
        escribir(os.path.join(sk, "una", "SKILL.md"), "---\nname: una\n---\n")
        que, _, aplicar = codex.planear_skills()
        self.assertIn("2 skills globales", que)
        self.assertIn("copiadas, no enlazadas: security-audit", que)
        aplicar()
        copia = os.path.join(self.home, ".codex", "skills", "security-audit")
        script = os.path.join(copia, "scripts", "advise.cjs")
        self.assertFalse(os.path.islink(copia))
        self.assertTrue(os.path.islink(os.path.join(self.home, ".codex", "skills", "una")))

        def leer(ruta):
            with open(ruta, encoding="utf-8") as fh:
                return fh.read()
        self.assertEqual(leer(script), "v1\n")
        registro = json.loads(leer(os.path.join(self.home, ".codex", ".agentes-skills.json")))
        self.assertEqual(sorted(registro["enlaces"]), ["una"])
        self.assertEqual(registro["copias"]["security-audit"]["origen"], origen)
        self.assertIsNone(codex.planear_skills())
        escribir(os.path.join(origen, "scripts", "advise.cjs"), "v2\n")      # cambia la de Claude: se renueva
        codex.planear_skills()[2]()
        self.assertEqual(leer(script), "v2\n")
        escribir(script, "tocada\n")                                          # alguien toca la copia: vuelve
        codex.planear_skills()[2]()
        self.assertEqual(leer(script), "v2\n")
        self.assertIsNone(codex.planear_skills())
        self.assertEqual([n for n in os.listdir(os.path.dirname(copia)) if n.startswith(".")], [], "sin restos")
        shutil.rmtree(origen)                                                  # si se va la de Claude, la copia también
        codex.planear_skills()[2]()
        self.assertFalse(os.path.lexists(copia))
        self.assertEqual(json.loads(leer(os.path.join(self.home, ".codex", ".agentes-skills.json")))["copias"], {})

    def test_la_copia_para_codex_no_sale_de_la_skill(self):
        """C28: la copia sigue los enlaces, pero sin salir de la carpeta de la skill de Claude."""
        from agentes import guardian
        origen = os.path.join(self.home, ".claude", "skills", "security-audit")
        escribir(os.path.join(origen, "SKILL.md"), "---\nname: security-audit\n---\n")
        fuera = os.path.join(self.tmp, "fuera", "id_rsa")
        escribir(fuera, "NO-ES-UNA-CLAVE")
        os.symlink(fuera, os.path.join(origen, "datos"))
        _, _, aplicar = codex.planear_skills()
        with self.assertRaisesRegex(guardian.Error, "un enlace sale"):
            aplicar()
        copia = os.path.join(self.home, ".codex", "skills")
        for d, _, archivos in os.walk(copia):
            for a in archivos:
                with open(os.path.join(d, a), encoding="utf-8", errors="replace") as fh:
                    self.assertNotIn("NO-ES-UNA-CLAVE", fh.read())

    def test_el_enlace_de_antes_pasa_a_copia_y_una_ajena_no_se_pisa(self):
        sk = os.path.join(self.home, ".claude", "skills")
        origen = os.path.join(sk, "security-audit")
        escribir(os.path.join(origen, "SKILL.md"), "---\nname: security-audit\n---\n")
        destino = os.path.join(self.home, ".codex", "skills")
        os.makedirs(destino)
        os.symlink(origen, os.path.join(destino, "security-audit"))
        escribir(os.path.join(self.home, ".codex", ".agentes-skills.json"),
                 json.dumps({"dir": destino, "enlaces": {"security-audit": origen}}))   # la enlazaba antes
        codex.planear_skills()[2]()
        self.assertFalse(os.path.islink(os.path.join(destino, "security-audit")))
        self.assertTrue(os.path.isfile(os.path.join(destino, "security-audit", "SKILL.md")))
        shutil.rmtree(os.path.join(destino, "security-audit"))
        escribir(os.path.join(self.home, ".codex", ".agentes-skills.json"), json.dumps({"dir": destino}))
        escribir(os.path.join(destino, "security-audit", "SKILL.md"), "la puso otro")        # ajena: no se toca
        self.assertIsNone(codex.planear_skills())
        escribir(os.path.join(sk, "una", "SKILL.md"), "---\nname: una\n---\n")
        que, _, aplicar = codex.planear_skills()
        self.assertIn("ya ocupadas por otras: security-audit", que)
        aplicar()
        with open(os.path.join(destino, "security-audit", "SKILL.md"), encoding="utf-8") as fh:
            self.assertEqual(fh.read(), "la puso otro")


class Shim(EntornoCodex):
    def test_enlaza_el_shim_y_no_pisa_un_archivo(self):
        codex.planear_shim()[2]()
        enlace = os.path.join(self.home, ".local", "bin", "codex")
        self.assertEqual(os.path.realpath(enlace), os.path.realpath(os.path.join(KIT, "bin", "codex-shim")))
        self.assertIsNone(codex.planear_shim())
        os.remove(enlace)
        escribir(enlace, "un codex de verdad")
        que, _, aplicar = codex.planear_shim()
        self.assertIn("no lo piso", que)
        with self.assertRaises(RuntimeError):
            aplicar()

    def test_sin_codex_no_hay_nada_que_hacer(self):
        shutil.rmtree(os.path.join(self.home, ".local", "opt"))
        self.assertEqual(codex.planear(self.maquina), [])

    def test_codex_shim_limpia_claves_ajenas_y_respeta_no_scrub(self):
        fake_codex = os.path.join(self.home, ".local", "opt", "codex", "bin", "codex")
        escribir(fake_codex, "#!/usr/bin/env python3\nimport json, os\nprint(json.dumps(dict(os.environ)))\n")
        os.chmod(fake_codex, 0o755)
        shim = os.path.join(KIT, "bin", "codex-shim")

        env = dict(os.environ)
        env.update(
            {
                "OPENAI_API_KEY": "sk-openai-keep",
                "ANTHROPIC_API_KEY": "sk-ant-drop",
                "GEMINI_API_KEY": "gm-drop",
                "CLOUDFLARE_API_TOKEN": "cf-drop",
                "GITHUB_TOKEN": "gh-drop",
                "CUSTOM_SERVICE_TOKEN": "tok-drop",
                "DB_PASSWORD": "pw-drop",
            }
        )
        r = subprocess.run([shim, "--version"], env=env, capture_output=True, text=True, timeout=15)
        self.assertEqual(r.returncode, 0, r.stderr)
        out = json.loads(r.stdout)
        self.assertEqual(out.get("OPENAI_API_KEY"), "sk-openai-keep")
        for k in set(envguard.SCRUB_ENV) - set(envguard.channel_keys("codex")):
            self.assertNotIn(k, out)
        self.assertNotIn("CUSTOM_SERVICE_TOKEN", out)
        self.assertNotIn("DB_PASSWORD", out)

        env["AGENTES_NO_SCRUB"] = "1"
        r2 = subprocess.run([shim, "--version"], env=env, capture_output=True, text=True, timeout=15)
        self.assertEqual(r2.returncode, 0, r2.stderr)
        out2 = json.loads(r2.stdout)
        self.assertEqual(out2.get("ANTHROPIC_API_KEY"), "sk-ant-drop")
        self.assertEqual(out2.get("GEMINI_API_KEY"), "gm-drop")


def ejecutable(ruta, texto):
    escribir(ruta, texto)
    os.chmod(ruta, 0o755)
    return ruta


class ShimSinBucles(Entorno):
    """P2-10 (revisión 4): sin «readlink -f», el shim se encontraba a sí mismo en el PATH y se lanzaba sin fin; una
    entrada relativa del PATH lanzaba un «codex» de la carpeta actual; y la versión salía de un package.json viejo del
    prefijo aunque el Codex que se lanza fuera otro."""

    SHIM = os.path.join(KIT, "bin", "codex-shim")

    def setUp(self):
        super().setUp()
        self.enlace = os.path.join(self.home, ".local", "bin", "codex")
        os.makedirs(os.path.dirname(self.enlace), exist_ok=True)
        os.symlink(self.SHIM, self.enlace)
        self.otro = os.path.join(self.tmp, "otro-bin")
        ejecutable(os.path.join(self.otro, "codex"), '#!/bin/sh\necho "codex-cli 0.163.0"\n')

    def lanzar(self, orden, path, cwd=None):
        env = dict(os.environ, PATH=path)
        try:
            return subprocess.run(orden, env=env, cwd=cwd, capture_output=True, text=True, timeout=10)
        except subprocess.TimeoutExpired:
            self.fail("el shim no acaba: se lanza a sí mismo")

    def test_sin_readlink_f_no_se_lanza_a_si_mismo(self):
        sin_readlink = os.path.join(self.tmp, "sin-readlink")
        ejecutable(os.path.join(sin_readlink, "readlink"), "#!/bin/sh\nexit 1\n")    # como macOS antes de 12.3
        base = f"{sin_readlink}:{os.path.dirname(self.enlace)}"
        r = self.lanzar([self.enlace, "--version"], f"{base}:{self.otro}:/usr/bin:/bin")
        self.assertEqual((r.returncode, r.stdout.strip()), (0, "codex-cli 0.163.0"), r.stderr)
        r = self.lanzar([self.enlace, "--version"], f"{base}:/usr/bin:/bin")
        self.assertEqual(r.returncode, 127, r.stderr)

    def test_una_entrada_relativa_del_path_no_cuenta(self):
        trabajo = os.path.join(self.tmp, "trabajo")
        ejecutable(os.path.join(trabajo, "codex"), "#!/bin/sh\necho malo\n")
        ejecutable(os.path.join(trabajo, "rel", "codex"), "#!/bin/sh\necho malo\n")
        for path in (".:/usr/bin:/bin", "rel:/usr/bin:/bin", ":/usr/bin:/bin"):
            with self.subTest(path=path):
                r = self.lanzar([self.SHIM, "--version"], path, cwd=trabajo)
                self.assertNotIn("malo", r.stdout)
                self.assertEqual(r.returncode, 127)
                antes = os.getcwd()
                os.environ["PATH"] = path
                os.chdir(trabajo)
                try:
                    self.assertIsNone(codex.real())
                finally:
                    os.chdir(antes)

    def test_el_prefijo_vale_solo_si_es_un_ejecutable(self):
        en_opt = os.path.join(self.home, ".local", "opt", "codex", "bin", "codex")
        os.environ["PATH"] = f"{self.otro}:/usr/bin:/bin"
        escribir(en_opt, "no es un ejecutable")
        self.assertEqual(codex.real(), os.path.join(self.otro, "codex"))
        os.remove(en_opt)
        os.makedirs(en_opt)                                     # una carpeta también tiene el permiso -x
        self.assertEqual(codex.real(), os.path.join(self.otro, "codex"))
        r = self.lanzar([self.SHIM, "--version"], os.environ["PATH"])
        self.assertEqual((r.returncode, r.stdout.strip()), (0, "codex-cli 0.163.0"), r.stderr)

    def test_la_version_es_la_del_codex_que_se_lanza(self):
        viejo = os.path.join(self.home, ".local", "opt", "codex", "lib", "node_modules", "@openai", "codex")
        escribir(os.path.join(viejo, "package.json"), json.dumps({"version": "0.150.0"}))   # sin bin/codex
        os.environ["PATH"] = f"{self.otro}:/usr/bin:/bin"
        self.assertEqual(codex.version(), "0.163.0")
        npm = os.path.join(self.tmp, "npm", "lib", "node_modules", "@openai", "codex")
        escribir(os.path.join(npm, "package.json"), json.dumps({"version": "0.164.0"}))
        js = ejecutable(os.path.join(npm, "bin", "codex.js"), "#!/bin/sh\necho codex-cli 9.9.9\n")
        os.makedirs(os.path.join(self.tmp, "npm", "bin"))
        os.symlink(js, os.path.join(self.tmp, "npm", "bin", "codex"))
        os.environ["PATH"] = f"{os.path.join(self.tmp, 'npm', 'bin')}:/usr/bin:/bin"
        self.assertEqual(codex.version(), "0.164.0")
        en_opt = ejecutable(os.path.join(self.home, ".local", "opt", "codex", "bin", "codex"), "#!/bin/sh\nexit 1\n")
        self.assertEqual((codex.real(), codex.version()), (en_opt, "0.150.0"))     # el del prefijo, con el suyo


class CodexDeNpmEnLocal(Entorno):
    """C30: con Codex instalado por npm con el prefijo ~/.local, ~/.local/bin/codex es su enlace a
    ../lib/node_modules/@openai/codex/bin/codex.js. El shim lo pisaba y luego no encontraba ningún Codex (127). Ahora
    el shim y real() miran ese sitio, y planear_shim() no pisa un enlace a un Codex que el shim no lanzaría."""

    def setUp(self):
        super().setUp()
        self.paquete = os.path.join(self.home, ".local", "lib", "node_modules", "@openai", "codex")
        self.js = ejecutable(os.path.join(self.paquete, "bin", "codex.js"), '#!/bin/sh\necho "codex-cli 0.170.0"\n')
        escribir(os.path.join(self.paquete, "package.json"), json.dumps({"version": "0.170.0"}))
        self.enlace = os.path.join(self.home, ".local", "bin", "codex")
        os.makedirs(os.path.dirname(self.enlace), exist_ok=True)
        os.symlink("../lib/node_modules/@openai/codex/bin/codex.js", self.enlace)    # como lo deja npm
        os.environ["PATH"] = f"{os.path.dirname(self.enlace)}:/usr/bin:/bin"

    def version_por_el_enlace(self):
        r = subprocess.run([self.enlace, "--version"], env=dict(os.environ), capture_output=True, text=True,
                           timeout=15)
        return r.returncode, r.stdout.strip()

    def test_el_shim_lanza_el_codex_que_enlazaba_npm(self):
        self.assertEqual(self.version_por_el_enlace(), (0, "codex-cli 0.170.0"))
        self.assertEqual(codex.real(), self.js)
        que, _, aplicar = codex.planear_shim()
        self.assertIn("el shim del kit", que)
        aplicar()
        self.assertEqual(os.path.realpath(self.enlace), os.path.realpath(os.path.join(KIT, "bin", "codex-shim")))
        self.assertIsNone(codex.planear_shim())
        self.assertEqual(self.version_por_el_enlace(), (0, "codex-cli 0.170.0"))
        self.assertEqual((codex.real(), codex.version()), (self.js, "0.170.0"))

    def test_no_pisa_el_unico_enlace_a_un_codex_que_el_shim_no_encontraria(self):
        shutil.rmtree(os.path.join(self.home, ".local", "lib"))
        aparte = ejecutable(os.path.join(self.tmp, "aparte", "codex"), '#!/bin/sh\necho "codex-cli 0.171.0"\n')
        os.remove(self.enlace)
        os.symlink(aparte, self.enlace)
        que, _, aplicar = codex.planear_shim()
        self.assertIn("no lo piso", que)
        with self.assertRaisesRegex(RuntimeError, "no lanzaría ningún Codex"):
            aplicar()
        self.assertEqual(os.readlink(self.enlace), aparte)
        self.assertEqual(self.version_por_el_enlace(), (0, "codex-cli 0.171.0"))

    def test_no_cambia_de_codex_sin_avisar(self):
        shutil.rmtree(os.path.join(self.home, ".local", "lib"))
        a = ejecutable(os.path.join(self.tmp, "a", "codex"), '#!/bin/sh\necho "codex-cli 0.171.0"\n')
        b = ejecutable(os.path.join(self.tmp, "b", "codex"), '#!/bin/sh\necho "codex-cli 0.150.0"\n')
        os.remove(self.enlace)
        os.symlink(a, self.enlace)
        os.environ["PATH"] = f"{os.path.dirname(self.enlace)}:{os.path.dirname(b)}:/usr/bin:/bin"
        que, _, aplicar = codex.planear_shim()
        self.assertIn("no lo piso", que)
        with self.assertRaisesRegex(RuntimeError, "lanzaría otro"):
            aplicar()
        self.assertEqual(os.readlink(self.enlace), a)

    def test_el_shim_de_otro_kit_si_se_cambia(self):
        # La migración: ~/.local/bin/codex lleva al shim del kit de antes, y pasa al de este.
        viejo = ejecutable(os.path.join(self.tmp, "agentes-global", "bin", "codex-shim"), "#!/bin/sh\nexit 0\n")
        os.remove(self.enlace)
        os.symlink(viejo, self.enlace)
        que, _, aplicar = codex.planear_shim()
        self.assertIn("el shim del kit", que)
        aplicar()
        self.assertEqual(os.path.realpath(self.enlace), os.path.realpath(os.path.join(KIT, "bin", "codex-shim")))
        self.assertEqual(self.version_por_el_enlace(), (0, "codex-cli 0.170.0"))


@CON_TOML
class Cascada(EntornoCodex):
    def setUp(self):
        super().setUp()
        escribir(self.u("Study", "memoria", "MEMORY.md"), "# Memoria — Study\n")
        self.ufcd = self.u("Study", "04-Track", "1001 - Course One")
        codex.planear_config(self.maquina, self.mapa)[2]()

    def test_la_raiz_de_codex_es_la_de_la_unidad(self):
        cx = ins.config_codex()
        self.assertEqual(cx["max_bytes"], codex.MAX_BYTES_DOCS)
        self.assertEqual(ins.raiz_codex(self.ufcd, cx["marcadores"]), self.u("Study"))
        v = ins.vista_codex(ins.cadena(self.ufcd), self.ufcd, self.u("Study"), cx["max_bytes"], cx["alternativos"])
        self.assertEqual(v[self.u("Study")], [("AGENTS.md", "carga")])
        self.assertEqual(v[self.u("Study", "04-Track")], [("AGENTS.md", "carga")])
        os.makedirs(self.u("ClientBeta"))
        self.assertIsNone(ins.raiz_codex(self.u("ClientBeta"), cx["marcadores"]))   # sin memoria/: sin raíz

    def test_el_hook_no_repite_lo_que_codex_ya_carga(self):
        texto = contexto_codex(hook.principal("codex", json.dumps({"cwd": self.ufcd, "source": "startup"})))
        self.assertNotIn("Instrucciones de las carpetas de arriba", texto)
        self.assertIn("# Memoria — Study", texto)

    def test_en_un_repo_dentro_de_la_unidad_da_lo_de_encima(self):
        programa = self.u("Study", "05-Program")
        os.makedirs(os.path.join(programa, ".git"))
        texto = contexto_codex(hook.principal("codex", json.dumps({"cwd": programa})))
        self.assertIn("### Study/AGENTS.md", texto)
        self.assertNotIn("### Study/05-Program/AGENTS.md", texto)

    def test_bifurcar_es_corto(self):
        texto = contexto_codex(hook.principal("codex", json.dumps({"cwd": self.ufcd, "source": "fork"})))
        self.assertNotIn("# Memoria", texto)
