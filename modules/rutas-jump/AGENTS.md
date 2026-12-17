# rutas-jump — Instrucciones para agentes AI

**Audiencia:** Claude Code, agy (Antigravity/Gemini CLI) o cualquier agente con acceso al
filesystem donde está clonado este repo.

## Qué es este sistema

Permite navegar una o varias **raíces** (My Drive, Unidades Compartidas, carpetas del home…) desde la
terminal mediante aliases `cd-*` autogenerados, más un dashboard web local que agrupa cada raíz en su
sección. Es **cross-platform** (ChromeOS/Crostini, macOS, Linux) y configurable: cada usuario define
sus raíces en `rutas.config.sh` con líneas `RUTAS_ROOT_N="etiqueta|path|prefijo|maxdepth|filtro"`
(retro-compat: `RUTAS_BASE` como raíz única si no hay ninguna).

## Componentes

| Archivo | Propósito | Mantenimiento |
|---|---|---|
| `install.sh` | Instalador: detecta SO/base, escribe config, genera aliases, cablea el shell rc (reglas abajo, en «Instalador y configuración») | Estable |
| `rutas.config.sh` | Configuración del usuario (`RUTAS_BASE`, `RUTAS_PORT`, branding) | Generado/manual · **gitignored** |
| `loader.sh` | Punto de entrada que sourcea el rc: config → aliases → lib → custom | Estable |
| `regenerate-rutas.sh` | Escanea `RUTAS_BASE` y reescribe `rutas.generated.sh` (escritura atómica, con el temporal en su misma carpeta; si no existe ninguna raíz, falla sin tocarlo) | Estable |
| `rutas.generated.sh` | Aliases `cd-*` autogenerados (raíz + nivel 2) | **Autogenerado** · gitignored |
| `rutas.lib.sh` | Funciones: `rutas-jump`, `rutas-jump-stop`, `rutas-jump-reiniciar`, `rutas-jump-build`, `rutas-jump-rebuild`, `rutas-help`, `rutas-refresh` | Estable |
| `custom-aliases.sh` | Atajos personales del usuario (override de los autogenerados) | Manual · **gitignored** |
| `config.js` | Lector compartido de `rutas.config.sh` con reglas de comillas de bash (`readConfig`; Node, **runtime sin npm**) | Estable |
| `generate-dashboard.js` | Inyecta datos (`window.DATA`) + el bundle commiteado en la plantilla → `dashboard.html` (Node, **runtime sin npm**) | Estable |
| `serve-dashboard.js` | Sirve `dashboard.html` por HTTP en **loopback** (lo regenera en cada carga del panel) + `POST /api/regenerate` (alias + dashboard: el botón «Actualizar») + `GET /api/llave` + la API de la extensión (`/api/ext/*`, abajo); nada para otro `Host` ni para otra web (Node, runtime sin npm) | Estable |
| `resolver.js` | De la carpeta abierta en Google Drive, Dropbox u OneDrive a la del índice (`GET /api/ext/resolver`), y la nube de cada raíz | Estable |
| `extension/` | La extensión de Chrome (MV3), con sus reglas en `extension/AGENTS.md`; `marca-extension.sh` le copia la marca de `design/` y `empaquetar-extension.py` hace el zip | Estable |
| `datos.json` | El mismo `DATA` que `dashboard.html`, para la extensión (lo escribe `generate-dashboard.js`) | **Autogenerado** · gitignored |
| `dashboard.template.html` | Shell mínimo: `#root` + markers `/*__DATA__*/` y `/*__BUNDLE__*/`, el favicon en línea y `theme-color` | Raramente |
| `src/` | **UI React + Adobe React Spectrum** (App, Sidebar, RutasView, ComandosView, FlagsBar, VaultBanner…) | **Editar para cambiar la UI** |
| `src/launcher.js` | Contexto de la CLI activa (modo/toggles, persistencia) + sonda de la bóveda | **Editar para cambiar la UI** |
| `build.js` | esbuild: `src/` → `ui/dashboard.bundle.js` (CSS de Spectrum inline) | Build-time |
| `ui/dashboard.bundle.js` | Bundle React precompilado y **VERSIONADO** (lo que se sirve) | **Compilado · `npm run build`** |
| `package.json` | Deps build-time (react, @adobe/react-spectrum, esbuild) | Build-time |
| `commands.json` | Comandos/secciones copiables del dashboard | Manual |
| `launchers.json` | Las CLIs de la barra lateral (`modos` + `toggles` por CLI) | Manual |
| `commands.local.json` | Secciones de comandos propias de la máquina, fusionadas al generar | Manual · **gitignored** |
| `dashboard.html` | Salida generada autocontenida | **Autogenerado** · gitignored |
| `tests/` | Una suite por área; `ejecutar.sh` las corre todas, y la CI también. Trabajan en la copia `$R` de `comun.sh`, nunca en el módulo (`aislamiento.sh`), sin red ni tu `$HOME`, y sin nada de bash 4 (`sintaxis.sh`) | Manual |

**Cadena de carga** (`loader.sh`, sourceado desde `~/.bashrc` o `~/.zshrc`):
`rutas.config.sh` → `rutas.generated.sh` (define `export DRIVE` + `cd-*`) → `rutas.lib.sh` →
`custom-aliases.sh`. Por tanto `custom-aliases.sh` **sobrescribe** cualquier alias autogenerado del
mismo nombre.

> **Portabilidad:** `custom-aliases.sh` debe usar **siempre** `$DRIVE/...`, nunca rutas absolutas
> hardcodeadas, para que funcione en cualquier máquina (cada `rutas.config.sh` define su `RUTAS_BASE`).

## Cuándo regenerar

- El usuario crea, renombra, mueve o borra una carpeta en la base (nivel 1 o 2).
- El usuario lo pide ("actualiza las rutas", "rutas-refresh").
- Solo se reflejan nivel 1 y 2; no regeneres por cambios en nivel 3+.

## Cómo regenerar

```bash
bash "$RUTAS_DIR/regenerate-rutas.sh"     # reescribe rutas.generated.sh y refresca el dashboard
```
El usuario ve los cambios al abrir una terminal nueva o con `rutas-refresh`. `RUTAS_DIR` es la
carpeta del repo (la exporta `loader.sh`).

## Normalización de nombres de carpeta → alias

| Caso | Transformación | Ejemplo |
|---|---|---|
| Mayúsculas | minúsculas | `DevOps` → `devops` |
| Espacios / `_` | guión | `Mi Carpeta` → `mi-carpeta` |
| Punto inicial | omitir la carpeta | `.git`, `.cache` → SKIP |
| `screencast-YYYY-MM-DD…`, `Icon\r` (el de macOS, exacto), duplicados `(N)` | omitir | — |
| Una Unidad compartida con número | su nombre sin él, salvo si hay otra montada que se llama igual | `Norte (1)` → `norte` |
| Salto de línea u otro carácter de control | omitir **con un aviso** | `a⏎b` → SKIP |
| Otros caracteres | eliminar | salvo `a-z 0-9 -` |

Cada línea de `rutas.generated.sh` es una orden de shell que corre en cada terminal nueva: un salto
de línea en un nombre partiría el alias y metería la línea del medio como orden. Por eso esos nombres
se saltan, las rutas (también la del `export`) se escriben escapadas para comillas dobles y solo se
emiten alias `cd-[A-Za-z0-9_-]+`. Un prefijo de raíz que no sea `[A-Za-z0-9_]` salta la raíz entera.
`tests/alias.sh` lo comprueba con nombres hostiles; no lo rompas.

Patrón de alias: My Drive (prefijo vacío) → `cd-<root>`, `cd-<root>-<sub>` (y `cd-drive`). Raíces con
prefijo → `cd-<prefijo>-<root>[-<sub>]` (p.ej. `cd-sd-cliente`, `cd-home-dev`). Var base por raíz:
`$DRIVE` (My Drive), `$DRIVE_SD`, `$DRIVE_HOME`.

## Dashboard web

La UI es una app **React + Adobe React Spectrum** (en `src/`) compilada con esbuild a un único bundle
autocontenido `ui/dashboard.bundle.js` (todo el CSS de Spectrum va inline; offline, sin CDN). Hay una
separación deliberada **build-time vs scan-time** que preserva la portabilidad:

- **Build-time (solo máquina de dev, requiere npm):** `npm run build` (o `rutas-jump-rebuild`) compila
  `src/` → `ui/dashboard.bundle.js`. **Ese bundle se COMMITEA al repo.**
- **Scan-time (toda máquina, solo node):** `generate-dashboard.js` escanea la base, parsea los aliases
  de `rutas.generated.sh` + `custom-aliases.sh`, lee `commands.json` + branding, e inyecta `window.DATA`
  y el **bundle commiteado** en `dashboard.template.html` → `dashboard.html` (atómico). **Nunca corre
  npm/esbuild**, así que cron/`rutas-refresh`/`rutas-jump` funcionan con solo node.

Cada **raíz** (`RUTAS_ROOT_*`) se renderiza como un **nodo de primer nivel** del árbol con su alias de
raíz (`cd-drive`/`cd-sd`/…). Ese alias sale de `aliasByPath[section.base]`; por eso el regex de
`parseAliases` en `generate-dashboard.js` admite subpath **opcional** (reconoce los `cd-*` a la raíz).
Además lee una línea cada vez y deshace las comillas en orden inverso a como se escribieron (`'\''` y
después `\"`, `\$`, `` \` ``, `\\`), para que una carpeta con `'`, `"`, `$`, `` ` `` o `\` quede con su
alias y su ruta real (`tests/alias.sh`). No lo rompas.

- **Abrir:** `rutas-jump` (regenera, sirve, abre). `rutas-jump-stop` detiene; `rutas-jump-build` solo
  regenera (node); `rutas-jump-rebuild` recompila el bundle (npm, solo dev).
- **Al día:** cada carga de la página regenera el dashboard (carpetas, ~0,3 s). El botón «Actualizar»
  de la barra lateral llama a `POST /api/regenerate`, que corre `regenerate-rutas.sh` (alias `cd-*` +
  dashboard, ~2 s), y recarga. La petición lleva la cabecera `X-Rutas: 1`: sin ella el servidor responde
  403, y así ninguna web ajena la dispara (CSRF).
- **Lo que el servidor no hace por otra web** (`tests/servidor.sh`; no quites nada):
  - Escucha siempre en 127.0.0.1. `RUTAS_HOST` se ignora con un aviso: sin autenticación, abrirlo a la
    red solo serviría a quien falsee el `Host`. No lo documentes ni amplíes `HOSTS_OK`.
  - Con un `Host` que no sea `localhost:<puerto>` o `127.0.0.1:<puerto>` responde 403 a **todo**, sin el
    HTML: con DNS rebinding, otra web quedaría en nuestro origen y leería `window.DATA` entero.
  - La carga solo regenera si la pide la ventana del panel o el usuario (`Sec-Fetch-Site` `none` o
    `same-origin`, `Sec-Fetch-Mode: navigate`, `Sec-Fetch-Dest: document`; sin esas cabeceras, como
    antes). Un `<img>` o un `<iframe>` de otra web también piden 127.0.0.1: reciben la última versión,
    sin escanear la Drive.
  - La API rechaza un `Origin` ajeno o una petición cross-site/same-site, y nunca manda cabeceras CORS.
  - Solo `/` e `/index.html` sirven el panel (`GET`/`HEAD`); lo demás, 404.
  - Todas las respuestas llevan `X-Frame-Options: DENY`, `frame-ancestors 'none'`, `nosniff`,
    `Referrer-Policy: no-referrer` y `Cross-Origin-Resource-Policy: same-origin`.
  Las terminales abiertas cogen los alias nuevos con `rutas-refresh`, que antes quita los `cd-*` que
  definían sus ficheros (los de otro sitio no los toca) para que no sigan vivos los de carpetas
  renombradas; las terminales nuevas los cargan solas.
- **Que dos regeneraciones no se pisen:** cada `generate-dashboard.js` escribe su propio temporal
  (`dashboard.html.<pid>.tmp`) y lo renombra, así que siempre queda un dashboard completo, venga de
  donde venga (el servidor, `rutas-refresh`, un cron). Con un nombre fijo, una truncaba el temporal
  mientras la otra lo renombraba. Además, `regenerar()` en `serve-dashboard.js` no lanza dos a la vez,
  no vuelve a escanear si el dashboard tiene menos de 2 s y, al vencer el tope, mata el grupo de
  procesos entero y sirve la última versión. No quites nada de esto.

**La API de la extensión** (`/api/ext/*`; `tests/servidor.sh` y `tests/resolver.sh`, no quites nada):
- Solo responde a lo que pide una extensión: `Sec-Fetch-Site: none` y `Sec-Fetch-Mode: cors`, y si trae `Origin`, el de
  una extensión. No mires el ID de la extensión: en un GET, Chrome no manda su `Origin` (comprobado con Chrome 158). El
  filtro de `Host` va antes, nunca manda cabeceras CORS, y `/api/regenerate` sigue sin atender a la extensión.
- `resolver.js` solo devuelve carpetas del índice (`datos.json`): nada de la petición se usa como ruta ni se abre, y
  `xattr` solo recibe rutas del índice. No adivina: si en la Mac hay IDs y el de la página no está, o si la ruta de la
  URL o las migas dicen otro padre, contesta «no encontrada».
- Una Unidad compartida vale con el número de su carpeta local y sin él («Norte (1)» es «Norte» en la web). Su raíz se
  conoce por su ID (`0A…Uk9PVA`) y se busca solo entre las Unidades, nunca en My Drive. Si dos encajan, van las dos.
- La nube de cada raíz (`section.nube`) sale de su ruta o de `RUTAS_NUBE_<ID>` (el prefijo en mayúsculas; `MD`, la raíz
  sin prefijo).

**Para AIs — REGLA CRÍTICA:**
- Si creas/borras/renombras carpetas o editas `commands.json` → `node "$RUTAS_DIR/generate-dashboard.js"`.
- Para cambiar la **UI**: edita `src/`, luego **recompila** (`npm run build` / `rutas-jump-rebuild`) **y
  commitea `ui/dashboard.bundle.js`**. Editar `src/` sin recompilar NO cambia nada (el dashboard inyecta
  el bundle commiteado).
- **Nunca** edites a mano `dashboard.html` (generado) ni `ui/dashboard.bundle.js` (compilado).

**La marca** (el design system de `design/`, en la raíz del repo):
- El bundle la importa al compilar: `design/tokens/tokens.js`, las fuentes (Lexend y Martian Mono) y el símbolo, que
  entran como data: URL. Para cambiarla, se cambia el design system y se recompila; en `src/` no se escriben colores
  de la marca. De Spectrum solo se copia su escala de grises (`GRISES` en `src/theme.js`), por la luminosidad de cada
  paso: al actualizar Spectrum, se comprueba en el bundle.
- Las variables de cada tema cuelgan de `data-rutas-scheme` en `<html>` (lo pone `App`), porque Spectrum pone a la vez
  todas sus clases de tema en su raíz; así llegan también a los tooltips y avisos, que se pintan fuera de ella.
- El favicon va en línea en `dashboard.template.html`, porque el servidor solo sirve `/`. Es
  `design/assets/favicon/favicon.svg`, y `tests/test_design.py` falla si se queda atrás.
- Un `RUTAS_EMOJI` o un `RUTAS_ACCENT` propios mandan: el emoji sustituye al símbolo (también en el favicon) y el color,
  al turquesa. El texto que va sobre él (blanco u oscuro) y el de los chips los calcula `theme.js` para que se lean
  en los dos temas. Vacíos, y también `🗂️` y `#0070f3` (lo que el instalador escribía antes
  por defecto), dan la marca: `propio()` en `generate-dashboard.js`.
- El texto monoespaciado (comandos, rutas, alias) lleva la clase `rutas-mono`, nunca una familia en línea: la regla de
  la letra de `theme.js` va con `!important`.

## Lanzadores por CLI y bóveda de credenciales

La barra lateral se genera desde `launchers.json`: una entrada por CLI, cada una con sus
`modos` (excluyentes) y `toggles` (acumulativos). El botón `[📋 <CLI>]` de cada fila copia
`llave unlock <ámbito> && cd '<ruta>' && <bin> <modo> <toggles>`.

El **ámbito de la bóveda es de la máquina**, no de cada CLI: sale de `RUTAS_LLAVE_AMBITO`
(`rutas.config.sh`, gitignored) y llega a la UI como `data.llaveAmbito`. Vacío = el entorno no
cifra credenciales: sin nota y sin prefijo. Nada específico de una bóveda concreta se commitea:
lo de esta máquina vive en `rutas.config.sh` y `commands.local.json`, y el repo solo lleva la
documentación de cómo activarlo (`rutas.config.example.sh`, README).

También son de la máquina, y por eso viven en `rutas.config.sh`:

- `RUTAS_CLIS` filtra por `id` las CLIs de `launchers.json` que salen en la barra lateral (vacío = todas).
- `RUTAS_LANZADOR_<PREFIJO>` da a una raíz su **propio lanzador**, que llega a la UI como
  `section.lanzador`. En esa raíz el 📋 copia `<lanzador> '<subcarpeta relativa>' <modo> <toggles>`:
  sin `cd`, porque lo hace el lanzador. Solo lo genera con la CLI de bin `claude`; con otra, esa raíz
  no tiene comando y la CLI sale ahí en gris. Y **nunca lleva los toggles `warn`**, porque el lanzador trae sus propias
  confirmaciones. La raíz de una ruta es la de `base` más larga que la contiene (`seccionDe` en
  `src/data.js`), porque un home en `$HOME` contiene a todas las demás.

**Ningún agente es obligatorio, tampoco Claude Code.** `generate-dashboard.js` marca cada CLI con `instalada`
(`instalados.js`): su `bin` en el `PATH` (solo las entradas absolutas) o en las carpetas de siempre (`~/.local/bin`,
Homebrew, npm, nvm, Bun, Volta), porque bajo launchd o systemd el servidor tiene un `PATH` corto. Un `<bin>-shim` no
cuenta; lo de `buscar` sí, si es un ejecutable, y no llega a la UI. Una entrada de `buscar` puede empezar por `~` o por
una `$VARIABLE` (Codex mira primero `$AGENTES_CODEX_PREFIJO`, como su shim); sin valor, esa entrada no se mira, porque
si no `$X/bin/codex` acabaría en `/bin/codex`. El panel y la extensión deciden con `cliInstalada`, `sinComando` y
`cliPorDefecto` de `extension/lib/rutas.js`: la que no está sale en gris, se puede elegir, pero `buildCommand` no le da
comando, y al abrir sale la primera instalada. No des por hecho que la primera de `launchers.json` está.

Reglas que **no** se rompen:

- **Los flags son por CLI, nunca una plantilla común.** En codex `-c` es `--config` (TOML), no
  «continuar»; continuar es el subcomando `resume --last`. `agy` usa el paquete `flag` de Go y
  aborta ante un flag desconocido. Verifica contra `--help` antes de tocar `launchers.json`.
- **El modo va inmediatamente tras el binario** (puede ser un subcomando), los toggles después.
- **Comillas simples** en todo `cd` que se copia, el del botón «cd» y el de cada CLI (`cdCommand` y
  `shellQuote` en `src/data.js`): en dobles, una ruta con `!` se expande en silencio, y una con
  `$(…)` o `` `…` `` ejecuta lo que lleva. Y el comando es **una línea sin salto final**, o el terminal
  lo ejecutaría al pegarlo: si la ruta lleva un carácter de control, `shellQuote` la escribe en
  `$'…'` con `\xHH`. Además, el panel no lista carpetas con caracteres de control (`tests/ui.sh`).
- **La app nunca ejecuta nada ni emite `llave unlock --force`**, y jamás menciona, define o
  exporta `LLAVE_PIN`. El PIN se teclea en la terminal del usuario.
- La sonda de `GET /api/llave` mira las rutas del manifiesto (`~/.llave/manifiestos/*.txt`),
  **no** el directorio del tmpfs: un `unlock` fallido deja ese directorio creado y daría
  «abierta» en falso. Solo comprueba existencia y tipo; nunca lee contenidos.
- Los toggles con `warn: true` nunca se leen de `localStorage`: arrancan siempre en su `default`
  (hoy `true` en las tres CLIs, por decisión del usuario — el comando los lleva puestos y
  desmarcarlos dura solo esa sesión). Los demás sí se recuerdan.

**Dueño del servidor:** si existe la unidad `rutas-jump.service` (systemd de usuario), ella
manda: `rutas-jump`/`rutas-jump-stop` hacen `systemctl --user start|stop`. En macOS hace lo mismo
el LaunchAgent `~/Library/LaunchAgents/com.rutas-jump.plist` (`launchctl bootstrap|kickstart|bootout`;
la plantilla está en el README).
Sin ninguno de los dos se cae al modo `nohup`+`pkill` de siempre. No mezcles dos dueños del puerto.
`rutas-jump-reiniciar` (`install.sh --reiniciar`, que pasa `bootstrap.sh`) reinicia con su dueño solo el servidor
de este módulo (la unidad o el LaunchAgent que lanzan su `serve-dashboard.js`), y solo si está en marcha.
Bajo launchd el PATH no trae `/usr/local/bin`: por eso el servidor antepone la carpeta de su `node` al
lanzar `regenerate-rutas.sh`. Y `node` necesita el permiso de macOS para leer la Drive (File Provider):
sin él, la regeneración se queda esperando y, al llegar al tope, se sirve la última versión.

## Instalador y configuración

`rutas.config.sh` lo sourcean bash y zsh (`loader.sh`, `regenerate-rutas.sh`) y lo lee `readConfig` de
`config.js` (usado por `generate-dashboard.js` y `serve-dashboard.js`) **con las mismas reglas de comillas**
(y `$HOME`), sin ejecutarlo. Reglas (`tests/instalar.sh`; no quites nada):

- `install.sh` **no reescribe** `rutas.config.sh`: al reinstalar cambia en su sitio solo `RUTAS_BASE`,
  `RUTAS_PORT`, `RUTAS_TITLE`, `RUTAS_EMOJI` y `RUTAS_ACCENT`, y solo las que cambian (en una instalación nueva no
  escribe las vacías: sin emoji ni acento, el panel lleva la marca). Lo demás
  (`RUTAS_ROOT_*`, `RUTAS_LLAVE_AMBITO`, `RUTAS_CLIS`, `RUTAS_LANZADOR_*`, comentarios) se queda igual.
- Todo valor que escribe, en `rutas.config.sh` y en el bloque del rc, va entre comillas dobles, con
  `\`, `$`, `` ` `` y `"` escapados, y los saltos de línea se rechazan. Lo que imprime para copiar va
  entre comillas simples. `--base` se guarda absoluto y sin barra final.
- El bloque del rc se reconoce por sus marcas ancladas (`# >>> rutas-jump >>>` y `# <<< rutas-jump <<<`):
  si no casan, el instalador no toca el rc ni la configuración.
- `rutas-jump-stop`, sin unidad ni LaunchAgent, solo mata `node <RUTAS_DIR>/serve-dashboard.js`.

## Mantener actualizado (opcional)

Cron de ejemplo (Linux/ChromeOS), cada 30 min:
```cron
*/30 * * * * /bin/bash "$RUTAS_DIR/regenerate-rutas.sh" >/dev/null 2>&1
```

## Troubleshooting

| Síntoma | Causa | Solución |
|---|---|---|
| `cd-foo: command not found` tras crear carpeta | aliases desactualizados | `rutas-refresh` |
| Una carpeta sale sin alias en el dashboard, o un `cd-*` lleva a una carpeta que ya no existe | aliases desactualizados (recargar solo rehace el dashboard) | botón «Actualizar» del dashboard, o `rutas-refresh` |
| No aparecen aliases en terminal nueva | el rc no sourcea `loader.sh` | re-ejecutar `bash install.sh` |
| `regenerate-rutas.sh` falla con "falta rutas.config.sh" | no instalado | `bash install.sh` |
| `regenerate-rutas.sh` falla con "ninguna raíz … existe" | la Drive sin montar, o rutas de `RUTAS_ROOT_*` que ya no existen | montarla o corregir `rutas.config.sh`; mientras, `rutas.generated.sh` sigue como estaba |
| El dashboard no abre | falta `node`, o puerto ocupado | instalar Node; `rutas-jump-stop` y reintentar |
