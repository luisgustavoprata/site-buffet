"""Cópia de segurança do banco, no computador e no Dropbox (as regras estão em app/backup.py).

.venv/bin/python scripts/backup.py
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.backup import backup, run  # noqa: E402, F401
from app.config import Settings  # noqa: E402


def main() -> int:
    return 0 if run(Settings.from_env().database_url) else 1


if __name__ == "__main__":
    sys.exit(main())
