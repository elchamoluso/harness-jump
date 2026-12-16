<picture>
  <source media="(prefers-color-scheme: dark)" srcset="design/assets/banners/readme-dark.svg">
  <img alt="harness-jump: un cerebro portátil para tus agentes de código" src="design/assets/banners/readme-light.svg">
</picture>

# harness-jump

*[English](README.md) · Español · [Português](README.pt-PT.md)*

> **Un único cerebro portátil en Google Drive para Claude Code, OpenAI Codex y Antigravity (`agy`).**
> Inicia sesión en Google Drive en cualquier ordenador, ejecuta `./install.sh` + `agentes init`, y todos tus agentes comparten la misma cascada de `AGENTS.md`, memoria en dos niveles, handoffs, servidores MCP y cortafuegos determinista — con **cero archivos de configuración local ensuciando Drive**.

[harness-jump.dev](https://harness-jump.dev/es/) · [Mapa Visual Interactivo](docs/architecture-map.es.html) · [Guía de Arquitectura](docs/architecture.es.md) · [Benchmark vs. Google Research](docs/benchmark-vs-google.es.md)

---

## Qué problema resuelve

Trabajar con varios agentes de código en Linux, macOS y ChromeOS sobre carpetas de Google Drive rompe rápidamente la coherencia:
- **Cada CLI lee distinto:** Claude ignora `AGENTS.md` cuando hay un `CLAUDE.md` encima; Codex trunca `AGENTS.md` en silencio a 32 KiB y no sube por carpetas que no son git; `agy` corta a 24 KB y no camina hacia arriba sin `.git`.
- **Google Drive no es git:** dejar `.claude/`, `.gemini/` o `graphify-out/` dentro de Unidades compartidas sincroniza cachés locales y tokens propios de cada máquina con clientes o compañeros.
- **Las instrucciones en texto no son controles:** con aprobaciones relajadas, los agentes ejecutan órdenes peligrosas salvo que existan shims y cortafuegos deterministas antes de la herramienta.

`harness-jump` separa **el estado en la nube** (plano de control `Cerebro` + `AGENTS.md`, `memoria/`, `handoffs/` por proyecto) de **los adaptadores locales** (Python 3.9+ puro, cero dependencias externas).

---

## Un harness, tres agentes

Ningún agente es obligatorio, tampoco Claude Code: basta con uno de los tres. El kit monta solo los agentes que la
máquina permite (`agentes|…` en `~/.config/agentes/maquina.conf`; por defecto, los tres) **y** que están instalados.
Uno que se permite y no está instalado no recibe nada, `agentes doctor` lo apunta, y el siguiente
`agentes sincronizar` lo monta en cuanto esté. `agentes doctor` solo da un fallo si no hay ninguno instalado.

| Agente | Papel | Qué le da el kit |
|---|---|---|
| Claude Code | Opcional | Reglas, memoria, el hook `SessionStart`, las reglas `permissions.deny` del guardián y los servidores MCP de tu catálogo |
| OpenAI Codex | Opcional | Reglas, hooks, reglas `execpolicy`, skills y servidores MCP (su `config.toml` necesita Python 3.11+) |
| agy (Antigravity CLI) | Opcional, de una de tres maneras | Mira abajo |

agy entra de una de tres maneras:

1. **Sin agy.** No lo instales, o déjalo fuera de `agentes|` (`--agentes claude,codex`).
2. **agy por su cuenta** (lo de siempre cuando está instalado): sus reglas, los hooks con el cortafuegos, las skills
   curadas y los servidores MCP de tu catálogo. Claude también puede pasarle trabajo con el
   [plugin agy](https://github.com/elchamoluso/agy-plugin-cc).
3. **agy como ejecutor de Claude** (`solo_encargos|agy`, o `--solo-encargos agy` al instalar): agy solo trabaja en los
   encargos que le da Claude con el [plugin agy](https://github.com/elchamoluso/agy-plugin-cc), y Claude planifica y
   revisa. Fuera de un encargo, su cortafuegos le niega todas las herramientas; dentro, solo escribe en las carpetas del
   encargo, y se le niegan las herramientas MCP y `git push`. El kit le pone un bloque corto de reglas y sus hooks, y
   nada más. Necesita `claude` en `agentes|` y el plugin, que instalas tú desde tu terminal (los agentes no pueden
   instalar plugins), y después `/agy:setup` dentro de Claude Code:

   ```bash
   claude plugin marketplace add elchamoluso/agy-plugin-cc
   claude plugin install agy@agy-marketplace --scope user
   ```

Los proyectos con los que agy no debe trabajar (por privacidad o por el RGPD) van en `sin_agy|ClientA,ClientB`
(`--sin-agy`): ni encargos en sus carpetas, ni herramientas que las toquen, ni su contexto en el hook de inicio. Y las
reglas de agy nombran `figma-puente` (Figma a través de Codex o de Claude) solo cuando tu catálogo de MCP le da Figma a
Codex o a Claude.

---

## Arquitectura en 4 capas

1. **Plano de Control en la Nube (`templates/brain/` → `SharedDrives/Cerebro/`)**
   - `AGENTS.md` (reglas comunes), `proyectos.json` (mapa de proyectos, silos, memoria delegada `@Project`), `mcp.json` (catálogo MCP por globs), `rules.json` (reglas configurables del cortafuegos), `sub_agents/*/AGENT.md` (subagentes declarativos), `evals/starter.json`, `maquinas/*.md` y `memoria/`.
2. **Motor Core sin dependencias (`lib/agentes/`; todos sus módulos están en [`docs/architecture.md`](docs/architecture.es.md))**
   - `surface.py`: registro declarativo `SurfaceSpec` (`claude`, `codex`, `agy`).
   - `runmark.py`: escrituras atómicas (`fsync` + `os.replace`) y huella SHA-256 de árbol.
   - `envguard.py`: saneamiento de entorno por subproceso (`scrub_env` + `agentes env-exec`).
   - `validar.py`: validador estático para `hooks.json` (esquemas y eventos PascalCase), `SKILL.md` (autotriggers), comprobación de sintaxis Python en memoria (sin `__pycache__`), referencias a scripts y `sub_agents/*/AGENT.md`.
   - `ledger.py`: ledger JSONL sin colisiones (`~/.cache/agentes/ledger.jsonl`) para ejecuciones, cortafuegos, sincronización y evaluaciones.
   - `evaluar.py`: evaluador conductual desacoplado (`agentes eval`) con `None` estricto en fallos técnicos y detección de discrepancias en múltiples ejecuciones.
   - `reflexionar.py`: bucle de experiencia *Propose → Probe → Compose* (`agentes reflexionar`) con verificación en sandbox; solo se adoptan las mejoras medidas, y `EXPERIENCE.md` dice lo que se midió.
   - No metas datos de Google Workspace (lo que llega por sus API, `gws` o sus servidores MCP) en las suites de evaluación, en `reflexionar` ni en `EXPERIENCE.md`: la *Workspace AI Tools Addendum* de Google prohíbe usarlos para entrenar, ajustar o evaluar modelos.
   - `generar.py`, `hook.py`, `memoria.py`, `mcp.py`, `revisar.py`, `mantener.py`, `doctor.py`, `onboarding.py`, `demo.py`.
3. **Escudos y Shims Deterministas (`~/.local/bin/`)**
   - `cortafuegos.py` + `shell.py`: parser real de Bash (comillas, heredocs, `$(...)`, `eval`, `xargs`, `find -exec`, redirecciones) aplicando `rules.json` y bloqueo de `~/secrets`. `caminos.py` sigue cada ruta hacia `~/secrets` como la abriría el sistema (llaves, comodines, enlaces, `cd` y `-C`) y niega lo que no puede seguir hasta el final. `largas.py` (lo escribe `scripts/largas.py` desde el `--help` de cada herramienta) lista todas las opciones largas, para leer una abreviatura como `cp --target-dir` igual que el programa.
   - `guardian.py`: el guardián de las skills. [SkillSpector](https://github.com/NVIDIA/SkillSpector) (un módulo opcional) escanea cada skill antes de que la reciba un agente. `agentes skill instalar`, que solo lanzas tú (si lo intenta un agente, se niega), la deja en cuarentena, la escanea y solo instala lo que pasa; la que no pasa entra solo de tu mano, desde tu terminal. `sincronizar` escanea las nuevas o cambiadas antes de repartirlas a Codex y agy (con enlaces; la que no debe usarse por un enlace, como security-audit, va copiada a Codex, y la copia se renueva cuando cambia). Ningún agente instala skills, plugins ni servidores MCP por su cuenta: el cortafuegos (agy), las reglas de `execpolicy` (Codex) y `permissions.deny` (Claude) bloquean las órdenes que instalan y las escrituras donde viven.
   - `codex-shim`: limpia tokens ajenos del host por defecto (`AGENTES_NO_SCRUB=1` como escape) y activa servidores MCP por carpeta dinámicamente (`-c mcp_servers.<name>.enabled=true`).
   - `figma-puente`: delega llamadas a MCP externos con canales de entorno saneados.
4. **Módulos Opcionales (`modules/`)**
   - [`modules/gws-cuentas`](modules/gws-cuentas/README.es.md): multicuenta Google automática por carpeta para `gws`, `gcloud`, `gsutil`, `bq` y `clasp` (MIT). `gcuenta estado` avisa también si gcloud guarda registros en disco, y `gcuenta purgar <id>` borra lo que la máquina guarda de una cuenta que dejas.
   - [`modules/graphify-global`](modules/graphify-global/README.es.md): grafos AST + Markdown fuera de Drive y sin llamadas a LLM.
   - [`modules/skillspector`](modules/skillspector/README.es.md): instala el escáner del guardián, SkillSpector de NVIDIA (Apache-2.0), con su versión fijada y aislado con uv y Python 3.13, fuera de tu `PATH`.
   - [`modules/security-audit`](modules/security-audit/README.es.md): la skill security-audit de Cloudflare (MIT) para Claude Code y Codex, fijada en un commit y pasada por el guardián. Nunca corre sola: la auditoría la pides tú, y la skill te dice antes lo que cuesta.
   - [`modules/rutas-jump`](modules/rutas-jump/README.es.md): atajos `cd-*` a cada carpeta de tus raíces de Drive, que se regeneran solos cuando cambian, un dashboard web local (solo 127.0.0.1) para recorrer el árbol y copiar el comando que abre tu agente en cualquier carpeta, y una extensión de Chrome que hace lo mismo desde la web de Google Drive (Dropbox y OneDrive, experimentales): un panel lateral y un botón en la página de la carpeta. La extensión solo habla con el dashboard en 127.0.0.1 y nunca ejecuta nada (bash + Node).

**rutas-jump en uso** (datos de demostración): la extensión de Chrome en una carpeta de Google Drive, con su panel
lateral y el botón de la página, y el dashboard local. En los dos, agy sale en gris porque no está instalado en esta
máquina.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/screenshots/extension-dark.es.webp">
  <img alt="La extensión de Chrome de rutas-jump en una carpeta de Google Drive: el panel lateral arma el comando que abre Claude Code en esa carpeta, con agy en gris porque no está instalado, y el botón de la página lo copia" src="docs/screenshots/extension-light.es.webp" width="880">
</picture>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/screenshots/dashboard-dark.webp">
  <img alt="El dashboard de rutas-jump en 127.0.0.1: el árbol de carpetas de una Drive, cada una con su alias cd-* y un botón que copia el comando para abrir Claude Code en ella; en la barra lateral, agy sale en gris porque no está instalado" src="docs/screenshots/dashboard-light.webp" width="880">
</picture>

---

## Design system

harness-jump tiene identidad propia: **Phidi**, una araña saltadora que ancla un hilo de seguridad antes de saltar (un
salto con arnés), Lexend y Martian Mono, y una paleta turquesa medida para el contraste (AA o más en claro y en oscuro)
y para el daltonismo. Todo lo de [`design/`](design/README.es.md) sale de código: los tokens (JSON → CSS), el logo, los
favicons, los iconos de la extensión, los banners y los componentes CSS que comparten el dashboard de rutas-jump y la
extensión de Chrome. Abre `design/index.html` para verlo en vivo.

---

## Instálalo con tu agente

Abre Claude Code, Codex o cualquier agente de código con terminal en la máquina, y dile:

> Descarga con curl https://harness-jump.dev/es/install.md a una carpeta temporal, léelo entero y síguelo;
> entrevístame antes de cambiar nada.

Primero mira tu sistema (el sistema operativo, los agentes que tienes, Google Drive o una carpeta normal, una
instalación anterior), te pregunta solo lo que no pudo ver, te enseña el plan con sus órdenes exactas, y no cambia nada
hasta que digas que sí. Copia lo que toca y acaba con lo que te queda a ti, como tus logins. El prompt que sigue es
[docs/install-with-an-agent.es.md](docs/install-with-an-agent.es.md); si la web no responde, también está en
`https://raw.githubusercontent.com/elchamoluso/harness-jump/main/docs/install-with-an-agent.md`.

---

## Inicio rápido (30 segundos, sin credenciales)

```bash
git clone https://github.com/elchamoluso/harness-jump.git ~/dev/harness-jump
cd ~/dev/harness-jump

# 1. Ejecuta la demo offline en sandbox (sin Google Drive ni API keys)
python3 -I bin/agentes demo

# 2. Inspecciona la tabla declarativa SurfaceSpec
python3 -I bin/agentes surfaces

# 3. Instala la CLI `agentes` en local e inicializa tu máquina
./install.sh
agentes init --brain-template
agentes doctor
agentes sincronizar
```

### Con un solo comando

`bootstrap.sh` hace toda la instalación de una vez. Clona el repo en `~/dev/harness-jump`, o lo pone al día con un
avance rápido (solo si está limpio y en `main`; si no, se para sin tocar nada). Crea `maquina.conf` con `agentes init`
si no la hay, corre `install.sh` y los módulos que pidas, y escribe la ficha de la máquina
(`Cerebro/maquinas/<id>.md`) si falta. Después enseña lo que cambiaría `agentes sincronizar`, lo aplica si dices que sí,
y acaba con `agentes doctor`. Puedes repetirlo cuando quieras: pone al día el clon, vuelve a instalar los módulos que ya
tienes (los apunta en `~/.config/agentes/modulos`) y deja tu configuración y la ficha como están.

```bash
curl -fsSL https://harness-jump.dev/install.sh | bash -s -- --brain-template
```

La web solo redirige al `bootstrap.sh` de GitHub (`main`). Si no responde, pon
`https://raw.githubusercontent.com/elchamoluso/harness-jump/main/bootstrap.sh` en la misma orden.

- `--brain-template` crea tu cerebro (`Cerebro/`) a partir de `templates/brain`. Quítalo si ya tienes uno: nunca pisa
  un archivo, pero añade los de la plantilla que le falten.
- `--ensayo` (simulacro) dice lo que haría y no cambia nada.
- `--modulos gws-cuentas,graphify-global` añade módulos (`skillspector` va siempre antes que `security-audit`).
- `--drive <folder>` usa una carpeta local en lugar de Google Drive (mira más abajo).
- `--agentes claude,codex`, `--solo-encargos agy` y `--sin-agy ClientA,ClientB` eligen los agentes y cómo entra agy
  ([Un harness, tres agentes](#un-harness-tres-agentes)). Van a una `maquina.conf` nueva: si ya la hay, se queda como
  está, y el instalador dice qué líneas cambiar.
- `--si` aplica las reglas de los agentes sin preguntar. Sin una terminal donde preguntarte, te las enseña y las deja
  para ti.
- `bash bootstrap.sh --ayuda` lista todas las opciones. Para leerlo antes de ejecutarlo, guárdalo primero con `curl -o`.

### Actualizar

Un solo comando, en tu terminal:

```bash
agentes actualizar
```

Trae lo nuevo de GitHub a tu clon (solo con un avance rápido, y solo si está limpio y en `main`: si no, se para sin
tocar nada), te dice qué cambia y vuelve a pasar el `bootstrap.sh` nuevo con los módulos que ya tiene la máquina. Si
el servidor del panel de rutas-jump estaba en marcha, vuelve con el código nuevo. Si no hay nada nuevo y la última
instalación terminó, no hace nada. `--ensayo` dice lo que haría, `--si` aplica sin preguntar las reglas de los
agentes y `--modulos` añade módulos. Si lo instalaste con pipx, es `pipx upgrade harness-jump`.

### Como paquete

`install.sh` enlaza el `bin/agentes` del clon en `~/.local/bin`. Si prefieres no guardar un clon, instala el paquete
con [pipx](https://pipx.pypa.io/), que lo deja en un entorno propio:

```bash
pipx install git+https://github.com/elchamoluso/harness-jump.git     # o «pipx install .» desde un clon
agentes init --brain-template
```

El paquete no tiene dependencias (solo la biblioteca estándar, Python 3.9 o más) y lleva dentro sus plantillas y sus
shims. Gestionar el `~/.codex/config.toml` de Codex necesita Python 3.11+ (`tomllib`); con 3.9 y 3.10 funciona todo
lo demás, y `agentes sincronizar` y `agentes doctor` dicen que ese archivo se queda sin tocar.
Como `python3 -I bin/agentes`, el `agentes` que crea pipx nunca importa nada de la carpeta desde la que lo lanzas, que
a menudo es de la Drive, ni de tu `PYTHONPATH`: es un lanzador de shell (`bin/agentes-paquete`) que arranca el Python
del paquete con `-I`. Si llamas al módulo directamente, no quites el `-I`: `python3 -I -m agentes`.
Los módulos opcionales (`modules/`) se instalan desde un clon, con su propio `install.sh`.

### Sin Google Drive

Google Drive es donde vive el cerebro en las máquinas del autor, no un requisito. `agentes init --drive <folder>`
acepta cualquier carpeta local: si no tiene dentro la estructura de Google Drive (ni `SharedDrives` ni `MyDrive`), sus
subcarpetas son tus proyectos y el cerebro va en `<folder>/Cerebro`. Con `--brain-template`, parte de
`templates/brain`.

```bash
agentes init --drive ~/work --brain-template     # ~/work/Cerebro, y ~/work/<proyecto> por proyecto
```

---

## Comandos clave

| Comando | Propósito |
|---|---|
| `agentes demo` | Ejecuta una verificación offline de 10 comprobaciones en un sandbox temporal |
| `agentes init [--drive PATH] [--agentes A,B] [--solo-encargos agy] [--sin-agy P,Q] [--brain-template]` | Crea `~/.config/agentes/maquina.conf` y, opcionalmente, inicializa `Cerebro/`. `PATH` puede ser un montaje de Google Drive o cualquier carpeta local. Rechaza cualquier combinación de agentes que `maquina.conf` no admita y, en ese caso, no escribe nada |
| `agentes doctor [--json]` | Comprueba la instalación en esta máquina: cada fallo y aviso dice qué ejecutar para arreglarlo; avisa si la versión de una CLI no está entre las probadas con el kit y si el archivo de credenciales de un agente no es solo tuyo (mira los permisos, nunca el contenido, y no cambia nada) |
| `agentes actualizar [--ensayo] [--si] [--modulos A,B]` | Actualiza harness-jump con un solo comando: avance rápido del clon desde GitHub (se detiene si el clon tiene cambios tuyos), muestra qué cambió y repite la instalación con los módulos de esta máquina |
| `agentes surfaces [--json]` | Imprime la matriz declarativa `SurfaceSpec` de las CLI soportadas |
| `agentes validar [path] [--surface S] [--strict] [--arreglar]` | Valida hooks, skills, scripts Python en memoria, referencias y `sub_agents/*/AGENT.md`; comprueba que ninguna CLI trunque en silencio los `AGENTS.md` que carga siempre (agy por archivo a 24.000 bytes, Codex en toda la cascada) y que ninguno esté vacío; avisa de cualquier cosa con aspecto de secreto en los archivos que el harness carga o guarda como memoria. `--arreglar` añade una línea al `AGENTS.md` raíz por cada skill sin disparador claro y muestra el diff |
| `agentes ledger [--last N] [--kind K] [--summary]` | Consulta el ledger JSONL de ejecuciones, cortafuegos, sincronizaciones y evaluaciones |
| `agentes eval [suite] [--harness DIR] [--rollouts N]` | Ejecuta evaluaciones conductuales desacopladas (`None` ante fallos técnicos) con comparación frente a referencia |
| `agentes reflexionar [--harness DIR] [--eval-suite S] [--mode isolated\|sequential] [--aplicar]` | Ejecuta *Propose → Probe → Compose*: una propuesta solo se adopta si la suite de evaluación mide una mejora (sin suite no se adopta nada), y cada ejecución va al `EXPERIENCE.md` del proyecto con lo medido y como mucho una lección (señal, lección, evidencia, confianza) o `NO_ENTRY`, más un índice de las lecciones adoptadas. Sale con 1 si había algo que probar y nada mejoró. Las propuestas se prueban una tras otra (`isolated`, antes llamado `parallel`); si dos o más ganan por separado, se miden también juntas y solo se adoptan juntas si la mezcla supera a la mejor, si no se adopta solo la mejor. Una nota de memoria actualiza también `MEMORY.md` dentro del sandbox, de modo que lo adoptado es exactamente lo medido |
| `agentes [contexto] [path] [--json]` | Muestra el proyecto resuelto, la cascada de Drive, la memoria, los handoffs y el estado de MCP |
| `agentes sincronizar [--ensayo\|--diff]` | Compila de forma atómica las instrucciones globales, los hooks, las reglas y las skills curadas; `--diff` enseña el texto que cambiaría, sin escribir |
| `agentes skill escanear\|instalar <origin> [--skill N] [--ruta P] [--ref R] [--llm]` | Copia una skill (una carpeta local o un repo git `https://`) a una cuarentena, la escanea con SkillSpector e informa de lo encontrado; `instalar` la instala si pasa, para Claude, Codex y agy. Salida 0 segura, 1 precaución (instalada), 3 bloqueada, 2 error. `instalar` es solo para ti (a un agente se le niega), y `--forzar` solo desde tu propia terminal |
| `agentes skill revisar [names] [--informe F]` · `aceptar <name>` · `quitar <name>` · `reglas` | Escanea las skills ya instaladas (las de Claude, las de sus plugins, las de Codex y las de agy) · deja pasar de tu mano una que falló · quita una que instaló el guardián de Claude, Codex y agy (solo tú) · imprime las `permissions.deny` del guardián para un `settings.json` que mantienes a mano |
| `agentes revisar [--proyecto P]` | Audita toda la Drive en busca de `AGENTS.md` ausentes, enlaces rotos, handoffs sueltos o skills y subagentes no válidos |
| `agentes iniciar <path>` | Inicializa una carpeta de trabajo con un borrador de `AGENTS.md` y el puntero `CLAUDE.md` |
| `agentes mantener [--ensayo]` | Ejecuta el mantenimiento periódico (borradores, punteros, `handoffs.md`, copias de seguridad) |
| `agentes env-exec [--channel CH] -- <cmd...>` | Ejecuta un subproceso limpiando los secretos del host |

### El sandbox de Codex

`agentes sincronizar` fija unas pocas claves del `~/.codex/config.toml` global de Codex (hasta dónde sube a leer
`AGENTS.md`, el nombre alternativo, las marcas de raíz de proyecto, las memorias propias de Codex apagadas y los
servidores MCP de tu catálogo) y respeta todo lo demás. **Por defecto, no toca el sandbox de Codex.** Donde su sandbox
de escritura no puede funcionar (en un montaje FUSE de Google Drive puede que ni arranque), puedes apagarlo en esa
máquina con `sandbox_codex|apagar` en `~/.config/agentes/maquina.conf`: entonces `sincronizar` pone
`sandbox_mode = "danger-full-access"`, y Codex ejecuta las órdenes sin sandbox, con solo las reglas `execpolicy` del kit
y su hook de por medio.

Todo esto necesita Python 3.11 o más, que trae `tomllib`. Con Python 3.9 y 3.10, `sincronizar` deja el `config.toml` sin
tocar (así que ni `sandbox_codex|apagar` ni los servidores MCP llegan a Codex) y lo dice en una línea `⚠ Codex:`;
`doctor` también lo avisa.

### Los ajustes de Claude en la Drive

Si tu `~/.claude/settings.json` está en Google Drive (un enlace, como en la Mac del autor), el kit no lo escribe nunca.
`sincronizar` y `doctor` dicen qué le falta, y lo pones tú a mano, una vez: el hook `SessionStart`
(`agentes hook claude`), el ajuste con el que Claude lee `AGENTS.md` y las reglas `permissions.deny` del guardián, que
imprime `agentes skill reglas`.

---

## Tests

```bash
# Suite principal (tests unitarios y de integración en carpetas temporales aisladas; también bootstrap.sh, en un HOME temporal)
bash tests/ejecutar.sh

# Suites de módulos opcionales
bash modules/gws-cuentas/tests/resolver.sh && bash modules/gws-cuentas/tests/shim.sh && bash modules/gws-cuentas/tests/gcuenta.sh && bash modules/gws-cuentas/tests/alias.sh
bash modules/graphify-global/tests/resolver.sh && bash modules/graphify-global/tests/shim.sh
bash modules/rutas-jump/tests/ejecutar.sh   # todas las suites de rutas-jump, también la de la extensión; necesita node
bash modules/skillspector/tests/ejecutar.sh # el escáner del guardián: install.sh con un uv falso, y el de verdad si está
bash modules/security-audit/tests/ejecutar.sh # agentes, git y node falsos; después, el guardián de verdad si hay SkillSpector

# El paquete: se construye, se instala en un entorno limpio y se usa como lo haría alguien nuevo (el build necesita red)
python3 -m build --outdir dist . && python3 -m venv /tmp/hj && /tmp/hj/bin/pip install dist/*.whl
bash tests/paquete.sh /tmp/hj/bin/agentes
```

---

## Licencia e inspiración

harness-jump se distribuye bajo la [licencia MIT](LICENSE).

Las especificaciones declarativas de cada superficie, las marcas atómicas de ejecución completa, la evaluación que da
`None` en vez de `0` ante un fallo técnico y el bucle *Propose → Probe → Compose* se inspiran en
[`harness2`](https://github.com/google-research/harness2) ([arXiv:2610.14224](https://arxiv.org/abs/2610.14224)) y
[`veriharness`](https://github.com/google-research/veriharness) ([arXiv:2610.00972](https://arxiv.org/abs/2610.00972)),
de Google Research. harness-jump no tiene relación con Google.
[docs/benchmark-vs-google.es.md](docs/benchmark-vs-google.es.md) compara los dos.

### Código de terceros

Unas pocas partes pequeñas de tres archivos derivan del código de harness2, en el commit `6868817` (Copyright 2026
Google LLC, licencia Apache 2.0):

| Archivo | Parte derivada | De |
|---|---|---|
| `lib/agentes/runmark.py` | La marca de ejecución completa y las huellas que guarda | `harness2/core/runmark.py` |
| `lib/agentes/surface.py` | Los campos de `SurfaceSpec` y `normalize_rel` | `harness2/core/tree.py`, `harness2/substrate/codex.py` |
| `lib/agentes/envguard.py` | `SCRUB_ENV` y la firma de `scrub_env` | `harness2/config.py` |

Esas partes siguen bajo la licencia Apache 2.0: su texto, y qué se tomó y qué se cambió en cada archivo, están en
[third_party/harness2/](third_party/harness2/). Cada archivo lo dice también en su cabecera. Todo lo demás, incluidos
los cambios en esos archivos, va bajo la licencia MIT.
