# Guia de marca

*[English](brand-guidelines.md) · [Español](brand-guidelines.es.md) · Português*

## A história

harness-jump permite que os agentes de código (Claude Code, Codex, agy) saltem entre computadores e pastas mantendo
todas as proteções ativas: um único cérebro portátil, com arnês.

A sua mascote é **Phidi**, uma aranha saltadora (género *Phidippus*). Antes de saltar, uma aranha saltadora ancora um
fio de segurança de seda para poder subir de volta se o salto correr mal. Um salto com arnês: o mesmo gesto que o kit.

As aranhas saltadoras também veem melhor do que quase qualquer outro animal pequeno, com dois enormes olhos frontais.
Phidi olha antes de saltar: a extensão mostra o comando exato antes de o copiares.

## Personalidade

- **Cuidadosa.** Mostra o que vai ser executado, indica as flags de risco e nunca executa nada por conta própria.
- **Rápida.** Um clique desde uma pasta na tua drive na nuvem até um agente no teu terminal.
- **Curiosa e simpática.** Uma aranha pequena, redonda e de olhos grandes, nunca assustadora.
- **Local e honesta.** Fala apenas com o teu próprio computador (127.0.0.1) e diz isso claramente.

## Princípios para a interface

1. **O fio de segurança primeiro.** Antes de qualquer cópia, mostra o comando. As flags de risco
   (`--dangerously-skip-permissions`) ficam em Amber (âmbar) e vêm com uma frase que diz o que permitem.
2. **Um salto por vista.** Cada vista tem uma única ação principal: o botão Teal (turquesa). Tudo o resto é secundário.
3. **Uma interface tranquila; Phidi para os momentos certos.** As vistas de trabalho são simples: Ink (tinta), neutros
   e um único destaque Teal. Phidi aparece em estados vazios, de espera e de sucesso, uma de cada vez, nunca como
   decoração.
4. **Ambos os temas, sempre.** Cada vista funciona em claro e em escuro a partir dos mesmos tokens. Nada fixa cores no
   código.
5. **Medido, não a olho.** O texto atinge WCAG AA ou superior em ambos os temas, os anéis de foco chegam a 3:1 e as
   cores mantêm-se distintas para utilizadores com daltonismo. A suite de testes garante-o.

## As peças

| Peça | Onde | Regras |
|---|---|---|
| Logótipo | [logo.pt-PT.md](logo.pt-PT.md) | Símbolo no seu mosaico Teal; composição com o hífen Teal; símbolo pequeno abaixo de 24 px |
| Phidi | [mascot.pt-PT.md](mascot.pt-PT.md) | Seis poses, uma por estado; nunca fala; uma por ecrã |
| Cor | [color.pt-PT.md](color.pt-PT.md) | Teal, Ink e Iris; Amber e Rose (rosa) apenas para avisos e erros |
| Tipografia | [typography.pt-PT.md](typography.pt-PT.md) | Lexend para palavras, Martian Mono para tudo o que possas colar num terminal |
| Componentes | [components.pt-PT.md](components.pt-PT.md) | Botões, seletor de agente, modos, interruptores, chips, estado, toast, bloco de comando |
| Voz | [voice.pt-PT.md](voice.pt-PT.md) | Curta, direta e específica; inglês, espanhol e português europeu |

## Nomes

- **harness-jump**: sempre em minúsculas, sempre com o hífen, também no início de uma frase. Em código: `harness-jump`.
- **Phidi**: com maiúscula inicial. Uma aranha, não uma pessoa: «Phidi salta», «o seu fio de segurança».
- **A extensão**: «Phidi · harness-jump» na Chrome Web Store e na barra de ferramentas.
- **O painel 7777**: rutas-jump, servido em `127.0.0.1:7777`.
- **Os agentes**: pelos nomes de produto em prosa (Claude Code, Codex, Antigravity) e pelos seus comandos em código
  (`claude`, `codex`, `agy`).
