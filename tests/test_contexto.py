"""«agentes contexto» en el entorno falso: lo que falta y que se pueda pasar a JSON."""

import json
import os

from apoyo import Entorno, escribir
from agentes import contexto, maquina


class Contexto(Entorno):
    def test_ufcd_sin_agents(self):
        ufcd = self.u("Study", "04-Track", "1001 - Course One")
        ctx = contexto.calcular(ufcd, maquina.cargar())
        falta = "\n".join(ctx["falta"])
        self.assertIn("no tiene AGENTS.md", falta)
        self.assertIn("agy solo lee 24 KB", falta)
        self.assertIn("No existe la Unidad «Cerebro»", falta)
        self.assertIn("no tiene memoria", falta)
        self.assertEqual(ctx["proyecto"].nombre, "Study")
        self.assertIsNone(ctx["cuenta"])           # sin gcuenta en el PATH de los tests
        json.dumps(contexto.a_json(ctx), default=str)
        self.assertIn("Instrucciones (de arriba abajo)", contexto.texto(ctx))

    def test_material_no_pide_agents(self):
        img = self.u("Study", "04-Track", "1001 - Course One",
                     "2026-10-12-ficha", "imagens")
        ctx = contexto.calcular(img, maquina.cargar())
        self.assertTrue(ctx["material"])
        self.assertNotIn("Esta carpeta no tiene AGENTS.md.", ctx["falta"])

    def test_claude_md_suelto(self):
        ctx = contexto.calcular(self.u("Organization", "02-teams", "team-a"), maquina.cargar())
        self.assertTrue(any("agy y Codex no lo leen" in f for f in ctx["falta"]))

    def test_memoria_de_claude_enlazada(self):
        os.makedirs(self.u("Study", "memoria"))
        ufcd = self.u("Study", "04-Track")
        from agentes import claude
        d = claude.dir_memoria(ufcd)
        os.makedirs(os.path.dirname(d))
        os.symlink(self.u("Study", "memoria"), d)
        ctx = contexto.calcular(ufcd, maquina.cargar())
        self.assertTrue(ctx["memoria"]["claude"]["symlink"])
        self.assertFalse(any("propia de esta carpeta" in f for f in ctx["falta"]))

    def test_protocolo_cerebro_que_se_conserva(self):
        marca = self.u("Workspace", "01-marketing", "marca")
        falta = "\n".join(contexto.calcular(marca, maquina.cargar())["falta"])
        self.assertIn("protocolo-cerebro.md está muerto", falta)
        # Con «conservar» en el mapa, el proyecto lo guarda a propósito y ya no se avisa.
        escribir(self.u("Cerebro", "proyectos.json"),
                 json.dumps({"proyectos": {"Workspace": {"conservar": [".gemini/protocolo-cerebro.md"]}}}))
        falta = "\n".join(contexto.calcular(marca, maquina.cargar())["falta"])
        self.assertNotIn("protocolo-cerebro.md está muerto", falta)
