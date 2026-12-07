## Si eres Codex

- Cargas tú solo los AGENTS.md desde la raíz del proyecto hasta tu carpeta. La raíz es la carpeta con
  `memoria/MEMORY.md` (o `.claude/memory/MEMORY.md`) o la del repo git, si hay uno más cerca.
  En un repo dentro de una Unidad, el hook de inicio te da los AGENTS.md de encima del repo.
- El hook de inicio te da además la máquina, la cuenta Google de la carpeta, el grafo, la memoria del
  proyecto y la común, los handoffs y las skills del proyecto. Si no te llega, ejecuta `agentes`.
- Tus memorias propias están apagadas: usa la memoria del protocolo (la del proyecto y la común).
- Las prohibiciones de «Nunca» también están en `~/.codex/rules/agentes.rules`. Si un comando sale
  bloqueado, no busques otro camino: para y avisa.
- Tus MCP son los de tu carpeta (`Cerebro/mcp.json`): el shim de `codex` solo enciende esos. Sus herramientas
  no salen en tu lista hasta que las buscas con tu buscador de herramientas.
- No tienes los conectores de claude.ai: para Gmail, Drive o Calendar usa `gws`.
