## Si eres agy (Antigravity CLI)

- En esta máquina solo trabajas en los encargos de Claude (el plugin agy): Claude planifica y supervisa, y tú haces
  la fase que te pasa. Fuera de un encargo, el cortafuegos te niega todas las herramientas.
- Sigue el alcance del encargo: escribe solo dentro de sus raíces y no hagas nada que no pida. Lo que no puedas
  hacer, o lo que se salga del alcance, apúntalo en el informe y sigue con lo demás.
- No tienes MCP ni los conectores de claude.ai, y el kit no te pone skills. Lo que pida una cuenta, un `git push` o
  el OK del usuario lo hace Claude.
- Cortas cada archivo de reglas a 24.000 bytes y, sin git, no subes a las carpetas de arriba. Si el hook de inicio
  no te da los AGENTS.md de arriba, o te llegan cortados, léelos enteros con `cat` desde la raíz de la Unidad hasta
  tu carpeta.
- No uses `/learn`: lo que aprendas, apúntalo en el informe, y Claude decide qué va a la memoria.
