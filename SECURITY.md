# Security policy

*English · [Español](SECURITY.es.md) · [Português](SECURITY.pt-PT.md)*

harness-jump runs on your machine with your agents: it writes their rules and hooks, checks which skills reach them, and
keeps agy inside the jobs Claude gives it. A flaw in any of that is a security problem, and so is anything that lets a
skill, a file in a project or a web page make an agent do what you did not ask for.

## Report a vulnerability

Report it privately, never in a public issue:
- on GitHub, in this repository: **Security** › **Report a vulnerability** (private vulnerability reporting);
- or by e-mail, to security@harness-jump.dev.

Say what is affected (the version or commit, and the system), how to reproduce it, and what an attacker gains. You will
get a first answer within 7 days. Once there is a fix, the advisory credits you, unless you would rather it did not.

## What it covers

- the `agentes` CLI and its hooks, the guardian of the skills, agy's firewall and gate, and the installers
  (`bootstrap.sh` and `install.sh`);
- the modules in `modules/`, the rutas-jump dashboard and its Chrome extension;
- the website, harness-jump.dev.

Only the latest version on `main` gets fixes. Problems in the agents themselves (Claude Code, Codex, agy) go to their
makers, and those in the code of others in `third_party/`, to where it comes from: tell us too if they affect
harness-jump.
