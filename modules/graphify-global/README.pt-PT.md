# graphify-global

*[English](README.md) · [Español](README.es.md) · Português*

[graphify](https://github.com/Graphify-Labs/graphify) em **todos** os meus projetos ao mesmo tempo:
repositórios de `~/dev` e pastas do Google Drive. Funciona **sem LLM** e **sem escrever nada dentro
do Drive**.

```
~/dev/<repo>/…                          → grafo en <repo>/graphify-out (ignorado por git)
/mnt/shared/GoogleDrive/…/<carpeta>/…   → grafo en ~/.local/share/graphify-global/<slug>
todos juntos                            → ~/.graphify/global-graph.json
```

Os agentes usam-no sem lho pedires: ao começar a sessão, um hook indica se a pasta tem grafo,
quantos nós tem e como o consultar. No Claude é o hook SessionStart (`grafo hook`); o agy e o Codex
recebem-no dentro do hook do harness-jump. Desde 2026-10-17 **não há avisos antes de cada
ferramenta**: o aviso «MANDATORY: run graphify query» antes de cada Read, Grep ou pesquisa fazia o
modelo dar passos a mais, e no Drive o grafo não cobre PDF nem Google Docs. As regras de utilização
estão nas regras comuns do cérebro (`Cerebro/AGENTS.md`, núcleo do harness-jump).

## Porque não basta usar o graphify tal qual

- **`graphify claude install` atua projeto a projeto.** Escreve o `CLAUDE.md` e o
  `.claude/settings.json` de cada um, e deixa `graphify-out/` dentro da pasta. Numa unidade
  partilhada do Drive, isso é sincronizado e visto por todos os seus membros.
- **A skill `/graphify` ativa-se sozinha** com qualquer pergunta sobre o projeto. Escreve
  `graphify-out/` na pasta atual e extrai os documentos com subagentes LLM, que consomem o teu
  plano.
- **`graphify cluster-only` e `graphify label` chamam `claude -p` por conta própria** se o
  encontrarem no PATH (`llm.generate_community_labels`).
- **`graphify update .` a partir de uma subpasta** reescreve o grafo apenas com essa subpasta.

## Como funciona

1. **O graphify** vive no seu venv, `~/.venvs/graphify`, com a versão fixada em `VERSION` e
   instalado apenas a partir de wheels. Inclui o extra `sql`, que é análise local.
2. **O shim** `bin/graphify-shim` instala-se como `~/.local/bin/graphify` e vem à frente no PATH.
   Em cada chamada:
   - Escolhe o projeto pelo caminho do comando, pela pasta atual ou pela pasta da sessão do agente.
     Para o Claude Code, a pasta da sessão é `CLAUDE_PROJECT_DIR`; para o Codex e o agy, a do seu
     processo, lida em `/proc`, como no gws-cuentas. Ganha o prefixo registado mais comprido.
   - Exporta o seu `GRAPHIFY_OUT` absoluto, para que `graphify query` funcione a partir de qualquer
     subpasta.
   - Faz com que `update` trabalhe sempre sobre a raiz do projeto.
   - Retira ao graphify o acesso a qualquer LLM: tira `claude` do PATH e apaga as chaves. Além
     disso, rejeita `label`, `add`, `provider`, `extract` sem `--code-only`, `cluster-only` sem
     `--no-label`, `prs --triage` e os `install`/`uninstall` do graphify.
   - Só deixa construir (`update`, `extract`, `watch`) dentro de projetos registados. Fora deles,
     um `extract` a partir de `~` indexaria a pasta pessoal inteira.
   - Não deixa escrever sob o Google Drive fora de um projeto registado.
   - `hook-guard` (o que os hooks PreToolUse usavam) continua a existir, mas já não é instalado.
3. **`grafo`** (`bin/grafo`) mantém o registo de projetos e constrói e atualiza os grafos com
   `graphify update`: o código com tree-sitter e a estrutura dos `.md`, **sem LLM**. Nos
   repositórios, também:
   - instala os hooks de git do graphify (reconstroem a cada commit);
   - remove o seu merge driver;
   - ignora `graphify-out/` em `.git/info/exclude`.

   Depois junta cada grafo no global e alimenta o hook SessionStart. Se um grafo tiver mais de 24 h,
   atualiza-o em segundo plano ao abrir sessão.
4. **O Claude Code** recebe o hook SessionStart em `~/.claude/settings.json`. O bloco de regras que
   antes ia em `~/.claude/CLAUDE.md` é removido: essas regras estão nas do cérebro.

## O que entra no grafo

- **Entra:**
  - o código (cerca de 40 linguagens);
  - os JSON de configuração;
  - a estrutura dos `.md`/`.mdx`: páginas, títulos, ligações, wikilinks e menções a código.
- **Não entra**, porque faria falta um LLM:
  - PDF;
  - Google Docs, Sheets e Slides;
  - `.docx`, `.txt` e `.html`;
  - imagens e áudio.
- Nas pastas `drive` excluem-se ainda os ficheiros multimédia, os binários e os JSON de ruído
  (lista em `lib/grafos.sh`).

## Instalação

```bash
./install.sh                    # da primeira vez cria ~/.config/graphify-global/proyectos.conf
grafo añadir ~/dev/mi-repo      # ou edita proyectos.conf (ver config/proyectos.example.conf)
./install.sh                    # venv, shim, grafo, hook SessionStart e ~/.bashrc
grafo construir todos
```

`install.sh` pode repetir-se sem receio. Deixa cópias `.bak-graphify-global` de `settings.json` e
`CLAUDE.md`, e `.bashrc.graphify-global.bak`, com o que existia antes da primeira instalação.

## Utilização

```bash
grafo lista                     # projetos, nós e antiguidade de cada grafo
grafo actualizar                # o projeto da pasta atual (ou: <slug…> | todos)
grafo construir <slug>          # refaz o grafo; nos repositórios, também os hooks de git
grafo añadir <ruta> [slug]      # regista uma pasta: repo se for a raiz de um repo git; senão, drive
grafo quitar <slug>             # remove-o do registo (projeto arquivado ou pasta apagada)
grafo cual [ruta]               # que projeto se aplica e onde está o seu grafo
grafo doctor                    # verifica a instalação

graphify query "<pregunta>"     # sem LLM, a partir de qualquer subpasta do projeto
graphify explain "<concepto>"
graphify path "<A>" "<B>"
graphify query "<pregunta>" --graph ~/.graphify/global-graph.json   # entre projetos
```

`grafo quitar` retira o projeto do registo (as suas linhas `proyecto`, `avisos` e `excluir`) e do
grafo global, e nos repositórios remove os hooks de git que `grafo construir` colocou. Não apaga
nada: o seu grafo e a configuração anteriores ficam em
`~/.cache/graphify-global/quitados/<slug>-<fecha>/`. Funciona mesmo que a pasta já não exista.

## Configuração

`~/.config/graphify-global/proyectos.conf` tem uma diretiva por linha:

```
proyecto|<slug>|<ruta>|<repo|drive>
avisos|<slug>|<completo|busqueda|ninguno>   # por omissão: repo=completo, drive=busqueda
excluir|<slug>|<patrón>                     # sintaxe .gitignore
refresco|<horas>                            # atualização ao abrir sessão (omissão 24; 0 = nunca)
```

`avisos` decide quando o hook avisa:
- `completo`: antes de pesquisar e antes de ler código ou `.md`. É o que o graphify faz.
- `busqueda`: só antes de um grep. É o razoável em pastas de documentos, onde ler `.md` é o
  trabalho normal.

## Testes

```bash
bash tests/resolver.sh && bash tests/shim.sh && bash tests/hook.sh   # com um graphify falso
bash tests/integracion.sh    # de ponta a ponta com o graphify real, numa sandbox
```

## Desinstalar

`./install.sh --desinstalar` remove o shim, `grafo`, os hooks, o bloco de `CLAUDE.md` e a linha de
`.bashrc`. Estas coisas removem-se à mão:
- os grafos: `~/.local/share/graphify-global`, `~/.graphify` e `<repo>/graphify-out`;
- os hooks de git de cada repositório: `~/.venvs/graphify/bin/graphify hook uninstall` dentro de
  cada um;
- o venv.
