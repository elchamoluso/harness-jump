# skillspector

*[English](README.md) · [Español](README.es.md) · Português*

O analisador do **guardião das skills** do harness-jump: [SkillSpector](https://github.com/NVIDIA/SkillSpector), da
NVIDIA (Apache-2.0). Com ele, nenhuma skill chega ao Claude, ao Codex nem ao agy sem que alguém a tenha verificado
antes.

> Módulo opcional do [harness-jump](../../README.pt-PT.md). O guardião está no núcleo (`lib/agentes/guardian.py`); este
> módulo apenas instala o analisador. Sem ele não há guardião: as skills distribuem-se como antes e `agentes doctor`
> avisa.

## Instalar

Precisa do [uv](https://docs.astral.sh/uv/getting-started/installation/).

```bash
bash modules/skillspector/install.sh                # a versão de VERSION, ou atualiza-a
bash modules/skillspector/install.sh --desinstalar  # o registo e os relatórios ficam
agentes skill revisar                               # analisa as skills que já tens
```

`install.sh` instala `skillspector==<VERSION>` com `uv tool install`, no seu próprio ambiente e com Python 3.13 (se não
existir, o uv descarrega-o). Só aceita o que estava publicado no PyPI no dia em que a versão foi fixada
(`--exclude-newer`): se amanhã sair uma versão maliciosa de alguma das suas ~76 dependências, aqui não entra. Ocupa
cerca de 230 MB.

## Onde está cada coisa

| O quê | Onde |
|---|---|
| O analisador | `~/.local/share/agentes/bin/skillspector`, fora do `PATH`. O guardião chama-o por esse caminho, e nenhuma variável consegue trocá-lo por outro |
| O seu ambiente | `~/.local/share/agentes/uv-tools/` |
| O registo (análises, instaladas, aceites) | `~/.local/share/agentes/guardian/registro.json` (só o utilizador o lê: 0600). Com o seu ficheiro de bloqueio, `registro.lock`, vários comandos escrevem ao mesmo tempo sem se atropelarem: cada um regista apenas a sua parte |
| Os relatórios do SkillSpector | `~/.local/share/agentes/guardian/informes/` |
| A quarentena | `~/.cache/agentes/cuarentena/`: o que se descarrega é analisado aqui e apagado no fim |

Nada disto vai para o Drive.

## Os comandos

```bash
agentes skill escanear <origen>   # analisa-o e diz o que encontrou; não instala nada
agentes skill instalar <origen>   # analisa-o e, se passar, instala-o para Claude, Codex e agy (tu, não um agente)
agentes skill revisar [nombre…] [--informe F.md]   # analisa as que já existem
agentes skill aceptar <nombre>    # ficas com uma instalada que não passou (tu, no teu terminal)
agentes skill quitar <nombre>     # remove uma que o guardião instalou, do Claude, Codex e agy (tu, não um agente)
agentes skill reglas              # as permissions.deny do Claude, para colocar à mão
```

A origem é uma pasta com `SKILL.md` ou um repositório git por `https://`. Nos URL do GitHub, `/tree/<rama>/<ruta>` é
lido automaticamente. Se a origem trouxer várias skills, escolhe uma com `--skill <nombre>`. Para fixar a versão, usa
`--ref`.

| Veredicto | `instalar` | Código de saída |
|---|---|---|
| «segura» | copia-a para `~/.claude/skills/<nombre>`, com as ligações resolvidas, regista de onde veio e distribui-a ao Codex e ao agy | 0 |
| «con precaución» (com precaução) | igual, e mostra o que encontrou | 1 |
| «no instalar» (não instalar) | não a instala: mostra o relatório e decides tu | 3 |
| «escaneo incompleto» (análise incompleta) | igual a «no instalar» | 3 |
| não passa, mas forças (`--forzar`) ou já aceitaste essa mesma versão | instala-a e regista que foi decisão tua | 0 |

Um erro (a origem não existe, uma ligação sai do repositório, um nome estranho) sai com 2.

- **Incompleta** quer dizer que a análise falhou, que deixou algum ficheiro por verificar ou que um dos seus módulos de
  análise caiu. Se houver apenas partes que não conseguiu resolver por completo, o SkillSpector já passa «segura» a
  «con precaución», e assim fica.
- **`--forzar`** instala uma skill que não passa. Só serve para ti: o guardião recusa-o se for pedido por um agente
  (Claude Code, Codex ou agy, na cadeia de processos) ou se não houver um terminal à frente, e pede-te que escrevas o
  nome da skill. O mesmo vale para `aceptar`. Essa versão (a impressão digital do seu conteúdo) fica aceite: um
  instalador que a volte a pedir já não pergunta. Uma versão nova volta a passar por ti.
- **O que se analisa é o que se instala:** apenas a skill, copiada com as ligações resolvidas, também a partir do git. A
  cópia verifica tudo o que segue, incluindo o que pende de uma pasta ligada: nada pode sair do seu repositório (ou da
  pasta, se não estiver num), e uma ligação partida, um ciclo ou um ficheiro que não seja normal (uma FIFO, um
  dispositivo) travam-na. O mesmo vale para a cópia que o Codex recebe, que não sai da skill do Claude.
- **`--llm`** acrescenta a análise com LLM, pelo CLI do Claude (`claude_cli`). Consome o teu plano do Claude e demora
  mais. Nunca usa o fornecedor da NVIDIA que traz por omissão. Sem `--llm`, não chama nenhum LLM.

## Com `agentes sincronizar`

Antes de distribuir as skills ao Codex e ao agy, `sincronizar` analisa as novas ou alteradas (pela impressão digital do
seu conteúdo), no máximo 8 de cada vez: cerca de 8 s por skill.

- As que não passam não chegam ao Codex nem ao agy. Se já lá estavam, são removidas.
- As novas que ainda não foram analisadas ficam à espera.
- As que já eram distribuídas continuam até serem analisadas.

`agentes mantener` (o temporizador) não analisa: aplica apenas o que já consta do registo.

## O que os agentes não podem fazer

Nenhum agente instala skills, plugins nem servidores MCP por caminhos que não passem pelo guardião. As mesmas regras
chegam aos três a partir de `lib/agentes/reglas.py` (`REGLAS_INSTALACION`), e valem mesmo que o cérebro altere as de
fábrica com o seu `rules.json`.

| Agente | Como |
|---|---|
| agy | a sua firewall (`PreToolUse`) recusa os comandos que instalam (`npx skills`, `claude plugin install`, `claude mcp add`, `codex mcp add`, `agy plugin install`, `agy mcp add`…) e qualquer escrita onde vivem as skills, os plugins e os MCP dos três, ou os ficheiros do guardião |
| Codex | os mesmos comandos, como regras de `execpolicy` (`~/.codex/rules/agentes.rules`) |
| Claude Code | `permissions.deny` em `~/.claude/settings.json`: os comandos (`Bash(…)`) e as escritas com as suas ferramentas de ficheiros (`Edit(…)`, que vale também para `Write`) |

As escritas protegidas incluem `~/.claude/settings.json`, onde estão estas regras e os hooks do Claude: nem o Claude nem
o agy as removem por conta própria. Se quiseres que o Claude altere algo nesse ficheiro, fá-lo tu (à mão ou com
`/config`). As regras de `Edit` só travam as suas ferramentas de ficheiros: um comando de shell que escreva aí não é
travado por `permissions.deny`, e por isso as regras dos comandos que instalam ficam à parte.

Uma skill nova entra com `agentes skill instalar`, que só tu executas: se um agente tentar (Claude Code, Codex ou agy,
pelas suas variáveis ou pela cadeia de processos), o guardião recusa e diz-lhe que comando te passar. Analisa-a e só a
instala se passar; se não passar, só tu a forças, no teu terminal (`--forzar` ou `aceptar`). `quitar` também é só teu.
Um agente pode analisar (`agentes skill escanear`) para te propor uma. Um plugin ou um MCP é-te proposto a ti, e
instala-lo tu.

Um `!` dentro do Claude Code também conta como o agente (o Claude está na cadeia de processos): corre esses comandos no
teu terminal.

## Limites

É uma barreira contra descuidos e o mais óbvio, não uma sandbox.

- O que uma skill faz quando é executada não é visto: o SkillSpector lê o seu código e o seu texto.
- Consulta `api.osv.dev` com os nomes e as versões das dependências que a skill declara, nunca com o seu código.
- No Claude Code, as regras `Edit(…)` não valem para a shell. Um `cp` para `~/.claude/skills` por `Bash` não é travado
  por nenhuma regra; `sincronizar` deteta-o pela impressão digital antes de o distribuir.
- Um instalador próprio de uma skill (`./instalar`, `make install`) não é inspecionado por dentro. O que deixar nas
  pastas de skills, `sincronizar` analisa-o antes de o distribuir.

## Mudar de versão

Altera, em simultâneo:

1. `VERSION`;
2. `HASTA` em `install.sh`, que é a data limite do que se aceita como publicado;
3. `VERSION_SKILLSPECTOR` em `lib/agentes/guardian.py`.

`tests/test_guardian.py` verifica se `VERSION` e `guardian.py` dizem o mesmo. Com outra versão, as análises anteriores
deixam de valer e repetem-se.

## Testes

```bash
bash modules/skillspector/tests/ejecutar.sh
```

- `instalar.sh` testa `install.sh` com um uv falso.
- `real.sh` testa o guardião inteiro com o SkillSpector real, num HOME temporário: analisa e instala as duas skills de
  `tests/fixtures`. A «maliciosa» nunca é executada, e o seu domínio (`.invalid`) não existe. Se não houver analisador,
  é omitido. Se for lançado por um agente, verifica que o guardião não o deixa instalar e salta o resto, que corre na CI
  ou no teu terminal.
