#!/usr/bin/env bash
# tests/ejecutar.sh — corre todas las suites de rutas-jump (cada una en su propio sandbox) y falla si
# falla alguna. Una suite nueva (tests/<algo>.sh) entra sola: ni la CI ni el README la nombran.
dir=$(cd "$(dirname "$(readlink -f "$0")")" && pwd)
fallan=()
for t in "$dir"/*.sh; do
    case ${t##*/} in comun.sh | ejecutar.sh) continue ;; esac
    echo "### ${t##*/}"
    bash "$t" || fallan+=("${t##*/}")
    echo
done
if [ ${#fallan[@]} -gt 0 ]; then
    echo "✗ fallan: ${fallan[*]}"
    exit 1
fi
echo "✓ todas las suites de rutas-jump pasan"
