"""Un entorno falso para los tests: un HOME con ~/.claude y Claude Code, y una Drive con tres Unidades.

Nada de esto toca la máquina: todo vive en una carpeta temporal y las variables de entorno
(HOME, PATH, AGENTES_*, GCUENTAS_CONF, CODEX_HOME) se restauran al terminar.
"""

import json
import os
import shutil
import sys
import tempfile
import unittest

KIT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(KIT, "lib"))

PUNTERO = "# Puntero — la fuente de verdad es AGENTS.md (estándar abierto)\n@AGENTS.md\n"


def escribir(ruta, texto=""):
    os.makedirs(os.path.dirname(ruta), exist_ok=True)
    with open(ruta, "w", encoding="utf-8") as f:
        f.write(texto)


def contexto_codex(salida):
    """El texto que le llega a Codex: el hook le habla en JSON (hookSpecificOutput.additionalContext)."""
    datos = json.loads(salida)
    assert set(datos) == {"hookSpecificOutput"}
    assert datos["hookSpecificOutput"]["hookEventName"] == "SessionStart"
    return datos["hookSpecificOutput"]["additionalContext"]


class Entorno(unittest.TestCase):
    """Base de los tests: crea self.home, self.drive (con SharedDrives/…) y la conf de máquina."""

    def setUp(self):
        # Resuelta: en macOS el temporal está en /var, que es un symlink a /private/var.
        self.tmp = os.path.realpath(tempfile.mkdtemp(prefix="agentes-test-"))
        self.home = os.path.join(self.tmp, "home")
        self.drive = os.path.join(self.tmp, "GoogleDrive")
        self.compartidas = os.path.join(self.drive, "SharedDrives")
        os.makedirs(os.path.join(self.home, ".claude", "projects"))
        os.makedirs(os.path.join(self.drive, "MyDrive"))
        self.env_antes = dict(os.environ)
        os.environ.update({
            "HOME": self.home,
            "PATH": "/usr/bin:/bin",
            "AGENTES_MAQUINA_CONF": os.path.join(self.home, ".config", "agentes", "maquina.conf"),
            "AGENTES_CLAUDE_DIR": os.path.join(self.home, ".claude"),
            "AGENTES_CLAUDE_JSON": os.path.join(self.home, ".claude.json"),
            "GCUENTAS_CONF": os.path.join(self.home, ".config", "gws-cuentas", "cuentas.conf"),
            "CODEX_HOME": os.path.join(self.home, ".codex"),
            "AGENTES_SIN_TEMPORIZADOR": "1",          # nunca el systemd de verdad
        })
        escribir(os.environ["AGENTES_MAQUINA_CONF"],
                 f"maquina|pruebas\ndrive|{self.drive}\ndev|~/dev\n")
        escribir(os.environ["AGENTES_CLAUDE_JSON"], json.dumps({"projects": {}}))
        self.con_claude()
        self.construir_drive()

    def tearDown(self):
        os.environ.clear()
        os.environ.update(self.env_antes)
        shutil.rmtree(self.tmp, ignore_errors=True)

    def con_claude(self):
        """Claude Code donde lo deja su instalador nativo, ~/.local/bin (que no está en el PATH de los tests): el kit
        solo lo da por instalado si lo encuentra, como a agy y a Codex."""
        self.claude = os.path.join(self.home, ".local", "bin", "claude")
        escribir(self.claude, '#!/bin/sh\necho "2.1.0 (Claude Code)"\n')
        os.chmod(self.claude, 0o755)

    def sin_claude(self):
        os.remove(self.claude)

    def u(self, *partes):
        """Ruta dentro de SharedDrives."""
        return os.path.join(self.compartidas, *partes)

    def construir_drive(self):
        # Study: raíz con AGENTS.md grande y puntero; un curso con su AGENTS.md y puntero;
        # una Course sin nada; un trabajo fechado; una carpeta de material; un handoff suelto.
        escribir(self.u("Study", "AGENTS.md"), "# Study\n" + "regla\n" * 5000)   # > 24 KB
        escribir(self.u("Study", "CLAUDE.md"), PUNTERO)
        escribir(self.u("Study", "04-Track", "AGENTS.md"), "# Track\n")
        escribir(self.u("Study", "04-Track", "CLAUDE.md"), PUNTERO)
        ufcd = self.u("Study", "04-Track", "1001 - Course One")
        escribir(os.path.join(ufcd, "2026-10-12-ficha", "enunciado.md"), "x")
        escribir(os.path.join(ufcd, "2026-10-12-ficha", "imagens", "a.png"), "x")
        escribir(os.path.join(ufcd, "evidencias-2026-09-21", "b.png"), "x")
        escribir(self.u("Study", "05-Program", "HANDOFF-podcast.md"), "# h\n")
        escribir(self.u("Study", "05-Program", "AGENTS.md"), "# Program\n")
        escribir(self.u("Study", "05-Program", "CLAUDE.md"), PUNTERO)
        escribir(self.u("Study", "download.bin"), "x")
        # Organization: raíz con AGENTS.md y un CLAUDE.md completo distinto; un comité con CLAUDE.md suelto.
        escribir(self.u("Organization", "AGENTS.md"), "# Organization\nversión A\n")
        escribir(self.u("Organization", "CLAUDE.md"), "# Organization\nversión B, distinta\n")
        escribir(self.u("Organization", "02-teams", "team-a", "CLAUDE.md"), "# Team-A\nreglas\n")
        # ClientRestricted: AGENTS.md sin puntero bajo nada; una credencial; un enlace roto.
        escribir(self.u("ClientRestricted", "AGENTS.md"), "# ClientRestricted\nVer [plan](00-direccion/plan.md) y [web](https://x.pt).\n")
        escribir(self.u("ClientRestricted", "gws_creds.json"), "{}")
        os.makedirs(self.u("ClientRestricted", "00-direccion"))
        escribir(self.u("Workspace", ".gemini", "protocolo-cerebro.md"), "# Puntero Cerebro\n")
        escribir(self.u("Workspace", "01-marketing", "marca", "AGENTS.md"), "# Marca\n")
