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
