# graphify-global

*[English](README.md) · Español · [Português](README.pt-PT.md)*

[graphify](https://github.com/Graphify-Labs/graphify) en **todos** mis proyectos a la vez: repos de
`~/dev` y carpetas de Google Drive. Funciona **sin LLM** y **sin escribir nada dentro de Drive**.

```
~/dev/<repo>/…                          → grafo en <repo>/graphify-out (ignorado por git)
/mnt/shared/GoogleDrive/…/<carpeta>/…   → grafo en ~/.local/share/graphify-global/<slug>
todos juntos                            → ~/.graphify/global-graph.json
```

Los agentes lo usan sin que se lo pidas: al empezar la sesión, un hook dice si la carpeta tiene grafo,
cuántos nodos tiene y cómo consultarlo. En Claude es el hook SessionStart (`grafo hook`); agy y Codex lo
reciben dentro del hook de harness-jump. Desde el 2026-10-17 **no hay avisos antes de cada herramienta**:
el «MANDATORY: run graphify query» antes de cada Read, Grep o búsqueda le hacía dar pasos de más al modelo,
y en la Drive el grafo no cubre PDF ni Google Docs. Las reglas de uso están en las reglas comunes del
Cerebro (`Cerebro/AGENTS.md`, núcleo de harness-jump).

## Por qué no basta con graphify tal cual

- **`graphify claude install` va proyecto a proyecto.** Escribe el `CLAUDE.md` y el
  `.claude/settings.json` de cada uno, y deja `graphify-out/` dentro de la carpeta. En una unidad
  compartida de Drive, eso lo sincronizan y lo ven todos sus miembros.
- **La skill `/graphify` se activa sola** con cualquier pregunta sobre el proyecto. Escribe
  `graphify-out/` en la carpeta actual y extrae los documentos con subagentes LLM, que tiran de tu plan.
- **`graphify cluster-only` y `graphify label` llaman a `claude -p` por su cuenta** si lo encuentran
  en el PATH (`llm.generate_community_labels`).
- **`graphify update .` desde una subcarpeta** reescribe el grafo con esa subcarpeta sola.

## Cómo funciona

1. **graphify** vive en su venv, `~/.venvs/graphify`, con la versión fijada en `VERSION` e
   instalado solo con wheels. Lleva el extra `sql`, que es análisis local.
2. **El shim** `bin/graphify-shim` se instala como `~/.local/bin/graphify` y va delante en el PATH.
   En cada llamada:
   - Elige el proyecto por la ruta del comando, la carpeta actual o la carpeta de la sesión del agente. Para
     Claude Code, la carpeta de la sesión es `CLAUDE_PROJECT_DIR`; para Codex y agy, la de su proceso, mirada en
     `/proc`, como en gws-cuentas. Gana el prefijo registrado más largo.
   - Exporta su `GRAPHIFY_OUT` absoluto, así `graphify query` funciona desde cualquier subcarpeta.
   - Hace que `update` trabaje siempre sobre la raíz del proyecto.
   - Quita a graphify el acceso a cualquier LLM: saca `claude` del PATH y borra las claves.
     Además rechaza `label`, `add`, `provider`, `extract` sin `--code-only`, `cluster-only` sin
     `--no-label`, `prs --triage` y los `install`/`uninstall` de graphify.
   - Solo deja construir (`update`, `extract`, `watch`) dentro de proyectos registrados. Fuera,
     un `extract` desde `~` indexaría el home entero.
   - No deja escribir bajo Google Drive fuera de un proyecto registrado.
   - `hook-guard` (lo que usaban los hooks PreToolUse) sigue existiendo, pero ya no se instala.
3. **`grafo`** (`bin/grafo`) lleva el registro de proyectos y construye y actualiza los grafos con
   `graphify update`: el código con tree-sitter y la estructura de los `.md`, **sin LLM**. En los
   repos, además:
   - instala los hooks de git de graphify (reconstruyen en cada commit);
   - quita su merge driver;
   - ignora `graphify-out/` en `.git/info/exclude`.

   Después junta cada grafo en el global y alimenta el hook SessionStart. Si un grafo tiene más de
   24 h, lo actualiza en segundo plano al abrir sesión.
4. **Claude Code** recibe el hook SessionStart en `~/.claude/settings.json`. El bloque de reglas que antes
   iba en `~/.claude/CLAUDE.md` se quita: esas reglas están en las del Cerebro.

## Qué entra en el grafo

- **Entra:**
  - el código (unos 40 lenguajes);
  - los JSON de configuración;
  - la estructura de los `.md`/`.mdx`: páginas, títulos, enlaces, wikilinks y menciones a código.
- **No entra**, porque haría falta un LLM:
  - PDF;
  - Google Docs, Sheets y Slides;
  - `.docx`, `.txt` y `.html`;
  - imágenes y audio.
- En las carpetas `drive` se excluyen además los medios, los binarios y los JSON de ruido (lista
  en `lib/grafos.sh`).

## Instalación

```bash
./install.sh                    # la primera vez crea ~/.config/graphify-global/proyectos.conf
grafo añadir ~/dev/mi-repo      # o edita proyectos.conf (ver config/proyectos.example.conf)
./install.sh                    # venv, shim, grafo, hook SessionStart y ~/.bashrc
grafo construir todos
```

`install.sh` se puede repetir sin miedo. Deja copias `.bak-graphify-global` de `settings.json` y
`CLAUDE.md`, y `.bashrc.graphify-global.bak`, con lo que había antes de la primera instalación.

## Uso

```bash
grafo lista                     # proyectos, nodos y antigüedad de cada grafo
grafo actualizar                # el proyecto de la carpeta actual (o: <slug…> | todos)
grafo construir <slug>          # rehace el grafo; en los repos, también los hooks de git
grafo añadir <ruta> [slug]      # registra una carpeta: repo si es la raíz de un repo git; si no, drive
grafo quitar <slug>             # lo da de baja (proyecto archivado o carpeta borrada)
grafo cual [ruta]               # qué proyecto aplica y dónde está su grafo
grafo doctor                    # revisa la instalación

graphify query "<pregunta>"     # sin LLM, desde cualquier subcarpeta del proyecto
graphify explain "<concepto>"
graphify path "<A>" "<B>"
graphify query "<pregunta>" --graph ~/.graphify/global-graph.json   # entre proyectos
```

`grafo quitar` saca el proyecto del registro (sus líneas `proyecto`, `avisos` y `excluir`) y del
grafo global, y en los repos quita los hooks de git que puso `grafo construir`. No borra nada: su
grafo y la configuración de antes quedan en `~/.cache/graphify-global/quitados/<slug>-<fecha>/`.
Funciona aunque la carpeta ya no exista.

## Configuración

`~/.config/graphify-global/proyectos.conf` tiene una directiva por línea:

```
proyecto|<slug>|<ruta>|<repo|drive>
avisos|<slug>|<completo|busqueda|ninguno>   # por defecto: repo=completo, drive=busqueda
excluir|<slug>|<patrón>                     # sintaxis .gitignore
refresco|<horas>                            # actualización al abrir sesión (defecto 24; 0 = nunca)
```

`avisos` decide cuándo avisa el hook:
- `completo`: antes de buscar y antes de leer código o `.md`. Es lo que hace graphify.
- `busqueda`: solo antes de un grep. Es lo razonable en carpetas de documentos, donde leer `.md`
  es el trabajo normal.

## Tests

```bash
bash tests/resolver.sh && bash tests/shim.sh && bash tests/hook.sh   # con un graphify falso
bash tests/integracion.sh    # de principio a fin con el graphify real, en un sandbox
```

## Desinstalar

`./install.sh --desinstalar` quita el shim, `grafo`, los hooks, el bloque de `CLAUDE.md` y la línea
de `.bashrc`. Estas cosas se quitan a mano:
- los grafos: `~/.local/share/graphify-global`, `~/.graphify` y `<repo>/graphify-out`;
- los hooks de git de cada repo: `~/.venvs/graphify/bin/graphify hook uninstall` dentro de cada uno;
- el venv.
