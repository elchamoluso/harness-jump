"""El hook de inicio de cada agente y su alta en la configuración."""

import json
import os

from apoyo import Entorno, contexto_codex, escribir
from agentes import claude, hook, instalar


class Hook(Entorno):
    def setUp(self):
        super().setUp()
        os.environ["AGENTES_GEMINI_DIR"] = os.path.join(self.home, ".gemini")
        escribir(self.u("Study", "memoria", "MEMORY.md"), "# Memoria — Study\n- [N](n.md) — nota\n")
        escribir(self.u("Study", "memoria", "n.md"), "---\nname: n\ndescription: \"d\"\n---\n")
        escribir(self.u("Study", "memoria", "handoffs", "HANDOFF-x.md"), "# El handoff de x\n")
        escribir(self.u("Cerebro", "memoria", "MEMORY.md"), "# Memoria común (Cerebro)\n- [C](c.md) — común\n")
        escribir(self.u("Study", ".claude", "skills", "texto-natural", "SKILL.md"),
                 "---\nname: texto-natural\ndescription: \"Que suene escrito por él\"\n---\n")
        escribir(self.u("Study", "sub_agents", "reviewer", "AGENT.md"),
                 "---\nname: reviewer\ndescription: \"Revisa entregas sin escribir\"\nmode: subagent\n---\nRevisa.\n")
        self.ufcd = self.u("Study", "04-Track", "1001 - Course One")

    def test_claude_texto_corto_con_handoffs_y_enlace_de_memoria(self):
        salida = hook.principal("claude", json.dumps({"cwd": self.ufcd, "source": "startup"}))
        self.assertLess(len(salida), 10_000)
        self.assertIn("proyecto «Study»", salida)
        self.assertIn("HANDOFF-x.md", salida)
        self.assertIn("no tiene AGENTS.md", salida)
        self.assertIn("# Memoria — Study", salida)            # primera vez: va el índice
        self.assertNotIn("Instrucciones de las carpetas de arriba", salida)   # Claude ya las carga
        d = claude.dir_memoria(self.ufcd)
        self.assertTrue(os.path.islink(d))
        otra = hook.principal("claude", json.dumps({"cwd": self.ufcd, "source": "startup"}))
        self.assertNotIn("# Memoria — Study", otra)            # ya enlazada: Claude la carga sola

    def test_agy_json_con_lo_que_no_carga_solo(self):
        salida = hook.principal("agy", json.dumps({"workspacePaths": [self.ufcd]}))
        pasos = [p["systemMessage"]["systemMessage"] for p in json.loads(salida)["injectSteps"]]
        self.assertTrue(all(len(p) <= hook.TOPE_MENSAJE_AGY for p in pasos))
        self.assertGreater(len(pasos), 1)                         # lo de arriba va en mensajes aparte
        self.assertIn("# Memoria — Study", pasos[0])          # lo corto, en el primero
        texto = "\n".join(pasos)
        self.assertIn("### Study/AGENTS.md", texto)           # las carpetas de arriba
        self.assertIn("### Study/04-Track/AGENTS.md", texto)
        self.assertIn("# Memoria — Study", texto)
        self.assertIn("# Memoria común (Cerebro)", texto)
        self.assertIn("texto-natural", texto)                     # skills del proyecto
        self.assertIn("Contexto presente:", texto)                # layout compacto c1
        self.assertIn("Subagentes de este proyecto", texto)       # sub_agents/*/AGENT.md
        self.assertIn("**reviewer** (subagent)", texto)
        self.assertFalse(os.path.islink(claude.dir_memoria(self.ufcd)))   # agy no toca la memoria de Claude

    def test_las_notas_de_esta_maquina_y_no_las_de_otra(self):
        # Un MEMORY-<id>.md (las notas que solo valen en una máquina) no lo carga nadie solo: va en el hook. El de la
        # memoria común, en Claude, no: entra por import en sus reglas.
        escribir(self.u("Cerebro", "memoria", "MEMORY-pruebas.md"), "- [M](m.md) — común, solo aquí\n")
        escribir(self.u("Cerebro", "memoria", "MEMORY-otra.md"), "- [O](o.md) — común, en otra\n")
        escribir(self.u("Study", "memoria", "MEMORY-pruebas.md"), "- [P](p.md) — de Study, solo aquí\n")
        agy = "\n".join(p["systemMessage"]["systemMessage"] for p in
                        json.loads(hook.principal("agy", json.dumps({"workspacePaths": [self.ufcd]})))["injectSteps"])
        codex = contexto_codex(hook.principal("codex", json.dumps({"cwd": self.ufcd})))
        for texto in (agy, codex):
            self.assertIn("común, solo aquí", texto)
            self.assertIn("de Study, solo aquí", texto)
            self.assertNotIn("en otra", texto)
        for _ in range(2):          # la primera vez y con la memoria ya enlazada
            texto = hook.principal("claude", json.dumps({"cwd": self.ufcd, "source": "startup"}))
            self.assertIn("de Study, solo aquí", texto)
            self.assertNotIn("común, solo aquí", texto)

    def test_agy_parte_un_agents_md_grande(self):
        viejo = hook.TOPE_MENSAJE_AGY
        hook.TOPE_MENSAJE_AGY = 8_000        # el AGENTS.md de Study (25 KB en el entorno) va en varios trozos
        try:
            pasos = [p["systemMessage"]["systemMessage"]
                     for p in json.loads(hook.principal("agy", json.dumps({"workspacePaths": [self.ufcd]})))["injectSteps"]]
        finally:
            hook.TOPE_MENSAJE_AGY = viejo
        self.assertTrue(any("(parte 2 de" in p for p in pasos))
        self.assertLessEqual(len(pasos), hook.MAX_MENSAJES_AGY)

    def test_codex_texto_y_corte_por_presupuesto(self):
        viejo = hook.PRESUPUESTO_ARRIBA
        hook.PRESUPUESTO_ARRIBA = 500        # el AGENTS.md de Study (25 KB en el entorno) ya no cabe
        try:
            texto = contexto_codex(hook.principal("codex", json.dumps({"cwd": self.ufcd})))
        finally:
            hook.PRESUPUESTO_ARRIBA = viejo
        self.assertIn("### Study/04-Track/AGENTS.md", texto)   # la más cercana cabe
        self.assertIn("léelos enteros con `cat`", texto)
        self.assertIn("Study/AGENTS.md", texto)

    def test_c18_codex_recibe_el_override_de_arriba(self):
        """C18: Codex lee AGENTS.override.md antes que AGENTS.md; el hook le daba el AGENTS.md que el override tapa, y
        nada en una carpeta que solo tenía el override."""
        escribir(self.u("Study", "04-Track", "AGENTS.override.md"), "# Track override\nmanda esta\n")
        escribir(os.path.join(self.ufcd, "AGENTS.override.md"), "# Solo override\n")
        ficha = os.path.join(self.ufcd, "2026-10-12-ficha")
        texto = contexto_codex(hook.principal("codex", json.dumps({"cwd": ficha})))
        self.assertIn("### Study/04-Track/AGENTS.override.md", texto)
        self.assertIn("manda esta", texto)
        self.assertNotIn("### Study/04-Track/AGENTS.md", texto)
        self.assertIn("### Study/04-Track/1001 - Course One/AGENTS.override.md", texto)
        self.assertIn("# Solo override", texto)
        self.assertIn("### Study/AGENTS.md", texto)                         # sin override: el AGENTS.md
        # Un override vacío no cuenta (Codex se salta los vacíos): vuelve el AGENTS.md, y el override ya no sale.
        escribir(self.u("Study", "04-Track", "AGENTS.override.md"), "")
        texto = contexto_codex(hook.principal("codex", json.dumps({"cwd": ficha})))
        self.assertIn("### Study/04-Track/AGENTS.md", texto)
        self.assertNotIn("### Study/04-Track/AGENTS.override.md", texto)
        # Sin AGENTS.md ni override, Codex lee sus project_doc_fallback_filenames (codex.py pone CLAUDE.md): el hook
        # da el mismo (revisión 2 de agy: el test no tenía config.toml y no lo probaba).
        os.remove(os.path.join(self.ufcd, "AGENTS.override.md"))
        escribir(os.path.join(self.ufcd, "CLAUDE.md"), "# Notas del curso\nlas de CLAUDE.md\n")
        config = os.path.join(os.environ["CODEX_HOME"], "config.toml")
        escribir(config, 'project_doc_fallback_filenames = ["CLAUDE.md"]\n')
        texto = contexto_codex(hook.principal("codex", json.dumps({"cwd": ficha})))
        self.assertIn("### Study/04-Track/1001 - Course One/CLAUDE.md", texto)
        self.assertIn("las de CLAUDE.md", texto)
        escribir(config, "")
        texto = contexto_codex(hook.principal("codex", json.dumps({"cwd": ficha})))
        self.assertNotIn("las de CLAUDE.md", texto)

    def test_reanudar_es_corto(self):
        texto = contexto_codex(hook.principal("codex", json.dumps({"cwd": self.ufcd, "source": "resume"})))
        self.assertNotIn("# Memoria", texto)
        self.assertNotIn("Contexto presente:", texto)
        self.assertNotIn("Subagentes de este proyecto", texto)
        self.assertIn("HANDOFF-x.md", texto)

    def test_nunca_falla(self):
        for entrada in ("", "no es json", "[1,2]", json.dumps({"cwd": "/no/existe/nada"})):
            with self.subTest(entrada=entrada):
                self.assertTrue(hook.principal("claude", entrada).startswith("[agentes]"))
                json.loads(hook.principal("agy", entrada))
                self.assertTrue(contexto_codex(hook.principal("codex", entrada)).startswith("[agentes]"))

    def test_m4_agy_file_uri_unquoted_and_k15_keeps_closest_when_over_max_messages(self):
        spaced_dir = self.u("Study", "04-Track", "1001%20-%20Course%20One")
        # M4: percent-encoded file:// URI resolves to Study/04-Track/1001 - Course One
        out_uri = hook.principal("agy", json.dumps({"workspacePaths": [f"file://{spaced_dir}"]}))
        self.assertIn("1001 - Course One", out_uri)

        # K15: create 9 deep levels so single-level messages would exceed MAX_MENSAJES_AGY when not packed,
        # and force large files so closest levels stay and farthest dropped ones appear in 'fuera'.
        base = self.u("Study", "04-Track")
        rel_parts = ["n1", "n2", "n3", "n4", "n5", "n6", "n7", "n8"]
        cur = base
        for idx, part in enumerate(rel_parts, 1):
            cur = os.path.join(cur, part)
            escribir(os.path.join(cur, "AGENTS.md"), f"# Nivel {idx} {part}\n" + ("regla\n" * 600))
        leaf = os.path.join(cur, "leaf")
        os.makedirs(leaf, exist_ok=True)
        viejo = hook.TOPE_MENSAJE_AGY
        hook.TOPE_MENSAJE_AGY = 4_000
        try:
            pasos = [p["systemMessage"]["systemMessage"]
                     for p in json.loads(hook.principal("agy", json.dumps({"workspacePaths": [leaf]})))["injectSteps"]]
        finally:
            hook.TOPE_MENSAJE_AGY = viejo
        self.assertLessEqual(len(pasos), hook.MAX_MENSAJES_AGY)
        unido = "\n".join(pasos[1:])
        self.assertIn("# Nivel 8 n8", unido)
        self.assertIn("No caben aquí", pasos[0])
        self.assertIn("AGENTS.md", pasos[0])


class Instalar(Entorno):
    def setUp(self):
        super().setUp()
        os.environ["AGENTES_GEMINI_DIR"] = os.path.join(self.home, ".gemini")
        escribir(os.path.join(self.home, ".claude", "settings.json"), json.dumps({
            "theme": "auto",
            "hooks": {"SessionStart": [{"hooks": [{"type": "command", "command": "~/.local/bin/gcuenta hook"}]}]}}))
        os.makedirs(os.path.join(self.home, ".claude", "skills", "una"))
        os.makedirs(os.path.join(self.home, ".gemini", "antigravity-cli"))    # agy está instalado (C34)
        escribir(os.path.join(self.home, ".gemini", "config", "skills.json"),
                 json.dumps({"entries": [{"path": "/otra/cosa"}]}))

    def test_aplica_y_es_idempotente(self):
        escribir(self.u("Cerebro", "mcp.json"), json.dumps({"servidores": {     # Figma para Codex: figma-puente
            "figma": {"url": "https://mcp.figma.com/mcp", "alcance": ["*"], "agentes": ["codex"]}}}))
        cambios = instalar.planear()
        self.assertEqual(len(cambios), 6)          # hook, modo AGENTS.md y reglas del guardián de Claude; hook,
                                                   # skills y figma-puente de agy
        for _, _, aplicar in cambios:
            aplicar()
        self.assertEqual(instalar.planear(), [])
        self.assertTrue(all(instalar.estado().values()))
        with open(os.path.join(self.home, ".claude", "settings.json"), encoding="utf-8") as fh:
            ajustes = json.load(fh)
        comandos = [h["command"] for g in ajustes["hooks"]["SessionStart"] for h in g["hooks"]]
        self.assertEqual(comandos, ["~/.local/bin/gcuenta hook", "~/.local/bin/agentes hook claude"])
        self.assertEqual(ajustes["theme"], "auto")
        self.assertEqual(ajustes["pluginConfigs"]["cc-plugin-agents-md@builtin"]["options"]["instructionFiles"],
                         "claude-md-and-agents-md")
        with open(os.path.join(self.home, ".gemini", "config", "skills.json"), encoding="utf-8") as fh:
            entradas = [e["path"] for e in json.load(fh)["entries"]]
        self.assertIn("/otra/cosa", entradas)                         # lo que puso otro se queda
        self.assertIn(os.path.join(self.home, ".local", "share", "agentes", "skills-agy"), entradas)   # la curada
        self.assertNotIn(os.path.join(self.home, ".claude", "skills"), entradas)
        with open(os.path.join(self.home, ".gemini", "config", "hooks.json"), encoding="utf-8") as fh:
            self.assertIn("harness-jump", json.load(fh))
