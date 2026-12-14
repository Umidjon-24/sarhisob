import os

from sarhisob.env import load_env_file


def test_load_env_file_sets_missing_only(tmp_path, monkeypatch):
    f = tmp_path / ".env"
    f.write_text('# comment\nBOT_TOKEN="123:abc"\nDB_PATH=x.db\n\nKEEP=new\n', encoding="utf-8")
    monkeypatch.delenv("BOT_TOKEN", raising=False)
    monkeypatch.delenv("DB_PATH", raising=False)
    monkeypatch.setenv("KEEP", "old")
    load_env_file(str(f))
    assert os.environ["BOT_TOKEN"] == "123:abc"
    assert os.environ["DB_PATH"] == "x.db"
    assert os.environ["KEEP"] == "old"


def test_missing_file_is_fine(tmp_path):
    load_env_file(str(tmp_path / "nope.env"))
