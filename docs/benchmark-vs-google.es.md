# harness-jump y harness2: comparación de funciones

*[English](benchmark-vs-google.md) · Español · [Português](benchmark-vs-google.pt-PT.md)*

Este documento compara **harness-jump v0.1.0** (este repositorio) con **[google-research/harness2](https://github.com/google-research/harness2)**
en el commit `6868817`, leído como texto el 12-dic-2026.

**Sin afiliación.** harness-jump es un proyecto personal y no tiene ninguna relación con Google ni con Google Research.
harness2 es de Google LLC, con licencia Apache-2.0. Hay partes de tres archivos de harness-jump que derivan de
harness2 y siguen con su licencia. Las detalla [`third_party/harness2/README.md`](../third_party/harness2/README.md).

**Qué es cada uno.** No resuelven el mismo problema:

- **harness2** ([arXiv:2610.14224](https://arxiv.org/abs/2610.14224)) mejora el harness de un agente para cada
  tarea de un benchmark. Un modelo propone cambios y se prueban con rollouts de agentes de verdad. Otro modelo elige la
  mejor salida sin saber de qué candidato es, y se adopta el árbol que la produjo. Está hecho para evaluar (JobBench,
  LAB, WorkBuddy-Bench) y necesita Python 3.12 o 3.13.
- **harness-jump** reparte las mismas instrucciones, la misma memoria y las mismas reglas entre Claude Code, agy y
  Codex, en varias máquinas y proyectos, desde una cascada de `AGENTS.md`. Su bucle de mejora es pequeño y
  determinista. Funciona con Python 3.9 o más, sin dependencias.

No hay notas ni puntuaciones. Una versión anterior de este documento las tenía, pero eran una valoración del autor,
sin método reproducible. Ahora hay una tabla de funciones, con el archivo donde está cada una.

---

## Tabla de funciones

**sí** = lo hace · **parcial** = lo hace en parte (se explica) · **no** = no lo hace.

| Función | harness-jump | harness2 |
|---|---|---|
| Instrucciones en cascada por carpeta | **sí**: un `AGENTS.md` por nivel, con `CLAUDE.md` como puntero (`generar.py`, `hook.py`) | **parcial**: un `AGENTS.md` por árbol de harness, para una tarea |
| Tope del texto que se carga siempre | **sí**: lo comprueba y avisa. agy corta cada archivo a 24.000 bytes. En Codex mira la suma de la cascada: 32 KiB por defecto, y `sincronizar` sube `project_doc_max_bytes` a 256 KiB (`validar.check_always_on`, `codex.py`) | **sí**: lo limita a 8.000 para Codex, porque `AGENTS.md` va entero en cada turno y Codex lo corta a 32.768 bytes (`substrate/codex.py:39-46`) |
| Un disparador para cada skill | **sí**: `agentes validar` lo comprueba, y `--arreglar` añade a `AGENTS.md` una línea por cada skill que no lo tiene, sin pasar del tope y enseñando el diff (`validar.arreglar_triggers`; la idea es de harness2) | **sí**: lo repara solo, sin pasar del tope (`core/tree.py:192-213`) |
| Cortafuegos de órdenes de shell | **parcial**: en agy, un analizador de Bash revisa cada orden antes de ejecutarla (`shell.py`, `cortafuegos.py`, hook `PreToolUse`). En Codex, reglas `execpolicy` validadas con `codex execpolicy check` y un hook. Claude Code usa sus propios permisos | **no** trae uno. Un harness puede llevar sus propios hooks, que se validan (`substrate/codex.py:58-59`). En opencode limita las carpetas que se leen fuera del espacio de trabajo (`substrate/opencode.py:277-285`). Su README avisa de que el ejecutor tiene red sin restricciones (`README.md:166-171`) |
| El sandbox de Codex | **lo respeta** por defecto. Se apaga solo en las máquinas que lo piden (`sandbox_codex\|apagar`), y entonces lo que queda son las reglas `execpolicy` y el hook | **lo apaga** siempre: `--dangerously-bypass-approvals-and-sandbox` (`substrate/codex.py:166`) |
| Variables de entorno sensibles | **sí**: `agentes env-exec` las quita antes de lanzar una herramienta (`envguard.py`, derivado de harness2). `figma-puente` lo usa. `codex-shim` tiene su propia lista en bash, que hay que mantener a la par | **sí**: `scrub_env` (`config.py`) |
| Memoria entre sesiones | **sí**: dos niveles (la del sistema y la de cada proyecto), un índice `MEMORY.md` y `handoffs/` (`memoria.py`) | **parcial**: una biblioteca de harnesses adoptados por dominio, con su `INDEX.md` (`core/library.py:15-24`) |
| Filtro de secretos antes de escribir | **sí**: tacha claves y tokens con forma conocida en el ledger, el reflector y `EXPERIENCE.md`, y `agentes validar` avisa si encuentra uno (`secretos.py`) | **no**: no busca secretos en lo que escribe. Lo que vigila, antes de que un contexto llegue a un modelo, es que no lleve los archivos con las respuestas del benchmark (`assert_no_leak_paths`, `core/context.py:399-400`). Las claves de API las quita del entorno (`scrub_env`) |
| Propuestas de mejora | **parcial**: plantillas, una nota de memoria por cada señal del ledger, de las evals, de la validación o de los handoffs (`reflexionar.proponer`). No hay un modelo que proponga | **sí**: las escribe un modelo (`core/proposer.py`, `core/recursion.py`) |
| Prueba de cada propuesta | **parcial**: en una copia del harness, con la validación estática y una suite determinista (cortafuegos, hook y validación). No ejecuta ningún agente | **sí**: rollouts de agentes sobre la tarea, en paralelo (`core/recursion.py:314-351`) |
| Cuándo se adopta una propuesta | **solo si la suite mide una mejora**. Lo demás queda como «sin efecto observado», «empeora», «sin medir» o «descartada» (`reflexionar._evaluar_sandbox`) | cuando un modelo elige su salida como la mejor de las finales, sin saber de qué candidato es cada una (`core/selection.py`) |
| Modos | `isolated` (cada propuesta, sola contra la base) y `sequential` (cada una sobre las ya adoptadas). Las dos van una detrás de otra. `parallel`, el nombre de antes, es ahora un alias de `isolated` | `parallel`, de anchura: k candidatos generales y k del dominio, y k composiciones con la misma evidencia. `sequential`, de profundidad: k pasos de proponer, probar y componer, uno sobre otro (`README.md:141-158`, `core/recursion.py`) |
| Registro de experiencia | **sí**: cada vuelta va a `EXPERIENCE.md`, con lo que se midió y como mucho una lección (cue, lesson, evidence y confidence) o `NO_ENTRY`, y un índice de lecciones arriba (`reflexionar.py`). La idea y el esquema vienen de harness2, pero los textos son propios | **sí**: por cada componente que cambió, un veredicto leído en las trayectorias (*helped*, *hurt*, *no observed effect* o *confounded*), y como mucho una lección con el mismo esquema, o `NO_ENTRY`. Se guarda junto al árbol adoptado (`core/prompts.py:1122-1160`, `core/library.py:15-24`) |
| Evaluación | **sí**: `agentes eval`, con tareas deterministas y un juez externo opcional (`judge_cmd`). Un fallo técnico cuenta como `None`, nunca como 0. Admite varios rollouts y `--compare`. Las tareas van en secuencia (`evaluar.py`) | **sí**: el juez puntúa la salida de un agente, y un fallo suyo es `None`, nunca 0 (`core/judge.py:17`) |
| Superficies declarativas (`SurfaceSpec`) | **sí**: claude, agy y codex (`surface.py`; los campos derivan de harness2) | **sí**: codex y opencode (`substrate/codex.py`, `substrate/opencode.py`) |
| Varias máquinas y proyectos | **sí**: un `maquina.conf` por máquina y las rutas de Google Drive en ChromeOS y macOS. Normaliza los nombres a NFC. `agentes init --drive` también admite una carpeta local, sin Google Drive (`maquina.py`, `onboarding.py`) | **no**: no es su propósito |
| MCP por carpeta | **sí**: un catálogo `mcp.json` con alcance por carpetas, adaptado a los tres CLIs (`nombre_agy` corta los nombres largos para agy) y encendido por carpeta en Codex (`mcp.py`, `bin/codex-shim`) | **no** |
| Diagnóstico de la instalación | **sí**: `agentes doctor [--json]`, con el remedio de cada fallo y las versiones de los CLIs con las que se probó (`doctor.py`, `versiones.py`) | **parcial**: `harness2-check` revisa un benchmark instalado antes de ejecutarlo, y `harness2-setup` lo instala (`cli/check.py`, `cli/setup.py`) |
| Demo sin credenciales | **sí**: `agentes demo`, con 10 comprobaciones de la instalación en un sandbox (`demo.py`) | **sí**: `harness2-demo` ejecuta los dos modos de recursión con editores deterministas y ejecuciones reales de Python, sin credenciales de modelos (`cli/demo.py`, `README.md:93-94`) |
| Instalación | `bootstrap.sh`, un solo comando que clona y lo instala todo; `./install.sh` desde un clon, o `pipx install`. Sin dependencias, Python 3.9 o más (`pyproject.toml`) | `pip`, con Python 3.12 o 3.13. Tiene extras opcionales (`pyproject.toml`) |
| Versión de Codex | probado con codex-cli 0.163 (`versiones.py`) | fija la 0.144.6 (`config.py:159`) |

---

## Lo que harness-jump toma de harness2

- **Código derivado, con licencia Apache-2.0:**
  - la marca de ejecución completa (`runmark.py`);
  - los campos de `SurfaceSpec` y `normalize_rel` (`surface.py`);
  - el nombre y la firma de `scrub_env` (`envguard.py`).

  Cada archivo lo dice en su cabecera, y los cambios están en [`third_party/harness2/README.md`](../third_party/harness2/README.md).
- **Ideas, sin su código:**
  - un fallo técnico de evaluación es `None` y no 0;
  - lo que una propuesta no toca se hereda del harness;
  - los nombres *Propose → Probe → Compose*;
  - el esquema de la lección (cue, lesson, evidence, confidence) con `NO_ENTRY`;
  - reparar los disparadores de las skills sin pasar del tope.

## Lo que harness2 hace y harness-jump no

- Proponer con un modelo y probar con agentes de verdad: harness-jump no ejecuta ningún agente para medir.
- Lanzar rollouts y propuestas en paralelo.
- Guardar el árbol entero que se adoptó para cada tarea, en una biblioteca por dominio.
- Elegir la mejor salida con un modelo que no sabe de qué candidato es cada una.
- Escribir qué efecto tuvo en la ejecución cada componente que cambió, leyendo las trayectorias, y marcar como
  *confounded* lo que no se puede atribuir. harness-jump solo mide cuánto cambia la puntuación con cada propuesta, que
  toca siempre un solo archivo.

## Lo que harness-jump hace y harness2 no

- Revisar cada orden de shell antes de ejecutarla, en agy, y llevar reglas `execpolicy` a Codex.
- Mantener las mismas reglas, la misma memoria y el mismo catálogo de MCP en tres CLIs y en varias máquinas, desde
  Google Drive o desde una carpeta local.
- Respetar el sandbox de Codex por defecto.

---

## Fuentes

Todas consultadas el 12-dic-2026:

- El código de harness2, en el commit `6868817`, leído como texto. Las rutas de la tabla con `:línea` son de ese commit.
- https://github.com/google-research/harness2
- https://github.com/google-research/veriharness ([arXiv:2610.00972](https://arxiv.org/abs/2610.00972)): no se compara aquí.
- https://arxiv.org/abs/2610.14224

**Qué se ha probado.** El código de harness-jump se prueba en la CI, en Ubuntu 24.04 con Python 3.9, 3.11 y 3.13, y
el paquete se construye e instala con Python 3.9 y 3.13. Los tests también se han pasado en ChromeOS con Linux
(Debian 13, Python 3.13). Las rutas de macOS tienen tests, pero este repositorio no se ha probado en un Mac. Los
recuentos de tests están en la [salida de la CI](https://github.com/elchamoluso/harness-jump/actions/workflows/ci.yml), no copiados a mano.
