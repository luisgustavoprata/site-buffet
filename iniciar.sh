#!/usr/bin/env bash
# Prepara e abre o site do buffet neste computador, com o que estiver no arquivo .env.
# PORT muda a porta (padrão 8001, para conviver com a Agenda na 8000); NO_BROWSER=1 não abre
# o navegador.
set -euo pipefail
cd "$(dirname "$0")"
umask 077 # banco e .env: só o dono deste computador lê

python=.venv/bin/python
if [[ ! -x $python ]]; then
    echo "Preparando o site (só na primeira vez)..."
    python3 -c 'import sys; sys.exit(sys.version_info < (3, 12))' || {
        echo "Instale o Python 3.12 ou mais novo." >&2
        exit 1
    }
    python3 -m venv .venv
fi
"$python" -m pip install --quiet --disable-pip-version-check -r requirements.txt

if [[ ! -f .env ]]; then
    echo "SECRET_KEY=$("$python" -c 'import secrets; print(secrets.token_urlsafe(48))')" >.env
fi

# Lê o .env sem executá-lo. O que já estiver definido no terminal tem prioridade.
while IFS= read -r line || [[ -n $line ]]; do
    line=${line%$'\r'}
    name=${line%%=*} value=${line#*=}
    [[ $line == *=* && $name =~ ^[A-Z_][A-Z0-9_]*$ ]] || continue
    [[ -n ${!name:-} ]] || export "$name=$value"
done <.env

# Sem a conta da dona no .env, valem as contas de exemplo (só preenche um banco vazio).
[[ -n ${OWNER_EMAIL:-} ]] || export SEED_DEMO=${SEED_DEMO:-true}

# Antes de abrir (e de atualizar o banco). Falha no backup não impede o site de abrir.
"$python" scripts/backup.py || echo "Aviso: o site vai abrir sem cópia nova."

port=${PORT:-8001}
url="http://127.0.0.1:$port"
"$python" - "$port" <<'PY' || { echo "Já há um sistema aberto na porta $port. Encerre-o e rode de novo." >&2; exit 1; }
import socket, sys

with socket.socket() as probe:
    probe.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    try:
        probe.bind(("127.0.0.1", int(sys.argv[1])))
    except OSError:
        sys.exit(1)
PY
if [[ -z ${NO_BROWSER:-} ]]; then
    "$python" - "$url" <<'PY' &
import sys, time, urllib.request, webbrowser

opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
for _ in range(60):
    try:
        opener.open(sys.argv[1] + "/health", timeout=1)
    except OSError:
        time.sleep(0.5)
    else:
        webbrowser.open(sys.argv[1])
        break
PY
fi

echo "Site em $url (para encerrar: Ctrl+C)"
exec "$python" -m uvicorn app.main:app --host 127.0.0.1 --port "$port"
