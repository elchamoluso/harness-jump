#!/usr/bin/env bash
# tests/ejecutar.sh — todos los tests del módulo security-audit.
set -u
dir=$(dirname "$(readlink -f "$0")")
rc=0
for t in instalar real; do
    bash "$dir/$t.sh" || rc=1
done
exit $rc
