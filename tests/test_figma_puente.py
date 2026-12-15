"""figma-puente: Figma para agy a través de Codex o de Claude, con un «codex» y un «claude» falsos en el PATH."""

import os
import subprocess

from apoyo import KIT, Entorno, escribir

PUENTE = os.path.join(KIT, "bin", "figma-puente")
CODEX_FALSO = """#!/bin/sh
printf '%s\\n' "$@" > "$REGISTRO"
salida=""; antes=""
for a in "$@"; do [ "$antes" = "-o" ] && salida=$a; antes=$a; done
[ -n "$FALLA" ] && { echo "algo se rompió" >&2; exit 3; }
[ -n "$salida" ] && printf 'hecho: nodo 1:2\\n' > "$salida"
echo '{"type":"thread.started","thread_id":"hilo-123"}'
echo '{"type":"turn.completed"}'
"""
CLAUDE_FALSO = """#!/bin/sh
printf '%s\\n' "$@" > "$REGISTRO"
echo '{"type":"result","is_error":false,"result":"hecho en claude","session_id":"ses-claude-9"}'
"""


class Puente(Entorno):
    def setUp(self):
        super().setUp()
        self.bin = os.path.join(self.tmp, "bin")
        for nombre, texto in (("codex", CODEX_FALSO), ("claude", CLAUDE_FALSO)):
            escribir(os.path.join(self.bin, nombre), texto)
            os.chmod(os.path.join(self.bin, nombre), 0o755)
        self.registro = os.path.join(self.tmp, "argv.txt")
        self.carpeta = self.u("Workspace")
        self.entorno = dict(os.environ, PATH=self.bin + ":/usr/bin:/bin", REGISTRO=self.registro)
        self.entorno.pop("XDG_CACHE_HOME", None)

    def puente(self, *args, entrada=None, **extra):
        return subprocess.run([PUENTE, *args], cwd=self.carpeta, env=dict(self.entorno, **extra), input=entrada,
                              capture_output=True, text=True, timeout=60)

    def argv(self):
        with open(self.registro, encoding="utf-8") as fh:
            return fh.read().split("\n")

    def test_codex_por_defecto_en_solo_lectura_y_fuera_de_la_drive(self):
        antes = sorted(os.listdir(self.carpeta))
        r = self.puente("cambia el título")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("hecho: nodo 1:2", r.stdout)
        self.assertIn('figma-puente --seguir hilo-123 "<tarea>"', r.stdout)
        a = self.argv()
        self.assertEqual(a[:10], ["exec", "--skip-git-repo-check", "-c", 'sandbox_mode="read-only"',
                                  "--disable", "hooks", "-c", "project_doc_max_bytes=0", "--json", "-o"])
        self.assertTrue(a[10].startswith(os.path.join(self.home, ".cache", "figma-puente") + os.sep))
        texto = "\n".join(a[11:])
        self.assertTrue(texto.startswith("Trabajas en Figma por encargo de agy"))
        self.assertIn("carga la skill figma-use", texto)
        self.assertIn("Tarea:\ncambia el título", texto)
        self.assertEqual(sorted(os.listdir(self.carpeta)), antes)                # nada en la carpeta (la Drive)

    def test_aprueba_solo_las_herramientas_de_los_servidores_de_figma(self):
        """Sin esto, «codex exec» rechazaba use_figma: «MCP tool call requires approval, but approval policy is
        never» (2026-10-20)."""
        escribir(os.path.join(self.home, ".codex", "config.toml"),
                 '[mcp_servers.figma]\nurl = "https://mcp.figma.com/mcp"\n'
                 '[mcp_servers.supabase-workspace]\nurl = "https://mcp.supabase.com/mcp"\n')
        self.puente("crea un frame")
        a = self.argv()
        self.assertIn('mcp_servers.figma.default_tools_approval_mode="approve"', a)
        self.assertFalse(any("figma-alt" in x for x in a))                        # no está en config.toml
        self.assertFalse(any("supabase" in x for x in a))                         # los demás, con su política

    def test_con_contexto_carga_el_hook_y_los_agents_md(self):
        self.puente("--contexto", "usa la marca del proyecto")
        a = self.argv()
        self.assertNotIn("hooks", a)
        self.assertNotIn("project_doc_max_bytes=0", a)

    def test_seguir_en_la_misma_sesion_sin_repetir_el_encargo(self):
        self.puente("--seguir", "hilo-123", "ahora en rojo")
        a = self.argv()
        self.assertEqual(a[:3], ["exec", "resume", "hilo-123"])
        self.assertEqual(a[-2], "ahora en rojo")

    def test_con_claude_solo_figma_skill_y_read(self):
        r = self.puente("--con", "claude", "lee el archivo", FIGMA_PUENTE_SERVERS="figma,figma-alt")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("hecho en claude", r.stdout)
        self.assertIn("figma-puente --con claude --seguir ses-claude-9", r.stdout)
        a = self.argv()
        self.assertEqual(a[0], "-p")
        self.assertEqual(a[-7:-1], ["--output-format", "json", "--permission-mode", "dontAsk", "--allowedTools",
                                    "mcp__figma-alt mcp__figma mcp__plugin_figma_figma Skill Read"])
        self.assertNotIn("Bash", "\n".join(a))

    def test_la_tarea_por_stdin(self):
        self.puente("-", entrada="desde stdin\n")
        self.assertIn("Tarea:\ndesde stdin", "\n".join(self.argv()))

    def sin_timeout(self):
        """El PATH de un macOS anterior a la 26, sin timeout(1) ni gtimeout: /usr/bin y /bin sin esos dos."""
        sistema = os.path.join(self.tmp, "sistema")
        os.makedirs(sistema)
        for base in ("/usr/bin", "/bin"):
            for nombre in os.listdir(base):
                if nombre not in ("timeout", "gtimeout") and not os.path.lexists(os.path.join(sistema, nombre)):
                    os.symlink(os.path.join(base, nombre), os.path.join(sistema, nombre))
        return self.bin + ":" + sistema

    def test_sin_timeout_tambien_funciona(self):
        """timeout(1) llega a macOS con la 26: en la CI (macos-latest) no estaba, y figma-puente daba 127."""
        r = self.puente("cambia el título", PATH=self.sin_timeout())
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("hecho: nodo 1:2", r.stdout)

    def test_el_tope_corta_con_timeout_y_sin_el(self):
        escribir(os.path.join(self.bin, "codex"), "#!/bin/sh\nsleep 20\n")
        for path in (self.entorno["PATH"], self.sin_timeout()):
            with self.subTest(path=path):
                r = self.puente("x", PATH=path, FIGMA_PUENTE_TOPE="1")
                self.assertEqual(r.returncode, 124, r.stderr)
                self.assertIn("codex se cortó a los 1 s", r.stderr)

    def test_errores(self):
        self.assertEqual(self.puente().returncode, 2)                             # sin tarea
        self.assertEqual(self.puente("--con", "otro", "x").returncode, 2)
        self.assertEqual(self.puente("--raro", "x").returncode, 2)
        r = self.puente("x", FALLA="1")
        self.assertEqual(r.returncode, 3)
        self.assertIn("codex no terminó bien (código 3)", r.stderr)
        self.assertIn("algo se rompió", r.stderr)
