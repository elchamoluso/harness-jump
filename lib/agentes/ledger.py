"""Execution, firewall, sync, and evaluation JSONL ledger (`~/.cache/agentes/ledger.jsonl`).

Append-only observability log with collision-free IDs, optional best-effort
`fcntl.flock` locking, tolerant line-by-line parsing, and summary aggregation for CLI
reporting (`agentes ledger`).
"""

from __future__ import annotations

import datetime
import itertools
import json
import os
import secrets
from typing import Any, Dict, List, Optional

from . import secretos

try:
    import fcntl
except ImportError:  # pragma: no cover — Windows fallback
    fcntl = None  # type: ignore[assignment]

RUTA_DEFECTO = "~/.cache/agentes/ledger.jsonl"
_SEQ = itertools.count(1)
_ACCIONES_BLOQUEO = frozenset({"deny", "force_ask", "blocked", "forbidden"})
_ACCIONES_ERROR = frozenset({"error", "fail", "failed"})


def ruta_ledger(ruta: Optional[str] = None) -> str:
    """Return the active ledger file path (`AGENTES_LEDGER_PATH` overrides default)."""
    elegida = ruta or os.environ.get("AGENTES_LEDGER_PATH") or RUTA_DEFECTO
    return os.path.abspath(os.path.expanduser(elegida))


def nuevo_id() -> str:
    """Generate a collision-free event ID combining UTC second, PID, sequence, and entropy."""
    ts = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    seq = next(_SEQ)
    return f"evt-{ts}-{os.getpid()}-{seq}-{secrets.token_hex(3)}"


def registrar(
    kind: str,
    action: str,
    *,
    agent: str = "system",
    project: str = "",
    target: str = "",
    detail: str = "",
    duration_ms: Optional[int] = None,
    tokens_in: Optional[int] = None,
    tokens_out: Optional[int] = None,
    cost_usd: Optional[float] = None,
    harness_fp: str = "",
    extra: Optional[Dict[str, Any]] = None,
    ruta: Optional[str] = None,
    silencioso: bool = True,
) -> Optional[Dict[str, Any]]:
    """Append one structured event to the JSONL ledger and return the recorded dict. Con «silencioso» (por defecto)
    no lanza nunca: un evento que no se puede guardar, o un ledger en el que no se puede escribir, dan None."""
    try:
        return _registrar(kind, action, agent=agent, project=project, target=target, detail=detail,
                          duration_ms=duration_ms, tokens_in=tokens_in, tokens_out=tokens_out, cost_usd=cost_usd,
                          harness_fp=harness_fp, extra=extra, ruta=ruta)
    except Exception:  # noqa: BLE001
        if not silencioso:
            raise
        return None


def _registrar(kind: str, action: str, *, agent: str, project: str, target: str, detail: str,
               duration_ms: Optional[int], tokens_in: Optional[int], tokens_out: Optional[int],
               cost_usd: Optional[float], harness_fp: str, extra: Optional[Dict[str, Any]],
               ruta: Optional[str]) -> Dict[str, Any]:
    """registrar() sin la red: montar el evento, tacharlo y pasarlo a JSON también pueden fallar (un valor que JSON
    no admite, un número que no lo es), así que todo va dentro del try de registrar()."""
    evento: Dict[str, Any] = {
        "v": 1,
        "id": nuevo_id(),
        "ts": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z"),
        "kind": str(kind),
        "agent": str(agent),
        "action": str(action),
    }
    if project:
        evento["project"] = str(project)
    if target:
        evento["target"] = str(target)
    if detail:
        evento["detail"] = str(detail)
    if duration_ms is not None:
        evento["duration_ms"] = int(duration_ms)
    if tokens_in is not None:
        evento["tokens_in"] = int(tokens_in)
    if tokens_out is not None:
        evento["tokens_out"] = int(tokens_out)
    if cost_usd is not None:
        evento["cost_usd"] = round(float(cost_usd), 6)
    if harness_fp:
        evento["harness_fp"] = str(harness_fp)
    if extra:
        evento["extra"] = dict(extra)
    # Un detalle puede traer la orden bloqueada o el texto de una excepción: un secreto no se guarda nunca.
    evento = secretos.tachar_todo(evento)

    destino = ruta_ledger(ruta)
    linea = json.dumps(evento, ensure_ascii=True, separators=(",", ":")) + "\n"
    os.makedirs(os.path.dirname(destino), exist_ok=True)
    with open(destino, "a", encoding="utf-8", errors="backslashreplace") as fh:
        if fcntl is not None:
            try:
                fcntl.flock(fh.fileno(), fcntl.LOCK_EX)
            except OSError:
                pass
        try:
            fh.write(linea)
            fh.flush()
        finally:
            if fcntl is not None:
                try:
                    fcntl.flock(fh.fileno(), fcntl.LOCK_UN)
                except OSError:
                    pass
    return evento


def leer(
    ruta: Optional[str] = None,
    *,
    kind: Optional[str] = None,
    agent: Optional[str] = None,
    since: Optional[str] = None,
    last: Optional[int] = None,
) -> List[Dict[str, Any]]:
    """Read ledger events, skipping malformed lines, with optional filters."""
    origen = ruta_ledger(ruta)
    if not os.path.isfile(origen):
        return []
    salida: List[Dict[str, Any]] = []
    try:
        with open(origen, encoding="utf-8", errors="replace") as fh:
            for linea in fh:
                s = linea.strip()
                if not s:
                    continue
                try:
                    ev = json.loads(s)
                except ValueError:
                    continue
                if not isinstance(ev, dict):
                    continue
                if kind and ev.get("kind") != kind:
                    continue
                if agent and ev.get("agent") != agent:
                    continue
                if since and str(ev.get("ts") or "") < since:
                    continue
                salida.append(ev)
    except OSError:
        return []
    if last is not None and last >= 0:
        return salida[-last:] if last > 0 else []
    return salida


def resumen(eventos: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Compute aggregate counts, block/error totals, duration, tokens, and estimated cost."""
    por_kind: Dict[str, int] = {}
    por_agent: Dict[str, int] = {}
    por_action: Dict[str, int] = {}
    bloqueos = 0
    errores = 0
    duration_ms_total = 0
    tokens_in_total = 0
    tokens_out_total = 0
    cost_usd_total = 0.0

    for ev in eventos:
        k = str(ev.get("kind") or "unknown")
        ag = str(ev.get("agent") or "unknown")
        ac = str(ev.get("action") or "unknown")
        por_kind[k] = por_kind.get(k, 0) + 1
        por_agent[ag] = por_agent.get(ag, 0) + 1
        por_action[ac] = por_action.get(ac, 0) + 1
        if ac in _ACCIONES_BLOQUEO:
            bloqueos += 1
        if ac in _ACCIONES_ERROR:
            errores += 1
        if isinstance(ev.get("duration_ms"), (int, float)) and not isinstance(ev.get("duration_ms"), bool):
            duration_ms_total += int(ev["duration_ms"])
        if isinstance(ev.get("tokens_in"), (int, float)) and not isinstance(ev.get("tokens_in"), bool):
            tokens_in_total += int(ev["tokens_in"])
        if isinstance(ev.get("tokens_out"), (int, float)) and not isinstance(ev.get("tokens_out"), bool):
            tokens_out_total += int(ev["tokens_out"])
        if isinstance(ev.get("cost_usd"), (int, float)) and not isinstance(ev.get("cost_usd"), bool):
            cost_usd_total += float(ev["cost_usd"])

    return {
        "total": len(eventos),
        "por_kind": por_kind,
        "por_agent": por_agent,
        "por_action": por_action,
        "bloqueos": bloqueos,
        "errores": errores,
        "duration_ms_total": duration_ms_total,
        "tokens_in_total": tokens_in_total,
        "tokens_out_total": tokens_out_total,
        "cost_usd_total": round(cost_usd_total, 6),
    }


def formatear_lista(eventos: List[Dict[str, Any]]) -> str:
    """Format ledger events as compact human-readable lines."""
    if not eventos:
        return "Ledger vacío (sin eventos)."
    lineas: List[str] = []
    for ev in eventos:
        ts = str(ev.get("ts") or "")
        kind = str(ev.get("kind") or "")
        agent = str(ev.get("agent") or "")
        action = str(ev.get("action") or "")
        target = f" [{ev['target']}]" if ev.get("target") else ""
        detail = f" — {ev['detail']}" if ev.get("detail") else ""
        dur = f" ({ev['duration_ms']} ms)" if ev.get("duration_ms") is not None else ""
        lineas.append(f"{ts}  {kind:<8}  {agent:<7}  {action}{target}{dur}{detail}")
    return "\n".join(lineas)


def formatear_resumen(res: Dict[str, Any]) -> str:
    """Format an aggregated ledger summary for terminal output."""
    lineas = [
        f"Eventos: {res['total']} · bloqueos: {res['bloqueos']} · errores: {res['errores']} · "
        f"duración total: {res['duration_ms_total']} ms"
    ]
    if res["tokens_in_total"] or res["tokens_out_total"] or res["cost_usd_total"]:
        lineas.append(
            f"Tokens: {res['tokens_in_total']} in / {res['tokens_out_total']} out · "
            f"coste estimado: ${res['cost_usd_total']:.4f}"
        )
    if res["por_kind"]:
        partes = ", ".join(f"{k}={v}" for k, v in sorted(res["por_kind"].items()))
        lineas.append(f"Por tipo: {partes}")
    if res["por_agent"]:
        partes = ", ".join(f"{k}={v}" for k, v in sorted(res["por_agent"].items()))
        lineas.append(f"Por agente: {partes}")
    return "\n".join(lineas)
