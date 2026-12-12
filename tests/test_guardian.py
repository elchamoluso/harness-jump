"""El guardián de las skills (guardian.py) con un SkillSpector falso: el veredicto lo dice un archivo VEREDICTO en la
skill. El de verdad lo prueba modules/skillspector/tests/real.sh."""
import io
import json
import os
import stat
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from unittest import mock

from apoyo import KIT, Entorno, escribir
from agentes import cli, codex, cortafuegos, guardian, instalar, reglas
from agentes.maquina import cargar

FALSO = r'''#!/usr/bin/env python3
import json, os, sys
casa = os.environ["HOME"]
with open(os.path.join(casa, "escaner.log"), "a") as fh:
    enlaces = []
    if sys.argv[1:2] == ["scan"]:
        for d, ds, fs in os.walk(sys.argv[2]):
            enlaces += [n for n in ds + fs if os.path.islink(os.path.join(d, n))]
    fh.write(json.dumps({"argv": sys.argv[1:], "env": sorted(os.environ), "enlaces": enlaces,
                         "proveedor": os.environ.get("SKILLSPECTOR_PROVIDER")}) + "\n")
if sys.argv[1:] == ["--version"]:
    print("SkillSpector v2.13.8")
    sys.exit(0)
carpeta = sys.argv[2]
salida = sys.argv[sys.argv.index("--output") + 1]
try:
    v = open(os.path.join(carpeta, "VEREDICTO")).read().strip()
except OSError:
    v = "SAFE"
if v == "FALLA":
    sys.exit(2)
if v == "ROTO":
    open(salida, "w").write("{no es json")
    sys.exit(0)
rec = {"PARCIAL": "CAUTION", "SIN_MIRAR": "CAUTION"}.get(v, v)
completo = v not in ("PARCIAL", "SIN_MIRAR")
informe = {
    "execution_successful": True,
    "risk_assessment": {"score": {"SAFE": 0, "CAUTION": 30, "DO_NOT_INSTALL": 70}.get(rec, 30),
                        "severity": "LOW", "recommendation": rec},
    "analysis_completeness": {"is_complete": completo, "execution_successful": True,
                              "entirely_uninspected_files": 1 if v == "SIN_MIRAR" else 0,
                              "analyzer_statuses": [{"analyzer_id": "static_yara", "status": "completed"}]},
    "issues": [] if rec == "SAFE" else [{"id": "E2", "severity": "HIGH", "pattern": "Env Variable Harvesting",
                                         "location": {"file": "scripts/x.py", "start_line": 2}}],
}
open(salida, "w").write(json.dumps(informe))
sys.exit(1 if rec != "SAFE" else 0)
'''

SKILL = "---\nname: {n}\ndescription: hace {n}\n---\n# {n}\n"
CADENA_REAL = guardian.agente_en_la_cadena


def cadena_por_variables(proc="/proc"):
    """agente_en_la_cadena sin subir por los procesos de verdad, que tienen un agente si los tests los lanza uno
    (Claude Code): solo cuentan las variables, como en la CI."""
    for var, nombre in (("CLAUDECODE", "claude"), ("CODEX_THREAD_ID", "codex"), ("ANTIGRAVITY_AGENT", "agy")):
        if os.environ.get(var):
            return 0, nombre
    return 1, ""


class Terminal(io.StringIO):
    def isatty(self):
        return True


class Guardian(Entorno):
    def setUp(self):
        super().setUp()
        for v in ("CLAUDECODE", "CODEX_THREAD_ID", "ANTIGRAVITY_AGENT"):
            os.environ.pop(v, None)
        cadena = mock.patch.object(guardian, "agente_en_la_cadena", side_effect=cadena_por_variables)
        cadena.start()
        self.addCleanup(cadena.stop)
        os.environ["AGENTES_GEMINI_DIR"] = os.path.join(self.home, ".gemini")
        guardian._VERSION.clear()
        guardian._CACHE.clear()
        self.skills = os.path.join(self.home, ".claude", "skills")
        os.makedirs(self.skills, exist_ok=True)

    def poner_escaner(self):
        ruta = os.path.expanduser(guardian.RUTA_ESCANER)
        escribir(ruta, FALSO)
        os.chmod(ruta, 0o755)

    def skill(self, carpeta, nombre, veredicto="SAFE", extra=None):
        escribir(os.path.join(carpeta, "SKILL.md"), SKILL.format(n=nombre))
        escribir(os.path.join(carpeta, "VEREDICTO"), veredicto)
        for rel, texto in (extra or {}).items():
            escribir(os.path.join(carpeta, rel), texto)
        return carpeta

    def escaneos(self):
        """Las llamadas de escaneo al SkillSpector falso (sin las de --version)."""
        with open(os.path.join(self.home, "escaner.log"), encoding="utf-8") as fh:
            return [x for x in map(json.loads, fh) if x["argv"][:1] == ["scan"]]

    def callar(self):
        return mock.patch("sys.stdout", new_callable=io.StringIO)


class Clasificar(unittest.TestCase):
    def test_cada_caso(self):
        base = {"execution_successful": True, "analysis_completeness": {"is_complete": True}}

        def con(rec, **ac):
            d = json.loads(json.dumps(base))
            d["risk_assessment"] = {"recommendation": rec}
            d["analysis_completeness"].update(ac)
            return guardian.clasificar(d)[0]
        self.assertEqual(con("SAFE"), "segura")
        self.assertEqual(con("CAUTION"), "precaucion")
        self.assertEqual(con("CAUTION", is_complete=False, partially_inspected_files=1), "precaucion")
        self.assertEqual(con("DO_NOT_INSTALL"), "no-instalar")
        self.assertEqual(con("SAFE", entirely_uninspected_files=2), "incompleto")
        self.assertEqual(con("SAFE", analyzer_statuses=[{"analyzer_id": "x", "status": "failed"}]), "incompleto")
        self.assertEqual(con("SAFE", analyzer_statuses=[{"analyzer_id": "x", "status": "degraded"}]), "segura")
        self.assertEqual(con("SAFE", execution_successful=False), "incompleto")
        self.assertEqual(con("QUIEN_SABE"), "incompleto")
        self.assertEqual(guardian.clasificar(None, "se cayó")[0], "incompleto")

    def test_la_version_fijada_es_la_del_modulo(self):
        with open(os.path.join(KIT, "modules", "skillspector", "VERSION"), encoding="utf-8") as fh:
            self.assertEqual(fh.read().strip(), guardian.VERSION_SKILLSPECTOR)

    def test_origenes(self):
        o = guardian.leer_origen("https://github.com/cloudflare/security-audit-skill/tree/main/skills/security-audit")
        self.assertEqual((o["tipo"], o["url"], o["ref"], o["ruta"]),
                         ("git", "https://github.com/cloudflare/security-audit-skill.git", "main",
                          "skills/security-audit"))
        o = guardian.leer_origen("github.com/NVIDIA/SkillSpector", ref="v2.13.8")
        self.assertEqual((o["url"], o["ref"]), ("https://github.com/NVIDIA/SkillSpector.git", "v2.13.8"))
        for malo in ("git@github.com:a/b.git", "http://example.com/x", "ssh://h/x", "file:///etc", "/no/existe/x"):
            with self.assertRaises(guardian.Error, msg=malo):
                guardian.leer_origen(malo)


class Escanear(Guardian):
    def test_sin_escaner_no_hay_guardian(self):
        self.assertFalse(guardian.activo())
        self.assertTrue(guardian.permitida(self.skill(os.path.join(self.tmp, "x"), "x"), False))
        with self.assertRaises(guardian.Error):
            guardian.escanear(os.path.join(self.tmp, "x"))

    def test_sin_claves_y_sin_llm(self):
        self.poner_escaner()
        os.environ.update({"OPENAI_API_KEY": "x", "NVIDIA_INFERENCE_KEY": "x", "SKILLSPECTOR_PROVIDER": "nv_build",
                           "ANTHROPIC_API_KEY": "x", "GITHUB_TOKEN": "x"})
        carpeta = self.skill(os.path.join(self.tmp, "origen"), "fechas")
        with self.callar() as out:
            self.assertEqual(guardian.escanear(carpeta), 0)
        self.assertIn("fechas: segura", out.getvalue())
        llamada = self.escaneos()[-1]
        self.assertIn("--no-llm", llamada["argv"])
        self.assertIsNone(llamada["proveedor"])
        for clave in ("OPENAI_API_KEY", "NVIDIA_INFERENCE_KEY", "SKILLSPECTOR_PROVIDER", "ANTHROPIC_API_KEY",
                      "GITHUB_TOKEN"):
            self.assertNotIn(clave, llamada["env"])

    def test_con_llm_va_el_cli_de_claude(self):
        self.poner_escaner()
        carpeta = self.skill(os.path.join(self.tmp, "origen"), "fechas")
        with self.callar(), mock.patch.dict(os.environ, {"SKILLSPECTOR_PROVIDER": "nv_build"}):
            guardian.escanear(carpeta, llm=True)
        llamada = self.escaneos()[-1]
        self.assertNotIn("--no-llm", llamada["argv"])
        self.assertEqual(llamada["proveedor"], "claude_cli", "nunca el proveedor de NVIDIA que trae por defecto")

    def test_salidas(self):
        self.poner_escaner()
        for veredicto, rc in (("SAFE", 0), ("CAUTION", 1), ("PARCIAL", 1), ("DO_NOT_INSTALL", 3), ("SIN_MIRAR", 3),
                              ("FALLA", 3), ("ROTO", 3)):
            carpeta = self.skill(os.path.join(self.tmp, veredicto), veredicto.lower().replace("_", "-"), veredicto)
            with self.callar():
                self.assertEqual(guardian.escanear(carpeta), rc, veredicto)

    def test_la_huella(self):
        carpeta = self.skill(os.path.join(self.tmp, "h"), "h", extra={"scripts/a.py": "print(1)\n"})
        a = guardian.huella(carpeta)
        escribir(os.path.join(carpeta, "scripts", "__pycache__", "a.cpython-313.pyc"), "x")
        self.assertEqual(guardian.huella(carpeta), a, "__pycache__ no cuenta")
        escribir(os.path.join(carpeta, "scripts", "a.py"), "print(2)\n")
        self.assertNotEqual(guardian.huella(carpeta), a)


class Instalar(Guardian):
    def setUp(self):
        super().setUp()
        self.poner_escaner()

    def instalar(self, origen, **kw):
        with self.callar() as out:
            rc = guardian.instalar(origen, **kw)
        return rc, out.getvalue()

    def test_segura_con_los_enlaces_resueltos(self):
        repo = os.path.join(self.tmp, "repo")       # en un repo git, los enlaces pueden llevar a todo el repo
        escribir(os.path.join(repo, "comun", "guia.md"), "guía\n")
        subprocess.run(["git", "init", "-q", repo], check=True)
        carpeta = self.skill(os.path.join(repo, "skills", "fechas"), "fechas")
        os.symlink(os.path.join(repo, "comun"), os.path.join(carpeta, "referencias"))
        rc, out = self.instalar(carpeta)
        self.assertEqual(rc, 0, out)
        destino = os.path.join(self.skills, "fechas")
        self.assertFalse(os.path.islink(os.path.join(destino, "referencias")))
        self.assertTrue(os.path.isfile(os.path.join(destino, "referencias", "guia.md")))
        reg = guardian.Registro()
        info = reg.datos["instaladas"]["fechas"]
        self.assertEqual((info["origen"], info["veredicto"], info["forzada"]), (carpeta, "segura", False))
        self.assertEqual(info["huella"], guardian.huella(destino))
        self.assertTrue(guardian.permitida(destino, False))
        self.assertEqual(stat.S_IMODE(os.stat(reg.ruta).st_mode), 0o600)
        self.assertEqual(os.listdir(os.path.expanduser("~/.cache/agentes/cuarentena")), [], "la cuarentena se limpia")

    def test_desde_git_se_escanea_lo_que_se_instala(self):
        """El clon guarda los enlaces a otras carpetas del repositorio: se escanea la copia resuelta, la misma que se
        instala, y no la carpeta con enlaces (que SkillSpector podría no seguir)."""
        def traer_falso(origen, trabajo):
            raiz = os.path.join(trabajo, "origen")
            escribir(os.path.join(raiz, "shared", "guia.md"), "guía\n")
            self.skill(os.path.join(raiz, "skills", "auditoria"), "auditoria")
            os.symlink("../../shared", os.path.join(raiz, "skills", "auditoria", "referencias"))
            return raiz, "0123abc"
        with mock.patch.object(guardian, "traer", traer_falso):
            rc, out = self.instalar("https://github.com/o/r", ruta="skills/auditoria")
        self.assertEqual(rc, 0, out)
        self.assertEqual(self.escaneos()[-1]["enlaces"], [], "lo escaneado no lleva enlaces")
        destino = os.path.join(self.skills, "auditoria")
        self.assertTrue(os.path.isfile(os.path.join(destino, "referencias", "guia.md")))
        info = guardian.Registro().datos["instaladas"]["auditoria"]
        self.assertEqual((info["origen"], info["ruta"], info["commit"]),
                         ("https://github.com/o/r.git", "skills/auditoria", "0123abc"))
        self.assertTrue(guardian.permitida(destino, False), "la huella de lo instalado es la de lo escaneado")

    def test_en_la_raiz_y_sin_nombre_se_llama_como_su_origen(self):
        local = os.path.join(self.tmp, "fechas-sueltas")
        escribir(os.path.join(local, "SKILL.md"), "---\ndescription: d\n---\nCuerpo\n")
        rc, out = self.instalar(local)
        self.assertEqual(rc, 0, out)
        self.assertTrue(os.path.isdir(os.path.join(self.skills, "fechas-sueltas")), os.listdir(self.skills))

        def traer_falso(origen, trabajo):
            raiz = os.path.join(trabajo, "origen")
            escribir(os.path.join(raiz, "SKILL.md"), "---\ndescription: d\n---\nCuerpo\n")
            return raiz, "0123abc"
        with mock.patch.object(guardian, "traer", traer_falso):
            rc, out = self.instalar("https://github.com/o/mi-skill")
        self.assertEqual(rc, 0, out)
        self.assertTrue(os.path.isdir(os.path.join(self.skills, "mi-skill")), os.listdir(self.skills))
        self.assertNotIn("origen", os.listdir(self.skills))

    def test_precaucion_se_instala(self):
        rc, out = self.instalar(self.skill(os.path.join(self.tmp, "o"), "dudosa", "CAUTION"))
        self.assertEqual(rc, 1)
        self.assertTrue(os.path.isdir(os.path.join(self.skills, "dudosa")))
        self.assertIn("E2", out)

    def test_lo_que_no_pasa_no_se_instala(self):
        for veredicto in ("DO_NOT_INSTALL", "SIN_MIRAR", "FALLA"):
            nombre = "mala-" + veredicto.lower().replace("_", "-")
            rc, out = self.instalar(self.skill(os.path.join(self.tmp, nombre), nombre, veredicto))
            self.assertEqual(rc, 3, veredicto)
            self.assertFalse(os.path.lexists(os.path.join(self.skills, nombre)), veredicto)
            self.assertIn("--forzar", out)

    def test_forzar_solo_el_usuario_en_su_terminal(self):
        carpeta = self.skill(os.path.join(self.tmp, "o"), "mala", "DO_NOT_INSTALL")
        os.environ["CLAUDECODE"] = "1"
        with self.assertRaisesRegex(guardian.Error, "agente"):
            self.instalar(carpeta, forzar=True)
        os.environ.pop("CLAUDECODE")
        with mock.patch.object(guardian, "agente_en_la_cadena", return_value=(1, "")):
            with self.assertRaisesRegex(guardian.Error, "no hay una terminal"):
                self.instalar(carpeta, forzar=True)
        with mock.patch.object(guardian, "agente_en_la_cadena", return_value=(0, "codex")), \
                mock.patch("sys.stderr", new_callable=io.StringIO) as err:
            self.assertEqual(cli.main(["skill", "instalar", carpeta, "--forzar"]), 2)
        self.assertIn("codex", err.getvalue())
        self.assertFalse(os.path.lexists(os.path.join(self.skills, "mala")))
        with mock.patch.object(guardian, "terminal_humana", return_value=None), \
                mock.patch("builtins.input", return_value="otra"):
            rc, out = self.instalar(carpeta, forzar=True)
        self.assertIn("no coincide", out)
        self.assertFalse(os.path.lexists(os.path.join(self.skills, "mala")))
        with mock.patch.object(guardian, "terminal_humana", return_value=None), \
                mock.patch("builtins.input", return_value="mala"):
            rc, out = self.instalar(carpeta, forzar=True)
        self.assertEqual(rc, 0, "instalada porque lo decidió el usuario")
        destino = os.path.join(self.skills, "mala")
        self.assertTrue(os.path.isdir(destino))
        self.assertTrue(guardian.Registro().datos["instaladas"]["mala"]["forzada"])
        self.assertTrue(guardian.permitida(destino, False), "lo que el usuario fuerza, se reparte")
        # La misma versión otra vez (un instalador que se repite): pasa sin --forzar ni terminal; un agente, ni así.
        rc, out = self.instalar(carpeta)
        self.assertEqual(rc, 0, out)
        self.assertIn("ya la aceptaste", out)
        os.environ["CLAUDECODE"] = "1"
        with self.assertRaisesRegex(guardian.Error, "solo lo hace el usuario"):
            self.instalar(carpeta)
        os.environ.pop("CLAUDECODE")
        # Otra versión: vuelve a pedir que decida el usuario.
        escribir(os.path.join(carpeta, "nuevo.md"), "v2\n")
        rc, out = self.instalar(carpeta)
        self.assertEqual(rc, 3, out)
        self.assertFalse(os.path.exists(os.path.join(destino, "nuevo.md")))

    def test_instalar_y_quitar_solo_el_usuario(self):
        carpeta = self.skill(os.path.join(self.tmp, "o"), "fechas")
        os.environ["CLAUDECODE"] = "1"
        with self.assertRaisesRegex(guardian.Error, r"solo lo hace el usuario.*\(claude\)\. Que lo lance él: "
                                                    r"agentes skill instalar " + carpeta + "$"):
            self.instalar(carpeta)
        self.assertFalse(os.path.lexists(os.path.join(self.skills, "fechas")))
        self.assertEqual(self.escaneos() if os.path.exists(os.path.join(self.home, "escaner.log")) else [], [],
                         "ni escanea: para antes")
        os.environ.pop("CLAUDECODE")
        rc, out = self.instalar(carpeta)               # el usuario, sin terminal (un script, la CI): sí
        self.assertEqual(rc, 0, out)
        with mock.patch.object(guardian, "agente_en_la_cadena", return_value=(0, "agy")), \
                self.assertRaisesRegex(guardian.Error, r"\(agy\)\. Que lo lance él: agentes skill quitar fechas$"):
            guardian.quitar("fechas")
        self.assertTrue(os.path.isdir(os.path.join(self.skills, "fechas")))
        # Si no se pudo mirar la cadena de procesos, hace falta una terminal.
        with mock.patch.object(guardian, "agente_en_la_cadena", return_value=(2, "")), \
                self.assertRaisesRegex(guardian.Error, "no pude ver quién lo pide"):
            guardian.quitar("fechas")
        with mock.patch.object(guardian, "agente_en_la_cadena", return_value=(2, "")), \
                mock.patch("sys.stdin", new=Terminal()), mock.patch("sys.stdout", new=Terminal()) as out:
            self.assertEqual(guardian.quitar("fechas"), 0)
        self.assertIn("quitada", out.getvalue())
        self.assertFalse(os.path.lexists(os.path.join(self.skills, "fechas")))

    def test_el_reintento_lleva_ruta_y_ref(self):
        def traer_falso(origen, trabajo):
            raiz = os.path.join(trabajo, "origen")
            self.skill(os.path.join(raiz, "skills", "rara"), "rara", "DO_NOT_INSTALL")
            return raiz, "0123abc"
        with mock.patch.object(guardian, "traer", traer_falso):
            rc, out = self.instalar("https://github.com/o/r", ruta="skills/rara", ref="0123abc")
        self.assertEqual(rc, 3)
        self.assertIn("agentes skill instalar https://github.com/o/r --ruta skills/rara --ref 0123abc --forzar", out)

    def test_quitar(self):
        rc, _ = self.instalar(self.skill(os.path.join(self.tmp, "o"), "fechas"))
        self.assertEqual(rc, 0)
        escribir(os.path.join(self.skills, "mia", "SKILL.md"), SKILL.format(n="mia"))
        with self.assertRaisesRegex(guardian.Error, "no la instaló el guardián"):
            guardian.quitar("mia", salida=lambda _: None)
        repartida = []
        self.assertEqual(guardian.quitar("fechas", salida=lambda _: None,
                                         repartir=lambda: repartida.append(1) or ["repartido"]), 0)
        self.assertFalse(os.path.lexists(os.path.join(self.skills, "fechas")))
        self.assertNotIn("fechas", guardian.Registro().datos["instaladas"])
        self.assertEqual(repartida, [1], "se reparte, para que Codex y agy la dejen")
        self.assertTrue(os.path.isdir(os.path.join(self.skills, "mia")), "lo tuyo no se toca")
        self.assertEqual(sorted(os.listdir(self.skills)), ["mia"], "sin restos")

    def test_no_pisa_lo_que_no_instalo(self):
        escribir(os.path.join(self.skills, "mia", "SKILL.md"), SKILL.format(n="mia"))
        with self.assertRaisesRegex(guardian.Error, "no instaló el guardián"):
            self.instalar(self.skill(os.path.join(self.tmp, "o"), "mia"))
        rc, _ = self.instalar(self.skill(os.path.join(self.tmp, "p"), "nueva"))
        self.assertEqual(rc, 0)
        escribir(os.path.join(self.tmp, "p", "otro.md"), "v2")
        rc, _ = self.instalar(os.path.join(self.tmp, "p"))        # la suya sí la pone al día
        self.assertEqual(rc, 0)
        self.assertTrue(os.path.isfile(os.path.join(self.skills, "nueva", "otro.md")))

    def test_enlaces_que_salen_y_nombres_raros(self):
        fuera = os.path.join(self.tmp, "fuera", "id_rsa")
        escribir(fuera, "clave")
        carpeta = self.skill(os.path.join(self.tmp, "o"), "trampa")
        os.symlink(fuera, os.path.join(carpeta, "datos"))
        with self.assertRaisesRegex(guardian.Error, "enlace"):
            self.instalar(carpeta)
        self.assertFalse(os.path.lexists(os.path.join(self.skills, "trampa")))
        rara = self.skill(os.path.join(self.tmp, "r"), "x")
        escribir(os.path.join(rara, "SKILL.md"), "---\nname: ../../.ssh\ndescription: d\n---\n")
        with self.assertRaisesRegex(guardian.Error, "no válido"):
            self.instalar(rara)

    def repo_con_skill(self, nombre):
        repo = os.path.join(self.tmp, "repo")
        os.makedirs(repo, exist_ok=True)
        subprocess.run(["git", "init", "-q", repo], check=True)
        return repo, self.skill(os.path.join(repo, "skills", nombre), nombre)

    def test_lo_que_cuelga_de_una_carpeta_enlazada_tambien_se_mira(self):
        """C28: «refs → ../../shared» se queda dentro del repo, pero el enlace «shared/k» lleva fuera. Antes solo se
        miraban los enlaces de la carpeta de la skill, y la copia los seguía todos: lo de fuera llegaba a la
        cuarentena."""
        fuera = os.path.join(self.tmp, "fuera", "credenciales")
        escribir(fuera, "NO-ES-UN-SECRETO")
        repo, carpeta = self.repo_con_skill("foo")
        os.makedirs(os.path.join(repo, "shared"))
        os.symlink(fuera, os.path.join(repo, "shared", "k"))
        os.symlink("../../shared", os.path.join(carpeta, "refs"))
        trabajo = os.path.join(self.tmp, "trabajo")
        os.makedirs(trabajo)
        with self.assertRaisesRegex(guardian.Error, "un enlace sale"):
            guardian.traer(guardian.leer_origen(carpeta), trabajo)
        for d, _, archivos in os.walk(trabajo):
            for a in archivos:
                with open(os.path.join(d, a), encoding="utf-8", errors="replace") as fh:
                    self.assertNotIn("NO-ES-UN-SECRETO", fh.read(), "lo de fuera no llega a la cuarentena")
        with self.assertRaisesRegex(guardian.Error, "un enlace sale"):
            self.instalar(carpeta)
        self.assertFalse(os.path.lexists(os.path.join(self.skills, "foo")))

    def test_dentro_del_repo_se_resuelve_a_cualquier_profundidad(self):
        repo, carpeta = self.repo_con_skill("bar")
        escribir(os.path.join(repo, "comun", "guia.md"), "guía\n")
        os.makedirs(os.path.join(repo, "shared"))
        os.symlink("../comun/guia.md", os.path.join(repo, "shared", "guia.md"))
        os.symlink("../../shared", os.path.join(carpeta, "refs"))
        rc, out = self.instalar(carpeta)
        self.assertEqual(rc, 0, out)
        copia = os.path.join(self.skills, "bar", "refs", "guia.md")
        self.assertFalse(os.path.islink(copia))
        with open(copia, encoding="utf-8") as fh:
            self.assertEqual(fh.read(), "guía\n")

    def test_un_ciclo_de_enlaces_para_la_copia(self):
        _, carpeta = self.repo_con_skill("bucle")
        os.symlink("..", os.path.join(carpeta, "arriba"))           # skills/bucle/arriba/bucle/arriba/…
        with self.assertRaisesRegex(guardian.Error, "ciclo"):
            guardian.copiar(carpeta, os.path.join(self.tmp, "copia"), raiz=carpeta + "/../..")
        with self.assertRaisesRegex(guardian.Error, "ciclo"):
            self.instalar(carpeta)

    def test_un_enlace_roto_o_un_archivo_especial_paran_la_copia(self):
        carpeta = self.skill(os.path.join(self.tmp, "especial"), "especial")
        os.mkfifo(os.path.join(carpeta, "tuberia"))                  # abrirla para leer colgaría la copia
        with self.assertRaisesRegex(guardian.Error, "no es un archivo normal"):
            guardian.copiar(carpeta, os.path.join(self.tmp, "copia1"), raiz=carpeta)
        os.remove(os.path.join(carpeta, "tuberia"))
        os.symlink("no-existe", os.path.join(carpeta, "roto"))
        with self.assertRaisesRegex(guardian.Error, "no lleva a ninguna parte"):
            guardian.copiar(carpeta, os.path.join(self.tmp, "copia2"), raiz=carpeta)

    def test_varias_hay_que_elegir(self):
        raiz = os.path.join(self.tmp, "coleccion")
        self.skill(os.path.join(raiz, "skills", "a"), "a")
        self.skill(os.path.join(raiz, "skills", "b"), "b")
        with self.assertRaisesRegex(guardian.Error, "--skill"):
            self.instalar(raiz)
        rc, _ = self.instalar(raiz, skill="b")
        self.assertEqual(rc, 0)
        self.assertTrue(os.path.isdir(os.path.join(self.skills, "b")))
        self.assertFalse(os.path.exists(os.path.join(self.skills, "a")))


class Repartir(Guardian):
    """«agentes sincronizar»: lo que no pasa no llega a Codex ni a agy, y lo nuevo espera al escaneo."""

    def setUp(self):
        super().setUp()
        self.poner_escaner()
        self.skill(os.path.join(self.skills, "buena"), "buena")
        self.skill(os.path.join(self.skills, "mala"), "mala", "DO_NOT_INSTALL")
        reg = guardian.Registro()
        for n in ("buena", "mala"):
            guardian.escanear_carpeta(os.path.join(self.skills, n), reg, nombre=n)
        reg.guardar()
        self.skill(os.path.join(self.skills, "nueva"), "nueva")
        escribir(os.path.join(self.home, ".claude", "settings.json"), "{}")
        self.maquina = cargar()

    def codex(self):
        c = codex.planear_skills()
        if c:
            c[2]()
        return sorted(os.listdir(codex.dir_skills()))

    def agy(self):
        c = instalar.skills_agy(self.maquina)
        if c:
            c[2]()
        return sorted(os.listdir(os.path.expanduser(instalar.DIR_SKILLS_AGY)))

    def test_lo_que_no_pasa_no_se_reparte(self):
        self.assertEqual(self.codex(), ["buena"])
        self.assertEqual(self.agy(), ["buena"])

    def test_security_audit_no_va_a_agy(self):
        """Cloudflare no la probó en agy (modules/security-audit): Claude y Codex sí."""
        self.skill(os.path.join(self.skills, "security-audit"), "security-audit")
        reg = guardian.Registro()
        guardian.escanear_carpeta(os.path.join(self.skills, "security-audit"), reg, nombre="security-audit")
        reg.guardar()
        self.assertIn("security-audit", self.codex())
        self.assertNotIn("security-audit", self.agy())

    def test_lo_nuevo_se_escanea_antes(self):
        lineas = []
        quedan = guardian.antes_de_repartir([(n, os.path.join(self.skills, n)) for n in ("buena", "mala", "nueva")],
                                            salida=lineas.append)
        self.assertEqual(quedan, 0)
        self.assertTrue(any("nueva" in x for x in lineas))
        self.assertEqual(self.codex(), ["buena", "nueva"])
        self.assertEqual(self.agy(), ["buena", "nueva"])

    def test_con_tope_lo_que_ya_estaba_sigue(self):
        curada = os.path.expanduser(instalar.DIR_SKILLS_AGY)     # «nueva» ya se le repartía a agy
        os.makedirs(curada, exist_ok=True)
        os.symlink(os.path.join(self.skills, "nueva"), os.path.join(curada, "nueva"))
        self.skill(os.path.join(self.skills, "otra"), "otra")
        lineas = []
        quedan = guardian.antes_de_repartir([("otra", os.path.join(self.skills, "otra")),
                                             ("nueva", os.path.join(self.skills, "nueva"))],
                                            salida=lineas.append, maximo=1)
        self.assertEqual(quedan, 1)
        self.assertIn("sin escanear", lineas[-1])
        self.assertEqual(self.agy(), ["buena", "nueva", "otra"], "la que ya se repartía sigue; la nueva escaneada entra")

    def test_aceptar_y_revisar(self):
        informe = os.path.join(self.tmp, "informe.md")
        with self.callar() as out:
            rc = guardian.revisar(informe_md=informe, paralelo=2)
        self.assertEqual(rc, 3, out.getvalue())
        with open(informe, encoding="utf-8") as fh:
            texto = fh.read()
        self.assertIn("| mala | claude | NO INSTALAR", texto)
        with mock.patch.object(guardian, "agente_en_la_cadena", return_value=(0, "claude")), \
                self.assertRaisesRegex(guardian.Error, "usuario"):
            guardian.aceptar("mala")
        with mock.patch.object(guardian, "terminal_humana", return_value=None), \
                mock.patch("builtins.input", return_value="mala"), self.callar():
            self.assertEqual(guardian.aceptar("mala"), 0)
        guardian._CACHE.clear()
        self.assertIn("mala", self.codex())
        with self.callar():
            self.assertEqual(guardian.revisar(paralelo=1), 0)
        escribir(os.path.join(self.skills, "mala", "SKILL.md"), SKILL.format(n="mala") + "cambio\n")
        guardian._CACHE.clear()
        self.assertIn("mala", self.codex(), "la que ya se repartía sigue hasta que se escanee")
        guardian.antes_de_repartir([("mala", os.path.join(self.skills, "mala"))], salida=lambda x: None)
        self.assertNotIn("mala", self.codex(), "escaneada otra vez, la aceptación de antes ya no vale")


class Barreras(Guardian):
    """El cortafuegos de agy, las reglas de Codex y las de Claude: ningún agente instala por su cuenta."""

    def orden(self, linea):
        return cortafuegos.decidir("run_command", {"CommandLine": linea, "Cwd": self.tmp})

    def test_las_ordenes_que_instalan(self):
        for linea in ("npx skills add vercel-labs/agent-skills -g", "npx -y skills@latest add a/b", "bunx skills add a",
                      "pnpm dlx skills add a/b", "claude plugin install figma@claude-plugins-official",
                      "claude plugin marketplace add anthropics/skills", "claude mcp add fs -- npx -y srv",
                      "claude mcp add-json x {}", "codex mcp add fs -- npx srv", "codex plugin add x",
                      "agy plugin install x@y", "agy mcp add fs npx -y srv", "cd /tmp && npx skills add a/b"):
            r = self.orden(linea)
            self.assertEqual(r and r[0], "deny", linea)
            self.assertIn("agentes skill instalar", r[1], linea)
        for linea in ("npx prettier --check .", "claude mcp list", "agy plugin list", "codex mcp list",
                      "agentes skill instalar ./x", "agentes skill escanear https://github.com/a/b"):
            self.assertIsNone(self.orden(linea), linea)

    def test_escribir_donde_viven(self):
        for linea in ("cp -r /tmp/x ~/.claude/skills/x", "rm -rf ~/.codex/skills/y", "ln -s ~/dev/x ~/.claude/skills/x",
                      "echo '{}' > ~/.gemini/config/mcp_config.json", "mv /tmp/p ~/.claude/plugins/p",
                      "rm -rf ~/.claude", "tar -xf /tmp/s.tgz -C ~/.agents/skills",
                      "cp /tmp/f ~/.local/share/agentes/bin/skillspector", "echo x > ~/.gemini/config/hooks.json",
                      "git clone https://e.com/r ~/.claude/skills/r", "git init ~/.codex/skills/n",
                      "unzip /tmp/s.zip -d ~/.claude/skills", "cd ~/.agents/skills && tar -xf /tmp/s.tgz",
                      "echo > ~/.codex/rules/agentes.rules", "rm ~/.codex/hooks.json",
                      "tar -x -f /tmp/s.tgz --directory=" + os.path.join(self.home, ".claude", "plugins")):
            r = self.orden(linea)
            self.assertEqual(r and r[0], "deny", linea)
        destino = os.path.join(self.skills, "x", "SKILL.md")
        r = cortafuegos.decidir("write_to_file", {"TargetFile": destino, "CodeContent": "x"})
        self.assertEqual(r and r[0], "deny")
        for linea in ("cat ~/.claude/skills/x/SKILL.md", "ls ~/.codex/skills", "cp /tmp/a /tmp/b",
                      "grep -r name ~/.claude/plugins", 'cp -r x "$D"', "unzip /tmp/s.zip -d /tmp/s",
                      "git clone https://e.com/r /tmp/r"):
            self.assertIsNone(self.orden(linea), linea)

    def test_valen_aunque_el_cerebro_cambie_las_de_fabrica(self):
        ruta = os.path.join(self.tmp, "rules.json")
        escribir(ruta, json.dumps({"version": 1, "rules": [{"pattern": ["deploy-prod"], "decision": "forbidden",
                                                            "reason": "r", "match": ["deploy-prod now"],
                                                            "not_match": ["ls"]}]}))
        os.environ["AGENTES_RULES_JSON"] = ruta
        cargadas = reglas.cargar_reglas()
        for r in reglas.REGLAS_INSTALACION:
            self.assertIn(r, cargadas)
        self.assertIn('"claude", "mcp"', codex.texto_reglas(cargadas))

    def test_las_de_claude(self):
        deny = guardian.reglas_claude()
        for r in ("Bash(npx skills:*)", "Bash(claude mcp add:*)", "Bash(claude plugin install:*)",
                  "Bash(agy plugin install:*)", "Bash(codex mcp add:*)", "Edit(~/.claude/skills/**)",
                  "Edit(~/.claude/plugins/**)", "Edit(~/.codex/skills/**)", "Edit(~/.claude.json)",
                  "Edit(~/.local/share/agentes/guardian/**)", "Edit(~/.claude/settings.json)"):
            self.assertIn(r, deny)
        # Ni Claude ni agy reescriben la configuración de Claude, donde están estas mismas reglas y sus hooks.
        self.assertTrue(guardian.protegida(os.path.join(self.home, ".claude", "settings.json")))
        self.assertIsNone(guardian.protegida(os.path.join(self.home, ".claude", "CLAUDE.md")))
        ruta = os.path.join(self.home, ".claude", "settings.json")
        escribir(ruta, json.dumps({"permissions": {"deny": ["mcp__linkedin__send_message"]}}))
        c = instalar.permisos_claude()
        self.assertIsNotNone(c)
        c[2]()
        with open(ruta, encoding="utf-8") as fh:
            datos = json.load(fh)
        self.assertEqual(datos["permissions"]["deny"][0], "mcp__linkedin__send_message", "lo suyo se queda")
        self.assertTrue(set(deny) <= set(datos["permissions"]["deny"]))
        self.assertIsNone(instalar.permisos_claude(), "idempotente")


class Cli(Guardian):
    def test_ordenes(self):
        self.poner_escaner()
        carpeta = self.skill(os.path.join(self.tmp, "o"), "fechas")
        with self.callar():
            self.assertEqual(cli.main(["skill", "escanear", carpeta]), 0)
            self.assertEqual(cli.main(["skill", "escanear", carpeta, "--json"]), 0)
        with mock.patch("sys.stderr", new_callable=io.StringIO) as err:
            self.assertEqual(cli.main(["skill"]), 2)
            self.assertEqual(cli.main(["skill", "borrar", "x"]), 2)
            self.assertEqual(cli.main(["skill", "escanear", "/no/existe"]), 2)
        self.assertIn("no existe", err.getvalue())
        with self.callar():
            self.assertEqual(cli.main(["skill", "instalar", carpeta]), 0)
        self.assertTrue(os.path.isdir(os.path.join(self.skills, "fechas")))
        escribir(os.path.join(self.home, ".claude", "settings.json"), "{}")
        with mock.patch.dict(os.environ, {"CODEX_THREAD_ID": "t"}), \
                mock.patch("sys.stderr", new_callable=io.StringIO) as err:
            self.assertEqual(cli.main(["skill", "quitar", "fechas"]), 2)
        self.assertIn("solo lo hace el usuario", err.getvalue())
        self.assertTrue(os.path.isdir(os.path.join(self.skills, "fechas")))
        with self.callar() as out:
            self.assertEqual(cli.main(["skill", "quitar", "fechas"]), 0)
        self.assertFalse(os.path.lexists(os.path.join(self.skills, "fechas")))
        self.assertIn("quitada", out.getvalue())
        with mock.patch("sys.stderr", new_callable=io.StringIO) as err:
            self.assertEqual(cli.main(["skill", "quitar", "fechas"]), 2)
        self.assertIn("no la instaló el guardián", err.getvalue())


ESCRITOR = r'''
import os, sys, time
sys.path.insert(0, sys.argv[1])
from agentes import guardian
seccion, prefijo, n, senal = sys.argv[2], sys.argv[3], int(sys.argv[4]), sys.argv[5]
reg = guardian.Registro()                  # abierto todo el rato, como un «skill revisar»
print("listo", flush=True)
while not os.path.exists(senal):
    time.sleep(0.01)
for i in range(n):
    reg.datos[seccion][f"{prefijo}-{i}"] = {"i": i}
    reg.cambiado = True
    reg.guardar()
'''


class RegistroCompartido(Entorno):
    """Varias órdenes con el registro abierto a la vez. El 12-dic, un «agentes skill revisar» de una hora se comió un
    «aceptar» y una instalación forzada que el usuario hizo mientras: guardaba lo que había leído al empezar."""

    def guardar(self, reg):
        reg.cambiado = True
        reg.guardar()

    def test_un_escaneo_largo_no_se_come_lo_que_acepta_o_instala_el_usuario(self):
        largo = guardian.Registro()
        aceptar = guardian.Registro()
        aceptar.datos["aceptadas"]["h-ad"] = {"nombre": "ad-creative"}
        self.guardar(aceptar)
        instalar = guardian.Registro()
        instalar.datos["instaladas"]["security-audit"] = {"huella": "h-sa", "forzada": True}
        instalar.datos["aceptadas"]["h-sa"] = {"nombre": "security-audit"}
        self.guardar(instalar)
        largo.datos["escaneos"]["h-x"] = {"veredicto": "segura"}
        self.guardar(largo)
        datos = guardian.Registro().datos
        self.assertEqual(sorted(datos["aceptadas"]), ["h-ad", "h-sa"])
        self.assertIn("security-audit", datos["instaladas"])
        self.assertIn("h-x", datos["escaneos"])
        self.assertIn("h-ad", largo.datos["aceptadas"], "y el escaneo largo lo ve desde que guarda")
        carpeta = guardian.dir_guardian()
        for nombre in ("registro.json", "registro.lock"):
            self.assertEqual(stat.S_IMODE(os.stat(os.path.join(carpeta, nombre)).st_mode), 0o600, nombre)

    def test_lo_que_otro_quita_no_vuelve(self):
        antes = guardian.Registro()
        antes.datos["instaladas"]["vieja"] = {"huella": "h-v"}
        self.guardar(antes)
        largo = guardian.Registro()
        quitar = guardian.Registro()
        del quitar.datos["instaladas"]["vieja"]
        self.guardar(quitar)
        largo.datos["escaneos"]["h-x"] = {"veredicto": "segura"}
        self.guardar(largo)
        self.assertNotIn("vieja", guardian.Registro().datos["instaladas"])

    def test_cada_guardar_lleva_solo_lo_nuevo(self):
        largo = guardian.Registro()
        largo.datos["escaneos"]["a"] = {"veredicto": "segura"}
        self.guardar(largo)
        otro = guardian.Registro()
        otro.datos["escaneos"]["a"] = {"veredicto": "no-instalar"}
        self.guardar(otro)
        largo.datos["escaneos"]["b"] = {"veredicto": "segura"}
        self.guardar(largo)
        escaneos = guardian.Registro().datos["escaneos"]
        self.assertEqual(escaneos["a"]["veredicto"], "no-instalar", "lo que ya guardó no vuelve a pisar lo de otro")
        self.assertIn("b", escaneos)

    def test_sin_cambios_no_escribe(self):
        reg = guardian.Registro()
        reg.guardar()
        self.assertFalse(os.path.exists(guardian.ruta_registro()))

    def test_el_cerrojo_hace_esperar_al_otro_proceso(self):
        os.makedirs(guardian.dir_guardian(), exist_ok=True)
        senal = os.path.join(self.tmp, "ya")
        escribir(senal)
        orden = [sys.executable, "-I", "-c", ESCRITOR, os.path.join(KIT, "lib"), "aceptadas", "h", "1", senal]
        with guardian._cerrojo(os.path.join(guardian.dir_guardian(), "registro.lock")):
            p = subprocess.Popen(orden, stdout=subprocess.PIPE, text=True)
            self.addCleanup(p.kill)
            self.assertEqual(p.stdout.readline().strip(), "listo")
            time.sleep(0.5)
            self.assertIsNone(p.poll(), "espera a que se suelte el cerrojo")
            self.assertEqual(guardian.Registro().datos["aceptadas"], {})
        p.communicate(timeout=30)
        self.assertEqual(p.returncode, 0)
        self.assertIn("h-0", guardian.Registro().datos["aceptadas"])

    def test_dos_procesos_a_la_vez(self):
        senal = os.path.join(self.tmp, "ya")
        n = 50
        procesos = []
        for seccion, prefijo in (("escaneos", "revisar"), ("aceptadas", "aceptar")):
            p = subprocess.Popen([sys.executable, "-I", "-c", ESCRITOR, os.path.join(KIT, "lib"), seccion, prefijo,
                                  str(n), senal], stdout=subprocess.PIPE, text=True)
            self.addCleanup(p.kill)
            procesos.append(p)
        for p in procesos:                   # los dos han leído el registro (vacío) antes de que nadie escriba
            self.assertEqual(p.stdout.readline().strip(), "listo")
        escribir(senal)
        for p in procesos:
            p.communicate(timeout=60)
            self.assertEqual(p.returncode, 0)
        datos = guardian.Registro().datos
        self.assertEqual(set(datos["escaneos"]), {f"revisar-{i}" for i in range(n)})
        self.assertEqual(set(datos["aceptadas"]), {f"aceptar-{i}" for i in range(n)})


class Cadena(unittest.TestCase):
    """agente_en_la_cadena sube por la cadena de procesos: aquí, una /proc de mentira."""

    def setUp(self):
        variables = mock.patch.dict(os.environ)
        variables.start()
        self.addCleanup(variables.stop)
        for v in ("CLAUDECODE", "CODEX_THREAD_ID", "ANTIGRAVITY_AGENT"):
            os.environ.pop(v, None)
        self.proc = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.proc)

    def proceso(self, pid, nombre, padre):
        escribir(os.path.join(self.proc, str(pid), "comm"), nombre + "\n")
        escribir(os.path.join(self.proc, str(pid), "status"), f"Name:\t{nombre}\nPPid:\t{padre}\n")

    def test_cadena(self):
        self.proceso(os.getppid(), "bash", 4242)
        self.proceso(4242, "claude", 1)
        self.assertEqual(CADENA_REAL(self.proc), (0, "claude"))
        self.proceso(4242, "sshd", 1)
        self.assertEqual(CADENA_REAL(self.proc), (1, ""), "hasta el 1 sin agentes")
        self.proceso(4242, "login", 4343)
        self.assertEqual(CADENA_REAL(self.proc), (2, ""), "un eslabón que no se puede leer")
        os.environ["CODEX_THREAD_ID"] = "t"
        self.assertEqual(CADENA_REAL(self.proc), (0, "codex"), "las variables, antes que los procesos")


if __name__ == "__main__":
    unittest.main()
