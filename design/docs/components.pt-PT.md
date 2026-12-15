# Componentes

*[English](components.md) · [Español](components.es.md) · Português*

As peças que o painel 7777 e a extensão do Chrome partilham. Ficam em `tokens/components/components.css` (e no
pacote, `tokens/harness-jump.css`), usam apenas tokens semânticos e funcionam em claro e em escuro sem código extra.
Envolve uma vista em `.hj-app` para os estilos base. Vê-as ao vivo em `design/index.html`.

Este ficheiro é gerado por `design/build/explorador.py` a partir da mesma marcação que o explorador apresenta. Os
ícones são os ficheiros em `assets/icons/ui/`, incorporados a 16 px; os logótipos dos agentes vêm de
`modules/rutas-jump/src/logos/` (Lobe Icons, MIT).

## Botões

Principal para a única ação primária de uma vista; secundário para o resto; fantasma dentro de barras de ferramentas. Ícones a 16 px. Um botão desativado fica neutro.

```html
<div class="demo-row">
  <button class="hj-btn hj-btn--primary"><!-- icon: copy --> Copy command</button>
  <button class="hj-btn hj-btn--secondary"><!-- icon: folder --> Copy path</button>
  <button class="hj-btn hj-btn--ghost"><!-- icon: refresh --> Refresh</button>
  <button class="hj-btn hj-btn--secondary hj-btn--icon" aria-label="More"><!-- icon: more --></button>
  <button class="hj-btn hj-btn--primary" disabled>Disabled</button>
</div>
```

## Botão de copiar

Define data-state="copied" durante cerca de 1.5 s após escrever na área de transferência: a etiqueta muda para um visto, com um pequeno salto.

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

## Botão de lançamento

A ação principal: copia o comando inteiro que abre o agente escolhido nessa pasta. Nunca executa nada, por isso a etiqueta começa por Copy; a linha abaixo diz o que o comando vai fazer. O logótipo do agente assenta numa placa branca, para que cada logótipo mantenha as suas próprias cores.

```html
<button class="hj-btn hj-btn--primary hj-btn--block hj-launch">
  <span class="hj-launch__logo"><img src="logos/claudecode.svg" alt=""></span>
  <span class="hj-launch__label">Copy command<small>Continue in Claude Code</small></span>
</button>
```

## Seletor de agente

Um grupo de botões de opção com os CLI de launchers.json, em mosaicos: o logótipo próprio do CLI, sobre a placa branca em ambos os temas, acima do seu nome de comando. Cabem três lado a lado mesmo num painel lateral na sua largura mínima (320 px).

```html
<div class="hj-cli" role="radiogroup" aria-label="Agent">
  <label class="hj-cli__opt"><input type="radio" name="cli-x" checked><img src="logos/claudecode.svg" alt=""><span class="hj-cli__name">claude</span></label>
  <label class="hj-cli__opt"><input type="radio" name="cli-x"><img src="logos/codex.svg" alt=""><span class="hj-cli__name">codex</span></label>
  <label class="hj-cli__opt"><input type="radio" name="cli-x"><img src="logos/antigravity.svg" alt=""><span class="hj-cli__name">agy</span></label>
</div>
```

## Modo de sessão

Um controlo segmentado: iniciar uma sessão nova, continuar a última ou escolher uma para retomar. O segmento selecionado fica elevado: mais claro do que a sua calha em ambos os temas.

```html
<div class="hj-seg" role="radiogroup" aria-label="Session">
  <label><input type="radio" name="mode-x">New</label>
  <label><input type="radio" name="mode-x" checked>Continue</label>
  <label><input type="radio" name="mode-x">Resume</label>
</div>
```

## Interruptores

Um por cada interruptor do lançador. Uma opção marcada como warn em launchers.json usa hj-switch--warn: em Amber (âmbar) quando ligada, com uma nota que diz o que permite. As opções warn nunca ficam guardadas: começam ligadas de cada vez.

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

Aliases em Teal (turquesa); caminhos a cinzento. O renderizador encurta um caminho longo numa / para que o nome da pasta apareça sempre, e coloca o caminho completo em title; as reticências de CSS, a partir do início, são apenas uma rede de segurança. Ambos são botões quando copiam algo.

```html
<div class="demo-row">
  <button class="hj-chip hj-chip--alias">cd-harness</button>
  <span class="hj-chip hj-chip--path" style="max-width: 240px" title="/Users/you/Drive/Projects/harness-jump/design"><bdi>…/harness-jump/design</bdi></span>
</div>
```

## Estado da ligação

Uma linha no topo do painel. data-state: ok, busy, locked (o cofre), off (o servidor local) ou error.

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

A confirmação após copiar: cores invertidas e o símbolo, a cara de Phidi, a entrar com um pequeno salto; desaparece ao fim de cerca de 2 s. Leva role="status" para que os leitores de ecrã a anunciem.

```html
<div class="hj-toast" role="status">
  <img class="hj-toast__symbol" src="assets/logo/symbol.svg" alt="">
  <span><strong>Copied.</strong> Paste it in your terminal.</span>
</div>
```

## Bloco de comando

O comando exato que o botão copia: uma linha, aspas simples, sem quebra de linha no fim. As flags de risco ficam em Amber. O renderizador coloca um <wbr> após cada / do caminho, para que um comando longo quebre entre pastas; as linhas seguintes avançam para lá do prompt. Uma flag passa inteira para a linha seguinte, e só parte nos seus próprios hífens num painel mais estreito do que a flag.

```html
<pre class="hj-cmd"><span class="hj-cmd__prompt">$ </span>cd '/<wbr>Users/<wbr>you/<wbr>Drive/<wbr>Projects/<wbr>harness-jump' && claude -c <span class="hj-cmd__flag--warn">--dangerously-skip-permissions</span></pre>
```

## Notas

Mensagens curtas dentro de uma vista: informação em Iris, avisos em Amber, erros em Rose (rosa). Uma frase, duas no máximo.

```html
<div class="demo-stack">
  <p class="hj-note hj-note--info"><!-- icon: info --><span>This folder is deeper than the index goes. Search for it instead.</span></p>
  <p class="hj-note hj-note--warn"><!-- icon: warning --><span>Two folders share this name. Pick the right one.</span></p>
  <p class="hj-note hj-note--danger"><!-- icon: warning --><span>The local server did not answer. Is rutas-jump running?</span></p>
</div>
```

## Campo de pesquisa e teclas

Os campos de entrada usam a linha forte (3:1) e o anel de foco em Iris.

```html
<div class="demo-stack">
  <div>
    <label class="hj-label" for="q-x">Search folders</label>
    <input class="hj-input" id="q-x" placeholder="harness, design, notes…">
  </div>
  <p class="demo-small">Press <kbd class="hj-kbd">/</kbd> to search.</p>
</div>
```

## Estados vazios

Phidi assume os estados vazios e de espera: a dormir quando o servidor local está desligado, com dúvidas quando duas pastas coincidem.

```html
<div class="demo-row demo-row--top">
  <div class="hj-empty"><img src="assets/mascot/phidi-asleep.svg" alt=""><strong>The local server is off</strong><span>Start rutas-jump on this computer and try again.</span></div>
  <div class="hj-empty"><img src="assets/mascot/phidi-unsure.svg" alt=""><strong>Two folders match</strong><span>Choose one; this browser will remember it.</span></div>
</div>
```

## Cabeçalho de marca

O símbolo e o nome no topo de uma vista. O hífen usa o Teal da marca, como no logótipo.

```html
<a class="hj-brand" href="#top"><img class="hj-brand__symbol" src="assets/logo/symbol.svg" alt=""><span class="hj-brand__name">harness<b>-</b>jump</span></a>
```

## O painel lateral montado

Como as peças se combinam no painel lateral da extensão (também no explorador).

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
