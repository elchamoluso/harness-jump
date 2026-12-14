# Política de seguridad

*[English](SECURITY.md) · Español · [Português](SECURITY.pt-PT.md)*

harness-jump funciona en tu ordenador con tus agentes: escribe sus reglas y sus hooks, revisa qué skills les llegan y
mantiene a agy dentro de los encargos que le da Claude. Un fallo en cualquiera de esas cosas es un problema de
seguridad, y también lo es todo lo que permita que una skill, un archivo de un proyecto o una página web haga que un
agente haga lo que no le pediste.

## Avisar de una vulnerabilidad

Avisa en privado, nunca en un issue público:
- en GitHub, en este repositorio: **Security** › **Report a vulnerability** (el aviso privado de vulnerabilidades);
- o por correo, a security@harness-jump.dev.

Di qué está afectado (la versión o el commit, y el sistema), cómo reproducirlo y qué gana quien lo aproveche. Tendrás
una primera respuesta en 7 días. Cuando esté arreglado, el aviso de seguridad te nombra, salvo que prefieras que no.

## Qué cubre

- la CLI `agentes` y sus hooks, el guardián de las skills, el cortafuegos y la puerta de agy, y los instaladores
  (`bootstrap.sh` e `install.sh`);
- los módulos de `modules/`, el panel de rutas-jump y su extensión de Chrome;
- la web, harness-jump.dev.

Solo la última versión de `main` recibe arreglos. Los problemas de los propios agentes (Claude Code, Codex, agy) van a
quienes los hacen, y los del código de otros que hay en `third_party/`, a su origen: avísanos también si afectan a
harness-jump.
