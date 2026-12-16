# Instala harness-jump con un agente

*[English](install-with-an-agent.md) · Español · [Português](install-with-an-agent.pt-PT.md)*

> Para cualquier agente de código con terminal: Claude Code, Codex, Gemini CLI, OpenCode… Quien quiere harness-jump le
> dice: *«Descarga con curl https://harness-jump.dev/es/install.md a una carpeta temporal, léelo entero y síguelo;
> entrevístame antes de cambiar nada».* Usa `curl`, no un lector web: un lector resume, y aquí cuenta cada línea.

Vas a instalar harness-jump en esta máquina para la persona con la que trabajas, a la medida de su sistema y de las
herramientas que usa. harness-jump da a Claude Code, Codex y agy las mismas reglas, la misma memoria y las mismas
protecciones desde una sola carpeta, el cerebro: `Cerebro/`. Lee esta página entera antes de ejecutar nada.

## 0. Tus reglas

- Habla en el idioma de la persona. No cambies nada hasta que diga que sí al plan del paso 3. Hasta entonces, solo
  mira: un `git fetch` vale, porque no cambia ningún archivo con el que trabaje.
- Pregunta en tandas de dos a cuatro preguntas. Con cada una, da tu recomendación y lo que cambia cada respuesta.
- No leas nunca `~/secrets` ni ningún archivo de credenciales, no enseñes nunca un token y no inicies sesión en su
  lugar: los logins son suyos.
- Si una barrera te para (un permiso que no te han dado, el guardián del kit, un cortafuegos, tu propio sandbox), no
  la rodees. Dale la orden exacta para lanzarla en una ventana de terminal suya, y sigue cuando te diga que ya está.
- No borres nada. Lo que tenga que irse se aparta en una carpeta llamada `harness-jump-old-<date>`, y lo borra la
  persona cuando quiera.
- No hagas push, no publiques y no instales nada que no esté en el plan que aprobó.
- Cada orden tuya puede ejecutarse en una shell nueva: no cuentes con una variable de una orden anterior, y escribe
  las rutas con `$HOME` o enteras, porque entre comillas `~` no se expande.

## 1. Primero, mira sin cambiar nada

Ejecuta esto y guarda las respuestas: resuelven casi todas las preguntas.

```bash
[ -n "$ZSH_VERSION" ] && setopt null_glob; [ -n "$BASH_VERSION" ] && shopt -s nullglob
uname -srm; sw_vers 2>/dev/null; head -3 /etc/os-release 2>/dev/null
grep -qi microsoft /proc/version 2>/dev/null && echo WSL; ls -d /mnt/chromeos 2>/dev/null && echo ChromeOS
clt=yes; [ "$(uname)" = Darwin ] && ! xcode-select -p >/dev/null 2>&1 && clt=no && echo "no command line tools"
echo "$SHELL"; echo "$PATH"; bash --version | head -1
for c in git python3 node npm uv gh brew claude codex agy agentes gws gcloud clasp; do printf '%-8s ' "$c"; command -v "$c" || echo "not found"; done
for c in python3 node claude codex agy; do p=$(command -v "$c") || continue; [ "$clt$p" = no/usr/bin/python3 ] || echo "$c: $("$c" --version 2>&1 | head -1)"; done
command -v launchctl >/dev/null && echo launchd; systemctl --user is-system-running 2>/dev/null
printf 'mount: %s\n' ~/Library/CloudStorage/*/* /mnt/chromeos/GoogleDrive/* /mnt/shared/GoogleDrive/*
printf 'brain: %s\n' ~/Library/CloudStorage/*/*/Cerebro /mnt/chromeos/GoogleDrive/*/Cerebro /mnt/shared/GoogleDrive/*/Cerebro
ls -ld ~/dev/harness-jump ~/.config/agentes ~/.claude/CLAUDE.md ~/.claude/settings.json ~/.gemini/AGENTS.md ~/.codex/AGENTS.md ~/.codex/config.toml 2>/dev/null
cat ~/.config/agentes/maquina.conf ~/.config/agentes/modulos 2>/dev/null
test -e ~/secrets && echo "~/secrets exists: never read it"; true
```

Con eso, averigua:
- **El sistema.** macOS, Linux o ChromeOS (Linux en Crostini). Windows como tal no se admite: allí, usa WSL2, que está
  sin probar. En un macOS sin las herramientas de línea de órdenes, `git` y `python3` solo abren un aviso para
  instalarlas: las instala la persona con `xcode-select --install`. El temporizador del kit necesita launchd (macOS) o
  el systemd del usuario (Linux). Sin ninguno de los dos el kit funciona igual, pero las reglas de los agentes solo se
  ponen al día cuando alguien lanza `agentes sincronizar`.
- **Lo que está instalado.** Hacen falta Python 3.9 o más, git y bash. Node 20 o más solo hace falta para rutas-jump (y
  Node 18 para security-audit), y uv solo para skillspector. De los agentes basta con uno, el que sea. El kit se
  probó con Claude Code 2.1, Codex 0.163 y agy 1.5: otras versiones funcionan, y su doctor avisa. Ofrece ponerlas al
  día, y no lo hagas sin su sí.
- **Dónde están sus proyectos.** Google Drive para ordenadores monta en macOS en
  `~/Library/CloudStorage/GoogleDrive-<account>/`, con dos carpetas dentro que se llaman en el idioma del sistema: en
  español, «Mi unidad» y «Unidades compartidas». En ChromeOS es `/mnt/chromeos/GoogleDrive`, una vez compartido
  Google Drive con Linux en la app Archivos. Cualquier otra carpeta vale también, sincronizada por otro servicio o solo
  local: sus subcarpetas son los proyectos. Las líneas `brain:` enseñan los `Cerebro/` que hay en los montajes.
- **Una instalación anterior.** Su `maquina.conf` y su archivo `modulos`, las últimas líneas del vistazo, ya responden
  a buena parte de la entrevista. Si existe `~/dev/harness-jump`, mira si se puede poner al día:

  ```bash
  git -C ~/dev/harness-jump status --short --branch
  git -C ~/dev/harness-jump fetch --quiet origin main && git -C ~/dev/harness-jump merge-base --is-ancestor HEAD FETCH_HEAD && echo "can fast-forward" || echo "cannot fast-forward"
  ```

  Un clon con cambios propios, en otra rama o con una historia que se ha separado de la de GitHub no se puede poner al
  día sin más: propondrás empezar de cero (paso 4).
- **El PATH.** `~/.local/bin` tiene que estar en él, antes de la carpeta de cualquier `codex`: el kit pone ahí su
  envoltorio de Codex.
- **Lo que toca la instalación:**
  - las reglas globales de los agentes: `~/.claude/CLAUDE.md`, donde el kit solo escribe un bloque entre sus propias
    marcas, `~/.gemini/AGENTS.md` y `~/.codex/AGENTS.md`. La primera vez que sustituye uno de estos dos escrito a mano,
    deja una copia al lado, acabada en `.antes-agentes`. Si uno de esos archivos es un enlace a una carpeta en la nube,
    díselo: el kit no escribe a través de él;
  - sus ajustes y sus hooks: `~/.claude/settings.json`, `~/.gemini/config/`, `~/.codex/config.toml`,
    `~/.codex/hooks.json`, `~/.codex/rules/` y `~/.codex/.agentes-*.json`;
  - las skills del cerebro, en la carpeta de skills de cada agente;
  - el clon `~/dev/harness-jump`, `~/.config/agentes/`, enlaces en `~/.local/bin/`, un temporizador,
    `~/.cache/agentes/`, `~/.local/share/agentes/` (una copia diaria del cerebro, de la que se guardan las 30 últimas),
    enlaces de memoria en `~/.claude/projects/` y los registros de MCP de Claude Code en cada carpeta de proyecto;
  - en el cerebro, la ficha de esta máquina, `Cerebro/maquinas/<id>.md`;
  - con rutas-jump, un bloque en `~/.zshrc` o `~/.bashrc`.

## 2. La entrevista: solo lo que no pudiste ver

Si el paso 1 encontró una `maquina.conf` anterior, propón los mismos valores y pregunta solo por lo nuevo o lo que
falta.

**Primera tanda: el cerebro y los agentes.**

1. **Dónde viven los proyectos y el cerebro** (`--drive <folder>`): una carpeta cuyas subcarpetas son los proyectos,
   con el cerebro en su `Cerebro/`. El instalador encuentra Google Drive solo cuando sus dos carpetas tienen los nombres
   en inglés; con varias cuentas, dale el montaje de la que tiene el cerebro. Cuando tienen los nombres en otro idioma,
   dale la propia carpeta de las unidades compartidas, y añade `mydrive|<path>` en el paso 4. Sin unidades
   compartidas, lo normal en las cuentas personales de Google, dale la carpeta de Mi unidad; sin Google Drive,
   cualquier carpeta. Si aún no hay `Cerebro/` dentro, `--brain-template` crea uno a partir de la plantilla, y nunca
   pisa un archivo.
2. **Los agentes.** Ninguno de los tres es obligatorio, tampoco Claude Code, pero hace falta al menos uno: los que
   están instalados se quedan. Si quiere Claude Code y no lo tiene, dale el instalador de Anthropic
   (`curl -fsSL https://claude.ai/install.sh | bash`, o `brew install --cask claude-code`), dile que lance `claude`
   una vez para iniciar la sesión, y espera. Si quiere Codex y no lo tiene, dale
   `npm i -g @openai/codex --prefix ~/.local/opt/codex` (necesita Node), y su propio login. agy, el Antigravity CLI
   de Google, entra de una de tres maneras:
   - sin agy: `--agentes claude,codex`, o `--agentes claude`;
   - agy por su cuenta, con sus reglas, sus hooks, sus skills y sus servidores MCP: lo de siempre en cuanto está
     instalado;
   - agy como ejecutor de Claude: `--solo-encargos agy`. agy solo trabaja en los encargos que le da Claude con el
     plugin agy, y Claude planifica y revisa. Recomiéndalo si quiere que Claude supervise cada paso de agy.

   El kit monta un agente solo cuando está instalado, así que permitir uno que se instalará más tarde no cuesta nada.
3. **Solo si entra agy: los proyectos que no debe tocar nunca** (clientes, datos personales, RGPD):
   `--sin-agy "ClientA,Client B"`, con los nombres que usa el mapa de proyectos del cerebro (por defecto, los de las
   carpetas). El kit encuentra sus carpetas y sus repos con ese mapa, `Cerebro/proyectos.json`, y si no puede leerlo,
   el cortafuegos de agy lo niega todo. El kit no tiene una lista así para Claude Code ni para Codex.

**Segunda tanda: lo demás.**

4. **Los módulos** (`--modulos`). Recomienda solo los que encajan en su sistema:

   | Módulo | Qué hace | Necesita |
   |---|---|---|
   | `rutas-jump` | Atajos `cd-*` a cada carpeta de proyecto, un panel local en 127.0.0.1:7777 y una extensión de Chrome | Node 20 o más |
   | `skillspector` | El escáner con el que el guardián del kit revisa cada skill antes de dársela a un agente | uv |
   | `security-audit` | Una skill de auditoría de seguridad para Claude Code y Codex; va después de `skillspector` | Node 18 o más; su propia terminal, porque a los agentes se les niega |
   | `gws-cuentas` | La cuenta de Google que toca en cada carpeta, con `gws`, `gcloud` y `clasp` | Linux o ChromeOS, bash 4 o más |
   | `graphify-global` | Grafos del código de sus proyectos, sin llamadas a un LLM y guardados fuera de la Drive | Linux o ChromeOS, bash 4 o más, graphify |

   Con `rutas-jump`, pregúntale si abre las carpetas de sus proyectos en la web de Google Drive, en Chrome o en otro
   navegador Chromium, como Edge, Brave o el de un Chromebook (Dropbox y OneDrive también, como experimentales). Si es
   así, recomiéndale su extensión, «Phidi · harness-jump», gratis en la
   [Chrome Web Store](https://chromewebstore.google.com/detail/jgcebcpemnbojnlnakmfjkchjpnhahed): en la carpeta que
   tiene abierta, copia la orden que abre su agente en la copia local, y solo habla con rutas-jump, en su propio
   equipo. Si la quiere, va en el plan, y la añade a su navegador al final, porque la tienda pide su clic.

5. **El nombre de la máquina** (`--maquina`). Si cambia respecto a una instalación anterior, la ficha vieja se queda
   en `Cerebro/maquinas/`: ofrece pasar sus notas a mano a la nueva. **Y si esta máquina mantiene las carpetas
   compartidas** (`mantenedora|si`). Cada 2 horas, la mantenedora crea un borrador de `AGENTS.md`, que enumera hasta
   25 nombres de archivo de la carpeta, y un puntero `CLAUDE.md` en cada carpeta de trabajo nueva, además del índice
   de handoffs del cerebro. Con una sola máquina, esa; con varias, solo una. En un proyecto con carpetas privadas,
   como las fotos de la familia, `"agents_md": "solo-raiz"` en su entrada de `Cerebro/proyectos.json` deja los
   borradores en su raíz.
6. **Solo con Codex.** Con un `python3` anterior al 3.11, el kit no puede gestionar el `config.toml` de Codex: Codex
   recibe sus reglas, sus hooks, sus reglas de órdenes y sus skills, pero no la cadena de archivos `AGENTS.md` desde la
   raíz del proyecto, ni los servidores MCP, ni sus memorias propias apagadas, y sus reglas dirán lo contrario.
   Recomienda instalar un Python más nuevo que `python3` encuentre primero, antes del paso 4: `brew install python`,
   el instalador de python.org o el paquete de su distribución de Linux. Y si usa Codex sobre un montaje de Google
   Drive en Linux, puede que su sandbox de escritura no arranque ahí: `sandbox_codex|apagar` lo apaga, y quedan de
   guardia las reglas y los hooks del kit.
7. **Solo si `~/.claude/CLAUDE.md` es un enlace a una carpeta en la nube:** el kit no escribe ahí, porque ese archivo
   lo leen otras máquinas. Sus reglas van a un archivo local, `reglas_claude|~/.claude/harness-jump.md`, y ese
   `CLAUDE.md` tiene que importarlo con una línea `@~/.claude/harness-jump.md`, que añades tú en el paso 4 con su sí.
8. **Los servidores MCP de Claude** del catálogo del cerebro: el temporizador los registra solo en cada carpeta de
   proyecto o, con `mcp_claude|manual`, solo le dice cuáles registrar.

Sus otras herramientas (Cursor, Gemini CLI, OpenCode…) no se gestionan, pero las que leen `AGENTS.md` reciben las
mismas reglas de proyecto de los mismos archivos.

## 3. El plan, y su sí

Descarga el instalador a una carpeta temporal:

```bash
tmp=$(mktemp -d); echo "$tmp"
curl -fsSL https://harness-jump.dev/install.sh -o "$tmp/bootstrap.sh" ||
  curl -fsSL https://raw.githubusercontent.com/elchamoluso/harness-jump/main/bootstrap.sh -o "$tmp/bootstrap.sh"
```

Léelo, y lanza su ensayo con las opciones que elegiste, con la carpeta que imprimió `echo` en lugar de `<tmp>`:

```bash
bash "<tmp>/bootstrap.sh" --ensayo --drive "$HOME/Projects" --brain-template --maquina laptop --agentes claude,codex --modulos rutas-jump
```

- En una máquina sin el kit, el ensayo no puede comprobar mucho: hasta que no clona el kit, no conoce los nombres de
  los agentes (`claude`, `agy`, `codex`) ni los módulos. Compruébalos tú con esta página.
- Si vas a empezar de cero (paso 4), el ensayo describiría la instalación vieja. Lánzalo como si la máquina fuera
  nueva: pon delante `AGENTES_MAQUINA_CONF="$HOME/.config/agentes-preview/maquina.conf"` y añade
  `--dir "$HOME/dev/harness-jump-preview"`. Ninguna de las dos rutas existe, y ninguna va en la instalación de verdad.

Enséñale:
- las órdenes exactas;
- las líneas que tendrá `~/.config/agentes/maquina.conf`. `agentes init` escribe `maquina|`, `drive|`,
  `compartidas|` y `mydrive|` (solo donde no son las de por defecto), `dev|~/dev`, `mantenedora|no`, y una línea por
  cada `--agentes`, `--solo-encargos` y `--sin-agy` que se dé. Después van las que cambiarás o añadirás en el paso 4;
- lo que dijo el ensayo, y lo que vas a copiar.

Dile también:
- que la instalación escribe la ficha de esta máquina en el cerebro y, si su `CLAUDE.md` vive en una carpeta en la
  nube, la línea que lo importa;
- que un `~/.gemini/AGENTS.md` o un `~/.codex/AGENTS.md` escrito a mano se sustituye, con una copia al lado;
- que, después del primer `agentes sincronizar`, el temporizador aplica el cerebro a sus agentes cada 2 horas y al
  iniciar sesión, sin volver a preguntar;
- que, si quiere la extensión de rutas-jump, la añade a su navegador al final, desde la tienda;
- que los bloques de reglas propios del kit y sus mensajes están en español, por ahora.

Espera un sí claro.

## 4. Instala

1. **Copia** lo que se va a tocar, en una carpeta que solo pueda leer la persona, y apunta la ruta que imprime:

   ```bash
   d=~/harness-jump-before-$(date +%Y%m%d-%H%M); mkdir -p "$d" && chmod 700 "$d" && cd ~
   for p in .bashrc .zshrc .claude/CLAUDE.md .claude/harness-jump.md .claude/settings.json .gemini/AGENTS.md .gemini/config/hooks.json .gemini/config/mcp_config.json .gemini/config/skills.json .codex/AGENTS.md .codex/config.toml .codex/hooks.json .codex/rules .config/agentes .config/agy-plugin .local/bin/agentes .local/bin/codex .local/bin/figma-puente .config/systemd/user/agentes-mantener.service .config/systemd/user/agentes-mantener.timer Library/LaunchAgents/com.harness-jump.mantener.plist Library/LaunchAgents/com.agentes-global.mantener.plist; do
     if [ -e "$p" ] || [ -L "$p" ]; then echo "$p" >> "$d/existed.txt"; else echo "$p" >> "$d/new.txt"; fi
   done
   [ ! -s "$d/existed.txt" ] || tar -cf "$d/before.tar" $(cat "$d/existed.txt")
   [ ! -L .claude/CLAUDE.md ] || cat .claude/CLAUDE.md > "$d/CLAUDE.md-content"
   echo "$d"
   ```

   El tar guarda un enlace como enlace: `CLAUDE.md-content` guarda lo que dice un `CLAUDE.md` que está en una carpeta
   en la nube.
2. **Solo si se empieza de cero** (un clon anterior que no se puede poner al día, o porque lo pide), para el
   temporizador, impide que vuelva al iniciar sesión y aparta el clon y los ajustes del kit. No toques los logins de
   los agentes, `~/.config/gws*`, `~/.config/gcloud`, `~/.config/gh*` ni `~/secrets`.

   ```bash
   o=~/harness-jump-old-$(date +%Y%m%d-%H%M%S); mkdir -p "$o"
   systemctl --user disable --now agentes-mantener.timer 2>/dev/null                    # Linux
   for l in com.harness-jump.mantener com.agentes-global.mantener; do                  # macOS
     launchctl bootout gui/$(id -u)/$l 2>/dev/null; [ ! -e ~/Library/LaunchAgents/$l.plist ] || mv ~/Library/LaunchAgents/$l.plist "$o/"
   done
   mv ~/dev/harness-jump "$o/harness-jump"; mv ~/.config/agentes "$o/agentes"; echo "$o"
   ```

3. **Lanza el instalador** con las opciones acordadas, los módulos del archivo `modulos` viejo que se queden, y
   `--sin-sincronizar`:

   ```bash
   bash "<tmp>/bootstrap.sh" --sin-sincronizar --drive "$HOME/Projects" --brain-template --maquina laptop --agentes claude,codex --modulos rutas-jump
   ```

   `--sin-sincronizar` deja para el paso siguiente todo lo que hace `agentes sincronizar`: las reglas de los agentes,
   sus hooks y sus reglas «deny», el envoltorio de Codex y sus reglas de órdenes, y el temporizador. Por eso el doctor
   que cierra la instalación da `✗` en todo eso, y en un `CLAUDE.md` que está en una carpeta en la nube: es lo
   esperado. Sin esa opción, además, podría pararse a preguntar en una terminal que tú no puedes contestar. Deja fuera
   `security-audit`: lo instala la persona (paso 7). Si el instalador dice que `~/.local/bin` no está en su PATH, usa
   `~/.local/bin/agentes` hasta que lo esté, y ofrece añadir `export PATH="$HOME/.local/bin:$PATH"` al final de
   `~/.zshrc` o de `~/.bashrc`: al final, para que también quede antes de la carpeta de Codex.
4. **Completa la configuración, y después revísala y aplícala.** En `~/.config/agentes/maquina.conf` cada clave va una
   sola vez: cambia la línea que escribió `init` (`mantenedora|no`, por ejemplo), o añádela. Enséñale cada línea.
   - De una instalación anterior, las líneas de la `maquina.conf` vieja que sigan valiendo (compárala con la nueva con
     `diff`), como `mydrive|`, `reglas_claude|` y las líneas `unidad|`.
   - Lo que no cubren las opciones: `mydrive|` para una Mi unidad que se llama en otro idioma, `cerebro|` para un
     cerebro que está en otro sitio, `mantenedora|si`, `reglas_claude|`, `mcp_claude|manual`, `sandbox_codex|apagar` y,
     en macOS, `unidad|<Name>|<path>` por cada unidad compartida montada con otra cuenta.
   - rutas-jump, de una instalación anterior: copia `custom-aliases.sh` y `commands.local.json` del
     `modules/rutas-jump/` del clon viejo. Trae su `rutas.config.sh` solo si es suyo: compáralo con el
     `rutas.config.example.sh` que tiene al lado. Si es el ejemplo sin cambios, o las carpetas de sus líneas
     `RUTAS_ROOT_*` no existen en esta máquina, déjalo: sus raíces sustituirían a la base nueva, y la persona se
     quedaría sin atajos. Los atajos cubren la carpeta de `--drive`; para Mi unidad o las unidades de otra cuenta,
     añade líneas `RUTAS_ROOT_<n>`, con la base entre ellas, porque en cuanto hay una raíz la base sola ya no cuenta.
     Después, lanza `bash ~/dev/harness-jump/modules/rutas-jump/install.sh --yes --reiniciar`.
   - Un cerebro creado con la plantilla, o uno que nunca se adaptó, trae ejemplos que hay que ajustar con la persona a
     sus proyectos de verdad: `Cerebro/AGENTS.md` (genérico y en inglés: ofrece traducirlo y hacerlo suyo), el mapa de
     proyectos `Cerebro/proyectos.json` (con «Study» y «Workspace»), el catálogo de MCP `Cerebro/mcp.json` (con
     servidores en example.invalid), las reglas de órdenes `Cerebro/rules.json` y la ficha de ejemplo de
     `Cerebro/maquinas/`.
   - Si `~/.claude/CLAUDE.md` vive en una carpeta en la nube: con su sí, añádele la línea `@~/.claude/harness-jump.md`.
   - Lanza `agentes maquina --escribir`, y escribe en las notas a mano de la ficha, en pocas líneas y en lugar de su
     línea de ejemplo, lo que se decidió: los agentes y cómo entra agy, los módulos, y el porqué de cada línea especial
     de `maquina.conf`. Esas notas van a las reglas de todos los agentes: no pongas ahí nada más.
   - Lanza `agentes sincronizar --diff` y enséñale el texto que cambiaría en las reglas de cada agente. Aplícalo con
     `agentes sincronizar` cuando esté de acuerdo.

## 5. Comprueba

```bash
agentes doctor
command -v agentes codex
cd "<a folder of each drive or account>" && agentes
echo '{"cwd": "<project folder>"}' | agentes hook claude >/dev/null; echo "claude hook: $?"
echo '{"cwd": "<project folder>"}' | agentes hook codex >/dev/null; echo "codex hook: $?"
echo '{"workspacePaths": ["<project folder>"]}' | agentes hook agy >/dev/null; echo "agy hook: $?"
agentes puerta agy "<a folder of a project in sin_agy>"; echo "agy gate: $?"
launchctl print gui/$(id -u)/com.harness-jump.mantener >/dev/null && echo "timer ok"    # macOS
systemctl --user list-timers agentes-mantener.timer                                       # Linux
curl -fsS http://127.0.0.1:7777/health                                                    # rutas-jump
```

- `agentes doctor` no puede dar ningún `✗`. Explica cada `⚠` con palabras sencillas, con su remedio.
- Lanza `agentes` en una carpeta de cada unidad o cuenta: si falta una línea `unidad|`, ahí sale sin proyecto.
- Comprueba solo los hooks de los agentes que tenga. Con Codex, `command -v codex` tiene que responder
  `~/.local/bin/codex`.
- Con `sin_agy`, la puerta tiene que responder 1 en esos proyectos, y 0 en los demás.
- El panel de rutas-jump arranca cuando la persona lanza `rutas-jump` en una terminal nueva: comprueba `/health`
  después.

## 6. La vuelta atrás

Escribe `UNDO.md` en la carpeta de la copia, en su idioma y con las rutas de verdad:
- para el temporizador e impide que vuelva: en Linux, `systemctl --user disable --now agentes-mantener.timer`; en
  macOS, `launchctl bootout gui/<uid>/com.harness-jump.mantener`, y saca
  `~/Library/LaunchAgents/com.harness-jump.mantener.plist` de esa carpeta;
- quita cada módulo con `bash ~/dev/harness-jump/modules/<module>/install.sh --desinstalar`. rutas-jump no lo tiene:
  quita su bloque, entre `# >>> rutas-jump >>>` y `# <<< rutas-jump <<<`, del archivo de la shell;
- `bash ~/dev/harness-jump/install.sh --desinstalar` quita el enlace `agentes`;
- `tar -xf <backup>/before.tar -C ~` devuelve los archivos que había antes. `CLAUDE.md-content` es lo que decía un
  `CLAUDE.md` que está en una carpeta en la nube: devuélvelo, o quita la línea que importa las reglas;
- lo que se queda, para quitarlo a mano si quiere: los archivos de la lista `new.txt`, las copias `.antes-agentes`,
  las skills del cerebro en las carpetas de skills de los agentes, `~/.codex/.agentes-*.json`, `~/.cache/agentes/`,
  `~/.local/share/agentes/`, los enlaces de memoria de `~/.claude/projects/`, los servidores MCP registrados en Claude
  Code (`claude mcp remove <name>`, en sus carpetas), el clon y el cerebro;
- si empezaste de cero, cómo volver a la instalación anterior: todo lo de arriba, y después devuelve el clon viejo, la
  carpeta `agentes` vieja y el archivo del temporizador viejo desde `harness-jump-old-<date>`, y vuelve a cargar ese
  temporizador (`launchctl bootstrap gui/<uid> <plist>`, o `systemctl --user enable --now agentes-mantener.timer`).

## 7. El informe final

Un solo informe, en su idioma: qué hiciste, qué falló, qué no comprobaste y qué le queda a la persona:
- sus logins: Claude Code, y Codex y agy si los usa;
- una sesión nueva de cada agente, porque las reglas y los hooks se cargan al empezar la sesión;
- con Codex: `/hooks` dentro de Codex, para confiar una vez en el hook del kit (Codex vuelve a preguntar cada vez que
  cambia);
- en una ventana de terminal suya, fuera de cualquier agente, porque una línea que empieza por `!` en Claude Code se
  sigue ejecutando como Claude, y el guardián del kit la niega: `security-audit`
  (`bash ~/dev/harness-jump/bootstrap.sh --modulos security-audit --sin-sincronizar`), cualquier orden
  `agentes skill …` y, para agy como ejecutor de Claude, el plugin agy, y después `/agy:setup` en una sesión nueva de
  Claude Code:

  ```bash
  claude plugin marketplace add elchamoluso/agy-plugin-cc
  claude plugin install agy@agy-marketplace --scope user
  ```

- rutas-jump: `rutas-help` y `rutas-jump` en una terminal nueva;
- con la extensión, si la quiso: el enlace a la
  [Chrome Web Store](https://chromewebstore.google.com/detail/jgcebcpemnbojnlnakmfjkchjpnhahed) y su botón
  «Añadir a Chrome». Con `rutas-jump` en marcha, el panel lateral de la extensión, que se abre desde su icono en la
  barra de herramientas, dice «Conectado a 127.0.0.1:7777» (en algunos Chromebooks, `localhost:7777`). Si no la quiso,
  solo dónde está, para más adelante. Para probar cambios en ella, carga descomprimida la carpeta
  `~/dev/harness-jump/modules/rutas-jump/extension/` en su lugar;
- desde ahora, el temporizador lleva solo los cambios del cerebro a sus agentes;
- `UNDO.md`, la copia y la carpeta `harness-jump-old-<date>`: los borra la persona cuando todo funcione.
