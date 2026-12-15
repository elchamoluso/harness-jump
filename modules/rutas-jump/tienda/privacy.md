# Phidi · harness-jump (Chrome extension): privacy policy

Last updated: 15 December 2026 · [Español](#política-de-privacidad) · [Português](#política-de-privacidade)

Phidi · harness-jump is the Chrome extension of rutas-jump, a module of
[harness-jump](https://harness-jump.dev/), an open-source project under the MIT license. On the
folder pages of a cloud storage service, its side panel and a small button on the page find the copy of that folder on
your computer. When you click, they copy the terminal command that opens your coding agent there. The extension works
only with rutas-jump running on your own computer.

## What it reads

It reads only the folder pages of the services it works with: Google Drive and, if you turn them on in the extension's
options, Dropbox and OneDrive or SharePoint. Chrome asks for your permission before it can read those sites. On those
pages it reads the page address, its title and the folder names in its breadcrumb. It does not read file contents,
other pages or tabs, your browsing history, forms or passwords.

## Where it sends it

It sends this only to rutas-jump on your own computer, at `http://127.0.0.1` or `http://localhost`, on the port set in
the options (7777 by default). rutas-jump uses it to find the local folder that matches, and answers with your local
folders, your commands and which of your agents are installed, so that the ones that are not show in grey. The extension
keeps that in memory only. Nothing is sent to the developer or to anyone else. The extension makes no other network
requests, has no analytics or advertising, and runs no remote code.

## What it keeps

It keeps the following in Chrome's storage on your computer. This storage is not synced to your Google account.

- Your settings: the port, whether the button is shown, and the clouds you turned on.
- The agent you chose and its options.
- The folder you picked when a cloud folder matched more than one local folder, keyed by that cloud folder's ID. It
  keeps the last 500.
- The position of the button on each site.

Options that are risky to leave on, such as skipping an agent's permission prompts, are kept in memory only and are
never written to disk. Uninstalling the extension deletes all of this.

## What it never does

- It never runs anything on your computer. It only copies text to your clipboard when you click.
- It does not sell, share or transfer data. It uses data only for this feature, never for advertising, to determine
  creditworthiness or for lending.

## Permissions

- `sidePanel`: the side panel.
- `storage`: the settings and choices listed above.
- `scripting`: adds the button to Dropbox and OneDrive or SharePoint pages, only after you turn them on.
- `https://drive.google.com/*`: reads the folder page you are on and shows the button.
- `http://127.0.0.1/*` and `http://localhost/*`: talks to rutas-jump on your computer.
- Dropbox, OneDrive and SharePoint (optional): the same as Google Drive, only if you turn them on.

## Limited Use

The use of information received from this extension adheres to the Chrome Web Store User Data Policy, including the
Limited Use requirements.

## Changes and contact

Any change to this policy is published here with a new date, and its history is in the
[repository](https://github.com/elchamoluso/harness-jump/commits/main/modules/rutas-jump/tienda/privacy.md). Questions:
on [GitHub](https://github.com/elchamoluso/harness-jump/issues) or at contact@harness-jump.dev.

---

## Política de privacidad

Última actualización: 15 de diciembre de 2026.

Phidi · harness-jump es la extensión de Chrome de rutas-jump, un módulo de
[harness-jump](https://harness-jump.dev/es/), un proyecto de código abierto con licencia MIT. En las
páginas de carpetas de un servicio de almacenamiento en la nube, su panel lateral y un botón pequeño en la página
encuentran la copia de esa carpeta en tu equipo. Cuando haces clic, copian el comando de terminal que abre allí tu
agente de programación. La extensión solo funciona con rutas-jump en marcha en tu propio equipo.

### Qué lee

Solo lee las páginas de carpetas de los servicios con los que funciona: Google Drive y, si los activas en las opciones
de la extensión, Dropbox y OneDrive o SharePoint. Chrome te pide permiso antes de que pueda leer esos sitios. En esas
páginas lee la dirección, el título y los nombres de las carpetas de las migas de pan. No lee el contenido de los
archivos, ni otras páginas o pestañas, ni tu historial, ni formularios, ni contraseñas.

### Adónde lo envía

Solo a rutas-jump en tu propio equipo, en `http://127.0.0.1` o `http://localhost`, en el puerto de las opciones (7777
por defecto). rutas-jump lo usa para encontrar la carpeta local que coincide, y responde con tus carpetas locales, tus
comandos y qué agentes tienes instalados, para que los que no lo están salgan en gris. La extensión lo guarda solo en
memoria. No se envía nada al desarrollador ni a nadie más. La extensión no hace ninguna otra petición de red, no tiene
analítica ni publicidad y no ejecuta código remoto.

### Qué guarda

Guarda lo siguiente en el almacenamiento de Chrome de tu equipo. Ese almacenamiento no se sincroniza con tu cuenta de
Google.

- Tus ajustes: el puerto, si se muestra el botón y las nubes que activaste.
- El agente que elegiste y sus opciones.
- La carpeta que elegiste cuando una carpeta de la nube coincidía con más de una carpeta local, guardada con el ID de
  esa carpeta de la nube. Guarda las 500 últimas.
- La posición del botón en cada sitio.

Las opciones arriesgadas de dejar activadas, como saltarse las confirmaciones de permisos de un agente, solo se guardan
en memoria y nunca se escriben en el disco. Al desinstalar la extensión se borra todo esto.

### Lo que nunca hace

- Nunca ejecuta nada en tu equipo. Solo copia texto al portapapeles cuando haces clic.
- No vende, cede ni transfiere datos. Solo los usa para esta función, nunca para publicidad, para valorar la solvencia
  ni para préstamos.

### Permisos

- `sidePanel`: el panel lateral.
- `storage`: los ajustes y las elecciones de arriba.
- `scripting`: añade el botón a las páginas de Dropbox y de OneDrive o SharePoint, solo después de que las actives.
- `https://drive.google.com/*`: lee la página de la carpeta en la que estás y muestra el botón.
- `http://127.0.0.1/*` y `http://localhost/*`: habla con rutas-jump en tu equipo.
- Dropbox, OneDrive y SharePoint (opcionales): lo mismo que Google Drive, solo si los activas.

### Uso limitado

El uso de la información que recibe esta extensión cumple la Política de datos de usuario de la Chrome Web Store,
incluidos los requisitos de uso limitado.

### Cambios y contacto

Cualquier cambio en esta política se publica aquí con una fecha nueva, y su historial está en el
[repositorio](https://github.com/elchamoluso/harness-jump/commits/main/modules/rutas-jump/tienda/privacy.md). Preguntas:
en [GitHub](https://github.com/elchamoluso/harness-jump/issues) o en contact@harness-jump.dev.

---

## Política de privacidade

Última atualização: 15 de dezembro de 2026.

O Phidi · harness-jump é a extensão do Chrome do rutas-jump, um módulo do
[harness-jump](https://harness-jump.dev/pt/), um projeto de código aberto com licença MIT. Nas páginas
de pastas de um serviço de armazenamento na nuvem, o painel lateral e um pequeno botão na página encontram a cópia
dessa pasta no seu computador. Quando clica, copiam o comando de terminal que abre aí o seu agente de programação. A
extensão só funciona com o rutas-jump em execução no seu próprio computador.

### O que lê

Só lê as páginas de pastas dos serviços com que funciona: o Google Drive e, se os ativar nas opções da extensão, o
Dropbox e o OneDrive ou o SharePoint. O Chrome pede a sua autorização antes de a extensão poder ler esses sites. Nessas
páginas lê o endereço, o título e os nomes das pastas do trilho de navegação. Não lê o conteúdo dos ficheiros, nem
outras páginas ou separadores, nem o seu histórico, nem formulários, nem palavras-passe.

### Para onde o envia

Só para o rutas-jump no seu próprio computador, em `http://127.0.0.1` ou `http://localhost`, na porta das opções (7777
por omissão). O rutas-jump usa-o para encontrar a pasta local correspondente e responde com as suas pastas locais, os
seus comandos e os agentes que tem instalados, para que os que não estão apareçam a cinzento. A extensão guarda isso só
em memória. Nada é enviado ao programador nem a mais ninguém. A extensão não faz mais nenhum pedido de rede, não tem
análise nem publicidade e não executa código remoto.

### O que guarda

Guarda o seguinte no armazenamento do Chrome do seu computador. Esse armazenamento não é sincronizado com a sua conta
Google.

- As suas definições: a porta, se o botão é mostrado e as nuvens que ativou.
- O agente que escolheu e as respetivas opções.
- A pasta que escolheu quando uma pasta da nuvem correspondia a mais de uma pasta local, guardada com o ID dessa pasta
  da nuvem. Guarda as últimas 500.
- A posição do botão em cada site.

As opções arriscadas de deixar ativadas, como ignorar as confirmações de permissões de um agente, só são guardadas em
memória e nunca são escritas no disco. Ao desinstalar a extensão, tudo isto é apagado.

### O que nunca faz

- Nunca executa nada no seu computador. Só copia texto para a área de transferência quando clica.
- Não vende, cede nem transfere dados. Só os usa para esta função, nunca para publicidade, para avaliar a solvência nem
  para empréstimos.

### Permissões

- `sidePanel`: o painel lateral.
- `storage`: as definições e as escolhas acima.
- `scripting`: acrescenta o botão às páginas do Dropbox e do OneDrive ou do SharePoint, só depois de os ativar.
- `https://drive.google.com/*`: lê a página da pasta onde está e mostra o botão.
- `http://127.0.0.1/*` e `http://localhost/*`: fala com o rutas-jump no seu computador.
- Dropbox, OneDrive e SharePoint (opcionais): o mesmo que o Google Drive, só se os ativar.

### Utilização limitada

A utilização das informações recebidas por esta extensão cumpre a Política de dados do utilizador da Chrome Web Store,
incluindo os requisitos de utilização limitada.

### Alterações e contacto

Qualquer alteração a esta política é publicada aqui com uma nova data, e o seu histórico está no
[repositório](https://github.com/elchamoluso/harness-jump/commits/main/modules/rutas-jump/tienda/privacy.md). Perguntas:
no [GitHub](https://github.com/elchamoluso/harness-jump/issues) ou em contact@harness-jump.dev.
