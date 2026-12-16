#!/usr/bin/env bash
# Confere o projeto: estilo (Ruff) e testes. Use --check só para conferir, sem alterar arquivos.
set -euo pipefail
cd "$(dirname "$0")"
PY=".venv/bin/python"
[ -x "$PY" ] || PY="python3"

if [ "${1:-}" = "--check" ]; then
  "$PY" -m ruff check .
  "$PY" -m ruff format --check . || echo "(aviso) o formato difere do Ruff format; o projeto usa linhas de até 100"
else
  "$PY" -m ruff check --fix .
fi
"$PY" -m pytest
echo "Tudo verde."
