"""Línea de órdenes de «agentes»."""

from __future__ import annotations

import argparse
import difflib
import json
import os
import sys
import time
from typing import List, Optional

from . import (KIT, actualizar, claude, contexto, demo, doctor, envguard, evaluar, ficha, generar, hook, iniciar,
               instalar, ledger, mantener, mcp, memoria, onboarding, reflexionar, revisar, surface, validar, version)
from .proyectos import Mapa
from .maquina import cargar
from .util import bonita, leer_texto, materializar_drive, real

AYUDA = """\
agentes — el mismo contexto, la misma memoria y las mismas reglas para Claude Code, agy y Codex

  agentes [contexto] [ruta] [--json]   qué ve cada agente en esa carpeta (o en la actual) y qué falta
  agentes init [--drive R] [--maquina ID] [--agentes A,B] [--solo-encargos agy] [--sin-agy P,Q]
               [--brain-template] [--force]
                                       crea ~/.config/agentes/maquina.conf y opcionalmente templates/brain
  agentes demo [--output DIR] [--keep] ejecuta una demo offline completa en sandbox sin credenciales
  agentes surfaces [--json]            tabla declarativa (SurfaceSpec) de los CLIs soportados
  agentes validar [ruta] [--surface S] [--strict] [--arreglar] [--json]
                                       valida hooks, skills, scripts y subagentes declarativos
  agentes eval [suite] [--harness DIR] [--rollouts N] [--save F] [--compare B] [--tag T] [--json]
                                       evalúa conducta y guardrails (fallo técnico = None)
  agentes reflexionar [--harness DIR] [--eval-suite S] [--mode isolated|sequential] [--aplicar] [--json]
                                       bucle Propose -> Probe -> Compose y EXPERIENCE.md: solo adopta lo
                                       que la suite mide como mejora; sale con 1 si hubo propuestas y
                                       ninguna mejoró
  agentes ledger [--last N] [--kind K] [--agent A] [--since TS] [--summary] [--json]
                                       consulta el ledger de ejecuciones, bloqueos y costes
  agentes env-exec [--channel CH] [--keep VAR] -- <cmd...>
                                       lanza un subproceso limpiando tokens/claves ajenas del host
  agentes revisar [--proyecto P] [--json]
                                       lo que no está bien en la Drive (solo lee)
  agentes memoria revisar [--proyecto P] [--arreglar]
                                       índices de memoria contra sus notas (--arreglar: añade las que faltan)
  agentes memoria enlazar [--ensayo]   la memoria de Claude de cada carpeta → la de su proyecto (symlink)
  agentes maquina [--escribir|--ruta]  la ficha de esta máquina (con --escribir, en Cerebro/maquinas/<id>.md;
                                       con --ruta, solo dónde va, sin escribir nada)
  agentes sincronizar [--ensayo|--diff] genera las reglas globales de Claude, agy y Codex desde el Cerebro
  agentes iniciar <ruta> [--forzar] [--sin-mcp]
                                       una carpeta de trabajo con su AGENTS.md y su puntero (la crea si no existe)
  agentes mantener [--ensayo]          lo que hace el temporizador: borradores, punteros, memoria, MCP y reglas
  agentes comparar <viejo.md> <nuevo.md> [más.md…]
                                       que al ordenar un AGENTS.md no se pierda ningún párrafo
  agentes mcp [ruta]                   qué MCP valen en esa carpeta y si los tiene cada agente
  agentes mcp claude [--aplicar]       dónde le falta a Claude registrar un MCP de su alcance (y lo registra)
  agentes hook claude|agy|codex        el contexto de inicio de sesión (lo lanzan los hooks de cada agente)
  agentes doctor [--json]              revisa la instalación en esta máquina y dice cómo arreglar cada fallo
  agentes actualizar [--ensayo] [--si] [--modulos A,B]
                                       pone al día harness-jump: trae lo nuevo de GitHub y repite la instalación
                                       con los módulos de esta máquina (se para si el clon tiene cambios tuyos)
  agentes skill escanear <origen> [--skill N] [--ruta R] [--ref REF] [--llm] [--json]
                                       escanea una skill con SkillSpector (carpeta o https://…), sin instalarla
  agentes skill instalar <origen> [--skill N] [--ruta R] [--ref REF] [--llm] [--forzar]
                                       la escanea y, si pasa, la instala para Claude, Codex y agy
                                       (solo el usuario; --forzar, además, en su terminal)
  agentes skill revisar [nombre…] [--informe F.md] [--paralelo N] [--de-nuevo]
                                       escanea las skills que ya hay (las de Claude, sus plugins, Codex y agy)
  agentes skill aceptar <nombre>       deja pasar una skill instalada que no pasó (solo el usuario, en su terminal)
  agentes skill quitar <nombre>        quita una skill que instaló el guardián, de Claude, Codex y agy (solo el usuario)
  agentes skill reglas                 las «permissions.deny» del guardián para Claude, en JSON (para ponerlas a
                                       mano si tu ~/.claude/settings.json está en la Drive)
  agentes version
"""


def main(argv: Optional[List[str]] = None) -> int:
    materializar_drive()     # en la Mac, también desde launchd: leer lo que la Drive aún no ha descargado
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv and argv[0] in ("-h", "--help", "help", "ayuda"):
        print(AYUDA, end="")
        return 0
    if argv and argv[0] == "hook":
        # Primero, y sin argparse: un hook nunca debe fallar por sus argumentos.
        agente = argv[1] if len(argv) > 1 and argv[1] in ("claude", "agy", "codex") else "claude"
        return hook.main(agente)
    if argv and argv[0] == "cortafuegos":
        # El PreToolUse de agy: va antes de cada herramienta, y como el hook, no falla por sus argumentos.
        from . import cortafuegos
        return cortafuegos.main(argv[1:])
    if argv and argv[0] == "puerta":
        # La puerta de sin_agy (RGPD) que consulta el plugin agy: tampoco falla por sus argumentos.
        from . import sin_agy
        return sin_agy.puerta(argv[1:])
    if argv and argv[0] == "comparar":
        return _comparar(argv[1:])
    if argv and argv[0] == "env-exec":
        return envguard.exec_scrubbed(argv[1:])
    orden = "contexto"
    if argv and argv[0] in ("contexto", "revisar", "doctor", "version", "maquina", "sincronizar", "memoria", "mcp",
                            "iniciar", "mantener", "init", "demo", "surfaces", "validar", "ledger", "eval",
                            "reflexionar", "skill", "actualizar"):
        orden = argv.pop(0)
    if orden == "skill":
        if not argv or argv[0] not in ("escanear", "instalar", "revisar", "aceptar", "quitar", "reglas"):
            print("uso: agentes skill escanear|instalar|revisar|aceptar|quitar|reglas …", file=sys.stderr)
            return 2
        orden = "skill " + argv.pop(0)
    if orden == "mcp" and argv and argv[0] == "claude":
        orden = "mcp claude"
        argv.pop(0)
    if orden == "memoria":
        if not argv or argv[0] not in ("revisar", "enlazar"):
            print("uso: agentes memoria revisar|enlazar …", file=sys.stderr)
            return 2
        orden = "memoria " + argv.pop(0)

    ap = argparse.ArgumentParser(prog=f"agentes {orden}", add_help=True)
    if orden == "contexto":
        ap.add_argument("ruta", nargs="?", default=None)
        ap.add_argument("--json", action="store_true")
    elif orden == "revisar":
        ap.add_argument("--proyecto")
        ap.add_argument("--json", action="store_true")
    elif orden == "maquina":
        g = ap.add_mutually_exclusive_group()
        g.add_argument("--escribir", action="store_true", help="actualiza Cerebro/maquinas/<id>.md")
        g.add_argument("--ruta", action="store_true",
                       help="solo dice dónde va la ficha (sale con 1 si no encuentra el Cerebro); no escribe nada")
    elif orden == "sincronizar":
        ap.add_argument("--ensayo", action="store_true", help="dice qué cambiaría, sin escribir")
        ap.add_argument("--diff", action="store_true",
                        help="como --ensayo, y además enseña el texto que cambiaría en las reglas de cada agente")
    elif orden == "memoria revisar":
        ap.add_argument("--proyecto")
        ap.add_argument("--arreglar", action="store_true", help="añade al índice las notas que faltan y quita las rotas")
    elif orden == "memoria enlazar":
        ap.add_argument("--ensayo", action="store_true", help="dice qué haría, sin tocar nada")
    elif orden == "mcp":
        ap.add_argument("ruta", nargs="?", default=None)
    elif orden == "iniciar":
        ap.add_argument("ruta")
        ap.add_argument("--forzar", action="store_true", help="aunque parezca una carpeta de material")
        ap.add_argument("--sin-mcp", action="store_true", help="sin registrar los MCP en Claude")
    elif orden == "mantener":
        ap.add_argument("--ensayo", action="store_true", help="dice qué haría, sin tocar nada")
    elif orden == "mcp claude":
        ap.add_argument("--aplicar", action="store_true", help="registra los que faltan (sin esto, solo informa)")
    elif orden == "init":
        ap.add_argument("--drive", help="la raíz de Google Drive o una carpeta local (sus subcarpetas son los proyectos)")
        ap.add_argument("--maquina", help="identificador de esta máquina")
        ap.add_argument("--dev", default="~/dev", help="carpeta raíz de repos locales")
        ap.add_argument("--agentes", help="lista separada por comas de CLIs permitidos (claude,agy,codex; por "
                                          "defecto, los tres). Ninguno es obligatorio: el kit monta los que se "
                                          "permiten y están instalados")
        ap.add_argument("--solo-encargos", help="agy solo trabaja en encargos de Claude, con el plugin agy "
                                                "(solo_encargos|agy; necesita claude y agy en --agentes)")
        ap.add_argument("--sin-agy", help="proyectos (nombres del mapa, separados por comas) con los que agy no "
                                          "trabaja aquí, por el RGPD (sin_agy|…)")
        ap.add_argument("--mantenedora", action="store_true", help="marca esta máquina como mantenedora de Drive")
        ap.add_argument("--brain-template", action="store_true",
                        help="copia templates/brain/ al Cerebro: <drive>/SharedDrives/Cerebro o, con una carpeta local, "
                             "<carpeta>/Cerebro")
        ap.add_argument("--force", action="store_true", help="sobrescribe maquina.conf si ya existe")
    elif orden == "demo":
        ap.add_argument("--output", help="carpeta donde dejar el sandbox de demo")
        ap.add_argument("--keep", action="store_true", help="conserva la carpeta temporal al terminar")
    elif orden == "surfaces":
        ap.add_argument("--json", action="store_true")
    elif orden == "doctor":
        ap.add_argument("--json", action="store_true", help="la misma comprobación, en JSON (con el remedio de cada fallo)")
    elif orden == "actualizar":
        ap.add_argument("--ensayo", action="store_true", help="dice lo que haría, sin cambiar nada")
        ap.add_argument("--si", action="store_true", help="escribe las reglas de los agentes sin preguntar")
        ap.add_argument("--modulos", help="instala también estos módulos (separados por comas) y los apunta")
    elif orden == "validar":
        ap.add_argument("ruta", nargs="?", default=None)
        ap.add_argument("--surface", default=None, help="superficie (claude, agy, codex, all)")
        ap.add_argument("--strict", action="store_true", help="falla también con avisos")
        ap.add_argument("--json", action="store_true")
        ap.add_argument("--arreglar", action="store_true",
                        help="añade al AGENTS.md de la raíz una línea por cada skill sin disparador claro (enseña el diff)")
    elif orden == "ledger":
        ap.add_argument("--last", type=int, default=20)
        ap.add_argument("--kind", default=None)
        ap.add_argument("--agent", default=None)
        ap.add_argument("--since", default=None)
        ap.add_argument("--summary", action="store_true")
        ap.add_argument("--json", action="store_true")
    elif orden == "eval":
        ap.add_argument("suite", nargs="?", default=None)
        ap.add_argument("--harness", default=None)
        ap.add_argument("--rollouts", type=int, default=1)
        ap.add_argument("--save", default=None)
        ap.add_argument("--compare", default=None)
        ap.add_argument("--tag", default=None)
        ap.add_argument("--json", action="store_true")
    elif orden == "reflexionar":
        ap.add_argument("--harness", default=None)
        ap.add_argument("--ledger", dest="ledger_path", default=None)
        ap.add_argument("--eval-report", default=None)
        ap.add_argument("--handoffs", default=None)
        ap.add_argument("--eval-suite", default=None)
        ap.add_argument("--mode", choices=("isolated", "sequential", "parallel"), default="isolated",
                        help="isolated: cada propuesta sola contra la base, una detrás de otra («parallel» es su "
                             "nombre antiguo: nunca corrió en paralelo); sequential: cada una sobre las ya adoptadas")
        ap.add_argument("--rollouts", type=int, default=1)
        ap.add_argument("--aplicar", action="store_true")
        ap.add_argument("--experience-out", default=None)
        ap.add_argument("--json", action="store_true")
    elif orden in ("skill escanear", "skill instalar"):
        ap.add_argument("origen", help="una carpeta con SKILL.md, o un repositorio por https (GitHub: también /tree/…)")
        ap.add_argument("--skill", help="cuál, si el origen trae varias (por su nombre)")
        ap.add_argument("--ruta", help="la carpeta de la skill dentro del origen")
        ap.add_argument("--ref", help="la rama, la etiqueta o el commit (solo con git)")
        ap.add_argument("--llm", action="store_true",
                        help="añade el análisis con LLM, con el CLI de Claude (claude_cli); más lento")
        if orden == "skill escanear":
            ap.add_argument("--json", action="store_true")
        else:
            ap.add_argument("--forzar", action="store_true",
                            help="instálala aunque no pase (solo el usuario, en su terminal, escribiendo el nombre)")
    elif orden == "skill revisar":
        ap.add_argument("nombres", nargs="*", help="solo estas (por defecto, todas)")
        ap.add_argument("--informe", help="deja un informe en Markdown en esta ruta")
        ap.add_argument("--paralelo", type=int, default=2, help="escaneos a la vez (por defecto, 2)")
        ap.add_argument("--de-nuevo", action="store_true", help="también las que ya tienen veredicto")
    elif orden in ("skill aceptar", "skill quitar"):
        ap.add_argument("nombre")
    a = ap.parse_args(argv)

    if orden == "version":
        print(version())
        return 0
    if orden == "actualizar":
        return actualizar.actualizar(a.ensayo, a.si, a.modulos)
    if orden == "surfaces":
        if a.json:
            from dataclasses import asdict
            payload = []
            for spec in surface.list_surfaces():
                d = asdict(spec)
                d["hook_events"] = sorted(spec.hook_events)
                payload.append(d)
            print(json.dumps(payload, ensure_ascii=False, indent=2))
        else:
            print(surface.format_surfaces_table())
        return 0
    if orden == "demo":
        rc, texto_demo = demo.run_demo(output_dir=a.output, keep=a.keep)
        print(texto_demo)
        return rc
    if orden == "validar":
        objetivo = a.ruta or os.getcwd()
        if not os.path.isdir(os.path.expanduser(objetivo)):
            print(f"agentes validar: «{objetivo}» no es una carpeta", file=sys.stderr)
            return 2
        supr = [s.strip() for s in a.surface.split(",") if s.strip()] if a.surface else None
        if a.arreglar:
            try:
                nuevo, diff = validar.arreglar_triggers(os.path.expanduser(objetivo), surfaces=supr)
            except KeyError as err:
                print(f"agentes validar: {err}", file=sys.stderr)
                return 2
            if nuevo is None and diff:
                print(f"agentes validar --arreglar: {diff}", file=sys.stderr)
                return 1
            # Con --json, stdout es solo el JSON: el diff y lo que se escribió van a stderr.
            aviso = sys.stderr if a.json else sys.stdout
            if nuevo is not None:
                print(diff, end="" if diff.endswith("\n") else "\n", file=aviso)
                print(f"→ escrito {bonita(validar.escribir_triggers(os.path.expanduser(objetivo), nuevo))}\n",
                      file=aviso)
            else:
                print("agentes validar --arreglar: no hay skills sin disparador; nada que cambiar\n", file=aviso)
        try:
            res = validar.validar_arbol(objetivo, surfaces=supr)
        except KeyError as err:
            print(f"agentes validar: {err}", file=sys.stderr)
            return 2
        if a.json:
            print(json.dumps(res.a_json(), ensure_ascii=False, indent=2))
        else:
            print(validar.texto(res))
        if not res.ok or (a.strict and res.avisos):
            return 1
        return 0
    if orden == "ledger":
        eventos = ledger.leer(kind=a.kind, agent=a.agent, since=a.since, last=None if a.summary else a.last)
        if a.summary:
            res = ledger.resumen(eventos)
            print(json.dumps(res, ensure_ascii=False, indent=2) if a.json else ledger.formatear_resumen(res))
        else:
            print(json.dumps(eventos, ensure_ascii=False, indent=2) if a.json else ledger.formatear_lista(eventos))
        return 0
    if orden == "eval":
        h_dir = os.path.abspath(os.path.expanduser(a.harness or os.getcwd()))
        err_h = _validar_harness_seguro(h_dir)
        if err_h:
            print(f"agentes eval: {err_h}", file=sys.stderr)
            return 2
        suite_arg = a.suite
        if not suite_arg:
            for cand in (
                os.path.join(h_dir, "evals", "starter.json"),
                os.path.join(KIT, "templates", "brain", "evals", "starter.json"),
            ):
                if os.path.isfile(cand):
                    suite_arg = cand
                    break
        if not suite_arg:
            print("agentes eval: no se encontró suite de evaluación", file=sys.stderr)
            return 2
        try:
            inf = evaluar.ejecutar_suite(suite_arg, harness_dir=h_dir, rollouts=a.rollouts, tag=a.tag)
        except (OSError, ValueError) as err:
            print(f"agentes eval: {err}", file=sys.stderr)
            return 2
        comp = None
        if a.compare:
            try:
                with open(os.path.expanduser(a.compare), encoding="utf-8") as fh:
                    base_obj = json.load(fh)
                comp = evaluar.comparar_informes(base_obj, inf.a_json())
            except (OSError, ValueError) as err:
                print(f"agentes eval --compare: {err}", file=sys.stderr)
                return 2
        if a.save:
            evaluar.guardar_informe(inf, a.save)
        if a.json:
            payload = {"informe": inf.a_json(), "comparacion": comp} if comp is not None else inf.a_json()
            print(json.dumps(payload, ensure_ascii=False, indent=2))
        else:
            print(evaluar.formatear_informe(inf, comp))
        return 1 if (inf.fallidas or inf.errores_tecnicos) else 0
    if orden == "reflexionar":
        h_dir = os.path.abspath(os.path.expanduser(a.harness or os.getcwd()))
        err_h = _validar_harness_seguro(h_dir)
        if err_h:
            print(f"agentes reflexionar: {err_h}", file=sys.stderr)
            return 2
        if not os.path.isdir(h_dir):
            print(f"agentes reflexionar: «{h_dir}» no es una carpeta", file=sys.stderr)
            return 2
        if a.eval_suite:
            try:
                evaluar.cargar_suite(a.eval_suite)    # que una suite mala se diga ya, haya propuestas que medir o no
            except (OSError, ValueError) as err:
                print(f"agentes reflexionar: --eval-suite: {err}", file=sys.stderr)
                return 2
        try:
            inf_ref = reflexionar.reflexionar(
                harness_dir=h_dir,
                ledger_path=a.ledger_path,
                eval_report=a.eval_report,
                handoffs_dir=a.handoffs,
                eval_suite=a.eval_suite,
                modo=a.mode,
                rollouts=a.rollouts,
                aplicar=a.aplicar,
                experience_out=a.experience_out,
            )
        except (OSError, ValueError) as err:          # como «agentes eval»: un mensaje, no la traza de Python
            print(f"agentes reflexionar: {err}", file=sys.stderr)
            return 2
        if a.json:
            print(json.dumps(inf_ref.a_json(), ensure_ascii=False, indent=2))
        else:
            print(reflexionar.formatear_reflexion(inf_ref))
        # Como puerta de CI: falla si hubo algo que probar y nada mejoró una medida.
        return 1 if inf_ref.propuestas and not inf_ref.promovidas else 0
    if orden == "init":
        try:
            res = onboarding.init_maquina(
                drive=a.drive,
                maquina_id=a.maquina,
                dev=a.dev,
                agentes=a.agentes,
                solo_encargos=a.solo_encargos,
                sin_agy=a.sin_agy,
                mantenedora=a.mantenedora,
                brain_template=a.brain_template,
                force=a.force,
            )
        except ValueError as e:
            print(f"✗ no escribo la configuración: {e}", file=sys.stderr)
            return 2
        if res["wrote_conf"]:
            accion = "escrita"
        elif res["drive_added"]:
            accion = "ya existía, sin Drive: le añadí la que encontré"
        else:
            accion = "ya existía (usa --force para sobrescribir)"
        print(f"✓ configuración {accion}: {bonita(res['conf_path'])}")
        print(f"  máquina: {res['maquina']} · drive: {res['drive'] or 'no detectada'}")
        if res["sin_aplicar"]:
            print(f"  ⚠ no apliqué {', '.join(res['sin_aplicar'])}: la configuración ya existía. Cámbialo en "
                  f"{bonita(res['conf_path'])} (y después, «agentes sincronizar»)")
        if res["brain_files"]:
            print(f"  ✓ Cerebro inicializado ({len(res['brain_files'])} archivos): {', '.join(res['brain_files'])}")
        return 0
    maquina = cargar()
    if orden == "doctor":
        secciones = doctor.comprobar(maquina)
        salida, fallos = doctor.texto(secciones)
        if a.json:
            print(json.dumps(doctor.a_json(secciones), ensure_ascii=False, indent=2))
        else:
            print(salida)
        return 1 if fallos else 0
    if orden == "maquina":
        return _maquina(maquina, a.escribir, a.ruta)
    if orden == "sincronizar":
        return _sincronizar(maquina, a.ensayo or a.diff, a.diff)
    if orden.startswith("skill "):
        return _skill(maquina, orden, a)
    if orden == "memoria revisar":
        return _memoria_revisar(maquina, a.proyecto, a.arreglar)
    if orden == "memoria enlazar":
        return _memoria_enlazar(maquina, a.ensayo)
    if orden == "iniciar":
        try:
            r = iniciar.iniciar(a.ruta, maquina, forzar=a.forzar, mcp_claude=not a.sin_mcp)
        except (OSError, ValueError, RuntimeError) as e:
            print(f"agentes iniciar: {e}", file=sys.stderr)
            return 1
        print(f"{_rel(maquina, r.ruta)}:")
        for x in r.hechos or ["ya tenía su AGENTS.md y su puntero"]:
            print(f"  ✓ {x}")
        for x in r.avisos:
            print(f"  ⚠ {x}")
        return 0
    if orden == "mantener":
        lineas, fallos = mantener.mantener(maquina, a.ensayo)
        print("\n".join(lineas) if lineas else "Todo al día.")
        if not a.ensayo:
            _registro_mantener(lineas)
        return 1 if fallos else 0
    if orden == "mcp":
        return _mcp_carpeta(maquina, a.ruta or os.getcwd())
    if orden == "mcp claude":
        return _mcp_claude(maquina, a.aplicar)
    if orden == "revisar":
        r = revisar.revisar(maquina, solo=a.proyecto)
        if a.json:
            print(json.dumps(revisar.a_json(r), ensure_ascii=False, indent=2))
        else:
            print(revisar.texto(maquina, r))
        return 0
    ruta = a.ruta or os.getcwd()
    if not os.path.isdir(os.path.expanduser(ruta)):
        print(f"agentes: «{ruta}» no es una carpeta", file=sys.stderr)
        return 2
    ctx = contexto.calcular(ruta, maquina)
    if a.json:
        print(json.dumps(contexto.a_json(ctx), ensure_ascii=False, indent=2, default=str))
    else:
        print(contexto.texto(ctx))
    return 0


def _validar_harness_seguro(h_dir: str) -> Optional[str]:
    r = real(h_dir)
    if r in (real("/"), real(os.path.expanduser("~"))):
        return f"por seguridad (secrets/credenciales), pasa --harness con una carpeta de proyecto (no {bonita(r)})"
    return None


def _maquina(maquina, escribir: bool, solo_ruta: bool = False) -> int:
    ruta = ficha.ruta_ficha(maquina)
    if solo_ruta:            # para scripts como bootstrap.sh: escribirla solo si falta
        if not ruta or not os.path.isdir(maquina.cerebro or ""):
            print("agentes: no encuentro la Unidad Cerebro", file=sys.stderr)
            return 1
        print(ruta)
        return 0
    bloque = ficha.generar(maquina)
    if not escribir:
        print(bloque)
        return 0
    if not ruta or not os.path.isdir(maquina.cerebro or ""):
        print("agentes: no encuentro la Unidad Cerebro; no hay dónde escribir la ficha", file=sys.stderr)
        return 1
    actual = leer_texto(ruta)
    try:
        nuevo = ficha.fusionar(actual, maquina.id, bloque)
    except ValueError as e:
        print(f"agentes: {bonita(ruta)}: {e}", file=sys.stderr)
        return 1
    if nuevo == actual:
        print(f"= {bonita(ruta)} ya estaba al día")
        return 0
    os.makedirs(os.path.dirname(ruta), exist_ok=True)
    with open(ruta, "w", encoding="utf-8") as fh:
        fh.write(nuevo)
    print(f"✓ {bonita(ruta)} {'actualizada' if actual else 'creada'}")
    return 0


def _por_repartir(maquina) -> List[tuple]:
    """(nombre, carpeta) de las skills que se reparten a Codex y agy en esta máquina."""
    from . import codex
    salida = {}
    if instalar.skills_a_agy(maquina):
        salida.update({n: c for n, (c, _) in instalar.skills_agy_deseadas(maquina).items()})
    if maquina.permite("codex") and codex.real():
        salida.update(codex.skills_deseadas())
    return sorted(salida.items())


def _repartir(maquina) -> List[str]:
    """Lo de «agentes sincronizar» que reparte las skills, nada más: tras instalar una, que la vean Codex y agy."""
    from . import codex
    cambios = []
    if maquina.permite("codex") and codex.real():
        cambios.append(codex.planear_skills())
    if instalar.skills_a_agy(maquina):
        cambios.append(instalar.skills_agy(maquina))
    lineas = []
    for c in (c for c in cambios if c):
        que, ruta, aplicar = c
        try:
            aplicar()
            lineas.append(f"✓ {que} ({bonita(ruta)})")
        except (OSError, RuntimeError) as e:
            lineas.append(f"✗ {que}: {e} (repítelo con «agentes sincronizar»)")
    return lineas


def _skill(maquina, orden: str, a) -> int:
    from . import guardian
    try:
        if orden == "skill escanear":
            return guardian.escanear(a.origen, ref=a.ref, ruta=a.ruta, skill=a.skill, llm=a.llm, como_json=a.json)
        if orden == "skill instalar":
            return guardian.instalar(a.origen, ref=a.ref, ruta=a.ruta, skill=a.skill, llm=a.llm, forzar=a.forzar,
                                     repartir=lambda: _repartir(maquina))
        if orden == "skill revisar":
            return guardian.revisar(a.nombres or None, informe_md=a.informe, paralelo=a.paralelo, de_nuevo=a.de_nuevo)
        if orden == "skill aceptar":
            return guardian.aceptar(a.nombre)
        if orden == "skill quitar":
            return guardian.quitar(a.nombre, repartir=lambda: _repartir(maquina))
        print(json.dumps({"permissions": {"deny": guardian.reglas_claude()}}, indent=2, ensure_ascii=False))
        return 0
    except guardian.Error as e:
        print(f"✗ {e}", file=sys.stderr)
        return 2


def _sincronizar(maquina, ensayo: bool, diff: bool = False) -> int:
    t0 = time.monotonic()
    fallos = 0
    from . import guardian
    try:
        guardian.antes_de_repartir(_por_repartir(maquina), ensayo=ensayo)
    except (OSError, guardian.Error) as e:     # el guardián no para la sincronización: lo nuevo, sin escanear, espera
        print(f"✗ guardián: {e}")
        fallos += 1
    for que, ruta, aplicar in instalar.planear(maquina):
        if ensayo:
            print(f"~ {que} ({bonita(ruta)})")
            continue
        try:
            aplicar()
        except (OSError, RuntimeError) as e:
            print(f"✗ {que}: {e}")
            fallos += 1
            continue
        print(f"✓ {que} ({bonita(ruta)})")
    from . import codex
    if maquina.permite("codex") and codex.real() and codex.sin_tomllib():
        print(f"⚠ Codex: {codex.sin_tomllib()}")       # sin esto saldría 0 sin decir que no lo ha tocado
    for c in generar.planear(maquina):
        bytes_ = len(c.despues.encode("utf-8"))
        if c.error:
            print(f"✗ {c.agente}: {c.error}")
            fallos += 1
        elif not c.cambia:
            print(f"= {c.agente}: {bonita(c.ruta)} al día ({bytes_} bytes)")
        elif ensayo:
            antes = len((c.antes or "").encode("utf-8"))
            print(f"~ {c.agente}: {bonita(c.ruta)} cambiaría ({antes} → {bytes_} bytes)")
            if diff:                   # para revisarlas antes de aplicarlas: el texto, no solo los bytes
                for linea in difflib.unified_diff((c.antes or "").splitlines(keepends=True),
                                                  c.despues.splitlines(keepends=True),
                                                  fromfile=bonita(c.ruta), tofile=f"{bonita(c.ruta)} (nuevo)"):
                    print(linea, end="" if linea.endswith("\n") else "\n")
        else:
            generar.escribir(c)
            print(f"✓ {c.agente}: {bonita(c.ruta)} ({bytes_} bytes)")
    if not ensayo:
        ledger.registrar(
            "sync",
            "error" if fallos else "ok",
            detail=f"fallos={fallos}",
            duration_ms=int((time.monotonic() - t0) * 1000),
        )
    return 1 if fallos else 0


def _comparar(rutas: List[str]) -> int:
    from . import comparar
    if len(rutas) < 2:
        print("uso: agentes comparar <viejo.md> <nuevo.md> [más.md…]", file=sys.stderr)
        return 2
    textos = []
    for r in rutas:
        t = leer_texto(r)
        if t is None:
            print(f"agentes comparar: no puedo leer {r}", file=sys.stderr)
            return 2
        textos.append(t)
    total, faltan = comparar.comparar(textos[0], textos[1:])
    print(f"{total} unidades en {rutas[0]} · {total - len(faltan)} están tal cual en los nuevos · {len(faltan)} no")
    for u in faltan:
        print(f"  ✗ {u[:160]}{'…' if len(u) > 160 else ''}")
    return 1 if faltan else 0


def _registro_mantener(lineas: List[str]) -> None:
    """~/.cache/agentes/mantener.log: lo que hizo cada vuelta (se quedan las 2.000 últimas líneas)."""
    import datetime
    ruta = os.path.expanduser("~/.cache/agentes/mantener.log")
    try:
        os.makedirs(os.path.dirname(ruta), exist_ok=True)
        viejas = (leer_texto(ruta) or "").splitlines()
        sello = datetime.datetime.now().isoformat(timespec="seconds")
        nuevas = [f"{sello} {x}" for x in (lineas or ["todo al día"])]
        with open(ruta, "w", encoding="utf-8") as fh:
            fh.write("\n".join((viejas + nuevas)[-2000:]) + "\n")
    except OSError:
        pass


def _rel(maquina, ruta: str) -> str:
    base = (maquina.compartidas or "").rstrip(os.sep)
    return ruta[len(base) + 1:] if base and ruta.startswith(base + os.sep) else bonita(ruta)


def _mcp_carpeta(maquina, ruta: str) -> int:
    servidores = mcp.cargar(maquina)
    if not servidores:
        print("agentes: no hay catálogo de MCP (Cerebro/mcp.json)", file=sys.stderr)
        return 1
    r = real(os.path.abspath(os.path.expanduser(ruta)))
    locales = set(((claude.proyectos_json().get(r) or {}).get("mcpServers")) or {})
    validos = [s for s in servidores if s.vale_en(r, maquina.compartidas)]
    print(f"MCP en {_rel(maquina, r)}:")
    if not validos:
        print("  ninguno del catálogo vale aquí")
    for s in validos:
        def marca(agente):
            if agente not in s.agentes:
                return "—"
            if not s.disponible:
                return "✗ no instalado"
            if agente == "claude":
                return "✓" if s.nombre in locales or mcp._en_mcp_json(r, s.nombre) else "✗ sin registrar"
            return "✓"
        extra = " · OAuth" if s.oauth else ""
        print(f"  {s.nombre:22s} Claude {marca('claude'):16s} Codex {marca('codex'):16s} agy {marca('agy')}{extra}")
    print("  (Codex: el shim enciende estos al abrirse aquí; agy los tiene todos y el hook le dice cuáles valen)")
    return 0


def _mcp_claude(maquina, aplicar: bool) -> int:
    if not instalar.aqui("claude", maquina):
        print("agentes: Claude Code no está instalado aquí (o no se permite en «agentes|»): no hay a quién registrarle "
              "los MCP", file=sys.stderr)
        return 1
    if not mcp.cargar(maquina):
        print("agentes: no hay catálogo de MCP (Cerebro/mcp.json)", file=sys.stderr)
        return 1
    huecos = mcp.huecos_claude(maquina)
    if not huecos:
        print("Claude ya tiene registrados los MCP del catálogo en todas las carpetas de su alcance que conoce.")
        return 0
    fallos = 0
    registrados = []
    for s, carpetas in huecos:
        como = f"con «{s.registrar}»" if s.registrar else "con «claude mcp add --scope local»"
        if s.despues:
            como += f" y después «{mcp.corta(s.despues)}»"
        print(f"{'→' if aplicar else '~'} {s.nombre}: falta en {len(carpetas)} carpeta(s), {como}")
        for c in carpetas[:6]:
            print(f"    {_rel(maquina, c)}")
        if len(carpetas) > 6:
            print(f"    … y {len(carpetas) - 6} más")
        if aplicar:
            resultado = mcp.registrar_claude(s, carpetas)
            for donde, bien, mensaje in resultado:
                fallos += not bien
                if not bien or donde == "registrador":
                    print(f"    {'✓' if bien else '✗'} {donde if donde == 'registrador' else _rel(maquina, donde)}: {mensaje}")
            if any(bien for _, bien, _ in resultado):
                registrados.append(s)
    for orden, bien, _, ultima in mcp.despues_claude(registrados):
        fallos += not bien
        print(f"{'✓' if bien else '✗'} {mcp.corta(orden)}: {ultima}")
    if not aplicar:
        print("\n(Ensayo. «agentes mcp claude --aplicar» los registra; reinicia Claude en esas carpetas después.)")
    return 1 if fallos else 0


def _memoria_revisar(maquina, solo, arreglar: bool) -> int:
    problemas = 0
    for p in Mapa(maquina).proyectos():
        if solo and p.nombre.casefold() != solo.casefold():
            continue
        if p.memoria_de and not solo:      # memoria prestada: se revisa con su dueño, no dos veces
            continue
        if not p.montado or not p.memoria:
            continue
        r = memoria.revisar(p.memoria)
        if not r.existe:
            print(f"✗ {p.nombre}: no tiene memoria ({bonita(p.memoria)})")
            problemas += 1
            continue
        if arreglar and (r.sin_indice or r.rotas):
            anadidas, quitadas = memoria.arreglar(p.memoria)
            print(f"~ {p.nombre}: {anadidas} nota(s) añadidas al índice, {quitadas} línea(s) rotas quitadas")
            r = memoria.revisar(p.memoria)
        estado = "✓" if r.problemas == 0 else "✗"
        problemas += r.problemas
        extra = f" · {len(r.de_maquina)} índice(s) de máquina" if r.de_maquina else ""
        extra += f" · {len(r.handoffs)} handoff(s)" if r.handoffs else ""
        print(f"{estado} {p.nombre}: {r.notas} notas · índice de {r.lineas} líneas ({r.bytes} bytes){extra}")
        for n in r.sin_indice:
            print(f"    falta en el índice: {n}")
        for n in r.rotas:
            print(f"    línea rota: {n}")
        if r.lineas > memoria.LIMITE_LINEAS or r.bytes > memoria.LIMITE_BYTES:
            print(f"    el índice pasa de {memoria.LIMITE_LINEAS} líneas o {memoria.LIMITE_BYTES} bytes: compáctalo "
                  "(Claude Code avisa desde ahí, y desde 24,4 KB no lo carga entero)")
    return 1 if problemas else 0


def _memoria_enlazar(maquina, ensayo: bool) -> int:
    respaldo = os.path.expanduser(f"~/.claude/backups/memorias-retiradas")
    cambios = 0
    for e in memoria.plan_enlaces(Mapa(maquina)):
        nombre = os.path.basename(e.carpeta)
        if e.estado == "ya enlazada":
            continue
        if e.estado in ("sin proyecto", "otro enlace"):
            print(f"· {nombre}: {e.estado}, no la toco")
            continue
        cambios += 1
        if ensayo:
            print(f"~ {nombre}: {e.estado} → {bonita(e.destino)}")
            continue
        if not os.path.isdir(e.destino):
            print(f"✗ {nombre}: no existe {bonita(e.destino)}; no enlazo")
            continue
        memoria.enlazar(e, respaldo)
        print(f"✓ {nombre} → {bonita(e.destino)}")
    if not cambios:
        print("Todas las memorias de Claude ya apuntan a la de su proyecto.")
    elif not ensayo:
        print(f"Las carpetas de memoria que había están en {bonita(respaldo)}.")
    return 0
