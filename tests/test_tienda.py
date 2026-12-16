"""La ficha de la Chrome Web Store y la política de la extensión (modules/rutas-jump/tienda/) van con la web: la
política da en sus tres partes el correo de contacto de la web y enlaza la web de su idioma, y cada descripción de la
ficha manda a la página de rutas-jump de su idioma en harness-jump.dev, no al repo. Y la extensión, publicada, se
instala desde la tienda: lo dicen, con su enlace, la portada de la web, el README de rutas-jump y la guía de instalación
con un agente, que además hace que el agente la ofrezca al elegir los módulos."""

import json
import os
import re
import unittest

import apoyo  # noqa: F401  (pone lib/ en el path)

TIENDA = os.path.join("modules", "rutas-jump", "tienda")
CONTACTO = "contact@harness-jump.dev"
WEB = "https://harness-jump.dev/"
ID_TIENDA = "jgcebcpemnbojnlnakmfjkchjpnhahed"   # el que puso la tienda; lo dice ficha.md
FICHA_PUBLICA = f"https://chromewebstore.google.com/detail/{ID_TIENDA}"
# Cada parte de la política y cada descripción de la ficha, con el prefijo de la web en su idioma.
PARTES = (("en", ""), ("es", "es/"), ("pt-PT", "pt/"))
DESCRIPCIONES = (("Inglés:", ""), ("Español:", "es/"), ("Portugués de Portugal:", "pt/"))


def leer(rel: str) -> str:
    with open(os.path.join(apoyo.KIT, rel), encoding="utf-8") as fh:
        return fh.read().replace("\r\n", "\n")


def partes_de_la_politica(texto: str) -> dict:
    """Las tres partes, cortadas por sus títulos como las corta la web (site/integraciones/docs.mjs)."""
    es = texto.index("\n## Política de privacidad\n")
    pt = texto.index("\n## Política de privacidade\n")
    return {"en": texto[:es], "es": texto[es:pt], "pt-PT": texto[pt:]}


def descripciones(ficha: str) -> dict:
    """El bloque de texto que sigue a «Inglés:», «Español:» y «Portugués de Portugal:», por prefijo de la web."""
    salida = {}
    for marca, prefijo in DESCRIPCIONES:
        i = ficha.index(f"\n  {marca}\n")
        bloque = re.search(r"\n  ```text\n(.*?)\n  ```", ficha[i:], re.S)
        salida[prefijo] = bloque.group(1)
    return salida


class Tienda(unittest.TestCase):
    def test_la_politica_da_el_contacto_de_la_web_y_la_enlaza_en_su_idioma(self):
        for sufijo in ("", ".es", ".pt-PT"):
            self.assertIn(CONTACTO, leer(f"site/paginas/privacy{sufijo}.md"))   # el mismo correo que la web
        partes = partes_de_la_politica(leer(os.path.join(TIENDA, "privacy.md")))
        for idioma, prefijo in PARTES:
            with self.subTest(idioma=idioma):
                self.assertIn(CONTACTO, partes[idioma])
                self.assertIn(f"]({WEB}{prefijo})", partes[idioma])

    def test_cada_descripcion_de_la_ficha_enlaza_rutas_jump_en_su_idioma(self):
        # La página sale del README del módulo, en sus tres idiomas.
        self.assertIn("['modules/rutas-jump/README', 'modules/rutas-jump']", leer("site/integraciones/docs.mjs"))
        for sufijo in ("", ".es", ".pt-PT"):
            self.assertTrue(os.path.isfile(os.path.join(apoyo.KIT, "modules", "rutas-jump", f"README{sufijo}.md")))
        for prefijo, texto in descripciones(leer(os.path.join(TIENDA, "ficha.md"))).items():
            with self.subTest(prefijo=prefijo):
                self.assertIn(f"{WEB}{prefijo}modules/rutas-jump/", texto)
                self.assertNotIn("github.com", texto)

    def test_la_portada_y_las_guias_mandan_a_la_tienda(self):
        self.assertIn(FICHA_PUBLICA, leer(os.path.join(TIENDA, "ficha.md")))
        self.assertIn("t.extension.tiendaUrl", leer("site/src/components/Portada.astro"))
        portada = json.loads(leer("site/src/i18n/portada.json"))
        for idioma, _ in PARTES:
            with self.subTest(portada=idioma):
                extension = portada[idioma]["extension"]
                self.assertEqual(extension["tiendaUrl"], FICHA_PUBLICA)
                self.assertIn("Chrome Web Store", extension["tienda"])
                estado = extension["estado"]
                self.assertNotRegex(estado, r"(?i)coming soon|pronto|em breve|unpacked|descomprimida|descompactada")
        for base in ("modules/rutas-jump/README", "docs/install-with-an-agent"):
            for sufijo in ("", ".es", ".pt-PT"):
                with self.subTest(documento=base + sufijo):
                    self.assertIn(f"]({FICHA_PUBLICA})", leer(f"{base}{sufijo}.md"))

    def test_la_guia_ofrece_la_extension_en_la_entrevista_y_dice_como_verla_conectada(self):
        # Con rutas-jump, el agente la recomienda al elegir los módulos (paso 2) y la pone en el plan (paso 3); en el
        # informe final (paso 7), con el enlace, dice cómo se ve que funciona: lo que pone su panel lateral, en el
        # idioma de la guía, tal como lo escribe la extensión.
        for sufijo, locale in (("", "en"), (".es", "es"), (".pt-PT", "pt_PT")):
            with self.subTest(guia=sufijo or "en"):
                guia = leer(f"docs/install-with-an-agent{sufijo}.md")
                entrevista = guia[guia.index("\n## 2. "):guia.index("\n## 3. ")]
                plan = guia[guia.index("\n## 3. "):guia.index("\n## 4. ")]
                informe = guia[guia.index("\n## 7. "):]
                mensajes = json.loads(leer(f"modules/rutas-jump/extension/_locales/{locale}/messages.json"))
                conectado = mensajes["estado_conectado"]["message"].replace("$HOST$", "127.0.0.1:7777")
                self.assertIn("Phidi · harness-jump", entrevista)
                self.assertIn(f"]({FICHA_PUBLICA})", entrevista)
                self.assertRegex(plan, r"(?i)extensi(on|ón)|extensão")
                self.assertIn(f"]({FICHA_PUBLICA})", informe)
                self.assertIn(conectado, informe)


if __name__ == "__main__":
    unittest.main()
