# <img src="../../design/assets/logo/symbol.svg" width="32" height="32" alt=""> rutas-jump

*[English](README.md) · Español · [Português](README.pt-PT.md)*

**Salta a cualquier carpeta de tu Google Drive (o de donde sea) desde la terminal — sin
memorizar rutas — y explóralas en un dashboard web local.**

> Módulo opcional de [harness-jump](../../README.es.md): vive en `modules/rutas-jump/`, se instala desde ahí
> y no depende del resto del harness.

`rutas-jump` escanea una o varias **raíces** (p.ej. My Drive, Unidades Compartidas y carpetas de tu
home) y genera atajos de terminal (`cd-proyectos`, `cd-sd-cliente`, `cd-home-dev`, …) automáticamente.
Cuando creas, mueves o renombras carpetas, los atajos se regeneran solos. Incluye un **dashboard web
local** que agrupa cada raíz en su sección, para ver el árbol completo, copiar rutas y comandos, y
buscar al instante.

Pensado para quien trabaja con un Drive grande y no quiere memorizar comandos que además cambian
cada vez que reorganiza sus carpetas — y para quien no se siente cómodo navegando carpetas a mano
en la terminal.

> Cross-platform: **ChromeOS (Crostini) · macOS · Linux**. **Runtime sin dependencias**: solo `bash`
> y, para el dashboard, `node` — el bundle de la UI viene **precompilado y versionado** en el repo.
> (Solo para *desarrollar* la UI hace falta `npm`; ver [Desarrollar la UI](#-desarrollar-la-ui).)

---

## ✨ Qué hace

- **Atajos `cd-*` autogenerados** — un alias por carpeta de nivel 1 y 2 de tu carpeta base.
  `cd-drive` te lleva a la raíz; `cd-proyectos-cliente` a `proyectos/cliente`.
- **Se regeneran solos** — al crear/mover/renombrar carpetas, el botón **🔄 Actualizar** del dashboard,
  `rutas-refresh` (o un cron) actualiza los atajos. Nunca memorizas una ruta que va a cambiar.
- **Dashboard web local** — UI en **Adobe React Spectrum**. Cada **raíz** (My Drive · Unidades
  Compartidas · Home) es un **nodo de primer nivel** del árbol, con su alias (`cd-drive`/`cd-sd`/…)
  y botones *Copiar ruta* / *cd*, que se expande a su árbol de carpetas. ⭐ favoritos, buscador
  instantáneo, tema claro/oscuro y color de acento configurable. Un único HTML autocontenido y offline.
- **Lanzadores por CLI** — la barra lateral son tus CLIs (Claude Code, agy, codex…). Eliges cómo
  arranca en la banda superior y cada carpeta te da **un solo comando copiable**:
  `cd '<ruta>' && claude -c`. Se definen en `launchers.json`, sin recompilar nada. Ninguna es obligatoria: la que no
  está instalada en este equipo sale en gris, sin comando que copiar, y el dashboard abre con la primera que sí lo está.
- **Directorio de comandos** — secciones de comandos copiables (Claude Code, git, etc.), totalmente
  configurables por ti.
- **Configurable** — tu carpeta base, el puerto y el título en un solo archivo; con la marca de harness-jump o con tu
  emoji y tu color.
- **Extensión de Chrome** — lo mismo desde la web de Google Drive: en la página de una carpeta, un panel lateral y un
  botón copian el comando que abre tu agente en su copia local. Dropbox y OneDrive, como experimentales. Ver
  [La extensión de Chrome](#-la-extensión-de-chrome).

---

## 🚀 Instalación

```bash
git clone https://github.com/elchamoluso/harness-jump.git
cd harness-jump/modules/rutas-jump
bash install.sh
```

El instalador:
1. Detecta tu carpeta base (tu Google Drive, si lo encuentra) o te la pregunta.
2. Escribe tu `rutas.config.sh`. Si ya lo tienes, solo cambia lo que le pases (`--base`, `--port`,
   `--title`, `--emoji`, `--accent`): tus raíces, lanzadores, bóveda y comentarios se quedan como están.
3. Genera los atajos escaneando esa carpeta.
4. Cablea tu `~/.bashrc` o `~/.zshrc` para cargarlos en cada terminal nueva.

Abre una terminal nueva y prueba:

```bash
rutas-help     # lista todos los atajos cd-*
cd-drive       # salta a la raíz de tu carpeta base
rutas-jump      # abre el dashboard en el navegador
```

### Instalación no interactiva

```bash
bash install.sh --base "$HOME/Projects" --yes
```

Flags: `--base DIR · --port N · --title T · --emoji E · --accent "#RRGGBB" · --yes · --no-shell · --reiniciar`.
Con `--reiniciar`, si el servidor del dashboard está en marcha, lo reinicia con el código nuevo (no lo arranca si
está parado). Lo pasa `bootstrap.sh` de harness-jump al instalar y al actualizar (`agentes actualizar`).

---

## ⚙️ Configuración

Todo vive en `rutas.config.sh` (lo crea `install.sh`; es tuyo, está en `.gitignore`). Se lee como lo
lee bash, con sus comillas y `$HOME`, pero sin ejecutar nada más: una asignación por línea.

```sh
# Multi-raíz: una línea por raíz  →  RUTAS_ROOT_N="etiqueta|path|prefijo|maxdepth|filtro"
#   prefijo vacío = My Drive (alias cd-*, var $DRIVE) · "sd"/"home" = cd-sd-*/cd-home-* y $DRIVE_SD/$DRIVE_HOME
#   filtro: "" (todo el nivel 1) | "whitelist:dev,secrets" (solo esas carpetas)
RUTAS_ROOT_1="My Drive|/mnt/chromeos/GoogleDrive/MyDrive||40|"
RUTAS_ROOT_2="Unidades Compartidas|/mnt/chromeos/GoogleDrive/SharedDrives|sd|6|"
RUTAS_ROOT_3="Linux (home)|$HOME|home|2|whitelist:dev"

RUTAS_BASE="$HOME"      # retro-compat: raíz única si NO hay ningún RUTAS_ROOT_*
RUTAS_START_DIR=""      # dir de arranque del terminal (vacío = $HOME)
RUTAS_PORT="7777"       # puerto del dashboard
RUTAS_TITLE="Rutas"     # título del panel
RUTAS_EMOJI=""          # vacío = el símbolo de harness-jump; un emoji lo sustituye (también en el favicon)
RUTAS_ACCENT=""         # vacío = el turquesa de la marca; o tu color, p. ej. "#7c3aed"
```

Tras editarlo, recarga con `rutas-refresh` o abre una terminal nueva.

El panel lleva la marca de harness-jump (el design system de `design/`, en la raíz del repo): el símbolo de Phidi en
la barra lateral y de favicon, su turquesa, sus neutros y las fuentes Lexend y Martian Mono, todo dentro del bundle.
`🗂️` y `#0070f3`, los valores que el instalador escribía antes por defecto, cuentan como «sin personalizar».

### Atajos personales

Copia `custom-aliases.example.sh` a `custom-aliases.sh` (gitignored) y pon tus atajos cortos. Se
cargan **después** de los autogenerados, así que puedes acortar nombres largos. Usa siempre
`$DRIVE/...` para que funcione en cualquier máquina:

```sh
alias cd-cli='cd "$DRIVE/proyectos/cliente-importante/entregables"'
```

### Añadir secciones de comandos al dashboard

Edita `commands.json`. Cada objeto en `categories` es una **sección** del dashboard. Añade la tuya:

```json
{
  "name": "Mis comandos",
  "icon": "🔧",
  "commands": [
    { "cmd": "docker compose up -d", "desc": "Levanta los servicios en segundo plano." }
  ]
}
```

Ejecuta `rutas-jump` (o `rutas-jump-build`) para reflejarlo.

### Añadir una CLI a la barra lateral

Edita `launchers.json`. Cada CLI trae sus `modos` (excluyentes, van justo detrás del binario y
pueden ser un subcomando) y sus `toggles` (acumulativos):

```json
{
  "id": "midcli", "name": "mi-cli", "icon": "🔧", "bin": "mi-cli",
  "modos":   [ { "id": "nueva", "label": "Nueva", "args": "" } ],
  "toggles": [ { "id": "yolo", "label": "Sin confirmar", "args": "--yes", "warn": true } ]
}
```

Verifica los flags contra el `--help` del binario: **no son intercambiables entre CLIs** (en codex
`-c` es `--config`, no «continuar»). Lo marcado con `"warn": true` no se recuerda entre recargas.

Claude Code, agy y codex salen con su logo y no con su emoji: lo dice su campo `"logo"`
(`claudecode`, `antigravity` o `codex`), en `launchers.json` y en las secciones de `commands.json`.
Una CLI sin `logo`, o con uno que el bundle no trae, sale con el emoji de `"icon"`. Los logos están
en `src/logos/` y entran en el bundle al compilarlo.

El dashboard comprueba si cada CLI está instalada: su `bin` en el `PATH` o en las carpetas donde suelen instalarse
(`~/.local/bin`, `~/bin`, Homebrew, `~/.npm-global/bin`, nvm, Bun y Volta), porque el servidor corre bajo launchd o
systemd con un `PATH` corto. Un `bin` con su ruta completa se comprueba ahí mismo. Un `<bin>-shim` no cuenta, y la lista
opcional `buscar` dice dónde más mirar (codex la usa para el binario de verdad que hay detrás del shim de harness-jump).
Cada entrada tiene que ser un archivo ejecutable y puede empezar por `~` o por una `$VARIABLE`, como
`$AGENTES_CODEX_PREFIJO`; si la variable no tiene valor, esa entrada no se mira. Una CLI que no está instalada sale en
gris: puedes elegirla, pero no tiene comando que copiar. Si la tuya está en otro sitio, pon su ruta completa en `bin` o
añade su carpeta al `PATH` del servidor (`EnvironmentVariables` en el plist, `Environment=` en la unidad de systemd).

### Secciones de comandos propias de una máquina

Lo que solo tenga sentido en **este** equipo va en `commands.local.json` (mismo formato,
está en `.gitignore`). El generador lo fusiona detrás de `commands.json`, así que el repo se
queda genérico y cada entorno añade lo suyo sin ensuciar el proyecto.

### CLIs y lanzadores propios de una máquina

- `RUTAS_CLIS="claude"`: la barra lateral solo muestra esas CLIs de `launchers.json` (ids separados
  por comas; vacío = todas).
- `RUTAS_LANZADOR_<PREFIJO>`: una raíz que se abre con un envoltorio tuyo, no con `cd && claude`.
  Con `RUTAS_ROOT_5="Cliente Acme|/ruta/a/Acme|acme|6|"` y `RUTAS_LANZADOR_ACME="mi-lanzador acme"`,
  el 📋 de sus carpetas copia:

  ```
  mi-lanzador acme 'subcarpeta/relativa' -c
  ```

  Sin `cd` y solo con Claude Code: las demás CLIs salen ahí en gris. Tampoco lleva los toggles marcados `warn`, porque el lanzador trae
  sus propias confirmaciones. El envoltorio debe aceptar `[subcarpeta] [argumentos de claude…]`.

### Entornos que cifran sus credenciales

Si la máquina guarda sus tokens en una bóveda —por ejemplo con
`llave`, que los cifra en un pendrive con PIN y los
descifra a RAM— pon el ámbito en `RUTAS_LLAVE_AMBITO` (en `rutas.config.sh`). A partir de ahí el
dashboard **se adapta solo**:

- Una nota arriba con el estado real de la bóveda: abierta, cerrada, sin pendrive, o con
  credenciales **sin cifrar** en el disco.
- Mientras el ámbito no esté abierto, el comando que copias llega con el desbloqueo delante —
  las CLIs leen sus tokens **al arrancar**, no después:

  ```
  llave unlock personal && cd '/ruta/al/proyecto' && claude -c
  ```

  Si el desbloqueo falla, el `&&` corta y la CLI no arranca a ciegas sin credenciales.

Con `RUTAS_LLAVE_AMBITO` vacío (el valor por defecto) no aparece ninguna nota ni ningún prefijo:
es un dashboard de rutas normal. El PIN se teclea siempre en tu terminal; la app nunca lo pide,
no ejecuta nada y no toca tus secretos: para saber el estado solo comprueba **si existen** los
ficheros del manifiesto, nunca su contenido.

---

## 🖥️ El dashboard

| Comando | Acción |
|---|---|
| `rutas-jump` | Regenera, sirve y abre el dashboard en el navegador |
| `rutas-jump-stop` | Detiene el servidor |
| `rutas-jump-reiniciar` | Si está en marcha, lo reinicia con el código nuevo, con su dueño (la unidad, el LaunchAgent o el modo nohup); si está parado, no lo arranca |
| `rutas-jump-build` | Solo regenera el HTML (sin servir) — **solo node** |
| `rutas-jump-rebuild` | Recompila el bundle React Spectrum desde `src/` — **solo para desarrollar la UI (requiere npm)** |

Se sirve por `http://localhost:7777`, **solo en loopback** (127.0.0.1), y no hay forma de abrirlo a
la red: no tiene autenticación ni TLS. Por HTTP y no `file://` porque el navegador del host de
ChromeOS no puede abrir ficheros del contenedor Linux; en macOS/Linux funciona igual. `localhost`
además es *secure context*, que es lo que necesita el portapapeles. Requiere `node`.

Cada carga de la página regenera el dashboard, así que **recargar = carpetas al día**. El botón
**🔄 Actualizar** de la barra lateral regenera además los alias `cd-*` (`regenerate-rutas.sh`) y recarga.
Las terminales ya abiertas cogen los alias nuevos con `rutas-refresh`.

Si existe una unidad `rutas-jump.service` (systemd de usuario), **ella** es la dueña del servidor y
`rutas-jump`/`rutas-jump-stop` hacen `systemctl --user start|stop`. En macOS hace lo mismo un LaunchAgent
`~/Library/LaunchAgents/com.rutas-jump.plist` (`launchctl`). Sin ninguno se cae al modo `nohup`+`pkill`
de siempre.

### La API de la extensión de Chrome

El servidor tiene además una API para la extensión de Chrome de rutas-jump (`extension/`), que lleva el panel a
Google Drive, Dropbox y OneDrive. Solo responde a lo que pide una extensión de Chrome con permiso para 127.0.0.1: Chrome
les pone `Sec-Fetch-Site: none` y `Sec-Fetch-Mode: cors`, y ninguna web puede poner ni falsear esas cabeceras. Ni el
panel ni una web llegan a ella, y no manda cabeceras CORS.

| Ruta | Qué hace |
|---|---|
| `GET /api/ext/datos` | Regenera (la rápida) y devuelve `datos.json`: los mismos datos que el panel |
| `GET /api/ext/resolver?url=…&titulo=…&miga=…` | La carpeta del índice que está abierta en esa página (una `miga` por miga de pan) |
| `GET /api/ext/llave` | El estado de la bóveda, como `/api/llave` |
| `POST /api/ext/actualizar` | Alias y panel al día, como el botón «Actualizar» (con la cabecera `X-Rutas: 1`) |

`resolver.js` busca la carpeta en este orden: el ID de Google Drive (en macOS, Drive lo guarda en cada carpeta y lo lee
`xattr`), la ruta de la URL (Dropbox, OneDrive y SharePoint) o la de las migas, y el nombre de la pestaña. Solo
devuelve carpetas del índice. La nube de cada raíz sale de su ruta o de `RUTAS_NUBE_<PREFIJO>`
(`rutas.config.example.sh`).

### Servidor permanente en macOS (opcional)

Para que el servidor arranque solo al iniciar sesión, crea `~/Library/LaunchAgents/com.rutas-jump.plist`
con este contenido. Cambia `/ruta/a/node` por la de tu `node` (`command -v node`; con Homebrew en Apple
Silicon suele ser `/opt/homebrew/bin/node`) y `/ruta/a/rutas-jump` por la del repo:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key><string>com.rutas-jump</string>
  <key>ProgramArguments</key>
  <array>
    <string>/ruta/a/node</string>
    <string>/ruta/a/rutas-jump/serve-dashboard.js</string>
  </array>
  <key>WorkingDirectory</key><string>/ruta/a/rutas-jump</string>
  <key>RunAtLoad</key><true/>
  <!-- Como Restart=on-failure: con el puerto ocupado el servidor sale con 0 y no debe reintentar -->
  <key>KeepAlive</key><dict><key>SuccessfulExit</key><false/></dict>
  <key>StandardOutPath</key><string>/ruta/a/rutas-jump/.serve.log</string>
  <key>StandardErrorPath</key><string>/ruta/a/rutas-jump/.serve.log</string>
</dict>
</plist>
```

Cárgalo con `launchctl bootstrap gui/$(id -u) ~/Library/LaunchAgents/com.rutas-jump.plist`. Desde ahí,
`rutas-jump` y `rutas-jump-stop` lo usan solos.

- Si tus raíces están en Google Drive, macOS pide permiso para que `node` lea sus archivos. Sin él, la
  regeneración se queda esperando y, al vencer el tope, se sirve la última versión.
- Tras actualizar `serve-dashboard.js`, reinícialo: `launchctl kickstart -k gui/$(id -u)/com.rutas-jump`.

---

## 🧩 La extensión de Chrome

La extensión «Phidi · harness-jump» (`extension/`, Manifest V3) lleva el dashboard a la web de tu nube. En la página de
una carpeta de Google Drive, busca su copia local en el índice de rutas-jump y te da el comando que abre tu agente allí,
con la CLI, el modo y los modificadores de siempre:

- **Un panel lateral** (el icono de la extensión): «Esta carpeta», con su ruta y cómo se encontró; «Buscar»,
  «Favoritos» y «Comandos», como en el dashboard; el estado del servidor y de la bóveda. Los agentes que no están
  instalados, o que no tienen comando en esa raíz, salen en gris.
- **Un botón en la página**, abajo a la derecha (a 88 px del borde, para no tapar la barra lateral de Drive): plegado,
  solo enseña a Phidi (con un punto ámbar si el comando no pedirá permiso), y se abre al pasar el ratón o al llegar con
  el teclado; en una pantalla táctil va siempre abierto. Copia el comando con un clic y, si lleva un modificador que no
  pide permiso, lo dice con palabras. «⋯» abre el panel. Se arrastra por Phidi, y un clic en Phidi (o Intro, o las
  flechas) lo lleva a otra esquina; al abrirse, crece hacia dentro de la pantalla. Si no hay comando que copiar, el
  botón dice por qué y abre el panel. Se apaga en las opciones.

La carpeta se encuentra por el ID de Google Drive en macOS (exacta) y, donde no lo hay (ChromeOS), por las migas de la
página o por su nombre. Si varias carpetas encajan, eliges tú y la extensión se acuerda en ese navegador. Una Unidad
compartida que Google Drive monta con un número («Equipo (1)») se encuentra por el nombre que enseña la web, «Equipo». Si
la carpeta no está en el índice (más honda que el `maxdepth` de su raíz, o fuera de tus raíces), te lo dice y te ofrece
buscarla.

**Instalarla:**

1. Arranca rutas-jump (`rutas-jump`): la extensión habla con él.
2. Instálala desde la [Chrome Web Store](https://chromewebstore.google.com/detail/jgcebcpemnbojnlnakmfjkchjpnhahed).
   Para probar cambios de tu clon, cárgala descomprimida en su lugar (sin npm): `chrome://extensions` → «Modo de
   desarrollador» → «Cargar descomprimida» → la carpeta `modules/rutas-jump/extension/`. Quédate con una de las dos,
   o tendrás dos paneles iguales.
3. Si tu rutas-jump no está en el puerto 7777, ponlo en las opciones de la extensión («Probar» comprueba la conexión).
4. Dropbox y OneDrive se activan en las opciones: Chrome te pide permiso para leer ese sitio.

Tras una actualización (la de la tienda llega sola; la descomprimida, con ↻ en `chrome://extensions`), recarga también
las pestañas de Drive que tengas abiertas: el botón vuelve con ellas. Hasta entonces, la versión anterior se quita sola.

Tiene el mismo ID en todos los equipos (la `key` de su manifest), así que conserva tus ajustes aunque la cargues desde
otra carpeta. **Privacidad:** solo habla con rutas-jump en 127.0.0.1 y no manda nada fuera del equipo. Nunca ejecuta
nada: copia el comando al portapapeles cuando haces clic. Los modificadores con aviso (como
`--dangerously-skip-permissions`) se quedan en la memoria del navegador y vuelven a su valor por defecto al cerrarlo.

`python3 empaquetar-extension.py` deja el zip para la Chrome Web Store en `dist/` (sin la `key`, que la tienda no
acepta). Instalada desde la tienda, el ID lo pone ella, y rutas-jump la acepta igual. Lo que se rellena en la tienda
está en [`tienda/ficha.md`](tienda/ficha.md), y su política de privacidad, en [`tienda/privacy.md`](tienda/privacy.md).
Las notas para agentes están en `extension/AGENTS.md`.

---

## 🎨 Desarrollar la UI

La interfaz del dashboard es una app **React + Adobe React Spectrum** en `src/`. Se compila con
**esbuild** a un único bundle autocontenido `ui/dashboard.bundle.js` (todo el CSS de Spectrum va
inline; cero CDN, 100 % offline). **Ese bundle se versiona en el repo**: por eso el uso normal solo
necesita `node` — `generate-dashboard.js` se limita a inyectar el bundle commiteado + los datos del
escaneo (`window.DATA`) en `dashboard.template.html`.

```bash
npm install        # una sola vez (trae react + @adobe/react-spectrum + esbuild)
npm run build      # recompila ui/dashboard.bundle.js   (o: rutas-jump-rebuild)
npm run build:watch  # rebuild incremental mientras editas src/
```

Tras tocar `src/`, **recompila y commitea `ui/dashboard.bundle.js`** — editar `src/` sin recompilar
no cambia nada (el dashboard usa el bundle commiteado). Nunca edites `dashboard.html` (generado) ni
`ui/dashboard.bundle.js` (compilado) a mano.

---

## 🔄 Mantener actualizado automáticamente (opcional)

Añade a tu `crontab -e` (Linux/ChromeOS) para regenerar cada 30 minutos:

```cron
*/30 * * * * /bin/bash "/ruta/a/harness-jump/modules/rutas-jump/regenerate-rutas.sh" >/dev/null 2>&1
```

Sin cron (en macOS, por ejemplo), basta con el botón **🔄 Actualizar** del dashboard o con
`rutas-refresh` cuando reorganices carpetas.

---

## 🧭 Notas por plataforma

- **ChromeOS (Crostini):** base habitual `/mnt/chromeos/GoogleDrive/MyDrive`. El dashboard se abre en
  el Chromium **del contenedor** vía `localhost`. Para tenerlo como app con ventana propia e icono
  en el lanzador: una unidad `systemd --user` que mantenga el servidor en pie y un `.desktop` que
  espere al `/health` y abra `chromium --app=http://localhost:7777`. Una PWA instalada desde el
  Chrome del host **no** sirve: si el contenedor está apagado, esa ventana no lo levanta.
- **macOS:** base habitual `~/Library/CloudStorage/GoogleDrive-<cuenta>/<Mi unidad>` (el nombre de la
  raíz depende del idioma del sistema). `install.sh` lo autodetecta.
- **Linux:** cualquier carpeta o un Drive montado con rclone/insync.

---

## 📁 Estructura del proyecto

```
install.sh              # Instalador cross-platform
loader.sh               # Punto de entrada (lo sourcea tu shell rc)
regenerate-rutas.sh     # Escanea la base → genera los aliases cd-*
rutas.lib.sh            # Funciones (rutas-jump, rutas-help, rutas-refresh…)
config.js               # Lector compartido de rutas.config.sh con reglas de bash (Node, runtime sin npm)
generate-dashboard.js   # Inyecta datos + bundle en dashboard.html (Node, runtime sin npm)
serve-dashboard.js      # Sirve el dashboard por HTTP, y la API de la extensión (Node, runtime sin npm)
resolver.js             # De la carpeta abierta en Google Drive, Dropbox u OneDrive a la del índice (para la extensión)
extension/              # La extensión de Chrome (MV3): panel lateral, botón en la página, opciones e idiomas
marca-extension.sh      # Copia la marca de design/ a extension/ (--comprobar: que esté al día)
tienda/                 # La ficha de la Chrome Web Store y la política de privacidad de la extensión
empaquetar-extension.py # El zip de la extensión para la Chrome Web Store, en dist/
dashboard.template.html # Shell mínimo: #root + markers /*__DATA__*/ y /*__BUNDLE__*/
src/                    # UI React + React Spectrum (edítala aquí)
src/logos/              # Los logos de las CLIs (Lobe Icons, MIT) que el bundle lleva dentro
build.js                # esbuild: src/ → ui/dashboard.bundle.js (build-time, npm)
ui/dashboard.bundle.js  # Bundle precompilado y VERSIONADO (lo que realmente se sirve)
package.json            # Deps build-time (react, @adobe/react-spectrum, esbuild)
commands.json           # Secciones de comandos copiables (edítalo)
launchers.json          # Las CLIs de la barra lateral y sus modificadores (edítalo)
rutas.config.example.sh # Plantilla de configuración
custom-aliases.example.sh # Plantilla de atajos personales
AGENTS.md               # Notas para agentes AI
VERSION                 # Versión del módulo
tests/         # Una suite por área (bash, sin red y sin tocar tu $HOME); ejecutar.sh las corre todas, y la CI también
```

Los tests, desde la raíz del harness (todas las suites, o una sola):

```bash
bash modules/rutas-jump/tests/ejecutar.sh
bash modules/rutas-jump/tests/alias.sh
```

---

## 📝 Licencia

[MIT](LICENSE) · Hecho por **Jesús Ferreira** ([@elchamoluso](https://github.com/elchamoluso)).

Los logos de Claude Code, Codex y agy (Antigravity) son de [Lobe Icons](https://github.com/lobehub/lobe-icons)
(MIT, `src/logos/LICENSE`). Las marcas son de Anthropic, OpenAI y Google: aquí solo identifican
cada CLI y no indican que ninguna de esas empresas respalde este proyecto.

El bundle lleva dentro las fuentes Lexend y Martian Mono, con licencia SIL Open Font License 1.1: sus textos están en
`design/assets/fonts/`.
