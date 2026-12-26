"""Backup: cópia no Dropbox, restauração e o que acontece quando algo falta."""

import os
import sqlite3
import stat
from contextlib import closing

import pytest

from app import backup


@pytest.fixture(autouse=True)
def isolated(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path / "casa"))
    monkeypatch.delenv("BACKUP_DIR", raising=False)
    monkeypatch.setattr(backup, "ENV_FILE", tmp_path / ".env")


def query(path, sql):
    with closing(sqlite3.connect(path)) as db, db:
        return db.execute(sql).fetchall()


def make_db(tmp_path):
    path = tmp_path / "dados.db"
    query(path, "create table t (x)")
    query(path, "insert into t values (1)")
    return path


def test_dropbox_copy_restores_and_keeps_14(tmp_path, monkeypatch):
    database = make_db(tmp_path)
    (tmp_path / "dbx").mkdir()
    monkeypatch.setenv("BACKUP_DIR", str(tmp_path / "dbx"))
    for _ in range(16):
        assert backup.run(f"sqlite:///{database}")
    folder = tmp_path / "dbx" / "Backup Brunoise" / backup.PROJECT
    copies = sorted(folder.iterdir())
    assert len(copies) == 14
    assert all(stat.S_IMODE(c.stat().st_mode) == 0o600 for c in copies)

    query(database, "delete from t")
    database.write_bytes(copies[-1].read_bytes())  # restauração, como no README
    assert query(database, "select x from t") == [(1,)]


def test_finds_dropbox_by_env_file_info_json_and_home(tmp_path):
    home = tmp_path / "casa"
    assert backup.dropbox_dir() is None
    (home / "Dropbox").mkdir(parents=True)
    assert backup.dropbox_dir() == home / "Dropbox"
    (home / ".dropbox").mkdir()
    (tmp_path / "outra").mkdir()
    info = f'{{"personal": {{"path": "{tmp_path / "outra"}"}}}}'
    (home / ".dropbox" / "info.json").write_text(info)
    assert backup.dropbox_dir() == tmp_path / "outra"
    backup.ENV_FILE.write_text(f"BACKUP_DIR={tmp_path}\n")
    assert backup.dropbox_dir() == tmp_path


@pytest.mark.parametrize("chosen", ["nao-existe", "arquivo"])
def test_dropbox_problem_warns_and_goes_on(tmp_path, monkeypatch, capsys, chosen):
    database = make_db(tmp_path)
    (tmp_path / "arquivo").write_text("")
    monkeypatch.setenv("BACKUP_DIR", str(tmp_path / chosen))
    assert backup.run(f"sqlite:///{database}")
    assert capsys.readouterr().out.count("Aviso: sem cópia no Dropbox") == 1


def test_daily_copy_only_when_the_last_one_is_old(tmp_path):
    database = make_db(tmp_path)
    url = f"sqlite:///{database}"
    backup.run_if_due(url)
    backup.run_if_due(url)
    (first,) = (tmp_path / "backups").iterdir()
    os.utime(first, (0, 0))
    backup.run_if_due(url)
    assert len(list((tmp_path / "backups").iterdir())) == 2
