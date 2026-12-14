# Tipografia

*[English](typography.md) · [Español](typography.es.md) · Português*

Duas famílias, ambas variáveis e ambas sob a SIL Open Font License 1.1. Seguem em `assets/fonts/` como woff2, com
`fonts.css`; nada é carregado da rede.

| Família | Papel | Eixos | CSS |
|---|---|---|---|
| **Lexend** | A marca tipográfica, os títulos e todo o texto da interface | peso 100–900 | `var(--hj-font-display)`, `var(--hj-font-ui)` |
| **Martian Mono** | Tudo o que possas colar num terminal: comandos, caminhos, aliases, flags | peso 100–800, largura 75–112,5 % | `var(--hj-font-mono)` |

Lexend foi desenhada para se ler com facilidade, com espaçamento generoso que resulta bem num painel lateral denso.
Martian Mono é larga e nítida; os comandos usam a largura de 87,5 % (`--hj-mono-stretch-command`) para caber mais numa
linha sem diminuir o tamanho.

## Pesos

| Token | Valor | Utilização |
|---|---|---|
| `--hj-weight-regular` | 400 | Texto de corpo |
| `--hj-weight-medium` | 500 | Etiquetas, opções, chips |
| `--hj-weight-semibold` | 600 | Botões, etiquetas de campo, texto em destaque |
| `--hj-weight-bold` | 700 | A marca tipográfica e títulos grandes |

## Escala

| Token | Tamanho | Utilização |
|---|---|---|
| `--hj-text-2xs` | 11 px | Etiquetas de campo em maiúsculas (com `--hj-tracking-caps`) |
| `--hj-text-xs` | 12 px | Chips, linhas de estado, a flag do interruptor |
| `--hj-text-sm` | 13 px | Texto secundário, blocos de comando, controlos segmentados |
| `--hj-text-base` | 14 px | Texto de corpo no painel e na extensão |
| `--hj-text-md` | 16 px | O botão principal, nomes de pasta |
| `--hj-text-lg` | 18 px | O nome da marca em cabeçalhos |
| `--hj-text-xl` a `--hj-text-6xl` | 20–64 px | Títulos na documentação e em páginas |

Entrelinha: `--hj-leading-tight` 1,1 para títulos grandes, `snug` 1,25 para texto curto de interface, `normal` 1,5 para
parágrafos e `code` 1,6 para blocos de comando.

## Regras

- **Maiúscula apenas inicial** em todo o lado: «Copiar comando», não «Copiar Comando». Maiúsculas apenas nas etiquetas
  pequenas de campo, com espaçamento entre letras.
- **Comandos em monoespaçada, sempre,** mesmo dentro de uma frase: `claude -c`.
- **A marca tipográfica é um desenho.** Usa os SVG em `assets/logo/`, não texto editável; num cabeçalho, `.hj-brand`
  compõe-na com texto editável em tamanhos pequenos com o mesmo peso e espaçamento entre letras (−0,03 em).
- **Nenhuma outra família.** Os tipos de letra do sistema servem apenas de alternativa enquanto o woff2 carrega.
