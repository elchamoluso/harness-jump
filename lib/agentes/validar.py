"""Static deep validator for hooks, skills, scripts, and declarative subagents.

Inspired by the ideas of Google Research's harness2 (`harness2/core/tree.py`); no code taken from it:
validates `hooks.json` schemas and PascalCase event names against `SurfaceSpec`, checks `SKILL.md`
frontmatter and autotrigger coverage, compiles Python scripts in-memory without writing
`__pycache__` (safe on 9p Drive mounts), verifies local script/file references, and enforces the
declarative `sub_agents/<name>/AGENT.md` contract.
"""

from __future__ import annotations

import json
import os
import re
import urllib.parse
from dataclasses import dataclass, field
from typing import Any, Dict, Iterable, List, Optional, Set, Tuple

from . import runmark, secretos, surface
from .surface import SurfaceSpec
from .util import leer_texto, listar, real

MODOS_SUBAGENTE = frozenset({"subagent", "primary", "all"})
_PASCAL_CASE = re.compile(r"^[A-Z][A-Za-z0-9]*$")
_FRONT_RE = re.compile(r"^---\r?\n(.*?)\r?\n---(?:\r?\n(.*))?$", re.DOTALL)
_FRONT_VACIO_RE = re.compile(r"^---\r?\n---(?:\r?\n(.*))?$", re.DOTALL)
_BLOQUE_CODIGO = re.compile(r"```.*?```", re.DOTALL)
_ENLACE_MD = re.compile(r"\[[^\]\n]*\]\((<[^>\n]+>|[^)\s\n]+)(?:\s+\"[^\"\n]*\")?\)")
_BACKTICK_RE = re.compile(r"`([^`\n]+)`")
_ESQUEMA_URL = re.compile(r"^[a-z][a-z0-9+.-]*:", re.IGNORECASE)
_EXT_SCRIPT = (".py", ".sh", ".mjs", ".js", ".ts")
_SALTAR_DIRS = frozenset({"__pycache__", ".git", ".venv", "venv", "node_modules"})
_SKILL_DIR_SURFACE = {
    ".claude/skills": "claude",
    ".gemini/skills": "agy",
    ".codex/skills": "codex",
}
_SKILL_DIRS_CANDIDATOS = (".claude/skills", "skills", ".gemini/skills", ".codex/skills")


@dataclass
class Problema:
    """Single validation finding (error or warning)."""

    nivel: str          # "error" | "aviso"
    codigo: str
    ruta: str
    mensaje: str
    superficie: str = ""


@dataclass
class SubagenteSpec:
    """Metadata extracted from `sub_agents/<nombre>/AGENT.md`."""

    nombre: str
    description: str
    mode: str
    ruta: str
    carpeta: str


@dataclass
class ResultadoValidacion:
    """Aggregated validation output for a harness/project root."""

    raiz: str
    problemas: List[Problema] = field(default_factory=list)
    skills: int = 0
    subagentes: int = 0
    hooks: int = 0

    @property
    def errores(self) -> List[Problema]:
        return [p for p in self.problemas if p.nivel == "error"]

    @property
    def avisos(self) -> List[Problema]:
        return [p for p in self.problemas if p.nivel == "aviso"]

    @property
    def ok(self) -> bool:
        return not any(p.nivel == "error" for p in self.problemas)

    def a_json(self) -> Dict[str, Any]:
        return {
            "raiz": self.raiz,
            "ok": self.ok,
            "skills": self.skills,
            "subagentes": self.subagentes,
            "hooks": self.hooks,
            "errores": len(self.errores),
            "avisos": len(self.avisos),
            "problemas": [p.__dict__ for p in self.problemas],
        }


def parse_frontmatter(texto: str) -> Tuple[Optional[Dict[str, str]], str]:
    """Parse YAML-style frontmatter and return `(fields, body)` or `(None, texto)` if absent."""
    if not texto:
        return None, ""
    m_vacio = _FRONT_VACIO_RE.match(texto)
    if m_vacio:
        return {}, m_vacio.group(1) or ""
    m = _FRONT_RE.match(texto)
    if not m:
        return None, texto
    cabecera, cuerpo = m.group(1), m.group(2) or ""
    datos: Dict[str, str] = {}
    lines = cabecera.splitlines()
    i = 0
    while i < len(lines):
        raw = lines[i]
        stripped = raw.strip()
        if not stripped or stripped.startswith("#"):
            i += 1
            continue
        # Only parse top-level keys (no leading indentation) as primary fields
        if raw[:1].isspace():
            i += 1
            continue
        mm = re.match(r"^([A-Za-z0-9_-]+):\s*(.*)$", raw)
        if not mm:
            i += 1
            continue
        clave = mm.group(1).strip()
        valor = mm.group(2).strip()
        if valor in ("|", ">", "|-", ">-"):
            bloque: List[str] = []
            i += 1
            while i < len(lines) and (lines[i].startswith((" ", "\t")) or not lines[i].strip()):
                bloque.append(lines[i].strip())
                i += 1
            datos[clave] = " ".join(x for x in bloque if x).strip()
            continue
        if len(valor) >= 2 and ((valor[0] == valor[-1] == '"') or (valor[0] == valor[-1] == "'")):
            valor = valor[1:-1]
        datos[clave] = valor
        i += 1
    return datos, cuerpo


def _validar_entradas_hook(
    entradas: Any,
    evento: str,
    ruta_json: str,
    spec_name: str,
) -> List[Problema]:
    problemas: List[Problema] = []
    if not isinstance(entradas, list):
        return [Problema("error", "hook_estructura_invalida", ruta_json,
                         f"evento «{evento}» debe mapear a una lista", spec_name)]
    for item in entradas:
        if not isinstance(item, dict):
            problemas.append(Problema("error", "hook_estructura_invalida", ruta_json,
                                      f"entrada en «{evento}» debe ser un objeto JSON", spec_name))
            continue
        hooks_list = item.get("hooks") if isinstance(item.get("hooks"), list) else [item]
        for h in hooks_list:
            if not isinstance(h, dict):
                problemas.append(Problema("error", "hook_estructura_invalida", ruta_json,
                                          f"handler en «{evento}» debe ser un objeto JSON", spec_name))
                continue
            htype = h.get("type", "command")
            if htype == "command":
                cmd = h.get("command")
                if not isinstance(cmd, str) or not cmd.strip():
                    problemas.append(Problema("error", "hook_command_vacio", ruta_json,
                                              f"hook en «{evento}» sin «command» válido", spec_name))
            if "timeout" in h:
                t = h["timeout"]
                if isinstance(t, bool) or not isinstance(t, (int, float)) or t <= 0:
                    problemas.append(Problema("error", "hook_timeout_invalido", ruta_json,
                                              f"timeout inválido ({t!r}) en «{evento}»", spec_name))
    return problemas


def _validar_mapa_eventos(
    mapa_eventos: Any,
    ruta_json: str,
    spec: SurfaceSpec,
) -> List[Problema]:
    if not isinstance(mapa_eventos, dict):
        return [Problema("error", "hook_estructura_invalida", ruta_json,
                         "el bloque de eventos debe ser un objeto JSON", spec.name)]
    problemas: List[Problema] = []
    for evento, entradas in mapa_eventos.items():
        if not _PASCAL_CASE.match(str(evento)):
            problemas.append(Problema("error", "hook_evento_invalido", ruta_json,
                                      f"evento «{evento}» no está en PascalCase", spec.name))
        elif spec.hook_events and evento not in spec.hook_events:
            problemas.append(Problema("aviso", "hook_evento_desconocido", ruta_json,
                                      f"evento «{evento}» no reconocido en superficie «{spec.name}»", spec.name))
        problemas.extend(_validar_entradas_hook(entradas, str(evento), ruta_json, spec.name))
    return problemas


def check_hooks(ruta_json: str, spec: SurfaceSpec) -> List[Problema]:
    """Validate a hooks configuration JSON file against `spec`."""
    if not os.path.isfile(ruta_json):
        return []
    if spec.hooks_file is None:
        return [Problema("aviso", "hook_no_soportado", ruta_json,
                         f"la superficie «{spec.name}» no soporta archivos de hooks", spec.name)]
    texto = leer_texto(ruta_json)
    if texto is None:
        return [Problema("error", "hook_ilegible", ruta_json, "no se puede leer el archivo", spec.name)]
    try:
        datos = json.loads(texto)
    except ValueError as err:
        return [Problema("error", "hook_json_invalido", ruta_json, f"JSON inválido: {err}", spec.name)]
    if not isinstance(datos, dict):
        return [Problema("error", "hook_estructura_invalida", ruta_json,
                         "la raíz del archivo de hooks debe ser un objeto JSON", spec.name)]

    if spec.name in ("claude", "codex"):
        if "hooks" not in datos:
            return []
        return _validar_mapa_eventos(datos["hooks"], ruta_json, spec)

    if spec.name == "agy":
        problemas: List[Problema] = []
        for grupo, contenido in datos.items():
            if isinstance(contenido, dict):
                problemas.extend(_validar_mapa_eventos(contenido, ruta_json, spec))
            else:
                problemas.append(Problema("error", "hook_estructura_invalida", ruta_json,
                                          f"el grupo «{grupo}» debe ser un objeto de eventos", spec.name))
        return problemas

    if "hooks" in datos:
        return _validar_mapa_eventos(datos["hooks"], ruta_json, spec)
    return []


def _py_compiles(carpeta: str) -> List[Problema]:
    """Compile all `*.py` files under `carpeta` in-memory without writing `__pycache__`."""
    problemas: List[Problema] = []
    if not os.path.isdir(carpeta):
        return problemas
    for root, dirs, files in os.walk(carpeta):
        dirs[:] = sorted(d for d in dirs if d not in _SALTAR_DIRS)
        for fname in sorted(files):
            if not fname.endswith(".py"):
                continue
            ruta = os.path.join(root, fname)
            src = leer_texto(ruta)
            if src is None:
                problemas.append(Problema("error", "py_ilegible", ruta, "no se puede leer el script Python"))
                continue
            try:
                compile(src, ruta, "exec")
            except (SyntaxError, ValueError) as err:
                linea = getattr(err, "lineno", None)
                loc = f"línea {linea}: " if linea else ""
                msg = getattr(err, "msg", str(err))
                problemas.append(Problema("error", "py_syntax_error", ruta, f"{loc}{msg}"))
    return problemas


def _extraer_refs_locales(texto: str) -> List[Tuple[str, bool]]:
    """Extract `(raw_ref, from_markdown_link)` local candidates outside fenced code blocks."""
    sin_codigo = _BLOQUE_CODIGO.sub("", texto or "")
    refs: List[Tuple[str, bool]] = []
    for m in _ENLACE_MD.finditer(sin_codigo):
        destino = m.group(1).strip("<>")
        refs.append((destino, True))
    for m in _BACKTICK_RE.finditer(sin_codigo):
        token = m.group(1).strip()
        if not token or any(ch.isspace() for ch in token):
            continue
        if token.startswith(("./", "../", "scripts/", "bin/")) or (
            "/" not in token and token.endswith((".py", ".sh"))
        ):
            refs.append((token, False))
    return refs


def _es_ref_local_comprobable(ref: str, es_enlace_md: bool) -> bool:
    if not ref or ref.startswith("#") or _ESQUEMA_URL.match(ref):
        return False
    if any(ch in ref for ch in ("<", ">", "{", "}", "*", "$")):
        return False
    if ref.startswith(("~/", "$HOME")):
        return False
    if ref.startswith("/") and not es_enlace_md:
        return False
    return True


def _check_script_refs(md_path: str, base_dir: str) -> List[Problema]:
    """Verify relative script and local file references in `md_path` stay inside `base_dir` and exist."""
    texto = leer_texto(md_path)
    if texto is None:
        return []
    problemas: List[Problema] = []
    vistos: Set[str] = set()
    base_real = real(base_dir)
    for raw, es_md in _extraer_refs_locales(texto):
        if not _es_ref_local_comprobable(raw, es_md):
            continue
        limpia = urllib.parse.unquote(raw.split("#", 1)[0].split("?", 1)[0]).strip()
        if not limpia or limpia in vistos:
            continue
        vistos.add(limpia)
        try:
            rel = surface.normalize_rel(limpia)
        except ValueError:
            problemas.append(Problema("error", "script_ref_escape", md_path,
                                      f"referencia fuera de la carpeta: «{limpia}»"))
            continue
        if not rel:
            continue
        objetivo = os.path.join(base_dir, rel)
        if not os.path.exists(objetivo):
            problemas.append(Problema("error", "script_ref_rota", md_path,
                                      f"referencia inexistente: «{rel}»"))
            continue
        obj_real = real(objetivo)
        if not (obj_real == base_real or obj_real.startswith(base_real.rstrip(os.sep) + os.sep)):
            problemas.append(Problema("error", "script_ref_escape", md_path,
                                      f"symlink escapa de la carpeta: «{rel}»"))
    return problemas


def autotrigger(nombre: str, fm: Dict[str, str], always_on_text: str = "") -> bool:
    """Return True if a skill has a usable description/trigger or is referenced in always-on rules."""
    if len((fm.get("description") or "").strip()) >= 15:
        return True
    if (fm.get("triggers") or "").strip() or (fm.get("when") or "").strip():
        return True
    if nombre and always_on_text and nombre.lower() in always_on_text.lower():
        return True
    return False


def check_skills(skills_dir: str, spec: SurfaceSpec, always_on_text: str = "") -> Tuple[List[Problema], int]:
    """Validate all `<skills_dir>/*/SKILL.md` entries against `spec`."""
    if not os.path.isdir(skills_dir):
        return [], 0
    problemas: List[Problema] = []
    cuenta = 0
    for e in sorted(listar(skills_dir), key=lambda x: x.name):
        if not e.is_dir() or e.name.startswith((".", "_")) or e.name == "synced":
            continue
        skill_md = os.path.join(e.path, "SKILL.md")
        if not os.path.isfile(skill_md):
            if listar(e.path):
                problemas.append(Problema("aviso", "skill_sin_md", e.path,
                                          "carpeta de skill sin SKILL.md", spec.name))
            continue
        cuenta += 1
        texto = leer_texto(skill_md) or ""
        fm, _ = parse_frontmatter(texto)
        if fm is None:
            problemas.append(Problema("error", "skill_sin_frontmatter", skill_md,
                                      "SKILL.md sin frontmatter YAML (---)", spec.name))
            fm = {}
        else:
            nombre = (fm.get("name") or "").strip()
            if spec.skill_name_rule == "must_match":
                if not nombre:
                    problemas.append(Problema("error", "skill_nombre_faltante", skill_md,
                                              f"falta «name: {e.name}» en el frontmatter", spec.name))
                elif nombre != e.name:
                    problemas.append(Problema("error", "skill_nombre_distinto", skill_md,
                                              f"«name: {nombre}» no coincide con la carpeta «{e.name}»", spec.name))
            elif nombre and nombre != e.name:
                problemas.append(Problema("aviso", "skill_nombre_distinto", skill_md,
                                          f"«name: {nombre}» difiere de la carpeta «{e.name}»", spec.name))

            desc = (fm.get("description") or "").strip()
            if not desc:
                problemas.append(Problema("aviso", "skill_sin_descripcion", skill_md,
                                          "falta «description:» útil para activar la skill", spec.name))
            if not autotrigger(e.name, fm, always_on_text):
                problemas.append(Problema("aviso", "skill_sin_trigger", skill_md,
                                          "skill sin trigger claro (descripción corta y sin mención en AGENTS.md)",
                                          spec.name))

        for p in _py_compiles(e.path) + _check_script_refs(skill_md, e.path):
            p.superficie = spec.name
            problemas.append(p)
    return problemas, cuenta


def descubrir_subagentes(raiz: str) -> List[SubagenteSpec]:
    """Return all declarative `sub_agents/<nombre>/AGENT.md` specs under `raiz`."""
    base = os.path.join(raiz, "sub_agents")
    if not os.path.isdir(base):
        return []
    salida: List[SubagenteSpec] = []
    for e in sorted(listar(base), key=lambda x: x.name):
        if not e.is_dir() or e.name.startswith((".", "_")):
            continue
        agent_md = os.path.join(e.path, "AGENT.md")
        if not os.path.isfile(agent_md):
            continue
        fm, _ = parse_frontmatter(leer_texto(agent_md) or "")
        fm = fm or {}
        salida.append(
            SubagenteSpec(
                nombre=(fm.get("name") or e.name).strip() or e.name,
                description=(fm.get("description") or "").strip(),
                mode=(fm.get("mode") or "").strip(),
                ruta=agent_md,
                carpeta=e.path,
            )
        )
    return salida


def check_subagents(subagents_dir: str, spec: SurfaceSpec) -> Tuple[List[Problema], int]:
    """Validate declarative `sub_agents/<nombre>/AGENT.md` definitions against `spec`."""
    if not os.path.isdir(subagents_dir):
        return [], 0
    problemas: List[Problema] = []
    cuenta = 0
    for e in sorted(listar(subagents_dir), key=lambda x: x.name):
        if not e.is_dir() or e.name.startswith((".", "_")):
            continue
        cuenta += 1
        agent_md = os.path.join(e.path, "AGENT.md")
        if not os.path.isfile(agent_md):
            problemas.append(Problema("error", "subagente_sin_agent_md", e.path,
                                      "subagente sin AGENT.md", spec.name))
            continue
        texto = leer_texto(agent_md) or ""
        fm, cuerpo = parse_frontmatter(texto)
        if fm is None:
            problemas.append(Problema("error", "subagente_sin_frontmatter", agent_md,
                                      "AGENT.md sin frontmatter YAML (---)", spec.name))
            fm = {}
        else:
            nombre = (fm.get("name") or "").strip()
            if nombre and nombre != e.name:
                problemas.append(Problema("error", "subagente_nombre_distinto", agent_md,
                                          f"«name: {nombre}» no coincide con la carpeta «{e.name}»", spec.name))
            desc = (fm.get("description") or "").strip()
            if not desc:
                problemas.append(Problema("error", "subagente_sin_descripcion", agent_md,
                                          "falta «description:» obligatoria en AGENT.md", spec.name))
            modo = (fm.get("mode") or "").strip()
            if spec.subagent_requires_mode and not modo:
                problemas.append(Problema("error", "subagente_sin_mode", agent_md,
                                          f"la superficie «{spec.name}» exige «mode:» (subagent|primary|all)",
                                          spec.name))
            elif modo and modo not in MODOS_SUBAGENTE:
                problemas.append(Problema("error", "subagente_mode_invalido", agent_md,
                                          f"«mode: {modo}» inválido (esperado: {', '.join(sorted(MODOS_SUBAGENTE))})",
                                          spec.name))
        if not cuerpo.strip():
            problemas.append(Problema("error", "subagente_sin_cuerpo", agent_md,
                                      "AGENT.md sin instrucciones en el cuerpo", spec.name))
        for p in _py_compiles(e.path) + _check_script_refs(agent_md, e.path):
            p.superficie = spec.name
            problemas.append(p)
    return problemas, cuenta


# Lo que el harness carga en los agentes o guarda como memoria: ahí no puede haber un secreto.
_DIRS_SECRETOS = ("memoria", "memory", ".claude/memory", "sub_agents", "maquinas") + _SKILL_DIRS_CANDIDATOS
# La configuración del Cerebro: mcp.json es donde más fácil acaba un token o una cabecera Bearer.
_CONFIG_SECRETOS = tuple(f"{n}{ext}" for n in ("mcp", "rules", "proyectos", "projects")
                         for ext in (".json", ".example.json"))
_EXT_SECRETOS = (".md", ".json", ".jsonl", ".txt", ".toml", ".yaml", ".yml", ".sh", ".py", ".env", ".conf", ".cfg", ".ini")
_TOPE_ARCHIVOS_SECRETOS = 2000
_TOPE_CARPETAS_CASCADA = 5000
_TOPE_BYTES_SECRETOS = 512 * 1024


def _archivos_del_harness(raiz: str, extra: Iterable[str] = ()) -> List[str]:
    """Los AGENTS.md y CLAUDE.md de todo el árbol, la configuración (mcp.json, rules.json, proyectos.json), los hooks,
    y los archivos de texto de la memoria, las fichas de las máquinas, las skills y los subagentes. Con un tope que
    corta todos los recorridos: en una Drive montada, cada primera lectura cuesta. Lo que siempre se carga va antes."""
    # Solo los que existen cuentan para el tope.
    archivos = [a for a in [os.path.join(raiz, f) for f in ("AGENTS.md", "CLAUDE.md") + _CONFIG_SECRETOS] + list(extra)
                if os.path.isfile(a)]

    def lleno() -> bool:
        return len(archivos) >= _TOPE_ARCHIVOS_SECRETOS

    vistas = 0
    for dirpath, dirnames, filenames in os.walk(raiz, followlinks=False):
        if lleno() or vistas >= _TOPE_CARPETAS_CASCADA:
            break
        dirnames[:] = sorted(d for d in dirnames if d not in _SALTAR_DIRS and not d.startswith((".", "_")))
        vistas += 1
        if dirpath != raiz:
            archivos += [os.path.join(dirpath, f) for f in ("AGENTS.md", "CLAUDE.md") if f in filenames]
    for rel in _DIRS_SECRETOS:
        base = os.path.join(raiz, rel)
        if lleno():
            break
        if not os.path.isdir(base) or os.path.islink(base):
            continue
        for dirpath, dirnames, filenames in os.walk(base, followlinks=False):
            dirnames[:] = sorted(d for d in dirnames if d not in _SALTAR_DIRS and not d.startswith("."))
            archivos += [os.path.join(dirpath, fn) for fn in sorted(filenames) if fn.lower().endswith(_EXT_SECRETOS)]
            if lleno():
                break
    vistos: Set[str] = set()
    salida: List[str] = []
    for a in archivos[:_TOPE_ARCHIVOS_SECRETOS]:
        r = real(a)
        if r not in vistos and os.path.isfile(a) and not os.path.islink(a):
            vistos.add(r)
            salida.append(a)
    return salida


def check_secretos(raiz: str, extra: Iterable[str] = ()) -> List[Problema]:
    """Un aviso por archivo del harness que parece llevar un secreto (sin repetir el secreto en el mensaje)."""
    problemas: List[Problema] = []
    for ruta in _archivos_del_harness(raiz, extra):
        try:
            if os.path.getsize(ruta) > _TOPE_BYTES_SECRETOS:
                continue
        except OSError:
            continue
        hallados = secretos.buscar(leer_texto(ruta) or "")
        if hallados:
            problemas.append(Problema("aviso", "secreto_en_archivo", ruta,
                                      f"parece haber un secreto: {secretos.resumen(hallados)}. Sácalo del harness, "
                                      "guárdalo en un gestor de secretos y cámbialo"))
    return problemas


def _agents_del_arbol(raiz: str) -> List[Tuple[str, int]]:
    """(carpeta relativa, bytes de su AGENTS.md) de cada AGENTS.md del árbol, de arriba abajo. Solo stat: en una Drive
    montada, listar es barato y leer no."""
    salida: List[Tuple[str, int]] = []
    vistas = 0
    for dirpath, dirnames, filenames in os.walk(raiz, followlinks=False):
        dirnames[:] = sorted(d for d in dirnames if d not in _SALTAR_DIRS and not d.startswith((".", "_")))
        vistas += 1
        if "AGENTS.md" in filenames:
            try:
                salida.append((os.path.relpath(dirpath, raiz), os.path.getsize(os.path.join(dirpath, "AGENTS.md"))))
            except OSError:
                pass
        if vistas >= _TOPE_CARPETAS_CASCADA:
            break
    return salida


def _cascadas(agents: List[Tuple[str, int]]) -> Dict[str, int]:
    """Lo que suman los AGENTS.md de la raíz hasta cada carpeta que tiene uno: lo que Codex carga allí."""
    tamanos = dict(agents)
    salida: Dict[str, int] = {}
    for rel, _ in agents:
        partes = [] if rel == "." else rel.split(os.sep)
        salida[rel] = sum(tamanos.get(os.path.join(*partes[:i]) if i else ".", 0) for i in range(len(partes) + 1))
    return salida


def check_always_on(raiz: str, specs: List[SurfaceSpec]) -> List[Problema]:
    """Que ningún CLI corte en silencio las reglas que carga siempre, y que no haya un AGENTS.md vacío."""
    problemas: List[Problema] = []
    agents = _agents_del_arbol(raiz)
    cascadas = _cascadas(agents)
    for rel, n in agents:
        ruta = os.path.join(raiz, rel, "AGENTS.md") if rel != "." else os.path.join(raiz, "AGENTS.md")
        nivel = "error" if rel == "." else "aviso"
        if n < 512:
            texto = leer_texto(ruta)
            if texto is None:
                problemas.append(Problema(nivel, "agents_ilegible", ruta,
                                          "AGENTS.md no se puede leer: los agentes tampoco recibirán sus reglas. Mira "
                                          "sus permisos"))
            elif not texto.strip():
                problemas.append(Problema(nivel, "agents_vacio", ruta,
                                          "AGENTS.md vacío: los agentes no reciben ninguna regla de aquí"))
        for spec in specs:
            if not spec.always_on_max or "AGENTS.md" not in spec.always_on:
                continue
            if spec.always_on_cascade:
                total = cascadas[rel]
                que = f"los AGENTS.md de la raíz hasta aquí suman {total:,} bytes"
            else:
                total = n
                que = f"este AGENTS.md tiene {total:,} bytes"
            if total > spec.always_on_max:
                problemas.append(Problema("error", "tope_superado", ruta,
                                          f"{que}: {spec.name} corta a partir de {spec.always_on_max:,} "
                                          f"({spec.always_on_cap_reason})", spec.name))
            elif spec.always_on_default_max and total > spec.always_on_default_max:
                problemas.append(Problema("aviso", "tope_por_defecto", ruta,
                                          f"{que}: {spec.name} corta a partir de {spec.always_on_default_max:,} si no se "
                                          f"sube su tope («agentes sincronizar» lo sube a {spec.always_on_max:,})",
                                          spec.name))
    return problemas


INICIO_SKILLS = "<!-- agentes:skills -->"
FIN_SKILLS = "<!-- /agentes:skills -->"


def _skills_sin_trigger(raiz: str, specs: List[SurfaceSpec]) -> List[Tuple[str, str, str]]:
    """(nombre, ruta relativa del SKILL.md, descripción) de cada skill que validar marca con skill_sin_trigger."""
    res = validar_arbol(raiz, surfaces=[s.name for s in specs])
    salida: List[Tuple[str, str, str]] = []
    vistos: Set[str] = set()
    for p in res.problemas:
        if p.codigo != "skill_sin_trigger" or p.ruta in vistos:
            continue
        vistos.add(p.ruta)
        fm, _ = parse_frontmatter(leer_texto(p.ruta) or "")
        nombre = os.path.basename(os.path.dirname(p.ruta))
        salida.append((nombre, os.path.relpath(p.ruta, raiz), ((fm or {}).get("description") or "").strip()))
    return salida


def arreglar_triggers(raiz: str, surfaces: Optional[Iterable[str]] = None) -> Tuple[Optional[str], str]:
    """El AGENTS.md de la raíz con una línea para cada skill sin disparador claro, en un bloque propio
    (<!-- agentes:skills -->). Devuelve (texto nuevo, diff); texto None si no hay nada que hacer o si no cabe.
    No escribe: lo hace quien lo llama, después de enseñar el diff."""
    import difflib
    specs = _specs_para(surfaces)
    faltan = _skills_sin_trigger(raiz, specs)
    if not faltan:
        return None, ""
    ruta = os.path.join(raiz, "AGENTS.md")
    actual = leer_texto(ruta) or ""
    marcas = (actual.count(INICIO_SKILLS), actual.count(FIN_SKILLS))
    if marcas not in ((0, 0), (1, 1)) or (marcas == (1, 1) and actual.index(FIN_SKILLS) < actual.index(INICIO_SKILLS)):
        # Editado a mano: el bloque no se sabe dónde empieza o acaba. Mejor no tocarlo que romper el AGENTS.md.
        return None, (f"los marcadores {INICIO_SKILLS} y {FIN_SKILLS} de AGENTS.md están descolocados (tiene que haber "
                      f"uno de cada, y el de apertura antes): arréglalos a mano y vuelve a lanzarlo")
    lineas_nuevas = [f"- `{n}` ({r}): {d or 'sin descripción; di en su SKILL.md cuándo usarla'}" for n, r, d in faltan]
    if marcas == (1, 1):
        antes, resto = actual.split(INICIO_SKILLS, 1)
        dentro, despues = resto.split(FIN_SKILLS, 1)
        dentro = dentro.rstrip("\n") + "\n" + "\n".join(lineas_nuevas) + "\n"
        nuevo = antes + INICIO_SKILLS + dentro + FIN_SKILLS + despues
    else:
        bloque = (f"{INICIO_SKILLS}\n## Skills de este árbol\n\nÁbrelas cuando la tarea encaje con lo que dicen:\n\n"
                  + "\n".join(lineas_nuevas) + f"\n{FIN_SKILLS}\n")
        nuevo = (actual.rstrip("\n") + "\n\n" if actual.strip() else "") + bloque
    diff = "".join(difflib.unified_diff(actual.splitlines(True), nuevo.splitlines(True), "AGENTS.md", "AGENTS.md"))
    bytes_nuevos = len(nuevo.encode("utf-8"))
    crece = bytes_nuevos - len(actual.encode("utf-8"))
    # El de la raíz está en todas las cascadas: la más larga crece lo mismo que él.
    cascada = max(list(_cascadas(_agents_del_arbol(raiz)).values()) + [0]) + crece
    for spec in specs:
        if not spec.always_on_max or "AGENTS.md" not in spec.always_on:
            continue
        if spec.always_on_cascade:
            total, que = cascada, f"la cascada de AGENTS.md más larga pasaría a {cascada:,} bytes"
        else:
            total, que = bytes_nuevos, f"AGENTS.md pasaría a {bytes_nuevos:,} bytes"
        if total > spec.always_on_max:
            return None, (f"no cabe: {que} y {spec.name} corta a partir de {spec.always_on_max:,}. Acorta las reglas "
                          f"o mejora la descripción de esas skills\n" + diff)
    return nuevo, diff


def escribir_triggers(raiz: str, nuevo: str) -> str:
    ruta = os.path.join(raiz, "AGENTS.md")
    runmark.atomic_write_text(ruta, nuevo)
    return ruta


def _specs_para(surfaces: Optional[Iterable[str]]) -> List[SurfaceSpec]:
    if not surfaces:
        return [surface.get_surface(n) for n in surface.ACTIVE_CLI_SURFACES]
    nombres = list(surfaces)
    if "all" in nombres:
        return surface.list_surfaces()
    return [surface.get_surface(n) for n in nombres]


def validar_arbol(ruta: str, surfaces: Optional[Iterable[str]] = None) -> ResultadoValidacion:
    """Validate skills, declarative subagents, and hooks inside a project/harness tree."""
    raiz = os.path.abspath(os.path.expanduser(ruta))
    specs = _specs_para(surfaces)
    res = ResultadoValidacion(raiz=raiz)

    always_on_parts = [leer_texto(os.path.join(raiz, f)) or "" for f in ("AGENTS.md", "CLAUDE.md")]
    always_on_text = "\n".join(p for p in always_on_parts if p)

    # (carpeta, superficie dueña o None si es de todas, carpeta real). Una carpeta enlazada a otra (.gemini/skills ->
    # .claude/skills) sigue siendo de su superficie: se quitan las repetidas por carpeta real y dueña, no solo por
    # carpeta real (C9).
    vistos_skills: Set[Tuple[str, Optional[str]]] = set()
    skills_dirs: List[Tuple[str, Optional[str], str]] = []
    for rel in _SKILL_DIRS_CANDIDATOS:
        cand = os.path.join(raiz, rel)
        if os.path.isdir(cand):
            rc = real(cand)
            owner = _SKILL_DIR_SURFACE.get(rel)
            if (rc, owner) not in vistos_skills:
                vistos_skills.add((rc, owner))
                skills_dirs.append((cand, owner, rc))

    sub_dir = os.path.join(raiz, "sub_agents")
    vistos_problemas: Set[Tuple[str, str, str, str, str]] = set()

    def agregar(ps: Iterable[Problema]) -> None:
        for p in ps:
            key = (p.nivel, p.codigo, p.ruta, p.mensaje, p.superficie)
            if key not in vistos_problemas:
                vistos_problemas.add(key)
                res.problemas.append(p)

    hooks_vistos: Set[Tuple[str, str]] = set()
    skills_contados: Set[str] = set()
    sub_contados = False

    for spec in specs:
        miradas: Set[str] = set()          # cada carpeta real, una vez por superficie
        for sd, owner, rc in skills_dirs:
            if (owner is not None and owner != spec.name) or rc in miradas:
                continue
            miradas.add(rc)
            ps, n = check_skills(sd, spec, always_on_text=always_on_text)
            if rc not in skills_contados:  # y sus skills se cuentan una vez
                skills_contados.add(rc)
                res.skills += n
            agregar(ps)

        if os.path.isdir(sub_dir):
            ps, n = check_subagents(sub_dir, spec)
            if not sub_contados:
                res.subagentes += n
                sub_contados = True
            agregar(ps)

        if spec.hooks_file:
            hk = os.path.join(raiz, spec.hooks_file)
            if os.path.isfile(hk) and (hk, spec.name) not in hooks_vistos:
                hooks_vistos.add((hk, spec.name))
                res.hooks += 1
                agregar(check_hooks(hk, spec))

    agregar(check_always_on(raiz, specs))
    agregar(check_secretos(raiz, [hk for hk, _ in sorted(hooks_vistos)]))
    return res


def texto(res: ResultadoValidacion) -> str:
    """Format a `ResultadoValidacion` cleanly for CLI output."""
    lineas = [
        f"Validación de {res.raiz} ({res.skills} skills · {res.subagentes} subagentes · {res.hooks} archivos de hooks):"
    ]
    for p in res.problemas:
        marca = "✗" if p.nivel == "error" else "⚠"
        surf = f"[{p.superficie}] " if p.superficie else ""
        rel = os.path.relpath(p.ruta, res.raiz) if p.ruta.startswith(res.raiz + os.sep) else p.ruta
        lineas.append(f"  {marca} {surf}{p.codigo}: {rel} — {p.mensaje}")
    if not res.problemas:
        lineas.append("  ✓ Sin errores ni avisos.")
    lineas.append(f"Resumen: {len(res.errores)} error(es), {len(res.avisos)} aviso(s).")
    return "\n".join(lineas)
