import pytest

from sarhisob.texts import KEYS, LANGS, TEXTS, pick_lang, t


def test_every_key_exists_in_all_three_langs():
    assert LANGS == ("uz", "ru", "en")
    for lang in LANGS:
        missing = set(KEYS) - set(TEXTS[lang])
        assert not missing, (lang, missing)
        assert all(TEXTS[lang][k].strip() for k in KEYS)


@pytest.mark.parametrize("code,want", [("ru", "ru"), ("ru-RU", "ru"), ("en", "en"), ("en-US", "en"),
                                       ("uz", "uz"), ("de", "uz"), (None, "uz"), ("", "uz")])
def test_pick_lang(code, want):
    assert pick_lang(code) == want


def test_format_args():
    assert "42" in t("en", "c_day_sub", n="42")


def test_unknown_lang_falls_back_to_uz():
    assert t("xx", "welcome") == t("uz", "welcome")


def test_default_nominations_and_when():
    from datetime import datetime

    from sarhisob.texts import default_nominations, format_when
    for lang in LANGS:
        assert len(default_nominations(lang)) == 8
    d = datetime(2026, 12, 31, 20, 0)
    assert format_when(d, "uz") == "31-dekabr, 20:00"
    assert format_when(d, "ru") == "31 декабря, 20:00"
    assert format_when(d, "en") == "December 31, 20:00"
    assert format_when(None, "en") == t("en", "when_manual")
