# <img src="../../design/assets/logo/symbol.svg" width="32" height="32" alt=""> rutas-jump

*[English](README.md) · [Español](README.es.md) · Português*

**Salta para qualquer pasta do teu Google Drive (ou de onde quiseres) a partir do terminal — sem
memorizar caminhos — e explora-as num dashboard web local.**

> Módulo opcional do [harness-jump](../../README.pt-PT.md): vive em `modules/rutas-jump/`, instala-se a partir daí
> e não depende do resto do harness.

O `rutas-jump` analisa uma ou várias **raízes** (por ex., O meu disco, Unidades partilhadas e pastas da tua
home) e gera atalhos de terminal (`cd-proyectos`, `cd-sd-cliente`, `cd-home-dev`, …) automaticamente.
Quando crias, moves ou mudas o nome de pastas, os atalhos regeneram-se sozinhos. Inclui um **dashboard web
local** que agrupa cada raiz na sua secção, para veres a árvore completa, copiares caminhos e comandos e
pesquisares num instante.

Pensado para quem trabalha com um Drive grande e não quer memorizar comandos que ainda por cima mudam
sempre que reorganiza as pastas — e para quem não se sente à vontade a navegar por pastas à mão
no terminal.

> Multiplataforma: **ChromeOS (Crostini) · macOS · Linux**. **Runtime sem dependências**: só `bash`
> e, para o dashboard, `node` — o bundle da UI vem **pré-compilado e versionado** no repositório.
> (Só precisas de `npm` para *desenvolver* a UI; vê [Desenvolver a UI](#-desenvolver-a-ui).)

---

## ✨ O que faz

- **Atalhos `cd-*` autogerados** — um alias por pasta de nível 1 e 2 da tua pasta base.
  `cd-drive` leva-te à raiz; `cd-proyectos-cliente` a `proyectos/cliente`.
- **Regeneram-se sozinhos** — ao criares, moveres ou mudares o nome de pastas, o botão **🔄 Actualizar** do dashboard,
  `rutas-refresh` (ou um cron) atualiza os atalhos. Nunca memorizas um caminho que vai mudar.
- **Dashboard web local** — UI em **Adobe React Spectrum**. Cada **raiz** (O meu disco · Unidades
  partilhadas · Home) é um **nó de primeiro nível** da árvore, com o respetivo alias (`cd-drive`/`cd-sd`/…)
  e botões *Copiar ruta* / *cd*, que se expande para a sua árvore de pastas. ⭐ Favoritos, pesquisa
  instantânea, tema claro/escuro e cor de destaque configurável. Um único HTML autocontido e offline.
- **Lançadores por CLI** — a barra lateral são as tuas CLIs (Claude Code, agy, codex…). Escolhes como
  arranca na faixa superior e cada pasta dá-te **um único comando copiável**:
  `cd '<ruta>' && claude -c`. Definem-se em `launchers.json`, sem recompilar nada. Nenhuma é obrigatória: a que não
  está instalada neste computador aparece a cinzento, sem comando para copiar, e o dashboard abre com a primeira que
  está.
- **Diretório de comandos** — secções de comandos copiáveis (Claude Code, git, etc.), totalmente
  configuráveis por ti.
- **Configurável** — a tua pasta base, a porta e o título num único ficheiro; com a marca do harness-jump ou com o teu
  emoji e a tua cor.
- **Extensão do Chrome** — o mesmo a partir do site do Google Drive: na página de uma pasta, um painel lateral e um
  botão copiam o comando que abre o teu agente na respetiva cópia local. Dropbox e OneDrive como experimentais. Vê
  [A extensão do Chrome](#-a-extensão-do-chrome).

---

## 🚀 Instalação

```bash
git clone https://github.com/elchamoluso/harness-jump.git
cd harness-jump/modules/rutas-jump
bash install.sh
```

O instalador:
1. Deteta a tua pasta base (o teu Google Drive, se o encontrar) ou pergunta-ta.
2. Escreve o teu `rutas.config.sh`. Se já o tiveres, só muda o que lhe passares (`--base`, `--port`,
   `--title`, `--emoji`, `--accent`): as tuas raízes, lançadores, cofre e comentários ficam como estão.
3. Gera os atalhos ao analisar essa pasta.
4. Configura o teu `~/.bashrc` ou `~/.zshrc` para os carregar em cada terminal novo.

Abre um terminal novo e experimenta:

```bash
rutas-help     # lista todos os atalhos cd-*
cd-drive       # salta para a raiz da tua pasta base
rutas-jump      # abre o dashboard no navegador
```

### Instalação não interativa

```bash
bash install.sh --base "$HOME/Projects" --yes
```

Opções: `--base DIR · --port N · --title T · --emoji E · --accent "#RRGGBB" · --yes · --no-shell · --reiniciar`.
Com `--reiniciar`, se o servidor do dashboard estiver a correr, reinicia-o com o código novo (não o arranca se
estiver parado). É passado pelo `bootstrap.sh` do harness-jump ao instalar e ao atualizar (`agentes actualizar`).

---

## ⚙️ Configuração

Tudo vive em `rutas.config.sh` (cria-o o `install.sh`; é teu, está no `.gitignore`). É lido como o
lê o bash, com as suas aspas e `$HOME`, mas sem executar mais nada: uma atribuição por linha.

```sh
# Multirraiz: uma linha por raiz  →  RUTAS_ROOT_N="etiqueta|path|prefixo|maxdepth|filtro"
#   prefixo vazio = O meu disco (alias cd-*, var $DRIVE) · "sd"/"home" = cd-sd-*/cd-home-* e $DRIVE_SD/$DRIVE_HOME
#   filtro: "" (todo o nível 1) | "whitelist:dev,secrets" (só essas pastas)
RUTAS_ROOT_1="My Drive|/mnt/chromeos/GoogleDrive/MyDrive||40|"
RUTAS_ROOT_2="Unidades Compartidas|/mnt/chromeos/GoogleDrive/SharedDrives|sd|6|"
RUTAS_ROOT_3="Linux (home)|$HOME|home|2|whitelist:dev"

RUTAS_BASE="$HOME"      # retrocompat.: raiz única se NÃO houver nenhum RUTAS_ROOT_*
RUTAS_START_DIR=""      # dir de arranque do terminal (vazio = $HOME)
RUTAS_PORT="7777"       # porta do dashboard
RUTAS_TITLE="Rutas"     # título do painel
RUTAS_EMOJI=""          # vazio = o símbolo do harness-jump; um emoji substitui-o (também no favicon)
RUTAS_ACCENT=""         # vazio = o turquesa da marca; ou a tua cor, p. ex. "#7c3aed"
```

Depois de o editares, recarrega com `rutas-refresh` ou abre um terminal novo.

O painel usa a marca do harness-jump (o design system de `design/`, na raiz do repositório): o símbolo do Phidi na
barra lateral e como favicon, o seu turquesa, os seus neutros e os tipos de letra Lexend e Martian Mono, tudo dentro do
bundle. `🗂️` e `#0070f3`, os valores que o instalador escrevia antes por omissão, contam como «sem personalização».

### Atalhos pessoais

Copia `custom-aliases.example.sh` para `custom-aliases.sh` (ignorado pelo git) e coloca os teus atalhos curtos. São
carregados **depois** dos autogerados, pelo que podes encurtar nomes compridos. Usa sempre
`$DRIVE/...` para funcionar em qualquer máquina:

```sh
alias cd-cli='cd "$DRIVE/proyectos/cliente-importante/entregables"'
```

### Adicionar secções de comandos ao dashboard

Edita `commands.json`. Cada objeto em `categories` é uma **secção** do dashboard. Adiciona a tua:

```json
{
  "name": "Mis comandos",
  "icon": "🔧",
  "commands": [
    { "cmd": "docker compose up -d", "desc": "Levanta los servicios en segundo plano." }
  ]
}
```

Executa `rutas-jump` (ou `rutas-jump-build`) para refletir a alteração.

### Adicionar uma CLI à barra lateral

Edita `launchers.json`. Cada CLI tem os seus `modos` (exclusivos, vão logo a seguir ao binário e
podem ser um subcomando) e os seus `toggles` (cumulativos):

```json
{
  "id": "midcli", "name": "mi-cli", "icon": "🔧", "bin": "mi-cli",
  "modos":   [ { "id": "nueva", "label": "Nueva", "args": "" } ],
  "toggles": [ { "id": "yolo", "label": "Sin confirmar", "args": "--yes", "warn": true } ]
}
```

Verifica as opções no `--help` do binário: **não são intercambiáveis entre CLIs** (no codex,
`-c` é `--config`, não «continuar»). O que estiver marcado com `"warn": true` não é memorizado entre recarregamentos.

O Claude Code, o agy e o codex aparecem com o respetivo logótipo em vez do emoji: isso é definido pelo campo `"logo"`
(`claudecode`, `antigravity` ou `codex`), em `launchers.json` e nas secções de `commands.json`.
Uma CLI sem `logo`, ou com um que o bundle não traga, aparece com o emoji de `"icon"`. Os logótipos estão
em `src/logos/` e entram no bundle ao compilá-lo.

O dashboard verifica se cada CLI está instalada: o seu `bin` no `PATH` ou nas pastas onde costumam ser instaladas
(`~/.local/bin`, `~/bin`, Homebrew, `~/.npm-global/bin`, nvm, Bun e Volta), porque o servidor corre sob o launchd ou o
systemd com um `PATH` curto. Um `bin` com o caminho completo é verificado aí mesmo. Um `<bin>-shim` não conta, e a
lista opcional `buscar` diz onde mais procurar (o codex usa-a para o binário verdadeiro que está por trás do shim do
harness-jump). Cada entrada tem de ser um ficheiro executável e pode começar por `~` ou por uma `$VARIABLE`, como
`$AGENTES_CODEX_PREFIJO`; se a variável não tiver valor, essa entrada não é verificada. Uma CLI que não está instalada
aparece a cinzento: podes escolhê-la, mas não tem comando para copiar. Se a tua está noutro sítio, põe o caminho
completo em `bin` ou acrescenta a pasta ao `PATH` do servidor (`EnvironmentVariables` no plist, `Environment=` na
unidade do systemd).

### Secções de comandos próprias de uma máquina

O que só faça sentido **neste** computador vai em `commands.local.json` (mesmo formato,
está no `.gitignore`). O gerador junta-o a seguir a `commands.json`, para que o repositório continue
genérico e cada ambiente adicione o que é seu sem sujar o projeto.

### CLIs e lançadores próprios de uma máquina

- `RUTAS_CLIS="claude"`: a barra lateral mostra apenas essas CLIs de `launchers.json` (ids separados
  por vírgulas; vazio = todas).
- `RUTAS_LANZADOR_<PREFIJO>`: uma raiz que se abre com um invólucro teu, não com `cd && claude`.
  Com `RUTAS_ROOT_5="Cliente Acme|/ruta/a/Acme|acme|6|"` e `RUTAS_LANZADOR_ACME="mi-lanzador acme"`,
  o 📋 das suas pastas copia:

  ```
  mi-lanzador acme 'subcarpeta/relativa' -c
  ```

  Sem `cd` e só com o Claude Code: as outras CLIs aparecem aí a cinzento. Também não leva os toggles marcados com `warn`, porque o lançador traz
  as suas próprias confirmações. O invólucro tem de aceitar `[subcarpeta] [argumentos de claude…]`.

### Ambientes que cifram as suas credenciais

Se a máquina guarda os tokens num cofre — por exemplo com
`llave`, que os cifra numa pen USB com PIN e os
decifra para RAM — define o âmbito em `RUTAS_LLAVE_AMBITO` (em `rutas.config.sh`). A partir daí o
dashboard **adapta-se sozinho**:

- Uma nota no topo com o estado real do cofre: aberto, fechado, sem pen USB, ou com
  credenciais **sem cifrar** no disco.
- Enquanto o âmbito não estiver aberto, o comando que copias chega com o desbloqueio à frente —
  as CLIs leem os seus tokens **ao arrancar**, não depois:

  ```
  llave unlock personal && cd '/ruta/al/proyecto' && claude -c
  ```

  Se o desbloqueio falhar, o `&&` corta a sequência e a CLI não arranca às cegas sem credenciais.

Com `RUTAS_LLAVE_AMBITO` vazio (o valor por omissão) não aparece nenhuma nota nem nenhum prefixo:
é um dashboard de caminhos normal. O PIN é sempre digitado no teu terminal; a aplicação nunca o pede,
não executa nada e não toca nos teus segredos: para saber o estado, apenas verifica **se existem** os
ficheiros do manifesto, nunca o seu conteúdo.

---

## 🖥️ O dashboard

| Comando | Ação |
|---|---|
| `rutas-jump` | Regenera, serve e abre o dashboard no navegador |
| `rutas-jump-stop` | Para o servidor |
| `rutas-jump-reiniciar` | Se estiver a correr, reinicia-o com o código novo, através do seu gestor (a unidade, o LaunchAgent ou o modo nohup); se estiver parado, não o arranca |
| `rutas-jump-build` | Só regenera o HTML (sem servir) — **apenas node** |
| `rutas-jump-rebuild` | Recompila o bundle React Spectrum a partir de `src/` — **só para desenvolver a UI (requer npm)** |

É servido em `http://localhost:7777`, **apenas em loopback** (127.0.0.1), e não há forma de o abrir à
rede: não tem autenticação nem TLS. Usa HTTP em vez de `file://` porque o navegador do anfitrião do
ChromeOS não consegue abrir ficheiros do contentor Linux; no macOS/Linux funciona da mesma forma. `localhost`
é além disso um *secure context*, que é o que a área de transferência precisa. Requer `node`.

Cada carregamento da página regenera o dashboard, pelo que **recarregar = pastas em dia**. O botão
**🔄 Actualizar** da barra lateral regenera também os aliases `cd-*` (`regenerate-rutas.sh`) e recarrega.
Os terminais já abertos apanham os aliases novos com `rutas-refresh`.

Se existir uma unidade `rutas-jump.service` (systemd de utilizador), é **ela** que gere o servidor e
`rutas-jump`/`rutas-jump-stop` fazem `systemctl --user start|stop`. No macOS, um LaunchAgent
`~/Library/LaunchAgents/com.rutas-jump.plist` (`launchctl`) faz o mesmo. Sem nenhum dos dois, volta ao modo
`nohup`+`pkill` de sempre.

### A API da extensão do Chrome

O servidor tem ainda uma API para a extensão do Chrome do rutas-jump (`extension/`), que leva o painel ao
Google Drive, Dropbox e OneDrive. Só responde ao que pede uma extensão do Chrome com permissão para 127.0.0.1: o Chrome
coloca-lhes `Sec-Fetch-Site: none` e `Sec-Fetch-Mode: cors`, e nenhum site consegue pôr nem falsificar esses cabeçalhos.
Nem o painel nem qualquer site chegam lá, e não envia cabeçalhos CORS.

| Rota | O que faz |
|---|---|
| `GET /api/ext/datos` | Regenera (via rápida) e devolve `datos.json`: os mesmos dados que o painel |
| `GET /api/ext/resolver?url=…&titulo=…&miga=…` | A pasta do índice que está aberta nessa página (uma `miga` por elemento do trilho de navegação) |
| `GET /api/ext/llave` | O estado do cofre, tal como `/api/llave` |
| `POST /api/ext/actualizar` | Aliases e painel em dia, tal como o botão «Actualizar» (com o cabeçalho `X-Rutas: 1`) |

O `resolver.js` procura a pasta por esta ordem: o ID do Google Drive (no macOS, o Drive guarda-o em cada pasta e o
`xattr` lê-o), o caminho do URL (Dropbox, OneDrive e SharePoint) ou o do trilho de navegação, e o nome do separador. Só
devolve pastas do índice. A nuvem de cada raiz vem do seu caminho ou de `RUTAS_NUBE_<PREFIJO>`
(`rutas.config.example.sh`).

### Servidor permanente no macOS (opcional)

Para que o servidor arranque sozinho ao iniciar sessão, cria `~/Library/LaunchAgents/com.rutas-jump.plist`
com este conteúdo. Substitui `/ruta/a/node` pelo caminho do teu `node` (`command -v node`; com Homebrew em Apple
Silicon costuma ser `/opt/homebrew/bin/node`) e `/ruta/a/rutas-jump` pelo do repositório:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key><string>com.rutas-jump</string>
  <key>ProgramArguments</key>
  <array>
    <string>/ruta/a/node</string>
    <string>/ruta/a/rutas-jump/serve-dashboard.js</string>
  </array>
  <key>WorkingDirectory</key><string>/ruta/a/rutas-jump</string>
  <key>RunAtLoad</key><true/>
  <!-- Tal como Restart=on-failure: com a porta ocupada o servidor sai com 0 e não deve voltar a tentar -->
  <key>KeepAlive</key><dict><key>SuccessfulExit</key><false/></dict>
  <key>StandardOutPath</key><string>/ruta/a/rutas-jump/.serve.log</string>
  <key>StandardErrorPath</key><string>/ruta/a/rutas-jump/.serve.log</string>
</dict>
</plist>
```

Carrega-o com `launchctl bootstrap gui/$(id -u) ~/Library/LaunchAgents/com.rutas-jump.plist`. A partir daí,
`rutas-jump` e `rutas-jump-stop` usam-no sozinhos.

- Se as tuas raízes estiverem no Google Drive, o macOS pede permissão para que o `node` leia os seus ficheiros. Sem ela,
  a regeneração fica à espera e, ao atingir o limite de tempo, serve a última versão.
- Depois de atualizares `serve-dashboard.js`, reinicia-o: `launchctl kickstart -k gui/$(id -u)/com.rutas-jump`.

---

## 🧩 A extensão do Chrome

A extensão «Phidi · harness-jump» (`extension/`, Manifest V3) leva o dashboard ao site da tua nuvem. Na página de
uma pasta do Google Drive, procura a respetiva cópia local no índice do rutas-jump e dá-te o comando que abre o teu
agente aí, com a CLI, o modo e os modificadores de sempre:

- **Um painel lateral** (o ícone da extensão): «Esta pasta», com o seu caminho e como foi encontrada; «Pesquisar»,
  «Favoritos» e «Comandos», tal como no dashboard; o estado do servidor e do cofre. Os agentes que não estão
  instalados, ou que não têm comando nessa raiz, aparecem a cinzento.
- **Um botão na página**, em baixo à direita (a 88 px da margem, para não tapar a barra lateral do Drive): recolhido,
  mostra apenas o Phidi (com um ponto âmbar se o comando não pedir permissão), e abre ao passar o rato por cima ou ao lá
  chegar com o teclado; num ecrã tátil fica sempre aberto. Copia o comando com um clique e, se levar um modificador que
  não pede permissão, diz isso por palavras. «⋯» abre o painel. Arrasta-se pelo Phidi, e um clique no Phidi (ou Enter,
  ou as setas) leva-o para outro canto; ao abrir-se, cresce para dentro do ecrã. Se não houver comando para copiar, o
  botão diz porquê e abre o painel. Desliga-se nas opções.

A pasta é encontrada pelo ID do Google Drive no macOS (exata) e, onde não existe (ChromeOS), pelo trilho de navegação
da página ou pelo nome. Se várias pastas encaixarem, escolhes tu e a extensão recorda a escolha nesse navegador. Uma
unidade partilhada que o Google Drive monta com um número («Equipa (1)») é encontrada pelo nome que a Web mostra,
«Equipa». Se a pasta não estiver no índice (mais funda do que o `maxdepth` da respetiva raiz, ou fora das tuas raízes),
avisa-te e propõe-te pesquisá-la.

**Instalá-la:**

1. Arranca o rutas-jump (`rutas-jump`): a extensão fala com ele.
2. Instala-a a partir da [Chrome Web Store](https://chromewebstore.google.com/detail/jgcebcpemnbojnlnakmfjkchjpnhahed).
   Para experimentar alterações do teu clone, carrega-a expandida em vez disso (sem npm): `chrome://extensions` →
   «Modo de programador» → «Carregar expandida» → a pasta `modules/rutas-jump/extension/`. Fica só com uma das duas,
   ou terás dois painéis iguais.
3. Se o teu rutas-jump não estiver na porta 7777, define-a nas opções da extensão («Testar» verifica a ligação).
4. O Dropbox e o OneDrive ativam-se nas opções: o Chrome pede-te permissão para ler esse site.

Depois de uma atualização (a da loja chega sozinha; a expandida, com ↻ em `chrome://extensions`), recarrega também os
separadores do Drive que tenhas abertos: o botão volta com eles. Até lá, a versão anterior sai sozinha.

Tem o mesmo ID em todos os computadores (a `key` do seu manifest), pelo que mantém as tuas definições mesmo que a
carregues a partir de outra pasta. **Privacidade:** só fala com o rutas-jump em 127.0.0.1 e não envia nada para fora do
computador. Nunca executa nada: copia o comando para a área de transferência quando clicas. Os modificadores com aviso
(como `--dangerously-skip-permissions`) ficam na memória do navegador e voltam ao valor por omissão ao fechá-lo.

`python3 empaquetar-extension.py` deixa o zip para a Chrome Web Store em `dist/` (sem a `key`, que a loja não
aceita). Instalada a partir da loja, é ela que atribui o ID, e o rutas-jump aceita-a na mesma. O que se preenche na loja
está em [`tienda/ficha.md`](tienda/ficha.md), e a respetiva política de privacidade em
[`tienda/privacy.md`](tienda/privacy.md). As notas para agentes estão em `extension/AGENTS.md`.

---

## 🎨 Desenvolver a UI

A interface do dashboard é uma aplicação **React + Adobe React Spectrum** em `src/`. É compilada com
**esbuild** num único bundle autocontido `ui/dashboard.bundle.js` (todo o CSS do Spectrum vai
inline; zero CDN, 100 % offline). **Esse bundle fica versionado no repositório**: por isso o uso normal só
precisa de `node` — `generate-dashboard.js` limita-se a injetar o bundle do repositório + os dados da
análise (`window.DATA`) em `dashboard.template.html`.

```bash
npm install        # uma só vez (traz react + @adobe/react-spectrum + esbuild)
npm run build      # recompila ui/dashboard.bundle.js   (ou: rutas-jump-rebuild)
npm run build:watch  # compilação incremental enquanto editas src/
```

Depois de mexeres em `src/`, **recompila e faz commit de `ui/dashboard.bundle.js`** — editar `src/` sem recompilar
não muda nada (o dashboard usa o bundle do repositório). Nunca edites `dashboard.html` (gerado) nem
`ui/dashboard.bundle.js` (compilado) à mão.

---

## 🔄 Manter atualizado automaticamente (opcional)

Adiciona ao teu `crontab -e` (Linux/ChromeOS) para regenerar a cada 30 minutos:

```cron
*/30 * * * * /bin/bash "/ruta/a/harness-jump/modules/rutas-jump/regenerate-rutas.sh" >/dev/null 2>&1
```

Sem cron (no macOS, por exemplo), basta o botão **🔄 Actualizar** do dashboard ou
`rutas-refresh` sempre que reorganizares pastas.

---

## 🧭 Notas por plataforma

- **ChromeOS (Crostini):** base habitual `/mnt/chromeos/GoogleDrive/MyDrive`. O dashboard abre-se no
  Chromium **do contentor** via `localhost`. Para o teres como aplicação com janela própria e ícone
  no lançador: uma unidade `systemd --user` que mantenha o servidor de pé e um `.desktop` que
  espere pelo `/health` e abra `chromium --app=http://localhost:7777`. Uma PWA instalada a partir do
  Chrome do anfitrião **não** serve: se o contentor estiver desligado, essa janela não o arranca.
- **macOS:** base habitual `~/Library/CloudStorage/GoogleDrive-<cuenta>/<Mi unidad>` (o nome da
  raiz depende da língua do sistema). O `install.sh` deteta-a automaticamente.
- **Linux:** qualquer pasta ou um Drive montado com rclone/insync.

---

## 📁 Estrutura do projeto

```
install.sh              # Instalador multiplataforma
loader.sh               # Ponto de entrada (carregado pelo teu shell rc)
regenerate-rutas.sh     # Analisa a base → gera os aliases cd-*
rutas.lib.sh            # Funções (rutas-jump, rutas-help, rutas-refresh…)
config.js               # Leitor partilhado de rutas.config.sh com regras de bash (Node, runtime sem npm)
generate-dashboard.js   # Injeta dados + bundle em dashboard.html (Node, runtime sem npm)
serve-dashboard.js      # Serve o dashboard por HTTP e a API da extensão (Node, runtime sem npm)
resolver.js             # Da pasta aberta no Google Drive, Dropbox ou OneDrive para a do índice (para a extensão)
extension/              # A extensão do Chrome (MV3): painel lateral, botão na página, opções e línguas
marca-extension.sh      # Copia a marca de design/ para extension/ (--comprobar: verifica se está em dia)
tienda/                 # A ficha da Chrome Web Store e a política de privacidade da extensão
empaquetar-extension.py # O zip da extensão para a Chrome Web Store, em dist/
dashboard.template.html # Shell mínimo: #root + marcadores /*__DATA__*/ e /*__BUNDLE__*/
src/                    # UI React + React Spectrum (edita-a aqui)
src/logos/              # Os logótipos das CLIs (Lobe Icons, MIT) incluídos no bundle
build.js                # esbuild: src/ → ui/dashboard.bundle.js (build-time, npm)
ui/dashboard.bundle.js  # Bundle pré-compilado e VERSIONADO (o que é realmente servido)
package.json            # Dependências build-time (react, @adobe/react-spectrum, esbuild)
commands.json           # Secções de comandos copiáveis (edita-o)
launchers.json          # As CLIs da barra lateral e os respetivos modificadores (edita-o)
rutas.config.example.sh # Modelo de configuração
custom-aliases.example.sh # Modelo de atalhos pessoais
AGENTS.md               # Notas para agentes de IA
VERSION                 # Versão do módulo
tests/         # Uma suite por área (bash, sem rede e sem tocar no teu $HOME); ejecutar.sh corre-as todas, e a CI também
```

Os testes, a partir da raiz do harness (todas as suites, ou apenas uma):

```bash
bash modules/rutas-jump/tests/ejecutar.sh
bash modules/rutas-jump/tests/alias.sh
```

---

## 📝 Licença

[MIT](LICENSE) · Feito por **Jesús Ferreira** ([@elchamoluso](https://github.com/elchamoluso)).

Os logótipos do Claude Code, do Codex e do agy (Antigravity) são do [Lobe Icons](https://github.com/lobehub/lobe-icons)
(MIT, `src/logos/LICENSE`). As marcas pertencem à Anthropic, à OpenAI e à Google: aqui servem apenas para identificar
cada CLI e não indicam que nenhuma dessas empresas apoie este projeto.

O bundle inclui os tipos de letra Lexend e Martian Mono, com licença SIL Open Font License 1.1: os respetivos textos
estão em `design/assets/fonts/`.
