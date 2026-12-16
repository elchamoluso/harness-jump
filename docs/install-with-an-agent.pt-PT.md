# Instala o harness-jump com um agente

*[English](install-with-an-agent.md) · [Español](install-with-an-agent.es.md) · Português*

> Para qualquer agente de programação com terminal: Claude Code, Codex, Gemini CLI, OpenCode… Quem quer o harness-jump
> diz-lhe: *«Descarrega com curl https://harness-jump.dev/pt/install.md para uma pasta temporária, lê-o todo e
> segue-o; entrevista-me antes de mudares alguma coisa».* Usa o `curl`, não um leitor web: um leitor resume, e aqui
> conta cada linha.

Vais instalar o harness-jump nesta máquina para a pessoa com quem trabalhas, à medida do seu sistema e das ferramentas
que usa. O harness-jump dá ao Claude Code, ao Codex e ao agy as mesmas regras, a mesma memória e as mesmas proteções a
partir de uma só pasta, o cérebro: `Cerebro/`. Lê esta página toda antes de executares o que quer que seja.

## 0. As tuas regras

- Fala na língua da pessoa. Não mudes nada até a pessoa dizer que sim ao plano do passo 3. Até lá, limita-te a ver:
  um `git fetch` não faz mal, porque não muda nenhum ficheiro com que trabalhe.
- Pergunta em rondas de duas a quatro perguntas. Com cada uma, dá a tua recomendação e o que muda com cada resposta.
- Nunca leias `~/secrets` nem nenhum ficheiro de credenciais, nunca mostres um token e nunca inicies sessão em vez da
  pessoa: os logins ficam a cargo dela.
- Se uma barreira te travar (uma permissão que não te deram, o guardião do kit, uma firewall, a tua própria sandbox),
  não a contornes. Dá à pessoa o comando exato para o correr numa janela de terminal sua, e continua quando te disser
  que já está.
- Não apagues nada. O que tiver de sair é posto de parte numa pasta chamada `harness-jump-old-<date>`, e a pessoa
  apaga-a quando quiser.
- Não faças push, não publiques nem instales nada que não esteja no plano que a pessoa aprovou.
- Cada comando teu pode correr numa shell nova: não contes com uma variável de um comando anterior, e escreve os
  caminhos com `$HOME` ou por extenso, porque entre aspas o `~` não é expandido.

## 1. Primeiro, vê sem mudar nada

Corre isto e guarda as respostas: resolvem quase todas as perguntas.

```bash
[ -n "$ZSH_VERSION" ] && setopt null_glob; [ -n "$BASH_VERSION" ] && shopt -s nullglob
uname -srm; sw_vers 2>/dev/null; head -3 /etc/os-release 2>/dev/null
grep -qi microsoft /proc/version 2>/dev/null && echo WSL; ls -d /mnt/chromeos 2>/dev/null && echo ChromeOS
clt=yes; [ "$(uname)" = Darwin ] && ! xcode-select -p >/dev/null 2>&1 && clt=no && echo "no command line tools"
echo "$SHELL"; echo "$PATH"; bash --version | head -1
for c in git python3 node npm uv gh brew claude codex agy agentes gws gcloud clasp; do printf '%-8s ' "$c"; command -v "$c" || echo "not found"; done
for c in python3 node claude codex agy; do p=$(command -v "$c") || continue; [ "$clt$p" = no/usr/bin/python3 ] || echo "$c: $("$c" --version 2>&1 | head -1)"; done
command -v launchctl >/dev/null && echo launchd; systemctl --user is-system-running 2>/dev/null
printf 'mount: %s\n' ~/Library/CloudStorage/*/* /mnt/chromeos/GoogleDrive/* /mnt/shared/GoogleDrive/*
printf 'brain: %s\n' ~/Library/CloudStorage/*/*/Cerebro /mnt/chromeos/GoogleDrive/*/Cerebro /mnt/shared/GoogleDrive/*/Cerebro
ls -ld ~/dev/harness-jump ~/.config/agentes ~/.claude/CLAUDE.md ~/.claude/settings.json ~/.gemini/AGENTS.md ~/.codex/AGENTS.md ~/.codex/config.toml 2>/dev/null
cat ~/.config/agentes/maquina.conf ~/.config/agentes/modulos 2>/dev/null
test -e ~/secrets && echo "~/secrets exists: never read it"; true
```

A partir daí, descobre:
- **O sistema.** macOS, Linux ou ChromeOS (Linux no Crostini). O Windows em si não é suportado: aí, usa o WSL2, que
  não foi testado. Num macOS sem as ferramentas de linha de comandos, o `git` e o `python3` só abrem um aviso para as
  instalar: é a pessoa que as instala com `xcode-select --install`. O temporizador do kit precisa do launchd (macOS) ou
  do systemd do utilizador (Linux). Sem nenhum dos dois o kit funciona na mesma, mas as regras dos agentes só são
  atualizadas quando alguém corre `agentes sincronizar`.
- **O que está instalado.** São precisos o Python 3.9 ou mais recente, o git e o bash. O Node 20 ou mais recente só é
  preciso para o rutas-jump (e o Node 18 para o security-audit), e o uv só para o skillspector. Dos agentes, basta
  um, seja qual for. O kit foi testado com o Claude Code 2.1, o Codex 0.163 e o agy 1.5: outras versões funcionam, e o
  doctor do kit avisa. Propõe atualizá-las, e não o faças sem o sim da pessoa.
- **Onde estão os seus projetos.** O Google Drive para computador monta no macOS em
  `~/Library/CloudStorage/GoogleDrive-<account>/`, com duas pastas lá dentro que têm o nome na língua do sistema: em
  português, «O meu disco» e «Discos partilhados». No ChromeOS é `/mnt/chromeos/GoogleDrive`, depois de partilhar o
  Google Drive com o Linux na app Ficheiros. Qualquer outra pasta também serve, sincronizada por outro serviço ou só
  local: as suas subpastas são os projetos. As linhas `brain:` mostram os `Cerebro/` que há nas montagens.
- **Uma instalação anterior.** A sua `maquina.conf` e o seu ficheiro `modulos`, as últimas linhas do que viste, já
  respondem a boa parte da entrevista. Se existir `~/dev/harness-jump`, vê se pode ser atualizada:

  ```bash
  git -C ~/dev/harness-jump status --short --branch
  git -C ~/dev/harness-jump fetch --quiet origin main && git -C ~/dev/harness-jump merge-base --is-ancestor HEAD FETCH_HEAD && echo "can fast-forward" || echo "cannot fast-forward"
  ```

  Um clone com alterações próprias, noutro ramo ou com um histórico que se separou do do GitHub não pode ser
  simplesmente atualizado: vais propor começar do zero (passo 4).
- **O PATH.** O `~/.local/bin` tem de estar nele, antes da pasta de qualquer `codex`: o kit põe aí o seu invólucro do
  Codex.
- **Aquilo em que a instalação mexe:**
  - as regras globais dos agentes: `~/.claude/CLAUDE.md`, onde o kit só escreve um bloco entre as suas próprias
    marcas, `~/.gemini/AGENTS.md` e `~/.codex/AGENTS.md`. Da primeira vez que substitui um destes dois escrito à mão,
    deixa uma cópia ao lado, terminada em `.antes-agentes`. Se um desses ficheiros for uma ligação para uma pasta na
    nuvem, avisa a pessoa: o kit não escreve através dela;
  - as suas definições e os seus hooks: `~/.claude/settings.json`, `~/.gemini/config/`, `~/.codex/config.toml`,
    `~/.codex/hooks.json`, `~/.codex/rules/` e `~/.codex/.agentes-*.json`;
  - as skills do cérebro, na pasta de skills de cada agente;
  - o clone `~/dev/harness-jump`, `~/.config/agentes/`, ligações em `~/.local/bin/`, um temporizador,
    `~/.cache/agentes/`, `~/.local/share/agentes/` (uma cópia diária do cérebro, de que se guardam as 30 últimas),
    ligações de memória em `~/.claude/projects/` e os registos de MCP do Claude Code em cada pasta de projeto;
  - no cérebro, a ficha desta máquina, `Cerebro/maquinas/<id>.md`;
  - com o rutas-jump, um bloco em `~/.zshrc` ou `~/.bashrc`.

## 2. A entrevista: só o que não conseguiste ver

Se o passo 1 encontrou uma `maquina.conf` anterior, propõe os mesmos valores e pergunta só pelo que é novo ou falta.

**Primeira ronda: o cérebro e os agentes.**

1. **Onde vivem os projetos e o cérebro** (`--drive <folder>`): uma pasta cujas subpastas são os projetos, com o
   cérebro na sua `Cerebro/`. O instalador encontra o Google Drive sozinho quando as suas duas pastas têm os nomes em
   inglês; com várias contas, dá-lhe a montagem da que tem o cérebro. Quando têm os nomes noutra língua, dá-lhe a
   própria pasta dos discos partilhados, e acrescenta `mydrive|<path>` no passo 4. Sem discos partilhados, o habitual
   nas contas pessoais da Google, dá-lhe a pasta d'O meu disco; sem Google Drive, qualquer pasta. Se ainda não houver
   `Cerebro/` lá dentro, `--brain-template` cria um a partir do modelo, e nunca substitui um ficheiro.
2. **Os agentes.** Nenhum dos três é obrigatório, nem sequer o Claude Code, mas é preciso pelo menos um: os que
   estiverem instalados ficam. Se a pessoa quiser o Claude Code e não o tiver, dá-lhe o instalador da Anthropic
   (`curl -fsSL https://claude.ai/install.sh | bash`, ou `brew install --cask claude-code`), diz-lhe que corra
   `claude` uma vez para iniciar a sessão, e espera. Se quiser o Codex e não o tiver, dá-lhe
   `npm i -g @openai/codex --prefix ~/.local/opt/codex` (precisa do Node), e o seu próprio login. O agy, o
   Antigravity CLI da Google, entra de uma de três maneiras:
   - sem agy: `--agentes claude,codex`, ou `--agentes claude`;
   - o agy por conta própria, com as suas regras, os seus hooks, as suas skills e os seus servidores MCP: o habitual
     quando está instalado;
   - o agy como executor do Claude: `--solo-encargos agy`. O agy só trabalha nas tarefas que o Claude lhe passa pelo
     plugin agy, e o Claude planeia e revê. Recomenda-o se a pessoa quiser que o Claude supervisione cada passo do agy.

   O kit só configura um agente quando está instalado, por isso permitir um que só será instalado mais tarde não custa
   nada.
3. **Só se o agy entrar: os projetos em que nunca deve tocar** (clientes, dados pessoais, RGPD):
   `--sin-agy "ClientA,Client B"`, com os nomes que o mapa de projetos do cérebro usa (por omissão, os das pastas). O
   kit encontra as suas pastas e os seus repositórios por esse mapa, `Cerebro/proyectos.json`, e se não o conseguir
   ler, a firewall do agy recusa tudo. O kit não tem uma lista assim para o Claude Code nem para o Codex.

**Segunda ronda: o resto.**

4. **Os módulos** (`--modulos`). Recomenda só os que se adequam ao seu sistema:

   | Módulo | O que faz | Precisa de |
   |---|---|---|
   | `rutas-jump` | Atalhos `cd-*` para cada pasta de projeto, um painel local em 127.0.0.1:7777 e uma extensão do Chrome | Node 20 ou mais recente |
   | `skillspector` | O analisador com que o guardião do kit verifica cada skill antes de a dar a um agente | uv |
   | `security-audit` | Uma skill de auditoria de segurança para o Claude Code e o Codex; vai depois do `skillspector` | Node 18 ou mais recente; o terminal da própria pessoa, porque aos agentes é recusada |
   | `gws-cuentas` | A conta Google certa para cada pasta, com `gws`, `gcloud` e `clasp` | Linux ou ChromeOS, bash 4 ou mais recente |
   | `graphify-global` | Grafos do código dos seus projetos, sem chamadas a um LLM e guardados fora do Drive | Linux ou ChromeOS, bash 4 ou mais recente, graphify |

   Com o `rutas-jump`, pergunta à pessoa se abre as pastas dos seus projetos no site do Google Drive, no Chrome ou
   noutro navegador Chromium, como o Edge, o Brave ou o de um Chromebook (o Dropbox e o OneDrive também, como
   experimentais). Se sim, recomenda-lhe a sua extensão, «Phidi · harness-jump», gratuita na
   [Chrome Web Store](https://chromewebstore.google.com/detail/jgcebcpemnbojnlnakmfjkchjpnhahed): na pasta que tem
   aberta, copia o comando que abre o seu agente na cópia local, e só fala com o rutas-jump, no próprio computador. Se
   a quiser, vai no plano, e a pessoa adiciona-a ao navegador no fim, porque a loja pede o seu clique.

5. **O nome da máquina** (`--maquina`). Se mudar em relação a uma instalação anterior, a ficha antiga fica em
   `Cerebro/maquinas/`: propõe passar as suas notas escritas à mão para a nova. **E se esta máquina mantém as pastas
   partilhadas** (`mantenedora|si`). De 2 em 2 horas, a mantenedora cria um rascunho de `AGENTS.md`, que enumera até
   25 nomes de ficheiros da pasta, e um ponteiro `CLAUDE.md` em cada pasta de trabalho nova, além do índice de
   handoffs do cérebro. Com uma só máquina, essa; com várias, só uma. Num projeto com pastas privadas, como as fotos
   da família, `"agents_md": "solo-raiz"` na sua entrada de `Cerebro/proyectos.json` deixa os rascunhos na raiz.
6. **Só com o Codex.** Com um `python3` anterior ao 3.11, o kit não consegue gerir o `config.toml` do Codex: o Codex
   recebe as suas regras, os seus hooks, as suas regras de comandos e as suas skills, mas não a cadeia de ficheiros
   `AGENTS.md` desde a raiz do projeto, nem os servidores MCP, nem as suas memórias próprias desligadas, e as suas
   regras vão dizer o contrário. Recomenda instalar um Python mais recente que o `python3` encontre primeiro, antes do
   passo 4: `brew install python`, o instalador do python.org ou o pacote da sua distribuição de Linux. E se usar o
   Codex sobre uma montagem do Google Drive em Linux, a sua sandbox de escrita pode não arrancar aí:
   `sandbox_codex|apagar` desliga-a, e ficam de guarda as regras e os hooks do kit.
7. **Só se `~/.claude/CLAUDE.md` for uma ligação para uma pasta na nuvem:** o kit não escreve aí, porque esse ficheiro
   é lido por outras máquinas. As suas regras vão para um ficheiro local, `reglas_claude|~/.claude/harness-jump.md`, e
   esse `CLAUDE.md` tem de o importar com uma linha `@~/.claude/harness-jump.md`, que acrescentas no passo 4 com o
   sim da pessoa.
8. **Os servidores MCP do Claude** do catálogo do cérebro: o temporizador regista-os sozinho em cada pasta de projeto
   ou, com `mcp_claude|manual`, só diz à pessoa quais deve registar.

As suas outras ferramentas (Cursor, Gemini CLI, OpenCode…) não são geridas, mas as que leem `AGENTS.md` recebem as
mesmas regras de projeto dos mesmos ficheiros.

## 3. O plano, e o sim da pessoa

Descarrega o instalador para uma pasta temporária:

```bash
tmp=$(mktemp -d); echo "$tmp"
curl -fsSL https://harness-jump.dev/install.sh -o "$tmp/bootstrap.sh" ||
  curl -fsSL https://raw.githubusercontent.com/elchamoluso/harness-jump/main/bootstrap.sh -o "$tmp/bootstrap.sh"
```

Lê-o, e corre o seu ensaio com as opções que escolheste, com a pasta que o `echo` mostrou no lugar de `<tmp>`:

```bash
bash "<tmp>/bootstrap.sh" --ensayo --drive "$HOME/Projects" --brain-template --maquina laptop --agentes claude,codex --modulos rutas-jump
```

- Numa máquina sem o kit, o ensaio não consegue verificar muito: enquanto não clona o kit, não conhece os nomes dos
  agentes (`claude`, `agy`, `codex`) nem os módulos. Verifica-os tu com esta página.
- Se fores começar do zero (passo 4), o ensaio descreveria a instalação antiga. Corre-o como se a máquina fosse nova:
  põe à frente `AGENTES_MAQUINA_CONF="$HOME/.config/agentes-preview/maquina.conf"` e acrescenta
  `--dir "$HOME/dev/harness-jump-preview"`. Nenhum dos dois caminhos existe, e nenhum vai na instalação a sério.

Mostra à pessoa:
- os comandos exatos;
- as linhas que `~/.config/agentes/maquina.conf` vai ter. O `agentes init` escreve `maquina|`, `drive|`,
  `compartidas|` e `mydrive|` (só onde não são os valores por omissão), `dev|~/dev`, `mantenedora|no`, e uma linha por
  cada `--agentes`, `--solo-encargos` e `--sin-agy` que for dado. Depois vêm as que vais mudar ou acrescentar no
  passo 4;
- o que disse o ensaio, e o que vais copiar.

Diz-lhe também:
- que a instalação escreve a ficha desta máquina no cérebro e, se o seu `CLAUDE.md` estiver numa pasta na nuvem, a
  linha que o importa;
- que um `~/.gemini/AGENTS.md` ou um `~/.codex/AGENTS.md` escrito à mão é substituído, com uma cópia ao lado;
- que, depois do primeiro `agentes sincronizar`, o temporizador aplica o cérebro aos seus agentes de 2 em 2 horas e
  ao iniciar sessão, sem voltar a perguntar;
- que, se quiser a extensão do rutas-jump, a adiciona ao navegador no fim, a partir da loja;
- que os blocos de regras próprios do kit e as suas mensagens estão em espanhol, por agora.

Espera por um sim claro.

## 4. Instala

1. **Copia** aquilo em que se vai mexer, para uma pasta que só a pessoa pode ler, e toma nota do caminho que mostra:

   ```bash
   d=~/harness-jump-before-$(date +%Y%m%d-%H%M); mkdir -p "$d" && chmod 700 "$d" && cd ~
   for p in .bashrc .zshrc .claude/CLAUDE.md .claude/harness-jump.md .claude/settings.json .gemini/AGENTS.md .gemini/config/hooks.json .gemini/config/mcp_config.json .gemini/config/skills.json .codex/AGENTS.md .codex/config.toml .codex/hooks.json .codex/rules .config/agentes .config/agy-plugin .local/bin/agentes .local/bin/codex .local/bin/figma-puente .config/systemd/user/agentes-mantener.service .config/systemd/user/agentes-mantener.timer Library/LaunchAgents/com.harness-jump.mantener.plist Library/LaunchAgents/com.agentes-global.mantener.plist; do
     if [ -e "$p" ] || [ -L "$p" ]; then echo "$p" >> "$d/existed.txt"; else echo "$p" >> "$d/new.txt"; fi
   done
   [ ! -s "$d/existed.txt" ] || tar -cf "$d/before.tar" $(cat "$d/existed.txt")
   [ ! -L .claude/CLAUDE.md ] || cat .claude/CLAUDE.md > "$d/CLAUDE.md-content"
   echo "$d"
   ```

   O tar guarda uma ligação como ligação: `CLAUDE.md-content` guarda o que diz um `CLAUDE.md` que está numa pasta na
   nuvem.
2. **Só se for para começar do zero** (um clone anterior que não pode ser atualizado, ou porque a pessoa o pede), para
   o temporizador, impede que volte ao iniciar sessão e põe de parte o clone e as definições do kit. Não mexas nos
   logins dos agentes, em `~/.config/gws*`, `~/.config/gcloud`, `~/.config/gh*` nem em `~/secrets`.

   ```bash
   o=~/harness-jump-old-$(date +%Y%m%d-%H%M%S); mkdir -p "$o"
   systemctl --user disable --now agentes-mantener.timer 2>/dev/null                    # Linux
   for l in com.harness-jump.mantener com.agentes-global.mantener; do                  # macOS
     launchctl bootout gui/$(id -u)/$l 2>/dev/null; [ ! -e ~/Library/LaunchAgents/$l.plist ] || mv ~/Library/LaunchAgents/$l.plist "$o/"
   done
   mv ~/dev/harness-jump "$o/harness-jump"; mv ~/.config/agentes "$o/agentes"; echo "$o"
   ```

3. **Corre o instalador** com as opções combinadas, os módulos do ficheiro `modulos` antigo que ficam, e
   `--sin-sincronizar`:

   ```bash
   bash "<tmp>/bootstrap.sh" --sin-sincronizar --drive "$HOME/Projects" --brain-template --maquina laptop --agentes claude,codex --modulos rutas-jump
   ```

   `--sin-sincronizar` deixa para o passo seguinte tudo o que o `agentes sincronizar` faz: as regras dos agentes, os
   seus hooks e as suas regras «deny», o invólucro do Codex e as suas regras de comandos, e o temporizador. Por isso o
   doctor que fecha a instalação mostra `✗` em tudo isso, e num `CLAUDE.md` que está numa pasta na nuvem: é o
   esperado. Sem essa opção, além disso, pode parar para perguntar num terminal a que não consegues responder. Deixa
   de fora o `security-audit`: é a pessoa que o instala (passo 7). Se o instalador disser que `~/.local/bin` não está
   no seu PATH, usa `~/.local/bin/agentes` até que esteja, e propõe acrescentar `export PATH="$HOME/.local/bin:$PATH"`
   ao fim de `~/.zshrc` ou de `~/.bashrc`: ao fim, para que fique também antes da pasta do Codex.
4. **Completa a configuração, e depois revê-a e aplica-a.** Em `~/.config/agentes/maquina.conf` cada chave vai uma
   só vez: muda a linha que o `init` escreveu (`mantenedora|no`, por exemplo), ou acrescenta-a. Mostra à pessoa cada
   linha.
   - De uma instalação anterior, as linhas da `maquina.conf` antiga que continuem a valer (compara-a com a nova com
     `diff`), como `mydrive|`, `reglas_claude|` e as linhas `unidad|`.
   - O que as opções não cobrem: `mydrive|` para um O meu disco com o nome noutra língua, `cerebro|` para um cérebro
     noutro sítio, `mantenedora|si`, `reglas_claude|`, `mcp_claude|manual`, `sandbox_codex|apagar` e, no macOS,
     `unidad|<Name>|<path>` por cada disco partilhado montado com outra conta.
   - O rutas-jump, de uma instalação anterior: copia `custom-aliases.sh` e `commands.local.json` do
     `modules/rutas-jump/` do clone antigo. Traz o seu `rutas.config.sh` só se for da pessoa: compara-o com o
     `rutas.config.example.sh` que está ao lado. Se for o exemplo sem alterações, ou se as pastas das suas linhas
     `RUTAS_ROOT_*` não existirem nesta máquina, deixa-o: as suas raízes substituiriam a base nova, e a pessoa ficaria
     sem atalhos. Os atalhos cobrem a pasta do `--drive`; para O meu disco ou os discos de outra conta, acrescenta
     linhas `RUTAS_ROOT_<n>`, com a base entre elas, porque, a partir do momento em que há uma raiz, a base sozinha já
     não conta. Depois, corre `bash ~/dev/harness-jump/modules/rutas-jump/install.sh --yes --reiniciar`.
   - Um cérebro criado a partir do modelo, ou um que nunca foi adaptado, traz exemplos para ajustar com a pessoa aos
     seus projetos reais: `Cerebro/AGENTS.md` (genérico e em inglês: propõe traduzi-lo e torná-lo seu), o mapa de
     projetos `Cerebro/proyectos.json` (com «Study» e «Workspace»), o catálogo de MCP `Cerebro/mcp.json` (com
     servidores em example.invalid), as regras de comandos `Cerebro/rules.json` e a ficha de exemplo de
     `Cerebro/maquinas/`.
   - Se `~/.claude/CLAUDE.md` estiver numa pasta na nuvem: com o sim da pessoa, acrescenta-lhe a linha
     `@~/.claude/harness-jump.md`.
   - Corre `agentes maquina --escribir`, e escreve nas notas escritas à mão da ficha, em poucas linhas e no lugar da
     sua linha de exemplo, o que se decidiu: os agentes e como entra o agy, os módulos, e a razão de cada linha
     especial de `maquina.conf`. Essas notas vão para as regras de todos os agentes: não ponhas lá mais nada.
   - Corre `agentes sincronizar --diff` e mostra à pessoa o texto que mudaria nas regras de cada agente. Aplica-o com
     `agentes sincronizar` quando ela concordar.

## 5. Verifica

```bash
agentes doctor
command -v agentes codex
cd "<a folder of each drive or account>" && agentes
echo '{"cwd": "<project folder>"}' | agentes hook claude >/dev/null; echo "claude hook: $?"
echo '{"cwd": "<project folder>"}' | agentes hook codex >/dev/null; echo "codex hook: $?"
echo '{"workspacePaths": ["<project folder>"]}' | agentes hook agy >/dev/null; echo "agy hook: $?"
agentes puerta agy "<a folder of a project in sin_agy>"; echo "agy gate: $?"
launchctl print gui/$(id -u)/com.harness-jump.mantener >/dev/null && echo "timer ok"    # macOS
systemctl --user list-timers agentes-mantener.timer                                       # Linux
curl -fsS http://127.0.0.1:7777/health                                                    # rutas-jump
```

- O `agentes doctor` não pode mostrar nenhum `✗`. Explica cada `⚠` por palavras simples, com o seu remédio.
- Corre `agentes` numa pasta de cada disco ou conta: se faltar uma linha `unidad|`, aí aparece sem projeto.
- Verifica só os hooks dos agentes que a pessoa tem. Com o Codex, `command -v codex` tem de responder
  `~/.local/bin/codex`.
- Com `sin_agy`, a porta tem de responder 1 nesses projetos, e 0 nos outros.
- O painel do rutas-jump arranca quando a pessoa corre `rutas-jump` num terminal novo: verifica o `/health` depois.

## 6. O caminho de volta

Escreve `UNDO.md` na pasta da cópia, na língua da pessoa e com os caminhos reais:
- para o temporizador e impede que volte: no Linux, `systemctl --user disable --now agentes-mantener.timer`; no
  macOS, `launchctl bootout gui/<uid>/com.harness-jump.mantener`, e tira
  `~/Library/LaunchAgents/com.harness-jump.mantener.plist` dessa pasta;
- tira cada módulo com `bash ~/dev/harness-jump/modules/<module>/install.sh --desinstalar`. O rutas-jump não o tem:
  tira o seu bloco, entre `# >>> rutas-jump >>>` e `# <<< rutas-jump <<<`, do ficheiro da shell;
- `bash ~/dev/harness-jump/install.sh --desinstalar` tira a ligação `agentes`;
- `tar -xf <backup>/before.tar -C ~` repõe os ficheiros que existiam antes. `CLAUDE.md-content` é o que dizia um
  `CLAUDE.md` que está numa pasta na nuvem: repõe-o, ou tira a linha que importa as regras;
- o que fica, para tirar à mão se a pessoa quiser: os ficheiros da lista `new.txt`, as cópias `.antes-agentes`, as
  skills do cérebro nas pastas de skills dos agentes, `~/.codex/.agentes-*.json`, `~/.cache/agentes/`,
  `~/.local/share/agentes/`, as ligações de memória de `~/.claude/projects/`, os servidores MCP registados no Claude
  Code (`claude mcp remove <name>`, nas suas pastas), o clone e o cérebro;
- se começaste do zero, como voltar à instalação anterior: tudo o que está acima, e depois repõe o clone antigo, a
  pasta `agentes` antiga e o ficheiro do temporizador antigo a partir de `harness-jump-old-<date>`, e volta a carregar
  esse temporizador (`launchctl bootstrap gui/<uid> <plist>`, ou `systemctl --user enable --now agentes-mantener.timer`).

## 7. O relatório final

Um só relatório, na língua da pessoa: o que fizeste, o que falhou, o que não verificaste e o que fica a seu cargo:
- os seus logins: o Claude Code, e o Codex e o agy se os usar;
- uma sessão nova de cada agente, porque as regras e os hooks são carregados quando a sessão começa;
- com o Codex: `/hooks` dentro do Codex, para confiar uma vez no hook do kit (o Codex volta a perguntar sempre que ele
  muda);
- numa janela de terminal sua, fora de qualquer agente, porque uma linha que começa por `!` no Claude Code continua a
  correr como o Claude, e o guardião do kit recusa-a: o `security-audit`
  (`bash ~/dev/harness-jump/bootstrap.sh --modulos security-audit --sin-sincronizar`), qualquer comando
  `agentes skill …` e, para o agy como executor do Claude, o plugin agy, seguido de `/agy:setup` numa sessão nova do
  Claude Code:

  ```bash
  claude plugin marketplace add elchamoluso/agy-plugin-cc
  claude plugin install agy@agy-marketplace --scope user
  ```

- o rutas-jump: `rutas-help` e `rutas-jump` num terminal novo;
- com a extensão, se a quis: a ligação para a
  [Chrome Web Store](https://chromewebstore.google.com/detail/jgcebcpemnbojnlnakmfjkchjpnhahed) e o seu botão
  «Adicionar ao Chrome». Com o `rutas-jump` a correr, o painel lateral da extensão, que se abre a partir do seu ícone
  na barra de ferramentas, diz «Ligado a 127.0.0.1:7777» (em alguns Chromebooks, `localhost:7777`). Se não a quis, só
  onde está, para mais tarde. Para experimentar alterações, carrega expandida a pasta
  `~/dev/harness-jump/modules/rutas-jump/extension/` em vez disso;
- a partir de agora, o temporizador leva sozinho as alterações do cérebro aos seus agentes;
- `UNDO.md`, a cópia e a pasta `harness-jump-old-<date>`: é a pessoa que os apaga quando tudo funcionar.
