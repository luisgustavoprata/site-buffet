"""Cópia de segurança do banco SQLite, no computador e no Dropbox, mesmo com o sistema no ar.

As fotos ficam dentro do banco, então ele é tudo o que precisa ser copiado. O `.env` nunca vai.
"""

import asyncio
import json
import logging
import os
import shutil
import sqlite3
import time
from contextlib import closing
from datetime import datetime
from pathlib import Path

from sqlalchemy import make_url

PROJECT = "site"  # subpasta em "Backup Brunoise", no Dropbox
KEEP = 14  # cópias em `backups`, ao lado do banco
KEEP_DROPBOX = 14
ENV_FILE = Path(__file__).resolve().parents[1] / ".env"


def _stamped(folder: Path, stem: str) -> list[Path]:
    return sorted(folder.glob(f"{stem}-????????-??????-??????.db"))


def _create(path: Path) -> None:
    os.close(os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600))  # nasce fechado


def backup(database: Path, keep: int = KEEP) -> Path:
    folder = database.parent / "backups"
    folder.mkdir(mode=0o700, exist_ok=True)
    target = folder / f"{database.stem}-{datetime.now():%Y%m%d-%H%M%S-%f}.db"
    _create(target)
    try:
        with closing(sqlite3.connect(database)) as source, closing(sqlite3.connect(target)) as copy:
            source.backup(copy)
    except sqlite3.Error:
        target.unlink()  # cópia pela metade não pode passar por boa
        raise
    target.chmod(0o600)
    for old in _stamped(folder, database.stem)[:-keep]:
        old.unlink()
    return target


def _setting(name: str) -> str:
    """Variável do terminal ou, rodando o script à mão, a linha do `.env`."""
    value = os.environ.get(name, "").strip()
    if not value and ENV_FILE.is_file():
        for line in ENV_FILE.read_text(encoding="utf-8").splitlines():
            key, _, found = line.partition("=")
            if key == name:
                value = found.strip()
    return value


def dropbox_dir() -> Path | None:
    """BACKUP_DIR; senão a pasta que o Dropbox registra em info.json; senão ~/Dropbox."""
    chosen = _setting("BACKUP_DIR")
    if chosen:
        folder = Path(chosen).expanduser()
        return folder if folder.is_dir() else None
    try:
        info = json.loads((Path.home() / ".dropbox" / "info.json").read_text(encoding="utf-8"))
        accounts = [info.get("personal"), info.get("business"), *info.values()]
        folder = next(Path(a["path"]) for a in accounts if a)
        if folder.is_dir():
            return folder
    except (OSError, ValueError, KeyError, TypeError, AttributeError, StopIteration):
        pass
    folder = Path.home() / "Dropbox"
    return folder if folder.is_dir() else None


def send_to_dropbox(copy: Path, stem: str) -> Path:
    root = dropbox_dir()
    if root is None:
        raise OSError("pasta do Dropbox não encontrada (ajuste BACKUP_DIR no .env)")
    folder = root / "Backup Brunoise"
    folder.mkdir(mode=0o700, exist_ok=True)
    folder /= PROJECT
    folder.mkdir(mode=0o700, exist_ok=True)
    target = folder / copy.name
    partial = folder / f".{copy.name}.parcial"
    _create(partial)
    try:
        shutil.copyfile(copy, partial)
        os.replace(partial, target)  # o Dropbox nunca vê uma cópia pela metade com o nome final
    finally:
        partial.unlink(missing_ok=True)
    for old in _stamped(folder, stem)[:-KEEP_DROPBOX]:
        old.unlink()
    return target


def run(database_url: str) -> bool:
    """Faz as duas cópias. Devolve False só se a cópia local falhar."""
    url = make_url(database_url)
    if not url.drivername.startswith("sqlite"):
        print("Banco não é SQLite: faça o backup pela hospedagem (ou com pg_dump).")
        return True
    database = Path(url.database or "")
    if not database.is_file():
        print("Ainda não há banco para copiar.")
        return True
    try:
        copy = backup(database)
    except (OSError, sqlite3.Error) as error:
        print(f"Aviso: o backup falhou: {error}")
        return False
    print(f"Backup salvo em {copy}")
    if database.stem == "demo":  # dados inventados não vão para o Dropbox
        return True
    try:
        print(f"Cópia no Dropbox: {send_to_dropbox(copy, database.stem)}")
    except OSError as error:
        print(f"Aviso: sem cópia no Dropbox: {error}")
    return True


def run_if_due(database_url: str) -> None:
    """Copia se a última cópia local tem um dia ou mais."""
    database = Path(make_url(database_url).database or "")
    copies = _stamped(database.parent / "backups", database.stem)
    if not copies or time.time() - copies[-1].stat().st_mtime >= 24 * 3600:
        run(database_url)


async def daily(database_url: str) -> None:
    """Uma cópia por dia com o sistema ligado.

    Confere de hora em hora pelo relógio: um único sleep de 24h não anda com o notebook suspenso.
    """
    if not database_url.startswith("sqlite") or ":memory:" in database_url:
        return
    while True:
        await asyncio.sleep(3600)
        try:
            await asyncio.to_thread(run_if_due, database_url)
        except Exception:
            logging.getLogger(__name__).exception("Falha no backup diário")
