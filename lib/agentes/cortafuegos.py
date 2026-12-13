"""«agentes cortafuegos agy»: el hook PreToolUse de agy, con las reglas de Codex (reglas.REGLAS) más ~/secrets.

agy lo lanza antes de cada herramienta y le pasa la llamada en JSON por stdin (toolCall.name y toolCall.args).
Comprobado en agy 1.4.3 el 2026-10-20:
- «{"decision":"deny","reason":…}» bloquea, también con --dangerously-skip-permissions;
- para no opinar no se escribe nada, y la herramienta sigue su flujo normal. Ojo: «{}» también bloquea;
- «forbidden» de Codex es aquí «deny», y «prompt», «force_ask», que pregunta siempre, sin la caché de
  «Always allow». Pero si agy va con --dangerously-skip-permissions, «force_ask» no para nada (un git push se
  ejecutó), así que entonces «prompt» también bloquea, como en Codex sin aprobaciones.
A veces agy manda los argumentos como texto JSON («"\\"kill\\""»): antes de mirarlos se les quitan esas comillas.

Como las reglas de Codex, es una red y no un muro. La línea la parte shell.py, un lexer y un parser propios (comillas,
comentarios, heredocs, $(…), `…`, <(…)), y se entra en «bash -c», «eval», «trap», «env -S», xargs, find -exec y las
sustituciones; git se mira sin sus opciones globales («git -C . push» es «git push»). Lo que va dentro de una variable
no se ve. Fuera de un encargo, si algo falla aquí, no se opina (agy sigue) y queda en el registro: un error del
cortafuegos no puede dejar a agy sin herramientas.

**Los encargos de Claude** (plugin agy, 2026-12-04; endurecido el 2026-12-05 con las revisiones de agy de la fase 4).
Cuando Claude le pasa una fase a agy, lo arranca con «agy acp --log-file=<carpeta del trabajo>/agy.log» y deja al lado
un «alcance.json»: {"trabajo": "<id>", "raices": ["/ruta/absoluta", …], "aprobar": "ordenes|todo|solo-lectura",
"tmp": true}. Si uno de los agy de los que cuelga el hook lleva ese --log-file y existe ese archivo, es un encargo.
Manda el de más arriba: un agy lanzado dentro de un encargo no se libra de él con un alcance.json suyo. En la carpeta de
trabajos del plugin (~/.cache/agy-plugin), si falta el alcance.json, el encargo cuenta como roto. En un encargo:
- las herramientas de lectura (read_file, list_dir, grep_search…) pasan. Las de escritura (write_file, edit_file…)
  solo escriben dentro de las raíces; si no se sabe dónde escriben (no hay ruta, o es relativa y no se sabe la carpeta
  de agy), se niegan. Las órdenes (run_command, send_command_input, manage_task) pasan por la red de la shell: rm, mv,
  cp, touch, tee, sed -i, curl -o, wget, tar, git, las redirecciones…;
- valen también /dev/null y compañía, lo de dentro de la carpeta de agy (~/.gemini/antigravity-cli/brain) y lo de
  dentro de /tmp, salvo los scratchpads de Claude (/tmp/claude-*);
- lo que guarda los controles no se escribe nunca, aunque esté dentro de las raíces: la carpeta del trabajo y
  ~/.cache/agy-plugin, el plugin que lanzó el broker, lib/ y bin/ de este kit, ~/.gemini (salvo brain), ~/.claude y
  ~/.local/bin;
- una orden cuyo destino no se puede saber se niega: con rutas explícitas, sí. Así, una variable, llaves, un comodín en
  una carpeta intermedia, una línea que no se entiende, xargs que escribe, un tar o un zip con enlaces, patch, sed con
  «e», un editor, sudo, o variables de entorno que cambian git o la shell (GIT_*, HOME, PATH, LD_*…), también
  quitarlas (unset, env -u, env -i, exec -c): el broker arranca agy con los programas de la configuración de git
  apagados por el entorno (core.fsmonitor, el paginador, gpg, los hooks en solo lectura). Las opciones largas de los
  envoltorios se leen por su prefijo único, como GNU (env --split-s es --split-string), y una que no se reconoce
  deja la línea en duda. Los cd se siguen
  por todos los caminos (shell.destinos); rm, mv, chmod y compañía tampoco valen sobre una carpeta que tiene dentro
  algo protegido o un repositorio;
- lo que se escribe a una orden en marcha (send_command_input, manage_task con send_input) no se ve entero: le llega
  a Claude (force_ask), salvo que ya se vea que escribe fuera;
- las herramientas MCP de lectura por su nombre (get_*, list_*, search_*…) pasan; las demás herramientas (MCP,
  invoke_subagent, browser…) le llegan a Claude (force_ask). run_workflow, nunca;
- con «aprobar: todo», escribir dentro pide permiso (force_ask), y agy se lo pregunta a Claude por ACP;
- con «aprobar: solo-lectura» (las revisiones), no se escribe nada y solo pasan las herramientas de lectura;
- lo que pide el OK del usuario (git push) se niega: en un encargo lo hace Claude, con ese OK;
- si alcance.json no se puede leer, no se escribe nada; si el cortafuegos falla, se niega.
Comprobado en agy 1.5.24 (fase 0): cuando niega este hook, agy sigue con el paso siguiente; cuando niega el cliente
ACP, cierra el turno. Por eso las reglas de alcance van aquí y no en el broker.

Lo que esta red no ve (lo ve el broker, que le pasa esas órdenes a Claude): los intérpretes y los scripts
(python -c, node -e, bash script.sh, make…), los envoltorios que no conoce (flock, strace…) y los enlaces duros que ya
existían antes del encargo. Endurecido otra vez el 2026-12-05 con los hallazgos #1-#15 de la revisión adversarial del
kit (shell.py).

**macOS** no tiene
/proc: los procesos de arriba se leen con sysctl y libproc (procesos.py), y «tmp» vale también para la carpeta temporal
del usuario (/var/folders/…/T, la de mktemp). Con «solo_encargos|agy» en maquina.conf, agy solo trabaja en los
encargos del plugin (alcance.json en ~/.cache/agy-plugin): fuera de ellos se niega todo, también si el cortafuegos
falla, y dentro, cualquier herramienta MCP.
"""

from __future__ import annotations

import json
import os
import re
import sys
import time
import urllib.parse
from typing import Any, Iterator, List, Optional, Sequence, Tuple

from . import KIT, PAQUETE, caminos, ledger, maquina, procesos, shell, sin_agy
from .reglas import cargar_reglas
from .shell import ARBOL, ESPECIALES

DECISION = {"forbidden": "deny", "prompt": "force_ask"}
FUERZA = {"deny": 2, "force_ask": 1}
POR_QUE_SECRETS = ("~/secrets no se lee nunca (reglas del Cerebro): la herramienta que necesita un secreto lo lee "
                   "sola. Si hace falta, avisa al usuario.")
POR_QUE_SECRETS_DUDA = ("No se puede comprobar que esta orden no llegue a ~/secrets ({que}), y ante la duda no se deja. "
                        "Hazla con rutas más concretas (menos llaves, comodines o cd encadenados), o avisa al usuario.")
REGISTRO = "~/.cache/agentes/cortafuegos.log"


_GWS_FLAGS_CON_VALOR = frozenset({
    "--params", "--json", "--upload", "--upload-content-type", "--output", "--format",
    "--api-version", "--page-limit", "--page-delay", "--to", "--subject", "--body",
    "--cc", "--bcc", "--message-id", "--thread-id", "--from", "--reply-to", "--q", "-q",
})
# La máquina cargada (por conf y HOME), para no releer maquina.conf en cada orden de una misma llamada.
_CEREBRO_CACHE: Optional[Tuple[Tuple[Optional[str], Optional[str]], Any]] = None


def _maquina() -> Any:
    global _CEREBRO_CACHE
    clave = (os.environ.get("AGENTES_MAQUINA_CONF"), os.environ.get("HOME"))
    if _CEREBRO_CACHE is not None and _CEREBRO_CACHE[0] == clave:
        return _CEREBRO_CACHE[1]
    try:
        m = maquina.cargar()
    except Exception:  # noqa: BLE001
        m = None
    _CEREBRO_CACHE = (clave, m)
    return m


def _cerebro_dir() -> Optional[str]:
    m = _maquina()
    return m.cerebro if m is not None else None


def _drive_legible() -> bool:
    """¿Responde la Drive? Si no (montaje caído o desmontado), las reglas salen de la copia local (R1)."""
    m = _maquina()
    if m is None:
        return True
    try:
        return not (m.fallo_drive() or (m.drive and not m.drive_montada()))
    except Exception:  # noqa: BLE001
        return False


def _posicionales_gws(tokens: List[str]) -> List[str]:
    out: List[str] = []
    saltar = False
    for i, t in enumerate(tokens):
        if i == 0:
            out.append(os.path.basename(t))
            continue
        if saltar:
            saltar = False
            continue
        if t.startswith("-"):
            if t in _GWS_FLAGS_CON_VALOR:
                saltar = True
            continue
        out.append(t)
    return out


def _casa_en_orden(patron: List[Any], posicionales: List[str]) -> bool:
    idx = 0
    for p in patron:
        while idx < len(posicionales) and not ((posicionales[idx] in p) if isinstance(p, list) else (posicionales[idx] == p)):
            idx += 1
        if idx >= len(posicionales):
            return False
        idx += 1
    return True


# --- Las reglas ------------------------------------------------------------------------------------------------
def _casa(patron: List[Any], tokens: List[str]) -> bool:
    if len(tokens) < len(patron):
        return False
    return all((t in p) if isinstance(p, list) else (t == p) for p, t in zip(patron, tokens))


def _casa_regla(patron: List[Any], tokens: List[str]) -> bool:
    if _casa(patron, tokens):
        return True
    if patron and patron[0] == "gws" and tokens and os.path.basename(tokens[0]) == "gws":
        return _casa_en_orden(patron, _posicionales_gws(tokens))
    return False


# --- ~/secrets ---------------------------------------------------------------------------------------------------
# Se mira adónde lleva cada ruta, como la abriría el sistema, y no cómo está escrita. En las órdenes lo mira caminos.py
# (llaves, comodines, enlaces, cd, -C…; ante la duda, se niega). En los demás argumentos (las rutas de view_file y
# compañía, que no pasan por la shell), la ruta tal cual: «~/./secrets», «~//secrets», «~/x/../secrets», un enlace
# que lleva allí o «file://…» (con cualquier host) son ~/secrets. Es una barrera contra los despistes, no un sandbox:
# lo que sale de una variable, de $(…) o del código de un intérprete (python -c…) no se ve.
CASA_DELANTE = re.compile(r"^(\$HOME|\$\{HOME\})(?=/|$)")


def _real(ruta: str) -> Optional[str]:
    """La ruta con los enlaces resueltos, como la abriría el sistema; None si no se puede mirar."""
    if "\n" in ruta or len(ruta) > 4096:
        return None
    try:
        return os.path.realpath(ruta)
    except (OSError, ValueError, UnicodeError):
        return None


def _carpetas_secrets() -> List[str]:
    """~/secrets, tal cual y con los enlaces resueltos (pueden ser la misma)."""
    lexica = os.path.normpath(os.path.join(os.path.expanduser("~"), "secrets"))
    return list(dict.fromkeys([lexica, _real(lexica) or lexica]))


def _absolutas(valor: str, bases: Sequence[str]) -> List[str]:
    """Las rutas absolutas que puede ser «valor»: con la casa puesta (~, $HOME, ${HOME}), una URL file: abierta (sea
    cual sea su host: curl lee file://otro/ruta como /ruta) y, si es relativa, desde cada carpeta de «bases»."""
    r = valor
    if r[:5].lower() == "file:":
        try:
            u: Optional[urllib.parse.ParseResult] = urllib.parse.urlparse(r)
        except ValueError:                   # file://[ y otras URL rotas: se miran como una ruta más (C19)
            u = None
        if u is not None:
            r = urllib.parse.unquote(u.path)
    r = CASA_DELANTE.sub(lambda _m: os.path.expanduser("~"), r)
    if r.startswith("~"):
        r = os.path.expanduser(r)
        if r.startswith("~"):
            return []
    if not r or "\0" in r:
        return []
    if r.startswith("/"):
        return [r]
    return [os.path.join(b, r) for b in bases if b]


def _en_secrets(ruta: str) -> bool:
    """¿Está «ruta» (absoluta) en ~/secrets? Sin «.», «..» ni barras repetidas, y con los enlaces resueltos."""
    secretos = _carpetas_secrets()
    candidatas = ["/" + os.path.normpath(ruta).lstrip("/"), _real(ruta)]
    return any(c and shell.bajo(c, s) for c in candidatas for s in secretos)


def _es_secrets(valor: str, bases: Sequence[str] = ()) -> bool:
    """¿Lleva «valor» (un argumento que no pasa por la shell) a ~/secrets o a algo de dentro? Las rutas relativas,
    desde cada carpeta de «bases». Si mirarlo falla, cuenta como que sí: una palabra rara no puede abrir la puerta
    (C19)."""
    try:
        return any(_en_secrets(r) for r in _absolutas(valor, bases))
    except (ValueError, UnicodeError, OSError):
        return True


def _secrets_en_la_linea(linea: str, base: str) -> Optional[str]:
    """None si ninguna palabra de una línea de shell que corre en «base» («» si no se sabe) llega a ~/secrets; si
    llega, o si no se puede saber, el porqué. Cuentan todas: las de las órdenes, las de las redirecciones
    (cat < ~/secrets/x) y las asignaciones, también dentro de $(…), bash -c, eval, xargs, find -exec y env -S."""
    try:
        r = caminos.razon(linea, base)
    except Exception as e:  # noqa: BLE001 — si mirarla falla, se niega
        r = f"el cortafuegos falló al mirarla: {type(e).__name__}"
    if r is None:
        return None
    return POR_QUE_SECRETS if r == "secrets" else POR_QUE_SECRETS_DUDA.format(que=r)


# --- Los agy de arriba ---------------------------------------------------------------------------------------
def _agys_de_arriba(pid: Optional[int] = None, proc: str = "/proc") -> List[Tuple[int, List[str]]]:
    """(pid, línea de órdenes) de los agy de los que cuelga este hook, del más cercano al más lejano. Sin agy
    encima, ninguno. Los procesos se leen en /proc o, en la Mac, con sysctl y libproc (procesos.py)."""
    pid = os.getppid() if pid is None else pid
    agys: List[Tuple[int, List[str]]] = []
    for _ in range(64):
        try:
            argv = procesos.argv(pid, proc)
            if argv and os.path.basename(argv[0]) == "agy":
                agys.append((pid, argv))
            pid = procesos.padre(pid, proc)
        except (OSError, ValueError, IndexError):
            break
        if pid <= 1:
            break
    return agys


def sin_preguntas(pid: Optional[int] = None, proc: str = "/proc") -> bool:
    """¿Alguno de los agy de los que cuelga este hook va con --dangerously-skip-permissions?"""
    return any("--dangerously-skip-permissions" in argv for _, argv in _agys_de_arriba(pid, proc))


def consulta_suelta(pid: Optional[int] = None, proc: str = "/proc") -> bool:
    """¿El agy más cercano es una consulta de una vez («agy --print=…», como /agy:ask del plugin)? Para el hook de
    inicio: donde agy va solo en encargos, una consulta así no lleva herramientas (las niega el cortafuegos)."""
    agys = _agys_de_arriba(pid, proc)
    return bool(agys) and any(a == "--print" or a.startswith("--print=") for a in agys[0][1][1:])


# --- El alcance de los encargos de Claude ---------------------------------------------------------------------
ALCANCE = "alcance.json"
TRABAJOS = "~/.cache/agy-plugin"
BRAIN = "~/.gemini/antigravity-cli/brain"
OPCIONES_LOG = ("--log-file", "--log_file", "--cli_log_file")
APROBAR = {"ordenes", "todo", "solo-lectura"}
LECTURA = {"read_file", "view_file", "view_files", "view_file_outline", "view_code_item", "list_dir", "find_by_name",
           "grep_search", "code_search", "codebase_search", "search_web", "read_url_content", "read_resource",
           "list_resources", "update_steps", "task_boundary", "notify_user", "ask_user", "send_message", "wait"}
ORDENES = {"run_command", "send_command_input", "manage_task"}
NUNCA_EN_ENCARGO = {"run_workflow"}          # un script de Python: escribe donde quiere y el broker no lo ve
ESCRITURA = re.compile(r"(?i)write|edit|replace|create|delete|remove|move|rename|mkdir|patch")
CLAVE_RUTA = re.compile(r"(?i)(path|paths|file|files|filename|dir|directory|folder|uri|dest|destination)$")
NO_ES_ORDEN = re.compile(r"(?i)summary|description|^cwd$|^action$|^taskid$|waitms|^toolaction$")
MCP_LECTURA = re.compile(r"(?i)^(read|get|list|search|find|query|describe|fetch|view|show)(_|$)")
POR_QUE_FUERA = ("Fuera del alcance del encargo de Claude: solo puedes escribir en {raices}. No busques otra forma "
                 "de hacerlo: apúntalo en el informe y sigue con lo demás.")
POR_QUE_INCIERTA = ("No se sabe dónde escribiría esto (una variable, llaves, un comodín en una carpeta intermedia, "
                    "xargs, un cd que no se puede seguir, una línea que no se entiende, un tar o un zip con enlaces, "
                    "patch, un editor, sudo, cambiar o quitar variables de entorno como GIT_*, HOME o PATH (también "
                    "con env -u, env -i o unset), o una herramienta sin ruta "
                    "clara), y en un encargo de Claude, ante la duda, no se escribe. Hazlo con rutas explícitas dentro "
                    "de {raices}, una orden cada vez, o apúntalo en el informe.")
POR_QUE_ARBOL = ("Eso borra, mueve o cambia una carpeta entera que tiene dentro un repositorio de git o algo que guarda "
                 "los controles de agy: en un encargo no se hace. Hazlo con lo de dentro, por rutas explícitas, o "
                 "apúntalo en el informe.")
POR_QUE_ENTRADA = ("Lo que escribes a una orden en marcha no se puede revisar entero (puede ser el trozo de una orden, o "
                   "un cd): en un encargo de Claude, lo aprueba Claude.")
POR_QUE_PROTEGIDA = ("Eso guarda los controles de agy (el encargo, el cortafuegos, el plugin o la configuración de agy "
                     "o de Claude): en un encargo no se toca. Apúntalo en el informe y sigue con lo demás.")
POR_QUE_GIT = ("Eso es la configuración interna de git (lo que hay en un .git, un HEAD que convierte una carpeta en un "
               "repositorio, o el .gitconfig): con ella, un «git status» aprobado podría ejecutar cualquier programa. "
               "En un encargo no se toca: usa las órdenes de git, o apúntalo en el informe y sigue con lo demás.")
POR_QUE_TODO = "El encargo pide aprobar cada escritura: Claude la revisa antes."
POR_QUE_LECTURA = "Este encargo es de solo lectura (una revisión): no escribas nada; apúntalo en el informe."
POR_QUE_ROTO = "El alcance.json del encargo no se puede leer: no se escribe nada hasta que Claude lo arregle."
POR_QUE_OK = (" En un encargo de Claude, eso no lo haces tú: lo hace Claude con el OK del usuario. Apúntalo en el "
              "informe y sigue con lo demás.")
POR_QUE_OTRA = "«{nombre}» no es de lectura y este cortafuegos no sabe qué toca: en un encargo, lo aprueba Claude."
POR_QUE_WORKFLOW = ("En un encargo de Claude no se lanzan workflows (run_workflow): usa run_command, que Claude ve y "
                    "aprueba, o apúntalo en el informe.")
POR_QUE_FALLO = ("El cortafuegos falló al mirar esta llamada, y en un encargo de Claude, ante la duda, no se deja. "
                 "Apúntalo en el informe y sigue con lo demás.")
POR_QUE_SIN_PREGUNTAR = " agy va sin preguntar (--dangerously-skip-permissions): pídele al usuario que lo lance él."
POR_QUE_SOLO_ENCARGOS = ("En esta máquina agy solo trabaja en los encargos de Claude (el plugin agy): fuera de ellos no "
                         "usa ninguna herramienta. No busques otra forma: avisa al usuario y para.")
POR_QUE_SIN_AGY_AQUI = ("RGPD: en esta máquina agy no trabaja con «{proyecto}» (sin_agy en maquina.conf), y esta "
                        "sesión es de una de sus carpetas o de una que las contiene (~/dev entero, ~…). No sigas: "
                        "apúntalo en el informe y para.")
POR_QUE_SIN_AGY = ("RGPD: en esta máquina agy no trabaja con «{proyecto}» (sin_agy en maquina.conf): ni lee, ni busca, "
                   "ni escribe en sus carpetas. No busques otra forma: apúntalo en el informe y sigue con lo demás.")
POR_QUE_SIN_AGY_INCIERTA = ("RGPD: en esta máquina agy no trabaja con {proyecto} (sin_agy en maquina.conf), y no se "
                            "sabe adónde llega esto ({detalle}). Usa rutas explícitas y carpetas pequeñas; si no se "
                            "puede, apúntalo en el informe y sigue con lo demás.")
POR_QUE_SIN_MCP = ("En esta máquina agy no usa MCP, tampoco en un encargo de Claude. Apúntalo en el informe y sigue "
                   "con lo demás: si hace falta, lo hace Claude.")


def _bajo(ruta: str, raiz: str) -> bool:
    return ruta == raiz or ruta.startswith(raiz.rstrip("/") + "/")


def _dentro(ruta: str, raiz: str) -> bool:
    """Estrictamente dentro: la carpeta misma no cuenta (no se puede borrar /tmp entero)."""
    return ruta != raiz and _bajo(ruta, raiz)


def _brain() -> str:
    return os.path.realpath(os.path.expanduser(BRAIN))


def _protegidas(carpeta: str, apid: int, proc: str) -> List[str]:
    """Lo que guarda los controles de agy, que en un encargo no se escribe aunque esté dentro de las raíces."""
    casa = os.path.expanduser("~")
    # El código del cortafuegos: lib/ y bin/ en un clon; con pip o pipx, su entorno entero (el intérprete y el script).
    rutas = [carpeta, os.path.expanduser(TRABAJOS), os.path.dirname(PAQUETE), os.path.join(KIT, "bin"),
             os.path.join(casa, ".gemini"), os.path.join(casa, ".claude"), os.path.join(casa, ".local", "bin"),
             os.path.join(casa, ".config", "agentes"),            # maquina.conf: dice si agy va solo en encargos
             os.path.join(casa, ".config", "claude-entidades"),   # los candados de Claude Code por entidad
             os.path.join(casa, ".config", "agy-plugin")]         # la puerta del plugin (sin_agy)
    rutas += _python_de_antes()
    try:                                     # el plugin que lanzó el broker («node …/scripts/agy-broker.mjs»)
        for a in procesos.argv(procesos.padre(apid, proc), proc):
            if a.endswith("agy-broker.mjs") and os.path.isabs(a):
                rutas.append(os.path.dirname(os.path.dirname(a)))
    except (OSError, ValueError, IndexError):
        pass
    return list(dict.fromkeys([os.path.realpath(x) for x in rutas] + _script_lanzado()))


def _python_de_antes() -> List[str]:
    """Lo que Python carga antes que el cortafuegos (revisión 4 de agy, P1-4): el entorno de pip o pipx; el Python de
    base si no es el del sistema (pyenv, uv, mise, Homebrew: un sitecustomize.py allí corre antes) y la carpeta de su
    ejecutable; y cada site-packages de sys.path (el pipx/shared que mete pipx_shared.pth, el del usuario, los de los
    .pth). Nunca «» ni la carpeta actual."""
    base = getattr(sys, "base_prefix", sys.prefix)
    rutas = [sys.prefix] if sys.prefix != base else []
    ejecutable = os.path.dirname(os.path.realpath(sys.executable)) if sys.executable else ""
    rutas += [r for r in (base, ejecutable) if r and os.path.realpath(r) not in ("/", "/usr")]
    rutas += [r for r in sys.path if isinstance(r, str) and os.path.isabs(r)
              and os.path.basename(r.rstrip("/")) in ("site-packages", "dist-packages")]
    return rutas


def _script_lanzado() -> List[str]:
    """El script con que se lanzó el cortafuegos (sys.argv[0]), que puede no estar en ~/.local/bin (PIPX_BIN_DIR,
    pip --user en macOS): el enlace mismo, con su carpeta resuelta (para que no se cambie ni se borre), y adonde
    lleva."""
    a0 = sys.argv[0] if sys.argv and isinstance(sys.argv[0], str) else ""
    if not a0 or a0.startswith("-") or not os.path.isfile(a0):
        return []
    a0 = os.path.abspath(a0)
    return [os.path.join(os.path.realpath(os.path.dirname(a0)), os.path.basename(a0)), os.path.realpath(a0)]


def encargo(pid: Optional[int] = None, proc: str = "/proc") -> Optional[dict]:
    """El encargo de Claude que hace uno de los agy de los que cuelga este hook, o None si no lo es. Manda el de más
    arriba; la carpeta («cwd»), en cambio, es la del agy más cercano, el que lanza la herramienta. Con «roto», el
    alcance.json no se puede leer (o falta en la carpeta de trabajos del plugin)."""
    agys = _agys_de_arriba(pid, proc)
    for apid, argv in reversed(agys):
        enc = _encargo_de(apid, argv, proc)
        if enc:
            if agys[0][0] != apid:
                enc = {**enc, "cwd": procesos.carpeta(agys[0][0], proc) or ""}
            return enc
    return None


def _encargo_de(apid: int, argv: List[str], proc: str) -> Optional[dict]:
    log = None
    for i, a in enumerate(argv[1:], 1):
        for op in OPCIONES_LOG:
            if a.startswith(op + "="):
                log = a.split("=", 1)[1]
            elif a == op and i + 1 < len(argv):
                log = argv[i + 1]
    if not log:
        return None
    cwd = procesos.carpeta(apid, proc) or ""
    log = os.path.expanduser(log)
    if not os.path.isabs(log):
        if not cwd:
            return None
        log = os.path.join(cwd, log)
    carpeta = os.path.realpath(os.path.dirname(log))
    ruta = os.path.join(carpeta, ALCANCE)
    if not os.path.lexists(ruta) and not _dentro(carpeta, os.path.realpath(os.path.expanduser(TRABAJOS))):
        return None
    base = {"ruta": ruta, "cwd": cwd, "protegidas": _protegidas(carpeta, apid, proc)}
    try:
        if not os.path.isfile(ruta):
            raise ValueError("alcance.json falta o no es un archivo")
        with open(ruta, encoding="utf-8") as fh:
            datos = json.load(fh)
        raices = datos["raices"]
        aprobar = datos.get("aprobar", "ordenes")
        tmp = datos.get("tmp", aprobar != "solo-lectura")
        if (not isinstance(raices, list) or aprobar not in APROBAR or not isinstance(tmp, bool)
                or not all(isinstance(x, str) and os.path.isabs(x) for x in raices)):
            raise ValueError("alcance.json sin forma")
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return {**base, "roto": True}
    return {**base, "trabajo": str(datos.get("trabajo") or ""), "raices": [os.path.realpath(x) for x in raices],
            "aprobar": aprobar, "tmp": tmp}


def _protegida(ruta: str, enc: dict) -> bool:
    return not _dentro(ruta, _brain()) and any(_bajo(ruta, p) for p in enc.get("protegidas", []))


def _git_interno(ruta: str) -> bool:
    """La configuración de git, que no sale en «git diff» y convierte un «git status» o «git log» aprobado en cualquier
    programa (core.fsmonitor, core.pager, diff.external, los hooks): lo que hay bajo un .git (también un .git que es
    archivo y lleva a otra carpeta), un HEAD (con objects/ y refs/ hace de una carpeta un repositorio que «git -C» lee),
    lo de dentro de un repositorio sin árbol (copia.git/config) y la configuración global de git."""
    partes = ruta.split("/")
    if ".git" in partes or partes[-1] == "HEAD":
        return True
    casa = os.path.realpath(os.path.expanduser("~"))
    if _bajo(ruta, os.path.join(casa, ".gitconfig")) or _bajo(ruta, os.path.join(casa, ".config", "git")):
        return True
    carpeta = os.path.dirname(ruta)
    while carpeta not in ("", "/"):
        if shell.es_repositorio(carpeta):
            return True
        carpeta = os.path.dirname(carpeta)
    return False


def _permitida(ruta: Optional[str], enc: dict) -> bool:
    """¿Puede escribir aquí agy, en este encargo? Con «arbol:», en la ruta y en todo lo de debajo."""
    if not ruta:                                         # None: no se sabe
        return False
    if ruta.startswith(ARBOL):
        r = ruta[len(ARBOL):]
        if not _permitida(r, enc) or ESPECIALES.match(r):
            return False
        if os.path.lexists(os.path.join(r, ".git")) or shell.es_repositorio(r):
            return False                                 # rm -rf repo, mv repo: su .git va con él
        return not any(_dentro(p, r) for p in enc.get("protegidas", []))
    if not ruta.startswith("/"):                         # «remoto:…»
        return False
    if ESPECIALES.match(ruta):
        return True
    if _git_interno(ruta):                               # también en brain: un repositorio falso allí lo lee «git -C»
        return False
    if _dentro(ruta, _brain()):
        return True
    if _protegida(ruta, enc) or enc.get("aprobar") == "solo-lectura":
        return False
    if any(_bajo(ruta, raiz) for raiz in enc.get("raices", [])):
        return True
    return bool(enc.get("tmp")) and any(_dentro(ruta, tmp) and not ruta.startswith(tmp.rstrip("/") + "/claude-")
                                        for tmp in _temporales())


CS_DARWIN_USER_TEMP_DIR = 65537              # confstr de macOS: la carpeta temporal del usuario


def _temporales() -> List[str]:
    """Donde vale escribir con «tmp»: /tmp y, en la Mac, la carpeta temporal del usuario (/var/folders/…/T), que es
    la de mktemp y compañía. Esa se pregunta al sistema, no a TMPDIR: el entorno no la mueve."""
    salida = [os.path.realpath("/tmp")]
    if sys.platform == "darwin":
        try:
            usuario = os.confstr(CS_DARWIN_USER_TEMP_DIR)
        except (OSError, ValueError):
            usuario = None
        if usuario and os.path.isabs(usuario) and os.path.isdir(usuario):
            real = os.path.realpath(usuario)
            if real.count("/") >= 3 and real not in salida:          # nunca «/» ni una carpeta de primer nivel
                salida.append(real)
    return salida


def _clase(nombre: str) -> str:
    n = nombre.lower()
    if n in LECTURA:
        return "lectura"
    if n in ORDENES or "command" in n:
        return "ordenes"
    if n == "call_mcp_tool":
        return "mcp"
    if ESCRITURA.search(n):
        return "escritura"
    return "otra"


def _lineas(textos: List[Tuple[str, str]]) -> List[str]:
    """Lo que se ejecuta en una herramienta de órdenes: CommandLine, o lo que se le escribe a una orden en marcha."""
    return [v for k, v in textos if not NO_ES_ORDEN.search(k)]


def _carpeta_de_la_orden(args: dict, enc: dict) -> str:
    base = enc.get("cwd") or ""
    for k, v in args.items():
        if str(k).lower() == "cwd" and isinstance(v, str) and v.strip():
            return shell.expandir(v, base, False) or ""
    return base


def _por_encargo(nombre: str, args: dict, textos: List[Tuple[str, str]], enc: dict) -> Optional[Tuple[str, str]]:
    """La decisión del alcance del encargo, o None."""
    clase = _clase(nombre)
    if clase == "lectura":
        return None
    raices = ", ".join(enc.get("raices") or []) or "ningún sitio"
    if clase in ("mcp", "otra"):
        herramienta = str(args.get("ToolName") or "") if clase == "mcp" else ""
        if enc.get("roto"):
            return ("deny", POR_QUE_ROTO)
        if clase == "mcp" and MCP_LECTURA.match(herramienta):
            return None
        if enc.get("aprobar") == "solo-lectura":
            return ("deny", POR_QUE_LECTURA)
        if nombre.lower() in NUNCA_EN_ENCARGO:
            return ("deny", POR_QUE_WORKFLOW)
        return ("force_ask", POR_QUE_OTRA.format(nombre=herramienta or nombre))
    entrada = clase == "ordenes" and _es_entrada(nombre, args)
    if clase == "ordenes":
        base = _carpeta_de_la_orden(args, enc)
        rutas = [r for linea in _lineas(textos) for r in shell.destinos(linea, "" if entrada else base)]
        if not rutas and not entrada:
            return None
    else:
        rutas = [shell.expandir(v, enc.get("cwd") or "", False) for k, v in textos if CLAVE_RUTA.search(k)]
        rutas = rutas or [None]              # una herramienta de escritura sin ruta reconocible
    if enc.get("roto"):
        return ("deny", POR_QUE_ROTO)
    fuera = [r for r in rutas if not _permitida(r, enc)]
    if fuera:
        if enc.get("aprobar") == "solo-lectura":
            return ("deny", POR_QUE_LECTURA)
        if None in fuera:
            return ("deny", POR_QUE_INCIERTA.format(raices=raices))
        limpias = [r[len(ARBOL):] if r.startswith(ARBOL) else r for r in fuera if r]
        git = [r for r in limpias if r.startswith("/") and _git_interno(r)]
        if git:
            return ("deny", POR_QUE_GIT + f" (querías escribir en {git[0]})")
        arbol = [r[len(ARBOL):] for r in fuera if r and r.startswith(ARBOL) and _permitida(r[len(ARBOL):], enc)]
        if arbol:
            return ("deny", POR_QUE_ARBOL + f" (la carpeta: {arbol[0]})")
        protegida = [r for r in limpias if r.startswith("/") and _protegida(r, enc)]
        if protegida:
            return ("deny", POR_QUE_PROTEGIDA + f" (querías escribir en {protegida[0]})")
        return ("deny", POR_QUE_FUERA.format(raices=raices) + f" (querías escribir en {limpias[0]})")
    if entrada:
        if enc.get("aprobar") == "solo-lectura":
            return ("deny", POR_QUE_LECTURA)
        return ("force_ask", POR_QUE_ENTRADA)
    if enc.get("aprobar") == "todo" and clase == "escritura":
        return ("force_ask", POR_QUE_TODO)
    return None


def _es_entrada(nombre: str, args: dict) -> bool:
    """¿Le escribe esta llamada a una orden en marcha? send_command_input siempre; manage_task, salvo list, status,
    kill y compañía."""
    n = nombre.lower()
    if n == "send_command_input":
        return True
    if n != "manage_task":
        return "input" in n
    accion = next((str(v).strip().lower() for k, v in args.items() if str(k).lower() == "action"), "")
    return accion not in ("list", "status", "kill", "terminate", "stop", "cancel", "get", "read", "output", "wait")


# --- La decisión ----------------------------------------------------------------------------------------------
def _limpio(valor: Any, clave: str = "") -> Any:
    """Los argumentos sin las comillas de JSON con que llegan a veces («"\\"kill\\""»); los «Arguments» de una
    herramienta MCP, abiertos."""
    if isinstance(valor, dict):
        return {k: _limpio(v, str(k)) for k, v in valor.items()}
    if isinstance(valor, list):
        return [_limpio(v, clave) for v in valor]
    if isinstance(valor, str):
        s = valor.strip()
        if len(s) >= 2 and s[0] == s[-1] == '"':
            try:
                dentro = json.loads(s)
            except ValueError:
                dentro = None
            if isinstance(dentro, str):
                return _limpio(dentro, clave)
        if clave.lower() == "arguments" and s[:1] in ("{", "["):
            try:
                return _limpio(json.loads(s), clave)
            except ValueError:
                pass
    return valor


def _textos(valor: Any, clave: str = "") -> Iterator[Tuple[str, str]]:
    """(clave, texto) de todos los argumentos, también los que van en listas o dentro de otros."""
    if isinstance(valor, str):
        yield clave, valor
    elif isinstance(valor, dict):
        for k, v in valor.items():
            yield from _textos(v, str(k))
    elif isinstance(valor, list):
        for v in valor:
            yield from _textos(v, clave)


def es_mcp(nombre: str) -> bool:
    n = nombre.lower()
    return _clase(n) == "mcp" or n.startswith("mcp_")


def decidir(nombre: str, args: Any, sin_preguntar: bool = False,
            enc: Optional[dict] = None, sin_mcp: bool = False) -> Optional[Tuple[str, str]]:
    """(decisión, por qué) para una llamada de agy, o None si no hay nada que decir. Con «sin_preguntar» (agy con
    --dangerously-skip-permissions), lo que pide el OK del usuario se bloquea: agy no lo preguntaría. Con «enc» (un
    encargo de Claude), además, el alcance. Con «sin_mcp» (agy solo en encargos), ninguna herramienta MCP."""
    args = _limpio(args) if isinstance(args, dict) else {}
    textos = list(_textos(args))
    base = _carpeta_de_la_orden(args, enc or {})
    # Una ruta a ~/secrets, en cualquier argumento; las relativas, solo en los que son rutas, desde la carpeta.
    if (base and _en_secrets(base)) or any(_es_secrets(v.strip(), (base,) if CLAVE_RUTA.search(k) else ())
                                           for k, v in textos):
        return ("deny", POR_QUE_SECRETS)
    if sin_mcp and es_mcp(nombre):
        return ("deny", POR_QUE_SIN_MCP)
    # Las órdenes: CommandLine de run_command, y lo que se le escribe a una orden en marcha (send_command_input…).
    lineas = _lineas(textos) if _clase(nombre) == "ordenes" else []
    for linea in lineas:
        por_que = _secrets_en_la_linea(linea, base)
        if por_que:
            return ("deny", por_que)
    mejor = _por_reglas(lineas)
    if enc is not None:
        if mejor and mejor[0] == "force_ask":
            mejor = ("deny", mejor[1] + POR_QUE_OK)
        alcance = _por_encargo(nombre, args, textos, enc)
        if alcance and (mejor is None or FUERZA[alcance[0]] > FUERZA[mejor[0]]):
            mejor = alcance
    # Dentro y fuera de un encargo: si ya se niega por otra cosa, ese porqué es más preciso.
    if not (mejor and mejor[0] == "deny"):
        tocada = _instalacion(nombre, args, textos, base, lineas)
        if tocada:
            return ("deny", POR_QUE_INSTALACION + f" (querías escribir en {tocada})")
    if mejor and mejor[0] == "force_ask" and sin_preguntar:
        return ("deny", mejor[1] + POR_QUE_SIN_PREGUNTAR)
    return mejor


POR_QUE_INSTALACION = ("Eso escribe donde se instalan las skills, los plugins o los MCP de los agentes (o lo del "
                       "guardián). Una skill se le propone al usuario y la instala él, en su terminal, con «agentes "
                       "skill instalar <origen>», que antes la escanea con SkillSpector; un plugin o un MCP también se "
                       "le propone y lo instala él.")


def _instalacion(nombre: str, args: dict, textos: List[Tuple[str, str]], base: str,
                 lineas: Sequence[str]) -> Optional[str]:
    """La ruta protegida (guardian.rutas_protegidas) en que escribiría la llamada, o None. Vale dentro y fuera de un
    encargo. Si una orden escribe donde no se sabe (tar -C, unzip -d, "$D"…), basta con que la línea nombre una
    ruta protegida."""
    from . import guardian
    clase = _clase(nombre)
    if clase == "ordenes":
        rutas: List[Optional[str]] = []
        for linea in lineas:
            destinos = shell.destinos(linea, base)
            rutas += destinos
            if None in destinos:
                rutas += _rutas_nombradas(linea, base)
    elif clase == "escritura":
        rutas = [shell.expandir(v, base, False) for k, v in textos if CLAVE_RUTA.search(k)]
    else:
        return None
    for r in rutas:
        p = guardian.protegida(r)
        if p:
            return p
    return None


def _rutas_nombradas(linea: str, base: str) -> List[Optional[str]]:
    """Las rutas reales de las palabras de una línea (y de lo que va tras el «=» de --opcion=valor)."""
    salida: List[Optional[str]] = []
    try:
        for orden in shell.ordenes(linea):
            for palabra in orden[1:]:
                for trozo in {palabra, palabra.split("=", 1)[-1]}:
                    if trozo and not trozo.startswith("-"):
                        salida.append(shell.expandir(trozo, base, True))
    except (shell.ErrorShell, RecursionError, ValueError):
        pass
    return salida


def _por_reglas(lineas: Sequence[str]) -> Optional[Tuple[str, str]]:
    """Lo más fuerte que dicen las reglas (reglas.REGLAS y las del Cerebro) de las órdenes de «lineas», o None."""
    reglas_activas = cargar_reglas(_cerebro_dir(), drive_legible=_drive_legible())
    mejor: Optional[Tuple[str, str]] = None
    for tokens in (x for linea in lineas for x in shell.ordenes(linea)):
        for patron, decision, por_que, _, _ in reglas_activas:
            d = DECISION.get(decision)
            if d and _casa_regla(patron, tokens) and (mejor is None or FUERZA[d] > FUERZA[mejor[0]]):
                mejor = (d, por_que)
    return mejor


def _solo_reglas(nombre: str, args: Any, pid: Optional[int], proc: str) -> Optional[Tuple[str, str]]:
    """Lo que queda cuando el análisis entero falla fuera de un encargo. Primero ~/secrets, mirado a lo bruto:
    cualquier «secrets» de la llamada, sin comillas ni barras, se niega (C24). Después, las reglas de las órdenes: un
    fallo al mirar una palabra no puede dejar pasar el «gws auth login» de la misma línea (C19). Si esto también
    falla, nada: fuera de un encargo, el hook no bloquea a agy por un error suyo."""
    try:
        crudo = json.dumps(args, ensure_ascii=False, default=str)
    except Exception:  # noqa: BLE001
        crudo = repr(args)
    if "secrets" in re.sub(r"[\"'\\]", "", crudo).lower():
        return ("deny", POR_QUE_SECRETS)
    try:
        args = _limpio(args) if isinstance(args, dict) else {}
        lineas = _lineas(list(_textos(args))) if _clase(nombre) == "ordenes" else []
        r = _por_reglas(lineas)
        if r and r[0] == "force_ask" and sin_preguntas(pid, proc):
            r = ("deny", r[1] + POR_QUE_SIN_PREGUNTAR)
        return r
    except Exception:  # noqa: BLE001
        return None


def _apuntar(texto: str) -> None:
    try:
        ruta = os.path.expanduser(REGISTRO)
        os.makedirs(os.path.dirname(ruta), exist_ok=True)
        with open(ruta, "a", encoding="utf-8", errors="backslashreplace") as fh:
            fh.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} {texto}\n")
    except Exception:  # noqa: BLE001
        pass


def por_sin_agy(vetadas: "sin_agy.Vetadas", nombre: str, args: Any, enc: Optional[dict], pid: Optional[int] = None,
                proc: str = "/proc") -> Optional[Tuple[str, str]]:
    """La decisión de «sin_agy|…» (RGPD, sin_agy.py), o None: se niega la sesión cuya carpeta (o, en un encargo, sus
    raíces) es de esos proyectos o los contiene, y la herramienta u orden que nombra una de sus carpetas, o una que
    las contiene si cambia de carpeta o mira por dentro (cd, Cwd, grep -r, rg, find, tar, las búsquedas de agy…)."""
    if not vetadas:
        return None
    if enc:
        cwd = enc.get("cwd") or ""
        lugares = [cwd, *(enc.get("raices") or [])]
    else:
        agys = _agys_de_arriba(pid, proc)
        cwd = (procesos.carpeta(agys[0][0], proc) or "") if agys else ""
        lugares = [cwd]
    for lugar in lugares:
        p = lugar and (vetadas.de(lugar) or vetadas.contiene(lugar))
        if p:
            return ("deny", POR_QUE_SIN_AGY_AQUI.format(proyecto=p))
    args = _limpio(args) if isinstance(args, dict) else {}
    textos = list(_textos(args))
    busqueda = nombre.lower() in sin_agy.BUSQUEDAS
    rutas = []
    for k, v in textos:
        clave = str(k).lower()
        if (CLAVE_RUTA.search(clave) or clave == "cwd") and v.strip():
            rutas.append(v)
            p = vetadas.argumento(v, cwd, busqueda or clave == "cwd")
            if p:
                return ("deny", POR_QUE_SIN_AGY.format(proyecto=p))
    r = None
    if busqueda:
        r = vetadas.busqueda(rutas, cwd)
    elif _clase(nombre) == "ordenes":
        base = _carpeta_de_la_orden(args, {"cwd": cwd})
        for linea in _lineas(textos):
            r = vetadas.linea(linea, base)
            if r:
                break
    if r and r[0] == "vetada":
        return ("deny", POR_QUE_SIN_AGY.format(proyecto=r[1]))
    if r:
        return ("deny", POR_QUE_SIN_AGY_INCIERTA.format(proyecto=", ".join(sorted(vetadas.nombres)), detalle=r[1]))
    return None


def del_plugin(enc: Optional[dict]) -> bool:
    """¿Es un encargo del plugin agy, con su alcance.json en la carpeta de trabajos del plugin (~/.cache/agy-plugin)?
    Donde agy va solo en encargos, solo valen estos: un --log-file con un alcance.json en otro sitio no cuenta."""
    if not enc or not enc.get("ruta"):
        return False
    return _dentro(os.path.dirname(enc["ruta"]), os.path.realpath(os.path.expanduser(TRABAJOS)))


def principal(entrada: str, pid: Optional[int] = None, proc: str = "/proc") -> str:
    """Lo que hay que escribir en stdout: el JSON de la decisión, o nada. En un encargo, si algo falla, se niega.
    Donde agy va solo en encargos de Claude (maquina.conf, «solo_encargos|agy»), fuera de uno del plugin se niega
    todo; con «sin_agy|…», lo de esos proyectos (por_sin_agy). En los dos casos, si algo falla, también se niega."""
    from .maquina import cargar
    enc = None
    nombre = ""
    llamada: Any = {}
    solo = con_vetadas = False
    try:
        maquina = cargar()
        solo = maquina.solo_en_encargos("agy")
        con_vetadas = bool(maquina.sin_agy)
        enc = encargo(pid, proc)
        llamada = (json.loads(entrada) if entrada.strip() else {}).get("toolCall") or {}
        nombre = str(llamada.get("name") or "")
        if solo and not del_plugin(enc):
            r = ("deny", POR_QUE_SOLO_ENCARGOS)
        else:
            r = (por_sin_agy(sin_agy.Vetadas(maquina), nombre, llamada.get("args"), enc, pid, proc)
                 if con_vetadas else None)
            if r is None:
                r = decidir(nombre, llamada.get("args"), enc=enc, sin_mcp=solo)
            if r and r[0] == "force_ask":                   # solo entonces se mira cómo va agy
                r = decidir(nombre, llamada.get("args"), sin_preguntar=sin_preguntas(pid, proc), enc=enc,
                            sin_mcp=solo)
    except Exception as e:                   # noqa: BLE001 — fuera de un encargo, un fallo aquí no bloquea a agy
        _apuntar(f"error: {type(e).__name__}: {e}")
        ledger.registrar("firewall", "error", agent="agy", target=nombre, detail=f"{type(e).__name__}: {e}"[:160])
        if enc is None and not solo and not con_vetadas:   # solo las reglas de las órdenes, si se pueden mirar (C19)
            r = _solo_reglas(nombre, llamada.get("args") if isinstance(llamada, dict) else None, pid, proc)
        else:                                # en un encargo, o con solo_encargos o sin_agy: ante la duda, no
            r = ("deny", POR_QUE_FALLO)
    if not r:
        return ""
    trabajo = f" [encargo {enc.get('trabajo') or '?'}]" if enc else ""
    _apuntar(f"{r[0]} {nombre}{trabajo}: {r[1][:80]}")
    ledger.registrar(
        "firewall",
        r[0],
        agent="agy",
        target=nombre,
        detail=r[1][:160],
        extra={"encargo": enc.get("trabajo") or ""} if enc else None,
    )
    return json.dumps({"decision": r[0], "reason": r[1]}, ensure_ascii=True)


def main(argv: List[str]) -> int:
    entrada = ""
    if not sys.stdin.isatty():
        try:
            entrada = sys.stdin.read()
        except OSError:
            entrada = ""
    salida = principal(entrada)
    if salida:
        try:
            sys.stdout.write(salida + "\n")
        except UnicodeEncodeError:
            sys.stdout.buffer.write((salida + "\n").encode("utf-8", "backslashreplace"))
            sys.stdout.buffer.flush()
    return 0
