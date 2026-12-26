#!/usr/bin/env bash
# Confere o sistema antes de usar: estilo e testes. Não altera o código.
set -euo pipefail
cd "$(dirname "$0")"
[[ -x .venv/bin/python ]] || python3 -m venv .venv
.venv/bin/python -m pip install --quiet --disable-pip-version-check -r requirements.txt -r requirements-dev.txt
if .venv/bin/python -m ruff check . && .venv/bin/python -m pytest -q -p no:warnings; then
    echo "PODE ABRIR: tudo passou."
else
    echo "NÃO ABRA: algo falhou. Mande a foto desta tela." >&2
    exit 1
fi
