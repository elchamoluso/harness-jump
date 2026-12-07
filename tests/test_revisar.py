"""«agentes revisar» encuentra cada clase de problema y deja en paz el material."""

import json
import os

from apoyo import Entorno, escribir
from agentes import claude, maquina, revisar


class Revisar(Entorno):
    def resultado(self):
        r = revisar.revisar(maquina.cargar())
        porr = {}
        for h in r["hallazgos"]:
            porr.setdefault(h.tipo, set()).add(h.ruta)
        return r, porr

    def test_cada_problema(self):
        # Claude se abrió en la Course (hay su carpeta de proyecto).
        ufcd = self.u("Study", "04-Track", "1001 - Course One")
        os.makedirs(os.path.join(self.home, ".claude", "projects", claude.nombre_proyecto(ufcd)))
        # Un AGENTS.md sin puntero debajo del CLAUDE.md de la raíz de Study.
        escribir(self.u("Study", "00-plan-de-estudios", "AGENTS.md"), "# Plan\n")
        os.makedirs(self.u("ClientBeta", "00-direccion"))
        _, h = self.resultado()
        self.assertIn(ufcd, h["sin_agents"])                                               # sesión de Claude
        self.assertIn(os.path.join(ufcd, "2026-10-12-ficha"), h["sin_agents"])            # patrón fechado
        self.assertIn(self.u("ClientBeta"), h["sin_agents"])                                # raíz
        self.assertIn(self.u("ClientBeta", "00-direccion"), h["sin_agents"])                # primer nivel
        self.assertIn(self.u("Organization", "02-teams", "team-a", "CLAUDE.md"), h["solo_claude"])
        self.assertNotIn(self.u("Organization", "02-teams", "team-a"), h["sin_agents"])  # ya sale arriba
        self.assertIn(self.u("Organization", "CLAUDE.md"), h["claude_no_puntero"])
        self.assertIn(self.u("Study", "00-plan-de-estudios", "AGENTS.md"), h["sin_puntero"])
        self.assertIn(self.u("Study", "AGENTS.md"), h["grande"])
        self.assertIn(self.u("Workspace", ".gemini", "protocolo-cerebro.md"), h["protocolo_cerebro"])
        self.assertIn(self.u("ClientRestricted", "AGENTS.md"), h["enlace_roto"])
        self.assertIn(self.u("Study", "05-Program", "HANDOFF-podcast.md"), h["handoff_suelto"])
        self.assertIn(self.u("Study", "download.bin"), h["basura"])
        self.assertIn(self.u("ClientRestricted", "gws_creds.json"), h["credenciales"])

    def test_material_no_cuenta(self):
        _, h = self.resultado()
        sin = h.get("sin_agents", set())
        ufcd = self.u("Study", "04-Track", "1001 - Course One")
        self.assertNotIn(os.path.join(ufcd, "2026-10-12-ficha", "imagens"), sin)
        self.assertNotIn(os.path.join(ufcd, "evidencias-2026-09-21"), sin)

    def test_enlace_que_existe_no_es_roto(self):
        os.makedirs(self.u("ClientRestricted", "00-direccion"), exist_ok=True)
        with open(self.u("ClientRestricted", "00-direccion", "plan.md"), "w", encoding="utf-8") as f:
            f.write("x")
        _, h = self.resultado()
        self.assertNotIn(self.u("ClientRestricted", "AGENTS.md"), h.get("enlace_roto", set()))

    def test_lo_que_se_conserva_no_se_marca(self):
        # Workspace guarda a propósito el .gemini/protocolo-cerebro.md de su raíz («conservar» en el mapa):
        # ese no se marca, pero otro en una subcarpeta sí.
        escribir(self.u("Cerebro", "proyectos.json"),
                 json.dumps({"proyectos": {"Workspace": {"conservar": [".gemini/protocolo-cerebro.md"]}}}))
        otro = self.u("Workspace", "01-marketing", ".gemini", "protocolo-cerebro.md")
        escribir(otro, "# Puntero Cerebro\n")
        _, h = self.resultado()
        marcados = h.get("protocolo_cerebro", set())
        self.assertNotIn(self.u("Workspace", ".gemini", "protocolo-cerebro.md"), marcados)
        self.assertIn(otro, marcados)

    def test_texto_y_json(self):
        r, _ = self.resultado()
        t = revisar.texto(maquina.cargar(), r)
        self.assertIn("Carpetas de trabajo sin AGENTS.md", t)
        j = revisar.a_json(r)
        self.assertTrue(j["drive"])
        self.assertIn("Study", j["cuentas"])

    def test_detecta_skill_y_subagente_invalidos_sin_marcar_sin_agents(self):
        escribir(
            self.u("Workspace", ".claude", "skills", "rota", "SKILL.md"),
            "---\nname: rota\ndescription: \"Skill with broken python helper.\"\n---\n",
        )
        escribir(self.u("Workspace", ".claude", "skills", "rota", "bad.py"), "def broken(:\n")
        escribir(self.u("Workspace", "sub_agents", "bad-sub", "AGENT.md"), "---\nname: bad-sub\n---\n")
        _, h = self.resultado()
        self.assertIn(self.u("Workspace", ".claude", "skills", "rota", "bad.py"), h.get("skill_invalida", set()))
        self.assertIn(self.u("Workspace", "sub_agents", "bad-sub", "AGENT.md"), h.get("subagente_invalido", set()))
        self.assertNotIn(self.u("Workspace", "sub_agents"), h.get("sin_agents", set()))
        self.assertNotIn(self.u("Workspace", "sub_agents", "bad-sub"), h.get("sin_agents", set()))
