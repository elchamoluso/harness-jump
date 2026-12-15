# Cor

*[English](color.md) · [Español](color.es.md) · Português*

Gerado por `design/build/explorador.py` a partir de `tokens/harness-jump.json` (v1.0.0): edita o JSON e depois corre
a geração. A suite de testes verifica todos os números desta página.

Teal (turquesa) com Ink (tinta) e Iris como apoio. Teal é a cor das quelíceras de Phidi; Ink é o seu corpo; Iris é
onde termina a iridescência. Tudo o resto é discreto: neutros com um toque de Teal, e Amber (âmbar) e Rose (rosa)
apenas para avisos e erros.

## Teal

| Token | Nome | Hex | OKLCH | Utilização |
|---|---|---|---|---|
| `--hj-teal-glint` | Glint | `#2EE6CF` | L 0.83 · C 0.142 · H 182 | Início do gradiente iridescente (as quelíceras de Phidi) |
| `--hj-teal-300` | Teal 300 | `#3FE0CD` | L 0.82 · C 0.132 · H 183 | Texto de destaque e o prompt em modo escuro |
| `--hj-teal-400` | Teal 400 | `#35D5C3` | L 0.79 · C 0.129 · H 184 | Hover de destaque em modo escuro |
| `--hj-teal-500` | Teal | `#14C3B1` | L 0.74 · C 0.128 · H 183 | A cor de marca: o mosaico do símbolo, botões principais, sucesso |
| `--hj-teal-550` | Teal 550 | `#14B3A2` | L 0.69 · C 0.120 · H 183 | Hover de destaque em modo claro |
| `--hj-teal-600` | Teal 600 | `#159F90` | L 0.63 · C 0.109 · H 183 | A camada local em diagramas claros |
| `--hj-teal-700` | Teal 700 | `#0B766B` | L 0.51 · C 0.088 · H 183 | Texto de destaque em modo claro |
| `--hj-teal-950` | Deep teal | `#0D1F1C` | L 0.22 · C 0.025 · H 182 | Texto e ícones sobre Teal |
| `--hj-teal-soft-light` | Teal wash | `#D4F5EF` | L 0.94 · C 0.035 · H 183 | Chips tingidos em modo claro |
| `--hj-teal-soft-dark` | Teal deep wash | `#042D29` | L 0.27 · C 0.044 · H 185 | Chips tingidos em modo escuro |

## Iris

| Token | Nome | Hex | OKLCH | Utilização |
|---|---|---|---|---|
| `--hj-iris-300` | Iris 300 | `#A59CFF` | L 0.74 · C 0.141 · H 287 | Texto informativo e ligações em modo escuro |
| `--hj-iris-400` | Iris 400 | `#8F84FF` | L 0.68 · C 0.176 · H 285 | O anel de foco em modo escuro |
| `--hj-iris-500` | Iris | `#6D5DFC` | L 0.59 · C 0.227 · H 281 | A cor de apoio: anel de foco em modo claro, a camada de agente, fim do gradiente |
| `--hj-iris-600` | Iris 600 | `#5546E0` | L 0.51 · C 0.223 · H 279 | Texto informativo e ligações em modo claro |
| `--hj-iris-soft-light` | Iris wash | `#E9EBFF` | L 0.94 · C 0.027 · H 281 | Notas informativas em modo claro |
| `--hj-iris-soft-dark` | Iris deep wash | `#23243C` | L 0.27 · C 0.044 · H 281 | Notas informativas em modo escuro |

## Neutros

| Token | Nome | Hex | OKLCH | Utilização |
|---|---|---|---|---|
| `--hj-neutral-0` | White | `#FFFFFF` | L 1.00 · C 0.000 · H 90 | Superfícies em modo claro |
| `--hj-neutral-25` | Mist | `#F3FAF8` | L 0.98 · C 0.008 · H 177 | O fundo claro |
| `--hj-neutral-50` | Snow | `#EEF4F2` | L 0.96 · C 0.007 · H 174 | Texto em modo escuro; a superfície invertida |
| `--hj-neutral-75` | Frost | `#E8F3F0` | L 0.96 · C 0.012 · H 178 | Zonas rebaixadas e hovers em modo claro |
| `--hj-neutral-100` | Rime | `#DCEBE7` | L 0.93 · C 0.017 · H 178 | Linhas finas em modo claro |
| `--hj-neutral-300` | Lichen | `#9AA7A4` | L 0.72 · C 0.015 · H 181 | Texto secundário em modo escuro |
| `--hj-neutral-400` | Pebble | `#879190` | L 0.65 · C 0.012 · H 190 | Contornos de campos em modo claro (3:1) |
| `--hj-neutral-500` | Slate | `#626B6C` | L 0.52 · C 0.011 · H 205 | Contornos de campos em modo escuro (3:1); o contorno do corpo de Phidi |
| `--hj-neutral-600` | Moss | `#56605E` | L 0.48 · C 0.013 · H 182 | Texto secundário em modo claro |
| `--hj-neutral-800` | Shale | `#2A3035` | L 0.31 · C 0.012 · H 243 | Linhas finas e o segmento elevado em modo escuro; o abdómen de Phidi |
| `--hj-neutral-850` | Basalt | `#23272D` | L 0.27 · C 0.013 · H 258 | Zonas rebaixadas e hovers em modo escuro; o corpo de Phidi |
| `--hj-neutral-900` | Coal | `#1B1E23` | L 0.23 · C 0.011 · H 261 | Superfícies em modo escuro |
| `--hj-neutral-925` | Ink | `#15161A` | L 0.20 · C 0.008 · H 275 | Texto em modo claro; a cabeça do símbolo |
| `--hj-neutral-950` | Night | `#111316` | L 0.19 · C 0.007 · H 258 | O fundo escuro |
| `--hj-neutral-990` | Pit | `#0B0C0E` | L 0.15 · C 0.005 · H 264 | O bloco de comando em modo escuro |

## Amber (avisos)

| Token | Nome | Hex | OKLCH | Utilização |
|---|---|---|---|---|
| `--hj-amber-500` | Amber | `#E19916` | L 0.74 · C 0.151 · H 74 | Avisos: flags de risco como --dangerously-skip-permissions; a camada de escudo; texto de aviso em modo escuro |
| `--hj-amber-600` | Amber 600 | `#BF8111` | L 0.65 · C 0.134 · H 74 | A camada de escudo em diagramas claros |
| `--hj-amber-700` | Amber 700 | `#946206` | L 0.54 · C 0.112 · H 74 | Texto de aviso em modo claro |
| `--hj-amber-950` | Deep amber | `#241A05` | L 0.22 · C 0.038 · H 84 | Texto sobre Amber |
| `--hj-amber-soft-light` | Amber wash | `#FFEFDC` | L 0.96 · C 0.031 · H 72 | Notas de aviso em modo claro |
| `--hj-amber-soft-dark` | Amber deep wash | `#33230A` | L 0.27 · C 0.045 · H 76 | Notas de aviso em modo escuro |

## Rose (erros)

| Token | Nome | Hex | OKLCH | Utilização |
|---|---|---|---|---|
| `--hj-rose-400` | Rose 400 | `#F47B88` | L 0.72 · C 0.148 · H 15 | Texto de erro em modo escuro |
| `--hj-rose-500` | Rose | `#EF5B6B` | L 0.67 · C 0.182 · H 17 | Erros e ações destrutivas |
| `--hj-rose-700` | Rose 700 | `#C7344B` | L 0.56 · C 0.183 · H 17 | Texto de erro em modo claro |
| `--hj-rose-950` | Deep rose | `#2A0A0F` | L 0.20 · C 0.053 · H 14 | Texto sobre Rose |
| `--hj-rose-soft-light` | Rose wash | `#FFEDED` | L 0.96 · C 0.020 · H 17 | Notas de erro em modo claro |
| `--hj-rose-soft-dark` | Rose deep wash | `#3A1D1E` | L 0.27 · C 0.046 · H 18 | Notas de erro em modo escuro |

## Sky (a camada na nuvem)

| Token | Nome | Hex | OKLCH | Utilização |
|---|---|---|---|---|
| `--hj-sky-200` | Sky | `#A6DCFF` | L 0.87 · C 0.074 · H 237 | A camada na nuvem em diagramas escuros |
| `--hj-sky-700` | Steel | `#467A89` | L 0.55 · C 0.060 · H 218 | A camada na nuvem em diagramas claros |

## Papéis

Usa estes nos componentes, nunca as cores em bruto acima. O modo claro segue o sistema; define `data-theme="light"`
ou `"dark"` em qualquer elemento para o fixar.

| Token | Utilização | Claro | Escuro |
|---|---|---|---|
| `--hj-bg` | O fundo da página ou do painel, por baixo de tudo o resto. | `neutral.25` · `#F3FAF8` | `neutral.950` · `#111316` |
| `--hj-surface` | Cartões, campos de entrada e botões secundários, sobre bg. | `neutral.0` · `#FFFFFF` | `neutral.900` · `#1B1E23` |
| `--hj-surface-2` | Preenchimentos de hover, notas neutras, botões desativados e a calha do controlo segmentado. | `neutral.75` · `#E8F3F0` | `neutral.850` · `#23272D` |
| `--hj-raised` | O segmento selecionado, elevado acima da sua calha surface-2: mais claro do que a calha em ambos os temas. | `neutral.0` · `#FFFFFF` | `neutral.800` · `#2A3035` |
| `--hj-line` | Linhas finas e contornos de cartão: decorativos, abaixo de 3:1. | `neutral.100` · `#DCEBE7` | `neutral.800` · `#2A3035` |
| `--hj-line-strong` | Contornos de campos, botões secundários e outros controlos: 3:1 ou mais sobre surface. | `neutral.400` · `#879190` | `neutral.500` · `#626B6C` |
| `--hj-ink` | Texto de corpo, títulos e ícones. | `neutral.925` · `#15161A` | `neutral.50` · `#EEF4F2` |
| `--hj-muted` | Texto secundário: dicas, legendas, textos indicativos, a flag de um interruptor. | `neutral.600` · `#56605E` | `neutral.300` · `#9AA7A4` |
| `--hj-inverse` | O toast: a única superfície invertida. | `neutral.925` · `#15161A` | `neutral.50` · `#EEF4F2` |
| `--hj-on-inverse` | Texto sobre inverse. | `neutral.50` · `#EEF4F2` | `neutral.925` · `#15161A` |
| `--hj-accent` | Preenchimentos Teal: o botão principal (um por vista), um interruptor ligado, o ponto de ok; o hífen no nome da marca. | `teal.500` · `#14C3B1` | `teal.500` · `#14C3B1` |
| `--hj-accent-hover` | O botão principal em hover. | `teal.550` · `#14B3A2` | `teal.400` · `#35D5C3` |
| `--hj-on-accent` | Texto e ícones sobre accent. | `teal.950` · `#0D1F1C` | `teal.950` · `#0D1F1C` |
| `--hj-accent-text` | Texto Teal: aliases e o ícone de pasta. | `teal.700` · `#0B766B` | `teal.300` · `#3FE0CD` |
| `--hj-accent-soft` | Preenchimentos Teal suaves: chips de alias, o agente selecionado, a seleção de texto. | `teal.soft-light` · `#D4F5EF` | `teal.soft-dark` · `#042D29` |
| `--hj-iris` | Preenchimentos Iris: o ponto de ocupado e a camada de agente em diagramas. | `iris.500` · `#6D5DFC` | `iris.500` · `#6D5DFC` |
| `--hj-iris-text` | Ligações e notas informativas. | `iris.600` · `#5546E0` | `iris.300` · `#A59CFF` |
| `--hj-iris-soft` | O fundo da nota informativa. | `iris.soft-light` · `#E9EBFF` | `iris.soft-dark` · `#23243C` |
| `--hj-focus` | O anel de foco, de 2 px com um espaço de 2 px, em todos os controlos. | `iris.500` · `#6D5DFC` | `iris.400` · `#8F84FF` |
| `--hj-warn` | Preenchimentos Amber: um interruptor de risco ligado, o ponto de bloqueado. | `amber.500` · `#E19916` | `amber.500` · `#E19916` |
| `--hj-on-warn` | Texto sobre warn. | `amber.950` · `#241A05` | `amber.950` · `#241A05` |
| `--hj-warn-text` | Texto de aviso e a flag do interruptor de risco quando ligado. | `amber.700` · `#946206` | `amber.500` · `#E19916` |
| `--hj-warn-soft` | O fundo da nota de aviso. | `amber.soft-light` · `#FFEFDC` | `amber.soft-dark` · `#33230A` |
| `--hj-danger` | Preenchimentos Rose: o ponto de erro e botões destrutivos. | `rose.500` · `#EF5B6B` | `rose.500` · `#EF5B6B` |
| `--hj-on-danger` | Texto sobre danger. | `rose.950` · `#2A0A0F` | `rose.950` · `#2A0A0F` |
| `--hj-danger-text` | Texto de erro. | `rose.700` · `#C7344B` | `rose.400` · `#F47B88` |
| `--hj-danger-soft` | O fundo da nota de erro. | `rose.soft-light` · `#FFEDED` | `rose.soft-dark` · `#3A1D1E` |
| `--hj-code-bg` | Blocos de comando: escuros em ambos os temas, como um terminal. | `neutral.925` · `#15161A` | `neutral.990` · `#0B0C0E` |
| `--hj-code-ink` | Texto de comando. | `neutral.50` · `#EEF4F2` | `neutral.50` · `#EEF4F2` |
| `--hj-code-muted` | Flags e comentários em comandos. | `neutral.300` · `#9AA7A4` | `neutral.300` · `#9AA7A4` |
| `--hj-code-prompt` | O prompt $. | `teal.300` · `#3FE0CD` | `teal.300` · `#3FE0CD` |
| `--hj-code-warn` | Flags de risco em comandos, como --dangerously-skip-permissions. | `amber.500` · `#E19916` | `amber.500` · `#E19916` |
| `--hj-logo-plate` | A placa branca atrás do logótipo de um agente (o botão de lançamento, o seletor de agente), em ambos os temas, para que cada logótipo mantenha as suas cores. | `neutral.0` · `#FFFFFF` | `neutral.0` · `#FFFFFF` |

## Contraste

Rácios WCAG 2.2 de todos os pares que os componentes usam.

| Texto | Sobre | Precisa | Claro | Escuro |
|---|---|---|---|---|
| `ink` | `bg` | 7:1 | 17.08 | 16.71 |
| `ink` | `surface` | 7:1 | 18.08 | 15.01 |
| `ink` | `surface-2` | 7:1 | 15.94 | 13.47 |
| `ink` | `raised` | 7:1 | 18.08 | 11.99 |
| `muted` | `bg` | 4.5:1 | 6.14 | 7.48 |
| `muted` | `surface` | 4.5:1 | 6.50 | 6.71 |
| `muted` | `surface-2` | 4.5:1 | 5.73 | 6.03 |
| `accent-text` | `bg` | 4.5:1 | 5.20 | 11.30 |
| `accent-text` | `surface` | 4.5:1 | 5.50 | 10.15 |
| `accent-text` | `surface-2` | 4.5:1 | 4.85 | 9.11 |
| `accent-text` | `accent-soft` | 4.5:1 | 4.74 | 9.03 |
| `iris-text` | `bg` | 4.5:1 | 5.94 | 7.80 |
| `iris-text` | `surface` | 4.5:1 | 6.29 | 7.00 |
| `iris-text` | `surface-2` | 4.5:1 | 5.54 | 6.29 |
| `iris-text` | `iris-soft` | 4.5:1 | 5.33 | 6.33 |
| `warn-text` | `bg` | 4.5:1 | 4.95 | 7.77 |
| `warn-text` | `surface` | 4.5:1 | 5.24 | 6.98 |
| `warn-text` | `warn-soft` | 4.5:1 | 4.65 | 6.33 |
| `danger-text` | `bg` | 4.5:1 | 4.93 | 7.12 |
| `danger-text` | `surface` | 4.5:1 | 5.22 | 6.39 |
| `danger-text` | `danger-soft` | 4.5:1 | 4.62 | 5.85 |
| `on-accent` | `accent` | 4.5:1 | 7.70 | 7.70 |
| `on-accent` | `accent-hover` | 4.5:1 | 6.50 | 9.32 |
| `on-warn` | `warn` | 4.5:1 | 7.16 | 7.16 |
| `on-danger` | `danger` | 4.5:1 | 5.55 | 5.55 |
| `on-inverse` | `inverse` | 7:1 | 16.23 | 16.23 |
| `code-ink` | `code-bg` | 7:1 | 16.23 | 17.57 |
| `code-prompt` | `code-bg` | 4.5:1 | 10.98 | 11.89 |
| `code-muted` | `code-bg` | 4.5:1 | 7.26 | 7.86 |
| `code-warn` | `code-bg` | 4.5:1 | 7.55 | 8.17 |
| `focus` | `bg` | 3:1 | 4.29 | 6.12 |
| `focus` | `surface` | 3:1 | 4.54 | 5.50 |
| `focus` | `surface-2` | 3:1 | 4.00 | 4.94 |
| `line-strong` | `surface` | 3:1 | 3.24 | 3.06 |

## Junto a outros logótipos

O seletor de agente mostra os logótipos de Claude Code, Codex e agy, e a extensão vive dentro do Google Drive. As
nossas cores mantêm uma distância CIEDE2000 de 10 ou mais face às deles (abaixo de 5 parecem a mesma cor).

| Nossa | Mais próxima | Distância |
|---|---|---|
| Teal `#14C3B1` | Verde da OpenAI `#10A37F` | 11.4 |
| Iris `#6D5DFC` | Azul da Google `#4285F4` | 15.6 |
| Amber `#E19916` | Amarelo da Google `#FBBC04` | 10.3 |
| Rose `#EF5B6B` | Vermelho da Google `#EA4335` | 11.8 |
| Sky `#A6DCFF` | Azul do Gemini e do agy `#3186FF` | 23.7 |

## As quatro camadas

As quatro camadas da arquitetura, para diagramas. Cada conjunto mantém-se distinto (CIEDE2000 de 10 ou mais) para visão normal e para deuteranopia, protanopia e tritanopia (Machado 2009, severidade 1).

| Camada | Claro | Escuro |
|---|---|---|
| nuvem | `#467A89` | `#A6DCFF` |
| local | `#159F90` | `#14C3B1` |
| escudo | `#BF8111` | `#E19916` |
| agente | `#6D5DFC` | `#6D5DFC` |

- **Claro**, menor distância: normal 19.0 · deutan 12.6 · protan 16.7 · tritan 12.3.
- **Escuro**, menor distância: normal 24.6 · deutan 15.3 · protan 20.2 · tritan 11.5.

## Terminal (ANSI)

Uma paleta de terminal para fundos escuros (neutral.950). As cores normais atingem 5.5:1 e as brilhantes 9:1 sobre esse fundo; black e bright black são para texto esbatido.

| Posição | Normal | Brilhante |
|---|---|---|
| black | `#2A3035` | `#6B7674` |
| red | `#E75F66` | `#FF9898` |
| green | `#30A054` | `#70C784` |
| yellow | `#B18509` | `#D8AF54` |
| blue | `#528ED9` | `#84B8FA` |
| magenta | `#987BE1` | `#BDA8FE` |
| cyan | `#019D91` | `#58C6B9` |
| white | `#C9D3D0` | `#F7FBFA` |

Fundo `#111316`, primeiro plano `#EEF4F2`, cursor `#3FE0CD`, seleção `#1E3F3B`.
