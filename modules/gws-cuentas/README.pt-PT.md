# gws-cuentas

*[English](README.md) · [Español](README.es.md) · Português*

Várias contas Google com sessão iniciada **ao mesmo tempo** na mesma máquina, cada uma no seu
próprio espaço. A conta que [`gws`](https://github.com/googleworkspace/cli),
[`gcloud`](https://cloud.google.com/cli) (com `gsutil` e `bq`) e
[`clasp`](https://github.com/google/clasp) usam **é decidida pela pasta** em que trabalhas.

```
~/Drive/SharedDrives/Asociación/…   → admin@asociacion.example
~/Drive/SharedDrives/Estudios/…     → yo@gmail.com
~/dev/asociacion/…                  → admin@asociacion.example
*                                   → admin@empresa.example   # qualquer outra pasta: a conta por omissão
```

Entras numa pasta, executas `gws gmail users getProfile --params '{"userId":"me"}'` e responde a
conta dessa pasta. Não há `login` nem `switch`. Se abrires o
[Claude Code](https://claude.com/claude-code) nessa pasta, um hook diz-lho ao começar a sessão.

É a evolução de [gws-dos-cuentas](https://github.com/elchamoluso/gws-dos-cuentas): passa de duas
contas para N, acrescenta gcloud e clasp, e torna a escolha automática e verificável.

## Porque faz falta

- **gws** não tem multiconta desde a v0.7.0. A única coisa que muda de conta é a variável
  `GOOGLE_WORKSPACE_CLI_CONFIG_DIR`. Além disso:
  - se a pasta estiver vazia, usa **sem avisar** o ADC de `~/.config/gcloud`;
  - carrega qualquer `.env` que encontre ao subir a partir da pasta;
  - escreve as credenciais **antes** de saber com que conta entraste.
- **gcloud** guarda todas as contas num só sítio, com uma ativa global: o login de um projeto
  muda a conta de todos os outros.
- **clasp** guarda os tokens em `~/.clasprc.json`, também global.

## Como funciona

1. **Um espaço por conta e ferramenta** (permissões 700/600):
   - `~/.config/gws-<id>/`, com `client_secret.json`, `credentials.enc` e `.encryption_key`.
   - `~/.config/gcloud-<id>/`, via `CLOUDSDK_CONFIG`, sem registos em disco
     (`CLOUDSDK_CORE_DISABLE_FILE_LOGGING=true`).
   - `~/.config/clasp-<id>/.clasprc.json`, via `clasp_config_auth`.
2. **Um shim** (`bin/cuenta-shim`) instalado em `~/.local/bin` como `gws`, `gcloud`, `gsutil`,
   `bq` e `clasp`. Em cada chamada:
   - resolve a conta: `GCUENTA` se estiver definida; caso contrário, o prefixo mais comprido das
     regras sobre `pwd -P`; se a pasta não tiver regra (`~`, `/tmp`, o scratchpad) e for chamado
     por um agente (Claude Code, Codex ou agy), a da pasta onde abriu a sessão, que é a pasta do
     processo do agente mais próximo na cadeia (`/proc`); caso contrário, a conta por omissão;
   - prepara o ambiente dessa conta e executa o binário real;
   - não escreve nada em stdout.

   Também **bloqueia**:
   - os logins diretos (`gws auth login`, `gcloud auth login`, `gcloud init`, `clasp login`…);
   - `gws auth export --unmasked`;
   - `.env` com variáveis `GOOGLE_*` ou de proxy;
   - os envios de correio quando lançados por um agente (Claude Code, Codex ou agy): `gmail +send`,
     `+reply`, `+reply-all` e `+forward` sem `--draft`, e `gmail users messages send` ou
     `users drafts send`. Com `--draft` ou `--dry-run` passam, e a partir do teu Terminal também.
     Reconhece o agente pelas variáveis que coloca nos seus comandos (`CLAUDECODE`,
     `CODEX_THREAD_ID`, `ANTIGRAVITY_AGENT`) ou, se não estiverem presentes, pela cadeia de
     processos.
3. **Armadilhas.** `~/.config/gws` e `~/.config/gcloud` são ficheiros vazios com modo 000. Se algo
   saltar o shim, falha à vista em vez de usar outra conta em silêncio.
4. **`gcuenta`**, a ferramenta do protocolo:

   | Comando | O que faz |
   |---|---|
   | `gcuenta` | conta da pasta atual e porquê |
   | `gcuenta lista` | contas e regras |
   | `gcuenta estado [--todas]` | verifica ao vivo gws, gcloud e clasp, e avisa se o gcloud guardar registos em disco |
   | `gcuenta login <id> <gws\|gcloud\|clasp>` | login com o navegador dessa conta, **verificando o email antes de guardar** |
   | `gcuenta entrar <id>` | separador para iniciar sessão com essa conta no navegador partilhado |
   | `gcuenta nav <id> …` | [agent-browser](https://github.com/vercel-labs/agent-browser) ligado ao navegador partilhado; `open` acrescenta a conta ao URL |
   | `gcuenta url <id> <url>` | o URL com a conta definida (`authuser` / `login_hint`) |
   | `gcuenta cerrar` | fecha o navegador partilhado |
   | `gcuenta env [id]` | variáveis da conta, para `eval` |
   | `gcuenta hook` | texto para o hook do Claude Code (offline) |
   | `gcuenta doctor` | verifica a instalação |
   | `gcuenta purgar <id> [--ensayo]` | apaga o que a máquina guarda de uma conta: os seus espaços de gws, gcloud e clasp (credenciais, configuração e registos) e o seu estado na cache. Só tu, no teu terminal, escrevendo o seu email; `--ensayo` diz o que apagaria |

5. **Um navegador partilhado.** Um único Chromium (perfil `~/.agent-browser/perfiles/google`)
   mantém a sessão Google de todas as contas e **fica aberto**. O agent-browser **liga-se** a ele
   por CDP (`127.0.0.1:9300`) e nunca o arranca: com as flags de automatização com que o
   agent-browser arranca o Chromium, a Google revoga as sessões. Cada página abre com a conta
   certa (`authuser=<email>`, ou `login_hint` em accounts.google.com). Os logins abrem o
   consentimento aí, não no navegador por omissão do sistema.
6. **Claude Code**:
   - um hook `SessionStart` diz ao Claude que conta se aplica na pasta da sessão;
   - a skill `google-cuentas` explica o protocolo.

## Instalação numa máquina nova

Testado em ChromeOS (Crostini, Debian 13, arm64). Deverá funcionar em qualquer Linux com bash,
python3 e Chromium.

### 1. Ferramentas

```bash
# Básicos + Chromium + Node.js (Debian; em Ubuntu, ver a nota abaixo)
sudo apt-get install -y ca-certificates gnupg curl python3 chromium nodejs npm

# Google Cloud CLI (repositório apt oficial). NÃO executes «gcloud init»: faz-se por conta.
curl -fsSL https://packages.cloud.google.com/apt/doc/apt-key.gpg | sudo gpg --dearmor -o /usr/share/keyrings/cloud.google.gpg
echo "deb [signed-by=/usr/share/keyrings/cloud.google.gpg] https://packages.cloud.google.com/apt cloud-sdk main" \
  | sudo tee /etc/apt/sources.list.d/google-cloud-sdk.list
sudo apt-get update && sudo apt-get install -y google-cloud-cli

# gws: binário estático (musl) da release, verificado, fora do PATH (chamado através do shim).
# O de glibc para x86_64 exige glibc ≥ 2.39 e não arranca em Debian 12 nem Ubuntu 22.04.
V=0.22.5; A=google-workspace-cli-$(uname -m)-unknown-linux-musl.tar.gz
mkdir -p ~/.local/opt/gws/$V && cd "$(mktemp -d)"
curl -fsSLO https://github.com/googleworkspace/cli/releases/download/v$V/$A
curl -fsSLO https://github.com/googleworkspace/cli/releases/download/v$V/$A.sha256
sha256sum -c <(awk -v f="$A" '{print $1"  "f}' $A.sha256) && tar -xzf "$A" ./gws \
  && install -m 755 gws ~/.local/opt/gws/$V/gws && ln -sfn $V ~/.local/opt/gws/actual

# clasp (fora do PATH) e agent-browser
npm i -g --prefix ~/.local/opt/clasp @google/clasp
npm i -g --prefix ~/.local agent-browser     # NÃO faz falta «agent-browser install»: o kit usa o teu Chromium

# Skills para Claude Code (opcional)
npx skills add https://github.com/googleworkspace/cli --skill '*' -g -a claude-code -y
npx skills add vercel-labs/agent-browser -g -a claude-code -y
```

- **Node.js ≥ 20** para o clasp (e ≥ 22 para `npx skills`). O Debian 13 traz a versão 20. Em
  Debian 12 ou Ubuntu, instala uma mais recente com
  [NodeSource](https://github.com/nodesource/distributions) ou nvm.
- **Chromium sem snap.** O kit procura `chromium`, `chromium-browser`, `google-chrome-stable` ou
  `google-chrome`, e descarta os de snap, que não conseguem usar um perfil numa pasta oculta de
  `$HOME`. Em Ubuntu, instala o Google Chrome a partir do seu `.deb` oficial. Para usar outro
  binário: `export GCUENTAS_CHROMIUM=/ruta/al/navegador`.
- **`~/.local/bin` tem de vir à frente no PATH.** Em Debian e Ubuntu, `~/.profile` acrescenta-o ao
  iniciar sessão, mas só se a pasta já existisse. Numa máquina nova, após este passo executa
  `. ~/.profile` (ou abre um novo terminal de login). Depois de `install.sh`, `command -v gcloud`
  tem de devolver `~/.local/bin/gcloud`.

### 2. Kit

É um módulo do harness-jump: o seu `bootstrap.sh` instala-o com `--modulos gws-cuentas`, ou
instala-se manualmente a partir do clone do harness-jump:

```bash
cd ~/dev/harness-jump/modules/gws-cuentas
./install.sh             # da primeira vez cria ~/.config/gws-cuentas/cuentas.conf a partir do exemplo
$EDITOR ~/.config/gws-cuentas/cuentas.conf
./install.sh             # cria espaços, armadilhas, shims, skill e hook
bash tests/resolver.sh && bash tests/shim.sh && bash tests/gcuenta.sh && bash tests/alias.sh
```

A configuração (`config/cuentas.example.conf` tem um exemplo comentado):

```
maquina|<nombre>                     # a credencial OAuth chama-se gws-<nombre> em todas as contas
cuenta|<id>|<email>|<proyecto_gcp>|<workspace|personal>
alias|<id>|<email>                   # opcional: outro endereço da mesma conta, que também serve
defecto|<id>
ruta|<carpeta>|<id>
conectores|<id>                      # opcional
navegador|<perfil>|<puerto>          # opcional: por omissão ~/.agent-browser/perfiles/google e 9300
```

**`alias`, para uma conta que mudou de endereço.** Ao mudar o endereço de uma conta Google, a
Google devolve o novo aos seus próprios clientes (gcloud), mas a um cliente OAuth próprio, como o
do gws e do clasp, continua a devolver o antigo. `gcuenta estado` e `gcuenta login` comparam o
endereço com que se entrou com o da conta, pelo que sem o alias falha sempre uma das duas partes.
Em `cuenta` vai o endereço novo e em `alias`, o antigo (observado a 2026-11-15).

## Protocolo por conta

Para cada conta, por esta ordem.

### 1. Iniciar sessão no navegador partilhado

```bash
gcuenta entrar <id>
```

Abre (ou reutiliza) o Chromium partilhado, **sem automatização**, para a Google não o bloquear
como «navegador não seguro», e abre um separador com o email já preenchido. Inicia sessão com
2FA. Repete para cada conta: ficam todas no mesmo navegador. **Não o feches** enquanto trabalhas
em consolas ou logins; esse navegador só faz falta para isso. Se o fechares (ou reiniciares a
máquina), a Google termina essas sessões e terás de voltar a entrar com `gcuenta entrar <id>` da
próxima vez que precisares de uma consola. As credenciais de gws, gcloud e clasp **não** dependem
do navegador.

### 2. gcloud

```bash
gcuenta login <id> gcloud
```

É o `gcloud init` dessa conta, dentro do seu espaço. `gcloud auth login <email>` rejeita qualquer
outra conta antes de guardar seja o que for.

O gcloud guarda em `<espacio>/logs` cada comando com a sua saída, e aí podem ficar tokens. O shim
desativa-o sempre (`CLOUDSDK_CORE_DISABLE_FILE_LOGGING=true` no gcloud, gsutil e bq, e também no
que imprime `gcuenta env`). Para que um gcloud que não passe pelo shim também não o faça,
desativa-o na conta:

```bash
GCUENTA=<id> gcloud config set core/disable_file_logging true
```

`gcuenta estado` avisa enquanto a conta os tiver ativos.

### 3. Projeto e credencial OAuth na consola

No projeto GCP da conta (existente ou novo):

Todos os `gcloud` desta secção correm com a conta **da pasta em que estiveres**. Coloca-lhes
`GCUENTA=<id>` à frente (ou executa-os a partir de uma pasta dessa conta), senão irão com a conta
por omissão.

1. **APIs**:
   - todas as contas: `GCUENTA=<id> gcloud services enable drive.googleapis.com sheets.googleapis.com gmail.googleapis.com calendar-json.googleapis.com docs.googleapis.com slides.googleapis.com tasks.googleapis.com people.googleapis.com forms.googleapis.com meet.googleapis.com classroom.googleapis.com script.googleapis.com pubsub.googleapis.com workspaceevents.googleapis.com --project <proyecto>`
   - só Workspace: `chat.googleapis.com admin.googleapis.com alertcenter.googleapis.com groupssettings.googleapis.com cloudidentity.googleapis.com licensing.googleapis.com vault.googleapis.com`
2. **Google Auth Platform → Público-alvo**:
   - conta Workspace: **Interno**, se o projeto pertencer a essa organização. Assim não há
     verificação, nem utilizadores de teste, nem validade de 7 dias;
   - conta @gmail.com: **Externo, publicado em produção**. Em modo de testes, o refresh token
     expira ao fim de 7 dias. Aparece um aviso de «aplicação não verificada» que se aceita uma
     vez.
3. **Chat** (só Workspace): a API de Chat exige configurar a ficha da aplicação de Chat, mesmo
   usada com autenticação de utilizador.
4. **Clientes → Criar cliente → Aplicação de ambiente de trabalho**, com o nome
   **`gws-<maquina>`**: o **mesmo nome em todas as contas**, porque identifica a máquina que usa a
   credencial (`gws-portatil-casa`, `gws-macmini-oficina`…), não a conta nem o projeto. Assim, ao
   limpar credenciais, vê-se logo de que máquina é cada uma. Descarrega o JSON na caixa de diálogo
   de criação e guarda-o em `~/.config/gws-<id>/client_secret.json` com modo 600.
5. `gcloud config set project <proyecto>` (a partir de uma pasta dessa conta, ou com
   `GCUENTA=<id>`), e aponta o projeto em `cuentas.conf`.

Podes fazê-lo manualmente ou com o agent-browser: `gcuenta nav <id> open https://console.cloud.google.com/auth/clients?project=<proyecto>`.

### 4. gws e clasp

```bash
gcuenta login <id> gws      # scopes de scopes/workspace.txt ou scopes/personal.txt
gcuenta login <id> clasp    # usa o mesmo cliente gws-<maquina> dessa conta
gcuenta estado --todas
```

- Antes do login do clasp, ativa «Google Apps Script API» em
  https://script.google.com/home/usersettings com essa conta.
- O login do gws é feito numa pasta temporária de preparação e só é copiado para o espaço real se
  o email coincidir com o da conta.

## Uso diário

```bash
cd ~/Drive/SharedDrives/Estudios/curso && gws classroom courses list   # conta pessoal
cd ~/dev/asociacion && gcloud projects list                            # conta da associação
GCUENTA=empresa gws drive files list --params '{"pageSize": 5}'        # outra conta, só este comando
gcuenta                                                                # que conta se aplica aqui?
```

### Claude Code

`install.sh` acrescenta a `~/.claude/settings.json`:

```json
"hooks": { "SessionStart": [ { "hooks": [ { "type": "command", "command": "~/.local/bin/gcuenta hook", "timeout": 10 } ] } ] }
```

- O hook é **offline**: lê a cache que `gcuenta estado` deixa, por isso não atrasa o arranque. Com
  isso, o Claude sabe que conta se aplica sem iniciar sessão, e se alguma coisa precisa de nova
  autenticação.
- As skills do gws funcionam tal como estão, porque chamam `gws`, que é o shim.
- O clasp usa-se por Bash (`clasp push`, `clasp pull`…), e o shim dá-lhe a conta da pasta em cada
  chamada. O servidor MCP do clasp **não** se regista a nível de utilizador: fixa a conta no
  arranque e aceita projetos de qualquer pasta de `$HOME`, pelo que poderia enviar código com a
  conta errada.

## Segurança

- As credenciais não saem do seu espaço: o shim nunca as move nem as imprime.
- `.encryption_key` e `credentials.enc` do gws são copiados **juntos** em cada login.
- A configuração real (emails, caminhos, projetos) vive fora do repositório, em
  `~/.config/gws-cuentas/cuentas.conf`.
- O perfil do navegador partilhado tem sessões Google abertas: trata-o como uma credencial
  (`~/.agent-browser/perfiles`, modo 700).
- Enquanto está aberto, a porta CDP (`127.0.0.1:9300`) permite controlar esse navegador a qualquer
  processo **local**. Numa máquina de um único utilizador é aceitável; fecha-o com
  `gcuenta cerrar` quando não precisares dele.
- O Python corre sempre com `-I` (modo isolado): um `json.py` na pasta do projeto não é
  importado.

## Problemas conhecidos

| Sintoma | Causa e solução |
|---|---|
| Um 403 com o token válido | Falta o scope ou a API no projeto. `gws auth status` mostra os scopes. |
| Após mudar scopes continua o token antigo | `token_cache.json` não distingue scopes. `gcuenta login` apaga-o. |
| `unauthorized_client` / «access blocked» com uma conta @gmail | O cliente é de um projeto com público-alvo Interno. A conta pessoal precisa de um projeto Externo. |
| O login abre no Chrome do ChromeOS | O Crostini exporta `BROWSER=garcon-url-handler`. Usa `gcuenta login`, que abre o URL no perfil da conta. |
| `agent-browser install` falha em arm64 | É esperado. Usa o `chromium` do Debian, que o agent-browser encontra sozinho. |
| A Google diz «este navegador não é seguro» | Inicia sessão com `gcuenta entrar <id>` (Chromium sem automatização). |
| As sessões do navegador desaparecem ao usá-lo com o agent-browser | Não deixes o agent-browser arrancar o Chromium (`--profile`, `--config` com perfil). Usa `gcuenta nav`, que se liga por CDP ao navegador partilhado. |
| As sessões Google perdem-se ao fechar ou reiniciar o Chromium | Acontece no Crostini com o Chromium do Debian: a Google revoga a sessão quando o navegador volta a arrancar. Causa por resolver (desativar as sessões ligadas ao dispositivo, DBSC, não o evitou). Enquanto o navegador fica aberto, as sessões aguentam. Depois de o reiniciar: `gcuenta entrar <id>`. As credenciais das CLI não são afetadas. |
| O clique automático em «Permitir» do consentimento OAuth não faz nada | A Google não aceita cliques automatizados nesse ecrã. Esse clique dá-o a pessoa; o resto (abrir o URL com a conta, verificar o email, guardar) é feito por `gcuenta login`. |
| A consola pede «Confirme a sua identidade» | É a política de reautenticação da organização Workspace. Introduz a palavra-passe no navegador partilhado e repete a ação. |
| `--output` não escreve o ficheiro com respostas JSON | O gws imprime em stdout as respostas JSON mesmo quando se passa `--output`. Redireciona com `> fichero`. Com conteúdo binário (PDF, imagens, exportações) escreve mesmo, também no Drive montado por 9p. |
| `--upload` ou `--output` fora da pasta | O gws exige caminhos sob a pasta atual. Trabalha a partir da pasta do projeto. |
| Uma organização Workspace pede nova autenticação a cada X dias | É a sua política de sessão. `gcuenta estado` deteta-o e `gcuenta login` resolve-o. |

## Desinstalar

```bash
./install.sh --desinstalar   # remove shims, hook e skill; mantém credenciais e armadilhas
```

Para deixar uma conta, primeiro: `gcuenta purgar <id>` apaga o que a máquina guarda dela e diz-te
o que fica por fazer à mão: retirar-lhe o acesso na Google (myaccount.google.com/permissions), a
sua sessão no navegador partilhado e a sua linha na configuração.

## Licença

MIT
