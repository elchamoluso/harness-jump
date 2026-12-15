# La ficha de la Chrome Web Store

Lo que se rellena en el panel de desarrollador de la Chrome Web Store (https://chrome.google.com/webstore/devconsole) al
publicar la extensión o subir una versión nueva. La política de privacidad está en [`privacy.md`](privacy.md), en
inglés, español y portugués. Los textos para pegar van en bloques de código, con cada párrafo en una sola línea: la
descripción es texto plano y la tienda enseña los saltos de línea tal cual.

## El paquete

- `python3 -I empaquetar-extension.py`, desde el módulo, deja `dist/rutas-jump-extension-<versión>.zip`. Lleva solo
  lo que carga Chrome y el manifest va sin `key`.
- La tienda no acepta dos veces la misma versión: antes de cada subida, sube `version` en `extension/manifest.json`.
- Sin `key`, el ID lo pone la tienda y no es el de la extensión descomprimida. El de la tienda es
  `jgcebcpemnbojnlnakmfjkchjpnhahed`, y su ficha pública, https://chromewebstore.google.com/detail/jgcebcpemnbojnlnakmfjkchjpnhahed.
  rutas-jump acepta los dos, porque no fija el ID: mira las cabeceras `Sec-Fetch-*` y que el `Origin` sea
  `chrome-extension://`. Las opciones de la extensión explican de dónde sale el ID en cada caso. Si instalas la de la
  tienda, quita la descomprimida, para no tener dos paneles iguales.

## La ficha («Store listing»)

- **Nombre y resumen:** salen del manifest (`nombre` y `descripcion` de `_locales`). El resumen tiene como mucho 132
  caracteres.
- **Idioma por defecto:** inglés (`default_locale`). Como el paquete lleva `_locales`, la ficha pide la descripción de
  cada idioma: inglés, español y portugués de Portugal.
- **Descripción:** sin listas de marcas ni de agentes. La tienda rechaza como spam una descripción con muchas marcas
  («excessive keywords»), así que los agentes no se nombran.

  Inglés:

  ```text
  Copy the command that opens your coding agent in the local copy of the cloud folder you are looking at.

  Open a folder in Google Drive, and the side panel, or a small button on the page, finds the same folder on your computer. It gives you a terminal command ready to paste: it goes into that folder and starts a new session of your agent, or continues or resumes the last one. Choose the agent, the session and its options, then copy the command, the cd or the path with one click. The Search, Favorites and Commands views work on any page.

  It needs rutas-jump, the local dashboard of harness-jump (open source, MIT), running on your computer: https://github.com/elchamoluso/harness-jump

  How it handles your data:
  • On cloud folder pages it reads the page address, its title and the folder names in the breadcrumb, and sends them only to rutas-jump on your own computer (127.0.0.1) to find the matching local folder.
  • Nothing is sent to the developer or to anyone else. No analytics, no remote code.
  • It never runs anything: it only copies text to your clipboard when you click.

  Dropbox and OneDrive are experimental and off by default. Turning them on in the options asks Chrome for permission to read those sites.
  ```

  Español:

  ```text
  Copia el comando que abre tu agente de programación en la copia local de la carpeta de la nube que estás viendo.

  Abre una carpeta en Google Drive y el panel lateral, o un botón pequeño en la página, encuentra la misma carpeta en tu equipo. Te da un comando de terminal listo para pegar: entra en esa carpeta y abre una sesión nueva de tu agente, o continúa o reanuda la última. Elige el agente, la sesión y sus opciones, y copia el comando, el cd o la ruta con un clic. Las vistas Buscar, Favoritos y Comandos funcionan en cualquier página.

  Necesita rutas-jump, el panel local de harness-jump (código abierto, MIT), en marcha en tu equipo: https://github.com/elchamoluso/harness-jump

  Cómo trata tus datos:
  • En las páginas de carpetas de la nube lee la dirección, el título y los nombres de las carpetas de las migas de pan, y solo los envía a rutas-jump en tu propio equipo (127.0.0.1) para encontrar la carpeta local que coincide.
  • No se envía nada al desarrollador ni a nadie más. Sin analítica y sin código remoto.
  • Nunca ejecuta nada: solo copia texto al portapapeles cuando haces clic.

  Dropbox y OneDrive son experimentales y vienen apagados. Al activarlos en las opciones, Chrome te pide permiso para leer esos sitios.
  ```

  Portugués de Portugal:

  ```text
  Copie o comando que abre o seu agente de programação na cópia local da pasta da nuvem que está a ver.

  Abra uma pasta no Google Drive e o painel lateral, ou um pequeno botão na página, encontra a mesma pasta no seu computador. Dá-lhe um comando de terminal pronto a colar: entra nessa pasta e abre uma nova sessão do seu agente, ou continua ou retoma a última. Escolha o agente, a sessão e as respetivas opções e copie o comando, o cd ou o caminho com um clique. As vistas Pesquisar, Favoritos e Comandos funcionam em qualquer página.

  Precisa do rutas-jump, o painel local do harness-jump (código aberto, MIT), em execução no seu computador: https://github.com/elchamoluso/harness-jump

  Como trata os seus dados:
  • Nas páginas de pastas da nuvem lê o endereço, o título e os nomes das pastas do trilho de navegação, e só os envia para o rutas-jump no seu próprio computador (127.0.0.1) para encontrar a pasta local correspondente.
  • Nada é enviado ao programador nem a mais ninguém. Sem análise e sem código remoto.
  • Nunca executa nada: só copia texto para a área de transferência quando clica.

  O Dropbox e o OneDrive são experimentais e vêm desligados. Ao ativá-los nas opções, o Chrome pede autorização para ler esses sites.
  ```

- **Categoría:** Developer Tools.
- **Sitio web:** https://harness-jump.dev/. **Soporte:** https://github.com/elchamoluso/harness-jump/issues.
  - Hasta que la web esté publicada y la tienda apruebe la extensión, el sitio web es
    https://github.com/elchamoluso/harness-jump. Cambiar la ficha la manda otra vez a revisión, así que se cambia una
    vez aprobada, con la «Official URL» y la política de privacidad.
- **«Official URL»:** `harness-jump.dev`, en cuanto el dominio esté verificado en Search Console con la cuenta de la
  tienda.
- **Icono de la tienda:** `extension/iconos/icon-128.png`, que sale de `design/` con 96 px de dibujo y 16 de margen
  transparente, como pide la tienda.
- **Capturas:** cuatro por idioma, de 1280 × 800, en PNG de 24 bits (sin canal alfa). La tienda admite cinco como mucho.
  1. «Esta carpeta», sobre una carpeta de Google Drive, en claro, con el botón de la página abierto.
  2. «Buscar», en oscuro.
  3. Una carpeta de una Unidad compartida, con otro agente y «Continuar».
  4. Las opciones.

  Se hacen con Chrome sin ventana, sobre una página de Drive de mentira y un rutas-jump de prueba con datos de ejemplo
  (la cuenta `ana@example.com`), nunca con carpetas de verdad. La vista «Comandos» no sale, porque su catálogo
  (`commands.json`) está en español.
- **Tesela pequeña** (440 × 280, no se traduce): el símbolo, el logotipo, una frase en inglés y Phidi, sobre Ink.

## Privacidad («Privacy practices»)

Los textos de este apartado van en inglés, para la revisión.

- **Propósito único** («Single purpose»):

  ```text
  From a cloud folder page (Google Drive, and optionally Dropbox and OneDrive), find the local copy of that folder and copy the terminal command that opens the user's coding agent in it, using the open-source rutas-jump server that runs on the user's own computer.
  ```

- **Por qué cada permiso** («Permission justification»):

  ```text
  sidePanel: the extension's main interface is a side panel. It shows the local folder found for the open cloud folder, lets the user choose the agent and the session, and copies the command.

  storage: saves the user's settings (local server port, in-page button on or off, enabled clouds), the chosen agent and its options, the local folder the user picked when a cloud folder matched several, and the in-page button position. Risky options are kept only in session storage, in memory.

  scripting: registers the extension's own in-page button script, which is packaged with the extension, on Dropbox or OneDrive and SharePoint pages, only after the user turns those optional sites on in the options and Chrome grants the permission. No code from outside the package is injected.

  Host permission https://drive.google.com/*: reads the address, the title and the breadcrumb folder names of the Google Drive folder page the user is viewing, to find its local copy, and shows the in-page button there.

  Host permissions http://127.0.0.1/* and http://localhost/*: the extension talks only to the rutas-jump server that the user runs on their own computer, to look up the local folder and its commands. It contacts no other server.

  Optional host permissions (www.dropbox.com, onedrive.live.com, *.sharepoint.com): the same as Google Drive, only after the user turns these clouds on in the options.
  ```

- **Código remoto:** «No, I am not using remote code». Todo el código va en el paquete.
- **Datos («Data usage»):** marca «Web history» (la dirección y el título de la página de la carpeta) y «Website content»
  (los nombres de las carpetas de las migas de pan). La tienda pide declararlos aunque no salgan del equipo. Solo van a
  rutas-jump, en 127.0.0.1: ni al desarrollador ni a terceros.
- **Certificaciones:** las tres. No se venden ni se ceden datos, no se usan para nada distinto del propósito único, y no
  se usan para valorar la solvencia ni para préstamos.
- **Política de privacidad:** https://harness-jump.dev/privacy/, que lleva la de la extensión (de
  [`privacy.md`](privacy.md)) y la de la web. Hasta el cambio de arriba,
  https://github.com/elchamoluso/harness-jump/blob/main/modules/rutas-jump/tienda/privacy.md.

## Para la revisión

En «Test instructions», el usuario y la contraseña de prueba se quedan vacíos. «Additional instructions» admite 500
caracteres como mucho y corta lo que sobra sin avisar; se guarda con «Save changes». Este texto tiene 497:

```text
Needs rutas-jump, harness-jump's open-source local server, on 127.0.0.1:7777 (macOS or Linux, with git, bash and Node.js):
1. git clone https://github.com/elchamoluso/harness-jump.git
2. bash harness-jump/modules/rutas-jump/install.sh --base <folder> --yes --no-shell
3. cd harness-jump/modules/rutas-jump && node serve-dashboard.js
4. Open the side panel: Search works on any page. With a Google Drive for desktop folder as --base, open it in Drive.
It runs nothing: it only copies text on click.
```

## Al subirla

- La extensión es del editor «elchamoluso». Si la cuenta tiene más de uno, elígelo arriba, en «Publisher», antes de
  buscarla.
- Para enviar nada a revisión, el editor necesita un correo de contacto verificado (Settings). «Why can't I submit?» dice
  lo que falta.
- Cambia el idioma de la ficha con el selector «Language» y comprueba cuál quedó antes de pegar: a veces no cambia, y el
  texto de un idioma pisa el de otro.
- Para quitar una captura, confirma «Remove» en el diálogo. Si no, se queda, y al subir más avisa del máximo de cinco.
- «Submit for review» viene con «Publish automatically after it has passed review» marcado.
- Las revisiones no avisan por correo: el estado se mira en el panel.
