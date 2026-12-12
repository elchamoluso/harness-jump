"""Codex en esta máquina: su config.toml, su hook, sus reglas, sus skills y su shim.

El kit busca el Codex de verdad en AGENTES_CODEX_PREFIJO, si se da; si no, en ~/.local/opt/codex
(npm i -g @openai/codex@<versión> --prefix ~/.local/opt/codex), luego donde lo deja npm con el prefijo ~/.local y
después en el PATH (npm -g, Homebrew…), sin contar su propio shim. ~/.local/bin/codex es el shim del kit
(bin/codex-shim). Comprobado en el código de Codex 0.163:

- AGENTS.md: carga los de la carpeta y los de arriba hasta su raíz de proyecto, que es la carpeta más
  cercana con alguna marca de `project_root_markers`. Con «memoria/MEMORY.md» (y `.claude/memory/MEMORY.md`) como
  marcas, la raíz es la de la Unidad y carga la cascada entera él solo, hasta `project_doc_max_bytes` en
  total.
- Confianza: va por la carpeta exacta o la raíz git. Codex confía solo en una carpeta nueva al abrirla si el
  sandbox le deja escribir en ella (o no hay sandbox), así que aquí no se preconfía nada.
- Sandbox: el de escritura (bwrap) crea y borra .git, .agents, .codex y .aws en cada carpeta escribible en cada
  comando, y en la raíz del montaje de la Drive ni arranca. Una máquina así puede pedir con «sandbox_codex|apagar»
  (maquina.conf) que Codex vaya sin sandbox, como Claude y como abren los lanzadores: entonces protegen las reglas y
  las aprobaciones. Sin esa línea, el kit no toca el sandbox de nadie.
- Hooks: ~/.codex/hooks.json. Cada hook hay que confiarlo una vez con /hooks: Codex guarda su huella en
  config.toml (`hooks.state`) y, si el hook cambia, deja de lanzarlo hasta que se confíe otra vez. Por eso
  el del kit no cambia. `additionalContextLimit` es el tope, en tokens, de lo que añade (2.500 por defecto;
  lo que pase va a un archivo y el modelo solo ve el principio y el final).
- Reglas: ~/.codex/rules/*.rules (execpolicy). Con las aprobaciones apagadas (los lanzadores de rutas-jump
  van con --dangerously-bypass-approvals-and-sandbox), «prompt» bloquea igual que «forbidden».
- Skills: ~/.codex/skills (hasta el 2026-10-20, ~/.agents/skills: ver dir_skills). Sigue los symlinks y busca
  también en las subcarpetas.

config.toml lo editan Codex y el usuario: aquí solo se fijan las claves de `gestionadas()`, fusionando por el
significado (con tomllib; sin él, no se toca). Antes de escribir, el propio Codex valida el resultado.
"""

from __future__ import annotations

import copy
import json
import os
import shutil
import subprocess
import sys
import tempfile
from typing import Any, Callable, Dict, List, Optional, Tuple

from . import KIT, toml_simple
from .maquina import Maquina
from .reglas import cargar_reglas, cargar_reglas_seguro     # las mismas que el cortafuegos de agy
from .runmark import atomic_write_text
from .surface import get_surface
from .util import bonita, leer_texto, listar

Cambio = Tuple[str, str, Callable[[], None]]   # (qué, ruta, cómo aplicarlo)

ORDEN_HOOK = "~/.local/bin/agentes hook codex"
LIMITE_CONTEXTO = 40_000          # tokens; el hook ya topa en 120.000 caracteres
MAX_BYTES_DOCS = get_surface("codex").always_on_max or (256 * 1024)
ARCHIVO_REGLAS = "agentes.rules"
CABECERA_CONFIG = [
    "config.toml de Codex: lo escriben Codex (la confianza en las carpetas, los hooks confiados, el",
    "modelo…) y el usuario. «agentes sincronizar» (harness-jump) solo fija project_doc_max_bytes,",
    "project_doc_fallback_filenames, project_root_markers, features.memories y los mcp_servers de su",
    "catálogo; y sandbox_mode y sandbox_workspace_write si la máquina lo pide (sandbox_codex|apagar).",
    "Respeta todo lo demás.",
]
QUITAR = object()                 # en gestionadas(): una clave que puso una versión anterior del kit


def home_codex() -> str:
    return os.environ.get("CODEX_HOME") or os.path.expanduser("~/.codex")


def prefijo() -> str:
    return os.environ.get("AGENTES_CODEX_PREFIJO") or os.path.expanduser("~/.local/opt/codex")


def es_un_shim(ruta: str) -> bool:
    """¿Es «ruta» el shim de un kit (este u otro) y no Codex? Así el shim nunca se lanza a sí mismo."""
    return os.path.basename(os.path.realpath(ruta)) == "codex-shim"


def _ejecutable(ruta: str) -> bool:
    return os.path.isfile(ruta) and os.access(ruta, os.X_OK)


def npm_local() -> str:
    """Donde deja Codex «npm i -g @openai/codex» con el prefijo ~/.local: su enlace ~/.local/bin/codex lleva aquí, y es
    el sitio del shim (C30)."""
    return os.path.expanduser("~/.local/lib/node_modules/@openai/codex/bin/codex.js")


def _en_el_path(salvo: Optional[str] = None) -> Optional[str]:
    fuera = os.path.realpath(os.path.dirname(salvo)) if salvo else None
    for d in os.environ.get("PATH", "").split(os.pathsep):
        # Solo rutas absolutas: una entrada vacía, «.» o relativa es la carpeta actual (o una de debajo), y un «codex»
        # de ahí no cuenta nunca.
        if not os.path.isabs(d):
            continue
        if fuera and os.path.realpath(d) == fuera:
            continue
        b = os.path.join(d, "codex")
        if _ejecutable(b) and not es_un_shim(b):
            return b
    return None


def real(salvo: Optional[str] = None) -> Optional[str]:
    """El Codex de verdad, o None si no está en esta máquina: en AGENTES_CODEX_PREFIJO si se da; si no, en
    ~/.local/opt/codex, luego el de npm con el prefijo ~/.local y luego en el PATH, sin contar ningún shim
    (bin/codex-shim busca en el mismo orden). Con «salvo», el que lanzaría el shim si estuviera en esa ruta: la
    carpeta de «salvo» no cuenta en el PATH."""
    b = os.path.join(prefijo(), "bin", "codex")
    if _ejecutable(b):
        return b
    if os.environ.get("AGENTES_CODEX_PREFIJO"):
        return None
    if _ejecutable(npm_local()):
        return npm_local()
    return _en_el_path(salvo)


def version() -> Optional[str]:
    """La versión del Codex de verdad: la de su package.json de npm o, si no lo hay, la de «codex --version»."""
    b = real()
    if not b:
        return None
    # Primero, el package.json del Codex que se lanza (…/node_modules/@openai/codex/bin/codex.js). El del prefijo,
    # solo si el que se lanza es el del prefijo: si viene del PATH, uno viejo que quedara allí diría otra versión.
    candidatos: List[str] = []
    partes = os.path.realpath(b).split(os.sep)
    for i in range(len(partes) - 2):
        if partes[i:i + 3] == ["node_modules", "@openai", "codex"]:
            candidatos.append(os.sep.join(partes[:i + 3] + ["package.json"]))
    if b == os.path.join(prefijo(), "bin", "codex"):
        candidatos.append(os.path.join(prefijo(), "lib", "node_modules", "@openai", "codex", "package.json"))
    for c in candidatos:
        try:
            with open(c, encoding="utf-8") as fh:
                v = json.load(fh).get("version")
            if v:
                return v
        except (OSError, ValueError, AttributeError):
            continue
    from . import versiones
    return versiones.preguntar(b)


DIR_SKILLS_ANTES = "~/.agents/skills"     # donde las enlazaba el kit hasta el 2026-10-20


def dir_skills() -> str:
    """Las skills globales de Codex, en su carpeta: ~/.codex/skills. En ~/.agents/skills, agy abierto en ~ las
    tomaba por skills del proyecto y se le llenaba el cupo de skills (2026-10-20: dejaba fuera 22)."""
    return os.environ.get("AGENTES_CODEX_SKILLS") or os.path.join(home_codex(), "skills")


def _validar() -> bool:
    # Los tests usan un Codex de mentira que no sabe validar nada.
    return os.environ.get("AGENTES_CODEX_SIN_VALIDAR") != "1" and real() is not None


def _leer_json(ruta: str):
    try:
        with open(ruta, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def _escribir(ruta: str, texto: str, modo: int = 0o600) -> None:
    """Escritura atómica que sigue los symlinks; la primera vez que pisa algo, deja «.antes-agentes»."""
    real_ = os.path.realpath(ruta)
    os.makedirs(os.path.dirname(real_), exist_ok=True)
    if os.path.exists(real_) and not os.path.exists(real_ + ".antes-agentes"):
        shutil.copy2(real_, real_ + ".antes-agentes")
    modo_final = os.stat(real_).st_mode & 0o777 if os.path.exists(real_) else modo
    atomic_write_text(real_, texto, mode=modo_final)


def _escribir_json(ruta: str, datos) -> None:
    _escribir(ruta, json.dumps(datos, indent=2, ensure_ascii=False) + "\n")


def _falla(mensaje: str) -> Callable[[], None]:
    def aplicar():
        raise RuntimeError(mensaje)
    return aplicar


# ---------------------------------------------------------------------- config.toml

def marcadores(mapa) -> List[str]:
    """«.git» más «<memoria>/MEMORY.md» de cada proyecto: así la raíz de Codex es la de la Unidad."""
    rels = {mapa.memoria_defecto} | {(v or {}).get("memoria") for v in mapa.por_proyecto.values()}
    return [".git"] + sorted(f"{r.strip('/')}/MEMORY.md" for r in rels if r and not r.startswith("@"))


def _mcp_gestionados() -> set:
    return set((_leer_json(os.path.join(home_codex(), ".agentes-mcp.json")) or {}).get("servidores") or [])


def gestionadas(maquina: Maquina, mapa, cat: Optional[dict]) -> Dict[Tuple[str, ...], Any]:
    """Las claves que fija el kit. «cat» es el catálogo de MCP ya leído (mcp.catalogo): con None no se
    tocan los mcp_servers."""
    from . import mcp
    g: Dict[Tuple[str, ...], Any] = {
        ("project_doc_max_bytes",): MAX_BYTES_DOCS,
        ("project_doc_fallback_filenames",): ["CLAUDE.md"],
        ("project_root_markers",): marcadores(mapa),
        ("features", "memories"): False,     # la memoria es la del protocolo
    }
    if maquina.apaga_sandbox_codex:
        # Sin sandbox (ver arriba), solo si la máquina lo pide. Así Codex escribe la memoria del proyecto y el
        # Cerebro, fuera de la carpeta, y confía solo en cada carpeta nueva al abrirla.
        g[("sandbox_mode",)] = "danger-full-access"
        g[("sandbox_workspace_write", "writable_roots")] = QUITAR
        g[("sandbox_workspace_write", "network_access")] = True   # para gws, si se pide el sandbox a mano
    # Los MCP del catálogo, apagados (salvo los globales): el shim enciende los de cada carpeta. Sin catálogo
    # legible no se sabe qué sobra, así que se quedan como están.
    if cat is not None:
        servidores = mcp.para("codex", mcp.servidores_de(cat))
        for s in servidores:
            g[("mcp_servers", s.nombre)] = mcp.tabla_codex(s)
        for nombre in _mcp_gestionados() - {s.nombre for s in servidores}:
            g[("mcp_servers", nombre)] = QUITAR
    return g


_FALTA = object()


def _obtener(d: Any, ruta: Tuple[str, ...]) -> Any:
    for k in ruta:
        if not isinstance(d, dict) or k not in d:
            return _FALTA
        d = d[k]
    return d


def _poner(d: Dict[str, Any], ruta: Tuple[str, ...], valor: Any) -> None:
    if valor is QUITAR:
        padre = _obtener(d, ruta[:-1]) if len(ruta) > 1 else d
        if isinstance(padre, dict):
            padre.pop(ruta[-1], None)
        return
    for k in ruta[:-1]:
        if not isinstance(d.get(k), dict):
            d[k] = {}
        d = d[k]
    d[ruta[-1]] = valor


def _al_dia(datos: Dict[str, Any], ruta: Tuple[str, ...], valor: Any) -> bool:
    actual = _obtener(datos, ruta)
    return actual is _FALTA if valor is QUITAR else actual == valor


def _leer_config(ruta: str) -> Dict[str, Any]:
    texto = leer_texto(ruta)
    return toml_simple.cargar(texto) if texto else {}


def _fusionar(datos: Dict[str, Any], g: Dict[Tuple[str, ...], Any]) -> Dict[str, Any]:
    nuevo = copy.deepcopy(datos)
    for r, v in g.items():
        _poner(nuevo, r, v)
    return nuevo


def _valida_con_codex(texto: str) -> Optional[str]:
    """Que el propio Codex cargue ese config.toml, en un CODEX_HOME aparte. Devuelve el error o None."""
    with tempfile.TemporaryDirectory(prefix="agentes-codex-") as tmp:
        with open(os.path.join(tmp, "config.toml"), "w", encoding="utf-8") as fh:
            fh.write(texto)
        entorno = dict(os.environ, CODEX_HOME=tmp)
        try:
            r = subprocess.run([real(), "features", "list"], capture_output=True, text=True, timeout=60,
                               env=entorno, stdin=subprocess.DEVNULL, cwd=tmp)
        except (OSError, subprocess.SubprocessError) as e:
            return f"no pude lanzar Codex para validarlo ({e})"
        if r.returncode != 0:
            lineas = (r.stderr or r.stdout or "").strip().splitlines()
            return lineas[-1] if lineas else f"Codex salió con {r.returncode}"
    return None


def planear_config(maquina: Maquina, mapa) -> Optional[Cambio]:
    ruta = os.path.join(home_codex(), "config.toml")
    if not toml_simple.disponible():
        return None
    try:
        datos = _leer_config(ruta)
    except ValueError as e:
        return (f"Codex: config.toml no se puede leer ({e}); arréglalo a mano", ruta,
                _falla("config.toml no se puede leer; no lo toco"))
    from . import mcp
    cat = mcp.catalogo(maquina)        # una sola lectura: con la Drive a ratos, dos podrían no coincidir
    g = gestionadas(maquina, mapa, cat)
    nuevo = _fusionar(datos, g)
    if nuevo == datos:
        return None
    claves = [".".join(r) for r, v in g.items() if not _al_dia(datos, r, v)]

    def aplicar():
        # Se vuelve a leer al aplicar: Codex puede haber escrito mientras tanto.
        actual = _leer_config(ruta)
        final = _fusionar(actual, g)
        texto = toml_simple.volcar(final, CABECERA_CONFIG)
        if toml_simple.cargar(texto) != final:
            raise RuntimeError("el config.toml nuevo no dice lo mismo que el viejo; no lo escribo")
        if _validar():
            error = _valida_con_codex(texto)
            if error:
                raise RuntimeError(f"Codex no acepta el config.toml nuevo ({error}); no lo escribo")
        _escribir(ruta, texto)
        if cat is not None:            # sin catálogo, g no trae MCP: el registro de los nuestros se queda
            mcp_nuestros = sorted(r[1] for r, v in g.items() if r[0] == "mcp_servers" and v is not QUITAR)
            _escribir_json(os.path.join(home_codex(), ".agentes-mcp.json"), {"servidores": mcp_nuestros})
    return (f"Codex: config.toml ({', '.join(claves)})", ruta, aplicar)


def planear_tsv(maquina: Maquina) -> Optional[Cambio]:
    """La tabla que lee el shim para encender los MCP de cada carpeta. Sin catálogo legible se queda como
    está (lo avisa planear_mcp_ilegible)."""
    from . import mcp
    cat = mcp.catalogo(maquina)
    if cat is None:
        return None
    ruta = mcp.ruta_tsv()
    texto = mcp.tsv_codex(mcp.servidores_de(cat), maquina.compartidas)
    if leer_texto(ruta) == texto:
        return None
    return ("Codex: qué MCP enciende el shim en cada carpeta", ruta, lambda: _escribir(ruta, texto, 0o644))


def planear_mcp_ilegible(maquina: Maquina) -> Optional[Cambio]:
    """Sin catálogo legible, ni config.toml ni la tabla del shim tocan los MCP. Si ya hay alguno nuestro, se
    avisa: así «agentes mantener» falla y se ve, en vez de dejar a Codex sin MCP como el 2026-10-20."""
    from . import mcp
    if mcp.catalogo(maquina) is not None or not _mcp_gestionados():
        return None
    return ("Codex: no puedo leer el catálogo de MCP; no toco sus mcp_servers ni la tabla del shim",
            mcp.ruta_tsv(), _falla("¿la Drive no responde?"))


# ---------------------------------------------------------------------- hooks.json

def handler() -> Dict[str, Any]:
    return {"type": "command", "command": ORDEN_HOOK, "timeout": 30,
            "statusMessage": "agentes: contexto de la carpeta", "additionalContextLimit": LIMITE_CONTEXTO}


def _es_nuestro(grupo: Any) -> bool:
    return isinstance(grupo, dict) and any(
        isinstance(h, dict) and "agentes hook codex" in (h.get("command") or "") for h in grupo.get("hooks") or [])


def planear_hooks() -> Optional[Cambio]:
    ruta = os.path.join(home_codex(), "hooks.json")
    datos = _leer_json(ruta) or {}
    deseado = {"hooks": [handler()]}       # sin matcher: también al reanudar (el hook da entonces lo corto)
    grupos = datos.setdefault("hooks", {}).setdefault("SessionStart", [])
    nuestros = [i for i, g in enumerate(grupos) if _es_nuestro(g)]
    if len(nuestros) == 1 and grupos[nuestros[0]] == deseado:
        return None
    if nuestros:                           # en su sitio: la confianza va por la posición del grupo
        grupos[nuestros[0]] = deseado
        for i in reversed(nuestros[1:]):
            del grupos[i]
    else:
        grupos.append(deseado)
    return ("Codex: hook SessionStart «agentes hook codex» en hooks.json", ruta, lambda: _escribir_json(ruta, datos))


def hook_confiado() -> Optional[bool]:
    """¿Ya se confió el hook con /hooks? None si no se puede saber (sin hook o sin tomllib)."""
    ruta_hooks = os.path.join(home_codex(), "hooks.json")
    grupos = (((_leer_json(ruta_hooks) or {}).get("hooks") or {}).get("SessionStart")) or []
    i = next((n for n, g in enumerate(grupos) if _es_nuestro(g)), None)
    if i is None or not toml_simple.disponible():
        return None
    try:
        estado = (_leer_config(os.path.join(home_codex(), "config.toml")).get("hooks") or {}).get("state") or {}
    except ValueError:
        return None
    fin = f"hooks.json:session_start:{i}:0"
    return any(k.endswith(fin) and isinstance(v, dict) and v.get("trusted_hash") for k, v in estado.items())


# ---------------------------------------------------------------------- reglas (están en reglas.py)

def _starlark(v: Any) -> str:
    return json.dumps(v, ensure_ascii=False)


def texto_reglas(reglas: Optional[List[Any]] = None) -> str:
    reglas = cargar_reglas() if reglas is None else reglas
    s = ["# GENERADO por «agentes sincronizar» (harness-jump): no lo edites aquí, se edita en el Cerebro.",
         "# Las prohibiciones del Cerebro (AGENTS.md, «Nunca») y el deny de Claude, como reglas de Codex.",
         "# Con las aprobaciones apagadas, «prompt» también bloquea. Son una red, no un muro: un comando con",
         "# redirecciones, variables o $(…) no se parte en trozos y no casa.", ""]
    for patron, decision, porque, si, no in reglas:
        s += ["prefix_rule(",
              f"    pattern = {_starlark(patron)},",
              f"    decision = {_starlark(decision)},",
              f"    justification = {_starlark(porque)},"]
        if si:
            s.append(f"    match = {_starlark(si)},")
        if no:
            s.append(f"    not_match = {_starlark(no)},")
        s += [")", ""]
    return "\n".join(s)


def _comando_prueba_reglas(reglas: List[Any]) -> Optional[Tuple[List[str], str]]:
    for buscada in ("forbidden", "prompt"):
        for patron, decision, _, si, _ in reglas:
            if decision == buscada:
                if si:
                    return si[0].split(), buscada
                return [x[0] if isinstance(x, list) else str(x) for x in patron], buscada
    return None


def _comprueba_reglas(ruta: str, reglas: Optional[List[Any]] = None) -> Optional[str]:
    """Carga las reglas con «codex execpolicy check» (valida los ejemplos) y mira que apliquen la decisión."""
    reglas = cargar_reglas() if reglas is None else reglas
    prueba = _comando_prueba_reglas(reglas)
    if prueba is None:
        return None
    muestra, esperada = prueba
    try:
        r = subprocess.run([real(), "execpolicy", "check", "--rules", ruta, "--resolve-host-executables",
                            "--", *muestra],
                           capture_output=True, text=True, timeout=60, stdin=subprocess.DEVNULL)
    except (OSError, subprocess.SubprocessError) as e:
        return f"no pude lanzar Codex ({e})"
    if r.returncode != 0:
        return ((r.stderr or r.stdout or "").strip().splitlines() or [f"salió con {r.returncode}"])[-1]
    try:
        decision = json.loads(r.stdout).get("decision")
    except ValueError:
        return "la salida de execpolicy no es JSON"
    return None if decision == esperada else f"«{' '.join(muestra)}» sale «{decision}», no «{esperada}»"


def planear_reglas(validar: bool = True, cerebro: Optional[str] = None,
                   maquina: Optional[Maquina] = None) -> Optional[Cambio]:
    if maquina is not None and (maquina.fallo_drive() or (maquina.drive and not maquina.drive_montada())):
        return None
    reglas = cargar_reglas_seguro(cerebro)
    if reglas is None:
        return None
    ruta = os.path.join(home_codex(), "rules", ARCHIVO_REGLAS)
    texto = texto_reglas(reglas)
    if leer_texto(ruta) == texto:
        return None

    def aplicar():
        if validar and _validar():
            with tempfile.TemporaryDirectory(prefix="agentes-reglas-") as tmp:
                prueba = os.path.join(tmp, ARCHIVO_REGLAS)
                with open(prueba, "w", encoding="utf-8") as fh:
                    fh.write(texto)
                error = _comprueba_reglas(prueba, reglas)
            if error:
                raise RuntimeError(f"las reglas no pasan «codex execpolicy check» ({error}); no las escribo")
        _escribir(ruta, texto, 0o644)
    return (f"Codex: reglas ({len(reglas)}) en rules/{ARCHIVO_REGLAS}", ruta, aplicar)


# ---------------------------------------------------------------------- skills

# Las que Codex recibe copiadas, no enlazadas. security-audit (modules/security-audit) avisa cuando se llega a su carpeta
# por un enlace, y su README la instala con «cp -rL». La copia se renueva cuando cambia la de Claude o cuando alguien la
# toca (por la huella del guardián, que no depende de la carpeta), y se va cuando se va la de Claude.
COPIAS = {"security-audit"}


def skills_deseadas() -> Dict[str, str]:
    """nombre → carpeta de cada skill global: las de usuario de Claude y las de sus plugins de usuario
    activos (las mismas que ve agy). Fuera las sincronizadas de claude.ai (synced/), que son de Claude."""
    from .instalar import dirs_skills_globales
    salida: Dict[str, str] = {}
    for raiz in dirs_skills_globales():
        for e in sorted(listar(raiz), key=lambda e: e.name):
            if e.name.startswith(".") or e.name == "synced":
                continue
            if os.path.isfile(os.path.join(e.path, "SKILL.md")):
                salida.setdefault(e.name, e.path)
    return salida


def _plan_skills():
    destino = dir_skills()
    gestion = os.path.join(home_codex(), ".agentes-skills.json")
    registro = _leer_json(gestion) or {}
    antes: Dict[str, str] = registro.get("enlaces") or {}
    copias_antes: Dict[str, Dict[str, str]] = registro.get("copias") or {}
    # Si el registro es de otra carpeta (sin «dir», la de antes), esos enlaces se mudan: se quitan de allí los que
    # siguen siendo nuestros (mismo destino) y aquí se crean todos.
    donde = os.path.expanduser(registro.get("dir") or DIR_SKILLS_ANTES)
    mudar: List[str] = []
    if os.path.realpath(donde) != os.path.realpath(destino):
        mudar = sorted(n for n, o in antes.items()
                       if os.path.islink(os.path.join(donde, n)) and os.readlink(os.path.join(donde, n)) == o)
        antes = {}
    from . import guardian                    # las que no pasan, y las nuevas sin escanear, no se reparten
    ya = registro.get("enlaces") or {}
    deseadas = {n: o for n, o in skills_deseadas().items() if guardian.permitida(o, n in ya or n in copias_antes)}
    crear: Dict[str, str] = {}
    copiar: Dict[str, str] = {}
    copias: Dict[str, Dict[str, str]] = {}
    ocupadas: List[str] = []
    for nombre, objetivo in deseadas.items():
        p = os.path.join(destino, nombre)
        if nombre in COPIAS:
            nuestra = nombre in copias_antes or (os.path.islink(p) and nombre in antes)
            if os.path.lexists(p) and not nuestra:
                ocupadas.append(nombre)
                continue
            try:
                h = guardian.huella(objetivo)
                al_dia = (os.path.isdir(p) and not os.path.islink(p)
                          and (copias_antes.get(nombre) or {}).get("huella") == h and guardian.huella(p) == h)
            except (guardian.Error, OSError):     # no se puede leer: la copia que hubiera se queda como está
                if nombre in copias_antes:
                    copias[nombre] = copias_antes[nombre]
                continue
            copias[nombre] = {"origen": objetivo, "huella": h}
            if not al_dia:
                copiar[nombre] = objetivo
            continue
        if os.path.islink(p):
            if os.readlink(p) == objetivo:
                continue
            if nombre in antes:
                crear[nombre] = objetivo          # nuestro, pero apunta a otro sitio
            else:
                ocupadas.append(nombre)
        elif os.path.exists(p):
            ocupadas.append(nombre)               # una skill de verdad (de «npx skills» o hecha a mano)
        else:
            crear[nombre] = objetivo
    quitar = [n for n, o in antes.items() if n not in deseadas
              and os.path.islink(os.path.join(destino, n)) and os.readlink(os.path.join(destino, n)) == o]
    quitar_copias = [n for n in copias_antes if n not in copias and os.path.isdir(os.path.join(destino, n))
                     and not os.path.islink(os.path.join(destino, n))]
    final = {n: o for n, o in deseadas.items() if n not in ocupadas and n not in COPIAS}
    return (destino, gestion, registro, antes, crear, quitar, ocupadas, final, donde, mudar, copias_antes, copiar,
            copias, quitar_copias)


def _apartar(p: str) -> None:
    """Quita una carpeta de skill (o un enlace) sin dejarla a medias: primero la aparta y después la borra."""
    if os.path.islink(p):
        os.remove(p)
    elif os.path.lexists(p):
        vieja = os.path.join(os.path.dirname(p), f".{os.path.basename(p)}.agentes-vieja")
        shutil.rmtree(vieja, ignore_errors=True)
        os.rename(p, vieja)
        shutil.rmtree(vieja, ignore_errors=True)


def planear_skills() -> Optional[Cambio]:
    (destino, gestion, registro, antes, crear, quitar, ocupadas, final, donde, mudar, copias_antes, copiar, copias,
     quitar_copias) = _plan_skills()
    if (not crear and not quitar and not mudar and not copiar and not quitar_copias and final == antes
            and copias == copias_antes and registro.get("dir") == destino):
        return None

    def aplicar():
        from . import guardian
        os.makedirs(destino, exist_ok=True)
        for nombre, objetivo in crear.items():
            p = os.path.join(destino, nombre)
            if os.path.islink(p):
                os.remove(p)
            os.symlink(objetivo, p)
        for nombre, objetivo in copiar.items():
            p = os.path.join(destino, nombre)
            nueva = os.path.join(destino, f".{nombre}.agentes-nueva")
            shutil.rmtree(nueva, ignore_errors=True)
            guardian.copiar(objetivo, nueva, raiz=objetivo)   # resuelta y sin salir de ella, como la instala el guardián
            _apartar(p)
            os.rename(nueva, p)
        for nombre in quitar:
            os.remove(os.path.join(destino, nombre))
        for nombre in quitar_copias:
            _apartar(os.path.join(destino, nombre))
        for nombre in mudar:
            os.remove(os.path.join(donde, nombre))
        _escribir_json(gestion, {"dir": destino, "enlaces": final, "copias": copias})
    extra = f"; {len(ocupadas)} ya ocupadas por otras: {', '.join(ocupadas)}" if ocupadas else ""
    extra += f"; {len(mudar)} se mudan desde {DIR_SKILLS_ANTES}" if mudar else ""
    extra += f"; copiadas, no enlazadas: {', '.join(sorted(copias))}" if copias else ""
    return (f"Codex: {len(final) + len(copias)} skills globales en {bonita(destino)} "
            f"(+{len(crear) + len(copiar)} −{len(quitar) + len(quitar_copias)}{extra})", destino, aplicar)


# ---------------------------------------------------------------------- shim

def planear_shim() -> Optional[Cambio]:
    enlace = os.path.expanduser("~/.local/bin/codex")
    destino = os.path.join(KIT, "bin", "codex-shim")
    if os.path.islink(enlace) and os.path.realpath(enlace) == os.path.realpath(destino):
        return None
    if os.path.exists(enlace) and not os.path.islink(enlace):
        return ("Codex: ~/.local/bin/codex es un archivo de verdad; no lo piso", enlace,
                _falla("~/.local/bin/codex no es un symlink: muévelo y repite"))
    # Un enlace a un Codex de verdad se cambia por el shim solo si el shim lanzaría después ese mismo Codex. Si no,
    # «codex» dejaría de arrancar (127) o cambiaría de versión sin avisar (C30).
    if os.path.islink(enlace) and _ejecutable(enlace) and not es_un_shim(enlace):
        antes = os.path.realpath(enlace)
        luego = real(salvo=enlace)
        if not luego or os.path.realpath(luego) != antes:
            instalar = f"npm i -g @openai/codex --prefix {bonita(prefijo())}"
            if luego:
                por_que = f"lleva a {bonita(antes)}, y el shim lanzaría otro: {bonita(luego)}"
            else:
                por_que = f"lleva a {bonita(antes)}, y el shim no lanzaría ningún Codex"
            return ("Codex: ~/.local/bin/codex lleva a un Codex que el shim no lanzaría; no lo piso", enlace,
                    _falla(f"~/.local/bin/codex {por_que}. Instala Codex con «{instalar}», o deja en el PATH el "
                           "que quieras, y repite"))

    def aplicar():
        os.makedirs(os.path.dirname(enlace), exist_ok=True)
        if os.path.islink(enlace):
            os.remove(enlace)
        os.symlink(destino, enlace)
    return ("Codex: «codex» → el shim del kit (bin/codex-shim)", enlace, aplicar)


# ---------------------------------------------------------------------- todo junto

def planear(maquina: Maquina) -> List[Cambio]:
    """Lo que falta para que Codex trabaje como los otros dos. Nada si Codex no está instalado aquí."""
    if not real():
        return []
    from .proyectos import Mapa
    mapa = Mapa(maquina)
    return [c for c in (planear_shim(), planear_config(maquina, mapa), planear_tsv(maquina),
                        planear_mcp_ilegible(maquina), planear_hooks(),
                        planear_reglas(cerebro=maquina.cerebro, maquina=maquina), planear_skills()) if c]


def sin_tomllib() -> Optional[str]:
    """El aviso de que el kit no gestiona config.toml en este Python (sin tomllib, antes de 3.11), o None."""
    if toml_simple.disponible():
        return None
    return (f"Python {sys.version.split()[0]} no trae tomllib: el kit no gestiona ~/.codex/config.toml "
            "(sandbox_codex, project_doc_max_bytes ni los MCP de Codex); usa Python 3.11 o más")


def estado(maquina: Maquina) -> Dict[str, Optional[bool]]:
    """¿Está al día cada parte? None en «config» si este Python no puede leer el config.toml (no se sabe)."""
    from .proyectos import Mapa
    mapa = Mapa(maquina)
    config = (planear_config(maquina, mapa) is None) if toml_simple.disponible() else None
    return {"shim": planear_shim() is None, "config": config,
            "mcp": planear_tsv(maquina) is None, "hook": planear_hooks() is None,
            "reglas": planear_reglas(validar=False, cerebro=maquina.cerebro, maquina=maquina) is None,
            "skills": planear_skills() is None}
