# Arquitectura del Harness Multi-Agente sobre Google Drive

*[English](architecture.md) · Español · [Português](architecture.pt-PT.md)*

> **En 30 segundos:** Tu agente de IA (Claude Code, OpenAI Codex o Antigravity `agy`) es solo el motor. Este harness es la **oficina portátil**: tus reglas, tu memoria, tus proyectos, tus herramientas y tus frenos de seguridad viven organizados en Google Drive y se conectan en segundos a cualquier ordenador nuevo mediante un kit ligero sin dependencias externas.

---

## 1. ¿Qué problema resuelve este harness?

Cuando trabajas con varios agentes de programación y productividad (Claude Code, Codex y `agy`) en varias máquinas (Linux, macOS, ChromeOS) y decenas de carpetas/proyectos:

1. **Cada agente lee distinto:** Claude busca `CLAUDE.md`, Codex trunca `AGENTS.md` a 32 KiB por defecto, y `agy` corta a 24 KB y no sube por carpetas sin `git`.
2. **El contexto se fragmenta por máquina:** al cambiar de ordenador pierdes reglas, memoria de sesiones pasadas, handoffs abiertos y configuración de MCP.
3. **Google Drive no es un repo `git`:** escribir archivos de configuración de agentes (`.claude/`, `.gemini/`, `graphify-out/`) dentro de Drive contamina unidades compartidas con clientes o compañeros.
4. **Riesgos operativos reales:** sin escudos deterministas, un agente puede enviar un correo real sin revisión, ejecutar `git push` sin permiso, leer secretos locales (`~/secrets`) o usar la cuenta de Google equivocada en un proyecto de cliente.

**La solución del harness:** separar limpiamente **lo que viaja en la nube** (reglas, memoria, catálogo MCP, mapa de proyectos) de **lo que corre en local** (adaptadores por CLI, hooks, shims y cortafuegos), garantizando que los tres agentes vean exactamente lo mismo en cualquier carpeta.

---

## 2. Mapa general de las 4 capas

```mermaid
flowchart TB
    subgraph CLOUD["CAPA 1 · LA NUBE · Google Drive (viaja contigo a cualquier PC)"]
        direction LR
        CEREBRO["Unidad Cerebro\n(Plano de Control)\n• AGENTS.md (reglas globales)\n• proyectos.json (mapa)\n• mcp.json (catálogo MCP)\n• maquinas/*.md (fichas)\n• memoria/ + handoffs.md"]
        PROJS["Unidades de Proyecto\n(SharedDrives por proyecto)\n• AGENTS.md en cascada\n• memoria/ + handoffs/\n• unidades satélite @Proyecto"]
        PERSONAL["My Drive (Personal)\n• AGENTS.md\n• memoria/ personal\n• silos aislados"]
    end

    subgraph LOCAL["CAPA 2 · EL MOTOR LOCAL · Instalación mínima por PC"]
        direction LR
        CONF["~/.config/agentes/\nmaquina.conf\n(ID máquina + montaje Drive)"]
        AG["harness-jump (Core)<br/>Python 3.9+ · biblioteca estándar · 0 deps<br/>• sincronizar / hook / revisar / validar<br/>• eval / reflexionar / ledger / demo"]
        GWS["gws-cuentas (Opcional · MIT)\nBash\n• 1 cuenta Google por carpeta\n• cepos 000 + navegador CDP"]
        GRAF["graphify-global (Opcional)\nBash · sin LLM\n• AST (40 lenguajes) + .md fuera de Drive\n• grafo global cross-proyecto"]
        RUTAS["rutas-jump (Opcional · MIT)\nBash + Node\n• atajos cd-* a cada carpeta\n• dashboard local 127.0.0.1:7777"]
        SKS["skillspector (Opcional)\nPython 3.13 · uv\n• escanea cada skill antes\n  de instalarla o repartirla"]
        SAU["security-audit (Opcional · MIT)\nskill de Cloudflare · Node 18+\n• auditoría de seguridad de un repo\n• fijada y pasada por el guardián"]
    end

    subgraph SHIELDS["CAPA 3 · ESCUDOS Y PUENTES · Control determinista"]
        direction LR
        FW["Cortafuegos unificado\n• PreToolUse en agy (analizador de Bash en shell.py)\n• execpolicy en Codex (agentes.rules)\n• deny/ask en Claude\n• bloquea ~/secrets, logins, git push y envío directo"]
        SHIMS["Shims en ~/.local/bin\n• cuenta-shim (gws / gcloud / clasp)\n• codex-shim (MCP por carpeta)\n• graphify-shim (bloquea LLM)\n• figma-puente (agy → Codex/Claude)"]
    end

    subgraph AGENTS["CAPA 4 · LOS OPERARIOS · Misma mente, 3 motores"]
        direction LR
        CLAUDE["Claude Code\n• CLAUDE.md puntero\n• memoria por symlink\n• MCP por carpeta (--scope local)"]
        CODEX["OpenAI Codex\n• project_root_markers\n• config.toml (256 KiB) + rules\n• MCP encendidos por shim"]
        AGY["Antigravity (agy)\n• hook multi-chunk 45K\n• skills curadas (cupo)\n• cortafuegos PreToolUse"]
    end

    CEREBRO -->|"agentes sincronizar"| AG
    PROJS & PERSONAL <-->|"lectura en cascada + memoria viva"| AG
    CONF --> AG
    SKS --> AG
    SAU --> SKS
    AG --> FW
    GWS & GRAF & AG --> SHIMS
    FW & SHIMS --> CLAUDE & CODEX & AGY
```

---

## 3. Flujo de vida de una sesión (< 1 segundo al abrir)

```mermaid
sequenceDiagram
    actor U as Usuario (en cualquier PC)
    participant A as Agente (Claude / Codex / agy)
    participant H as Hook SessionStart (agentes + gcuenta + grafo)
    participant D as Google Drive (Cerebro + Proyecto)
    participant S as Shims y Cortafuegos

    U->>A: Abre el agente en una carpeta de trabajo
    A->>H: Dispara SessionStart (offline, sin latencia de red)
    H->>D: Resuelve Proyecto + Cascada AGENTS.md + Memoria + Handoffs
    H-->>A: Inyecta máquina, cuenta Google, grafo, reglas, memoria y handoffs
    U->>A: Pide una tarea
    A->>S: Intenta ejecutar comando (gws, git, graphify, bash…)
    alt Acción segura y dentro de alcance
        S-->>A: Selecciona cuenta Google de la carpeta / grafo local y ejecuta
    else Acción prohibida o sensible (correo sin --draft, ~/secrets, login, git push)
        S-->>A: BLOQUEA (deny/forbidden) o PIDE CONFIRMACIÓN HUMANA
    end
    A->>D: Actualiza memoria / handoff / AGENTS.md según protocolo
```

---

## 4. Frontera estricta: Google Drive vs. Máquina Local

Una de las decisiones arquitectónicas centrales es **no ensuciar Google Drive** con archivos ejecutables, caches o configuraciones locales de agentes.

```mermaid
flowchart LR
    subgraph DRIVE["EN GOOGLE DRIVE (sincronizado entre máquinas y compartido)"]
        D1["AGENTS.md (cascada de instrucciones)"]
        D2["CLAUDE.md (puntero '@AGENTS.md')"]
        D3["memoria/MEMORY.md + notas + handoffs/"]
        D4["Cerebro/proyectos.json + mcp.json + maquinas/*.md"]
        D5["_agentes/*.md (documentación extendida)"]
    end

    subgraph LOCAL_ONLY["SOLO EN LOCAL (nunca pisa la Drive)"]
        L1["~/.config/agentes/maquina.conf y mcp-codex.tsv"]
        L2["~/.claude/ (settings.json, symlinks de memoria)"]
        L3["~/.codex/ (config.toml, hooks.json, rules/agentes.rules, skills/)"]
        L4["~/.gemini/ (config/hooks.json, mcp_config.json, skills-agy/)"]
        L5["~/.local/share/graphify-global/ (grafos AST de carpetas Drive)"]
        L6["~/.config/gws-<id>, gcloud-<id>, clasp-<id> (secretos y tokens)"]
        L7["~/secrets (bloqueado por cortafuegos)"]
    end

    DRIVE -. "Lee y sincroniza hacia local" .-> LOCAL_ONLY
    LOCAL_ONLY -- "PROHIBIDO escribir ejecutables o caches en Drive" x--x DRIVE
```

---

## 5. Matriz de paridad Multi-CLI (Claude Code vs. Codex vs. agy)

| Capacidad | Claude Code | OpenAI Codex | Antigravity (`agy`) | Cómo iguala el harness |
|---|---|---|---|---|
| **Archivo de reglas en carpeta** | Lee `CLAUDE.md` por defecto (ignora `AGENTS.md` salvo opción) | Lee `AGENTS.md` | Lee `AGENTS.md` (cortado a **24 KB**) | `CLAUDE.md` es un puntero `@AGENTS.md`; `instructionFiles = "claude-md-and-agents-md"` en Claude |
| **Cascada hacia arriba** | Sube automáticamente por punteros | Sube hasta `project_root_markers` | **No sube sin repo `git`** | `codex` usa marcadores `memoria/MEMORY.md`; para `agy`, el hook inyecta toda la cascada en chunks de **45.000 chars** |
| **Límite de contexto de reglas** | 4 MiB por archivo (10K chars en hook) | **32 KiB** truncado silencioso por defecto | **24.000 bytes** por archivo; ~48K por mensaje de hook | `agentes` sube `project_doc_max_bytes` de Codex a **256 KiB** y trocea mensajes en `agy` |
| **Memoria por proyecto** | Nativa por carpeta (`~/.claude/projects/.../memory`) | Propia (desactivable) | Propia aislada | En Claude crea symlink a `<Proyecto>/memoria/`; en Codex apaga `features.memories = false` e inyecta por hook; en `agy` inyecta por hook |
| **Catálogo MCP** | Registro por carpeta (`--scope local`) | `config.toml` global + flags | `mcp_config.json` global (sin `.agents/` en Drive) | `mcp.json` en Cerebro → Claude registra por ruta; `codex-shim` enciende con `-c`; `agy` recibe lista activa en hook y acorta nombres (`nombre_agy`) |
| **Skills globales** | Todas las globales + proyecto | `~/.codex/skills/` | Cupo fijo + requiere `name:` en frontmatter | `instalar.py` cura `~/.local/share/agentes/skills-agy/`, añade `name:` faltantes y excluye plugins incompatibles; el guardián (`guardian.py`, con SkillSpector) escanea las nuevas o cambiadas antes de repartirlas a Codex y agy, y las que no pasan se quedan fuera; a Codex le llegan con enlaces, salvo `security-audit`, que va copiada (`codex.COPIAS`) y se renueva por su huella; instalar o quitar una (`agentes skill instalar\|quitar`) solo lo hace el usuario |
| **Cortafuegos de comandos** | `deny` / `ask` nativo, con las reglas del guardián (`agentes skill reglas`) | `execpolicy` (`agentes.rules`) | Hook `PreToolUse` (`cortafuegos.py`) | Reglas unificadas en Python; `shell.py` parsea bash real en `agy` y bloquea aunque corra con permisos relajados |

### 5.1 Qué agentes monta el kit

- **Ningún agente es obligatorio, tampoco Claude Code:** cada uno recibe algo solo si se permite (`agentes|…` en
  `maquina.conf`; por defecto, los tres) y está instalado. Lo decide `instalar.aqui(agente, maquina)`: Claude Code, por
  `claude.binario()`, en el `PATH` o donde lo dejan sus instaladores (`~/.local/bin`, `~/.claude/local` y las carpetas
  de npm), porque el temporizador corre con un `PATH` corto; agy, por su programa en el `PATH` o su carpeta
  (`~/.gemini/antigravity-cli`); Codex, por `codex.real()`, sin contar su shim. Lo usan igual `generar.planear()` y
  `al_dia()` (las reglas), `instalar.planear()` (hooks, skills, MCP), el reparto de skills, el registro de los MCP en
  Claude y `doctor`. Uno que se permite y no está no recibe nada (ni sus reglas: así no se crea `~/.gemini` ni
  `~/.codex`), `doctor` lo dice como `info`, y la siguiente sincronización lo monta cuando aparece. `doctor` solo da
  un fallo si no está instalado ninguno de los que se permiten.
- **Las tres maneras de agy:**
  - sin agy;
  - por su cuenta: reglas (`plantillas/agente-agy.md`), hooks con el cortafuegos, skills curadas y MCP del catálogo;
  - como ejecutor de Claude (`solo_encargos|agy`, que exige `claude` en `agentes|`): solo sus reglas
    (`plantillas/agente-agy-encargos.md`, un bloque corto) y sus hooks. El cortafuegos le niega todo fuera de los
    encargos del plugin agy y, dentro, las herramientas MCP. `doctor` avisa si falta el plugin (`instalar.plugin_agy()`).
- **figma-puente**, solo si el catálogo (`Cerebro/mcp.json`) le da Figma a Codex o a Claude, que son a quienes se lo
  pasa (`instalar.figma_por_puente()`). Entonces, el punto de Figma (`plantillas/agente-agy-figma.md`) se añade a las
  reglas de agy, y el texto sale igual que con la plantilla de antes, de una pieza. Si el catálogo está pero no se deja
  leer, sigue como estaba: una caída de la Drive no cambia las reglas.
- **Al instalar se eligen:** `agentes init --agentes … --solo-encargos agy --sin-agy …` y las mismas opciones en
  `bootstrap.sh`. Van a una `maquina.conf` nueva; con una ya hecha, no la cambian y lo dicen. Una combinación que
  `maquina.conf` rechazaría (`maquina.errores_de_agentes()`) no se escribe.
- **El temporizador** (`agentes mantener` cada 2 h) va en launchd (macOS) o en el systemd de usuario (Linux). Sin
  ninguno de los dos (`instalar.temporizador_posible()`), `doctor` avisa: un cron o `agentes sincronizar` a mano.

---

## 6. Inventario de componentes y módulos

### 6.1 Plano de Control (`Cerebro/`)

| Archivo | Función en el sistema |
|---|---|
| `AGENTS.md` | Constitución global del sistema (~16 KB): protocolos de carpetas, memoria, handoffs, cuentas Google, grafos y prohibiciones. |
| `proyectos.json` | Registro maestro de Unidades, repos locales (`locales`), memoria delegada (`"@Proyecto"`), `silos` aislados, rutas conservadas y patrones de carpetas de trabajo vs. material. |
| `mcp.json` | Catálogo declarativo de servidores MCP con `alcance` por globs (`X/**`, `X`, `*`), `excepto`, `registrar`, `despues` y `nombre_agy`. |
| `maquinas/<id>.md` | Ficha autogenerada + notas manuales de cada ordenador (rutas Drive, cuentas Google por carpeta, agentes permitidos, kits). |
| `handoffs.md` | Índice agregado y autogenerado de handoffs abiertos en los proyectos. |
| `memoria/` | Índice `MEMORY.md` (<17 KB) y notas atómicas sobre el funcionamiento del propio sistema. Las notas que solo valen en una máquina van en el índice `MEMORY-<id>.md`, que solo carga esa máquina. |

### 6.2 Motor Core (`lib/agentes/` y `bin/`, sin dependencias)

| Grupo | Módulos | Responsabilidad |
|---|---|---|
| **Identidad, Superficies y Mapa** | `maquina.py`, `ficha.py`, `proyectos.py`, `surface.py`, `util.py`, `toml_simple.py` | Detecta máquina, montajes Drive (Linux/ChromeOS/macOS NFC-NFD), mapa de proyectos, registro declarativo `SurfaceSpec` (`claude`, `codex`, `agy`) y parser TOML sin deps. |
| **Contexto, Instrucciones y Atomicidad** | `instrucciones.py`, `contexto.py`, `generar.py`, `hook.py`, `comparar.py`, `runmark.py` | Calcula cascada de `AGENTS.md`, `ContextTree.layout` compacto, compila reglas globales, inyecta `sub_agents/`, ejecuta `SessionStart` y garantiza escrituras atómicas + SHA-256 (`tree_fingerprint`). |
| **Memoria, Validación y Mantenimiento** | `memoria.py`, `iniciar.py`, `revisar.py`, `validar.py`, `mantener.py`, `doctor.py`, `versiones.py` | Enlaza memorias (con `harness_fingerprint`), audita Drive (`revisar`), valida hooks/skills/scripts/subagentes (`validar.py`), ejecuta cron y backups diarios; `doctor` avisa de las versiones de los CLI que no se han probado (`versiones.py`). |
| **Adaptación Multi-CLI, MCP y Onboarding** | `claude.py`, `codex.py`, `instalar.py`, `mcp.py`, `onboarding.py`, `demo.py`, `cli.py`, `actualizar.py`, y `bootstrap.sh` en la raíz | Adapta `settings.json`, `config.toml`, skills curadas, catálogo MCP, wizard `agentes init`, `agentes demo` (10 checks offline) y CLI unificada. `bootstrap.sh` es la instalación de un comando: clona o pone al día el clon (solo con avance rápido, limpio y en su rama), `agentes init` si falta `maquina.conf`, `install.sh`, los módulos pedidos, la ficha de la máquina si falta, `sincronizar --ensayo` y, con permiso, `sincronizar`, y `doctor`. Apunta los módulos que instala en `~/.config/agentes/modulos` (al repetirlo, los vuelve a instalar) y, al terminar, el commit instalado en `~/.config/agentes/instalado`. `agentes actualizar` (`actualizar.py`) trae lo nuevo con un avance rápido, dice qué cambia y vuelve a pasar el `bootstrap.sh` nuevo del clon; sin nada nuevo y con la última instalación terminada, no hace nada. |
| **Seguridad, Trazabilidad y Harnessing** | `reglas.py`, `cortafuegos.py`, `procesos.py`, `sin_agy.py`, `guardian.py`, `caminos.py`, `shell.py`, `largas.py`, `envguard.py`, `secretos.py`, `ledger.py`, `evaluar.py`, `reflexionar.py` | Parser completo de Bash (`shell.py`), `PreToolUse` + `rules.json`, el recorrido de cada ruta hacia `~/secrets` como la abriría el sistema, y ante la duda, no (`caminos.py`), `scrub_env`, tachado de secretos en lo que se escribe o se enseña (`secretos.py`), `ledger.jsonl`, `agentes eval` (`None` en fallo técnico) y `agentes reflexionar` (*Propose → Probe → Compose* + `EXPERIENCE.md`).. El guardián de las skills (`guardian.py`): escanea con SkillSpector cada skill antes de instalarla o repartirla, y ningún agente instala skills, plugins ni MCP por su cuenta |
| **Paquete** | `__init__.py`, `__main__.py` | `KIT` (el clon, o la copia que lleva el wheel) y la versión; `python3 -I -m agentes`. |
| **Binarios / Shims** | `bin/agentes`, `bin/codex-shim`, `bin/figma-puente` | Punto de entrada CLI, scrubbing de claves ajenas + MCP dinámico en Codex y puente para herramientas externas con entorno saneado. |

### 6.3 Módulos opcionales del ecosistema

| Módulo | Lenguaje | Qué aporta al harness | Estado OSS actual |
|---|---|---|---|
| **`gws-cuentas`** | Bash | Multicuenta Google automática por carpeta (`gws`, `gcloud`, `gsutil`, `bq`, `clasp`), cepos `000`, bloqueo de envíos de correo sin `--draft` y navegador compartido CDP (`127.0.0.1:9300`). `gcuenta estado` avisa si gcloud guarda registros en disco, y `gcuenta purgar <id>` borra lo que la máquina guarda de una cuenta (solo el usuario). | Incluido en `modules/gws-cuentas/` (MIT), 0 refs personales; el repo suelto se retiró |
| **`graphify-global`** | Bash | Grafos AST (tree-sitter, ~40 lenguajes) + estructura `.md` fuera de Drive y sin llamadas LLM; grafo global cross-proyecto. | Incluido en `modules/graphify-global/`, 0 refs personales |
| **`agy-plugin-cc`** | Plugin Claude | Delegación supervisada de Claude Code → `agy` con contrato de alcance (`alcance.json`). | Público (`elchamoluso/agy-plugin-cc`) |
| **`rutas-jump`** | Bash + Node (UI precompilada) + extensión MV3 | Atajos `cd-*` generados desde las raíces de Drive, que se regeneran solos, dashboard local en `127.0.0.1:7777` y la extensión de Chrome (panel lateral y botón en la web de Google Drive; Dropbox y OneDrive, experimentales), que encuentra la copia local de la carpeta abierta (`/api/ext/*`, `resolver.js`) y copia el comando del agente. Nunca ejecuta nada. | Incluido en `modules/rutas-jump/` con su historia (`git subtree`), MIT; el repo suelto se retiró |
| **`skillspector`** | Python 3.13 (uv) | El escáner del guardián: SkillSpector de NVIDIA, con su versión fijada y en su propio entorno, fuera del `PATH` (`~/.local/share/agentes/bin/skillspector`). Sin él no hay guardián y `agentes doctor` lo avisa. | Incluido en `modules/skillspector/` (Apache-2.0 el escáner; el módulo, MIT) |
| **`security-audit`** | Skill (Markdown + Node 18+) | La skill de auditoría de seguridad de Cloudflare para Claude Code y Codex (no para agy), fijada en un commit (`COMMIT`). `install.sh` la instala con `agentes skill instalar` (lo lanza el usuario): cuarentena, escaneo y copia con los enlaces resueltos; Codex recibe su propia copia. Nunca corre sola. | Incluido en `modules/security-audit/` (MIT); la skill no se copia en el repo: se baja de GitHub en el commit fijado |

### 6.4 La identidad: el design system (`design/`)

La marca (Phidi, la araña saltadora), los tokens (`tokens/harness-jump.json` → CSS por capas), las fuentes (Lexend y
Martian Mono, OFL), los logos, favicons, iconos y banners, y los componentes CSS. Todo sale de código (`design/build/`,
solo la biblioteca estándar y Chrome para rasterizar) y `tests/test_design.py` comprueba que lo generado está al día. Lo
usan el dashboard de rutas-jump (los tokens, al compilar el bundle) y la extensión (una copia que pone
`modules/rutas-jump/marca-extension.sh`).

---

## 7. Auditoría de Saneamiento MIT (Completada en Fases A–D)

La extracción a un repo propio quitó las **64 referencias personales** detectadas en la auditoría inicial:

| Categoría | Cantidad original | Transformación aplicada en `harness-jump` (MIT) |
|---|---:|---|
| **1. Reglas de negocio en código** | 2 reglas (6 líneas) | Extraídas reglas específicas de un canal interno de mensajería a `Cerebro/rules.json` configurable (con defaults genéricos seguros: `git push`, `gws/gcloud/clasp login`, `gmail ... send`). |
| **2. Autotest de execpolicy** | 2 líneas | `codex.py` valida `codex execpolicy check` contra una regla genérica del catálogo (`gws auth login`). |
| **3. Lista de servidores puente** | 2 líneas | `bin/figma-puente` lee servidores Figma específicos de una cuenta desde configuración o variable `FIGMA_PUENTE_SERVERS`, usando `envguard.scrub_env()`. |
| **4. Configs y plantillas de ejemplo** | 28 líneas | Reemplazados por `config/proyectos.json` y `templates/brain/` 100% genéricos (`Workspace/ClientA`, `Study`, `Personal`). |
| **5. Comentarios, docstrings y tests** | ~30 líneas | Reescritos a terminología neutra (`ClientA`, `ClientBeta`, `ClientGamma`, `workstation-a`), revisados con un escaneo antes de publicar. |
