# security-audit (módulo opcional)

*[English](README.md) · [Español](README.es.md) · Português*

A skill [security-audit](https://github.com/cloudflare/security-audit-skill) da Cloudflare (MIT) transforma o Claude
Code ou o Codex num auditor de segurança de um repositório. Lê o código, procura falhas que cruzem uma fronteira de
confiança real e, para cada uma, indica o caminho do ataque, o impacto, a correção e o veredicto de uma segunda revisão
independente. Este módulo instala-a fixada num commit e passada pelo guardião de skills
([`modules/skillspector`](../skillspector/README.pt-PT.md)).

## Instalar

Precisa de git, Node 18 ou superior (para os seus scripts) e SkillSpector (`bash modules/skillspector/install.sh`).

```bash
bash modules/security-audit/install.sh
```

Lanças tu, no teu terminal: o guardião não deixa um agente instalar nem remover skills.

- Traz o commit de `COMMIT` para uma quarentena e copia `skills/security-audit` com as ligações resolvidas (o `cp -rL`
  do seu README). Analisa-a com o SkillSpector e deixa-a em `~/.claude/skills/security-audit`.
- O Codex recebe a sua própria cópia na sua pasta de skills (`agentes sincronizar`), não uma ligação simbólica como as
  outras: a skill avisa quando se chega a ela por uma ligação. Essa cópia é renovada quando muda a do Claude, ou se
  alguém lhe mexer. O agy não a recebe: não está entre os agentes que a Cloudflare testou (OpenCode, Claude Code, Codex
  e Pi).
- Não executa nada nem acrescenta regras a nenhum `AGENTS.md`.

### O SkillSpector não a aprova

O commit fixado (`b76cf16`, de 9 de dez. de 2026) dá «no instalar», com risco 100/100 e 81 achados. Foram revistos a
12 de dez. de 2026: são o que seria de esperar de uma skill de segurança, não um ataque.

- Os seus textos de referência descrevem ataques (roubo de credenciais, instruções ocultas, envenenamento de ferramentas
  MCP) para que o auditor os procure.
- Os seus testes carregam os scripts com `exec(compile(…))` e trazem dados de teste com `/etc/passwd`, `.npmrc` e
  caracteres que invertem o texto (U+202E).
- `deps/scan-deps.cjs` lê os `.npmrc` do repositório auditado para não enviar à OSV os pacotes privados. Consulta
  api.osv.dev, api.nuget.org e api.github.com só com a tua permissão: sem `--yes`, diz o que enviaria e sai.

Por isso, o instalador trava-a e mostra-te o relatório. Se depois de o leres a quiseres, no teu terminal (não um
agente):

```bash
bash modules/security-audit/install.sh --forzar
```

O guardião pede-te que escrevas o nome da skill. Essa versão fica aceite: repetir o instalador já não pergunta. Uma
versão nova, sim.

## Atualizar e remover

- `install.sh --actualizar` procura o último commit do seu ramo principal, analisa-o e, se for instalado, regista-o em
  `COMMIT` (faz commit da alteração). Se não passar, dá-te a repetição com esse commit exato
  (`--commit <sha> --forzar`), o do relatório que leste.
- `install.sh --desinstalar` (ou `agentes skill quitar security-audit`) remove-a do Claude e do Codex. Também no teu
  terminal.

## Usá-la

Nunca corre sozinha: pedes-lha ao agente, no repositório que quiseres rever.

| O que pedes | O que faz |
|---|---|
| `security audit this codebase` | A auditoria completa: revê cada unidade, verifica cada achado com um segundo agente e cruza as unidades |
| `security review of this branch against main` | Revê uma alteração (um ramo, um PR): um agente, alguns minutos |
| `write a threat model file for this repository` | Um rascunho de `THREAT-MODEL.md` |
| Uma pergunta de segurança concreta | O modo guia: lê o que interessa da skill, sem ficheiros de auditoria |

**O que custa** (segundo o seu README, com esforço `medium`):

- um repositório pequeno, 20-40 minutos;
- um médio, 1-2,5 horas e 17-51 $;
- a revisão de uma alteração, minutos.

Antes de lançar agentes, diz-te quantos, quanto vai demorar e quanto vai custar, e pergunta-te. Também pergunta antes
de enviar nomes de pacotes à OSV ou de descarregar o código de uma dependência.

Serve sobretudo antes de publicar algo que recebe dados de fora: uma aplicação, o site de um cliente, um agente que lê
mensagens.

- **Os relatórios** ficam em local, em `~/security-audit-skill/<repo>/run-<N>`. Não os carregues para um repositório
  público nem para o Drive de um cliente: descrevem como atacar o código.
- **São pistas, não provas.** A auditoria por omissão não executa código. Confirma cada achado antes de agir.
- **Duas passagens encontram coisas diferentes.** Para código importante, pede duas e manda juntá-las.

## Limites

- No Codex, para lançar os revisores, a auditoria completa precisa do driver com `--sandbox danger-full-access`
  (explicado no seu `DELEGATION.md`). Senão, para na autoverificação e diz porquê. Isso decides tu em cada sessão: o
  módulo não o altera.
- A cópia do Claude só muda com `install.sh`, e a do Codex, com o `agentes sincronizar` seguinte: não a reinstales a
  meio de uma auditoria.
- A análise do SkillSpector é estática. Não é uma garantia.

## Testes

```bash
bash modules/security-audit/tests/ejecutar.sh
```

`instalar.sh` usa um agentes, um git e um node falsos. `real.sh` usa o guardião e o SkillSpector reais num HOME
temporário, e descarrega do GitHub o commit fixado. É omitido se não houver SkillSpector. Se for lançado por um agente,
só verifica que o guardião recusa: o que instala corre na CI ou no teu terminal.
