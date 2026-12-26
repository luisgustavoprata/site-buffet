#!/usr/bin/env bash
# Testa e guarda o estado atual como uma versão que dá para desfazer.
#   bash salvar-versao.sh "o que mudou"
set -euo pipefail
cd "$(dirname "$0")"
if [[ -z ${1:-} ]]; then
    echo 'Diga o que mudou: bash salvar-versao.sh "ajuste no cardápio"' >&2
    exit 2
fi
bash testar.sh
[[ -d .git ]] || git init --quiet --initial-branch=main
git config user.name >/dev/null || git config user.name "Luis Gustavo Prata"
git config user.email >/dev/null || git config user.email "luis@localhost"
git add --all
if git diff --cached --name-only | grep -qE '(^|/)\.env$|\.db$'; then
    git reset --quiet
    echo "Parei: senha ou banco de dados entraria na versão. Confira o .gitignore." >&2
    exit 1
fi
if git diff --cached --quiet; then
    echo "Nada mudou desde a última versão."
else
    git commit --quiet -m "$1"
    echo "Versão salva: $1"
fi
