"""La trampa de secretos: el ledger los tacha, el reflector no los escribe y «agentes validar» avisa.

Los secretos de mentira se montan al ejecutar (por partes), para que ningún escáner tome este archivo por una fuga.
"""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

import apoyo  # noqa: F401
from agentes import ledger, reflexionar, secretos, validar

OPENAI = "sk" + "-proj-" + "Ab3" * 12
GITHUB = "gh" + "p_" + "x7Y" * 12
GOOGLE = "AI" + "za" + "S" * 35
AWS = "AK" + "IA" + "ABCDEFGHIJKLMNOP"
PEM = "-----BEGIN " + "OPENSSH PRIVATE KEY-----"
BEARER = "Authorization: " + "Bearer " + "abc.DEF-ghi_" * 3
# Un token OAuth de Google como los de gcloud o de una cuenta de servicio: con puntos dentro.
YA29 = "ya" + "29." + "c." + "b0AXv0zT" + "Kq7" * 8 + "." + "Hx2_" * 6 + "-Zw9" * 4


def pem(tipo="", cuerpo=4, cabeceras=(), fin=True):
    """Un bloque PEM de mentira: cabecera, cabeceras PEM opcionales (con su línea en blanco), líneas base64 y END."""
    lineas = ["-----BEGIN " + tipo + "PRIVATE KEY" + (" BLOCK" if tipo == "PGP " else "") + "-----"]
    if cabeceras:
        lineas += list(cabeceras) + [""]
    lineas += [("MIIEvQIB" + str(i) + "Kq7/" * 14)[:64] for i in range(cuerpo)] + ["=Zx9Q"]
    if fin:
        lineas.append("-----END " + tipo + "PRIVATE KEY" + (" BLOCK" if tipo == "PGP " else "") + "-----")
    return "\n".join(lineas)


def segundos(texto):
    """Lo que tarda buscar() con «texto», medido en otro proceso: si un patrón vuelve atrás sin fin, el test falla a
    los 20 s en vez de colgar la suite."""
    codigo = ("import sys, time; sys.path.insert(0, sys.argv[1]); from agentes import secretos; "
              "t = sys.stdin.buffer.read().decode('utf-8'); t0 = time.perf_counter(); secretos.buscar(t); "
              "print(time.perf_counter() - t0)")
    try:
        r = subprocess.run([sys.executable, "-I", "-c", codigo, os.path.join(apoyo.KIT, "lib")],
                           input=texto.encode("utf-8"), capture_output=True, timeout=20)
    except subprocess.TimeoutExpired:
        return float("inf")
    if r.returncode != 0:
        raise AssertionError(r.stderr.decode("utf-8", "replace"))
    return float(r.stdout)


class Buscar(unittest.TestCase):
    def test_reconoce_las_formas_conocidas(self):
        for secreto, tipo in ((OPENAI, "clave de OpenAI"), (GITHUB, "token de GitHub"), (GOOGLE, "clave de Google"),
                              (AWS, "clave de AWS"), (PEM, "clave privada PEM"), (BEARER, "token Bearer")):
            with self.subTest(tipo=tipo):
                hallados = secretos.buscar(f"línea uno\nantes {secreto} después\n")
                self.assertEqual([(h.tipo, h.linea) for h in hallados], [(tipo, 2)])

    def test_no_ve_secretos_en_texto_normal(self):
        for texto in ("usa scikit-learn y sk-learn", "skeleton key", "el token de sesión caduca", "Bearer corto",
                      "la skill sk-review-pull-requests-rapido-y-limpio",
                      "ghp_corto", "AKIA en minúsculas akiaabcdefghijklmnop", "eyJ.no.es"):
            with self.subTest(texto=texto):
                self.assertEqual(secretos.buscar(texto), [])

    def test_tachar_quita_el_secreto_y_deja_lo_demas(self):
        t = secretos.tachar(f"cat ~/x {OPENAI} y {GITHUB}")
        self.assertNotIn(OPENAI, t)
        self.assertNotIn(GITHUB, t)
        self.assertEqual(t, "cat ~/x [secreto tachado: clave de OpenAI] y [secreto tachado: token de GitHub]")
        self.assertEqual(secretos.tachar_todo({"a": [f"x {AWS}"], "n": 3}), {"a": ["x [secreto tachado: clave de AWS]"], "n": 3})


class ClavesPEM(unittest.TestCase):
    """P1-1 (revisión 4): de una clave PEM se tachaba la cabecera y el cuerpo quedaba en claro."""

    def assertSinClave(self, texto):
        for trozo in ("MIIEvQIB", "Kq7/", "Zx9Q", "PRIVATE KEY", "Proc-Type", "DEK-Info", "Version"):
            self.assertNotIn(trozo, texto)

    def test_el_bloque_entero_de_begin_a_end(self):
        for tipo in ("", "RSA ", "EC ", "DSA ", "OPENSSH ", "ENCRYPTED ", "PGP "):
            with self.subTest(tipo=tipo):
                t = secretos.tachar(f"antes\n{pem(tipo)}\ndespués\n")
                self.assertEqual(t, "antes\n[secreto tachado: clave privada PEM]\ndespués\n")

    def test_con_cabeceras_pem_o_pgp(self):
        for tipo, cabeceras in (("RSA ", ("Proc-Type: 4,ENCRYPTED", "DEK-Info: AES-128-CBC,0A1B2C3D4E5F6A7B")),
                                ("PGP ", ("Version: GnuPG v2", "Comment: https://example.org/clave"))):
            for fin in (True, False):
                with self.subTest(tipo=tipo, fin=fin):
                    t = secretos.tachar(f"x {pem(tipo, cabeceras=cabeceras, fin=fin)}\n")
                    self.assertEqual(t, "x [secreto tachado: clave privada PEM]\n")

    def test_dentro_de_un_json_con_los_saltos_escritos(self):
        """El private_key de una cuenta de servicio de Google: la clave va en una cadena, con «\\n»."""
        datos = json.dumps({"type": "service_account", "private_key": pem() + "\n", "client_id": "123"})
        t = secretos.tachar(datos)
        self.assertSinClave(t)
        self.assertEqual(json.loads(t)["private_key"], "[secreto tachado: clave privada PEM]\n")
        self.assertEqual(json.loads(t)["client_id"], "123")
        cortado = secretos.tachar(json.dumps({"k": pem(fin=False)})[:-9])
        self.assertSinClave(cortado)

    def test_sin_end_tambien_las_lineas_que_siguen(self):
        for final in ("", "\n", "\n\nY aquí sigue el texto.\n", "\n\"} y más"):
            with self.subTest(final=final):
                t = secretos.tachar("x\n" + pem(fin=False) + final)
                self.assertSinClave(t)
                self.assertEqual(t, "x\n[secreto tachado: clave privada PEM]" + final)

    def test_sin_retroceso_catastrofico(self):
        cabecera = "-----BEGIN " + "RSA PRIVATE KEY-----"
        b64 = ("MIIEvQIB" + "Kq7/" * 14)[:64]
        for nombre, texto in (
            ("un bloque sin END", cabecera + ("\n" + b64) * 16_000),
            ("muchas cabeceras sin END", (cabecera + "\n") * 35_000),
            ("una cabecera y un megabyte sin guiones", cabecera + "x" * 1_000_000),
            ("guiones de cuatro en cuatro", cabecera + "----x" * 200_000),
            ("saltos de línea", cabecera + "\n" * 1_000_000),
            ("saltos escritos", cabecera + "\\n" * 500_000),
            ("comienzos de cabecera", "-----BEGIN " * 90_000),
            ("bloques enteros", (pem("RSA ") + "\n") * 2_500),
        ):
            with self.subTest(nombre=nombre):
                self.assertLess(segundos(texto), 1.0)


class Solapes(unittest.TestCase):
    """P1-2 (revisión 4): «ya29.» con puntos se escapaba, y un tramo corto que se solapaba anulaba al largo."""

    def test_ya29_con_puntos_y_sin_comerse_el_punto_final(self):
        self.assertEqual(secretos.tachar(f"el token {YA29}."), "el token [secreto tachado: token OAuth de Google].")
        corto = "ya" + "29." + "c.b0" + "Ab3_" * 6
        self.assertEqual(secretos.tachar(f"({corto})"), "([secreto tachado: token OAuth de Google])")

    def test_aiza_con_limite_al_final(self):
        self.assertEqual([h.tipo for h in secretos.buscar(f"key={GOOGLE}&x=1")], ["clave de Google"])
        self.assertEqual(secretos.buscar(GOOGLE + "Qz9"), [])          # 42 caracteres no son una clave de Google

    def test_un_bearer_que_contiene_otro_secreto_se_tacha_entero(self):
        for dentro in (YA29, GOOGLE + "-mas-token-9", AWS + ".resto-del-token-42"):
            with self.subTest(dentro=dentro[:6]):
                t = secretos.tachar(f"curl -H 'Authorization: Bearer {dentro}' https://x")
                self.assertEqual(t, "curl -H 'Authorization: [secreto tachado: token Bearer]' https://x")

    def test_los_solapes_se_funden(self):
        [h] = secretos.buscar(f"Bearer {AWS}.resto-del-token-42 y más")
        self.assertEqual((h.tipo, h.inicio), ("token Bearer", 0))
        hallados = secretos.buscar(f"a {GITHUB}\nb {YA29}\nc {OPENAI}")
        self.assertEqual([(h.tipo, h.linea) for h in hallados],
                         [("token de GitHub", 1), ("token OAuth de Google", 2), ("clave de OpenAI", 3)])


class FalsosPositivos(unittest.TestCase):
    """P2-12 (revisión 4): «Bearer» seguido de un salto de línea, o una skill «sk-…» con fecha, no son secretos."""

    def test_bearer_solo_con_espacio_o_tabulador(self):
        for texto in ("Bearer\nauthentication-middleware-config", "bearer\r\nauthentication-middleware-config",
                      "Usa el esquema Bearer\n\nauthentication_middleware_configuration"):
            with self.subTest(texto=texto):
                self.assertEqual(secretos.buscar(texto), [])
        for sep in (" ", "\t", " \t "):
            with self.subTest(sep=sep):
                [h] = secretos.buscar("x Bearer" + sep + "abc.DEF-ghi_" * 3)
                self.assertEqual((h.tipo, h.inicio), ("token Bearer", 2))

    def test_openai_con_prefijo_moderno_o_antigua_sin_guiones(self):
        cuerpo = "Ab3x_" * 9 + "-Zq7"
        antigua = "sk" + "-" + "Kq7x" * 5 + "T3Blbk" + "FJ" + "Wd2m" * 5    # 48 caracteres sin guiones
        for clave in ("sk" + "-proj-" + cuerpo, "sk" + "-svcacct-" + cuerpo, "sk" + "-admin-" + cuerpo,
                      "sk" + "-None-" + cuerpo, antigua):
            with self.subTest(clave=clave[:10]):
                self.assertEqual([(h.tipo, h.inicio, h.fin) for h in secretos.buscar(f"«{clave}»")],
                                 [("clave de OpenAI", 1, 1 + len(clave))])

    def test_un_nombre_de_skill_con_guiones_no_es_una_clave(self):
        for nombre in ("sk-review-pull-requests-rapido-2026-12-12", "sk-reviewer2026rapidoylimpiocompleto-v2",
                       "sk-revisa-los-pull-requests-de-la-semana-42", "sk-" + "sinningundigitoenelnombre" * 2):
            with self.subTest(nombre=nombre):
                self.assertEqual(secretos.buscar(f"la skill {nombre} y su carpeta .claude/skills/{nombre}/"), [])

    def test_ningun_patron_vuelve_atras_cuadraticamente(self):
        """Un texto de 1 MB hecho para que un patrón recorra el resto del texto en cada comienzo posible."""
        for nombre, texto in (
            ("«sk-» sin dígitos", "sk-" * 330_000),
            ("«sk-proj-» cortos", ("sk" + "-proj-" + "ab-" * 8 + " ") * 30_000),
            ("JWT sin puntos", ("-eyJ" + "a" * 250) * 4_000),
            ("JWT con un punto", ("-eyJ" + "a" * 20 + ".eyJ" + "b" * 1_000) * 1_000),
            ("Bearer y espacios", ("Bearer" + " " * 1_000 + "x") * 1_000),
            ("ya29 con puntos al final", ("ya" + "29." + "a" * 18 + "." * 1_000 + " ") * 1_000),
        ):
            with self.subTest(nombre=nombre):
                self.assertLess(segundos(texto), 1.0)


class TacharTodo(unittest.TestCase):
    """P2-7 (revisión 4): las claves de un dict quedaban sin tachar, y un ciclo o una anidación honda reventaban."""

    def test_tacha_las_claves_sin_pisar_ninguna(self):
        otra = "sk" + "-proj-" + "Zq9" * 12
        marca = "[secreto tachado: clave de OpenAI]"
        datos = {OPENAI: 1, "normal": {otra: 2}, otra: 3, marca: 4, marca + " #2": 5, 7: GITHUB}
        t = secretos.tachar_todo(datos)
        texto = json.dumps(t)
        for secreto in (OPENAI, otra, GITHUB):
            self.assertNotIn(secreto, texto)
        self.assertEqual(sorted(v for v in t.values() if isinstance(v, int)), [1, 3, 4, 5])
        self.assertEqual((t[marca], t[marca + " #2"]), (4, 5))          # las que ya estaban no se tocan
        self.assertEqual(t["normal"], {marca: 2})
        self.assertEqual(t[7], "[secreto tachado: token de GitHub]")
        self.assertEqual(len(t), len(datos))

    def test_recortar_tacha_antes_y_no_parte_la_marca(self):
        texto = "x" * 100 + " " + OPENAI + " y sigue"
        self.assertEqual(secretos.recortar(texto, 120), "x" * 100 + " ")
        self.assertEqual(secretos.recortar(texto, 200), "x" * 100 + " [secreto tachado: clave de OpenAI] y sigue")
        self.assertEqual(secretos.recortar("corto", 80), "corto")
        # Cortar puede dejar a la vista lo que el texto entero no era (una clave de Google de 39 caracteres dentro de
        # una cadena más larga): lo recortado se vuelve a tachar.
        self.assertEqual(secretos.recortar("k " + GOOGLE + "Qz9", 41), "k [secreto tachado: clave de Google]")

    def test_un_ciclo_o_una_anidacion_honda_no_revientan(self):
        ciclo = {"orden": f"echo {OPENAI}", "hijos": []}
        ciclo["hijos"].append(ciclo)
        t = secretos.tachar_todo(ciclo)
        self.assertEqual(t["hijos"], ["[ciclo]"])
        self.assertNotIn(OPENAI, json.dumps(t))
        hondo = cima = []
        for _ in range(5_000):
            hondo.append([])
            hondo = hondo[0]
        hondo.append(OPENAI)
        texto = json.dumps(secretos.tachar_todo({"x": cima}))
        self.assertIn("[demasiado hondo]", texto)
        self.assertNotIn(OPENAI, texto)
        compartida = [OPENAI]                       # la misma lista dos veces no es un ciclo
        self.assertEqual(secretos.tachar_todo({"a": compartida, "b": compartida}),
                         {"a": ["[secreto tachado: clave de OpenAI]"], "b": ["[secreto tachado: clave de OpenAI]"]})


class Escrituras(unittest.TestCase):
    def setUp(self):
        self.tmp = os.path.realpath(tempfile.mkdtemp(prefix="secretos-test-"))
        self.env_antes = dict(os.environ)
        self.harness = os.path.join(self.tmp, "brain")
        shutil.copytree(os.path.join(apoyo.KIT, "templates", "brain"), self.harness)
        self.ledger_path = os.path.join(self.tmp, "ledger.jsonl")
        os.environ["AGENTES_LEDGER_PATH"] = self.ledger_path

    def tearDown(self):
        os.environ.clear()
        os.environ.update(self.env_antes)
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_el_ledger_no_guarda_el_secreto(self):
        ledger.registrar("firewall", "deny", target="run_command", detail=f"curl -H '{BEARER}'",
                         extra={"orden": f"echo {OPENAI}"})
        with open(self.ledger_path, encoding="utf-8") as fh:
            linea = fh.read()
        self.assertNotIn("abc.DEF-ghi_", linea)
        self.assertNotIn(OPENAI, linea)
        evento = json.loads(linea)
        self.assertIn("[secreto tachado: token Bearer]", evento["detail"])
        self.assertIn("[secreto tachado: clave de OpenAI]", evento["extra"]["orden"])

    def test_el_ledger_tacha_las_claves_de_extra(self):
        ledger.registrar("firewall", "deny", extra={OPENAI: "valor", "ok": 1})
        with open(self.ledger_path, encoding="utf-8") as fh:
            linea = fh.read()
        self.assertNotIn(OPENAI, linea)
        self.assertEqual(json.loads(linea)["extra"], {"[secreto tachado: clave de OpenAI]": "valor", "ok": 1})

    def test_el_ledger_silencioso_no_lanza_nunca(self):
        """El cortafuegos registra y luego responde: si registrar() lanza, la respuesta no sale."""
        ciclo = {}
        ciclo["yo"] = ciclo
        hondo = cima = []
        for _ in range(5_000):
            hondo.append([])
            hondo = hondo[0]
        for nombre, extra in (("un ciclo", ciclo), ("5000 niveles", {"x": cima}), ("un objeto", {"x": object()})):
            with self.subTest(extra=nombre):
                try:
                    ledger.registrar("firewall", "deny", extra=extra)
                except Exception as e:  # noqa: BLE001
                    self.fail(f"registrar() lanzó {type(e).__name__} con silencioso=True")
        with self.assertRaises(TypeError):
            ledger.registrar("firewall", "deny", extra={"x": object()}, silencioso=False)
        with open(self.ledger_path, encoding="utf-8") as fh:
            eventos = [json.loads(x) for x in fh]
        self.assertIn("[ciclo]", json.dumps(eventos[0]["extra"]))       # el ciclo se guarda, cortado

    def test_el_reflector_no_escribe_secretos_en_la_memoria(self):
        handoff = os.path.join(self.harness, "memoria", "handoffs", "HANDOFF-fuga.md")
        with open(handoff, "w", encoding="utf-8") as fh:
            fh.write(f"# Pendiente: rotar {GITHUB}\n")
        inf = reflexionar.reflexionar(harness_dir=self.harness, ledger_path=self.ledger_path, aplicar=True)
        self.assertTrue(inf.propuestas)
        for p in inf.propuestas:
            self.assertNotIn(GITHUB, p.contenido)
        self.assertTrue(os.path.isfile(os.path.join(self.harness, "memoria", "EXPERIENCE.md")))
        for dirpath, _, filenames in os.walk(os.path.join(self.harness, "memoria")):
            for fn in filenames:
                if fn == "HANDOFF-fuga.md":
                    continue
                with open(os.path.join(dirpath, fn), encoding="utf-8") as fh:
                    self.assertNotIn(GITHUB, fh.read(), fn)

    def _salidas_de_reflexionar(self, inf):
        """Todo lo que sale de una vuelta: su JSON, su texto y lo que dejó escrito en la memoria."""
        textos = [json.dumps(inf.a_json(), ensure_ascii=False), reflexionar.formatear_reflexion(inf)]
        for dirpath, _, filenames in os.walk(os.path.join(self.harness, "memoria")):
            for fn in filenames:
                if not fn.startswith("HANDOFF-"):
                    with open(os.path.join(dirpath, fn), encoding="utf-8") as fh:
                        textos.append(fh.read())
        return "\n".join(textos)

    def test_reflexionar_tacha_antes_de_recortar(self):
        """P1-3 (revisión 4): la primera línea de un handoff se cortaba a 120 caracteres y el detalle del ledger a 80
        antes de tachar, y el target se convertía en el código de la señal sin tachar: un secreto a caballo del corte
        quedaba por debajo de lo que reconoce su patrón y salía a medias."""
        with open(os.path.join(self.harness, "memoria", "handoffs", "HANDOFF-corte.md"), "w", encoding="utf-8") as fh:
            fh.write("# " + "x" * 100 + " " + OPENAI + "\n")
        with open(self.ledger_path, "w", encoding="utf-8") as fh:     # escrito por otra versión, sin tachar
            fh.write(json.dumps({"v": 1, "id": "e1", "ts": "2026-12-12T00:00:00Z", "kind": "firewall", "agent": "agy",
                                 "action": "deny", "target": GITHUB, "detail": "y" * 60 + " " + GOOGLE}) + "\n")
        inf = reflexionar.reflexionar(harness_dir=self.harness, ledger_path=self.ledger_path, aplicar=True,
                                      experience_out=os.path.join(self.harness, "memoria", "EXPERIENCE.md"),
                                      registrar_ledger=False)
        self.assertLessEqual({"ledger", "handoff"}, {s.fuente for s in inf.senales})
        salida = self._salidas_de_reflexionar(inf)
        for trozo in (OPENAI[:16], GOOGLE[:12], GITHUB[4:16], GITHUB[4:16].lower()):
            self.assertNotIn(trozo, salida)
        self.assertIn("[secreto tachado: token de GitHub]", salida)
        self.assertNotIn("[secreto tach\n", salida + "\n")              # ninguna marca partida por el corte

    def test_reflexionar_json_no_saca_el_secreto_de_un_handoff(self):
        with open(os.path.join(self.harness, "memoria", "handoffs", "HANDOFF-fuga.md"), "w", encoding="utf-8") as fh:
            fh.write(f"# Pendiente: rotar {GITHUB}\n")
        agentes = [sys.executable, "-I", os.path.join(apoyo.KIT, "bin", "agentes"), "reflexionar",
                   "--harness", self.harness]
        for extra in (["--json"], []):
            with self.subTest(extra=extra):
                r = subprocess.run(agentes + extra, capture_output=True, text=True, timeout=120)
                self.assertIn(r.returncode, (0, 1), r.stderr)
                self.assertIn("handoff-fuga", r.stdout)
                self.assertNotIn(GITHUB, r.stdout + r.stderr)
                self.assertNotIn(GITHUB[4:16].lower(), r.stdout + r.stderr)

    def test_lo_que_se_escribe_y_se_muestra_sale_tachado(self):
        """render_experience_entry() y formatear_reflexion() no se fían de que les llegue todo tachado."""
        senal = reflexionar.Senal("handoff", "handoff-x", f"rotar {AWS}")
        prop = reflexionar.Propuesta(id="p1", tipo="nota_memoria", titulo="t", ruta_rel="memoria/leccion-x.md",
                                     modo_edicion="crear", contenido="c", razon=f"rotar {AWS}", evidencia="e",
                                     harness_fp="x")
        probe = reflexionar.ResultadoProbe("p1", True, f"mejora con {GOOGLE}", True, 0.5, 1.0, 0, 0.5,
                                           veredicto=reflexionar.MEJORA)
        entrada = reflexionar.render_experience_entry("x", "isolated", [senal], [prop], [probe], eval_suite="s.json")
        inf = reflexionar.InformeReflexion("h", "x", "isolated", [senal], [prop], [probe], ["p1"], [], entrada,
                                           leccion=reflexionar.extraer_leccion([prop], [probe], eval_suite="s.json"))
        for nombre, texto in (("entrada", entrada), ("texto", reflexionar.formatear_reflexion(inf)),
                              ("json", json.dumps(inf.a_json()))):
            with self.subTest(salida=nombre):
                self.assertNotIn(AWS, texto)
                self.assertNotIn(GOOGLE, texto)

    def test_una_propuesta_con_un_secreto_no_se_escribe_ni_se_promueve(self):
        prop = reflexionar.Propuesta(id="p1", tipo="nota_memoria", titulo="t", ruta_rel="memoria/nota.md",
                                     modo_edicion="crear", contenido=f"clave: {GOOGLE}\n", razon="r", evidencia="e",
                                     harness_fp="x")
        with self.assertRaises(reflexionar.SecretoEnPropuesta):
            reflexionar.aplicar_parche_en_dir(self.harness, prop)
        self.assertFalse(os.path.exists(os.path.join(self.harness, "memoria", "nota.md")))
        for modo in ("parallel", "sequential"):
            [probe] = reflexionar.probar_propuestas(self.harness, [prop], modo=modo)
            self.assertFalse(probe.promovible)
            self.assertIn("secreto", probe.razon)
            self.assertNotIn(GOOGLE, probe.razon)

    def test_experience_md_sale_tachado(self):
        ruta = os.path.join(self.tmp, "EXPERIENCE.md")
        reflexionar._escribir_experience(ruta, f"- algo con {AWS}\n")
        with open(ruta, encoding="utf-8") as fh:
            self.assertNotIn(AWS, fh.read())

    def test_validar_avisa_y_con_strict_falla(self):
        self.assertFalse([p for p in validar.validar_arbol(self.harness).problemas if p.codigo == "secreto_en_archivo"])
        nota = os.path.join(self.harness, "memoria", "nota-con-clave.md")
        with open(nota, "w", encoding="utf-8") as fh:
            fh.write(f"---\nname: x\n---\nmi clave {OPENAI}\n")
        res = validar.validar_arbol(self.harness)
        [p] = [p for p in res.problemas if p.codigo == "secreto_en_archivo"]
        self.assertEqual((p.nivel, p.ruta), ("aviso", nota))
        self.assertIn("clave de OpenAI (línea 4)", p.mensaje)
        self.assertNotIn(OPENAI, p.mensaje)
        agentes = [sys.executable, "-I", os.path.join(apoyo.KIT, "bin", "agentes"), "validar", self.harness]
        r = subprocess.run(agentes + ["--strict"], capture_output=True, text=True, timeout=60)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("secreto_en_archivo", r.stdout)
        self.assertNotIn(OPENAI, r.stdout + r.stderr)


    def test_validar_mira_la_configuracion_las_maquinas_y_los_agents_del_arbol(self):
        """P2-6 (revisión 4): un token en mcp.json o en el AGENTS.md de una subcarpeta pasaba --strict sin aviso."""
        donde = {"mcp.json": f'{{"servers": {{"x": {{"headers": {{"Authorization": "Bearer {"abc.DEF-ghi_" * 3}"}}}}}}}}',
                 "rules.json": f'{{"rules": [], "nota": "{OPENAI}"}}',
                 "proyectos.json": f'{{"x": "{GITHUB}"}}',
                 "projects.json": f'{{"x": "{GOOGLE}"}}',
                 "mcp.example.json": f'{{"token": "{AWS}"}}',
                 "maquinas/portatil.md": f"# Portátil\nclave {OPENAI}\n",
                 "proyecto/AGENTS.md": f"# Proyecto\n{GITHUB}\n",
                 "proyecto/curso/trabajo/CLAUDE.md": f"@AGENTS.md\n{GOOGLE}\n"}
        for rel, texto in donde.items():
            ruta = os.path.join(self.harness, rel)
            os.makedirs(os.path.dirname(ruta), exist_ok=True)
            with open(ruta, "w", encoding="utf-8") as fh:
                fh.write(texto)
        avisos = {os.path.relpath(p.ruta, self.harness) for p in validar.validar_arbol(self.harness).problemas
                  if p.codigo == "secreto_en_archivo"}
        self.assertEqual(avisos, set(donde))

    def test_el_tope_corta_los_dos_recorridos(self):
        """Con el tope alcanzado en la memoria, no se recorre ninguna carpeta más; los AGENTS.md del árbol van antes."""
        for i in range(10):
            with open(os.path.join(self.harness, "memoria", f"nota-{i}.md"), "w", encoding="utf-8") as fh:
                fh.write(f"---\nname: nota-{i}\n---\n")
        os.makedirs(os.path.join(self.harness, "proyecto"))
        with open(os.path.join(self.harness, "proyecto", "AGENTS.md"), "w", encoding="utf-8") as fh:
            fh.write(f"# Proyecto\n{GITHUB}\n")
        recorridas = []
        walk = os.walk

        def apuntar(base, *a, **k):
            recorridas.append(os.path.relpath(base, self.harness))
            return walk(base, *a, **k)

        with mock.patch.object(validar, "_TOPE_ARCHIVOS_SECRETOS", 8), mock.patch("os.walk", side_effect=apuntar):
            archivos = validar._archivos_del_harness(self.harness)
        self.assertLessEqual(len(archivos), 8)
        self.assertIn(os.path.join(self.harness, "proyecto", "AGENTS.md"), archivos)
        self.assertNotIn("sub_agents", recorridas)


if __name__ == "__main__":
    unittest.main()
