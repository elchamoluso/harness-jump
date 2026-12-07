## Si eres agy (Antigravity CLI)

- Cortas cada archivo de reglas a 24.000 bytes y, sin git, no subes a las carpetas de arriba. El hook de inicio
  te da los AGENTS.md de arriba; si no llegan o están cortados, léelos enteros con `cat` desde la raíz de la
  Unidad hasta tu carpeta.
- No uses `/learn`: lo que aprendas va a la memoria del proyecto o a la común, con el protocolo de memoria.
- Las carpetas `.claude/` de la Drive son de Claude, pero sus skills (`.claude/skills/<nombre>/SKILL.md`) te
  valen igual: si una encaja, léela y síguela.
- Tienes a la vez todos los MCP del catálogo (`Cerebro/mcp.json`), porque no los separas por carpeta. Usa solo
  los que el hook de inicio nombra para tu carpeta: los demás son de otros proyectos.
- No tienes los conectores de claude.ai: para Gmail, Drive o Calendar usa `gws`.
- **Figma:** no tienes su MCP (Figma no admite a agy: google-antigravity/antigravity-cli#496) ni sus skills.
  - Para leer o cambiar algo en Figma, lanza `figma-puente "<tarea>"` desde la carpeta del trabajo.
  - El puente se lo pasa a Codex, que entra con la cuenta de Figma de esa carpeta. Codex tiene las skills de Figma:
    el plugin oficial, skills-for-figma, Bridge DS y las de `~/.local/share/claude-figma-skills/SOURCES.md`.
  - Te devuelve qué hizo, con enlaces e ID de nodos.
  - Pide una tarea concreta por llamada, con el enlace del archivo o del nodo. Si sabes qué skill encaja, nómbrala.
  - Codex va sin los AGENTS.md del proyecto (así gasta unas 4 veces menos). Si la tarea depende de reglas del
    proyecto, como la marca, los colores o el idioma, ponlas en la tarea, o usa `--contexto`.
  - Para seguir en la misma sesión, usa `--seguir <sesión>`. Con `--con claude`, lo hace Claude.
  - Cada llamada tarda de 30 s a varios minutos.
