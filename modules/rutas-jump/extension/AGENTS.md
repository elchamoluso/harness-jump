# extension/ — la extensión de Chrome de rutas-jump

La extensión «Phidi · harness-jump» (Manifest V3) lleva el panel de rutas-jump a Google Drive, y a Dropbox y OneDrive
como experimentales: en la página de una carpeta de la nube encuentra su copia local y copia el comando que abre tu
agente allí. No usa npm: se carga descomprimida desde esta carpeta. Lo del módulo (el servidor y su API, `/api/ext/*`)
está en el `AGENTS.md` de arriba.

## Estructura

| Archivo | Qué es |
|---|---|
| `manifest.json` | Permisos, panel lateral, opciones y el botón de Drive. La `key` le da el mismo ID en todos los equipos: `fehhkcnecjdbciibcdkogdhnbhpcffoh` |
| `fondo.js` | Service worker (módulo): abre el panel, registra el botón en Dropbox y OneDrive cuando les das permiso y calcula el estado del botón (un content script no puede llamar a 127.0.0.1) |
| `panel.html` · `panel.css` · `panel.js` | El panel lateral: «Esta carpeta», «Buscar», «Favoritos» y «Comandos», la conexión y la bóveda |
| `en-pagina.js` · `en-pagina.css` | El botón dentro de la web de la nube: script clásico, shadow root cerrado y posición recordada por sitio |
| `opciones.html` · `opciones.js` | El puerto, el botón sí o no, Dropbox y OneDrive (permisos opcionales) y el ID |
| `lib/rutas.js` | El comando, las búsquedas y la regla de los toggles `warn`: **la misma fuente que el panel del 7777** (`src/data.js` y `src/launcher.js` la importan) |
| `lib/pagina.js` | Lo que sale de la URL de una nube y los trozos del comando para pintarlo (pura) |
| `lib/servidor.js` · `lib/estado.js` | Hablar con rutas-jump; lo que recuerda el navegador |
| `_locales/{en,es,pt_PT}/` | Los textos |
| `iconos/` · `marca/` · `logos/` | **Copias** de `design/` y de `src/logos/`: las pone `../marca-extension.sh` |
| `package.json` | Solo para que node trate los `.js` como módulos (tests y `node --check`); no entra en el zip |

## Reglas

- **Solo habla con rutas-jump en este equipo**, en 127.0.0.1 o localhost y en el puerto de las opciones
  (`lib/servidor.js`). Nada de red ni de código de fuera, ni `web_accessible_resources` ni `externally_connectable`.
- **Nunca ejecuta nada:** copia texto al portapapeles cuando haces clic. Nunca escribe `llave unlock --force` ni nombra
  `LLAVE_PIN`.
- **El comando sale de `lib/rutas.js`.** No lo armes en otro sitio: el panel del 7777 lo importa al compilar
  (`npm run build`, que también rehace `ui/dashboard.bundle.js`). El comando va en una línea, con comillas simples.
- **Un agente que no está instalado sale en gris y sin comando** (`cliInstalada` y `sinComando` de `lib/rutas.js`, los
  mismos del panel del 7777): se puede elegir, pero no se copia nada, y al abrir sale el primero instalado
  (`cliPorDefecto`, en `lib/estado.js`). Si no hay ninguno, el botón de la página lo dice (`sin-instalar`).
- **Los toggles `warn` nunca se guardan en disco:** viven en `chrome.storage.session` (`lib/estado.js`) y vuelven a su
  `default` al cerrar el navegador. Lo demás va a `chrome.storage.local`.
- **Nada de HTML desde texto:** ni `innerHTML` ni nada parecido. El panel construye el DOM con `h()`; el botón, con su
  shadow root cerrado, estilos por `adoptedStyleSheets` y la fuente por `FontFace` (los manda `fondo.js`).
- **Los permisos son exactos** (`tests/extension.sh`): fijos `sidePanel`, `storage` y `scripting`; hosts Drive,
  127.0.0.1 y localhost; Dropbox, OneDrive y SharePoint, opcionales. Sin `tabs` ni `<all_urls>`. Cambiar uno es una
  decisión: apúntala aquí.
- **La marca no se edita aquí:** se cambia en `design/` y se copia con `../marca-extension.sh`. Los tests fallan si una
  copia se queda atrás (`--comprobar`).
- **Los textos, en los tres idiomas** a la vez, con las mismas claves y marcadores. Toda clave que use el código tiene
  que existir (`tests/extension.sh`).
- **Lo que la extensión lee, guarda o envía, y sus permisos, están declarados** en la ficha de la Chrome Web Store
  (`../tienda/ficha.md`) y en su política de privacidad (`../tienda/privacy.md`, en tres idiomas). Si cambia algo de
  eso, cambia también esos dos archivos: la tienda retira una extensión cuya política no coincide con lo que hace.
- **La `key` es pública**; la clave privada no se guarda en ningún sitio. La tienda la rechaza:
  `../empaquetar-extension.py` la quita del zip (`dist/`, sin versionar).

## Probar

- `bash tests/extension.sh` (y `tests/servidor.sh` y `tests/resolver.sh` para la API), desde el módulo.
- En Chrome: `chrome://extensions` → «Modo de desarrollador» → «Cargar descomprimida» → esta carpeta. En las opciones,
  el puerto de tu rutas-jump.
