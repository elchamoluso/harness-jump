# Voz

*[English](voice.md) · [Español](voice.es.md) · Português*

harness-jump fala como um colega cuidadoso na secretária ao lado: curto, direto e específico. Diz o que vai acontecer,
nomeia o risco quando existe e sai do caminho.

## Regras

- **Diz o que acontece.** «Copia o comando. Não executa nada.» Não «Lança o teu agente!».
- **Uma frase; duas no máximo.** Uma nota que precise de mais pertence à documentação.
- **Verbos primeiro nos botões,** com maiúscula apenas inicial: «Copiar comando», «Copiar caminho», «Escolher esta
  pasta».
- **Nomeia o risco.** Mostra a flag e diz o que permite: «O agente vai executar comandos sem perguntar.»
- **Sem exagero:** sem pontos de exclamação, sem emojis na interface, sem «mágico», «sem esforço» nem «potencia ao
  máximo». Phidi transmite o sentimento; as palavras mantêm-se calmas.
- **Na segunda pessoa, no presente.** «Cola-o no teu terminal.» Não «O utilizador pode agora colar…».
- **Os erros dizem o que fazer a seguir.** «O servidor local não respondeu. O rutas-jump está a correr?»

## Textos da interface

A extensão é distribuída em inglês, espanhol e português europeu. Estas são as cadeias de referência; as de `_locales`
da extensão partem delas.

| Onde | English | Español | Português (PT) |
|---|---|---|---|
| Botão principal | `Copy command · Continue in Claude Code` | `Copiar comando · Continuar en Claude Code` | `Copiar comando · Continuar no Claude Code` |
| Modos | `New · Continue · Resume` | `Nueva · Continuar · Reanudar` | `Nova · Continuar · Retomar` |
| Copiar | `Copy command` | `Copiar comando` | `Copiar comando` |
| Copiar | `Copy path` | `Copiar ruta` | `Copiar caminho` |
| Toast | `Copied. Paste it in your terminal.` | `Copiado. Pégalo en tu terminal.` | `Copiado. Cole-o no terminal.` |
| Secção | `This folder` | `Esta carpeta` | `Esta pasta` |
| Estado | `Connected to 127.0.0.1:7777` | `Conectado a 127.0.0.1:7777` | `Ligado a 127.0.0.1:7777` |
| Estado | `Finding this folder…` | `Buscando esta carpeta…` | `A procurar esta pasta…` |
| Estado | `Vault locked` | `Bóveda cerrada` | `Cofre bloqueado` |
| Vazio | `The local server is off` | `El servidor local está apagado` | `O servidor local está desligado` |
| Vazio | `Start rutas-jump on this computer and try again.` | `Arranca rutas-jump en este equipo y vuelve a intentarlo.` | `Inicie o rutas-jump neste computador e tente novamente.` |
| Escolher | `Two folders match. Choose one; this browser will remember it.` | `Hay dos carpetas que coinciden. Elige una; este navegador la recordará.` | `Há duas pastas que coincidem. Escolha uma; este navegador vai lembrar-se dela.` |
| Interruptor | `Skip permissions` | `Saltar permisos` | `Ignorar permissões` |
| Aviso | `The agent will run commands without asking. Use it only in folders you trust.` | `El agente ejecutará comandos sin preguntar. Úsalo solo en carpetas de confianza.` | `O agente vai executar comandos sem perguntar. Use-o apenas em pastas de confiança.` |
| Pesquisar | `Search folders` | `Buscar carpetas` | `Pesquisar pastas` |
| Informação | `This folder is deeper than the index goes. Search for it instead.` | `Esta carpeta está más honda de lo que llega el índice. Búscala.` | `Esta pasta está mais funda do que o índice alcança. Pesquise-a.` |

## Palavras

| Usa | Evita |
|---|---|
| copiar | lançar, correr, executar (a extensão nunca executa nada) |
| pasta | diretoria (exceto em código) |
| servidor local | backend, daemon |
| agente, ou o seu nome (Claude Code, Codex, agy) | IA, bot, assistente |
| sessão | conversa, chat |
