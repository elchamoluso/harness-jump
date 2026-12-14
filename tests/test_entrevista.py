"""La entrevista para instalar con un agente (docs/install-with-an-agent*.md): lo que nombra existe en el kit.

Cada opción «--x» es de bootstrap.sh, de install.sh, del instalador de un módulo o de una orden de «agentes», salvo las
de otras herramientas que el prompt usa (EXTERNAS); las que la entrevista promete al instalador, del propio
bootstrap.sh. Cada directiva «x|» es de maquina.conf. La tabla de módulos tiene todos los de modules/ y ninguno más.
Y las tres versiones (en, es, pt-PT) se enlazan entre sí, empiezan por su frase y llevan el mismo código.
"""

import os
import re
import unittest
from collections import Counter

from apoyo import KIT
from agentes import maquina, versiones

DOCS = os.path.join(KIT, "docs")
VERSIONES = {"en": "install-with-an-agent.md", "es": "install-with-an-agent.es.md",
             "pt-PT": "install-with-an-agent.pt-PT.md"}
URL = {"en": "https://harness-jump.dev/install.md", "es": "https://harness-jump.dev/es/install.md",
       "pt-PT": "https://harness-jump.dev/pt/install.md"}
# Las opciones de otras herramientas que usa el prompt: git, systemctl, npm, brew, claude plugin, bash, python3, node
# y xcode-select.
EXTERNAS = {"--short", "--branch", "--quiet", "--is-ancestor", "--user", "--now", "--version", "--prefix", "--scope",
            "--cask", "--install"}
# Las que la entrevista le pasa al instalador: tienen que ser de bootstrap.sh.
AL_INSTALADOR = {"--drive", "--brain-template", "--agentes", "--solo-encargos", "--sin-agy", "--modulos", "--maquina",
                 "--sin-sincronizar", "--ensayo", "--dir"}
OPCION = re.compile(r"(?<![\w-])--[a-z][a-z-]*")


def leer(ruta):
    with open(ruta, encoding="utf-8") as fh:
        return fh.read()


def opciones_de_script(ruta):
    """Las «--x» que aparecen en el código de un script de shell (sin los comentarios)."""
    codigo = "\n".join(l for l in leer(ruta).splitlines() if not l.lstrip().startswith("#"))
    return set(OPCION.findall(codigo))


def opciones_del_bootstrap():
    texto = leer(os.path.join(KIT, "bootstrap.sh"))
    bucle = texto[texto.index("while [ $# -gt 0 ]"):]
    return set(OPCION.findall(bucle[:bucle.index("\n    done")]))


def opciones_conocidas():
    scripts = [os.path.join(KIT, "bootstrap.sh"), os.path.join(KIT, "install.sh")]
    scripts += [os.path.join(KIT, "modules", m, "install.sh") for m in sorted(os.listdir(os.path.join(KIT, "modules")))
                if os.path.isfile(os.path.join(KIT, "modules", m, "install.sh"))]
    conocidas = set(EXTERNAS)
    for s in scripts:
        conocidas |= opciones_de_script(s)
    conocidas |= set(re.findall(r'add_argument\("(--[a-z][a-z-]*)"', leer(os.path.join(KIT, "lib", "agentes", "cli.py"))))
    return conocidas


def bloques_de_codigo(texto):
    return re.findall(r"^[ \t]*```[a-z]*\n(.*?)^[ \t]*```", texto, re.S | re.M)


def codigo_en_linea(texto):
    sin_bloques = re.sub(r"^[ \t]*```[a-z]*\n.*?^[ \t]*```", "", texto, flags=re.S | re.M)
    return re.findall(r"`([^`\n]+)`", sin_bloques)


class Entrevista(unittest.TestCase):
    def setUp(self):
        self.textos = {idioma: leer(os.path.join(DOCS, nombre)) for idioma, nombre in VERSIONES.items()}

    def test_cada_opcion_existe(self):
        conocidas = opciones_conocidas()
        for idioma, texto in self.textos.items():
            desconocidas = set(OPCION.findall(texto)) - conocidas
            self.assertEqual(desconocidas, set(), f"{idioma}: opciones que no son del kit ni de EXTERNAS")

    def test_lo_que_va_al_instalador_es_suyo(self):
        del_bootstrap = opciones_del_bootstrap()
        self.assertEqual(AL_INSTALADOR - del_bootstrap, set())
        for idioma, texto in self.textos.items():
            for linea in texto.splitlines():
                if "bootstrap.sh" in linea and linea.lstrip().startswith(("bash ", "(`bash ", "`bash ")):
                    self.assertEqual(set(OPCION.findall(linea)) - del_bootstrap, set(), f"{idioma}: {linea}")

    def test_cada_directiva_es_de_maquina_conf(self):
        validas = set(maquina.CLAVES) | {"unidad"}
        for idioma, texto in self.textos.items():
            usadas = set(re.findall(r"`([a-z_]+)\|", texto))
            self.assertTrue(usadas, idioma)
            self.assertEqual(usadas - validas, set(), idioma)

    def test_la_tabla_tiene_todos_los_modulos(self):
        modulos = {m for m in os.listdir(os.path.join(KIT, "modules"))
                   if os.path.isfile(os.path.join(KIT, "modules", m, "install.sh"))}
        for idioma, texto in self.textos.items():
            en_la_tabla = set(re.findall(r"^\s*\| `([a-z-]+)` \|", texto, re.M))
            self.assertEqual(en_la_tabla, modulos, idioma)

    def test_las_tres_versiones_se_enlazan_y_empiezan_por_su_frase(self):
        for idioma, texto in self.textos.items():
            idiomas = texto.splitlines()[2]
            for otro, nombre in VERSIONES.items():
                if otro != idioma:
                    self.assertIn(f"]({nombre})", idiomas, idioma)
            self.assertIn(URL[idioma], texto.split("\n## ")[0], idioma)

    def test_las_versiones_probadas_son_las_del_kit(self):
        # El prompt dice con qué versiones se probó el kit: las del doctor, en los tres idiomas.
        for idioma, texto in self.textos.items():
            for agente, version in versiones.PROBADAS.items():
                patron = re.escape(f"{versiones.NOMBRES[agente]} {version}") + r"(?!\.?\d)"
                self.assertRegex(texto, patron, idioma)

    def test_el_mismo_codigo_en_las_tres(self):
        base = self.textos["en"]
        for idioma, texto in self.textos.items():
            self.assertEqual(bloques_de_codigo(texto), bloques_de_codigo(base), idioma)
            self.assertEqual(Counter(codigo_en_linea(texto)), Counter(codigo_en_linea(base)), idioma)


if __name__ == "__main__":
    unittest.main()
