# Arquitetura do Harness Multiagente sobre o Google Drive

*[English](architecture.md) · [Español](architecture.es.md) · Português*

> **Em 30 segundos:** O teu agente de IA (Claude Code, OpenAI Codex ou Antigravity `agy`) é apenas o motor. Este
> harness é o **escritório portátil**: as tuas regras, a tua memória, os teus projetos, as tuas ferramentas e os teus
> travões de segurança vivem organizados no Google Drive e ligam-se em segundos a qualquer computador novo através de
> um kit leve sem dependências externas.

---

## 1. Que problema resolve este harness?

Quando trabalhas com vários agentes de programação e produtividade (Claude Code, Codex e `agy`) em várias máquinas
(Linux, macOS, ChromeOS) e dezenas de pastas/projetos:

1. **Cada agente lê de forma diferente:** o Claude procura `CLAUDE.md`, o Codex trunca `AGENTS.md` a 32 KiB por omissão
   e o `agy` corta nos 24 KB e não sobe por pastas sem `git`.
2. **O contexto fragmenta-se por máquina:** ao mudar de computador perdes regras, memória de sessões passadas, handoffs
   abertos e configuração de MCP.
3. **O Google Drive não é um repositório `git`:** escrever ficheiros de configuração de agentes (`.claude/`, `.gemini/`,
   `graphify-out/`) dentro do Drive contamina unidades partilhadas com clientes ou colegas.
4. **Riscos operacionais reais:** sem escudos deterministas, um agente pode enviar um e-mail real sem revisão, executar
   `git push` sem permissão, ler segredos locais (`~/secrets`) ou usar a conta Google errada num projeto de cliente.

**A solução do harness:** separar de forma limpa **o que viaja na nuvem** (regras, memória, catálogo MCP, mapa de
projetos) d'**o que corre localmente** (adaptadores por CLI, hooks, shims e firewalls), garantindo que os três agentes
veem exatamente o mesmo em qualquer pasta.

---

## 2. Mapa geral das 4 camadas

```mermaid
flowchart TB
    subgraph CLOUD["CAMADA 1 · A NUVEM · Google Drive (viaja contigo para qualquer PC)"]
        direction LR
        CEREBRO["Unidade Cerebro\n(Plano de Controlo)\n• AGENTS.md (regras globais)\n• proyectos.json (mapa)\n• mcp.json (catálogo MCP)\n• maquinas/*.md (fichas)\n• memoria/ + handoffs.md"]
        PROJS["Unidades de Projeto\n(unidades partilhadas por projeto)\n• AGENTS.md em cascata\n• memoria/ + handoffs/\n• unidades satélite @Proyecto"]
        PERSONAL["O meu disco (Pessoal)\n• AGENTS.md\n• memoria/ pessoal\n• silos isolados"]
    end

    subgraph LOCAL["CAMADA 2 · O MOTOR LOCAL · Instalação mínima por PC"]
        direction LR
        CONF["~/.config/agentes/\nmaquina.conf\n(ID máquina + montagem Drive)"]
        AG["harness-jump (Core)<br/>Python 3.9+ · biblioteca padrão · 0 deps<br/>• sincronizar / hook / revisar / validar<br/>• eval / reflexionar / ledger / demo"]
        GWS["gws-cuentas (Opcional · MIT)\nBash\n• 1 conta Google por pasta\n• armadilhas 000 + navegador CDP"]
        GRAF["graphify-global (Opcional)\nBash · sem LLM\n• AST (40 linguagens) + .md fora do Drive\n• grafo global entre projetos"]
        RUTAS["rutas-jump (Opcional · MIT)\nBash + Node\n• atalhos cd-* para cada pasta\n• painel local 127.0.0.1:7777"]
        SKS["skillspector (Opcional)\nPython 3.13 · uv\n• analisa cada skill antes\n  de a instalar ou distribuir"]
        SAU["security-audit (Opcional · MIT)\nskill da Cloudflare · Node 18+\n• auditoria de segurança de um repo\n• fixada e passada pelo guardião"]
    end

    subgraph SHIELDS["CAMADA 3 · ESCUDOS E PONTES · Controlo determinista"]
        direction LR
        FW["Firewall unificada\n• PreToolUse no agy (analisador de Bash em shell.py)\n• execpolicy no Codex (agentes.rules)\n• deny/ask no Claude\n• bloqueia ~/secrets, logins, git push e envio direto"]
        SHIMS["Shims em ~/.local/bin\n• cuenta-shim (gws / gcloud / clasp)\n• codex-shim (MCP por pasta)\n• graphify-shim (bloqueia LLM)\n• figma-puente (agy → Codex/Claude)"]
    end

    subgraph AGENTS["CAMADA 4 · OS OPERADORES · Mesma mente, 3 motores"]
        direction LR
        CLAUDE["Claude Code\n• CLAUDE.md ponteiro\n• memória por ligação simbólica\n• MCP por pasta (--scope local)"]
        CODEX["OpenAI Codex\n• project_root_markers\n• config.toml (256 KiB) + rules\n• MCP ligados por shim"]
        AGY["Antigravity (agy)\n• hook multi-bloco 45K\n• skills selecionadas (quota)\n• firewall PreToolUse"]
    end

    CEREBRO -->|"agentes sincronizar"| AG
    PROJS & PERSONAL <-->|"leitura em cascata + memória viva"| AG
    CONF --> AG
    SKS --> AG
    SAU --> SKS
    AG --> FW
    GWS & GRAF & AG --> SHIMS
    FW & SHIMS --> CLAUDE & CODEX & AGY
```

---

## 3. Ciclo de vida de uma sessão (< 1 segundo ao abrir)

```mermaid
sequenceDiagram
    actor U as Utilizador (em qualquer PC)
    participant A as Agente (Claude / Codex / agy)
    participant H as Hook SessionStart (agentes + gcuenta + grafo)
    participant D as Google Drive (Cerebro + Projeto)
    participant S as Shims e Firewalls

    U->>A: Abre o agente numa pasta de trabalho
    A->>H: Dispara SessionStart (offline, sem latência de rede)
    H->>D: Resolve Projeto + Cascata AGENTS.md + Memória + Handoffs
    H-->>A: Injeta máquina, conta Google, grafo, regras, memória e handoffs
    U->>A: Pede uma tarefa
    A->>S: Tenta executar comando (gws, git, graphify, bash…)
    alt Ação segura e dentro do âmbito
        S-->>A: Seleciona conta Google da pasta / grafo local e executa
    else Ação proibida ou sensível (e-mail sem --draft, ~/secrets, login, git push)
        S-->>A: BLOQUEIA (deny/forbidden) ou PEDE CONFIRMAÇÃO HUMANA
    end
    A->>D: Atualiza memória / handoff / AGENTS.md segundo o protocolo
```

---

## 4. Fronteira estrita: Google Drive vs. Máquina Local

Uma das decisões arquiteturais centrais é **não sujar o Google Drive** com ficheiros executáveis, caches ou
configurações locais de agentes.

```mermaid
flowchart LR
    subgraph DRIVE["NO GOOGLE DRIVE (sincronizado entre máquinas e partilhado)"]
        D1["AGENTS.md (cascata de instruções)"]
        D2["CLAUDE.md (ponteiro '@AGENTS.md')"]
        D3["memoria/MEMORY.md + notas + handoffs/"]
        D4["Cerebro/proyectos.json + mcp.json + maquinas/*.md"]
        D5["_agentes/*.md (documentação alargada)"]
    end

    subgraph LOCAL_ONLY["SÓ EM LOCAL (nunca toca no Drive)"]
        L1["~/.config/agentes/maquina.conf e mcp-codex.tsv"]
        L2["~/.claude/ (settings.json, ligações simbólicas de memória)"]
        L3["~/.codex/ (config.toml, hooks.json, rules/agentes.rules, skills/)"]
        L4["~/.gemini/ (config/hooks.json, mcp_config.json, skills-agy/)"]
        L5["~/.local/share/graphify-global/ (grafos AST de pastas do Drive)"]
        L6["~/.config/gws-<id>, gcloud-<id>, clasp-<id> (segredos e tokens)"]
        L7["~/secrets (bloqueado pela firewall)"]
    end

    DRIVE -. "Lê e sincroniza para local" .-> LOCAL_ONLY
    LOCAL_ONLY -- "PROIBIDO escrever executáveis ou caches no Drive" x--x DRIVE
```

---

## 5. Matriz de paridade Multi-CLI (Claude Code vs. Codex vs. agy)

| Capacidade | Claude Code | OpenAI Codex | Antigravity (`agy`) | Como o harness os iguala |
|---|---|---|---|---|
| **Ficheiro de regras na pasta** | Lê `CLAUDE.md` por omissão (ignora `AGENTS.md` salvo opção) | Lê `AGENTS.md` | Lê `AGENTS.md` (cortado nos **24 KB**) | `CLAUDE.md` é um ponteiro `@AGENTS.md`; `instructionFiles = "claude-md-and-agents-md"` no Claude |
| **Cascata para cima** | Sobe automaticamente por ponteiros | Sobe até `project_root_markers` | **Não sobe sem repositório `git`** | O `codex` usa marcadores `memoria/MEMORY.md`; para o `agy`, o hook injeta toda a cascata em blocos de **45 000 caracteres** |
| **Limite de contexto de regras** | 4 MiB por ficheiro (10K caracteres no hook) | **32 KiB** truncados em silêncio por omissão | **24 000 bytes** por ficheiro; ~48K por mensagem de hook | `agentes` sobe `project_doc_max_bytes` do Codex para **256 KiB** e divide as mensagens em blocos no `agy` |
| **Memória por projeto** | Nativa por pasta (`~/.claude/projects/.../memory`) | Própria (desativável) | Própria isolada | No Claude cria ligação simbólica para `<Proyecto>/memoria/`; no Codex desliga `features.memories = false` e injeta por hook; no `agy` injeta por hook |
| **Catálogo MCP** | Registo por pasta (`--scope local`) | `config.toml` global + flags | `mcp_config.json` global (sem `.agents/` no Drive) | `mcp.json` no cérebro → o Claude regista por caminho; o `codex-shim` liga com `-c`; o `agy` recebe a lista ativa no hook e encurta os nomes (`nombre_agy`) |
| **Skills globais** | Todas as globais + projeto | `~/.codex/skills/` | Quota fixa + exige `name:` no frontmatter | `instalar.py` prepara `~/.local/share/agentes/skills-agy/`, acrescenta os `name:` em falta e exclui plugins incompatíveis; o guardião (`guardian.py`, com o SkillSpector) analisa as novas ou alteradas antes de as distribuir ao Codex e ao agy, e as que não passam ficam de fora; ao Codex chegam por ligações, salvo `security-audit`, que vai copiada (`codex.COPIAS`) e é renovada pela sua impressão digital; instalar ou remover uma (`agentes skill instalar\|quitar`) só o faz o utilizador |
| **Firewall de comandos** | `deny` / `ask` nativo, com as regras do guardião (`agentes skill reglas`) | `execpolicy` (`agentes.rules`) | Hook `PreToolUse` (`cortafuegos.py`) | Regras unificadas em Python; `shell.py` analisa Bash real no `agy` e bloqueia mesmo a correr com permissões relaxadas |

### 5.1 Que agentes monta o kit

- **Nenhum agente é obrigatório, nem sequer o Claude Code:** cada um só recebe configuração se for permitido
  (`agentes|…` em `maquina.conf`; por omissão, os três) e estiver instalado. Decide-o `instalar.aqui(agente, maquina)`:
  o Claude Code, por `claude.binario()`, no `PATH` ou onde o deixam os seus instaladores (`~/.local/bin`,
  `~/.claude/local` e as pastas do npm), porque o temporizador corre com um `PATH` curto; o agy, pelo seu programa no
  `PATH` ou pela sua pasta (`~/.gemini/antigravity-cli`); o Codex, por `codex.real()`, sem contar o seu shim. Usam-no da
  mesma forma `generar.planear()` e `al_dia()` (as regras), `instalar.planear()` (hooks, skills, MCP), a distribuição
  de skills, o registo dos MCP no Claude e o `doctor`. Um que seja permitido mas não esteja presente não recebe nada
  (nem as suas regras: assim não se cria `~/.gemini` nem `~/.codex`), o `doctor` assinala-o como `info`, e a
  sincronização seguinte monta-o quando aparecer. O `doctor` só dá uma falha se não estiver instalado nenhum dos que se
  permitem.
- **As três maneiras do agy:**
  - sem agy;
  - por conta própria: regras (`plantillas/agente-agy.md`), hooks com a firewall, skills selecionadas e servidores MCP
    do catálogo;
  - como executor do Claude (`solo_encargos|agy`, que exige `claude` em `agentes|`): só as suas regras
    (`plantillas/agente-agy-encargos.md`, um bloco curto) e os seus hooks. A firewall recusa-lhe tudo fora das tarefas
    do plugin agy e, dentro delas, as ferramentas MCP. O `doctor` avisa se faltar o plugin (`instalar.plugin_agy()`).
- **figma-puente**, só se o catálogo (`Cerebro/mcp.json`) der o Figma ao Codex ou ao Claude, que são a quem o passa
  (`instalar.figma_por_puente()`). Nesse caso, o ponto do Figma (`plantillas/agente-agy-figma.md`) acrescenta-se às
  regras do agy, e o texto sai igual ao do modelo anterior, numa só peça. Se o catálogo existir mas não se deixar ler,
  fica como estava: uma falha do Drive não muda as regras.
- **Escolhem-se ao instalar:** `agentes init --agentes … --solo-encargos agy --sin-agy …` e as mesmas opções em
  `bootstrap.sh`. Vão para uma `maquina.conf` nova; com uma já existente, não a alteram e avisam. Uma combinação que
  `maquina.conf` recusaria (`maquina.errores_de_agentes()`) não é escrita.
- **O temporizador** (`agentes mantener` de 2 em 2 h) corre no launchd (macOS) ou no systemd de utilizador (Linux). Sem
  nenhum dos dois (`instalar.temporizador_posible()`), o `doctor` avisa: usar cron ou correr `agentes sincronizar` à
  mão.

---

## 6. Inventário de componentes e módulos

### 6.1 Plano de Controlo (`Cerebro/`)

| Ficheiro | Função no sistema |
|---|---|
| `AGENTS.md` | Constituição global do sistema (~16 KB): protocolos de pastas, memória, handoffs, contas Google, grafos e proibições. |
| `proyectos.json` | Registo mestre de unidades, repositórios locais (`locales`), memória delegada (`"@Proyecto"`), `silos` isolados, caminhos preservados e padrões de pastas de trabalho vs. material. |
| `mcp.json` | Catálogo declarativo de servidores MCP com `alcance` por globs (`X/**`, `X`, `*`), `excepto`, `registrar`, `despues` e `nombre_agy`. |
| `maquinas/<id>.md` | Ficha da máquina autogerada + notas manuais de cada computador (caminhos do Drive, contas Google por pasta, agentes permitidos, kits). |
| `handoffs.md` | Índice agregado e autogerado de handoffs abertos nos projetos. |
| `memoria/` | Índice `MEMORY.md` (<17 KB) e notas atómicas sobre o funcionamento do próprio sistema. As notas que só valem numa máquina vão no índice `MEMORY-<id>.md`, que só essa máquina carrega. |

### 6.2 Motor Core (`lib/agentes/` e `bin/`, sem dependências)

| Grupo | Módulos | Responsabilidade |
|---|---|---|
| **Identidade, Superfícies e Mapa** | `maquina.py`, `ficha.py`, `proyectos.py`, `surface.py`, `util.py`, `toml_simple.py` | Deteta a máquina, montagens do Drive (Linux/ChromeOS/macOS NFC-NFD), mapa de projetos, registo declarativo `SurfaceSpec` (`claude`, `codex`, `agy`) e parser TOML sem dependências. |
| **Contexto, Instruções e Atomicidade** | `instrucciones.py`, `contexto.py`, `generar.py`, `hook.py`, `comparar.py`, `runmark.py` | Calcula a cascata de `AGENTS.md`, `ContextTree.layout` compacto, compila regras globais, injeta `sub_agents/`, executa `SessionStart` e garante escritas atómicas + SHA-256 (`tree_fingerprint`). |
| **Memória, Validação e Manutenção** | `memoria.py`, `iniciar.py`, `revisar.py`, `validar.py`, `mantener.py`, `doctor.py`, `versiones.py` | Liga memórias (com `harness_fingerprint`), audita o Drive (`revisar`), valida hooks/skills/scripts/subagentes (`validar.py`), corre tarefas agendadas e cópias de segurança diárias; o `doctor` avisa sobre versões dos CLIs que ainda não foram testadas (`versiones.py`). |
| **Adaptação Multi-CLI, MCP e Onboarding** | `claude.py`, `codex.py`, `instalar.py`, `mcp.py`, `onboarding.py`, `demo.py`, `cli.py`, `actualizar.py`, e `bootstrap.sh` na raiz | Adapta `settings.json`, `config.toml`, skills selecionadas, catálogo MCP, assistente `agentes init`, `agentes demo` (10 verificações offline) e CLI unificada. `bootstrap.sh` é a instalação num só comando: clona ou atualiza o clone (só com avanço rápido, limpo e no seu ramo), corre `agentes init` se faltar `maquina.conf`, `install.sh`, os módulos pedidos, a ficha da máquina se faltar, `sincronizar --ensayo` e, com permissão, `sincronizar`, e `doctor`. Aponta os módulos que instala em `~/.config/agentes/modulos` (ao repeti-lo, volta a instalá-los) e, no fim, o commit instalado em `~/.config/agentes/instalado`. `agentes actualizar` (`actualizar.py`) traz as novidades com um avanço rápido, diz o que muda e volta a correr o novo `bootstrap.sh` do clone; sem novidades e com a última instalação concluída, não faz nada. |
| **Segurança, Rastreabilidade e Harnessing** | `reglas.py`, `cortafuegos.py`, `procesos.py`, `sin_agy.py`, `guardian.py`, `caminos.py`, `shell.py`, `largas.py`, `envguard.py`, `secretos.py`, `ledger.py`, `evaluar.py`, `reflexionar.py` | Parser completo de Bash (`shell.py`), `PreToolUse` + `rules.json`, o percurso de cada caminho para `~/secrets` tal como o sistema o abriria, recusando na dúvida (`caminos.py`), `scrub_env`, ocultação de segredos no que se escreve ou mostra (`secretos.py`), `ledger.jsonl`, `agentes eval` (`None` em falha técnica) e `agentes reflexionar` (*Propose → Probe → Compose* + `EXPERIENCE.md`). O guardião das skills (`guardian.py`): analisa com o SkillSpector cada skill antes de a instalar ou distribuir, e nenhum agente instala skills, plugins nem servidores MCP por conta própria |
| **Pacote** | `__init__.py`, `__main__.py` | `KIT` (o clone, ou a cópia que vai no wheel) e a versão; `python3 -I -m agentes`. |
| **Binários / Shims** | `bin/agentes`, `bin/codex-shim`, `bin/figma-puente` | Ponto de entrada CLI, limpeza de chaves alheias + MCP dinâmico no Codex e ponte para ferramentas externas com ambiente saneado. |

### 6.3 Módulos opcionais do ecossistema

| Módulo | Linguagem | O que acrescenta ao harness | Estado OSS atual |
|---|---|---|---|
| **`gws-cuentas`** | Bash | Multiconta Google automática por pasta (`gws`, `gcloud`, `gsutil`, `bq`, `clasp`), armadilhas `000`, bloqueio de envios de e-mail sem `--draft` e navegador partilhado CDP (`127.0.0.1:9300`). `gcuenta estado` avisa se o gcloud guardar registos em disco, e `gcuenta purgar <id>` apaga o que a máquina guarda de uma conta (só o utilizador). | Incluído em `modules/gws-cuentas/` (MIT), 0 refs pessoais; o repositório separado foi retirado |
| **`graphify-global`** | Bash | Grafos AST (tree-sitter, ~40 linguagens) + estrutura `.md` fora do Drive e sem chamadas LLM; grafo global entre projetos. | Incluído em `modules/graphify-global/`, 0 refs pessoais |
| **`agy-plugin-cc`** | Plugin Claude | Delegação supervisionada do Claude Code → `agy` com contrato de âmbito (`alcance.json`). | Público (`elchamoluso/agy-plugin-cc`) |
| **`rutas-jump`** | Bash + Node (UI pré-compilada) + extensão MV3 | Atalhos `cd-*` gerados a partir das raízes do Drive, que se regeneram sozinhos, painel local em `127.0.0.1:7777` e a extensão do Chrome (painel lateral e botão na web do Google Drive; Dropbox e OneDrive, experimentais), que encontra a cópia local da pasta aberta (`/api/ext/*`, `resolver.js`) e copia o comando do agente. Nunca executa nada. | Incluído em `modules/rutas-jump/` com o seu histórico (`git subtree`), MIT; o repositório separado foi retirado |
| **`skillspector`** | Python 3.13 (uv) | O analisador do guardião: SkillSpector da NVIDIA, com a versão fixada e no seu próprio ambiente, fora do `PATH` (`~/.local/share/agentes/bin/skillspector`). Sem ele não há guardião e `agentes doctor` avisa disso. | Incluído em `modules/skillspector/` (Apache-2.0 o analisador; o módulo, MIT) |
| **`security-audit`** | Skill (Markdown + Node 18+) | A skill de auditoria de segurança da Cloudflare para o Claude Code e o Codex (não para o agy), fixada num commit (`COMMIT`). `install.sh` instala-a com `agentes skill instalar` (corrido pelo utilizador): quarentena, análise e cópia com as ligações resolvidas; o Codex recebe a sua própria cópia. Nunca corre sozinha. | Incluído em `modules/security-audit/` (MIT); a skill não é copiada para o repositório: é descarregada do GitHub no commit fixado |

### 6.4 A identidade: o design system (`design/`)

A marca (Phidi, a aranha saltadora), os tokens (`tokens/harness-jump.json` → CSS por camadas), as fontes (Lexend e
Martian Mono, OFL), os logótipos, favicons, ícones e banners, e os componentes CSS. Tudo nasce de código
(`design/build/`, só a biblioteca padrão e o Chrome para rasterizar) e `tests/test_design.py` verifica que o que é
gerado está em dia. É usado pelo painel do rutas-jump (os tokens, ao compilar o bundle) e pela extensão (uma cópia que
`modules/rutas-jump/marca-extension.sh` coloca).

---

## 7. Auditoria de Saneamento MIT (Concluída nas Fases A–D)

A extração para um repositório próprio removeu as **64 referências pessoais** detetadas na auditoria inicial:

| Categoria | Quantidade original | Transformação aplicada em `harness-jump` (MIT) |
|---|---:|---|
| **1. Regras de negócio em código** | 2 regras (6 linhas) | Extraídas regras específicas de um canal interno de mensagens para `Cerebro/rules.json` configurável (com valores seguros por omissão: `git push`, `gws/gcloud/clasp login`, `gmail ... send`). |
| **2. Autoteste de execpolicy** | 2 linhas | `codex.py` valida `codex execpolicy check` contra uma regra genérica do catálogo (`gws auth login`). |
| **3. Lista de servidores ponte** | 2 linhas | `bin/figma-puente` lê servidores Figma específicos de uma conta a partir da configuração ou da variável `FIGMA_PUENTE_SERVERS`, usando `envguard.scrub_env()`. |
| **4. Configurações e modelos de exemplo** | 28 linhas | Substituídos por `config/proyectos.json` e `templates/brain/` 100% genéricos (`Workspace/ClientA`, `Study`, `Personal`). |
| **5. Comentários, docstrings e testes** | ~30 linhas | Reescritos em terminologia neutra (`ClientA`, `ClientBeta`, `ClientGamma`, `workstation-a`), revistos com uma verificação antes da publicação. |
