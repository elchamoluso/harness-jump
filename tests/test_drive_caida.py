"""Cuando la Drive no responde (el montaje 9p de ChromeOS da «Transport endpoint is not connected»): quién la
retiene y qué dicen «agentes mantener» y «agentes doctor». El 2026-10-20 la retenían cinco demonios de
agent-browser del 14 y 15-oct, con su carpeta dentro de la Drive."""

import errno
import os
import time
from unittest import mock

from apoyo import Entorno, escribir
from agentes import doctor, mantener, util
from agentes.maquina import Maquina, cargar

NO_RESPONDE = "Transport endpoint is not connected"


class ProcesosDentro(Entorno):
    def proceso(self, proc, pid, cwd, argv):
        d = os.path.join(proc, str(pid))
        os.makedirs(d)
        os.symlink(cwd, os.path.join(d, "cwd"))
        escribir(os.path.join(d, "comm"), os.path.basename(argv[0])[:15] + "\n")
        with open(os.path.join(d, "cmdline"), "wb") as fh:
            fh.write(b"\0".join(a.encode() for a in argv) + b"\0")

    def test_los_que_tienen_su_carpeta_dentro(self):
        proc = os.path.join(self.tmp, "proc")
        self.proceso(proc, 401924, self.u("Study", "04-Track"),
                     ["/home/x/.npm/agent-browser-linux-arm64", "daemon"])
        self.proceso(proc, 77, self.home, ["/usr/bin/bash"])
        self.proceso(proc, 78, self.compartidas + "-otra", ["/usr/bin/vim"])      # mismo prefijo, otra carpeta
        self.proceso(proc, 79, self.compartidas, ["/usr/bin/less"])               # la carpeta misma, dentro
        os.makedirs(os.path.join(proc, "self"))                                   # lo que no es un PID, fuera
        self.assertEqual([(p, n) for p, n, _ in util.procesos_dentro(self.compartidas, proc)],
                         [(79, "less"), (401924, "agent-browser-linux-arm64")])

    def test_sin_proc_no_hay_ninguno(self):
        self.assertEqual(util.procesos_dentro(self.compartidas, os.path.join(self.tmp, "no-hay")), [])


class DriveCaida(Entorno):
    def setUp(self):
        super().setUp()
        self.maquina = cargar()
        self.retenida = [(401924, "agent-browser-linux-arm64", time.mktime((2026, 10, 14, 9, 0, 0, 0, 0, -1)))]

    def test_fallo_drive_distingue_no_responder_de_no_estar(self):
        self.assertIsNone(self.maquina.fallo_drive())                             # responde
        escribir(os.path.join(self.tmp, "archivo"), "x")
        otra = Maquina(id="x", drive=self.drive, compartidas=os.path.join(self.tmp, "archivo", "SharedDrives"),
                       mydrive=None, cerebro=None, dev=self.home, mantenedora=False)
        self.assertEqual(otra.fallo_drive(), os.strerror(errno.ENOTDIR))          # un error que no es «no está»
        otra.compartidas = os.path.join(self.tmp, "no-existe")
        self.assertIsNone(otra.fallo_drive())                                     # no está: lo dice doctor

    def test_el_aviso_dice_quien_la_retiene(self):
        with mock.patch.object(Maquina, "fallo_drive", return_value=NO_RESPONDE), \
                mock.patch("agentes.maquina.procesos_dentro", return_value=self.retenida):
            aviso = self.maquina.aviso_drive()
        self.assertIn(f"la Drive no responde ({NO_RESPONDE})", aviso)
        self.assertIn("agent-browser-linux-arm64 (PID 401924, desde el 14-oct)", aviso)
        with mock.patch.object(Maquina, "fallo_drive", return_value=None):
            self.assertIsNone(self.maquina.aviso_drive())

    def test_mantener_y_doctor_lo_dicen(self):
        with mock.patch.object(Maquina, "fallo_drive", return_value=NO_RESPONDE), \
                mock.patch("agentes.maquina.procesos_dentro", return_value=self.retenida):
            lineas, fallos = mantener.mantener(self.maquina, ensayo=True)
            drive = dict(doctor.comprobar(self.maquina))["Drive"]
        self.assertTrue(any(x.startswith("✗ la Drive no responde") and "PID 401924" in x for x in lineas))
        self.assertGreaterEqual(fallos, 1)
        self.assertEqual(drive[0][0], "✗")
        self.assertIn("la Drive no responde", drive[0][1])
