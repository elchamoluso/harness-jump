# Guía de marca

*[English](brand-guidelines.md) · Español · [Português](brand-guidelines.pt-PT.md)*

## La historia

harness-jump permite que los agentes de código (Claude Code, Codex, agy) salten entre ordenadores y carpetas manteniendo
todas las protecciones activas: un único cerebro portátil, con arnés.

Su mascota es **Phidi**, una araña saltadora (género *Phidippus*). Antes de saltar, una araña saltadora ancla un hilo de
seguridad de seda para poder trepar de vuelta si el salto sale mal. Un salto con arnés: el mismo gesto que el kit.

Las arañas saltadoras además ven mejor que casi cualquier otro animal pequeño, con dos enormes ojos frontales. Phidi
mira antes de saltar: la extensión muestra el comando exacto antes de que lo copies.

## Personalidad

- **Cuidadosa.** Muestra qué se va a ejecutar, señala los flags de riesgo y nunca ejecuta nada por su cuenta.
- **Rápida.** Un clic desde una carpeta de tu unidad en la nube hasta un agente en tu terminal.
- **Curiosa y cercana.** Una araña pequeña, redonda y de ojos grandes, nunca amenazadora.
- **Local y honesta.** Solo habla con tu propio ordenador (127.0.0.1) y lo dice con claridad.

## Principios para la interfaz

1. **El hilo de seguridad primero.** Antes de copiar nada, muestra el comando. Los flags de riesgo
   (`--dangerously-skip-permissions`) van en Amber (ámbar) y llevan una frase que explica qué permiten.
2. **Un salto por vista.** Cada vista tiene una única acción principal: el botón Teal (turquesa). Todo lo demás es
   secundario.
3. **Una interfaz tranquila; Phidi para los momentos clave.** Las vistas de trabajo son sobrias: Ink (tinta), neutros y
   un solo acento Teal. Phidi aparece en estados vacíos, de espera y de éxito, de una en una, nunca como adorno.
4. **Los dos temas, siempre.** Cada vista funciona en claro y en oscuro a partir de los mismos tokens. Nada fija un
   color a mano.
5. **Medido, no a ojo.** El texto alcanza WCAG AA o superior en ambos temas, los anillos de foco llegan a 3:1 y los
   colores se mantienen diferenciados para usuarios con daltonismo. La suite de pruebas lo exige.

## Las piezas

| Pieza | Dónde | Reglas |
|---|---|---|
| Logo | [logo.es.md](logo.es.md) | Símbolo en su recuadro Teal; composición con el guion Teal; símbolo pequeño por debajo de 24 px |
| Phidi | [mascot.es.md](mascot.es.md) | Seis poses, una por estado; nunca habla; una por pantalla |
| Color | [color.es.md](color.es.md) | Teal, Ink e Iris; Amber y Rose (rosa) solo para avisos y errores |
| Tipografía | [typography.es.md](typography.es.md) | Lexend para palabras, Martian Mono para todo lo que puedas pegar en una terminal |
| Componentes | [components.es.md](components.es.md) | Botones, selector de agente, modos, interruptores, chips, estado, toast, bloque de comando |
| Voz | [voice.es.md](voice.es.md) | Corta, llana y concreta; inglés, español y portugués europeo |

## Nombres

- **harness-jump**: siempre en minúsculas, siempre con guion, también al principio de una frase. En código:
  `harness-jump`.
- **Phidi**: con mayúscula inicial. Una araña, no una persona: «Phidi salta», «su hilo de seguridad».
- **La extensión**: «Phidi · harness-jump» en la Chrome Web Store y en la barra de herramientas.
- **El panel 7777**: rutas-jump, servido en `127.0.0.1:7777`.
- **Los agentes**: por su nombre de producto en prosa (Claude Code, Codex, Antigravity) y por sus comandos en código
  (`claude`, `codex`, `agy`).
