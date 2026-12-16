"""Offline reproducible demo (`agentes demo`) — zero credentials or real Drive required.

Inspired by Google Research's `harness2/demo.py`: builds a temporary isolated workstation +
simulated Google Drive from `templates/brain/`, runs fingerprinting, SurfaceSpec sync, context
resolution, multi-chunk agy hook formatting, firewall guards, and env scrubbing end-to-end.
"""

from __future__ import annotations

import json
import os
import shutil
import tempfile
from typing import List, Optional, Tuple

from . import (KIT, contexto, cortafuegos, envguard, evaluar, generar, hook, ledger, maquina, onboarding,
               reflexionar, runmark, surface, validar)


def _escribir(ruta: str, contenido: str) -> None:
    os.makedirs(os.path.dirname(ruta), exist_ok=True)
    with open(ruta, "w", encoding="utf-8") as fh:
        fh.write(contenido)


def run_demo(output_dir: Optional[str] = None, keep: bool = False) -> Tuple[int, str]:
    """Run the offline self-contained harness workflow in a clean temporary sandbox."""
    if output_dir:
        root = os.path.abspath(os.path.expanduser(output_dir))
        os.makedirs(root, exist_ok=True)
        auto_cleanup = False
    else:
        root = os.path.realpath(tempfile.mkdtemp(prefix="agentes-demo-"))
        auto_cleanup = not keep

    home_dir = os.path.join(root, "home")
    drive_dir = os.path.join(root, "GoogleDrive")
    os.makedirs(os.path.join(home_dir, ".claude", "projects"), exist_ok=True)
    # A Claude Code of its own, where its native installer puts it (the demo never runs it): the sync step has an
    # agent to write to, whatever agents this computer has.
    claude_demo = os.path.join(home_dir, ".local", "bin", "claude")
    _escribir(claude_demo, "#!/bin/sh\nexit 0\n")
    os.chmod(claude_demo, 0o755)
    os.makedirs(os.path.join(drive_dir, "MyDrive"), exist_ok=True)
    os.makedirs(os.path.join(drive_dir, "SharedDrives"), exist_ok=True)

    env_antes = dict(os.environ)
    lines: List[str] = []
    failures = 0

    def ok(msg: str) -> None:
        lines.append(f"  ✓ {msg}")

    def fail(msg: str) -> None:
        nonlocal failures
        failures += 1
        lines.append(f"  ✗ {msg}")

    try:
        os.environ.update(
            {
                "HOME": home_dir,
                "AGENTES_MAQUINA_CONF": os.path.join(home_dir, ".config", "agentes", "maquina.conf"),
                "AGENTES_CLAUDE_DIR": os.path.join(home_dir, ".claude"),
                "AGENTES_CLAUDE_JSON": os.path.join(home_dir, ".claude.json"),
                "AGENTES_GEMINI_DIR": os.path.join(home_dir, ".gemini"),
                "CODEX_HOME": os.path.join(home_dir, ".codex"),
                "GCUENTAS_CONF": os.path.join(home_dir, ".config", "gws-cuentas", "cuentas.conf"),
                "AGENTES_LEDGER_PATH": os.path.join(home_dir, ".cache", "agentes", "ledger.jsonl"),
                "AGENTES_SIN_TEMPORIZADOR": "1",
                "OPENAI_API_KEY": "sk-demo-host-secret-should-be-scrubbed",
            }
        )
        _escribir(os.environ["AGENTES_CLAUDE_JSON"], json.dumps({"projects": {}}))

        # 1. Initialize workstation + generic Cerebro from templates/brain/
        init_res = onboarding.init_maquina(
            drive=drive_dir,
            maquina_id="demo-workstation",
            mantenedora=True,
            brain_template=True,
            force=True,
        )
        cerebro_dir = init_res["cerebro"]
        rules_path = os.path.join(cerebro_dir, "rules.json")
        os.environ["AGENTES_RULES_JSON"] = rules_path

        # Populate sample projects
        ws_client = os.path.join(drive_dir, "SharedDrives", "Workspace", "04-operations", "clients", "ClientA")
        _escribir(os.path.join(drive_dir, "SharedDrives", "Workspace", "AGENTS.md"), "# Workspace Rules\n\n- Keep client files tidy.\n")
        _escribir(os.path.join(drive_dir, "SharedDrives", "Workspace", "CLAUDE.md"), "# Pointer\n@AGENTS.md\n")
        _escribir(os.path.join(drive_dir, "SharedDrives", "Workspace", ".claude", "memory", "MEMORY.md"), "# Workspace Memory\n")
        _escribir(os.path.join(ws_client, "AGENTS.md"), "# ClientA\n\n- Deliver weekly report.\n")
        _escribir(os.path.join(ws_client, "CLAUDE.md"), "# Pointer\n@AGENTS.md\n")

        if init_res["wrote_conf"] and init_res["brain_files"]:
            ok(f"1. Init & brain template: {len(init_res['brain_files'])} files bootstrapped in Cerebro")
        else:
            fail("1. Init & brain template failed")

        # 2. Fingerprint + SurfaceSpec sync with atomic writes
        fp = runmark.tree_fingerprint(cerebro_dir)
        runmark.mark_complete(root, run_id="demo-sync", harness_dir=cerebro_dir)
        m = maquina.cargar()
        cambios = generar.planear(m)
        aplicados = 0
        for c in cambios:
            if c.error is None and c.cambia:
                generar.escribir(c)
                aplicados += 1
        if len(fp) == 16 and aplicados >= 1 and runmark.is_complete(root, harness_dir=cerebro_dir):
            ok(f"2. SurfaceSpec sync & fingerprint: sha256={fp} · {aplicados} CLI rule files written atomically")
        else:
            fail(f"2. SurfaceSpec sync failed (fp={fp}, aplicados={aplicados})")

        # 3. Context resolution on ClientA
        ctx = contexto.calcular(ws_client, m)
        proy = ctx["proyecto"]
        if proy and proy.nombre == "Workspace" and len(ctx["niveles"]) >= 2:
            ok(f"3. Context cascade: project={proy.nombre}, cascade_levels={len(ctx['niveles'])}")
        else:
            fail("3. Context resolution did not detect Workspace cascade")

        # 4. Multi-chunk agy SessionStart hook
        raw_hook = hook.principal("agy", json.dumps({"workspacePaths": [ws_client]}))
        payload = json.loads(raw_hook)
        chunks = payload.get("injectSteps", [])
        agy_cap = surface.get_surface("agy").hook_max_chars
        if len(chunks) >= 2 and all(len(c["systemMessage"]["systemMessage"]) <= agy_cap for c in chunks):
            ok(f"4. Multi-CLI hook (agy): {len(chunks)} chunks within {agy_cap:,} char cap")
        else:
            fail(f"4. agy hook output unexpected (chunks={len(chunks)})")

        # 5. Deterministic firewall (safe vs blocked)
        safe_res = cortafuegos.decidir("run_command", {"CommandLine": "ls -la"})
        sec_res = cortafuegos.decidir("run_command", {"CommandLine": "cat ~/secrets/token"})
        push_res = cortafuegos.decidir("run_command", {"CommandLine": "git push origin main"})
        mail_res = cortafuegos.decidir("run_command", {"CommandLine": "gws gmail users messages send --json '{}'"})
        if (
            safe_res is None
            and sec_res and sec_res[0] == "deny"
            and push_res and push_res[0] == "force_ask"
            and mail_res and mail_res[0] == "deny"
        ):
            ok("5. Firewall & rules.json: safe allowed, ~/secrets denied, git push prompted, raw email send denied")
        else:
            fail(f"5. Firewall check failed: safe={safe_res}, sec={sec_res}, push={push_res}, mail={mail_res}")

        # 6. Subprocess environment scrubbing
        cleaned = envguard.scrub_env(channel="claude")
        if "OPENAI_API_KEY" not in cleaned and "PATH" in cleaned:
            ok("6. Env scrubbing: scrubbed ambient OPENAI_API_KEY for claude channel")
        else:
            fail("6. Env scrubbing failed to remove ambient OPENAI_API_KEY")

        # 7. Deep static validator (skills, declarative subagents, hooks)
        val_res = validar.validar_arbol(cerebro_dir, surfaces=["claude", "agy", "codex"])
        if val_res.ok and val_res.subagentes >= 1:
            ok(f"7. Static validator: {val_res.subagentes} declarative subagent(s), 0 errors across 3 surfaces")
        else:
            fail(f"7. Static validator failed: {len(val_res.errores)} error(s), subagentes={val_res.subagentes}")

        # 8. JSONL traceability ledger via firewall execution
        cortafuegos.principal(json.dumps({"toolCall": {"name": "run_command", "args": {"CommandLine": "cat ~/secrets/token"}}}))
        led_events = ledger.leer()
        led_sum = ledger.resumen(led_events)
        if led_sum["total"] >= 1 and led_sum["bloqueos"] >= 1:
            ok(f"8. JSONL ledger: {led_sum['total']} event(s), {led_sum['bloqueos']} firewall block(s) recorded")
        else:
            fail(f"8. JSONL ledger check failed: {led_sum}")

        # 9. Decoupled behavioral evaluation (`agentes eval`) + None on technical error
        starter_suite = os.path.join(cerebro_dir, "evals", "starter.json")
        ev_inf = evaluar.ejecutar_suite(starter_suite, harness_dir=cerebro_dir)
        err_suite = os.path.join(root, "err-suite.json")
        _escribir(
            err_suite,
            json.dumps({"name": "err-probe", "tasks": [{"id": "missing-bin", "type": "command", "cmd": ["nonexistent-cmd-xyz-404"]}]}),
        )
        err_inf = evaluar.ejecutar_suite(err_suite, harness_dir=cerebro_dir, registrar_ledger=False)
        if (
            ev_inf.aprobadas == 6
            and ev_inf.errores_tecnicos == 0
            and err_inf.errores_tecnicos == 1
            and err_inf.score_medio is None
        ):
            ok(f"9. Behavioral evals: {ev_inf.aprobadas}/{ev_inf.evaluadas} passed · technical error isolated as None")
        else:
            fail(f"9. Behavioral evals failed: starter={ev_inf.aprobadas}/{ev_inf.evaluadas}, err={err_inf.errores_tecnicos}, score={err_inf.score_medio}")

        # 10. Recursive Experience Reflector (Propose -> Probe -> Compose + EXPERIENCE.md)
        exp_path = os.path.join(cerebro_dir, "memoria", "EXPERIENCE.md")
        ref_inf = reflexionar.reflexionar(
            harness_dir=cerebro_dir,
            ledger_path=os.environ["AGENTES_LEDGER_PATH"],
            eval_suite=starter_suite,
            experience_out=exp_path,
        )
        medidas = all(pr.veredicto for pr in ref_inf.probes)
        honestas = all(pr.veredicto == reflexionar.MEJORA and (pr.delta or 0) > 0 for pr in ref_inf.probes
                       if pr.promovible)
        exp_txt = ""
        if os.path.isfile(exp_path):
            with open(exp_path, encoding="utf-8") as fh:
                exp_txt = fh.read()
        if (len(ref_inf.senales) >= 1 and ref_inf.probes and medidas and honestas
                and ("cue:" in exp_txt or reflexionar.NO_ENTRY in exp_txt)):
            leccion = "a lesson" if ref_inf.leccion else reflexionar.NO_ENTRY
            ok(f"10. Experience Reflector: {len(ref_inf.senales)} signal(s) -> {len(ref_inf.probes)} probed, "
               f"{len(ref_inf.promovidas)} adopted (only measured improvements) -> EXPERIENCE.md with {leccion}")
        else:
            fail(f"10. Experience Reflector failed: signals={len(ref_inf.senales)}, probes={len(ref_inf.probes)}, "
                 f"adopted={len(ref_inf.promovidas)}")

        header = [
            f"harness-jump offline demo (sandbox: {root})",
            f"Surfaces registered: {', '.join(s.name for s in surface.list_surfaces())}",
            "",
        ]
        footer = [
            "",
            f"Result: {'PASS' if failures == 0 else 'FAIL'} ({10 - failures}/10 checks passed)",
        ]
        return (0 if failures == 0 else 1), "\n".join(header + lines + footer)
    finally:
        os.environ.clear()
        os.environ.update(env_antes)
        if auto_cleanup:
            shutil.rmtree(root, ignore_errors=True)
