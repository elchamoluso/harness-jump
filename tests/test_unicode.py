"""La Drive de la Mac da los nombres con tilde en NFD (listdir, getcwd) y lo escrito a mano llega en NFC.

Las dos formas de la misma carpeta tienen que dar el mismo proyecto, la misma ruta relativa y la misma memoria de
Claude, y una Unidad no puede salir dos veces.
"""

import os
import unicodedata

from apoyo import Entorno, escribir
from agentes import claude, maquina, memoria
from agentes.proyectos import Mapa

NC = "04-Track"


def nfc(texto):
    return unicodedata.normalize("NFC", texto)


def nfd(texto):
    return unicodedata.normalize("NFD", texto)


class DriveEnNFD(Entorno):
    def u(self, *partes):
        # Como la Drive de la Mac: los nombres de las carpetas están en NFD.
        return super().u(*(nfd(p) for p in partes))

    def conf_mac(self, *lineas):
        # Como la conf de la Mac: sin «drive|», con las rutas escritas a mano (en NFC).
        escribir(os.environ["AGENTES_MAQUINA_CONF"],
                 "maquina|pruebas\n"
                 f"compartidas|{self.compartidas}\n"
                 f"mydrive|{os.path.join(self.drive, 'MyDrive')}\n"
                 + "".join(linea + "\n" for linea in lineas))
        return maquina.cargar()

    def setUp(self):
        super().setUp()
        escribir(self.u("Educación", NC, "AGENTS.md"), "# Educación\n")

    def educacion_en_la_conf(self):
        return self.conf_mac(f"unidad|Educación|{os.path.join(self.compartidas, 'Educación')}")

    def test_la_drive_de_prueba_esta_en_nfd(self):
        self.assertIn(nfd("Educación"), os.listdir(self.compartidas))

    def test_una_unidad_no_sale_dos_veces(self):
        m = self.educacion_en_la_conf()
        unidades = [n for n in m.unidades() if nfc(n) == "Educación"]
        self.assertEqual(unidades, ["Educación"])                        # la de la conf, que manda
        self.assertEqual(m.unidades()["Educación"], os.path.join(self.compartidas, "Educación"))

    def test_las_dos_formas_dan_el_mismo_proyecto(self):
        mapa = Mapa(self.educacion_en_la_conf())
        ruta = os.path.join(self.compartidas, "Educación", NC)
        for forma in (nfc(ruta), nfd(ruta)):
            u = mapa.resolver(forma)
            self.assertEqual(u.proyecto.nombre, "Educación")
            self.assertEqual(u.relativa, NC)

    def test_sin_la_conf_valen_las_reglas_del_mapa(self):
        # Sin «unidad|», el nombre sale del listado, en NFD; el mapa de proyectos lo trae en NFC.
        escribir(self.u("Cerebro", "proyectos.json"),
                 '{"trabajo": {"Educación": ["*Track/[0-9][0-9][0-9][0-9] - *"]}}')
        mapa = Mapa(self.conf_mac())
        u = mapa.resolver(nfd(os.path.join(self.compartidas, "Educación", NC)))
        self.assertEqual(nfc(u.proyecto.nombre), "Educación")
        self.assertEqual(u.relativa, NC)
        propios = mapa.trabajo.get("Educación", [])
        self.assertTrue(propios)
        self.assertTrue(set(propios) <= set(u.proyecto.patrones_trabajo))
        self.assertEqual(nfc(mapa.por_nombre("Educación").nombre), "Educación")
        self.assertTrue(mapa.por_nombre("Educación").raiz)                 # el montado, no uno vacío

    def test_la_carpeta_de_claude_en_las_dos_formas(self):
        mapa = Mapa(self.educacion_en_la_conf())
        ruta = os.path.join(self.compartidas, "Educación", NC)
        for forma in (nfc(ruta), nfd(ruta)):
            p = memoria.proyecto_de_carpeta_claude(claude.nombre_proyecto(forma), mapa)
            self.assertIsNotNone(p)
            self.assertEqual(p.nombre, "Educación")

    def test_un_enlace_en_la_otra_forma_ya_esta_enlazado(self):
        mapa = Mapa(self.educacion_en_la_conf())
        destino = mapa.por_nombre("Educación").memoria
        os.makedirs(nfd(destino), exist_ok=True)
        carpeta = os.path.join(self.home, ".claude", "projects",
                               claude.nombre_proyecto(os.path.join(self.compartidas, "Educación", NC)))
        os.makedirs(carpeta)
        os.symlink(nfd(destino), os.path.join(carpeta, "memory"))          # el enlace, en NFD
        enlaces = [e for e in memoria.plan_enlaces(mapa) if e.carpeta == carpeta]
        self.assertEqual([e.estado for e in enlaces], ["ya enlazada"])
