# Componentes

*[English](components.md) · Español · [Português](components.pt-PT.md)*

Las piezas que comparten el panel 7777 y la extensión de Chrome. Viven en `tokens/components/components.css` (y en
el paquete, `tokens/harness-jump.css`), usan solo tokens semánticos y funcionan en claro y en oscuro sin código
extra. Envuelve una vista en `.hj-app` para los estilos base. Míralas en vivo en `design/index.html`.

Este archivo lo genera `design/build/explorador.py` a partir del mismo marcado que renderiza el explorador. Los
iconos son los archivos de `assets/icons/ui/`, incrustados a 16 px; los logos de los agentes proceden de
`modules/rutas-jump/src/logos/` (Lobe Icons, MIT).

## Botones

Principal para la única acción primaria de una vista; secundario para el resto; fantasma dentro de barras de herramientas. Iconos a 16 px. Un botón deshabilitado se vuelve neutro.

```html
<div class="demo-row">
  <button class="hj-btn hj-btn--primary"><!-- icon: copy --> Copy command</button>
  <button class="hj-btn hj-btn--secondary"><!-- icon: folder --> Copy path</button>
  <button class="hj-btn hj-btn--ghost"><!-- icon: refresh --> Refresh</button>
  <button class="hj-btn hj-btn--secondary hj-btn--icon" aria-label="More"><!-- icon: more --></button>
  <button class="hj-btn hj-btn--primary" disabled>Disabled</button>
</div>
```

## Botón de copiar

Pon data-state="copied" durante unos 1.5 s tras escribir en el portapapeles: la etiqueta cambia a una marca de verificación, con un pequeño salto.

```html
<div class="demo-row">
  <button class="hj-btn hj-btn--secondary hj-btn--sm hj-copy" data-state="idle">
    <span class="hj-copy__idle"><!-- icon: copy --> Copy cd</span>
    <span class="hj-copy__done"><!-- icon: check --> Copied</span>
  </button>
  <button class="hj-btn hj-btn--secondary hj-btn--sm hj-copy" data-state="copied">
    <span class="hj-copy__idle"><!-- icon: copy --> Copy cd</span>
    <span class="hj-copy__done"><!-- icon: check --> Copied</span>
  </button>
</div>
```

## Botón de lanzamiento

La acción principal: copia el comando completo que abre el agente elegido en esa carpeta. Nunca ejecuta nada, así que la etiqueta empieza por Copy; la línea de abajo dice qué hará el comando. El logo del agente va sobre una base blanca, para que cada logo conserve sus propios colores.

```html
<button class="hj-btn hj-btn--primary hj-btn--block hj-launch">
  <span class="hj-launch__logo"><img src="logos/claudecode.svg" alt=""></span>
  <span class="hj-launch__label">Copy command<small>Continue in Claude Code</small></span>
</button>
```

## Selector de agente

Un grupo de botones de opción con los CLI de launchers.json, en forma de fichas: el logo propio del CLI, sobre la base blanca en ambos temas, encima de su nombre de comando. Caben tres en fila incluso en un panel lateral en su ancho mínimo (320 px).

```html
<div class="hj-cli" role="radiogroup" aria-label="Agent">
  <label class="hj-cli__opt"><input type="radio" name="cli-x" checked><img src="logos/claudecode.svg" alt=""><span class="hj-cli__name">claude</span></label>
  <label class="hj-cli__opt"><input type="radio" name="cli-x"><img src="logos/codex.svg" alt=""><span class="hj-cli__name">codex</span></label>
  <label class="hj-cli__opt"><input type="radio" name="cli-x"><img src="logos/antigravity.svg" alt=""><span class="hj-cli__name">agy</span></label>
</div>
```

## Modo de sesión

Un control segmentado: iniciar una sesión nueva, continuar la última o elegir una para reanudarla. El segmento seleccionado aparece elevado: más claro que su carril en ambos temas.

```html
<div class="hj-seg" role="radiogroup" aria-label="Session">
  <label><input type="radio" name="mode-x">New</label>
  <label><input type="radio" name="mode-x" checked>Continue</label>
  <label><input type="radio" name="mode-x">Resume</label>
</div>
```

## Interruptores

Uno por cada opción conmutable del lanzador. Una opción marcada como warn en launchers.json usa hj-switch--warn: en Amber (ámbar) cuando está activada, con una nota que dice qué permite. Las opciones warn nunca se guardan: arrancan activadas cada vez.

```html
<div class="demo-stack">
  <label class="hj-switch">
    <input type="checkbox" role="switch">
    <span class="hj-switch__track"></span>
    <span class="hj-switch__text"><span class="hj-switch__label">Opus</span><code>--model opus</code></span>
  </label>
  <label class="hj-switch hj-switch--warn">
    <input type="checkbox" role="switch" checked>
    <span class="hj-switch__track"></span>
    <span class="hj-switch__text"><span class="hj-switch__label">Skip permissions</span><code>--dangerously-skip-permissions</code></span>
  </label>
  <p class="hj-note hj-note--warn"><!-- icon: warning --><span>The agent will run commands without asking. Use it only in folders you trust.</span></p>
</div>
```

## Chips

Alias en Teal (turquesa); rutas en gris. El renderizador acorta una ruta larga en una / para que el nombre de la carpeta se vea siempre, y pone la ruta completa en title; los puntos suspensivos de CSS, desde el inicio, son solo una red de seguridad. Ambos son botones cuando copian algo.

```html
<div class="demo-row">
  <button class="hj-chip hj-chip--alias">cd-harness</button>
  <span class="hj-chip hj-chip--path" style="max-width: 240px" title="/Users/you/Drive/Projects/harness-jump/design"><bdi>…/harness-jump/design</bdi></span>
</div>
```

## Estado de conexión

Una línea en la parte superior del panel. data-state: ok, busy, locked (la bóveda), off (el servidor local) o error.

```html
<div class="demo-stack">
  <span class="hj-status" data-state="ok">Connected to 127.0.0.1:7777</span>
  <span class="hj-status" data-state="busy">Finding this folder…</span>
  <span class="hj-status" data-state="locked">Vault locked</span>
  <span class="hj-status" data-state="off">Local server off</span>
  <span class="hj-status" data-state="error">Something went wrong</span>
</div>
```

## Toast

La confirmación tras copiar: colores invertidos y el símbolo, la cara de Phidi, entrando con un pequeño salto; desaparece al cabo de unos 2 s. Lleva role="status" para que los lectores de pantalla lo anuncien.

```html
<div class="hj-toast" role="status">
  <img class="hj-toast__symbol" src="assets/logo/symbol.svg" alt="">
  <span><strong>Copied.</strong> Paste it in your terminal.</span>
</div>
```

## Bloque de comando

El comando exacto que copia el botón: una línea, comillas simples, sin salto de línea final. Los flags de riesgo van en Amber. El renderizador pone un <wbr> tras cada / de la ruta, de modo que un comando largo se parte entre carpetas; las líneas siguientes cuelgan más allá del prompt. Un flag pasa entero a la línea siguiente, y solo se parte por sus propios guiones en un panel más estrecho que el flag.

```html
<pre class="hj-cmd"><span class="hj-cmd__prompt">$ </span>cd '/<wbr>Users/<wbr>you/<wbr>Drive/<wbr>Projects/<wbr>harness-jump' && claude -c <span class="hj-cmd__flag--warn">--dangerously-skip-permissions</span></pre>
```

## Notas

Mensajes breves dentro de una vista: información en Iris, avisos en Amber, errores en Rose (rosa). Una frase, dos como mucho.

```html
<div class="demo-stack">
  <p class="hj-note hj-note--info"><!-- icon: info --><span>This folder is deeper than the index goes. Search for it instead.</span></p>
  <p class="hj-note hj-note--warn"><!-- icon: warning --><span>Two folders share this name. Pick the right one.</span></p>
  <p class="hj-note hj-note--danger"><!-- icon: warning --><span>The local server did not answer. Is rutas-jump running?</span></p>
</div>
```

## Campo de búsqueda y teclas

Los campos de entrada llevan la línea fuerte (3:1) y el anillo de foco en Iris.

```html
<div class="demo-stack">
  <div>
    <label class="hj-label" for="q-x">Search folders</label>
    <input class="hj-input" id="q-x" placeholder="harness, design, notes…">
  </div>
  <p class="demo-small">Press <kbd class="hj-kbd">/</kbd> to search.</p>
</div>
```

## Estados vacíos

Phidi sostiene los estados vacíos y de espera: dormida cuando el servidor local está apagado, dudando cuando coinciden dos carpetas.

```html
<div class="demo-row demo-row--top">
  <div class="hj-empty"><img src="assets/mascot/phidi-asleep.svg" alt=""><strong>The local server is off</strong><span>Start rutas-jump on this computer and try again.</span></div>
  <div class="hj-empty"><img src="assets/mascot/phidi-unsure.svg" alt=""><strong>Two folders match</strong><span>Choose one; this browser will remember it.</span></div>
</div>
```

## Cabecera de marca

El símbolo y el nombre en la parte superior de una vista. El guion toma el Teal de la marca, como en el logo.

```html
<a class="hj-brand" href="#top"><img class="hj-brand__symbol" src="assets/logo/symbol.svg" alt=""><span class="hj-brand__name">harness<b>-</b>jump</span></a>
```

## El panel lateral al completo

Cómo se combinan las piezas en el panel lateral de la extensión (también en el explorador).

```html
<div class="demo-panel">
  <header class="demo-panel__head">
    <a class="hj-brand" href="#top"><img class="hj-brand__symbol" src="assets/logo/symbol.svg" alt=""><span class="hj-brand__name">harness<b>-</b>jump</span></a>
    <button class="hj-btn hj-btn--ghost hj-btn--icon hj-btn--sm" aria-label="Refresh"><!-- icon: refresh --></button>
  </header>
  <span class="hj-status" data-state="ok">Connected to 127.0.0.1:7777</span>
  <section class="hj-card demo-panel__card">
    <span class="hj-label">This folder</span>
    <div class="demo-panel__folder"><!-- icon: folder --><strong>harness-jump</strong></div>
    <span class="hj-chip hj-chip--path" title="/Users/you/Drive/Projects/harness-jump"><bdi>…/Drive/Projects/harness-jump</bdi></span>
    <span class="hj-label">Agent</span>
    <div class="hj-cli" role="radiogroup" aria-label="Agent">
      <label class="hj-cli__opt"><input type="radio" name="p-cli-x" checked><img src="logos/claudecode.svg" alt=""><span class="hj-cli__name">claude</span></label>
      <label class="hj-cli__opt"><input type="radio" name="p-cli-x"><img src="logos/codex.svg" alt=""><span class="hj-cli__name">codex</span></label>
      <label class="hj-cli__opt"><input type="radio" name="p-cli-x"><img src="logos/antigravity.svg" alt=""><span class="hj-cli__name">agy</span></label>
    </div>
    <div class="hj-seg" role="radiogroup" aria-label="Session">
      <label><input type="radio" name="p-mode-x">New</label>
      <label><input type="radio" name="p-mode-x" checked>Continue</label>
      <label><input type="radio" name="p-mode-x">Resume</label>
    </div>
    <label class="hj-switch hj-switch--warn">
      <input type="checkbox" role="switch" checked>
      <span class="hj-switch__track"></span>
      <span class="hj-switch__text"><span class="hj-switch__label">Skip permissions</span><code>--dangerously-skip-permissions</code></span>
    </label>
    <button class="hj-btn hj-btn--primary hj-btn--block hj-launch">
      <span class="hj-launch__logo"><img src="logos/claudecode.svg" alt=""></span>
      <span class="hj-launch__label">Copy command<small>Continue in Claude Code</small></span>
    </button>
    <pre class="hj-cmd"><span class="hj-cmd__prompt">$ </span>cd '/<wbr>Users/<wbr>you/<wbr>Drive/<wbr>Projects/<wbr>harness-jump' && claude -c <span class="hj-cmd__flag--warn">--dangerously-skip-permissions</span></pre>
    <div class="demo-row">
      <button class="hj-btn hj-btn--secondary hj-btn--sm hj-copy" data-state="idle"><span class="hj-copy__idle"><!-- icon: copy --> cd</span><span class="hj-copy__done"><!-- icon: check --> Copied</span></button>
      <button class="hj-btn hj-btn--secondary hj-btn--sm hj-copy" data-state="idle"><span class="hj-copy__idle"><!-- icon: copy --> Path</span><span class="hj-copy__done"><!-- icon: check --> Copied</span></button>
      <button class="hj-chip hj-chip--alias">cd-harness</button>
    </div>
  </section>
</div>
```
