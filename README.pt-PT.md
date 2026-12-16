<picture>
  <source media="(prefers-color-scheme: dark)" srcset="design/assets/banners/readme-dark.svg">
  <img alt="harness-jump: um cérebro portátil para os teus agentes de código" src="design/assets/banners/readme-light.svg">
</picture>

# harness-jump

*[English](README.md) · [Español](README.es.md) · Português*

> **Um único cérebro portátil no Google Drive para Claude Code, OpenAI Codex e Antigravity (`agy`).**
> Inicia sessão no Google Drive em qualquer computador, executa `./install.sh` + `agentes init`, e todas as CLI partilham a mesma cascata de instruções `AGENTS.md`, memória em dois níveis, handoffs, servidores MCP e barreiras de segurança deterministas — com **zero ficheiros de configuração local a poluir o Drive**.

[harness-jump.dev](https://harness-jump.dev/pt/) · [Mapa de Arquitetura Interativo](docs/architecture-map.pt-PT.html) · [Guia de Arquitetura](docs/architecture.pt-PT.md) · [Benchmark vs. Google Research](docs/benchmark-vs-google.pt-PT.md)

---

## Porque é que isto existe

Usar vários agentes de código em Linux, macOS e ChromeOS sobre pastas partilhadas do Google Drive começa rapidamente a falhar:
- **Cada CLI lê de forma diferente:** o Claude ignora `AGENTS.md` quando existe um `CLAUDE.md` acima; o Codex trunca `AGENTS.md` em silêncio aos 32 KiB e deixa de subir por pastas que não são git; o `agy` trunca aos 24 KB e nunca sobe por pastas superiores sem `.git`.
- **O Google Drive não é um repositório git:** deixar `.claude/`, `.gemini/` ou `graphify-out/` dentro de unidades partilhadas sincroniza caches locais e tokens específicos da máquina com colegas e clientes.
- **Regras no prompt não são controlos:** com aprovações relaxadas, os agentes executam comandos arriscados salvo se forem impostos por shims deterministas e guardas ao nível da shell antes de cada ferramenta.

O `harness-jump` separa o **estado na nuvem** (plano de controlo `Cerebro` + `AGENTS.md`, `memoria/`, `handoffs/` por projeto) dos **adaptadores locais de execução** (biblioteca padrão pura de Python 3.9+, zero dependências externas).

---

## Um harness, três agentes

Nenhum agente é obrigatório, nem sequer o Claude Code: basta um dos três. O kit configura apenas os agentes que uma
máquina permite (`agentes|…` em `~/.config/agentes/maquina.conf`; por omissão, os três) **e** tem instalados. Um
agente permitido mas não instalado não recebe nada, `agentes doctor` assinala-o e o próximo `agentes sincronizar`
configura-o mal esteja disponível. `agentes doctor` só dá uma falha se não houver nenhum instalado.

| Agente | Papel | O que o kit lhe dá |
|---|---|---|
| Claude Code | Opcional | Regras, memória, o hook `SessionStart`, as regras `permissions.deny` do guardião e os servidores MCP do teu catálogo |
| OpenAI Codex | Opcional | Regras, hooks, regras `execpolicy`, skills e servidores MCP (o seu `config.toml` precisa de Python 3.11+) |
| agy (Antigravity CLI) | Opcional, de uma de três formas | Vê abaixo |

O agy entra de uma de três formas:

1. **Sem agy.** Não o instales, ou deixa-o fora de `agentes|` (`--agentes claude,codex`).
2. **agy por conta própria** (por omissão quando está instalado): as suas regras, hooks com a firewall, skills
   selecionadas e os servidores MCP do teu catálogo. O Claude também lhe pode passar trabalho através do
   [plugin agy](https://github.com/elchamoluso/agy-plugin-cc).
3. **agy como executor do Claude** (`solo_encargos|agy`, ou `--solo-encargos agy` ao instalar): o agy trabalha apenas
   nas tarefas que o Claude lhe dá através do [plugin agy](https://github.com/elchamoluso/agy-plugin-cc), enquanto o
   Claude planeia e verifica. Fora de uma tarefa, a sua firewall nega todas as ferramentas; dentro de uma, escreve
   apenas nas pastas da tarefa, e as ferramentas MCP e `git push` são negados. O kit dá-lhe um bloco curto de regras e
   os seus hooks, nada mais. Precisa de `claude` em `agentes|` e do plugin, que instalas a partir do teu próprio
   terminal (os agentes não podem instalar plugins), e depois `/agy:setup` dentro do Claude Code:

   ```bash
   claude plugin marketplace add elchamoluso/agy-plugin-cc
   claude plugin install agy@agy-marketplace --scope user
   ```

Os projetos de que o agy tem de ficar de fora (por motivos de privacidade ou RGPD) vão em `sin_agy|ClientA,ClientB`
(`--sin-agy`): sem tarefas nas suas pastas, sem ferramentas que lhes toquem e sem nada do seu contexto no hook de
início. E as regras do agy mencionam `figma-puente` (Figma através do Codex ou do Claude) apenas quando o teu catálogo
MCP dá acesso ao Figma ao Codex ou ao Claude.

---

## Arquitetura em 4 camadas

1. **Plano de Controlo na Nuvem (`templates/brain/` → `SharedDrives/Cerebro/`)**
   - `AGENTS.md` (regras globais), `proyectos.json` (mapa de projetos, silos, memória delegada `@Project`), `mcp.json` (servidores MCP por glob), `rules.json` (regras configuráveis da firewall), `sub_agents/*/AGENT.md` (subagentes declarativos), `evals/starter.json`, `maquinas/*.md` e `memoria/`.
2. **Motor Core sem dependências (`lib/agentes/`; todos os módulos estão listados em [`docs/architecture.md`](docs/architecture.pt-PT.md))**
   - `surface.py`: registo declarativo `SurfaceSpec` (`claude`, `codex`, `agy`).
   - `runmark.py`: escritas atómicas (`fsync` + `os.replace`) e impressão digital SHA-256 de árvore.
   - `envguard.py`: saneamento de credenciais de subprocessos (`scrub_env` + `agentes env-exec`).
   - `validar.py`: validador estático para esquemas/eventos PascalCase de `hooks.json`, disparadores automáticos de `SKILL.md`, verificação de sintaxe Python em memória (sem `__pycache__`), referências a scripts e `sub_agents/*/AGENT.md`.
   - `ledger.py`: registo JSONL sem colisões para execuções, firewall, sincronização e avaliações (`~/.cache/agentes/ledger.jsonl`).
   - `evaluar.py`: avaliador comportamental desacoplado (`agentes eval`) com `None` estrito em erros técnicos e deteção de discrepâncias entre várias execuções.
   - `reflexionar.py`: ciclo de experiência *Propose → Probe → Compose* (`agentes reflexionar`) com verificação em sandbox; apenas melhorias medidas são adotadas, e `EXPERIENCE.md` indica o que foi medido.
   - Mantém os dados do Google Workspace (tudo o que é lido pelas suas API, pelo `gws` ou pelos seus servidores MCP) fora das suites de avaliação, das execuções de `reflexionar` e de `EXPERIENCE.md`: a *Workspace AI Tools Addendum* da Google proíbe usá-los para treinar, afinar ou avaliar modelos.
   - `generar.py`, `hook.py`, `memoria.py`, `mcp.py`, `revisar.py`, `mantener.py`, `doctor.py`, `onboarding.py`, `demo.py`.
3. **Escudos e Shims Deterministas (`~/.local/bin/`)**
   - `cortafuegos.py` + `shell.py`: analisador completo de Bash (aspas, heredocs, `$(...)`, `eval`, `xargs`, `find -exec`, redirecionamentos) que impõe `rules.json` + bloqueios de `~/secrets`. `caminos.py` segue cada caminho até `~/secrets` tal como o sistema o abriria (chavetas, padrões glob, ligações simbólicas, `cd` e `-C`) e recusa o que não consegue seguir até ao fim. `largas.py` (gerado por `scripts/largas.py` a partir do `--help` de cada ferramenta) lista todas as opções longas, para que uma abreviatura como `cp --target-dir` seja lida tal como a ferramenta a lê.
   - `guardian.py`: o guardião das skills. O [SkillSpector](https://github.com/NVIDIA/SkillSpector) (um módulo opcional) analisa cada skill antes de um agente a receber. `agentes skill instalar`, que só tu executas (um agente que tente é recusado), coloca-a em quarentena, analisa-a e instala apenas o que passa; uma skill que falhe só entra pela tua mão, a partir do teu próprio terminal. `sincronizar` analisa skills novas ou alteradas antes de as espelhar para o Codex e para o agy (como ligações; uma skill que não deve ser acedida através de uma ligação, como security-audit, recebe uma cópia própria no Codex, renovada quando muda). Nenhum agente instala skills, plugins ou servidores MCP sozinho: a firewall (agy), as regras `execpolicy` (Codex) e `permissions.deny` (Claude) bloqueiam os comandos de instalação e as escritas onde vivem.
   - `codex-shim`: limpa tokens de outros fornecedores por omissão (`AGENTES_NO_SCRUB=1` para desativar) e ativa servidores MCP por pasta dinamicamente (`-c mcp_servers.<name>.enabled=true`).
   - `figma-puente`: delega chamadas a MCP externos de forma limpa através de canais de ambiente saneados.
4. **Módulos Opcionais (`modules/`)**
   - [`modules/gws-cuentas`](modules/gws-cuentas/README.pt-PT.md): isolamento automático de contas Google por pasta para `gws`, `gcloud`, `gsutil`, `bq` e `clasp` (MIT). `gcuenta estado` também avisa quando o gcloud guarda registos em disco, e `gcuenta purgar <id>` apaga o que a máquina guarda de uma conta que deixas de usar.
   - [`modules/graphify-global`](modules/graphify-global/README.pt-PT.md): grafos de código AST + Markdown mantidos estritamente fora do Drive e sem chamadas a LLM.
   - [`modules/skillspector`](modules/skillspector/README.pt-PT.md): instala o analisador do guardião, o SkillSpector da NVIDIA (Apache-2.0), fixado e isolado com uv e Python 3.13, fora do teu `PATH`.
   - [`modules/security-audit`](modules/security-audit/README.pt-PT.md): a skill security-audit da Cloudflare (MIT) para Claude Code e Codex, fixada num commit e passada pelo guardião. Nunca corre sozinha: pedes tu uma auditoria, e a skill indica primeiro o custo.
   - [`modules/rutas-jump`](modules/rutas-jump/README.pt-PT.md): atalhos `cd-*` para cada pasta sob as tuas raízes do Drive, regenerados à medida que as pastas mudam, mais um painel web local (apenas 127.0.0.1) para percorrer a árvore e copiar o comando que abre o teu agente em qualquer pasta, e uma extensão do Chrome que faz o mesmo a partir do site do Google Drive (Dropbox e OneDrive, experimentais): um painel lateral e um botão na página da pasta. A extensão comunica apenas com o painel em 127.0.0.1 e nunca executa nada (bash + Node).

**rutas-jump em uso** (dados de demonstração): a extensão do Chrome numa pasta do Google Drive, com o painel lateral e
o botão na página, e o painel local. Nos dois, o agy aparece a cinzento porque não está instalado nesta máquina.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/screenshots/extension-dark.pt-PT.webp">
  <img alt="A extensão do Chrome do rutas-jump numa pasta do Google Drive: o painel lateral constrói o comando que abre o Claude Code nessa pasta, com o agy a cinzento porque não está instalado, e o botão na página copia-o" src="docs/screenshots/extension-light.pt-PT.webp" width="880">
</picture>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/screenshots/dashboard-dark.webp">
  <img alt="O painel do rutas-jump em 127.0.0.1: a árvore de pastas de um Drive, cada pasta com o seu alias cd-* e um botão que copia o comando para abrir o Claude Code aí; na barra lateral, o agy aparece a cinzento porque não está instalado" src="docs/screenshots/dashboard-light.webp" width="880">
</picture>

---

## Sistema de design

O harness-jump tem identidade própria: **Phidi**, uma aranha saltadora que ancora um fio de segurança antes de saltar
(um salto com arnês), Lexend e Martian Mono, e uma paleta turquesa medida para o contraste (AA ou melhor em claro e em
escuro) e para o daltonismo. Tudo em [`design/`](design/README.pt-PT.md) é gerado a partir de código: os tokens
(JSON → CSS), o logótipo, os favicons, os ícones da extensão, os banners e os componentes CSS que o painel do
rutas-jump e a extensão do Chrome partilham. Abre `design/index.html` para o veres em direto.

---

## Instala-o com o teu agente

Abre o Claude Code, o Codex ou qualquer agente de código com terminal na máquina, e diz-lhe:

> Descarrega https://harness-jump.dev/pt/install.md com curl para uma pasta temporária, lê-o todo e segue-o.
> Entrevista-me antes de alterares o que quer que seja.

Primeiro analisa o teu sistema (o sistema operativo, os agentes que tens, o Google Drive ou uma pasta normal, uma
instalação anterior), pergunta-te apenas o que não conseguiu ver, mostra-te o plano com os comandos exatos e não altera
nada até dizeres que sim. Faz cópia de segurança do que altera e termina com o que fica para ti, como os teus logins. O
prompt que segue é [docs/install-with-an-agent.pt-PT.md](docs/install-with-an-agent.pt-PT.md); se o site não responder,
também está em `https://raw.githubusercontent.com/elchamoluso/harness-jump/main/docs/install-with-an-agent.md`.

---

## Arranque rápido (30 segundos, sem credenciais)

```bash
git clone https://github.com/elchamoluso/harness-jump.git ~/dev/harness-jump
cd ~/dev/harness-jump

# 1. Executa a demo offline em sandbox (sem Google Drive nem chaves de API)
python3 -I bin/agentes demo

# 2. Inspeciona as SurfaceSpec declarativas de cada CLI
python3 -I bin/agentes surfaces

# 3. Instala a CLI `agentes` localmente e inicializa a tua máquina
./install.sh
agentes init --brain-template
agentes doctor
agentes sincronizar
```

### Com um único comando

`bootstrap.sh` faz toda a instalação de uma só vez. Clona o repositório em `~/dev/harness-jump`, ou atualiza-o com um
avanço rápido (apenas se estiver limpo e em `main`; caso contrário, para sem tocar em nada). Cria `maquina.conf` com
`agentes init` se ainda não existir, executa `install.sh` e os módulos que pedires, e escreve a ficha desta máquina
(`Cerebro/maquinas/<id>.md`) se estiver em falta. Depois mostra o que `agentes sincronizar` alteraria, aplica se
disseres que sim e termina com `agentes doctor`. Executa-o novamente sempre que quiseres: atualiza o clone, volta a
instalar os módulos que já tens (guarda-os em `~/.config/agentes/modulos`) e deixa a tua configuração e a ficha da
máquina como estão.

```bash
curl -fsSL https://harness-jump.dev/install.sh | bash -s -- --brain-template
```

O site só redireciona para o `bootstrap.sh` do GitHub (`main`). Se não responder, põe
`https://raw.githubusercontent.com/elchamoluso/harness-jump/main/bootstrap.sh` no mesmo comando.

- `--brain-template` inicia o teu cérebro (`Cerebro/`) a partir de `templates/brain`. Omite-o se já tiveres um: nunca
  sobrescreve um ficheiro, mas acrescenta os ficheiros de modelo que faltem ao teu cérebro.
- `--ensayo` (ensaio) diz o que faria e não altera nada.
- `--modulos gws-cuentas,graphify-global` adiciona módulos (`skillspector` vai sempre antes de `security-audit`).
- `--drive <folder>` usa uma pasta local em vez do Google Drive (vê abaixo).
- `--agentes claude,codex`, `--solo-encargos agy` e `--sin-agy ClientA,ClientB` escolhem os agentes e como o agy entra
  ([Um harness, três agentes](#um-harness-três-agentes)). Vão para um `maquina.conf` novo: se já existir um, fica como
  está, e o instalador indica que linhas alterar.
- `--si` aplica as regras dos agentes sem perguntar. Sem terminal onde perguntar, mostra-as e deixa-as para ti.
- `bash bootstrap.sh --ayuda` lista todas as opções. Para o leres antes de o executares, guarda-o primeiro com
  `curl -o`.

### Atualizar

Um único comando, no teu terminal:

```bash
agentes actualizar
```

Traz as novidades do GitHub para o teu clone (apenas com avanço rápido, e só se o clone estiver limpo e em `main`; caso
contrário, para sem tocar em nada), diz o que muda e volta a executar o novo `bootstrap.sh` com os módulos que esta
máquina já tem. Se o servidor do painel do rutas-jump estava a correr, regressa com o código novo. Quando não há
novidades e a última instalação terminou, não faz nada. `--ensayo` diz o que faria, `--si` aplica as regras dos agentes
sem perguntar e `--modulos` adiciona módulos. Instalaste com pipx? Então é `pipx upgrade harness-jump`.

### Instalar como pacote

`install.sh` liga o `bin/agentes` do clone em `~/.local/bin`. Se preferires não manter um clone, instala o pacote com
[pipx](https://pipx.pypa.io/), que o mantém num ambiente próprio:

```bash
pipx install git+https://github.com/elchamoluso/harness-jump.git     # ou «pipx install .» a partir de um clone
agentes init --brain-template
```

O pacote não tem dependências (apenas biblioteca padrão, Python 3.9+) e traz dentro os seus modelos e shims. Gerir o
`~/.codex/config.toml` do Codex precisa de Python 3.11+ (`tomllib`); em 3.9 e 3.10 o resto funciona, e
`agentes sincronizar` e `agentes doctor` indicam que esse ficheiro foi deixado intocado.
Tal como `python3 -I bin/agentes`, o comando `agentes` criado pelo pipx nunca importa nada da pasta onde o executas, que
muitas vezes é uma pasta do Drive, nem do teu `PYTHONPATH`: é um pequeno lançador de shell (`bin/agentes-paquete`) que
arranca o Python do pacote com `-I`. Se chamares o módulo diretamente, mantém o `-I`: `python3 -I -m agentes`.
Os módulos opcionais (`modules/`) instalam-se a partir de um clone, com o seu próprio `install.sh`.

### Sem Google Drive

O Google Drive é onde vive o cérebro nas máquinas do autor, não um requisito. `agentes init --drive <folder>` aceita
qualquer pasta local: quando não tem estrutura de Google Drive lá dentro (nem `SharedDrives` nem `MyDrive`), as suas
subpastas são os teus projetos e o cérebro fica em `<folder>/Cerebro`. Com `--brain-template`, parte de
`templates/brain`.

```bash
agentes init --drive ~/work --brain-template     # ~/work/Cerebro, e ~/work/<projeto> para cada projeto
```

---

## Comandos principais

| Comando | Finalidade |
|---|---|
| `agentes demo` | Executa uma verificação offline de 10 testes numa sandbox temporária |
| `agentes init [--drive PATH] [--agentes A,B] [--solo-encargos agy] [--sin-agy P,Q] [--brain-template]` | Cria `~/.config/agentes/maquina.conf` e, opcionalmente, inicializa `Cerebro/`. `PATH` pode ser uma montagem do Google Drive ou qualquer pasta local. Recusa uma combinação de agentes que `maquina.conf` rejeitaria e, nesse caso, não escreve nada |
| `agentes doctor [--json]` | Verifica a instalação nesta máquina: cada falha e aviso diz o que executar para o corrigir, avisa quando a versão de uma CLI não foi testada com o kit e quando um ficheiro de credenciais de um agente não é apenas teu (olha para as permissões, nunca para o conteúdo, e não altera nada) |
| `agentes actualizar [--ensayo] [--si] [--modulos A,B]` | Atualiza o harness-jump com um único comando: avanço rápido do clone a partir do GitHub (para se o clone tiver alterações tuas), o que mudou e nova instalação com os módulos desta máquina |
| `agentes surfaces [--json]` | Imprime a matriz declarativa `SurfaceSpec` das CLI suportadas |
| `agentes validar [path] [--surface S] [--strict] [--arreglar]` | Valida hooks, skills, scripts Python em memória, referências e `sub_agents/*/AGENT.md`; verifica que nenhuma CLI trunca em silêncio o `AGENTS.md` que carrega sempre (agy por ficheiro aos 24.000 bytes, Codex em toda a cascata) e que nenhum está vazio; avisa sobre qualquer coisa parecida com um segredo nos ficheiros que o harness carrega ou guarda como memória. `--arreglar` adiciona uma linha ao `AGENTS.md` raiz por cada skill sem disparador claro e mostra o diff |
| `agentes ledger [--last N] [--kind K] [--summary]` | Consulta o registo JSONL de execuções, firewall, sincronização e avaliações |
| `agentes eval [suite] [--harness DIR] [--rollouts N]` | Executa avaliações comportamentais desacopladas (`None` em erros técnicos) com comparação face à linha de base |
| `agentes reflexionar [--harness DIR] [--eval-suite S] [--mode isolated\|sequential] [--aplicar]` | Executa *Propose → Probe → Compose*: uma proposta só é adotada quando a suite de avaliação mede uma melhoria (sem suite, sem adoção), e cada execução vai para o `EXPERIENCE.md` do projeto com o que foi medido e no máximo uma lição (sinal, lição, evidência, confiança) ou `NO_ENTRY`, mais um índice das lições adotadas. Termina com 1 quando havia algo a tentar e nada melhorou. As propostas são testadas uma a seguir à outra (`isolated`, antes chamado `parallel`); quando duas ou mais vencem sozinhas, são também medidas em conjunto e adotadas em conjunto apenas se a combinação superar a melhor, caso contrário adota-se apenas a melhor. Uma nota de memória atualiza também `MEMORY.md` dentro da sandbox, para que o adotado seja exatamente o medido |
| `agentes [contexto] [path] [--json]` | Mostra o projeto resolvido, a cascata do Drive, a memória, os handoffs e o estado dos MCP |
| `agentes sincronizar [--ensayo\|--diff]` | Compila atomicamente instruções globais, hooks, regras e skills selecionadas; `--diff` mostra o texto que iria mudar, sem escrever |
| `agentes skill escanear\|instalar <origin> [--skill N] [--ruta P] [--ref R] [--llm]` | Copia uma skill (uma pasta local ou um repositório git `https://`) para uma quarentena, analisa-a com o SkillSpector e diz o que encontrou; `instalar` instala-a se passar, para Claude, Codex e agy. Saída 0 segura, 1 precaução (instalada), 3 bloqueada, 2 erro. `instalar` é apenas para ti (um agente é recusado), e `--forzar` apenas no teu próprio terminal |
| `agentes skill revisar [names] [--informe F]` · `aceptar <name>` · `quitar <name>` · `reglas` | Analisa as skills já instaladas (as do Claude, dos seus plugins, do Codex e do agy) · deixa passar uma que falhou, pela tua mão · remove uma que o guardião instalou, do Claude, do Codex e do agy (só tu) · imprime as `permissions.deny` do guardião para um `settings.json` que manténs à mão |
| `agentes revisar [--proyecto P]` | Audita todo o Drive à procura de `AGENTS.md` em falta, ligações partidas, handoffs soltos ou skills/subagentes inválidos |
| `agentes iniciar <path>` | Inicializa uma pasta de trabalho com um rascunho de `AGENTS.md` + ponteiro `CLAUDE.md` |
| `agentes mantener [--ensayo]` | Executa a manutenção periódica (rascunhos, ponteiros, `handoffs.md`, cópias de segurança) |
| `agentes env-exec [--channel CH] -- <cmd...>` | Executa um subprocesso com os segredos da máquina limpos |

### A sandbox do Codex

`agentes sincronizar` define algumas chaves no `~/.codex/config.toml` global do Codex (até onde sobe a ler `AGENTS.md`,
o nome do ficheiro alternativo, os marcadores de raiz de projeto, as memórias próprias do Codex desligadas e os
servidores MCP do teu catálogo) e deixa tudo o resto como está. **Por omissão, não toca na sandbox do Codex.** Onde a
sandbox de escrita do Codex não consegue funcionar (numa montagem FUSE do Google Drive pode nem arrancar), podes
desligá-la nessa máquina com `sandbox_codex|apagar` em `~/.config/agentes/maquina.conf`: `sincronizar` define então
`sandbox_mode = "danger-full-access"`, e o Codex executa comandos sem sandbox, protegido apenas pelas regras
`execpolicy` do kit e pelo seu hook.

Tudo isto precisa de Python 3.11 ou superior, que traz `tomllib`. Em Python 3.9 e 3.10, `sincronizar` deixa
`config.toml` intocado (por isso nem `sandbox_codex|apagar` nem os servidores MCP chegam ao Codex) e imprime uma linha
`⚠ Codex:` a avisar; `doctor` também avisa.

### Definições do Claude guardadas no Google Drive

Quando `~/.claude/settings.json` vive no Google Drive (uma ligação simbólica, como no Mac do autor), o kit nunca o
escreve. `sincronizar` e `doctor` dizem o que falta, e tu adicionas à mão uma vez: o hook `SessionStart`
(`agentes hook claude`), a definição que faz o Claude ler `AGENTS.md` e as regras `permissions.deny` do guardião, que
`agentes skill reglas` imprime.

---

## Testes

```bash
# Suite principal de testes (unitários e de integração em pastas temporárias isoladas; também bootstrap.sh num HOME temporário)
bash tests/ejecutar.sh

# Suites dos módulos opcionais
bash modules/gws-cuentas/tests/resolver.sh && bash modules/gws-cuentas/tests/shim.sh && bash modules/gws-cuentas/tests/gcuenta.sh && bash modules/gws-cuentas/tests/alias.sh
bash modules/graphify-global/tests/resolver.sh && bash modules/graphify-global/tests/shim.sh
bash modules/rutas-jump/tests/ejecutar.sh   # todas as suites do rutas-jump, incluindo a extensão do Chrome; precisa de node
bash modules/skillspector/tests/ejecutar.sh # o analisador do guardião: install.sh com um uv falso, e o real se instalado
bash modules/security-audit/tests/ejecutar.sh # agentes, git e node falsos; depois o guardião real, se o SkillSpector estiver instalado

# O pacote: constrói-o, instala-o num ambiente limpo e usa-o como alguém acabado de chegar (precisa de rede para construir)
python3 -m build --outdir dist . && python3 -m venv /tmp/hj && /tmp/hj/bin/pip install dist/*.whl
bash tests/paquete.sh /tmp/hj/bin/agentes
```

---

## Licença e inspiração

O harness-jump é distribuído sob a [Licença MIT](LICENSE).

As especificações declarativas de superfície, as marcas atómicas de conclusão, a avaliação que devolve `None` em vez de
`0` perante um erro técnico e o ciclo de reflexão *Propose → Probe → Compose* inspiram-se em
[`harness2`](https://github.com/google-research/harness2) ([arXiv:2610.14224](https://arxiv.org/abs/2610.14224)) e
[`veriharness`](https://github.com/google-research/veriharness) ([arXiv:2610.00972](https://arxiv.org/abs/2610.00972)),
da Google Research. O harness-jump não tem afiliação com a Google.
[docs/benchmark-vs-google.pt-PT.md](docs/benchmark-vs-google.pt-PT.md) compara-o com o harness2.

### Avisos de terceiros

Algumas pequenas partes de três ficheiros derivam do código do harness2, no commit `6868817` (Copyright 2026 Google LLC,
Licença Apache 2.0):

| Ficheiro | Parte derivada | De |
|---|---|---|
| `lib/agentes/runmark.py` | A marca de conclusão e as impressões digitais que regista | `harness2/core/runmark.py` |
| `lib/agentes/surface.py` | Os campos de `SurfaceSpec` e `normalize_rel` | `harness2/core/tree.py`, `harness2/substrate/codex.py` |
| `lib/agentes/envguard.py` | `SCRUB_ENV` e a assinatura de `scrub_env` | `harness2/config.py` |

Essas partes mantêm-se sob a Licença Apache 2.0: o seu texto, e o que foi aproveitado e alterado em cada ficheiro, estão
em [third_party/harness2/](third_party/harness2/). Cada ficheiro também o indica no cabeçalho. Tudo o resto, incluindo
as alterações a esses ficheiros, está sob a Licença MIT.
