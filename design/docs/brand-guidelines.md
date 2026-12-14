# Brand guidelines

*English · [Español](brand-guidelines.es.md) · [Português](brand-guidelines.pt-PT.md)*

## The story

harness-jump lets coding agents (Claude Code, Codex, agy) jump between machines and folders while every guard stays
on: one portable brain, with a harness.

Its mascot is **Phidi**, a jumping spider (genus *Phidippus*). Before a jumping spider leaps, it anchors a silk safety
line, so if the jump goes wrong it can climb back. A jump with a harness: the same gesture as the kit.

Jumping spiders also see better than almost any other small animal, with two huge front eyes. Phidi looks before it
jumps: the extension shows the exact command before you copy it.

## Personality

- **Careful.** It shows what will run, names the risky flags and never runs anything on its own.
- **Quick.** One click from a folder in your cloud drive to an agent in your terminal.
- **Curious and friendly.** A small, round, big-eyed spider, never a scary one.
- **Local and honest.** It talks only to your own computer (127.0.0.1) and says so.

## Principles for the interface

1. **The safety line first.** Before any copy, show the command. Risky flags (`--dangerously-skip-permissions`) are
   amber and come with one sentence that says what they allow.
2. **One jump per view.** Each view has a single primary action: the teal button. Everything else is secondary.
3. **A quiet interface, Phidi for the moments.** The working views are plain: ink, neutrals and one teal accent. Phidi
   appears in empty, waiting and success states, one at a time, never as decoration.
4. **Both themes, always.** Every view works in light and dark from the same tokens. Nothing hard-codes a colour.
5. **Measured, not guessed.** Text reaches WCAG AA or better in both themes, focus rings reach 3:1, and colours stay
   apart for colour-blind users. The test suite enforces it.

## The pieces

| Piece | Where | Rules |
|---|---|---|
| Logo | [logo.md](logo.md) | Symbol on its teal tile; lockup with the teal hyphen; small symbol under 24 px |
| Phidi | [mascot.md](mascot.md) | Six poses, one per state; never speaks; one per screen |
| Colour | [color.md](color.md) | Teal, ink and iris; amber and rose only for warnings and errors |
| Type | [typography.md](typography.md) | Lexend for words, Martian Mono for anything you could paste in a terminal |
| Components | [components.md](components.md) | Buttons, agent picker, modes, switches, chips, status, toast, command block |
| Voice | [voice.md](voice.md) | Short, plain and specific; English, Spanish and European Portuguese |

## Names

- **harness-jump**: always lowercase, always with the hyphen, also at the start of a sentence. In code: `harness-jump`.
- **Phidi**: capitalised. A spider, not a person: "Phidi jumps", "its safety line".
- **The extension**: "Phidi · harness-jump" in the Chrome Web Store and in the toolbar.
- **The 7777 panel**: rutas-jump, served on `127.0.0.1:7777`.
- **The agents**: by their product names in prose (Claude Code, Codex, Antigravity) and by their commands in code
  (`claude`, `codex`, `agy`).
