"""El guardián de las skills: SkillSpector (NVIDIA, Apache-2.0) las escanea antes de que lleguen a los agentes.

- «agentes skill escanear <origen>» baja el origen a la cuarentena (~/.cache/agentes/cuarentena, fuera de la Drive), lo
  escanea con SkillSpector sin LLM y dice lo que ha visto. No instala nada.
- «agentes skill instalar <origen>» hace lo mismo y, según el veredicto (lo lanza el usuario, nunca un agente):
  - segura: la copia, con los enlaces resueltos, en ~/.claude/skills/<nombre>, apunta de dónde vino y la reparte a
    Codex y agy, como «agentes sincronizar»;
  - con precaución: igual, y enseña el resumen;
  - no instalar, o escaneo incompleto: no la instala. Enseña el informe y decide el usuario: solo él puede forzarla
    («--forzar»), desde su terminal y escribiendo el nombre de la skill.
- «agentes skill revisar» escanea las skills que ya hay: las de Claude, las de sus plugins y las sueltas de Codex y
  agy.
- «agentes skill aceptar <nombre>» deja pasar una skill instalada que no pasó. Lo hace el usuario, como «--forzar».
- «agentes skill quitar <nombre>» quita una que instaló el guardián, de Claude, Codex y agy. También solo el usuario.
- «agentes sincronizar» escanea las skills nuevas o cambiadas (por su huella) antes de repartirlas a Codex y agy, como
  mucho MAX_POR_SINCRONIZAR cada vez:
  - las que no pasan se quedan fuera;
  - las nuevas que aún no se han escaneado, también;
  - las que ya se repartían siguen hasta que se escaneen.

Incompleto quiere decir que el escaneo falló o que dejó algún archivo sin mirar. Si solo hay partes que no pudo
resolver del todo, SkillSpector ya pasa «segura» a «precaución», y así se queda.

SkillSpector es opcional (modules/skillspector): sin él no hay guardián, las skills se reparten como antes y
«agentes doctor» lo avisa. Se llama siempre por su ruta fija (RUTA_ESCANER), nunca por el PATH, con un entorno sin
claves y con --no-llm. Con --llm usa el CLI de Claude (claude_cli), nunca el proveedor de NVIDIA que trae por
defecto. Consulta api.osv.dev con los nombres y las versiones de las dependencias que declara la skill, no con su
código. Es una barrera contra los despistes y lo más obvio, no un sandbox: lo que una skill haga en ejecución no lo ve.
"""
from __future__ import annotations

import concurrent.futures
import contextlib
import copy
import datetime
import hashlib
import json
import os
import re
import shlex
import shutil
import stat
import subprocess
import sys
import tempfile
from typing import Any, Callable, Dict, Iterable, Iterator, List, Optional, Tuple

try:
    import fcntl
except ImportError:  # pragma: no cover — Windows
    fcntl = None  # type: ignore[assignment]

from . import claude
from .runmark import atomic_write_text
from .util import bonita, leer_texto, listar

VERSION_SKILLSPECTOR = "2.13.8"          # la de modules/skillspector/VERSION (test_guardian lo comprueba)
RUTA_ESCANER = "~/.local/share/agentes/bin/skillspector"   # donde lo deja modules/skillspector/install.sh
MAX_POR_SINCRONIZAR = 8                  # unos 8 s cada una: «agentes sincronizar» no espera más de un minuto
TIEMPO_MAXIMO = 900                      # s por escaneo
MAX_ARCHIVOS = 20000
SALTAR = {".git", "__pycache__", ".DS_Store"}

PASAN = ("segura", "precaucion")
SALIDA = {"segura": 0, "precaucion": 1, "no-instalar": 3, "incompleto": 3}
TEXTO = {"segura": "segura", "precaucion": "con precaución", "no-instalar": "NO INSTALAR",
         "incompleto": "escaneo incompleto"}
SIMBOLO = {"segura": "✓", "precaucion": "⚠", "no-instalar": "✗", "incompleto": "✗"}
ESTADOS_BIEN = {"completed", "not_applicable", "disabled", "degraded", "skipped"}

# Lo único que el escáner recibe del entorno: ni claves de API, ni proveedores de LLM, ni lo de los agentes.
ENTORNO_PERMITIDO = ("PATH", "HOME", "USER", "LOGNAME", "LANG", "LANGUAGE", "TZ", "TMPDIR", "SSL_CERT_FILE",
                     "SSL_CERT_DIR", "REQUESTS_CA_BUNDLE", "HTTPS_PROXY", "HTTP_PROXY", "NO_PROXY", "https_proxy",
                     "http_proxy", "no_proxy")

NOMBRE_VALIDO = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,99}$")
GITHUB_ARBOL = re.compile(r"^https://github\.com/([^/\s]+)/([^/\s]+?)(?:\.git)?/(?:tree|blob)/([^/\s]+)(?:/(.*))?$")
GITHUB_REPO = re.compile(r"^https://github\.com/([^/\s]+)/([^/\s]+?)(?:\.git)?/?$")


class Error(Exception):
    """Un fallo que se le explica al usuario tal cual (salida 2)."""


# --- Dónde está cada cosa ----------------------------------------------------------------------------------------------
def dir_guardian() -> str:
    return os.environ.get("AGENTES_GUARDIAN_DIR") or os.path.expanduser("~/.local/share/agentes/guardian")


def dir_cuarentena() -> str:
    return os.environ.get("AGENTES_CUARENTENA") or os.path.expanduser("~/.cache/agentes/cuarentena")


def dir_skills_claude() -> str:
    return os.path.join(claude.dir_claude(), "skills")


def ruta_registro() -> str:
    return os.path.join(dir_guardian(), "registro.json")


def binario() -> Optional[str]:
    """El escáner, por su ruta fija. Sin variable que lo cambie: un agente no puede ponerle uno falso al guardián."""
    ruta = os.path.expanduser(RUTA_ESCANER)
    return ruta if os.path.isfile(ruta) and os.access(ruta, os.X_OK) else None


_VERSION: Dict[str, Optional[str]] = {}


def version_escaner() -> Optional[str]:
    b = binario()
    if not b:
        return None
    if b not in _VERSION:
        try:
            r = subprocess.run([b, "--version"], capture_output=True, text=True, timeout=60, env=_entorno(False),
                               stdin=subprocess.DEVNULL)
            m = re.search(r"(\d+\.\d+\.\d+)", r.stdout + r.stderr)
            _VERSION[b] = m.group(1) if m else None
        except (OSError, subprocess.SubprocessError):
            _VERSION[b] = None
    return _VERSION[b]


def activo() -> bool:
    """¿Hay guardián? Solo si está el escáner."""
    return binario() is not None


def rutas_protegidas() -> List[str]:
    """Las carpetas y archivos donde se instalan skills, plugins y MCP de los tres agentes, lo que los frena (las reglas
    y los hooks de Codex y agy, y la configuración de Claude, con sus «permissions.deny» y sus hooks) y lo del
    guardián. Un agente no escribe aquí: lo nuevo entra por «agentes skill instalar» o lo instala el usuario."""
    c = claude.dir_claude()
    codex = os.environ.get("CODEX_HOME") or os.path.expanduser("~/.codex")
    gemini = os.environ.get("AGENTES_GEMINI_DIR") or os.path.expanduser("~/.gemini")
    return [os.path.join(c, "skills"), os.path.join(c, "plugins"), claude.ruta_claude_json(),
            os.path.join(c, "settings.json"),
            os.path.join(codex, "skills"), os.path.join(codex, "plugins"), os.path.join(codex, "config.toml"),
            os.path.join(codex, "rules"), os.path.join(codex, "hooks.json"),
            os.path.expanduser("~/.agents/skills"),
            os.path.join(gemini, "skills"), os.path.join(gemini, "config", "plugins"),
            os.path.join(gemini, "config", "mcp_config.json"), os.path.join(gemini, "config", "skills.json"),
            os.path.join(gemini, "config", "hooks.json"),
            os.path.expanduser("~/.local/share/agentes/skills-agy"), dir_guardian(),
            os.path.dirname(os.path.expanduser(RUTA_ESCANER))]


def protegida(ruta: Optional[str]) -> Optional[str]:
    """La ruta protegida que toca «ruta» (real, como la da shell.expandir), o None. «arbol:<ruta>» es la ruta y todo
    lo de debajo: también cuenta si dentro hay una protegida (rm -rf ~/.claude)."""
    if not ruta:
        return None
    arbol = ruta.startswith("arbol:")
    limpia = ruta[len("arbol:"):] if arbol else ruta
    for p in rutas_protegidas():
        for forma in {p, os.path.realpath(p)}:
            if limpia == forma or limpia.startswith(forma.rstrip("/") + "/"):
                return forma
            if arbol and forma.startswith(limpia.rstrip("/") + "/"):
                return forma
    return None


# --- ¿Quién lo pide? --------------------------------------------------------------------------------------------------
def agente_en_la_cadena(proc: str = "/proc") -> Tuple[int, str]:
    """(0, nombre) si la llamada viene de un agente (Claude Code, Codex o agy); (1, "") si se comprobó la cadena de
    procesos entera sin ninguno; (2, "") si no se pudo comprobar. Como cuentas_agente de gws-cuentas."""
    for var, nombre in (("CLAUDECODE", "claude"), ("CODEX_THREAD_ID", "codex"), ("ANTIGRAVITY_AGENT", "agy")):
        if os.environ.get(var):
            return 0, nombre
    pid = os.getppid()
    if os.path.isdir(proc):
        for _ in range(64):
            if pid <= 1:
                return 1, ""
            try:
                with open(os.path.join(proc, str(pid), "comm"), encoding="utf-8", errors="replace") as fh:
                    nombre = fh.read().strip()
                with open(os.path.join(proc, str(pid), "status"), encoding="utf-8", errors="replace") as fh:
                    padre = next((int(x.split(":", 1)[1]) for x in fh if x.startswith("PPid:")), 0)
            except (OSError, ValueError):
                return 2, ""
            if nombre in ("claude", "codex", "agy"):
                return 0, nombre
            pid = padre
        return 2, ""
    for _ in range(64):                      # macOS: sin /proc, con ps
        if pid <= 1:
            return 1, ""
        try:
            r = subprocess.run(["ps", "-o", "ppid=,comm=", "-p", str(pid)], capture_output=True, text=True, timeout=5)
            padre, comm = r.stdout.strip().split(None, 1)
        except (OSError, subprocess.SubprocessError, ValueError):
            return 2, ""
        if os.path.basename(comm.strip()) in ("claude", "codex", "agy"):
            return 0, os.path.basename(comm.strip())
        pid = int(padre)
    return 2, ""


def terminal_humana() -> Optional[str]:
    """None si quien llama es una persona en su terminal; si no, el porqué. Para «--forzar» y «aceptar»."""
    estado, nombre = agente_en_la_cadena()
    if estado == 0:
        return f"lo pide un agente ({nombre})"
    if not (sys.stdin.isatty() and sys.stdout.isatty()):
        return "no hay una terminal delante"
    return None


def lo_pide_un_agente() -> Optional[str]:
    """None si no lo pide un agente; si no, el porqué. Para «instalar» y «quitar»: no hace falta una terminal (la CI
    instala), salvo si no se pudo mirar la cadena de procesos."""
    estado, nombre = agente_en_la_cadena()
    if estado == 0:
        return f"lo pide un agente ({nombre})"
    if estado == 2 and not (sys.stdin.isatty() and sys.stdout.isatty()):
        return "no pude ver quién lo pide y no hay una terminal delante"
    return None


def _confirmar(nombre: str, que: str) -> bool:
    try:
        escrito = input(f"Para {que}, escribe su nombre ({nombre}): ").strip()
    except EOFError:
        return False
    return escrito == nombre


# --- La huella de una skill -------------------------------------------------------------------------------------------
def _archivos(raiz: str) -> List[Tuple[str, str]]:
    """(relativa, ruta) de los archivos de una skill, con los enlaces seguidos como hace la copia. Sin .git ni
    __pycache__ (este cambia cada vez que corre un script de la skill)."""
    salida: List[Tuple[str, str]] = []
    vistas = set()

    def recorrer(carpeta: str, rel: str) -> None:
        real = os.path.realpath(carpeta)
        if real in vistas:
            return
        vistas.add(real)
        for e in sorted(listar(carpeta), key=lambda e: e.name):
            if e.name in SALTAR:
                continue
            r = f"{rel}/{e.name}" if rel else e.name
            try:
                if e.is_dir():
                    recorrer(e.path, r)
                elif e.is_file():
                    salida.append((r, e.path))
            except OSError:
                continue
            if len(salida) > MAX_ARCHIVOS:
                raise Error(f"{bonita(raiz)} tiene más de {MAX_ARCHIVOS} archivos: no es una skill")
    recorrer(raiz, "")
    return salida


def _firma(archivos: List[Tuple[str, str]]) -> str:
    h = hashlib.sha256()
    for rel, ruta in archivos:
        try:
            st = os.stat(ruta)
            h.update(f"{rel}\0{st.st_size}\0{st.st_mtime_ns}\n".encode("utf-8", "surrogateescape"))
        except OSError:
            h.update(f"{rel}\0?\n".encode("utf-8", "surrogateescape"))
    return h.hexdigest()


def _contenido(archivos: List[Tuple[str, str]]) -> str:
    h = hashlib.sha256()
    for rel, ruta in archivos:
        d = hashlib.sha256()
        try:
            with open(ruta, "rb") as fh:
                for bloque in iter(lambda: fh.read(1 << 20), b""):
                    d.update(bloque)
        except OSError:
            d.update(b"?")
        h.update(rel.encode("utf-8", "surrogateescape") + b"\0" + d.digest())
    return h.hexdigest()


def huella(carpeta: str, reg: Optional["Registro"] = None) -> str:
    """El sha256 del contenido de la skill. Si no ha cambiado ningún tamaño ni fecha, la del registro."""
    archivos = _archivos(carpeta)
    firma = _firma(archivos)
    real = os.path.realpath(carpeta)
    if reg is not None:
        f = reg.datos["firmas"].get(real)
        if f and f.get("firma") == firma:
            return f["huella"]
    h = _contenido(archivos)
    if reg is not None:
        reg.datos["firmas"][real] = {"firma": firma, "huella": h}
        reg.cambiado = True
    return h


# --- El registro ------------------------------------------------------------------------------------------------------
SECCIONES = ("escaneos", "firmas", "instaladas", "aceptadas")
_FALTA = object()


def _leer_registro(ruta: str) -> Dict[str, Any]:
    datos: Any = None
    texto = leer_texto(ruta)
    if texto:
        try:
            datos = json.loads(texto)
        except ValueError:
            datos = None
    if not isinstance(datos, dict):
        datos = {}
    for k in SECCIONES:
        if not isinstance(datos.get(k), dict):
            datos[k] = {}
    datos["version"] = 1
    return datos


@contextlib.contextmanager
def _cerrojo(ruta: str) -> Iterator[None]:
    """Un cerrojo entre procesos (flock) sobre «ruta» mientras dura el bloque. Se suelta al cerrar, también si el
    proceso muere."""
    fd = os.open(ruta, os.O_RDWR | os.O_CREAT, 0o600)
    try:
        if fcntl is not None:
            fcntl.flock(fd, fcntl.LOCK_EX)
        yield
    finally:
        os.close(fd)


class Registro:
    """~/.local/share/agentes/guardian/registro.json: los escaneos (por huella), las firmas, lo instalado y lo
    aceptado. Los informes de SkillSpector, al lado, en informes/.

    Varias órdenes pueden tenerlo abierto a la vez: un «agentes skill revisar» de una hora mientras el usuario acepta
    o instala una skill. Por eso guardar() no escribe lo que leyó al empezar: con el cerrojo (registro.lock), relee el
    archivo, le pone encima solo lo que cambió este proceso desde que lo leyó (o desde su último guardar()) y lo
    escribe. Lo que escribieron los demás entretanto se queda, y este proceso también lo ve desde ese momento."""

    def __init__(self) -> None:
        self.ruta = ruta_registro()
        self.cambiado = False
        self.datos: Dict[str, Any] = _leer_registro(self.ruta)
        self.base: Dict[str, Any] = copy.deepcopy(self.datos)     # lo leído: guardar() compara con esto

    def escaneo(self, h: str) -> Optional[Dict[str, Any]]:
        """El último escaneo de esa huella con la versión de SkillSpector de ahora, o None."""
        e = self.datos["escaneos"].get(h)
        v = version_escaner()
        if not e or (v and e.get("skillspector") != v):
            return None
        return e

    def veredicto(self, h: str) -> Optional[str]:
        """El veredicto que vale para esa huella: «aceptada» si el usuario la aceptó, o el del escaneo."""
        if h in self.datos["aceptadas"]:
            return "aceptada"
        e = self.escaneo(h)
        return e.get("veredicto") if e else None

    def guardar(self) -> None:
        if not self.cambiado or not self.ruta:        # sin ruta: la copia en memoria de un hilo de revisar()
            return
        os.makedirs(os.path.dirname(self.ruta), mode=0o700, exist_ok=True)
        with _cerrojo(os.path.join(os.path.dirname(self.ruta), "registro.lock")):
            datos = _leer_registro(self.ruta)
            for seccion in SECCIONES:
                mio, antes, ahora = self.datos[seccion], self.base[seccion], datos[seccion]
                for clave in set(mio) | set(antes):
                    valor = mio.get(clave, _FALTA)
                    if valor == antes.get(clave, _FALTA):
                        continue
                    if valor is _FALTA:
                        ahora.pop(clave, None)
                    else:
                        ahora[clave] = valor
            atomic_write_text(self.ruta, json.dumps(datos, indent=1, ensure_ascii=False, sort_keys=True) + "\n",
                              mode=0o600)
        for seccion in SECCIONES:                     # en su sitio: quien tenga una sección a mano la ve al día
            self.datos[seccion].clear()
            self.datos[seccion].update(datos[seccion])
        self.base = copy.deepcopy(self.datos)
        self.cambiado = False


# --- El escaneo -------------------------------------------------------------------------------------------------------
def _entorno(llm: bool) -> Dict[str, str]:
    env = {k: v for k, v in os.environ.items() if k in ENTORNO_PERMITIDO or k.startswith("LC_")}
    env.update({"SKILLSPECTOR_LOG_LEVEL": "ERROR", "NO_COLOR": "1", "PYTHONIOENCODING": "utf-8", "TERM": "dumb"})
    if llm:
        env["SKILLSPECTOR_PROVIDER"] = "claude_cli"
        if os.environ.get("CLAUDE_CONFIG_DIR"):
            env["CLAUDE_CONFIG_DIR"] = os.environ["CLAUDE_CONFIG_DIR"]
    return env


def clasificar(informe: Optional[Dict[str, Any]], error: str = "") -> Tuple[str, str]:
    """(veredicto, motivo) del informe JSON de SkillSpector."""
    if not isinstance(informe, dict):
        return "incompleto", error or "SkillSpector no dio informe"
    ac = informe.get("analysis_completeness") or {}
    if informe.get("execution_successful") is False or ac.get("execution_successful") is False:
        return "incompleto", "el escaneo no terminó bien"
    rec = str((informe.get("risk_assessment") or {}).get("recommendation") or "")
    if rec == "DO_NOT_INSTALL":
        return "no-instalar", ""
    sin_mirar = ac.get("entirely_uninspected_files") or 0
    if sin_mirar:
        return "incompleto", f"{sin_mirar} archivo(s) sin mirar"
    fallidos = sorted({str(a.get("analyzer_id")) for a in ac.get("analyzer_statuses") or []
                       if isinstance(a, dict) and a.get("status") not in ESTADOS_BIEN})
    if fallidos:
        return "incompleto", "fallaron " + ", ".join(fallidos)
    if rec == "CAUTION":
        return "precaucion", ("cobertura parcial" if ac.get("is_complete") is False else "")
    if rec == "SAFE":
        return "segura", ""
    return "incompleto", f"recomendación desconocida: {rec or '—'}"


def hallazgos(informe: Optional[Dict[str, Any]], maximo: int = 8) -> List[str]:
    """Los hallazgos, de más grave a menos, en una línea cada uno, sin el código de la skill."""
    orden = {"CRITICAL": 0, "HIGH": 1, "MEDIUM": 2, "LOW": 3, "INFO": 4}
    lista = [i for i in (informe or {}).get("issues") or [] if isinstance(i, dict)]
    lista.sort(key=lambda i: orden.get(str(i.get("severity")), 9))
    salida = []
    for i in lista[:maximo]:
        loc = i.get("location") or {}
        donde = f"{loc.get('file')}:{loc.get('start_line')}" if isinstance(loc, dict) and loc.get("file") else "—"
        salida.append(f"{i.get('severity', '?')} {i.get('id', '?')} {str(i.get('pattern') or '')[:70]} ({donde})")
    if len(lista) > maximo:
        salida.append(f"… y {len(lista) - maximo} más")
    return salida


def escanear_carpeta(carpeta: str, reg: Registro, llm: bool = False, nombre: str = "") -> Dict[str, Any]:
    """Escanea una skill (una carpeta con SKILL.md) y apunta el resultado. Devuelve la entrada del registro."""
    b = binario()
    if not b:
        raise Error(f"SkillSpector no está instalado ({RUTA_ESCANER}): bash modules/skillspector/install.sh")
    h = huella(carpeta, reg)
    os.makedirs(dir_cuarentena(), mode=0o700, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="escaneo-", dir=dir_cuarentena()) as tmp:
        salida = os.path.join(tmp, "informe.json")
        orden = [b, "scan", os.path.realpath(carpeta), "--format", "json", "--output", salida]
        if not llm:
            orden.append("--no-llm")
        error = ""
        try:
            r = subprocess.run(orden, capture_output=True, text=True, timeout=TIEMPO_MAXIMO, cwd=tmp,
                               env=_entorno(llm), stdin=subprocess.DEVNULL)
            if r.returncode not in (0, 1):
                error = f"SkillSpector salió con {r.returncode}: {(r.stderr or r.stdout).strip()[-300:]}"
        except subprocess.TimeoutExpired:
            error = f"SkillSpector tardó más de {TIEMPO_MAXIMO} s"
        except OSError as e:
            error = f"no pude lanzar SkillSpector: {e}"
        informe: Optional[Dict[str, Any]] = None
        texto = leer_texto(salida)
        if texto:
            try:
                informe = json.loads(texto)
            except ValueError:
                error = error or "el informe de SkillSpector no es JSON"
    veredicto, motivo = clasificar(informe, error)
    ra = (informe or {}).get("risk_assessment") or {}
    rel = os.path.join("informes", h[:16] + ".json")
    if informe is not None:
        ruta = os.path.join(dir_guardian(), rel)
        os.makedirs(os.path.dirname(ruta), mode=0o700, exist_ok=True)
        atomic_write_text(ruta, json.dumps(informe, indent=1, ensure_ascii=False) + "\n", mode=0o600)
    entrada = {"veredicto": veredicto, "motivo": motivo, "recomendacion": ra.get("recommendation") or "",
               "puntuacion": ra.get("score"), "nombre": nombre or os.path.basename(os.path.normpath(carpeta)),
               "fecha": datetime.datetime.now().isoformat(timespec="seconds"), "skillspector": version_escaner(),
               "llm": llm, "informe": rel if informe is not None else "", "hallazgos": hallazgos(informe)}
    reg.datos["escaneos"][h] = entrada
    reg.cambiado = True
    return dict(entrada, huella=h)


def describir(entrada: Dict[str, Any]) -> List[str]:
    """El resultado de un escaneo, para la terminal."""
    v = entrada["veredicto"]
    cifra = f" · riesgo {entrada['puntuacion']}/100" if entrada.get("puntuacion") is not None else ""
    motivo = f" · {entrada['motivo']}" if entrada.get("motivo") else ""
    lineas = [f"{SIMBOLO[v]} {entrada.get('nombre')}: {TEXTO[v]}{cifra}{motivo}"]
    lineas += [f"   {h}" for h in entrada.get("hallazgos") or []]
    if entrada.get("informe"):
        lineas.append(f"   informe: {bonita(os.path.join(dir_guardian(), entrada['informe']))}")
    return lineas


# --- El origen: a la cuarentena -----------------------------------------------------------------------------------------
def _git(args: List[str], cwd: str, timeout: int = 180) -> str:
    env = {k: v for k, v in os.environ.items() if k in ("PATH", "HOME", "LANG", "TMPDIR") or k.startswith("LC_")}
    env.update({"GIT_TERMINAL_PROMPT": "0", "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull,
                "GIT_LFS_SKIP_SMUDGE": "1", "GIT_ASKPASS": "", "SSH_ASKPASS": ""})
    seguro = ["-c", "core.hooksPath=" + os.devnull, "-c", "core.fsmonitor=false", "-c", "protocol.allow=never",
              "-c", "protocol.https.allow=always", "-c", "core.symlinks=true"]
    r = subprocess.run(["git", *seguro, *args], cwd=cwd, capture_output=True, text=True, timeout=timeout, env=env,
                       stdin=subprocess.DEVNULL)
    if r.returncode != 0:
        raise Error(f"git {args[0]} falló: {(r.stderr or r.stdout).strip()[-300:]}")
    return r.stdout.strip()


def leer_origen(origen: str, ref: Optional[str] = None, ruta: Optional[str] = None) -> Dict[str, Optional[str]]:
    """{tipo: local|git, url|carpeta, ref, ruta}. Git solo por https; las URL de GitHub con /tree/<ref>/<ruta>
    se parten solas."""
    o = origen.strip()
    if o.startswith("github.com/"):
        o = "https://" + o
    m = GITHUB_ARBOL.match(o)
    if m:
        return {"tipo": "git", "url": f"https://github.com/{m.group(1)}/{m.group(2)}.git",
                "ref": ref or m.group(3), "ruta": ruta or (m.group(4) or "").strip("/") or None}
    if o.startswith("https://"):
        m = GITHUB_REPO.match(o)
        url = f"https://github.com/{m.group(1)}/{m.group(2)}.git" if m else o
        return {"tipo": "git", "url": url, "ref": ref, "ruta": ruta}
    if re.match(r"^[a-z][a-z0-9+.-]*://", o) or o.startswith("git@"):
        raise Error(f"solo se baja por https: {o}")
    carpeta = os.path.abspath(os.path.expanduser(o))
    if os.path.isfile(carpeta) and os.path.basename(carpeta).lower() == "skill.md":
        carpeta = os.path.dirname(carpeta)
    if not os.path.isdir(carpeta):
        raise Error(f"no existe: {o}")
    if ref:
        raise Error("--ref solo vale con un repositorio git (https://…)")
    return {"tipo": "local", "url": carpeta, "ref": None, "ruta": ruta}


def _raiz_local(carpeta: str) -> str:
    """Hasta dónde pueden llevar los enlaces de una carpeta local: su repositorio git, si está en uno."""
    try:
        r = subprocess.run(["git", "-C", carpeta, "rev-parse", "--show-toplevel"], capture_output=True, text=True,
                           timeout=30, stdin=subprocess.DEVNULL)
        if r.returncode == 0 and r.stdout.strip():
            return os.path.realpath(r.stdout.strip())
    except (OSError, subprocess.SubprocessError):
        pass
    return os.path.realpath(carpeta)


def enlace_que_sale(carpeta: str, raiz: str) -> Optional[str]:
    """El primer enlace de «carpeta» que lleva fuera de «raiz» o no lleva a ninguna parte, o None. Una skill que
    enlaza a ~/.ssh se llevaría las claves al copiarse."""
    raiz = os.path.realpath(raiz)
    for actual, dirs, archivos in os.walk(carpeta):
        dirs[:] = [d for d in dirs if d != ".git"]
        for n in dirs + archivos:
            p = os.path.join(actual, n)
            if os.path.islink(p):
                destino = os.path.realpath(p)
                if not (destino == raiz or destino.startswith(raiz + "/")) or not os.path.exists(p):
                    return f"{os.path.relpath(p, carpeta)} → {os.readlink(p)}"
    return None


def traer(origen: Dict[str, Optional[str]], trabajo: str) -> Tuple[str, Optional[str]]:
    """Deja el origen en la cuarentena («trabajo»/origen). Devuelve (carpeta, commit)."""
    destino = os.path.join(trabajo, "origen")
    if origen["tipo"] == "git":
        os.makedirs(destino)
        _git(["init", "-q"], destino)
        _git(["fetch", "-q", "--depth", "1", "--no-tags", str(origen["url"]), origen["ref"] or "HEAD"], destino)
        _git(["checkout", "-q", "FETCH_HEAD"], destino)
        commit = _git(["rev-parse", "FETCH_HEAD"], destino)
        shutil.rmtree(os.path.join(destino, ".git"), ignore_errors=True)
        malo = enlace_que_sale(destino, destino)
        if malo:
            raise Error(f"un enlace sale del repositorio: {malo}")
        return destino, commit
    # Lo de su repositorio, o de la carpeta si no está en uno. La copia mira cada cosa que sigue, también lo que cuelga
    # de una carpeta enlazada, que os.walk no recorre (C28).
    carpeta = str(origen["url"])
    copiar(carpeta, destino, raiz=_raiz_local(carpeta))
    return destino, None


def copiar(origen: str, destino: str, raiz: Optional[str] = None) -> None:
    """Copia con los enlaces resueltos (lo que se escanea es lo que se instala), sin .git ni __pycache__. También la
    usa codex.py para las skills que Codex recibe copiadas.

    Cada cosa se mira al copiarla, también lo que cuelga de una carpeta enlazada (C28): con «raiz», todo lo que se
    copia tiene que estar dentro de ella, y un enlace que sale, aunque cuelgue de otro que no sale, para la copia.
    Tampoco se sigue un enlace roto, un ciclo ni un archivo que no sea normal (una FIFO colgaría la copia), ni se pasa
    de MAX_ARCHIVOS. Se recorre con una pila, no con recursión: un árbol muy hondo no la rompe."""
    base = os.path.realpath(raiz) if raiz else None
    carpetas: List[Tuple[str, str]] = []
    vistos = 0
    pendientes: List[Tuple[str, str, Tuple[str, ...]]] = [(origen, destino, ())]
    while pendientes:
        src, dst, arriba = pendientes.pop()
        rel = os.path.relpath(src, origen)
        real = os.path.realpath(src)
        if base is not None and real != base and not real.startswith(base.rstrip("/") + "/"):
            raise Error(f"un enlace sale de {bonita(base)}: {rel} → {real}")
        try:
            st = os.stat(src)
        except OSError:
            raise Error(f"un enlace no lleva a ninguna parte: {rel}") from None
        vistos += 1
        if vistos > MAX_ARCHIVOS:
            raise Error(f"{bonita(origen)} tiene más de {MAX_ARCHIVOS} archivos y carpetas: no es una skill")
        if stat.S_ISDIR(st.st_mode):
            if real in arriba:
                raise Error(f"un enlace forma un ciclo: {rel} → {real}")
            if arriba:
                os.mkdir(dst)
            else:
                os.makedirs(dst)
            carpetas.append((real, dst))
            for nombre in sorted(os.listdir(src), reverse=True):
                if nombre not in SALTAR:
                    pendientes.append((os.path.join(src, nombre), os.path.join(dst, nombre), arriba + (real,)))
        elif stat.S_ISREG(st.st_mode):
            shutil.copy2(real, dst)
        else:
            raise Error(f"no es un archivo normal ni una carpeta: {rel}")
    for real, dst in reversed(carpetas):          # al final, como copytree: una carpeta de solo lectura no estorba
        shutil.copystat(real, dst)



def candidatas(raiz: str) -> List[str]:
    """Las carpetas con SKILL.md: la raíz si lo tiene; si no, las de dentro (hasta 4 niveles)."""
    if os.path.isfile(os.path.join(raiz, "SKILL.md")):
        return [raiz]
    salida = []
    for actual, dirs, archivos in os.walk(raiz):
        dirs[:] = sorted(d for d in dirs if d not in SALTAR and d != "node_modules")
        if os.path.relpath(actual, raiz).count(os.sep) >= 4:
            dirs[:] = []
        if "SKILL.md" in archivos and actual != raiz:
            salida.append(actual)
            dirs[:] = []
    return salida


def nombre_de(carpeta: str) -> str:
    """El «name:» de la cabecera del SKILL.md o, si no lo trae, el nombre de la carpeta."""
    texto = leer_texto(os.path.join(carpeta, "SKILL.md"), 20000) or ""
    if texto.startswith("---"):
        cabecera = texto[3:].split("\n---", 1)[0]
        m = re.search(r"^name\s*:\s*[\"']?([^\"'\n]+?)[\"']?\s*$", cabecera, re.M)
        if m:
            return m.group(1).strip()
    return os.path.basename(os.path.normpath(carpeta))


def elegir(raiz: str, ruta: Optional[str], skill: Optional[str]) -> str:
    if ruta:
        carpeta = os.path.realpath(os.path.join(raiz, ruta))
        if not (carpeta == os.path.realpath(raiz) or carpeta.startswith(os.path.realpath(raiz) + "/")):
            raise Error(f"--ruta sale del origen: {ruta}")
        if not os.path.isfile(os.path.join(carpeta, "SKILL.md")):
            raise Error(f"no hay SKILL.md en {ruta}")
        return carpeta
    lista = candidatas(raiz)
    if skill:
        lista = [c for c in lista if skill in (os.path.basename(c), nombre_de(c))]
    if len(lista) == 1:
        return lista[0]
    if not lista:
        raise Error("no encuentro ninguna skill (una carpeta con SKILL.md)" + (f" que se llame {skill}" if skill else ""))
    nombres = ", ".join(sorted({nombre_de(c) for c in lista})[:20])
    raise Error(f"hay {len(lista)} skills; elige una con --skill <nombre>: {nombres}")


def _preparar(origen_txt: str, ref: Optional[str], ruta: Optional[str], skill: Optional[str],
              trabajo: str) -> Tuple[Dict[str, Optional[str]], str, str, Optional[str]]:
    origen = leer_origen(origen_txt, ref, ruta)
    raiz, commit = traer(origen, trabajo)
    elegida = elegir(raiz, origen.get("ruta"), skill)
    # La skill sola, con los enlaces resueltos: lo que se escanea es lo que se instala, también desde git, donde el
    # clon guarda los enlaces a otras carpetas del repositorio (cloudflare/security-audit-skill, con cp -rL). Si está
    # en la raíz, la carpeta se llama como el origen (el repo o la carpeta), no como la de la cuarentena: sin «name:»,
    # ese es su nombre.
    base = os.path.basename(os.path.normpath(elegida))
    if os.path.realpath(elegida) == os.path.realpath(raiz):
        base = os.path.basename(os.path.normpath(str(origen["url"])))
        base = base[:-4] if base.endswith(".git") else base
    carpeta = os.path.join(trabajo, "skill", base)
    copiar(elegida, carpeta, raiz=raiz)
    nombre = nombre_de(carpeta)
    if not NOMBRE_VALIDO.match(nombre):
        raise Error(f"nombre de skill no válido: {nombre!r} (letras, números, «.», «_» y «-»)")
    return origen, carpeta, nombre, commit


def _cuarentena() -> str:
    os.makedirs(dir_cuarentena(), mode=0o700, exist_ok=True)
    return tempfile.mkdtemp(prefix=datetime.datetime.now().strftime("%Y%m%d-%H%M%S-"), dir=dir_cuarentena())


# --- Las órdenes --------------------------------------------------------------------------------------------------------
def escanear(origen_txt: str, ref: Optional[str] = None, ruta: Optional[str] = None, skill: Optional[str] = None,
             llm: bool = False, como_json: bool = False, salida: Callable[[str], None] = print) -> int:
    trabajo = _cuarentena()
    try:
        _, carpeta, nombre, commit = _preparar(origen_txt, ref, ruta, skill, trabajo)
        reg = Registro()
        entrada = escanear_carpeta(carpeta, reg, llm=llm, nombre=nombre)
        reg.guardar()
    finally:
        shutil.rmtree(trabajo, ignore_errors=True)
    if como_json:
        salida(json.dumps(dict(entrada, commit=commit), ensure_ascii=False, indent=1))
    else:
        for linea in describir(entrada):
            salida(linea)
        if commit:
            salida(f"   commit: {commit}")
    return SALIDA[entrada["veredicto"]]


def instalar(origen_txt: str, ref: Optional[str] = None, ruta: Optional[str] = None, skill: Optional[str] = None,
             llm: bool = False, forzar: bool = False, salida: Callable[[str], None] = print,
             repartir: Optional[Callable[[], List[str]]] = None) -> int:
    orden = " ".join(["agentes skill instalar", shlex.quote(origen_txt)]
                     + [f"{o} {shlex.quote(v)}" for o, v in (("--ruta", ruta), ("--ref", ref), ("--skill", skill)) if v])
    if forzar:
        porque = terminal_humana()
        if porque:
            raise Error(f"--forzar solo lo usa el usuario, en su terminal ({porque})")
    porque = lo_pide_un_agente()
    if porque:
        raise Error(f"instalar una skill solo lo hace el usuario, en su terminal: {porque}. Que lo lance él: {orden}")
    reg = Registro()
    trabajo = _cuarentena()
    try:
        origen, carpeta, nombre, commit = _preparar(origen_txt, ref, ruta, skill, trabajo)
        destino = os.path.join(dir_skills_claude(), nombre)
        if os.path.lexists(destino) and nombre not in reg.datos["instaladas"]:
            raise Error(f"ya hay una skill «{nombre}» en {bonita(dir_skills_claude())} que no instaló el guardián: "
                        "no la piso (muévela o borra la tuya antes, si es eso lo que quieres)")
        entrada = escanear_carpeta(carpeta, reg, llm=llm, nombre=nombre)
        reg.guardar()
        for linea in describir(entrada):
            salida(linea)
        veredicto = entrada["veredicto"]
        # La misma huella que ya aceptaste (con --forzar o con «aceptar»): pasa sin preguntar otra vez.
        ya_aceptada = veredicto not in PASAN and entrada["huella"] in reg.datos["aceptadas"]
        if ya_aceptada:
            salida("= esta misma versión ya la aceptaste: la instalo")
        elif veredicto not in PASAN:
            if not forzar:
                salida(f"✗ no la instalo. Si después de leer el informe la quieres igualmente, en tu terminal (no un "
                       f"agente): {orden} --forzar")
                return SALIDA[veredicto]
            if not _confirmar(nombre, "instalarla igualmente"):
                salida("✗ no coincide: no la instalo")
                return SALIDA[veredicto]
        os.makedirs(dir_skills_claude(), exist_ok=True)
        nueva = os.path.join(dir_skills_claude(), f".{nombre}.guardian-nueva")
        vieja = os.path.join(dir_skills_claude(), f".{nombre}.guardian-vieja")
        for p in (nueva, vieja):
            shutil.rmtree(p, ignore_errors=True)
        copiar(carpeta, nueva, raiz=carpeta)
        if os.path.lexists(destino):
            os.rename(destino, vieja)
        os.rename(nueva, destino)
        shutil.rmtree(vieja, ignore_errors=True)
    finally:
        shutil.rmtree(trabajo, ignore_errors=True)
    h = huella(destino, reg)
    reg.datos["instaladas"][nombre] = {
        "origen": origen["url"], "ref": origen.get("ref"), "ruta": origen.get("ruta"), "commit": commit,
        "huella": h, "veredicto": veredicto, "forzada": veredicto not in PASAN,
        "fecha": datetime.datetime.now().isoformat(timespec="seconds")}
    if veredicto not in PASAN:
        reg.datos["aceptadas"][h] = {"nombre": nombre, "fecha": reg.datos["instaladas"][nombre]["fecha"],
                                     "veredicto": veredicto}
    reg.cambiado = True
    reg.guardar()
    salida(f"✓ instalada en {bonita(destino)}" + (" (forzada por el usuario)" if veredicto not in PASAN else ""))
    for linea in (repartir() if repartir else []):
        salida(linea)
    return 0 if veredicto not in PASAN else SALIDA[veredicto]     # instalada porque tú lo decidiste: 0


def quitar(nombre: str, salida: Callable[[str], None] = print,
           repartir: Optional[Callable[[], List[str]]] = None) -> int:
    """Quita de Claude una skill que instaló el guardián (las demás no son suyas) y la reparte, para que Codex y agy la
    dejen también. Solo el usuario."""
    porque = lo_pide_un_agente()
    if porque:
        raise Error(f"quitar una skill solo lo hace el usuario, en su terminal: {porque}. Que lo lance él: "
                    f"agentes skill quitar {shlex.quote(nombre)}")
    reg = Registro()
    if nombre not in reg.datos["instaladas"]:
        raise Error(f"«{nombre}» no la instaló el guardián: no la quito")
    destino = os.path.join(dir_skills_claude(), nombre)
    if os.path.islink(destino):
        os.remove(destino)
    elif os.path.lexists(destino):
        vieja = os.path.join(dir_skills_claude(), f".{nombre}.guardian-vieja")
        shutil.rmtree(vieja, ignore_errors=True)
        os.rename(destino, vieja)
        shutil.rmtree(vieja, ignore_errors=True)
    del reg.datos["instaladas"][nombre]
    reg.cambiado = True
    reg.guardar()
    salida(f"✓ {nombre}: quitada de {bonita(dir_skills_claude())}")
    for linea in (repartir() if repartir else []):
        salida(linea)
    return 0


def aceptar(nombre: str, salida: Callable[[str], None] = print) -> int:
    """El usuario se queda una skill instalada que no pasó: su huella de ahora pasa el guardián."""
    porque = terminal_humana()
    if porque:
        raise Error(f"aceptar una skill solo lo hace el usuario, en su terminal ({porque})")
    carpeta = next((c for _, n, c in instaladas_en_el_sistema() if n == nombre), None)
    if not carpeta:
        raise Error(f"no encuentro la skill «{nombre}»")
    reg = Registro()
    h = huella(carpeta, reg)
    v = reg.veredicto(h)
    if v in PASAN or v == "aceptada":
        salida(f"= {nombre} ya pasa ({TEXTO.get(v, v)})")
        return 0
    if not _confirmar(nombre, "dejarla pasar"):
        salida("✗ no coincide: no la acepto")
        return 3
    reg.datos["aceptadas"][h] = {"nombre": nombre, "fecha": datetime.datetime.now().isoformat(timespec="seconds"),
                                 "veredicto": v or "sin escanear"}
    reg.cambiado = True
    reg.guardar()
    salida(f"✓ {nombre}: aceptada. Si cambia, se vuelve a escanear")
    return 0


# --- Lo que ya hay ------------------------------------------------------------------------------------------------------
def _plugins() -> List[Tuple[str, str]]:
    """(plugin, carpeta de sus skills) de todos los plugins instalados de Claude, de cualquier ámbito."""
    salida = []
    datos: Any = None
    texto = leer_texto(os.path.join(claude.dir_claude(), "plugins", "installed_plugins.json"))
    if texto:
        try:
            datos = json.loads(texto)
        except ValueError:
            datos = None
    for ident, entradas in sorted(((datos or {}).get("plugins") or {}).items()):
        for e in entradas if isinstance(entradas, list) else [entradas]:
            d = os.path.join((e or {}).get("installPath", ""), "skills")
            if os.path.isdir(d) and (ident, d) not in salida:
                salida.append((ident, d))
    return salida


def instaladas_en_el_sistema() -> List[Tuple[str, str, str]]:
    """(de dónde, nombre, carpeta) de las skills que pueden cargar los agentes: las de usuario de Claude, las de sus
    plugins y las que hay de verdad (no enlaces del kit) en las carpetas de Codex y agy."""
    codex = os.environ.get("CODEX_HOME") or os.path.expanduser("~/.codex")
    gemini = os.environ.get("AGENTES_GEMINI_DIR") or os.path.expanduser("~/.gemini")
    fuentes: List[Tuple[str, str]] = [("claude", dir_skills_claude())] + _plugins()
    for etiqueta, d in (("codex", os.path.join(codex, "skills")), ("agents", os.path.expanduser("~/.agents/skills")),
                        ("agy", os.path.join(gemini, "skills"))):
        fuentes.append((etiqueta, d))
    salida: List[Tuple[str, str, str]] = []
    vistas = set()
    for etiqueta, raiz in fuentes:
        for e in sorted(listar(raiz), key=lambda e: e.name):
            if e.name.startswith(".") or e.name == "synced":
                continue
            if etiqueta in ("codex", "agents", "agy") and os.path.islink(e.path):
                continue                     # los enlaces del kit llevan a una de Claude, que ya está
            if not os.path.isfile(os.path.join(e.path, "SKILL.md")):
                continue
            real = os.path.realpath(e.path)
            if real in vistas:
                continue
            vistas.add(real)
            salida.append((etiqueta, e.name, e.path))
    return salida


def revisar(nombres: Optional[List[str]] = None, informe_md: Optional[str] = None, paralelo: int = 2,
            de_nuevo: bool = False, salida: Callable[[str], None] = print) -> int:
    """Escanea las skills que ya hay (o las nombradas) y, si se pide, deja un informe en Markdown."""
    if not activo():
        raise Error(f"SkillSpector no está instalado ({RUTA_ESCANER}): bash modules/skillspector/install.sh")
    todas = instaladas_en_el_sistema()
    if nombres:
        todas = [t for t in todas if t[1] in nombres]
        faltan = sorted(set(nombres) - {t[1] for t in todas})
        if faltan:
            raise Error("no encuentro: " + ", ".join(faltan))
    reg = Registro()
    pendientes: List[Tuple[str, str, str, str]] = []
    resultados: Dict[str, Dict[str, Any]] = {}
    for etiqueta, nombre, carpeta in todas:
        try:
            h = huella(carpeta, reg)
        except Error as e:
            resultados[carpeta] = {"veredicto": "incompleto", "motivo": str(e), "nombre": nombre}
            continue
        e = None if de_nuevo else reg.escaneo(h)
        if e:
            resultados[carpeta] = dict(e, huella=h, nombre=nombre)
        else:
            pendientes.append((etiqueta, nombre, carpeta, h))
    reg.guardar()
    salida(f"→ {len(todas)} skills: {len(todas) - len(pendientes)} ya escaneadas, {len(pendientes)} por escanear "
           f"(~{len(pendientes) * 8 // max(1, paralelo) // 60 + 1} min)")

    def uno(t: Tuple[str, str, str, str]) -> Tuple[str, Dict[str, Any]]:
        etiqueta, nombre, carpeta, _ = t
        local = Registro.__new__(Registro)       # cada hilo apunta en su copia; se juntan al final
        local.datos = {"escaneos": {}, "firmas": {}, "instaladas": {}, "aceptadas": {}}
        local.cambiado = False
        local.ruta = ""
        try:
            return carpeta, dict(escanear_carpeta(carpeta, local, nombre=nombre), _firmas=local.datos["firmas"])
        except Exception as e:                 # noqa: BLE001 — una skill rara no para la revisión
            return carpeta, {"veredicto": "incompleto", "motivo": f"{type(e).__name__}: {e}", "nombre": nombre}

    hechas = 0
    with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, paralelo)) as pool:
        for carpeta, r in pool.map(uno, pendientes):
            hechas += 1
            firmas = r.pop("_firmas", {})
            reg.datos["firmas"].update(firmas)
            if r.get("huella"):
                reg.datos["escaneos"][r["huella"]] = {k: v for k, v in r.items() if k != "huella"}
            reg.cambiado = True
            resultados[carpeta] = r
            salida(f"   [{hechas}/{len(pendientes)}] {describir(r)[0]}" if r.get("veredicto") in SIMBOLO else
                   f"   [{hechas}/{len(pendientes)}] {r.get('nombre')}: ?")
            if hechas % 10 == 0:
                reg.guardar()
    reg.guardar()
    cuenta: Dict[str, int] = {}
    for r in resultados.values():
        cuenta[r["veredicto"]] = cuenta.get(r["veredicto"], 0) + 1
    salida("→ " + " · ".join(f"{TEXTO[v]}: {cuenta[v]}" for v in ("segura", "precaucion", "no-instalar", "incompleto")
                             if v in cuenta))
    for etiqueta, nombre, carpeta in todas:
        r = resultados.get(carpeta) or {}
        h = r.get("huella")
        if r.get("veredicto") not in PASAN and not (h and h in reg.datos["aceptadas"]):
            for linea in describir(r) if r.get("veredicto") in SIMBOLO else []:
                salida(f"   {linea}")
    if informe_md:
        atomic_write_text(informe_md, informe_markdown(todas, resultados, reg))
        salida(f"→ informe: {bonita(informe_md)}")
    malas = [r for r in resultados.values() if r.get("veredicto") not in PASAN
             and r.get("huella") not in reg.datos["aceptadas"]]
    return 3 if malas else (1 if cuenta.get("precaucion") else 0)


def informe_markdown(todas: List[Tuple[str, str, str]], resultados: Dict[str, Dict[str, Any]], reg: Registro) -> str:
    hoy = datetime.date.today().isoformat()
    filas = []
    orden = {"no-instalar": 0, "incompleto": 1, "precaucion": 2, "segura": 3}
    for etiqueta, nombre, carpeta in sorted(todas, key=lambda t: (orden.get((resultados.get(t[2]) or {})
                                                                            .get("veredicto", ""), 9), t[1])):
        r = resultados.get(carpeta) or {}
        v = r.get("veredicto", "?")
        aceptada = " (aceptada)" if r.get("huella") in reg.datos["aceptadas"] else ""
        top = "; ".join((r.get("hallazgos") or [])[:3]).replace("|", "/")
        filas.append(f"| {nombre} | {etiqueta} | {TEXTO.get(v, v)}{aceptada} | {r.get('puntuacion', '—')} | "
                     f"{(r.get('motivo') or '').replace('|', '/')} | {top} |")
    return (f"# Escaneo de las skills instaladas ({hoy})\n\n"
            f"SkillSpector {version_escaner()} sin LLM, por `agentes skill revisar`. Los informes completos están en "
            f"`{bonita(os.path.join(dir_guardian(), 'informes'))}` (en la máquina, no aquí).\n\n"
            "| Skill | De dónde | Veredicto | Riesgo | Motivo | Hallazgos principales |\n|---|---|---|---|---|---|\n"
            + "\n".join(filas) + "\n")


# --- El paso de «agentes sincronizar» ---------------------------------------------------------------------------------
_CACHE: Dict[str, Any] = {}


def _registro_cacheado() -> Registro:
    """El registro, leído una vez por proceso (sincronizar y doctor lo consultan para cada skill)."""
    ruta = ruta_registro()
    try:
        mtime = os.stat(ruta).st_mtime_ns
    except OSError:
        mtime = None
    if _CACHE.get("clave") != (ruta, mtime) or "reg" not in _CACHE:
        _CACHE.update(clave=(ruta, mtime), reg=Registro())
    return _CACHE["reg"]


def permitida(carpeta: str, ya_estaba: bool) -> bool:
    """¿Se reparte esta skill a Codex y agy? Sin guardián, sí. Con él: si pasó el escaneo o el usuario la aceptó; sin
    escanear, solo si ya se repartía antes (las nuevas esperan al escaneo)."""
    if not activo():
        return True
    reg = _registro_cacheado()
    try:
        v = reg.veredicto(huella(carpeta, reg))
    except Error:
        return False
    if v is None:
        return ya_estaba
    return v in PASAN or v == "aceptada"


def antes_de_repartir(carpetas: Iterable[Tuple[str, str]], ensayo: bool = False,
                      salida: Callable[[str], None] = print, maximo: int = MAX_POR_SINCRONIZAR) -> int:
    """Escanea las skills por repartir que no tienen veredicto, hasta «maximo». Devuelve cuántas quedan sin escanear."""
    if not activo():
        return 0
    reg = Registro()
    sin: List[Tuple[str, str]] = []
    for nombre, carpeta in carpetas:
        try:
            if reg.veredicto(huella(carpeta, reg)) is None:
                sin.append((nombre, carpeta))
        except Error:
            continue
    reg.guardar()
    if ensayo:
        if sin:
            salida(f"~ guardián: escanearía {min(len(sin), maximo)} skills nuevas o cambiadas de {len(sin)}")
        return len(sin)
    for nombre, carpeta in sin[:maximo]:
        try:
            entrada = escanear_carpeta(carpeta, reg, nombre=nombre)
        except Error as e:
            salida(f"✗ guardián: {nombre}: {e}")
            continue
        reg.guardar()
        v = entrada["veredicto"]
        resto = describir(entrada)[0][len(SIMBOLO[v]) + 1:]
        if v not in PASAN:
            resto += f" → no se reparte a Codex ni a agy (agentes skill revisar {nombre})"
        salida(f"{SIMBOLO[v]} guardián: {resto}")
    _CACHE.clear()
    quedan = len(sin) - min(len(sin), maximo)
    if quedan:
        salida(f"⚠ guardián: {quedan} skills sin escanear todavía (las nuevas no se reparten): agentes skill revisar")
    return quedan


# --- Las reglas de Claude ----------------------------------------------------------------------------------------------
def _combinaciones(patron: List[Any]) -> List[List[str]]:
    salida: List[List[str]] = [[]]
    for p in patron:
        opciones = p if isinstance(p, list) else [p]
        salida = [s + [str(o)] for s in salida for o in opciones]
    return salida


def _para_claude(ruta: str) -> str:
    casa = os.path.expanduser("~")
    if ruta == casa or ruta.startswith(casa.rstrip("/") + "/"):
        return "~/" + os.path.relpath(ruta, casa)
    return "/" + ruta                         # «//ruta»: absoluta, en la sintaxis de los permisos de Claude Code


def reglas_claude() -> List[str]:
    """Las «permissions.deny» de Claude Code que hacen lo mismo que las reglas de instalación del cortafuegos: las
    órdenes que instalan (Bash) y escribir en las carpetas protegidas (Edit, que vale para Write, Edit y compañía)."""
    from .reglas import REGLAS_INSTALACION
    salida: List[str] = []
    for patron, *_ in REGLAS_INSTALACION:
        for combo in _combinaciones(patron):
            r = f"Bash({' '.join(combo)}:*)"
            if r not in salida:
                salida.append(r)
    for ruta in rutas_protegidas():
        r = f"Edit({_para_claude(ruta)})" if os.path.splitext(ruta)[1] in (".json", ".toml") \
            else f"Edit({_para_claude(ruta)}/**)"
        if r not in salida:
            salida.append(r)
    return salida
