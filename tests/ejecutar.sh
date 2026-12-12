#!/usr/bin/env bash
# Ejecuta todos los tests del núcleo de harness-jump. No tocan la máquina: trabajan en carpetas temporales.
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"
exec python3 -I -m unittest discover -s . -p 'test_*.py' "$@"
