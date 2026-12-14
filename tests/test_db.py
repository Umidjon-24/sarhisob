from sarhisob.db import UserDB


def test_upsert_idempotent_and_updates_lang(tmp_path):
    db = UserDB(str(tmp_path / "u.db"))
    db.upsert(1, "uz"); db.upsert(1, "ru"); db.upsert(2, "en")
    assert db.count() == 2
    assert db.get_lang(1) == "ru"
    assert db.get_lang(99) is None


def test_consent_toggles(tmp_path):
    db = UserDB(str(tmp_path / "u.db"))
    db.upsert(1, "uz")
    assert db.consent(1) is False
    db.set_consent(1, True)
    assert db.consent(1) is True
    db.set_consent(1, False)
    assert db.consent(1) is False


def test_recaps_increment_and_persist(tmp_path):
    path = str(tmp_path / "u.db")
    db = UserDB(path)
    db.upsert(1, "uz"); db.inc_recaps(1); db.inc_recaps(1)
    assert UserDB(path).recaps(1) == 2


def test_only_allowed_columns(tmp_path):
    db = UserDB(str(tmp_path / "u.db"))
    cols = [r[1] for r in db.conn.execute("PRAGMA table_info(users)")]
    assert cols == ["user_id", "lang", "news_consent", "recaps_made", "first_seen"]
