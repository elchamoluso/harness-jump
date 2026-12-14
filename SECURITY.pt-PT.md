# Política de segurança

*[English](SECURITY.md) · [Español](SECURITY.es.md) · Português*

O harness-jump funciona no teu computador com os teus agentes: escreve as regras e os hooks deles, verifica que skills
lhes chegam e mantém o agy dentro das tarefas que o Claude lhe passa. Uma falha em qualquer destas coisas é um problema
de segurança, e também o é tudo o que permita que uma skill, um ficheiro de um projeto ou uma página web leve um agente
a fazer o que não lhe pediste.

## Comunicar uma vulnerabilidade

Comunica-a em privado, nunca num issue público:
- no GitHub, neste repositório: **Security** › **Report a vulnerability** (a comunicação privada de
  vulnerabilidades);
- ou por e-mail, para security@harness-jump.dev.

Diz o que é afetado (a versão ou o commit, e o sistema), como reproduzir o problema e o que ganha quem o aproveitar.
Vais ter uma primeira resposta em 7 dias. Quando estiver corrigido, o aviso de segurança dá-te o crédito, a não ser que
prefiras que não.

## O que abrange

- a CLI `agentes` e os seus hooks, o guardião das skills, a firewall e a porta do agy, e os instaladores
  (`bootstrap.sh` e `install.sh`);
- os módulos de `modules/`, o painel do rutas-jump e a sua extensão do Chrome;
- o site, harness-jump.dev.

Só a última versão de `main` recebe correções. Os problemas dos próprios agentes (Claude Code, Codex, agy) vão para quem
os faz, e os do código de outros que está em `third_party/`, para a sua origem: avisa-nos também se afetarem o
harness-jump.
