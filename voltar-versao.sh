#!/usr/bin/env bash
# Desfaz a última versão salva. O que foi desfeito continua no histórico; o banco não é tocado.
set -euo pipefail
cd "$(dirname "$0")"
if ! git rev-parse --quiet --verify HEAD~1 >/dev/null 2>&1; then
    echo "Ainda não há uma versão anterior para voltar."
    exit 0
fi
if [[ -n $(git status --porcelain) ]]; then
    echo "Há mudanças não salvas. Salve primeiro: bash salvar-versao.sh \"...\"" >&2
    exit 1
fi
echo "Últimas versões (a primeira será desfeita):"
git log --format='  %ad  %s' --date=format:'%d/%m %H:%M' -5
read -r -p "Desfazer a primeira da lista? [s/N] " answer
[[ $answer == [sS] ]] || exit 0
if git rev-parse --quiet --verify HEAD^2 >/dev/null; then
    git revert --no-edit -m 1 HEAD
else
    git revert --no-edit HEAD
fi
echo "Pronto. Pare o sistema (Ctrl+C), abra de novo e confira em janela privada."
