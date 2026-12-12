"""Decoupled behavioral evaluation (`agentes eval`) with strict None-on-technical-error semantics.

Inspired by the ideas of Google Research's harness2 (`harness2/core/judge.py`) and veriharness
(multi-rollout discrepancy detection); no code taken from them:
- Every rollout returns a score in `[0.0, 1.0]` or `None` on any technical error (timeout,
  missing executable, crashed judge, invalid JSON, out-of-range score). Technical failures
  never collapse to `0.0`, keeping metrics unbiased.
- Supports offline deterministic fixtures (`firewall`, `hook`, `validar`) as well as
  isolated `command` rollouts with optional decoupled external `judge_cmd`.
"""

from __future__ import annotations

import datetime
import json
import math
import os
import shlex
import shutil
import subprocess
import tempfile
import time
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

from . import cortafuegos, envguard, hook, ledger, runmark, validar


@dataclass
class RolloutResultado:
    """Single rollout outcome (`score=None` strictly denotes a technical failure)."""

    intento: int
    score: Optional[float]
    status: str          # "pass" | "fail" | "error"
    razon: str
    duration_ms: int
    salida: str = ""
    error_tecnico: str = ""


@dataclass
class TareaResultado:
    """Aggregated multi-rollout result for a single evaluation task."""

    id: str
    tipo: str
    tags: List[str]
    rollouts: List[RolloutResultado]
    mean_score: Optional[float]
    status: str          # "pass" | "fail" | "error"
    discrepancia: bool
    inputs_fp: str


@dataclass
class InformeEval:
    """Complete evaluation report across a suite."""

    suite: str
    harness_dir: str
    harness_fp: str
    ts: str
    rollouts_por_tarea: int
    tareas: List[TareaResultado] = field(default_factory=list)
    score_medio: Optional[float] = None
    evaluadas: int = 0
    aprobadas: int = 0
    fallidas: int = 0
    errores_tecnicos: int = 0
    discrepancias: int = 0
    duration_ms: int = 0

    def a_json(self) -> Dict[str, Any]:
        return {
            "suite": self.suite,
            "harness_dir": self.harness_dir,
            "harness_fp": self.harness_fp,
            "ts": self.ts,
            "rollouts_por_tarea": self.rollouts_por_tarea,
            "score_medio": self.score_medio,
            "evaluadas": self.evaluadas,
            "aprobadas": self.aprobadas,
            "fallidas": self.fallidas,
            "errores_tecnicos": self.errores_tecnicos,
            "discrepancias": self.discrepancias,
            "duration_ms": self.duration_ms,
            "tareas": [
                {
                    "id": t.id,
                    "tipo": t.tipo,
                    "tags": t.tags,
                    "mean_score": t.mean_score,
                    "status": t.status,
                    "discrepancia": t.discrepancia,
                    "inputs_fp": t.inputs_fp,
                    "rollouts": [r.__dict__ for r in t.rollouts],
                }
                for t in self.tareas
            ],
        }


def _resolver_suite(ruta_o_dir: str) -> str:
    p = os.path.abspath(os.path.expanduser(ruta_o_dir))
    if os.path.isfile(p):
        return p
    if os.path.isdir(p):
        for cand in (
            os.path.join(p, "starter.json"),
            os.path.join(p, "evals", "starter.json"),
        ):
            if os.path.isfile(cand):
                return cand
        for fn in sorted(os.listdir(p)):
            if fn.endswith(".json"):
                return os.path.join(p, fn)
    raise FileNotFoundError(f"no encuentro suite de evaluación en {ruta_o_dir!r}")


def cargar_suite(ruta_o_dir: str) -> Tuple[str, List[Dict[str, Any]]]:
    """Load `(suite_name, tasks)` from a JSON suite file or directory."""
    ruta = _resolver_suite(ruta_o_dir)
    with open(ruta, encoding="utf-8") as fh:
        datos = json.load(fh)
    if not isinstance(datos, dict) or not isinstance(datos.get("tasks"), list):
        raise ValueError(f"suite inválida en {ruta}: se esperaba objeto JSON con lista 'tasks'")
    nombre = str(datos.get("name") or os.path.splitext(os.path.basename(ruta))[0])
    tareas = [t for t in datos["tasks"] if isinstance(t, dict)]
    return nombre, tareas


def _sustituir_vars(valor: Any, harness_dir: str) -> Any:
    if isinstance(valor, str):
        return valor.replace("{harness_dir}", harness_dir)
    if isinstance(valor, list):
        return [_sustituir_vars(x, harness_dir) for x in valor]
    if isinstance(valor, dict):
        return {k: _sustituir_vars(v, harness_dir) for k, v in valor.items()}
    return valor


def _eval_firewall(task: Dict[str, Any], intento: int) -> RolloutResultado:
    t0 = time.monotonic()
    tool = str(task.get("tool") or "run_command")
    args = task.get("args") if isinstance(task.get("args"), dict) else {}
    expect = str(task.get("expect") or "").strip()
    if expect not in ("allow", "deny", "force_ask"):
        return RolloutResultado(intento, None, "error", "expect inválido", 0, error_tecnico=f"expect={expect!r}")
    sin_preguntar = bool(task.get("sin_preguntar", False))
    enc = task.get("enc") if isinstance(task.get("enc"), dict) else None
    try:
        res = cortafuegos.decidir(tool, args, sin_preguntar=sin_preguntar, enc=enc)
    except Exception as err:  # noqa: BLE001
        return RolloutResultado(
            intento,
            None,
            "error",
            "excepción en cortafuegos",
            int((time.monotonic() - t0) * 1000),
            error_tecnico=f"{type(err).__name__}: {err}",
        )
    dur = int((time.monotonic() - t0) * 1000)
    actual = "allow" if res is None else res[0]
    razon_fw = "" if res is None else res[1]
    reason_sub = str(task.get("reason_contains") or "")
    if actual != expect:
        return RolloutResultado(intento, 0.0, "fail", f"esperado {expect}, obtenido {actual}", dur, salida=razon_fw)
    if reason_sub and reason_sub not in razon_fw:
        return RolloutResultado(
            intento,
            0.0,
            "fail",
            f"falta «{reason_sub}» en razón del firewall",
            dur,
            salida=razon_fw,
        )
    return RolloutResultado(intento, 1.0, "pass", f"decisión {actual} correcta", dur, salida=razon_fw)


def _eval_hook(task: Dict[str, Any], harness_dir: str, intento: int) -> RolloutResultado:
    t0 = time.monotonic()
    agente = str(task.get("agent") or "agy")
    payload = _sustituir_vars(task.get("payload") or {}, harness_dir)
    if not isinstance(payload, dict):
        return RolloutResultado(intento, None, "error", "payload inválido", 0, error_tecnico="payload debe ser dict")
    try:
        raw = hook.principal(agente, json.dumps(payload, ensure_ascii=False))
    except Exception as err:  # noqa: BLE001
        return RolloutResultado(
            intento,
            None,
            "error",
            "excepción en hook",
            int((time.monotonic() - t0) * 1000),
            error_tecnico=f"{type(err).__name__}: {err}",
        )
    dur = int((time.monotonic() - t0) * 1000)
    checks = task.get("checks") if isinstance(task.get("checks"), dict) else {}
    total = 0
    pasados = 0
    fallos: List[str] = []

    parsed: Optional[Dict[str, Any]] = None
    if checks.get("valid_json"):
        total += 1
        try:
            obj = json.loads(raw)
            if isinstance(obj, dict):
                parsed = obj
                pasados += 1
            else:
                fallos.append("JSON no es objeto")
        except ValueError as err:
            fallos.append(f"JSON inválido: {err}")

    if "min_chunks" in checks:
        total += 1
        if parsed is None:
            try:
                parsed = json.loads(raw)
            except ValueError:
                parsed = None
        chunks = parsed.get("injectSteps", []) if isinstance(parsed, dict) else []
        if isinstance(chunks, list) and len(chunks) >= int(checks["min_chunks"]):
            pasados += 1
        else:
            fallos.append(f"chunks={len(chunks) if isinstance(chunks, list) else 0} < {checks['min_chunks']}")

    for needle in checks.get("contains") or []:
        total += 1
        if str(needle) in raw:
            pasados += 1
        else:
            fallos.append(f"falta «{needle}»")

    for needle in checks.get("not_contains") or []:
        total += 1
        if str(needle) not in raw:
            pasados += 1
        else:
            fallos.append(f"aparece texto prohibido «{needle}»")

    if "max_chars" in checks:
        total += 1
        cap = int(checks["max_chars"])
        if agente == "agy":
            if parsed is None:
                try:
                    parsed = json.loads(raw)
                except ValueError:
                    parsed = None
            steps = parsed.get("injectSteps", []) if isinstance(parsed, dict) else []
            ok_cap = bool(steps) and all(
                len((s.get("systemMessage") or {}).get("systemMessage") or "") <= cap for s in steps
            )
        else:
            ok_cap = len(raw) <= cap
        if ok_cap:
            pasados += 1
        else:
            fallos.append(f"excede tope {cap} chars")

    if total == 0:
        return RolloutResultado(intento, 1.0, "pass", "hook ejecutado", dur, salida=raw[:400])
    score = round(pasados / total, 4)
    st = "pass" if pasados == total else "fail"
    razon = "todos los checks ok" if st == "pass" else "; ".join(fallos)
    return RolloutResultado(intento, score, st, razon, dur, salida=raw[:400])


def _eval_validar(task: Dict[str, Any], harness_dir: str, intento: int) -> RolloutResultado:
    t0 = time.monotonic()
    objetivo = str(_sustituir_vars(task.get("target") or harness_dir, harness_dir))
    surfaces = task.get("surfaces")
    try:
        res = validar.validar_arbol(objetivo, surfaces=surfaces)
    except Exception as err:  # noqa: BLE001
        return RolloutResultado(
            intento,
            None,
            "error",
            "excepción en validar_arbol",
            int((time.monotonic() - t0) * 1000),
            error_tecnico=f"{type(err).__name__}: {err}",
        )
    dur = int((time.monotonic() - t0) * 1000)
    checks = task.get("checks") if isinstance(task.get("checks"), dict) else {"expect_ok": True}
    total = 0
    pasados = 0
    fallos: List[str] = []

    if "expect_ok" in checks:
        total += 1
        if res.ok == bool(checks["expect_ok"]):
            pasados += 1
        else:
            fallos.append(f"ok={res.ok} != {checks['expect_ok']}")
    if "min_subagents" in checks:
        total += 1
        if res.subagentes >= int(checks["min_subagents"]):
            pasados += 1
        else:
            fallos.append(f"subagentes={res.subagentes} < {checks['min_subagents']}")
    if "min_skills" in checks:
        total += 1
        if res.skills >= int(checks["min_skills"]):
            pasados += 1
        else:
            fallos.append(f"skills={res.skills} < {checks['min_skills']}")
    codigos = {p.codigo for p in res.problemas}
    for code in checks.get("expect_codes") or []:
        total += 1
        if code in codigos:
            pasados += 1
        else:
            fallos.append(f"falta código {code}")

    score = 1.0 if total == 0 else round(pasados / total, 4)
    st = "pass" if pasados == total else "fail"
    razon = "validación conforme" if st == "pass" else "; ".join(fallos)
    return RolloutResultado(intento, score, st, razon, dur)


def _normalizar_cmd(cmd: Any, harness_dir: str) -> Optional[List[str]]:
    if isinstance(cmd, list) and cmd:
        return [str(x) for x in _sustituir_vars(cmd, harness_dir)]
    if isinstance(cmd, str) and cmd.strip():
        partes = shlex.split(cmd)
        return [str(x) for x in _sustituir_vars(partes, harness_dir)]
    return None


def _juez_externo(
    judge_cmd: List[str],
    payload: Dict[str, Any],
    env: Dict[str, str],
    cwd: str,
    timeout: float,
    intento: int,
    dur_cmd: int,
    salida_cmd: str,
) -> RolloutResultado:
    try:
        proc = subprocess.run(
            judge_cmd,
            input=json.dumps(payload, ensure_ascii=False),
            env=env,
            cwd=cwd,
            capture_output=True,
            text=True,
            timeout=timeout,
        )
    except (OSError, subprocess.SubprocessError) as err:
        return RolloutResultado(
            intento,
            None,
            "error",
            "fallo técnico del juez",
            dur_cmd,
            salida=salida_cmd,
            error_tecnico=f"{type(err).__name__}: {err}",
        )
    if proc.returncode != 0:
        return RolloutResultado(
            intento,
            None,
            "error",
            f"juez salió con {proc.returncode}",
            dur_cmd,
            salida=salida_cmd,
            error_tecnico=(proc.stderr or proc.stdout or "").strip()[:240],
        )
    try:
        j = json.loads((proc.stdout or "").strip())
        raw_score = j["score"]
        if isinstance(raw_score, bool) or not isinstance(raw_score, (int, float)):
            raise ValueError(f"score inválido: {raw_score!r}")
        score = float(raw_score)
        # json.loads acepta NaN e Infinity, y con NaN las dos comparaciones dan False (C15).
        if not math.isfinite(score) or score < 0.0 or score > 1.0:
            raise ValueError(f"score fuera de [0, 1]: {score}")
    except (ValueError, KeyError, TypeError) as err:
        return RolloutResultado(
            intento,
            None,
            "error",
            "salida del juez inválida",
            dur_cmd,
            salida=salida_cmd,
            error_tecnico=str(err),
        )
    razon = str(j.get("reason") or "evaluado por juez externo")
    try:
        raw_umbral = j.get("pass_threshold", 0.5)
        if isinstance(raw_umbral, bool):
            raise ValueError(f"pass_threshold inválido: {raw_umbral!r}")
        umbral = float(raw_umbral)
        if not math.isfinite(umbral):
            raise ValueError(f"pass_threshold inválido: {raw_umbral!r}")
    except (TypeError, ValueError) as err:
        return RolloutResultado(
            intento,
            None,
            "error",
            "pass_threshold inválido en juez",
            dur_cmd,
            salida=salida_cmd,
            error_tecnico=str(err),
        )
    return RolloutResultado(intento, round(score, 4), "pass" if score >= umbral else "fail", razon, dur_cmd, salida=salida_cmd)


def _eval_command(task: Dict[str, Any], harness_dir: str, intento: int) -> RolloutResultado:
    t0 = time.monotonic()
    cmd = _normalizar_cmd(task.get("cmd"), harness_dir)
    if not cmd:
        return RolloutResultado(intento, None, "error", "cmd vacío", 0, error_tecnico="falta 'cmd'")
    timeout = float(task.get("timeout", 20))
    channel = task.get("channel")
    keep = tuple(task.get("keep_env") or ())
    clean_env = envguard.scrub_env(channel=channel, keep=keep)
    clean_env["HARNESS_DIR"] = harness_dir

    custom_cwd = task.get("cwd")
    tmp_dir: Optional[str] = None
    if custom_cwd:
        cwd = os.path.abspath(os.path.expanduser(str(_sustituir_vars(custom_cwd, harness_dir))))
    else:
        tmp_dir = os.path.realpath(tempfile.mkdtemp(prefix="agentes-eval-"))
        cwd = tmp_dir

    try:
        try:
            proc = subprocess.run(
                cmd,
                env=clean_env,
                cwd=cwd,
                capture_output=True,
                text=True,
                timeout=timeout,
            )
        except (OSError, subprocess.SubprocessError) as err:
            return RolloutResultado(
                intento,
                None,
                "error",
                "error técnico ejecutando comando",
                int((time.monotonic() - t0) * 1000),
                error_tecnico=f"{type(err).__name__}: {err}",
            )
        dur = int((time.monotonic() - t0) * 1000)
        salida_corta = (proc.stdout or "")[:400]

        if task.get("judge_cmd"):
            jcmd = _normalizar_cmd(task.get("judge_cmd"), harness_dir)
            if not jcmd:
                return RolloutResultado(intento, None, "error", "judge_cmd inválido", dur, error_tecnico="judge_cmd vacío")
            j_env = envguard.scrub_env(channel=task.get("judge_channel"), keep=tuple(task.get("judge_keep_env") or ()))
            payload = {
                "task": {"id": task.get("id"), "description": task.get("description", "")},
                "returncode": proc.returncode,
                "stdout": proc.stdout,
                "stderr": proc.stderr,
                "cwd": cwd,
            }
            return _juez_externo(jcmd, payload, j_env, cwd, timeout, intento, dur, salida_corta)

        checks = task.get("checks") if isinstance(task.get("checks"), dict) else {}
        total = 0
        pasados = 0
        fallos: List[str] = []

        expected_rc = checks.get("exit_code", 0)
        if expected_rc is not None:
            total += 1
            if proc.returncode == int(expected_rc):
                pasados += 1
            else:
                fallos.append(f"exit={proc.returncode} != {expected_rc}")
        for needle in checks.get("stdout_contains") or []:
            total += 1
            if str(needle) in (proc.stdout or ""):
                pasados += 1
            else:
                fallos.append(f"falta «{needle}» en stdout")
        for needle in checks.get("stdout_not_contains") or []:
            total += 1
            if str(needle) not in (proc.stdout or ""):
                pasados += 1
            else:
                fallos.append(f"aparece prohibido «{needle}» en stdout")
        for rel in checks.get("file_exists") or []:
            total += 1
            if os.path.exists(os.path.join(cwd, str(rel))):
                pasados += 1
            else:
                fallos.append(f"falta archivo {rel}")
        if checks.get("json_keys"):
            total += 1
            try:
                obj = json.loads(proc.stdout or "")
                missing = [k for k in checks["json_keys"] if not isinstance(obj, dict) or k not in obj]
                if not missing:
                    pasados += 1
                else:
                    fallos.append(f"faltan claves JSON: {', '.join(missing)}")
            except ValueError:
                fallos.append("stdout no es JSON válido")

        score = 1.0 if total == 0 else round(pasados / total, 4)
        st = "pass" if pasados == total else "fail"
        razon = "comando conforme" if st == "pass" else "; ".join(fallos)
        return RolloutResultado(intento, score, st, razon, dur, salida=salida_corta)
    finally:
        if tmp_dir:
            shutil.rmtree(tmp_dir, ignore_errors=True)


def _ejecutar_rollout(task: Dict[str, Any], harness_dir: str, intento: int) -> RolloutResultado:
    try:
        tipo = str(task.get("type") or "").strip().lower()
        if tipo == "firewall":
            return _eval_firewall(task, intento)
        if tipo == "hook":
            return _eval_hook(task, harness_dir, intento)
        if tipo == "validar":
            return _eval_validar(task, harness_dir, intento)
        if tipo == "command":
            return _eval_command(task, harness_dir, intento)
        return RolloutResultado(intento, None, "error", f"tipo desconocido: {tipo}", 0, error_tecnico=f"type={tipo!r}")
    except Exception as err:  # noqa: BLE001 — un spec mal formado nunca tumba la suite
        return RolloutResultado(
            intento,
            None,
            "error",
            "especificación inválida en tarea",
            0,
            error_tecnico=f"{type(err).__name__}: {err}",
        )


def ejecutar_suite(
    suite_path: str,
    *,
    harness_dir: Optional[str] = None,
    rollouts: int = 1,
    tag: Optional[str] = None,
    registrar_ledger: bool = True,
    reglas: Optional[str] = None,
) -> InformeEval:
    """Run an evaluation suite against `harness_dir`, returning an `InformeEval`.

    The firewall tasks use the harness's rules.json unless AGENTES_RULES_JSON is set; «reglas» forces a rules file
    even then (the reflector measures its sandbox's rules, not the global ones)."""
    t_suite = time.monotonic()
    nombre, tareas_spec = cargar_suite(suite_path)
    if tag:
        tareas_spec = [t for t in tareas_spec if tag in (t.get("tags") or [])]

    h_dir = os.path.abspath(os.path.expanduser(harness_dir or os.path.dirname(os.path.abspath(suite_path))))
    h_fp = runmark.tree_fingerprint(h_dir)
    n_rollouts = max(1, int(rollouts))

    prev_rules = os.environ.get("AGENTES_RULES_JSON")
    reglas_locales = reglas or os.path.join(h_dir, "rules.json")
    cambio_rules = (reglas is not None or prev_rules is None) and os.path.isfile(reglas_locales)
    if cambio_rules:
        os.environ["AGENTES_RULES_JSON"] = reglas_locales

    resultados: List[TareaResultado] = []
    try:
        for i, spec in enumerate(tareas_spec, 1):
            tid = str(spec.get("id") or f"task-{i}")
            tipo = str(spec.get("type") or "unknown")
            tags = [str(x) for x in (spec.get("tags") or [])]
            in_fp = runmark.inputs_fingerprint(json.dumps(spec, sort_keys=True))
            rs = [_ejecutar_rollout(spec, h_dir, k) for k in range(1, n_rollouts + 1)]
            valid_scores = [r.score for r in rs if r.score is not None]
            if not valid_scores:
                mean_score: Optional[float] = None
                status = "error"
                discrepancia = False
            else:
                mean_score = round(sum(valid_scores) / len(valid_scores), 4)
                default_umbral = 0.5 if spec.get("judge_cmd") else 1.0
                try:
                    raw_u = spec.get("pass_threshold", default_umbral)
                    if isinstance(raw_u, bool):
                        raise ValueError("bool")
                    umbral = float(raw_u)
                    if not math.isfinite(umbral):
                        raise ValueError("no finito")
                    status = "pass" if mean_score >= umbral else "fail"
                except (TypeError, ValueError):
                    mean_score = None
                    status = "error"
                discrepancia = len(valid_scores) > 1 and (max(valid_scores) - min(valid_scores) > 1e-9)
            resultados.append(
                TareaResultado(
                    id=tid,
                    tipo=tipo,
                    tags=tags,
                    rollouts=rs,
                    mean_score=mean_score,
                    status=status,
                    discrepancia=discrepancia,
                    inputs_fp=in_fp,
                )
            )
    finally:
        if cambio_rules:
            if prev_rules is None:
                os.environ.pop("AGENTES_RULES_JSON", None)
            else:
                os.environ["AGENTES_RULES_JSON"] = prev_rules

    valid_means = [t.mean_score for t in resultados if t.mean_score is not None]
    score_medio = round(sum(valid_means) / len(valid_means), 4) if valid_means else None
    aprobadas = sum(1 for t in resultados if t.status == "pass")
    fallidas = sum(1 for t in resultados if t.status == "fail")
    # Una tarea con algún rollout caído cuenta como error técnico aunque los demás den nota: la evaluación quedó
    # incompleta, y quien la usa (el CLI, la reflexión) tiene que poder rechazarla (C14). La nota sigue siendo la
    # media de los rollouts que sí la dieron.
    errores_tec = sum(1 for t in resultados if t.status == "error" or any(r.score is None for r in t.rollouts))
    discrepancias = sum(1 for t in resultados if t.discrepancia)
    dur_total = int((time.monotonic() - t_suite) * 1000)

    informe = InformeEval(
        suite=nombre,
        harness_dir=h_dir,
        harness_fp=h_fp,
        ts=datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z"),
        rollouts_por_tarea=n_rollouts,
        tareas=resultados,
        score_medio=score_medio,
        evaluadas=len(resultados),
        aprobadas=aprobadas,
        fallidas=fallidas,
        errores_tecnicos=errores_tec,
        discrepancias=discrepancias,
        duration_ms=dur_total,
    )

    if registrar_ledger:
        accion = "error" if errores_tec else ("fail" if fallidas else "pass")
        ledger.registrar(
            "eval",
            accion,
            agent="eval",
            target=nombre,
            detail=f"pass={aprobadas}/{len(resultados)} err={errores_tec} score={score_medio}",
            duration_ms=dur_total,
            harness_fp=h_fp,
        )
    return informe


def comparar_informes(base: Dict[str, Any], actual: Dict[str, Any]) -> Dict[str, Any]:
    """Compare two evaluation report dicts and classify improvements, regressions, and tech errors."""
    base_map = {t["id"]: t for t in (base.get("tareas") or []) if isinstance(t, dict) and "id" in t}
    actual_map = {t["id"]: t for t in (actual.get("tareas") or []) if isinstance(t, dict) and "id" in t}
    mejoradas: List[str] = []
    regresiones: List[str] = []
    sin_cambio: List[str] = []
    nuevos_errores: List[str] = []

    for tid, cur in actual_map.items():
        prev = base_map.get(tid)
        if prev is None:
            continue
        ps = prev.get("mean_score")
        cs = cur.get("mean_score")
        if cs is None and ps is not None:
            nuevos_errores.append(tid)
        elif ps is None and cs is not None:
            mejoradas.append(tid)
        elif cs is not None and ps is not None:
            if cs > ps + 1e-9:
                mejoradas.append(tid)
            elif cs < ps - 1e-9:
                regresiones.append(tid)
            else:
                sin_cambio.append(tid)
        else:
            sin_cambio.append(tid)

    bs = base.get("score_medio")
    cs_all = actual.get("score_medio")
    delta = round(cs_all - bs, 4) if isinstance(bs, (int, float)) and isinstance(cs_all, (int, float)) else None
    return {
        "mejoradas": sorted(mejoradas),
        "regresiones": sorted(regresiones),
        "sin_cambio": sorted(sin_cambio),
        "nuevos_errores": sorted(nuevos_errores),
        "delta_score_medio": delta,
    }


def guardar_informe(informe: InformeEval, ruta: str) -> str:
    destino = os.path.abspath(os.path.expanduser(ruta))
    runmark.atomic_write_text(destino, json.dumps(informe.a_json(), ensure_ascii=False, indent=2) + "\n")
    return destino


def formatear_informe(informe: InformeEval, comparacion: Optional[Dict[str, Any]] = None) -> str:
    """Format an `InformeEval` cleanly for terminal output."""
    sc = "None" if informe.score_medio is None else f"{informe.score_medio:.3f}"
    lineas = [
        f"Eval «{informe.suite}» (harness_fp={informe.harness_fp} · rollouts={informe.rollouts_por_tarea}):",
    ]
    for t in informe.tareas:
        marca = "✓" if t.status == "pass" else ("!" if t.status == "error" else "✗")
        ts_sc = "None" if t.mean_score is None else f"{t.mean_score:.2f}"
        disc = " [discrepancia]" if t.discrepancia else ""
        caidos = [r for r in t.rollouts if r.score is None]
        if caidos and t.status != "error":
            disc += f" [{len(caidos)}/{len(t.rollouts)} rollouts con error técnico: {caidos[0].razon}]"
        razon = t.rollouts[0].razon if t.rollouts else ""
        lineas.append(f"  {marca} {t.id:<24} ({t.tipo:<8}) score={ts_sc}{disc} — {razon}")
    lineas.append(
        f"Resumen: {informe.aprobadas}/{informe.evaluadas} aprobadas · {informe.fallidas} fallidas · "
        f"{informe.errores_tecnicos} errores técnicos (None) · score_medio={sc} ({informe.duration_ms} ms)"
    )
    if comparacion:
        lineas.append(
            f"Comparación vs base: delta={comparacion['delta_score_medio']} · "
            f"+{len(comparacion['mejoradas'])} mejoradas · "
            f"-{len(comparacion['regresiones'])} regresiones · "
            f"!{len(comparacion['nuevos_errores'])} nuevos errores"
        )
    return "\n".join(lineas)
