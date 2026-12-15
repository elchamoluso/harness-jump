# harness-jump · sistema de design

*[English](README.md) · [Español](README.es.md) · Português*

A marca e o kit de interface de **harness-jump**: o logótipo, Phidi a mascote, os tokens de design, os tipos de letra e
os componentes que o painel 7777 (rutas-jump) e a extensão do Chrome partilham.

Abre [`index.html`](index.html) num navegador para ver tudo, ao vivo, em claro e em escuro.

<p>
  <img src="assets/logo/lockup-light.svg#gh-light-mode-only" alt="harness-jump" height="56">
  <img src="assets/logo/lockup-dark.svg#gh-dark-mode-only" alt="harness-jump" height="56">
</p>

## Num relance

| | |
|---|---|
| Versão | 1.0.0 (vê [`CHANGELOG.md`](CHANGELOG.md)) |
| Símbolo | A cara de Phidi, uma aranha saltadora, num mosaico Teal (turquesa) |
| História | Antes de saltar, uma aranha saltadora ancora um fio de segurança de seda. Um salto com arnês: o que o kit faz pelos teus agentes. |
| Cor de marca | Teal `#14C3B1`, com Ink `#15161A` (tinta) e Iris `#6D5DFC` |
| Tipografia | Lexend (interface e marca tipográfica) e Martian Mono (comandos), ambas sob SIL OFL 1.1 |
| Temas | Claro e escuro, a partir dos mesmos tokens; todos os pares de texto medidos (AA ou superior) |

## O que está aqui

| Caminho | O que é |
|---|---|
| `tokens/harness-jump.json` | A fonte de verdade: cor, tipografia, espaçamento, raios, sombras, movimento, as paletas de camadas e ANSI, e as regras de contraste |
| `tokens/primitives/`, `tokens/semantic/` | As camadas CSS, geradas a partir do JSON (propriedades personalizadas `--hj-*`) |
| `tokens/components/` | `base.css` e `components.css`, escritos à mão usando apenas os tokens semânticos |
| `tokens/index.css` | Um único ponto de entrada com `@import`, por ordem de cascata |
| `tokens/harness-jump.css` | Todas as camadas num só ficheiro, para a extensão e shadow roots |
| `tokens/tokens.js` | Os mesmos tokens como módulo ES, para o painel em React |
| `assets/fonts/` | Lexend e Martian Mono em woff2 variável, `fonts.css` e as respetivas licenças |
| `assets/logo/` | Símbolo (completo, pequeno para 16 px, a uma cor), marca tipográfica e composições para fundos claros e escuros |
| `assets/favicon/` | `favicon.svg`, `favicon.ico` (16, 32, 48), PNGs e `apple-touch-icon.png` |
| `assets/icons/extension/`, `assets/icons/app/` | Ícones da extensão do Chrome (16, 32, 48, 128) e ícones de aplicação (180, 192, 512, 1024) |
| `assets/icons/ui/` | Doze ícones de interface, de 24 × 24, com traço em `currentColor` |
| `assets/mascot/` | Phidi em seis poses, em SVG e em PNG de 512 px |
| `assets/banners/` | Os banners do README (claro e escuro) e a pré-visualização social do GitHub |
| `docs/` | Os guias: [marca](docs/brand-guidelines.pt-PT.md), [logótipo](docs/logo.pt-PT.md), [Phidi](docs/mascot.pt-PT.md), [cor](docs/color.pt-PT.md), [tipografia](docs/typography.pt-PT.md), [componentes](docs/components.pt-PT.md), [voz](docs/voice.pt-PT.md) |
| `build/` | Os scripts que geram tudo o que está acima |
| `SKILL.md` | A versão curta, para agentes de código |

## Usa-o

Numa página, liga os tipos de letra e os tokens, e envolve a tua vista em `.hj-app`:

```html
<link rel="stylesheet" href="design/assets/fonts/fonts.css">
<link rel="stylesheet" href="design/tokens/index.css">

<body class="hj-app">
  <button class="hj-btn hj-btn--primary">Copy command</button>
</body>
```

Os componentes leem apenas tokens semânticos (`--hj-bg`, `--hj-ink`, `--hj-accent`…), pelo que seguem o modo claro ou
escuro do sistema. Para fixar um tema, define `data-theme="light"` ou `data-theme="dark"` em qualquer elemento. Em
React:

```js
import { tokens } from '../../design/tokens/tokens.js';
tokens.color.dark.accent; // "#14C3B1"
```

## Geração

Tudo o que está em `tokens/` e `assets/` vem de código. Edita o JSON ou um script, nunca um ficheiro gerado.

```sh
python3 design/build/tokens.py        # CSS, tokens.js e fonts.css a partir do JSON
python3 design/build/marca.py         # todos os SVG: logótipo, favicon, banners, Phidi, ícones de interface
python3 design/build/raster.py        # PNG e favicon.ico a partir desses SVG (precisa de Chrome ou Chromium)
python3 design/build/explorador.py    # index.html, docs/components.md e docs/color.md
```

Os quatro usam apenas a biblioteca padrão. Mais um script, `contornos.py`, converte os textos fixos da marca em
contornos para que nenhum SVG dependa de um tipo de letra instalado. Precisa de
`pip install fonttools brotli uharfbuzz`, e só o corres quando um desses textos ou um tipo de letra muda.

`tokens.py`, `marca.py` e `explorador.py` aceitam `--check`: terminam com erro se algum ficheiro gerado estiver
desatualizado. `tokens.py --check` também falha se uma cor de texto cair abaixo do seu contraste mínimo ou se duas
cores de camada ficarem demasiado próximas para alguém com deficiência na visão das cores. A suite de testes
(`tests/test_design.py`) corre estas verificações.

## Utilização da marca

- **Código, tokens, CSS e scripts** estão sob a licença MIT, tal como o resto do repositório.
- **Os tipos de letra** estão sob a SIL Open Font License 1.1: vê `assets/fonts/OFL-*.txt`. Lexend tem um nome de tipo
  de letra reservado (*Reserved Font Name*), por isso é distribuída por inteiro, tal como foi publicada, e nunca é
  recortada aqui.
- **Os logótipos dos agentes** no painel vêm de [Lobe Icons](https://github.com/lobehub/lobe-icons) (MIT). São marcas
  registadas da Anthropic, da OpenAI e da Google, usadas apenas para nomear cada CLI.
- **O nome, o logótipo e Phidi** identificam este projeto. Usa-os livremente para falar sobre harness-jump: em artigos,
  palestras, tutoriais ou num fork que indique que é um fork. Por favor, não os uses como nome ou logótipo de outro
  projeto ou produto, não alteres o logótipo nem sugiras que o projeto apoia algo que não apoia. A licença MIT cobre o
  código; não cede o nome.
