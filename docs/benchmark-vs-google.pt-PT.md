# harness-jump e harness2: comparação de funcionalidades

*[English](benchmark-vs-google.md) · [Español](benchmark-vs-google.es.md) · Português*

Este documento compara o **harness-jump v0.1.0** (este repositório) com o **[google-research/harness2](https://github.com/google-research/harness2)**
no commit `6868817`, lido como texto em 12-dez-2026.

**Sem afiliação.** O harness-jump é um projeto pessoal e não tem qualquer relação com a Google nem com a Google
Research. O harness2 pertence à Google LLC, sob licença Apache-2.0. Há partes de três ficheiros do harness-jump que
derivam do harness2 e mantêm a sua licença. Estão detalhadas em
[`third_party/harness2/README.md`](../third_party/harness2/README.md).

**O que é cada um.** Não resolvem o mesmo problema:

- **harness2** ([arXiv:2610.14224](https://arxiv.org/abs/2610.14224)) melhora o harness de um agente para cada tarefa
  de um benchmark. Um modelo propõe alterações e estas são testadas com execuções de agentes reais. Outro modelo
  escolhe o melhor resultado sem saber de que candidato é, e adota-se a árvore que o produziu. Foi feito para avaliar
  (JobBench, LAB, WorkBuddy-Bench) e precisa de Python 3.12 ou 3.13.
- **harness-jump** distribui as mesmas instruções, a mesma memória e as mesmas regras entre o Claude Code, o agy e o
  Codex, em várias máquinas e projetos, a partir de uma cascata de `AGENTS.md`. O seu ciclo de melhoria é pequeno e
  determinista. Funciona com Python 3.9 ou mais recente, sem dependências.

Não há notas nem pontuações. Uma versão anterior deste documento tinha-as, mas eram uma apreciação do autor, sem método
reprodutível. Agora há uma tabela de funcionalidades, com o ficheiro onde está cada uma.

---

## Tabela de funcionalidades

**sim** = faz · **parcial** = faz em parte (explica-se) · **não** = não faz.

| Funcionalidade | harness-jump | harness2 |
|---|---|---|
| Instruções em cascata por pasta | **sim**: um `AGENTS.md` por nível, com `CLAUDE.md` como ponteiro (`generar.py`, `hook.py`) | **parcial**: um `AGENTS.md` por árvore de harness, para uma tarefa |
| Limite do texto sempre carregado | **sim**: verifica-o e avisa. O agy corta cada ficheiro nos 24 000 bytes. No Codex olha para a soma da cascata: 32 KiB por omissão, e `sincronizar` sobe `project_doc_max_bytes` para 256 KiB (`validar.check_always_on`, `codex.py`) | **sim**: limita-o a 8 000 para o Codex, porque o `AGENTS.md` vai inteiro em cada turno e o Codex corta-o nos 32 768 bytes (`substrate/codex.py:39-46`) |
| Um gatilho para cada skill | **sim**: `agentes validar` verifica-o, e `--arreglar` acrescenta a `AGENTS.md` uma linha por cada skill que não o tem, sem passar do limite e mostrando o diff (`validar.arreglar_triggers`; a ideia é do harness2) | **sim**: repara-o sozinho, sem passar do limite (`core/tree.py:192-213`) |
| Firewall de comandos de shell | **parcial**: no agy, um analisador de Bash revê cada comando antes de o executar (`shell.py`, `cortafuegos.py`, hook `PreToolUse`). No Codex, regras `execpolicy` validadas com `codex execpolicy check` e um hook. O Claude Code usa as suas próprias permissões | **não** traz uma. Um harness pode levar os seus próprios hooks, que são validados (`substrate/codex.py:58-59`). No opencode limita as pastas que se leem fora do espaço de trabalho (`substrate/opencode.py:277-285`). O seu README avisa que o executor tem rede sem restrições (`README.md:166-171`) |
| A sandbox do Codex | **respeita-a** por omissão. Desliga-se apenas nas máquinas que o pedem (`sandbox_codex\|apagar`), e então o que fica são as regras `execpolicy` e o hook | **desliga-a** sempre: `--dangerously-bypass-approvals-and-sandbox` (`substrate/codex.py:166`) |
| Variáveis de ambiente sensíveis | **sim**: `agentes env-exec` retira-as antes de lançar uma ferramenta (`envguard.py`, derivado do harness2). `figma-puente` usa-o. `codex-shim` tem a sua própria lista em bash, que tem de se manter a par | **sim**: `scrub_env` (`config.py`) |
| Memória entre sessões | **sim**: dois níveis (a do sistema e a de cada projeto), um índice `MEMORY.md` e `handoffs/` (`memoria.py`) | **parcial**: uma biblioteca de harnesses adotados por domínio, com o seu `INDEX.md` (`core/library.py:15-24`) |
| Filtro de segredos antes de escrever | **sim**: oculta chaves e tokens com formato conhecido no ledger, no refletor e em `EXPERIENCE.md`, e `agentes validar` avisa se encontrar um (`secretos.py`) | **não**: não procura segredos no que escreve. O que vigia, antes de um contexto chegar a um modelo, é que não leve os ficheiros com as respostas do benchmark (`assert_no_leak_paths`, `core/context.py:399-400`). As chaves de API são retiradas do ambiente (`scrub_env`) |
| Propostas de melhoria | **parcial**: modelos, uma nota de memória por cada sinal do ledger, das evals, da validação ou dos handoffs (`reflexionar.proponer`). Não há um modelo a propor | **sim**: escreve-as um modelo (`core/proposer.py`, `core/recursion.py`) |
| Teste de cada proposta | **parcial**: numa cópia do harness, com a validação estática e uma suite determinista (firewall, hook e validação). Não executa nenhum agente | **sim**: execuções de agentes sobre a tarefa, em paralelo (`core/recursion.py:314-351`) |
| Quando se adota uma proposta | **só se a suite medir uma melhoria**. O resto fica como «sin efecto observado», «empeora», «sin medir» ou «descartada» (`reflexionar._evaluar_sandbox`) | quando um modelo escolhe o seu resultado como o melhor dos finais, sem saber de que candidato é cada um (`core/selection.py`) |
| Modos | `isolated` (cada proposta, sozinha contra a base) e `sequential` (cada uma sobre as já adotadas). Ambas correm uma a seguir à outra. `parallel`, o nome anterior, é agora um alias de `isolated` | `parallel`, em largura: k candidatos gerais e k do domínio, e k composições com a mesma evidência. `sequential`, em profundidade: k passos de propor, testar e compor, um sobre o outro (`README.md:141-158`, `core/recursion.py`) |
| Registo de experiência | **sim**: cada volta vai para `EXPERIENCE.md`, com o que se mediu e no máximo uma lição (cue, lesson, evidence e confidence) ou `NO_ENTRY`, e um índice de lições no topo (`reflexionar.py`). A ideia e o esquema vêm do harness2, mas os textos são próprios | **sim**: por cada componente que mudou, um veredicto lido nas trajetórias (*helped*, *hurt*, *no observed effect* ou *confounded*), e no máximo uma lição com o mesmo esquema, ou `NO_ENTRY`. Guarda-se junto à árvore adotada (`core/prompts.py:1122-1160`, `core/library.py:15-24`) |
| Avaliação | **sim**: `agentes eval`, com tarefas deterministas e um juiz externo opcional (`judge_cmd`). Uma falha técnica conta como `None`, nunca como 0. Admite várias execuções e `--compare`. As tarefas correm em sequência (`evaluar.py`) | **sim**: o juiz pontua o resultado de um agente, e uma falha sua é `None`, nunca 0 (`core/judge.py:17`) |
| Superfícies declarativas (`SurfaceSpec`) | **sim**: claude, agy e codex (`surface.py`; os campos derivam do harness2) | **sim**: codex e opencode (`substrate/codex.py`, `substrate/opencode.py`) |
| Várias máquinas e projetos | **sim**: um `maquina.conf` por máquina e os caminhos do Google Drive no ChromeOS e no macOS. Normaliza os nomes para NFC. `agentes init --drive` também admite uma pasta local, sem Google Drive (`maquina.py`, `onboarding.py`) | **não**: não é esse o seu propósito |
| MCP por pasta | **sim**: um catálogo `mcp.json` com âmbito por pastas, adaptado aos três CLIs (`nombre_agy` encurta os nomes longos para o agy) e ligado por pasta no Codex (`mcp.py`, `bin/codex-shim`) | **não** |
| Diagnóstico da instalação | **sim**: `agentes doctor [--json]`, com o remédio para cada falha e as versões dos CLIs com que foi testado (`doctor.py`, `versiones.py`) | **parcial**: `harness2-check` revê um benchmark instalado antes de o executar, e `harness2-setup` instala-o (`cli/check.py`, `cli/setup.py`) |
| Demo sem credenciais | **sim**: `agentes demo`, com 10 verificações da instalação numa sandbox (`demo.py`) | **sim**: `harness2-demo` executa os dois modos de recursão com editores deterministas e execuções reais de Python, sem credenciais de modelos (`cli/demo.py`, `README.md:93-94`) |
| Instalação | `bootstrap.sh`, um só comando que clona e instala tudo; `./install.sh` a partir de um clone, ou `pipx install`. Sem dependências, Python 3.9 ou mais recente (`pyproject.toml`) | `pip`, com Python 3.12 ou 3.13. Tem extras opcionais (`pyproject.toml`) |
| Versão do Codex | testado com codex-cli 0.163 (`versiones.py`) | fixa a 0.144.6 (`config.py:159`) |

---

## O que o harness-jump retira do harness2

- **Código derivado, sob licença Apache-2.0:**
  - a marca de execução completa (`runmark.py`);
  - os campos de `SurfaceSpec` e `normalize_rel` (`surface.py`);
  - o nome e a assinatura de `scrub_env` (`envguard.py`).

  Cada ficheiro indica-o no cabeçalho, e as alterações estão em
  [`third_party/harness2/README.md`](../third_party/harness2/README.md).
- **Ideias, sem o seu código:**
  - uma falha técnica de avaliação é `None` e não 0;
  - o que uma proposta não toca é herdado do harness;
  - os nomes *Propose → Probe → Compose*;
  - o esquema da lição (cue, lesson, evidence, confidence) com `NO_ENTRY`;
  - reparar os gatilhos das skills sem passar do limite.

## O que o harness2 faz e o harness-jump não

- Propor com um modelo e testar com agentes reais: o harness-jump não executa nenhum agente para medir.
- Lançar execuções e propostas em paralelo.
- Guardar a árvore inteira adotada para cada tarefa, numa biblioteca por domínio.
- Escolher o melhor resultado com um modelo que não sabe de que candidato é cada um.
- Registar que efeito teve na execução cada componente que mudou, lendo as trajetórias, e marcar como *confounded* o
  que não se pode atribuir. O harness-jump só mede quanto muda a pontuação com cada proposta, que toca sempre num só
  ficheiro.

## O que o harness-jump faz e o harness2 não

- Rever cada comando de shell antes de o executar, no agy, e levar regras `execpolicy` ao Codex.
- Manter as mesmas regras, a mesma memória e o mesmo catálogo de MCP em três CLIs e em várias máquinas, a partir do
  Google Drive ou de uma pasta local.
- Respeitar a sandbox do Codex por omissão.

---

## Fontes

Todas consultadas em 12-dez-2026:

- O código do harness2, no commit `6868817`, lido como texto. Os caminhos da tabela com `:línea` são desse commit.
- https://github.com/google-research/harness2
- https://github.com/google-research/veriharness ([arXiv:2610.00972](https://arxiv.org/abs/2610.00972)): não é comparado aqui.
- https://arxiv.org/abs/2610.14224

**O que foi testado.** O código do harness-jump é testado na CI, em Ubuntu 24.04 com Python 3.9, 3.11 e 3.13, e o
pacote é compilado e instalado com Python 3.9 e 3.13. Os testes também correram no ChromeOS com Linux (Debian 13,
Python 3.13). Os caminhos de macOS têm testes, mas este repositório não foi testado num Mac. As contagens de testes
estão na [saída da CI](https://github.com/elchamoluso/harness-jump/actions/workflows/ci.yml), não copiadas à mão.
