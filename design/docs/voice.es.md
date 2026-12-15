# Voz

*[English](voice.md) · Español · [Português](voice.pt-PT.md)*

harness-jump habla como un compañero cuidadoso de la mesa de al lado: breve, llano y concreto. Dice qué va a pasar,
señala el riesgo cuando lo hay y se quita de en medio.

## Reglas

- **Di qué pasa.** «Copia el comando. No ejecuta nada.» No «¡Lanza tu agente!».
- **Una frase; dos como mucho.** Una nota que necesite más pertenece a la documentación.
- **Verbos primero en los botones,** con mayúscula solo inicial: «Copiar comando», «Copiar ruta», «Elegir esta
  carpeta».
- **Nombra el riesgo.** Muestra el flag y di qué permite: «El agente ejecutará comandos sin preguntar.»
- **Sin bombo:** sin signos de exclamación, sin emojis en la interfaz, sin «mágico», «sin fisuras» ni «potencia al
  máximo». Phidi transmite el tono emocional; las palabras siguen tranquilas.
- **De tú, en presente.** «Pégalo en tu terminal.» No «El usuario puede ahora pegar…».
- **Los errores dicen qué hacer después.** «El servidor local no respondió. ¿Está en marcha rutas-jump?»

## Textos de la interfaz

La extensión se distribuye en inglés, español y portugués europeo. Estas son las cadenas de referencia; las de
`_locales` de la extensión parten de ellas.

| Dónde | English | Español | Português (PT) |
|---|---|---|---|
| Botón principal | `Copy command · Continue in Claude Code` | `Copiar comando · Continuar en Claude Code` | `Copiar comando · Continuar no Claude Code` |
| Modos | `New · Continue · Resume` | `Nueva · Continuar · Reanudar` | `Nova · Continuar · Retomar` |
| Copiar | `Copy command` | `Copiar comando` | `Copiar comando` |
| Copiar | `Copy path` | `Copiar ruta` | `Copiar caminho` |
| Toast | `Copied. Paste it in your terminal.` | `Copiado. Pégalo en tu terminal.` | `Copiado. Cole-o no terminal.` |
| Sección | `This folder` | `Esta carpeta` | `Esta pasta` |
| Estado | `Connected to 127.0.0.1:7777` | `Conectado a 127.0.0.1:7777` | `Ligado a 127.0.0.1:7777` |
| Estado | `Finding this folder…` | `Buscando esta carpeta…` | `A procurar esta pasta…` |
| Estado | `Vault locked` | `Bóveda cerrada` | `Cofre bloqueado` |
| Vacío | `The local server is off` | `El servidor local está apagado` | `O servidor local está desligado` |
| Vacío | `Start rutas-jump on this computer and try again.` | `Arranca rutas-jump en este equipo y vuelve a intentarlo.` | `Inicie o rutas-jump neste computador e tente novamente.` |
| Elegir | `Two folders match. Choose one; this browser will remember it.` | `Hay dos carpetas que coinciden. Elige una; este navegador la recordará.` | `Há duas pastas que coincidem. Escolha uma; este navegador vai lembrar-se dela.` |
| Interruptor | `Skip permissions` | `Saltar permisos` | `Ignorar permissões` |
| Aviso | `The agent will run commands without asking. Use it only in folders you trust.` | `El agente ejecutará comandos sin preguntar. Úsalo solo en carpetas de confianza.` | `O agente vai executar comandos sem perguntar. Use-o apenas em pastas de confiança.` |
| Buscar | `Search folders` | `Buscar carpetas` | `Pesquisar pastas` |
| Información | `This folder is deeper than the index goes. Search for it instead.` | `Esta carpeta está más honda de lo que llega el índice. Búscala.` | `Esta pasta está mais funda do que o índice alcança. Pesquise-a.` |

## Palabras

| Usa | Evita |
|---|---|
| copiar | lanzar, correr, ejecutar (la extensión nunca ejecuta nada) |
| carpeta | directorio (salvo en código) |
| servidor local | backend, demonio |
| agente, o su nombre (Claude Code, Codex, agy) | IA, bot, asistente |
| sesión | conversación, chat |
