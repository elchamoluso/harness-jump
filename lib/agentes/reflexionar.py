"""Recursive self-improvement loop (`agentes reflexionar`: Propose -> Probe -> Compose).

Inspired by the ideas of Google Research's harness2 (`harness2/core/recursion.py` and
`harness2/core/library.py`); no code taken from it:
- Collects evidence signals from `ledger.jsonl`, `eval` reports, static validation, and handoffs.
- Proposes targeted, minimal patches under the *omitted-is-inherited* contract.
- Probes each proposal in a temporary copy of the harness: alone against the base, one after another
  (`isolated`; «parallel» is its old name, it never ran in parallel), or on top of the ones already
  adopted (`sequential`), against static validation and, if given, a behavioral eval suite.
- Adopts a proposal only when the suite measures an improvement. Everything else is recorded as no
  observed effect, worse, not measured or discarded, and the run's lesson is NO_ENTRY.
- Records each run in the project's `EXPERIENCE.md`: what was tried, what was measured, and at most one
  lesson (cue, lesson, evidence, confidence), with an index of the adopted lessons at the top.
"""

from __future__ import annotations

import datetime
import json
import os
import re
import shutil
import tempfile
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Set, Tuple, Union

from . import evaluar, ledger, memoria, runmark, secretos, surface, validar
from .util import leer_texto, listar, real

_SALTAR_SENSIBLES = frozenset({
    "__pycache__", ".git", ".venv", "venv", "node_modules",
    "secrets", ".ssh", ".gnupg", ".aws", ".config", ".cache", ".local",
})
_IGNORE_COPY = shutil.ignore_patterns(
    "__pycache__", ".git", ".venv", "venv", "node_modules",
    "secrets", ".ssh", ".gnupg", ".aws", ".config", ".cache", ".local", "*.pyc",
)


@dataclass
class Senal:
    """Normalized improvement signal extracted from operational telemetry or artifacts."""

    fuente: str         # "ledger" | "eval" | "validar" | "handoff"
    codigo: str
    detalle: str
    conteo: int = 1
    evidencia: str = ""


@dataclass
class Propuesta:
    """Single-file candidate patch adhering to the omitted-is-inherited contract."""

    id: str
    tipo: str           # "nota_memoria" | "regla_agents" | "ajuste_skill"
    titulo: str
    ruta_rel: str
    modo_edicion: str   # "crear" | "anexar"
    contenido: str
    razon: str
    evidencia: str
    harness_fp: str
    fuente: str = ""    # la señal de la que sale: su fuente y su código (para la lección)
    codigo: str = ""


@dataclass
class ResultadoProbe:
    """Sandbox verification result for one candidate proposal."""

    propuesta_id: str
    promovible: bool
    razon: str
    validar_ok: bool
    score_antes: Optional[float]
    score_despues: Optional[float]
    errores_tecnicos: int
    delta: Optional[float]
    archivos_tocados: List[str] = field(default_factory=list)
    veredicto: str = ""   # MEJORA, SIN_EFECTO, EMPEORA, SIN_MEDIR o DESCARTADA


@dataclass
class ResultadoComposicion:
    """Las propuestas que ganaron solas, medidas juntas (modo isolated, cuando ganan dos o más): se adoptan juntas solo
    si la mezcla mejora a la mejor de ellas; si no, se adopta solo la mejor."""

    propuestas: List[str]
    adoptada: bool
    razon: str
    score_mejor_sola: Optional[float]
    score_despues: Optional[float] = None
    errores_tecnicos: int = 0
    archivos_tocados: List[str] = field(default_factory=list)


@dataclass
class InformeReflexion:
    """End-to-end Propose -> Probe -> Compose report."""

    harness_dir: str
    harness_fp: str
    modo: str
    senales: List[Senal]
    propuestas: List[Propuesta]
    probes: List[ResultadoProbe]
    promovidas: List[str]
    aplicadas: List[str]
    experience_md: str
    experience_path: str = ""
    leccion: Optional[Dict[str, str]] = None   # cue, lesson, evidence, confidence; None es NO_ENTRY
    composicion: Optional[ResultadoComposicion] = None

    def a_json(self) -> Dict[str, Any]:
        # Sale por stdout y a los logs de CI: tachado entero, aunque cada parte ya venga tachada.
        return secretos.tachar_todo({
            "harness_dir": self.harness_dir,
            "harness_fp": self.harness_fp,
            "modo": self.modo,
            "senales": [s.__dict__ for s in self.senales],
            "propuestas": [p.__dict__ for p in self.propuestas],
            "probes": [pr.__dict__ for pr in self.probes],
            "promovidas": self.promovidas,
            "aplicadas": self.aplicadas,
            "experience_path": self.experience_path,
            "experience_md": self.experience_md,
            "leccion": self.leccion or NO_ENTRY,
            "composicion": self.composicion.__dict__ if self.composicion else None,
        })


def _slug(texto: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", (texto or "").lower()).strip("-")
    return (s[:48].rstrip("-")) or "general"


def _dir_memoria_rel(harness_dir: str) -> str:
    if os.path.isdir(os.path.join(harness_dir, "memory")) and not os.path.isdir(os.path.join(harness_dir, "memoria")):
        return "memory"
    return "memoria"


def recoger_senales(
    *,
    harness_dir: Optional[str] = None,
    ledger_path: Optional[str] = None,
    eval_report: Optional[Union[str, Dict[str, Any]]] = None,
    handoffs_dir: Optional[str] = None,
) -> List[Senal]:
    """Collect improvement signals from ledger events, eval reports, static validation, and handoffs."""
    senales: List[Senal] = []

    # 1. Ledger events
    if ledger_path or os.environ.get("AGENTES_LEDGER_PATH") or os.path.isfile(ledger.ruta_ledger()):
        eventos = ledger.leer(ledger_path)
        grupos_fw: Dict[Tuple[str, str], int] = {}
        errores_op: Dict[Tuple[str, str], int] = {}
        for ev in eventos:
            # Un ledger de otra versión, o escrito a mano, puede traer secretos: se tachan antes de cortar el detalle
            # y antes de que el target o el kind se conviertan en el código (y el nombre de archivo) de la señal.
            kind = secretos.tachar(str(ev.get("kind") or ""))
            action = str(ev.get("action") or "")
            target = secretos.tachar(str(ev.get("target") or ""))
            detail = secretos.recortar(str(ev.get("detail") or ""), 80)
            if kind == "firewall" and action in ("deny", "force_ask", "blocked"):
                k = (target or "command", detail)
                grupos_fw[k] = grupos_fw.get(k, 0) + 1
            elif action in ("error", "fail", "failed"):
                k = (kind or "op", detail or target)
                errores_op[k] = errores_op.get(k, 0) + 1
        for (target, detail), n in sorted(grupos_fw.items(), key=lambda x: (-x[1], x[0])):
            senales.append(
                Senal(
                    fuente="ledger",
                    codigo=f"fw-{_slug(target)}",
                    detalle=f"Bloqueos recurrentes en {target}: {detail or 'sin detalle'}",
                    conteo=n,
                    evidencia=f"ledger firewall x{n}",
                )
            )
        for (kind, detail), n in sorted(errores_op.items(), key=lambda x: (-x[1], x[0])):
            senales.append(
                Senal(
                    fuente="ledger",
                    codigo=f"err-{_slug(kind)}",
                    detalle=f"Errores registrados en {kind}: {detail or 'sin detalle'}",
                    conteo=n,
                    evidencia=f"ledger {kind} error x{n}",
                )
            )

    # 2. Eval report
    rep_obj: Optional[Dict[str, Any]] = None
    if isinstance(eval_report, dict):
        rep_obj = eval_report
    elif isinstance(eval_report, str) and os.path.isfile(os.path.expanduser(eval_report)):
        try:
            with open(os.path.expanduser(eval_report), encoding="utf-8") as fh:
                loaded = json.load(fh)
            if isinstance(loaded, dict):
                rep_obj = loaded
        except (OSError, ValueError):
            rep_obj = None
    if rep_obj:
        for t in rep_obj.get("tareas") or []:
            if not isinstance(t, dict):
                continue
            tid = secretos.tachar(str(t.get("id") or "task"))
            st = str(t.get("status") or "")
            if st in ("fail", "error"):
                senales.append(
                    Senal(
                        fuente="eval",
                        codigo=f"eval-{_slug(tid)}",
                        detalle=f"Tarea de evaluación «{tid}» terminó en {st} (score={t.get('mean_score')})",
                        conteo=1,
                        evidencia=f"eval {secretos.tachar(str(rep_obj.get('suite', '?')))}: {tid}={st}",
                    )
                )
            elif t.get("discrepancia"):
                senales.append(
                    Senal(
                        fuente="eval",
                        codigo=f"disc-{_slug(tid)}",
                        detalle=f"Discrepancia multi-rollout en tarea «{tid}»",
                        conteo=1,
                        evidencia=f"eval discrepancy {tid}",
                    )
                )

    # 3. Static tree validator
    if harness_dir and os.path.isdir(harness_dir):
        vres = validar.validar_arbol(harness_dir)
        for p in vres.problemas:
            senales.append(
                Senal(
                    fuente="validar",
                    codigo=f"val-{_slug(p.codigo)}",
                    detalle=f"{p.codigo} en {os.path.basename(p.ruta)}: {p.mensaje}",
                    conteo=1,
                    evidencia=f"validar {p.nivel}: {p.codigo}",
                )
            )

    # 4. Handoffs
    h_dirs: List[str] = []
    if handoffs_dir:
        h_dirs.append(os.path.abspath(os.path.expanduser(handoffs_dir)))
    elif harness_dir:
        for sub in ("memoria/handoffs", "memory/handoffs"):
            cand = os.path.join(harness_dir, sub)
            if os.path.isdir(cand):
                h_dirs.append(cand)
    for hd in h_dirs:
        for e in sorted(listar(hd), key=lambda x: x.name):
            if not e.name.endswith(".md") or e.name.upper() == "README.MD":
                continue
            nombre = secretos.tachar(e.name)
            txt = leer_texto(e.path, 4096) or ""
            primera = next(
                (ln.strip().lstrip("#").strip() for ln in txt.splitlines() if ln.strip()),
                nombre,
            )
            senales.append(
                Senal(
                    fuente="handoff",
                    codigo=f"handoff-{_slug(os.path.splitext(nombre)[0])}",
                    detalle=f"Handoff abierto/cerrado ({nombre}): {secretos.recortar(primera, 120)}",
                    conteo=1,
                    evidencia=f"handoff {nombre}",
                )
            )

    # Las señales salen ya tachadas: van a las propuestas, a EXPERIENCE.md y al JSON de «agentes reflexionar».
    return [Senal(s.fuente, secretos.tachar(s.codigo), secretos.tachar(s.detalle), s.conteo,
                  secretos.tachar(s.evidencia)) for s in senales]


def proponer(senales: List[Senal], harness_dir: str, harness_fp: str) -> List[Propuesta]:
    """Generate minimal single-file candidate patches from observed signals."""
    mem_rel = _dir_memoria_rel(harness_dir)
    propuestas: List[Propuesta] = []
    rutas_vistas: Set[str] = set()

    for idx, s in enumerate(senales, 1):
        # recoger_senales() ya las da tachadas, pero proponer() también se llama con señales de fuera.
        s = Senal(s.fuente, secretos.tachar(s.codigo), secretos.tachar(s.detalle), s.conteo,
                  secretos.tachar(s.evidencia))
        slug = _slug(s.codigo)
        ruta_rel = surface.normalize_rel(f"{mem_rel}/leccion-{slug}.md")
        if ruta_rel in rutas_vistas:
            continue
        rutas_vistas.add(ruta_rel)
        desc = f"Propuesta por agentes reflexionar a partir de {s.fuente}: {secretos.recortar(s.detalle, 110)}"
        desc = desc.replace('"', "'")
        veces = "1 vez" if s.conteo == 1 else f"{s.conteo} veces"
        contenido = (
            f"---\n"
            f"name: leccion-{slug}\n"
            f'description: "{desc}"\n'
            f"metadata:\n"
            f"  type: feedback\n"
            f"harness_fingerprint: {harness_fp}\n"
            f'evidencia: "{s.evidencia}"\n'
            f"---\n\n"
            f"**Why:** {s.detalle} (visto {veces} en {s.fuente}).\n\n"
            f"**How to apply:** si vuelve a salir «{s.codigo}», mira primero la regla, el hook o la eval que lo produce, "
            f"antes de repetir lo mismo. La medida que hizo adoptar esta nota está en EXPERIENCE.md.\n"
        )
        propuestas.append(
            Propuesta(
                id=f"prop-{idx}-{slug}",
                tipo="nota_memoria",
                titulo=f"Registrar lección {slug}",
                ruta_rel=ruta_rel,
                modo_edicion="crear",
                contenido=contenido,
                razon=s.detalle,
                evidencia=s.evidencia,
                harness_fp=harness_fp,
                fuente=s.fuente,
                codigo=s.codigo,
            )
        )
    return propuestas


class SecretoEnPropuesta(ValueError):
    """La propuesta lleva algo con forma de secreto: no se escribe (ni en la Drive ni en un sandbox)."""


def aplicar_parche_en_dir(base_dir: str, propuesta: Propuesta) -> str:
    """Apply a single-file proposal inside `base_dir`, enforcing path containment: as written and with symlinks
    resolved, since the write follows them. A note, or a folder above it, that links outside is refused (C6)."""
    rel = surface.normalize_rel(propuesta.ruta_rel)
    if not rel:
        raise ValueError("ruta_rel vacía en propuesta")
    base_real = real(base_dir)
    destino = os.path.abspath(os.path.join(base_real, rel))

    def dentro(p: str) -> bool:
        return p == base_real or p.startswith(base_real.rstrip(os.sep) + os.sep)

    if not dentro(destino):
        raise ValueError(f"la ruta escapa de base_dir: {rel!r}")
    if not dentro(real(destino)):
        raise ValueError(f"la ruta sale de base_dir por un enlace: {rel!r} -> {real(destino)}")
    hallados = secretos.buscar(propuesta.contenido)
    if hallados:
        raise SecretoEnPropuesta(f"la propuesta lleva un secreto ({secretos.resumen(hallados)}); no la escribo")
    contenido = propuesta.contenido
    if propuesta.modo_edicion == "anexar" and os.path.isfile(destino):
        previo = leer_texto(destino) or ""
        if previo and not previo.endswith("\n"):
            previo += "\n"
        contenido = previo + contenido
    runmark.atomic_write_text(destino, contenido)
    return destino


def _en_memoria(rel: str, mem_rel: str) -> bool:
    return surface.normalize_rel(rel).startswith(mem_rel + "/")


def _permitidos(propuestas: List[Propuesta], mem_rel: str, base_dir: str) -> Set[str]:
    """Lo que puede cambiar al adoptar estas propuestas: sus archivos y, si alguna es una nota, los índices (el
    MEMORY.md y el MEMORY-<id>.md de cada máquina, a los que arreglar también quita las líneas rotas)."""
    rels = {surface.normalize_rel(p.ruta_rel) for p in propuestas}
    if any(_en_memoria(r, mem_rel) for r in rels):
        rels.add(f"{mem_rel}/MEMORY.md")
        rels |= {f"{mem_rel}/{n}" for n in memoria.indices_de_maquina(os.path.join(base_dir, mem_rel))}
    return rels


def _indexar_memoria(base_dir: str, mem_rel: str) -> None:
    mem_abs = os.path.join(base_dir, mem_rel)
    os.makedirs(mem_abs, exist_ok=True)
    indice = os.path.join(mem_abs, "MEMORY.md")
    if not os.path.isfile(indice):
        runmark.atomic_write_text(indice, "# Memoria\n")
    memoria.arreglar(mem_abs)


def _adoptar(base_dir: str, propuestas: List[Propuesta], mem_rel: str) -> None:
    """Escribe las propuestas, en orden, y pone al día el índice de la memoria si alguna es una nota. Es lo mismo en
    el sandbox que se mide y en el harness de verdad: lo que se adopta es exactamente lo que se midió."""
    for p in propuestas:
        aplicar_parche_en_dir(base_dir, p)
    if any(_en_memoria(p.ruta_rel, mem_rel) for p in propuestas):
        _indexar_memoria(base_dir, mem_rel)


def _guardar(base_dir: str, rels: Set[str]) -> Dict[str, Optional[bytes]]:
    """Cómo están estos archivos ahora (None: no existen), para poder dejarlos igual."""
    guardado: Dict[str, Optional[bytes]] = {}
    for rel in rels:
        ruta = os.path.join(base_dir, rel)
        try:
            with open(ruta, "rb") as fh:
                guardado[rel] = fh.read()
        except OSError:
            guardado[rel] = None
    return guardado


def _restaurar(base_dir: str, guardado: Dict[str, Optional[bytes]]) -> None:
    """Deja los archivos como los guardó _guardar(): reescribe los que había y borra los nuevos, con las carpetas que
    quedan vacías."""
    base_real = real(base_dir)
    for rel, previo in guardado.items():
        ruta = os.path.join(base_dir, rel)
        if previo is not None:
            with open(ruta, "wb") as fh:
                fh.write(previo)
            continue
        if not os.path.isfile(ruta):
            continue
        os.unlink(ruta)
        padre = os.path.dirname(ruta)
        while padre and real(padre) != base_real and real(padre).startswith(base_real.rstrip(os.sep) + os.sep):
            try:
                os.rmdir(padre)
            except OSError:
                break
            padre = os.path.dirname(padre)


def _snapshot_tree(root: str) -> Dict[str, str]:
    snap: Dict[str, str] = {}
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if d not in _SALTAR_SENSIBLES)
        for fn in sorted(filenames):
            full = os.path.join(dirpath, fn)
            rel = os.path.relpath(full, root).replace("\\", "/")
            snap[rel] = runmark.inputs_fingerprint(leer_texto(full) or "")
    return snap


def _copiar_sandbox(src: str) -> str:
    tmp = os.path.realpath(tempfile.mkdtemp(prefix="agentes-probe-"))
    dest = os.path.join(tmp, "harness")
    raiz = real(src).rstrip(os.sep)

    def ignorar(carpeta: str, nombres: List[str]) -> Set[str]:
        # Lo de siempre, y los symlinks que salen del harness: su contenido (p. ej. ~/secrets) no se copia (R4).
        fuera = set(_IGNORE_COPY(carpeta, nombres))
        for n in nombres:
            p = os.path.join(carpeta, n)
            if os.path.islink(p):
                destino = real(p)
                if not (destino == raiz or destino.startswith(raiz + os.sep)):
                    fuera.add(n)
        return fuera

    shutil.copytree(src, dest, symlinks=False, ignore_dangling_symlinks=True, ignore=ignorar)
    return dest


def _errores_validacion(raiz: str) -> Set[Tuple[str, str, str]]:
    vres = validar.validar_arbol(raiz)
    return {(p.codigo, os.path.relpath(p.ruta, raiz), p.mensaje) for p in vres.errores}


MEJORA = "mejora"
SIN_EFECTO = "sin efecto observado"
EMPEORA = "empeora"
SIN_MEDIR = "sin medir"
DESCARTADA = "descartada"
NO_ENTRY = "NO_ENTRY"
_EPS = 1e-9
MODOS = {"isolated": "isolated", "parallel": "isolated", "sequential": "sequential"}


def _reglas_de(sandbox_dir: str) -> Optional[str]:
    """Las reglas que se miden: las del sandbox, si las tiene, aunque haya unas globales en AGENTES_RULES_JSON."""
    ruta = os.path.join(sandbox_dir, "rules.json")
    return ruta if os.path.isfile(ruta) else None


def _probe(propuesta: Propuesta, veredicto: str, razon: str, *, validar_ok: bool, score_antes: Optional[float],
           score_despues: Optional[float] = None, errores_tecnicos: int = 0, delta: Optional[float] = None,
           archivos_tocados: Optional[List[str]] = None) -> ResultadoProbe:
    return ResultadoProbe(propuesta_id=propuesta.id, promovible=veredicto == MEJORA, razon=razon, validar_ok=validar_ok,
                          score_antes=score_antes, score_despues=score_despues, errores_tecnicos=errores_tecnicos,
                          delta=delta, archivos_tocados=list(archivos_tocados or []), veredicto=veredicto)


def _evaluar_sandbox(
    sandbox_dir: str,
    eval_suite: Optional[str],
    rollouts: int,
    score_antes: Optional[float],
    propuesta: Propuesta,
    archivos_tocados: List[str],
    base_errores: Optional[Set[Tuple[str, str, str]]] = None,
    permitidos: Optional[Set[str]] = None,
) -> ResultadoProbe:
    """El veredicto de una propuesta ya escrita en su sandbox. Solo una mejora medida la hace adoptable."""
    permitidos = permitidos or {surface.normalize_rel(propuesta.ruta_rel)}
    extras = [a for a in archivos_tocados if a not in permitidos]
    if extras:
        return _probe(propuesta, DESCARTADA, f"tocó más de lo que proponía ({', '.join(extras)})",
                      validar_ok=False, score_antes=score_antes, archivos_tocados=archivos_tocados)

    nuevos_errores = _errores_validacion(sandbox_dir) - (base_errores or set())
    if nuevos_errores:
        return _probe(propuesta, DESCARTADA, f"añade {len(nuevos_errores)} error(es) de validación",
                      validar_ok=False, score_antes=score_antes, archivos_tocados=archivos_tocados)

    if not eval_suite:
        return _probe(propuesta, SIN_MEDIR, "sin suite de eval, no hay con qué medirla", validar_ok=True,
                      score_antes=score_antes, archivos_tocados=archivos_tocados)

    inf = evaluar.ejecutar_suite(eval_suite, harness_dir=sandbox_dir, rollouts=rollouts, registrar_ledger=False,
                                 reglas=_reglas_de(sandbox_dir))
    if inf.errores_tecnicos > 0 or inf.score_medio is None:
        return _probe(propuesta, SIN_MEDIR, f"la suite dio {inf.errores_tecnicos} error(es) técnico(s): no hay medida",
                      validar_ok=True, score_antes=score_antes, score_despues=inf.score_medio,
                      errores_tecnicos=inf.errores_tecnicos, archivos_tocados=archivos_tocados)
    if score_antes is None:
        return _probe(propuesta, SIN_MEDIR, "la suite falló sin la propuesta: no hay con qué compararla",
                      validar_ok=True, score_antes=None, score_despues=inf.score_medio,
                      archivos_tocados=archivos_tocados)

    delta = round(inf.score_medio - score_antes, 4)
    medida = f"{score_antes:.3f} → {inf.score_medio:.3f} ({delta:+.3f})"
    if inf.score_medio < score_antes - _EPS:
        veredicto = EMPEORA
    elif inf.score_medio > score_antes + _EPS:
        veredicto = MEJORA
    else:
        veredicto = SIN_EFECTO
    return _probe(propuesta, veredicto, f"{veredicto}: {medida}", validar_ok=True, score_antes=score_antes,
                  score_despues=inf.score_medio, delta=delta, archivos_tocados=archivos_tocados)


def _descartada(propuesta: Propuesta, score_antes: Optional[float], razon: str) -> ResultadoProbe:
    return _probe(propuesta, DESCARTADA, razon, validar_ok=False, score_antes=score_antes)


def _tocados(antes: Dict[str, str], despues: Dict[str, str]) -> List[str]:
    return sorted(k for k in set(antes) | set(despues) if antes.get(k) != despues.get(k))


def _probar_composicion(
    harness_dir: str,
    ganadoras: List[Propuesta],
    *,
    eval_suite: str,
    rollouts: int,
    base_errores: Set[Tuple[str, str, str]],
    score_mejor_sola: float,
    mem_rel: str,
) -> ResultadoComposicion:
    """Las ganadoras juntas, en un sandbox limpio y con lo mismo que se pide a una sola: escritas como se adoptarían,
    sin tocar nada más, sin errores de validación nuevos y medidas con la suite. Se adoptan juntas solo si mejoran a la
    mejor de ellas."""
    ids = [p.id for p in ganadoras]

    def no(razon: str, **kw: Any) -> ResultadoComposicion:
        return ResultadoComposicion(ids, False, razon, score_mejor_sola, **kw)

    sb = _copiar_sandbox(harness_dir)
    try:
        antes = _snapshot_tree(sb)
        try:
            _adoptar(sb, ganadoras, mem_rel)
        except (ValueError, OSError) as e:
            return no(f"no se pudieron escribir ({e})")
        tocados = _tocados(antes, _snapshot_tree(sb))
        extras = [a for a in tocados if a not in _permitidos(ganadoras, mem_rel, sb)]
        if extras:
            return no(f"tocaron más de lo que proponían ({', '.join(extras)})", archivos_tocados=tocados)
        nuevos_errores = _errores_validacion(sb) - base_errores
        if nuevos_errores:
            return no(f"añaden {len(nuevos_errores)} error(es) de validación", archivos_tocados=tocados)
        inf = evaluar.ejecutar_suite(eval_suite, harness_dir=sb, rollouts=rollouts, registrar_ledger=False,
                                     reglas=_reglas_de(sb))
        if inf.errores_tecnicos > 0 or inf.score_medio is None:
            return no(f"la suite dio {inf.errores_tecnicos} error(es) técnico(s): no hay medida",
                      score_despues=inf.score_medio, errores_tecnicos=inf.errores_tecnicos, archivos_tocados=tocados)
        medida = f"{inf.score_medio:.3f} frente a {score_mejor_sola:.3f}"
        if inf.score_medio > score_mejor_sola + _EPS:
            return ResultadoComposicion(ids, True, f"mejoran a la mejor sola ({medida})", score_mejor_sola,
                                        score_despues=inf.score_medio, archivos_tocados=tocados)
        return no(f"no mejoran a la mejor sola ({medida})", score_despues=inf.score_medio, archivos_tocados=tocados)
    finally:
        shutil.rmtree(os.path.dirname(sb), ignore_errors=True)


def probar(
    harness_dir: str,
    propuestas: List[Propuesta],
    *,
    eval_suite: Optional[str] = None,
    modo: str = "isolated",
    rollouts: int = 1,
) -> Tuple[List[ResultadoProbe], Optional[ResultadoComposicion]]:
    """Probe proposals in temporary copies of the harness: each alone against the base, one after another (`isolated`,
    old name `parallel`), or each on top of the ones already adopted (`sequential`). En isolated, si ganan dos o más,
    se miden también juntas (la composición): lo que queda adoptable es lo que la suite midió tal cual se va a
    escribir, índice de la memoria incluido."""
    if modo not in MODOS:
        raise ValueError(f"modo inválido: {modo!r} (esperado 'isolated' o 'sequential')")
    modo = MODOS[modo]
    if not propuestas:
        return [], None
    mem_rel = _dir_memoria_rel(harness_dir)

    base_sandbox = _copiar_sandbox(harness_dir)
    try:
        base_errores = _errores_validacion(base_sandbox)
        score_base: Optional[float] = None
        if eval_suite:
            base_inf = evaluar.ejecutar_suite(
                eval_suite, harness_dir=base_sandbox, rollouts=rollouts, registrar_ledger=False,
                reglas=_reglas_de(base_sandbox),
            )
            score_base = base_inf.score_medio if base_inf.errores_tecnicos == 0 else None

        resultados: List[ResultadoProbe] = []
        if modo == "isolated":
            for prop in propuestas:
                sb = _copiar_sandbox(harness_dir)
                try:
                    antes = _snapshot_tree(sb)
                    try:
                        _adoptar(sb, [prop], mem_rel)
                    except SecretoEnPropuesta as e:
                        resultados.append(_descartada(prop, score_base, str(e)))
                        continue
                    tocados = _tocados(antes, _snapshot_tree(sb))
                    resultados.append(_evaluar_sandbox(sb, eval_suite, rollouts, score_base, prop, tocados,
                                                       base_errores, _permitidos([prop], mem_rel, sb)))
                finally:
                    shutil.rmtree(os.path.dirname(sb), ignore_errors=True)
            composicion = None
            ganadoras = [pr for pr in resultados if pr.promovible]
            if len(ganadoras) > 1 and eval_suite:
                prop_map = {p.id: p for p in propuestas}
                mejor = max(ganadoras, key=lambda pr: pr.score_despues or 0.0)     # la primera, si empatan
                composicion = _probar_composicion(
                    harness_dir, [prop_map[pr.propuesta_id] for pr in ganadoras], eval_suite=eval_suite,
                    rollouts=rollouts, base_errores=base_errores, score_mejor_sola=mejor.score_despues or 0.0,
                    mem_rel=mem_rel)
                if not composicion.adoptada:
                    for pr in ganadoras:
                        if pr is not mejor:
                            pr.promovible = False
                            pr.razon += (f"; no se adopta: juntas {composicion.razon}, así que se queda solo "
                                         f"«{mejor.propuesta_id}»")
            return resultados, composicion

        # Sequential mode: evolve one sandbox, keeping verified wins and reverting failures (con su línea del índice)
        cur_score = score_base
        cur_errores = set(base_errores)
        for prop in propuestas:
            permitidos = _permitidos([prop], mem_rel, base_sandbox)
            guardado = _guardar(base_sandbox, permitidos)
            antes = _snapshot_tree(base_sandbox)
            try:
                _adoptar(base_sandbox, [prop], mem_rel)
            except SecretoEnPropuesta as e:
                _restaurar(base_sandbox, guardado)
                resultados.append(_descartada(prop, cur_score, str(e)))
                continue
            tocados = _tocados(antes, _snapshot_tree(base_sandbox))
            # Un índice que la adopción acaba de crear (el MEMORY-<id>.md de una nota sin índice de otra máquina) también
            # está permitido, y deshacer lo borra: antes no existía.
            for rel in _permitidos([prop], mem_rel, base_sandbox) - permitidos:
                guardado[rel] = None
            permitidos = set(guardado)

            probe_res = _evaluar_sandbox(base_sandbox, eval_suite, rollouts, cur_score, prop, tocados, cur_errores,
                                         permitidos)
            resultados.append(probe_res)
            if probe_res.promovible:
                if probe_res.score_despues is not None:
                    cur_score = probe_res.score_despues
                cur_errores = _errores_validacion(base_sandbox)
            else:
                _restaurar(base_sandbox, guardado)
        return resultados, None
    finally:
        shutil.rmtree(os.path.dirname(base_sandbox), ignore_errors=True)


def probar_propuestas(
    harness_dir: str,
    propuestas: List[Propuesta],
    *,
    eval_suite: Optional[str] = None,
    modo: str = "isolated",
    rollouts: int = 1,
) -> List[ResultadoProbe]:
    """probar() sin la composición: el veredicto de cada propuesta (con la mezcla ya tenida en cuenta)."""
    return probar(harness_dir, propuestas, eval_suite=eval_suite, modo=modo, rollouts=rollouts)[0]


def _confianza(rollouts: int, delta: float) -> str:
    """Una regla fija y a la vista: pocas repeticiones o una mejora pequeña, poca confianza."""
    if rollouts >= 3 and delta >= 0.1:
        return f"alta ({rollouts} rollouts, {delta:+.3f})"
    if rollouts >= 3 or delta >= 0.1:
        return f"media ({rollouts} rollout{'s' if rollouts != 1 else ''}, {delta:+.3f})"
    return f"baja ({rollouts} rollout{'s' if rollouts != 1 else ''}, {delta:+.3f})"


def extraer_leccion(
    propuestas: List[Propuesta],
    probes: List[ResultadoProbe],
    *,
    eval_suite: Optional[str] = None,
    rollouts: int = 1,
) -> Optional[Dict[str, str]]:
    """La lección de una vuelta, de la propuesta que más mejoró la medida, o None (NO_ENTRY) si ninguna la mejoró."""
    prop_map = {p.id: p for p in propuestas}
    mejores = [pr for pr in probes if pr.promovible and pr.veredicto == MEJORA and pr.delta is not None
               and pr.propuesta_id in prop_map]
    if not mejores:
        return None
    pr = max(mejores, key=lambda x: x.delta or 0.0)
    p = prop_map[pr.propuesta_id]
    senal = f"«{p.codigo}» ({p.fuente})" if p.codigo else f"lo que motivó «{p.titulo}»"
    suite = os.path.basename(eval_suite) if eval_suite else "la suite"
    return {
        "cue": f"vuelve a aparecer la señal {senal}",
        "lesson": f"{p.razon}: lo recoge `{p.ruta_rel}`",
        "evidence": (f"{suite}: {pr.score_antes:.3f} → {pr.score_despues:.3f} ({pr.delta:+.3f}) con "
                     f"{rollouts} rollout{'s' if rollouts != 1 else ''}"),
        "confidence": _confianza(rollouts, pr.delta or 0.0),
        "ruta": p.ruta_rel,
    }


def render_experience_entry(
    harness_fp: str,
    modo: str,
    senales: List[Senal],
    propuestas: List[Propuesta],
    probes: List[ResultadoProbe],
    *,
    eval_suite: Optional[str] = None,
    rollouts: int = 1,
    composicion: Optional[ResultadoComposicion] = None,
) -> str:
    """Una vuelta de `agentes reflexionar` en Markdown: lo que se probó, lo que se midió y su lección (o NO_ENTRY)."""
    ts = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    probe_map = {pr.propuesta_id: pr for pr in probes}
    adoptadas = sum(1 for pr in probes if pr.promovible)
    lines = [
        f"## {ts} · huella {harness_fp} · modo {MODOS.get(modo, modo)}",
        "",
        f"- Señales: {len(senales)} · propuestas: {len(propuestas)} · adoptadas: {adoptadas}",
    ]
    for p in propuestas:
        pr = probe_map.get(p.id)
        lines.append(f"- `{p.ruta_rel}`: {pr.razon if pr else 'sin probar'}")
    if composicion:
        lines.append(f"- Juntas ({', '.join(composicion.propuestas)}): {composicion.razon}")
    leccion = extraer_leccion(propuestas, probes, eval_suite=eval_suite, rollouts=rollouts)
    lines.append("")
    if leccion:
        lines += ["**Lección**", ""] + [f"- {k}: {leccion[k]}" for k in ("cue", "lesson", "evidence", "confidence")]
    elif not propuestas:
        lines.append(f"**Lección:** {NO_ENTRY}: no hubo nada que probar.")
    elif not eval_suite:
        lines.append(f"**Lección:** {NO_ENTRY}: sin suite de eval no se midió nada, así que no se adopta nada.")
    else:
        lines.append(f"**Lección:** {NO_ENTRY}: ninguna propuesta mejoró la medida de la suite.")
    return secretos.tachar("\n".join(lines) + "\n")


EXPERIENCE_TITULO = "# Experiencia de este proyecto"
EXPERIENCE_NOTA = (
    "> Lo que `agentes reflexionar` probó aquí y lo que midió. Una propuesta solo se adopta si la suite de eval mide una\n"
    "> mejora; si no, queda como «sin efecto observado», «empeora», «sin medir» o «descartada», y la lección de esa\n"
    "> vuelta es NO_ENTRY. Cada lección lleva cue (cuándo vale), lesson (qué hacer), evidence (la medida) y confidence.\n"
)
INDICE_INICIO = "<!-- agentes:lecciones -->"
INDICE_FIN = "<!-- /agentes:lecciones -->"
INDICE_VACIO = "- (ninguna todavía)"
_CABECERA_ANTIGUA = re.compile(r"(?m)^# Experience Library\n+(?:> [^\n]*\n)?\n*")


def _linea_indice(leccion: Dict[str, str]) -> str:
    fecha = datetime.datetime.now(datetime.timezone.utc).date().isoformat()
    return f"- {fecha} · cue: {leccion['cue']} → lesson: {leccion['lesson']} ({leccion['confidence']})"


def _escribir_experience(ruta: str, entry: str, leccion: Optional[Dict[str, str]] = None) -> str:
    """Añade una vuelta al EXPERIENCE.md del proyecto y, si dejó una lección, su línea al índice de arriba. Un
    EXPERIENCE.md del formato anterior se pone al día sin perder sus entradas."""
    entry = secretos.tachar(entry)
    destino = os.path.abspath(os.path.expanduser(ruta))
    previo = leer_texto(destino) or ""
    en_orden = (previo.count(INDICE_INICIO) == 1 and previo.count(INDICE_FIN) == 1
                and previo.index(INDICE_INICIO) < previo.index(INDICE_FIN))
    if not en_orden:
        # Sin índice (formato anterior) o con los marcadores descolocados a mano: cabecera nueva, y lo de antes, sin
        # marcadores sueltos, debajo.
        cuerpo = previo.replace(INDICE_INICIO, "").replace(INDICE_FIN, "")
        cuerpo = _CABECERA_ANTIGUA.sub("", cuerpo, count=1).strip("\n")
        previo = (f"{EXPERIENCE_TITULO}\n\n{EXPERIENCE_NOTA}\n## Índice de lecciones\n\n{INDICE_INICIO}\n"
                  f"{INDICE_VACIO}\n{INDICE_FIN}\n" + (f"\n{cuerpo}\n" if cuerpo else ""))
    if leccion:
        antes, resto = previo.split(INDICE_INICIO, 1)
        dentro, despues = resto.split(INDICE_FIN, 1)
        lineas = [ln for ln in dentro.strip("\n").splitlines() if ln.strip() and ln.strip() != INDICE_VACIO]
        lineas.insert(0, secretos.tachar(_linea_indice(leccion)))
        previo = antes + INDICE_INICIO + "\n" + "\n".join(lineas) + "\n" + INDICE_FIN + despues
    sep = "" if previo.endswith("\n\n") else ("\n" if previo.endswith("\n") else "\n\n")
    runmark.atomic_write_text(destino, previo + sep + entry)
    return destino


def reflexionar(
    *,
    harness_dir: str,
    ledger_path: Optional[str] = None,
    eval_report: Optional[Union[str, Dict[str, Any]]] = None,
    handoffs_dir: Optional[str] = None,
    eval_suite: Optional[str] = None,
    modo: str = "isolated",
    rollouts: int = 1,
    aplicar: bool = False,
    experience_out: Optional[str] = None,
    registrar_ledger: bool = True,
) -> InformeReflexion:
    """Run the full Propose -> Probe -> Compose cycle on `harness_dir`."""
    if modo not in MODOS:
        raise ValueError(f"modo inválido: {modo!r} (esperado 'isolated' o 'sequential')")
    modo = MODOS[modo]
    h_dir = os.path.abspath(os.path.expanduser(harness_dir))
    h_fp = runmark.tree_fingerprint(h_dir)
    senales = recoger_senales(
        harness_dir=h_dir,
        ledger_path=ledger_path,
        eval_report=eval_report,
        handoffs_dir=handoffs_dir,
    )
    propuestas = proponer(senales, h_dir, h_fp)
    probes, composicion = probar(h_dir, propuestas, eval_suite=eval_suite, modo=modo, rollouts=rollouts)
    promovidas_ids = [pr.propuesta_id for pr in probes if pr.promovible]
    prop_map = {p.id: p for p in propuestas}
    entry = render_experience_entry(h_fp, modo, senales, propuestas, probes, eval_suite=eval_suite, rollouts=rollouts,
                                    composicion=composicion)
    leccion = extraer_leccion(propuestas, probes, eval_suite=eval_suite, rollouts=rollouts)

    aplicadas: List[str] = []
    exp_path = ""
    if aplicar:
        mem_rel = _dir_memoria_rel(h_dir)
        adoptadas = [prop_map[pid] for pid in promovidas_ids]
        # Tal cual se midió: en sequential, una detrás de otra, cada una con su índice; en isolated, la única que
        # quedó o la mezcla que mejoró, escritas juntas y con el índice al final.
        if modo == "sequential":
            for p in adoptadas:
                _adoptar(h_dir, [p], mem_rel)
                aplicadas.append(p.ruta_rel)
        elif adoptadas:
            _adoptar(h_dir, adoptadas, mem_rel)
            aplicadas = [p.ruta_rel for p in adoptadas]
        exp_target = experience_out or os.path.join(h_dir, mem_rel, "EXPERIENCE.md")
        exp_path = _escribir_experience(exp_target, entry, leccion)
    elif experience_out:
        exp_path = _escribir_experience(experience_out, entry, leccion)

    if registrar_ledger:
        ledger.registrar(
            "reflect",
            "ok",
            agent="reflect",
            target=os.path.basename(h_dir),
            detail=f"senales={len(senales)} propuestas={len(propuestas)} promovidas={len(promovidas_ids)} aplicadas={len(aplicadas)}",
            harness_fp=h_fp,
        )

    return InformeReflexion(
        harness_dir=h_dir,
        harness_fp=h_fp,
        modo=modo,
        senales=senales,
        propuestas=propuestas,
        probes=probes,
        promovidas=promovidas_ids,
        aplicadas=aplicadas,
        experience_md=entry,
        experience_path=exp_path,
        leccion=leccion,
        composicion=composicion,
    )


def formatear_reflexion(inf: InformeReflexion) -> str:
    """Format an `InformeReflexion` cleanly for terminal output."""
    lines = [
        f"Reflexión sobre {inf.harness_dir} (huella {inf.harness_fp} · modo {inf.modo}):",
        f"  Señales: {len(inf.senales)} · propuestas: {len(inf.propuestas)} · adoptables: {len(inf.promovidas)}"
        f" · aplicadas: {len(inf.aplicadas)}",
    ]
    probe_map = {pr.propuesta_id: pr for pr in inf.probes}
    for p in inf.propuestas:
        pr = probe_map.get(p.id)
        marca = "✓" if (pr and pr.promovible) else "✗"
        lines.append(f"  {marca} {p.ruta_rel} — {pr.razon if pr else 'sin probar'}")
    if inf.composicion:
        marca = "✓" if inf.composicion.adoptada else "✗"
        lines.append(f"  {marca} juntas ({', '.join(inf.composicion.propuestas)}) — {inf.composicion.razon}")
    if inf.leccion:
        lines.append(f"  Lección: cue: {inf.leccion['cue']} · lesson: {inf.leccion['lesson']}")
        lines.append(f"           evidence: {inf.leccion['evidence']} · confidence: {inf.leccion['confidence']}")
    elif inf.propuestas:
        lines.append(f"  Lección: {NO_ENTRY} (ninguna propuesta mejoró una medida)")
    if inf.experience_path:
        lines.append(f"  EXPERIENCE.md: {inf.experience_path}")
    elif not inf.aplicadas and inf.promovidas:
        lines.append("  (Solo lectura: pasa --aplicar para escribir lo adoptable y EXPERIENCE.md.)")
    return secretos.tachar("\n".join(lines))
