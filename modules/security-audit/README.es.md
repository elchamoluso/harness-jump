# security-audit (módulo opcional)

*[English](README.md) · Español · [Português](README.pt-PT.md)*

La skill [security-audit](https://github.com/cloudflare/security-audit-skill) de Cloudflare (MIT) convierte a Claude
Code o a Codex en un auditor de seguridad de un repositorio. Lee el código, busca defectos que crucen una frontera de
confianza real y, para cada uno, da el camino del ataque, el impacto, el arreglo y el veredicto de una segunda revisión
independiente. Este módulo la instala fijada en un commit y pasada por el guardián de skills
([`modules/skillspector`](../skillspector/README.es.md)).

## Instalar

Necesita git, Node 18 o más (para sus scripts) y SkillSpector (`bash modules/skillspector/install.sh`).

```bash
bash modules/security-audit/install.sh
```

Lo lanzas tú, en tu terminal: el guardián no deja que un agente instale ni quite skills.

- Trae el commit de `COMMIT` a una cuarentena y copia `skills/security-audit` con los enlaces resueltos (el `cp -rL`
  de su README). La escanea con SkillSpector y la deja en `~/.claude/skills/security-audit`.
- Codex recibe su propia copia en su carpeta de skills (`agentes sincronizar`), no un enlace como las demás: la skill
  avisa cuando se llega a ella por un enlace. Esa copia se renueva cuando cambia la de Claude, o si alguien la toca. agy
  no la recibe: no está entre los agentes que Cloudflare probó (OpenCode, Claude Code, Codex y Pi).
- No lanza nada ni añade reglas a ningún `AGENTS.md`.

### SkillSpector no la aprueba

El commit fijado (`b76cf16`, del 9-dic-2026) sale «no instalar», con riesgo 100/100 y 81 hallazgos. Se revisaron el
12-dic-2026: son lo que cabe esperar de una skill de seguridad, no un ataque.

- Sus textos de referencia describen ataques (robo de credenciales, instrucciones ocultas, envenenamiento de
  herramientas MCP) para que el auditor los busque.
- Sus tests cargan los scripts con `exec(compile(…))` y llevan datos de prueba con `/etc/passwd`, `.npmrc` y
  caracteres que invierten el texto (U+202E).
- `deps/scan-deps.cjs` lee los `.npmrc` del repo auditado para no mandar a OSV los paquetes privados. Consulta
  api.osv.dev, api.nuget.org y api.github.com solo con tu permiso: sin `--yes`, dice lo que mandaría y sale.

Así que el instalador la para y te enseña el informe. Si después de leerlo la quieres, en tu terminal (no un agente):

```bash
bash modules/security-audit/install.sh --forzar
```

El guardián te pide que escribas el nombre de la skill. Esa versión queda aceptada: repetir el instalador ya no
pregunta. Una versión nueva, sí.

## Actualizar y quitar

- `install.sh --actualizar` busca el último commit de su rama principal, lo escanea y, si se instala, lo apunta en
  `COMMIT` (haz commit del cambio). Si no pasa, te da el reintento con ese commit exacto (`--commit <sha> --forzar`),
  el del informe que leíste.
- `install.sh --desinstalar` (o `agentes skill quitar security-audit`) la quita de Claude y de Codex. También en tu
  terminal.

## Usarla

Nunca corre sola: se la pides al agente, en el repositorio que quieras revisar.

| Qué pides | Qué hace |
|---|---|
| `security audit this codebase` | La auditoría completa: revisa cada unidad, comprueba cada hallazgo con un segundo agente y cruza las unidades |
| `security review of this branch against main` | Revisa un cambio (una rama, un PR): un agente, unos minutos |
| `write a threat model file for this repository` | Un borrador de `THREAT-MODEL.md` |
| Una pregunta de seguridad concreta | El modo guía: lee lo que toca de la skill, sin archivos de auditoría |

**Lo que cuesta** (según su README, con esfuerzo `medium`):

- un repositorio pequeño, 20-40 minutos;
- uno mediano, 1-2,5 horas y 17-51 $;
- la revisión de un cambio, minutos.

Antes de lanzar agentes, te dice cuántos, cuánto tardará y cuánto costará, y te pregunta. También pregunta antes de
mandar nombres de paquetes a OSV o de bajar el código de una dependencia.

Sirve sobre todo antes de publicar algo que recibe datos de fuera: una app, la web de un cliente, un agente que lee
mensajes.

- **Los informes** se quedan en local, en `~/security-audit-skill/<repo>/run-<N>`. No los subas a un repo público ni
  a la Drive de un cliente: describen cómo atacar el código.
- **Son pistas, no pruebas.** La auditoría por defecto no ejecuta código. Confirma cada hallazgo antes de actuar.
- **Dos pasadas encuentran cosas distintas.** Para código importante, pide dos y que las junte.

## Límites

- En Codex, para lanzar los revisores, la auditoría completa necesita el driver con `--sandbox danger-full-access`
  (lo explica su `DELEGATION.md`). Si no, se para en la autoprueba y dice por qué. Eso lo decides tú en cada sesión: el
  módulo no lo cambia.
- La copia de Claude solo cambia con `install.sh`, y la de Codex, con el `agentes sincronizar` siguiente: no la
  reinstales a mitad de una auditoría.
- El escaneo de SkillSpector es estático. No es una garantía.

## Tests

```bash
bash modules/security-audit/tests/ejecutar.sh
```

`instalar.sh` usa un agentes, un git y un node falsos. `real.sh` usa el guardián y el SkillSpector de verdad en un HOME
temporal, y baja de GitHub el commit fijado. Se omite si no hay SkillSpector. Si lo lanza un agente, solo comprueba que
el guardián se niega: lo que instala corre en la CI o en tu terminal.
