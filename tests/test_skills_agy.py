"""Las skills de agy: una carpeta curada con un enlace por skill, porque su cupo de skills es fijo y no caben todas
(el 2026-10-20 dejaba fuera 21 en Workspace) y agy 1.4.3 no respeta el «exclude» de skills.json."""

import json
import os
import shutil

from apoyo import Entorno, escribir
from agentes import instalar
from agentes.maquina import cargar

CON_NOMBRE = "---\nname: {n}\ndescription: hace {n}\n---\n# {n}\n"
SIN_NOMBRE = "---\ndescription: hace {n}\n---\n# {n}\n"


class SkillsAgy(Entorno):
    def setUp(self):
        super().setUp()
        os.environ["AGENTES_GEMINI_DIR"] = os.path.join(self.home, ".gemini")
        self.sk = os.path.join(self.home, ".claude", "skills")
        for n in ("google-cuentas", "gws-gmail", "recipe-backup", "persona-pm", "gws-modelarmor-x", "claude-api",
                  "figjam-builder", os.path.join("synced", "remota")):
            escribir(os.path.join(self.sk, n, "SKILL.md"), CON_NOMBRE.format(n=os.path.basename(n)))
        plugins, activos = {}, {}
        for ident, skills, nombre in (("figma@claude-plugins-official", ["figma-use"], True),
                                      ("engineering@genericos", ["debug"], True),
                                      ("pdf-viewer@genericos", ["view-pdf"], True),
                                      ("codex@openai-codex", ["codex-cli-runtime"], True),
                                      ("searchfit-seo@genericos", ["seo-audit"], False)):
            base = os.path.join(self.home, ".claude", "plugins", "cache", *ident.split("@")[::-1], "1.0.0")
            for s in skills:
                escribir(os.path.join(base, "skills", s, "SKILL.md"), (CON_NOMBRE if nombre else SIN_NOMBRE).format(n=s))
            plugins[ident] = [{"scope": "user", "installPath": base}]
            activos[ident] = True
        escribir(os.path.join(self.home, ".claude", "plugins", "installed_plugins.json"), json.dumps({"plugins": plugins}))
        escribir(os.path.join(self.home, ".claude", "settings.json"), json.dumps({"enabledPlugins": activos}))
        self.maquina = cargar()
        self.curada = os.path.expanduser(instalar.DIR_SKILLS_AGY)
        self.ruta = os.path.join(self.home, ".gemini", "config", "skills.json")

    def test_carpeta_curada_sin_plantillas_ni_lo_de_claude_ni_figma(self):
        escribir(self.ruta, json.dumps({"entries": [{"path": "/otra/de/alguien"}]}))
        que, _, aplicar = instalar.skills_agy(self.maquina)
        aplicar()
        self.assertEqual(sorted(os.listdir(self.curada)), ["debug", "google-cuentas", "gws-gmail", "seo-audit"])
        self.assertEqual(os.readlink(os.path.join(self.curada, "debug")),
                         os.path.join(self.home, ".claude", "plugins", "cache", "genericos", "engineering", "1.0.0",
                                      "skills", "debug"))
        with open(self.ruta, encoding="utf-8") as fh:            # la entrada ajena sigue; la nuestra es la curada
            self.assertEqual(json.load(fh)["entries"], [{"path": "/otra/de/alguien"}, {"path": self.curada}])
        self.assertIn("4 skills", que)
        self.assertIsNone(instalar.skills_agy(self.maquina))

    def test_a_la_que_no_trae_nombre_se_le_pone(self):
        instalar.skills_agy(self.maquina)[2]()
        seo = os.path.join(self.curada, "seo-audit")
        self.assertFalse(os.path.islink(seo))                    # una copia, no el plugin de terceros
        with open(os.path.join(seo, "SKILL.md"), encoding="utf-8") as fh:
            self.assertTrue(fh.read().startswith("---\nname: seo-audit\ndescription: hace seo-audit\n"))
        original = os.path.join(self.home, ".claude", "plugins", "cache", "genericos", "searchfit-seo", "1.0.0",
                                "skills", "seo-audit", "SKILL.md")
        with open(original, encoding="utf-8") as fh:
            self.assertNotIn("name:", fh.read())                 # el original, intacto
        escribir(original, SIN_NOMBRE.format(n="seo-audit") + "más\n")   # si cambia el original, se rehace
        instalar.skills_agy(self.maquina)[2]()
        with open(os.path.join(seo, "SKILL.md"), encoding="utf-8") as fh:
            self.assertTrue(fh.read().endswith("más\n"))

    def test_c17_la_copia_lleva_sus_recursos(self):
        """C17: la copia de una skill sin «name:» se quedaba sin scripts/, references/… y sus rutas relativas fallaban."""
        origen = os.path.join(self.home, ".claude", "plugins", "cache", "genericos", "searchfit-seo", "1.0.0",
                              "skills", "seo-audit")
        escribir(os.path.join(origen, "scripts", "auditar.py"), "print('ok')\n")
        escribir(os.path.join(origen, "references", "guia.md"), "# guía\n")
        escribir(os.path.join(origen, "plantilla.txt"), "x\n")
        instalar.skills_agy(self.maquina)[2]()
        seo = os.path.join(self.curada, "seo-audit")
        self.assertFalse(os.path.islink(seo))
        self.assertEqual(sorted(os.listdir(seo)),
                         sorted([".agentes", "SKILL.md", "plantilla.txt", "references", "scripts"]))
        self.assertEqual(os.readlink(os.path.join(seo, "scripts")), os.path.join(origen, "scripts"))
        with open(os.path.join(seo, "scripts", "auditar.py"), encoding="utf-8") as fh:
            self.assertEqual(fh.read(), "print('ok')\n")
        self.assertIsNone(instalar.skills_agy(self.maquina))              # al día: nada que hacer
        escribir(os.path.join(origen, "assets", "logo.svg"), "<svg/>\n")     # uno nuevo en el original
        shutil.rmtree(os.path.join(origen, "references"))                  # y otro que desaparece
        cambio = instalar.skills_agy(self.maquina)
        self.assertIsNotNone(cambio)
        cambio[2]()
        self.assertEqual(sorted(os.listdir(seo)), sorted([".agentes", "SKILL.md", "assets", "plantilla.txt", "scripts"]))
        self.assertIsNone(instalar.skills_agy(self.maquina))

    def test_cuando_figma_admita_a_agy_vuelven_las_de_figma(self):
        escribir(self.u("Cerebro", "mcp.json"), json.dumps({"servidores": {
            "figma": {"url": "https://mcp.figma.com/mcp", "alcance": ["*"], "agentes": ["codex", "agy"]}}}))
        instalar.skills_agy(self.maquina)[2]()
        self.assertIn("figma-use", os.listdir(self.curada))
        self.assertIn("figjam-builder", os.listdir(self.curada))

    def test_lo_que_desaparece_sale_y_lo_ajeno_se_queda(self):
        instalar.skills_agy(self.maquina)[2]()
        ajena = os.path.join(self.curada, "a-mano")
        escribir(os.path.join(ajena, "SKILL.md"), CON_NOMBRE.format(n="a-mano"))
        shutil.rmtree(os.path.join(self.sk, "gws-gmail"))
        instalar.skills_agy(self.maquina)[2]()
        self.assertFalse(os.path.lexists(os.path.join(self.curada, "gws-gmail")))
        self.assertTrue(os.path.isfile(os.path.join(ajena, "SKILL.md")))

    def test_las_del_plugin_de_codex_no_salen_de_claude(self):
        # codex-plugin-cc: sus skills son internas de su subagente y llaman a ${CLAUDE_PLUGIN_ROOT}.
        from agentes import codex
        self.assertNotIn("codex@openai-codex", [i for i, _ in instalar.fuentes_skills_globales()])
        self.assertNotIn("codex-cli-runtime", codex.skills_deseadas())
        instalar.skills_agy(self.maquina)[2]()
        self.assertNotIn("codex-cli-runtime", os.listdir(self.curada))
