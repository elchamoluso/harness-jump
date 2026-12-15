# skillspector

*[English](README.md) · Español · [Português](README.pt-PT.md)*

El escáner del **guardián de las skills** de harness-jump: [SkillSpector](https://github.com/NVIDIA/SkillSpector), de
NVIDIA (Apache-2.0). Con él, ninguna skill llega a Claude, Codex ni agy sin que alguien la haya mirado antes.

> Módulo opcional de [harness-jump](../../README.es.md). El guardián está en el núcleo (`lib/agentes/guardian.py`); este
> módulo solo instala el escáner. Sin él no hay guardián: las skills se reparten como antes y `agentes doctor` lo avisa.

## Instalar

Necesita [uv](https://docs.astral.sh/uv/getting-started/installation/).

```bash
bash modules/skillspector/install.sh                # la versión de VERSION, o la pone al día
bash modules/skillspector/install.sh --desinstalar  # el registro y los informes se quedan
agentes skill revisar                               # escanea las skills que ya tienes
```

`install.sh` instala `skillspector==<VERSION>` con `uv tool install`, en su propio entorno y con Python 3.13 (si no
está, uv lo baja). Solo acepta lo que había publicado en PyPI el día en que se fijó la versión (`--exclude-newer`): si
mañana sale una versión maliciosa de alguna de sus ~76 dependencias, aquí no entra. Ocupa unos 230 MB.

## Dónde está cada cosa

| Qué | Dónde |
|---|---|
| El escáner | `~/.local/share/agentes/bin/skillspector`, fuera del `PATH`. El guardián lo llama por esa ruta, y ninguna variable puede cambiárselo por otro |
| Su entorno | `~/.local/share/agentes/uv-tools/` |
| El registro (escaneos, instaladas, aceptadas) | `~/.local/share/agentes/guardian/registro.json` (solo lo lee el usuario: 0600). Con su cerrojo, `registro.lock`, varias órdenes lo escriben a la vez sin pisarse: cada una pone solo lo suyo |
| Los informes de SkillSpector | `~/.local/share/agentes/guardian/informes/` |
| La cuarentena | `~/.cache/agentes/cuarentena/`: lo que se baja se escanea aquí, y se borra al terminar |

Nada de esto va a la Drive.

## Las órdenes

```bash
agentes skill escanear <origen>   # lo escanea y dice lo que ha visto; no instala nada
agentes skill instalar <origen>   # lo escanea y, si pasa, lo instala para Claude, Codex y agy (tú, no un agente)
agentes skill revisar [nombre…] [--informe F.md]   # escanea las que ya hay
agentes skill aceptar <nombre>    # te quedas una instalada que no pasó (tú, en tu terminal)
agentes skill quitar <nombre>     # quita una que instaló el guardián, de Claude, Codex y agy (tú, no un agente)
agentes skill reglas              # las permissions.deny de Claude, para ponerlas a mano
```

El origen es una carpeta con `SKILL.md` o un repositorio git por `https://`. En las URL de GitHub, `/tree/<rama>/<ruta>`
se lee solo. Si el origen trae varias skills, elige una con `--skill <nombre>`. Para fijar la versión, usa `--ref`.

| Veredicto | `instalar` | Salida |
|---|---|---|
| segura | la copia en `~/.claude/skills/<nombre>`, con los enlaces resueltos, apunta de dónde vino y la reparte a Codex y agy | 0 |
| con precaución | igual, y enseña lo que ha visto | 1 |
| no instalar | no la instala: enseña el informe y decides tú | 3 |
| escaneo incompleto | igual que «no instalar» | 3 |
| no pasa, pero tú la fuerzas (`--forzar`) o ya aceptaste esa misma versión | la instala y apunta que fue decisión tuya | 0 |

Un error (no existe el origen, un enlace sale del repositorio, un nombre raro) sale con 2.

- **Incompleto** quiere decir que el escaneo falló, que dejó algún archivo sin mirar o que se cayó uno de sus análisis.
  Si solo hay partes que no pudo resolver del todo, SkillSpector ya pasa «segura» a «con precaución», y así se queda.
- **`--forzar`** instala una skill que no pasa. Solo vale para ti: el guardián lo rechaza si lo pide un agente (Claude
  Code, Codex o agy, en la cadena de procesos) o si no hay una terminal delante, y te pide que escribas el nombre de la
  skill. Lo mismo vale para `aceptar`. Esa versión (la huella de su contenido) queda aceptada: un instalador que la
  vuelve a pedir ya no pregunta. Una versión nueva vuelve a pasar por ti.
- **Lo que se escanea es lo que se instala:** la skill sola, copiada con los enlaces resueltos, también desde git.
  La copia mira cada cosa que sigue, también lo que cuelga de una carpeta enlazada: nada puede salir de su
  repositorio (o de la carpeta, si no está en uno), y un enlace roto, un ciclo o un archivo que no sea normal (una
  FIFO, un dispositivo) la paran. Lo mismo vale para la copia que recibe Codex, que no sale de la skill de Claude.
- **`--llm`** añade el análisis con LLM, por el CLI de Claude (`claude_cli`). Gasta de tu plan de Claude y tarda más.
  Nunca usa el proveedor de NVIDIA que trae por defecto. Sin `--llm`, no llama a ningún LLM.

## Con `agentes sincronizar`

Antes de repartir las skills a Codex y agy, `sincronizar` escanea las nuevas o cambiadas (por la huella de su
contenido), como mucho 8 cada vez: unos 8 s por skill.

- Las que no pasan no llegan a Codex ni a agy. Si ya estaban, se quitan.
- Las nuevas que aún no se han escaneado esperan.
- Las que ya se repartían siguen hasta que se escaneen.

`agentes mantener` (el temporizador) no escanea: solo aplica lo que ya dice el registro.

## Lo que los agentes no pueden hacer

Ningún agente instala skills, plugins ni MCP por los caminos que no pasan por el guardián. Las mismas reglas llegan a
los tres, desde `lib/agentes/reglas.py` (`REGLAS_INSTALACION`), y valen aunque el Cerebro cambie las de fábrica con su
`rules.json`.

| Agente | Cómo |
|---|---|
| agy | su cortafuegos (`PreToolUse`) niega las órdenes que instalan (`npx skills`, `claude plugin install`, `claude mcp add`, `codex mcp add`, `agy plugin install`, `agy mcp add`…) y cualquier escritura donde viven las skills, los plugins y los MCP de los tres, o lo del guardián |
| Codex | las mismas órdenes, como reglas de `execpolicy` (`~/.codex/rules/agentes.rules`) |
| Claude Code | `permissions.deny` en `~/.claude/settings.json`: las órdenes (`Bash(…)`) y las escrituras con sus herramientas de archivos (`Edit(…)`, que vale también para `Write`) |

Las escrituras protegidas incluyen `~/.claude/settings.json`, donde están estas reglas y los hooks de Claude: ni Claude
ni agy las quitan por su cuenta. Si quieres que Claude cambie algo de ese archivo, hazlo tú (a mano o con `/config`).
Las reglas de `Edit` solo frenan sus herramientas de archivos: una orden de shell que escriba ahí no la para
`permissions.deny`, y por eso las reglas de las órdenes que instalan son aparte.

Una skill nueva entra con `agentes skill instalar`, que solo lanzas tú: si lo intenta un agente (Claude Code, Codex o
agy, por sus variables o por la cadena de procesos), el guardián se niega y le dice qué orden pasarte. La escanea y solo
la instala si pasa; si no pasa, solo la fuerzas tú, en tu terminal (`--forzar` o `aceptar`). `quitar` también es solo
tuyo. Un agente sí puede escanear (`agentes skill escanear`) para proponerte una. Un plugin o un MCP se te propone a ti,
y lo instalas tú.

Un `!` dentro de Claude Code también cuenta como el agente (Claude está en la cadena de procesos): esas órdenes, en tu
terminal.

## Límites

Es una barrera contra los despistes y lo más obvio, no un sandbox.

- Lo que una skill haga cuando se ejecuta no lo ve: SkillSpector lee su código y su texto.
- Consulta `api.osv.dev` con los nombres y las versiones de las dependencias que declara la skill, nunca con su código.
- En Claude Code, las reglas `Edit(…)` no valen para la shell. Un `cp` hacia `~/.claude/skills` por `Bash` no lo para
  ninguna regla; `sincronizar` lo verá por su huella antes de repartirlo.
- Un instalador propio de una skill (`./instalar`, `make install`) no se mira por dentro. Lo que deje en las carpetas de
  skills, `sincronizar` lo escanea antes de repartirlo.

## Cambiar de versión

Cambia, a la vez:

1. `VERSION`;
2. `HASTA` en `install.sh`, que es la fecha de lo publicado que se acepta;
3. `VERSION_SKILLSPECTOR` en `lib/agentes/guardian.py`.

`tests/test_guardian.py` comprueba que `VERSION` y `guardian.py` digan lo mismo. Con otra versión, los escaneos de
antes dejan de valer y se repiten.

## Tests

```bash
bash modules/skillspector/tests/ejecutar.sh
```

- `instalar.sh` prueba `install.sh` con un uv falso.
- `real.sh` prueba el guardián entero con el SkillSpector de verdad, en un HOME temporal: escanea e instala las dos
  skills de `tests/fixtures`. La «maliciosa» no se ejecuta nunca, y su dominio (`.invalid`) no existe. Si no hay
  escáner, se omite. Si lo lanza un agente, comprueba que el guardián no le deja instalar y se salta el resto, que
  corre en la CI o en tu terminal.
