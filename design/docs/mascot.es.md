# Phidi

*[English](mascot.md) · Español · [Português](mascot.pt-PT.md)*

Phidi es una araña saltadora (*Phidippus*): pequeña, redonda y de ojos grandes. Antes de saltar ancla un hilo de
seguridad, que es justo lo que hace harness-jump por tus agentes.

<p>
  <img src="../assets/mascot/phidi-idle.svg" alt="Phidi en reposo" width="120">
  <img src="../assets/mascot/phidi-hanging.svg" alt="Phidi colgada de su hilo de seguridad" width="120">
  <img src="../assets/mascot/phidi-jump.svg" alt="Phidi saltando" width="120">
  <img src="../assets/mascot/phidi-search.svg" alt="Phidi con una lupa" width="120">
  <img src="../assets/mascot/phidi-unsure.svg" alt="Phidi dudando" width="120">
  <img src="../assets/mascot/phidi-asleep.svg" alt="Phidi dormida" width="120">
</p>

## Poses

| Pose | Archivo | Cuándo |
|---|---|---|
| reposo | `phidi-idle.svg` | Por defecto; páginas «acerca de», el README |
| colgada | `phidi-hanging.svg` | Carga, bienvenida, primeros pasos; la vista previa social de GitHub |
| salto | `phidi-jump.svg` | Una copia salió bien; éxito. El hilo de seguridad vuelve al punto desde donde saltó |
| búsqueda | `phidi-search.svg` | Resolviendo a qué carpeta local corresponde una carpeta en la nube |
| duda | `phidi-unsure.svg` | Coinciden dos o más carpetas: la persona elige |
| dormida | `phidi-asleep.svg` | El servidor local (127.0.0.1:7777) no responde |

Cada pose es un SVG de 256 × 256 con fondo transparente, más un PNG de 512 px.

## Anatomía

Vista de frente: la cabeza cuadrada y redondeada; dos cejas blancas; los dos grandes ojos frontales con sus brillos y
dos ojos laterales pequeños; los quelíceros iridiscentes (de Glint a Iris); dos pedipalpos blancos; el abdomen detrás de
la cabeza, con el triángulo blanco de *Phidippus*; ocho patas, con el par delantero bandeado en blanco. El hilo de
seguridad es siempre Teal (turquesa).

El cuerpo es Basalt `#23272D` (basalto) con borde Slate `#626B6C` (pizarra), y el abdomen Shale `#2A3035` (esquisto):
una araña negra sobre fondos claros que sigue siendo sólida sobre los oscuros, donde Ink puro se quedaría en un
contorno. El abdomen no lleva par de puntos: junto al triángulo se leerían como una segunda cara.

## Reglas

- **Una Phidi por pantalla,** en estados vacíos, de espera y de éxito. No como adorno en vistas de trabajo.
- **Phidi no habla.** Sin bocadillos con palabras: la interfaz dice qué pasa; Phidi muestra cómo se siente. Un símbolo
  (un signo de interrogación, «z z») vale.
- **Nunca amenazadora:** sin pelo realista, colmillos ni ojos rojos, sin enjambres, sin caer sobre nadie.
- **Tamaño mínimo:** 48 px. Por debajo, usa el símbolo.
- **Siempre la misma Phidi:** las poses nuevas reutilizan las piezas de `build/marca.py` (cabeza, ojos, patas, abdomen)
  en lugar de hacer un dibujo nuevo.
- **Fondos claros u oscuros,** los mismos archivos: no hay que añadir nada detrás de Phidi.
- **Colgada:** colócala de modo que el hilo salga por el borde superior de lo que la contiene (la tarjeta, el panel, el
  lienzo). Un hilo que se corta en el aire parece una antena.
- **El toast no usa a Phidi:** a 32 px quedaría por debajo del tamaño mínimo, así que muestra el símbolo
  (`.hj-toast__symbol`).
