# Phidi

*English · [Español](mascot.es.md) · [Português](mascot.pt-PT.md)*

Phidi is a jumping spider (*Phidippus*): small, round and big-eyed. Before it leaps it anchors a safety line, which is
what harness-jump does for your agents.

<p>
  <img src="../assets/mascot/phidi-idle.svg" alt="Phidi sitting still" width="120">
  <img src="../assets/mascot/phidi-hanging.svg" alt="Phidi hanging from its safety line" width="120">
  <img src="../assets/mascot/phidi-jump.svg" alt="Phidi jumping" width="120">
  <img src="../assets/mascot/phidi-search.svg" alt="Phidi with a magnifier" width="120">
  <img src="../assets/mascot/phidi-unsure.svg" alt="Phidi, not sure" width="120">
  <img src="../assets/mascot/phidi-asleep.svg" alt="Phidi asleep" width="120">
</p>

## Poses

| Pose | File | When |
|---|---|---|
| idle | `phidi-idle.svg` | The default; about pages, the README |
| hanging | `phidi-hanging.svg` | Loading, welcome, onboarding; GitHub's social preview |
| jump | `phidi-jump.svg` | A copy worked; success. The safety line runs back to where it took off |
| search | `phidi-search.svg` | Resolving which local folder a cloud folder is |
| unsure | `phidi-unsure.svg` | Two or more folders match: the person chooses |
| asleep | `phidi-asleep.svg` | The local server (127.0.0.1:7777) doesn't answer |

Each pose is a 256 × 256 SVG with a transparent background, plus a 512 px PNG.

## Anatomy

Seen from the front: the square, rounded head; two white brows; the two big front eyes with their highlights and two
small side eyes; the iridescent chelicerae (Glint to Iris); two white pedipalps; the abdomen behind the head, with the
white triangle of *Phidippus*; eight legs, the front pair banded in white. The safety line is always teal.

The body is Basalt `#23272D` with a Slate `#626B6C` rim, the abdomen Shale `#2A3035`: a black spider on light
backgrounds that stays solid on dark ones, where pure ink would turn into an outline. The abdomen has no pair of
spots: next to the triangle they read as a second face.

## Rules

- **One Phidi per screen,** in empty, waiting and success states. Not as decoration in working views.
- **Phidi doesn't speak.** No speech bubbles with words: the interface says what happens; Phidi shows how it feels.
  A symbol (a question mark, "z z") is fine.
- **Never scary:** no realistic hair, fangs or red eyes, no swarms, no dropping on people.
- **Smallest size:** 48 px. Under that, use the symbol.
- **Always the same Phidi:** new poses reuse the parts in `build/marca.py` (head, eyes, legs, abdomen) rather than a
  new drawing.
- **Light or dark backgrounds,** the same files: nothing to add behind Phidi.
- **Hanging:** place it so the thread runs off the top edge of what holds it (the card, the panel, the canvas). A
  thread that stops in mid-air reads as an antenna.
- **The toast doesn't use Phidi:** at 32 px it would be under the smallest size, so it shows the symbol
  (`.hj-toast__symbol`).
