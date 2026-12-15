# Phidi

*[English](mascot.md) · [Español](mascot.es.md) · Português*

Phidi é uma aranha saltadora (*Phidippus*): pequena, redonda e de olhos grandes. Antes de saltar ancora um fio de
segurança, que é o que harness-jump faz pelos teus agentes.

<p>
  <img src="../assets/mascot/phidi-idle.svg" alt="Phidi em repouso" width="120">
  <img src="../assets/mascot/phidi-hanging.svg" alt="Phidi pendurada no seu fio de segurança" width="120">
  <img src="../assets/mascot/phidi-jump.svg" alt="Phidi a saltar" width="120">
  <img src="../assets/mascot/phidi-search.svg" alt="Phidi com uma lupa" width="120">
  <img src="../assets/mascot/phidi-unsure.svg" alt="Phidi com dúvidas" width="120">
  <img src="../assets/mascot/phidi-asleep.svg" alt="Phidi a dormir" width="120">
</p>

## Poses

| Pose | Ficheiro | Quando |
|---|---|---|
| repouso | `phidi-idle.svg` | Por omissão; páginas «sobre», o README |
| pendurada | `phidi-hanging.svg` | Carregamento, boas-vindas, primeiros passos; a pré-visualização social do GitHub |
| salto | `phidi-jump.svg` | Uma cópia correu bem; sucesso. O fio de segurança volta ao ponto de partida |
| pesquisa | `phidi-search.svg` | A resolver a que pasta local corresponde uma pasta na nuvem |
| dúvida | `phidi-unsure.svg` | Duas ou mais pastas coincidem: a pessoa escolhe |
| a dormir | `phidi-asleep.svg` | O servidor local (127.0.0.1:7777) não responde |

Cada pose é um SVG de 256 × 256 com fundo transparente, mais um PNG de 512 px.

## Anatomia

Vista de frente: a cabeça quadrada e arredondada; duas sobrancelhas brancas; os dois grandes olhos frontais com os seus
brilhos e dois olhos laterais pequenos; as quelíceras iridescentes (de Glint para Iris); dois pedipalpos brancos; o
abdómen atrás da cabeça, com o triângulo branco de *Phidippus*; oito patas, com o par frontal riscado a branco. O fio
de segurança é sempre Teal (turquesa).

O corpo é Basalt `#23272D` (basalto) com contorno Slate `#626B6C` (ardósia), e o abdómen Shale `#2A3035` (xisto): uma
aranha preta em fundos claros que se mantém sólida nos escuros, onde Ink puro ficaria apenas como contorno. O abdómen
não tem par de pintas: junto ao triângulo parecem uma segunda cara.

## Regras

- **Uma Phidi por ecrã,** em estados vazios, de espera e de sucesso. Não como decoração em vistas de trabalho.
- **Phidi não fala.** Sem balões de fala com palavras: a interface diz o que acontece; Phidi mostra o que sente. Um
  símbolo (um ponto de interrogação, «z z») serve.
- **Nunca assustadora:** sem pelos realistas, presas nem olhos vermelhos, sem enxames, sem cair em cima de ninguém.
- **Tamanho mínimo:** 48 px. Abaixo disso, usa o símbolo.
- **Sempre a mesma Phidi:** as poses novas reutilizam as peças de `build/marca.py` (cabeça, olhos, patas, abdómen) em
  vez de um desenho novo.
- **Fundos claros ou escuros,** os mesmos ficheiros: não há nada para acrescentar atrás de Phidi.
- **Pendurada:** coloca-a de modo que o fio saia pela margem superior do que a contém (o cartão, o painel, a área de
  desenho). Um fio que termina no ar parece uma antena.
- **O toast não usa Phidi:** a 32 px ficaria abaixo do tamanho mínimo, por isso mostra o símbolo
  (`.hj-toast__symbol`).
