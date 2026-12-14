import io
from datetime import date

import pytest
from PIL import Image

from sarhisob.cards import fit_name, format_duration, render_cards
from sarhisob.stats import Stats


def full_stats(**kw):
    base = dict(
        group="10-B sinf", total=12345,
        top_talkers=[("Дилноза", 4000), ("Ali", 3000), ("Bobur", 2000)],
        night_owl=("G'ayrat", 321), top_emoji=[("😂", 900), ("❤️", 500), ("🎄", 10)],
        word_of_year="o'qish", fastest_replier=("Ali", 42.0), busiest_day=(date(2026, 3, 8), 777),
    )
    base.update(kw)
    return Stats(**base)


def tiny_stats():
    return Stats(group="G", total=2, top_talkers=[("Ali", 2)])


@pytest.mark.parametrize("lang", ["uz", "ru", "en"])
def test_card_count_full_stats(lang):
    assert len(render_cards(full_stats(), lang, "SarhisobBot")) == 8


def test_card_count_tiny_group():
    cards = render_cards(tiny_stats(), "uz", "SarhisobBot")
    assert len(cards) == 3  # total, top, final


def test_cards_are_1080x1920_png():
    for png in render_cards(tiny_stats(), "en", "SarhisobBot"):
        assert png[:8] == b"\x89PNG\r\n\x1a\n"
        assert Image.open(io.BytesIO(png)).size == (1080, 1920)


def test_renders_cyrillic_apostrophes_and_emoji_names():
    s = full_stats(top_talkers=[("Дилноза 🌸", 5), ("Oʻgʻiloy", 4), ("Gʻulom ✨✨", 3)], group="Ўзбеклар 🇺🇿")
    cards = render_cards(s, "ru", "SarhisobBot")
    assert len(cards) == 8 and all(len(c) > 10_000 for c in cards)


def test_long_name_is_truncated():
    assert fit_name("A" * 30) == "A" * 23 + "…"
    assert fit_name("Short") == "Short"


@pytest.mark.parametrize("secs,lang,want", [(42.0, "en", "42 sec"), (150.0, "en", "3 min"), (7200.0, "uz", "2 soat"), (59.6, "ru", "1 мин")])
def test_format_duration(secs, lang, want):
    assert format_duration(secs, lang) == want


def test_award_card_with_winner_and_runners():
    from sarhisob.cards import award_lines, render_award_card
    res = [("Vali", 6), ("Ali", 3), ("Gani", 1)]
    lines = award_lines("Hazilkash 😂", res, 10, "uz")
    texts = [l[0] for l in lines]
    assert "Vali" in texts and "60% ovoz · 10 kishi ovoz berdi" in texts
    assert "Ali — 30%" in texts and "Gani — 10%" in texts
    png = render_award_card("Hazilkash 😂", res, 10, "uz", "SarhisobBot")
    assert Image.open(io.BytesIO(png)).size == (1080, 1920)


def test_award_card_nobody_voted():
    from sarhisob.cards import award_lines
    texts = [l[0] for l in award_lines("X", [], 0, "en")]
    assert "Nobody voted 🤷" in texts


def test_award_card_tie_shows_both_winners():
    from sarhisob.cards import award_lines
    texts = [l[0] for l in award_lines("X", [("A", 2), ("B", 2)], 4, "en")]
    assert "A & B" in texts
