from datetime import date, datetime, timedelta

from sarhisob.parse import Msg
from sarhisob.stats import Stats, compute_stats

T0 = datetime(2026, 5, 1, 12, 0, 0)


def m(i, who, text="salom", at=None, reply_to=None):
    return Msg(id=i, author_id=f"user{who}", author=f"P{who}", date=at or T0, text=text, reply_to=reply_to)


def test_total_and_group():
    s = compute_stats("G", [m(1, 1), m(2, 2)])
    assert isinstance(s, Stats)
    assert s.group == "G" and s.total == 2


def test_top_talkers_order_and_cap_3():
    msgs = [m(i, 1) for i in range(5)] + [m(10 + i, 2) for i in range(3)] + [m(20 + i, 3) for i in range(4)] + [m(30, 4)]
    s = compute_stats("G", msgs)
    assert s.top_talkers == [("P1", 5), ("P3", 4), ("P2", 3)]


def test_same_name_different_people_counted_apart():
    msgs = [Msg(1, "user1", "Ali", T0, "a", None), Msg(2, "user2", "Ali", T0, "b", None), Msg(3, "user2", "Ali", T0, "c", None)]
    s = compute_stats("G", msgs)
    assert s.top_talkers == [("Ali", 2), ("Ali", 1)]


def test_night_owl_counts_00_to_04_59():
    msgs = [
        m(1, 1, at=datetime(2026, 1, 2, 0, 0)), m(2, 1, at=datetime(2026, 1, 2, 4, 59)),
        m(3, 2, at=datetime(2026, 1, 2, 5, 0)), m(4, 2, at=datetime(2026, 1, 2, 23, 59)),
        m(5, 2, at=datetime(2026, 1, 3, 3, 0)),
    ]
    assert compute_stats("G", msgs).night_owl == ("P1", 2)


def test_no_night_owl_when_nobody_at_night():
    assert compute_stats("G", [m(1, 1)]).night_owl is None


def test_top_emoji():
    msgs = [m(1, 1, "😂😂 ok 🎄"), m(2, 2, "😂"), m(3, 1, "❤️ ❤️"), m(4, 3, "👍")]
    assert compute_stats("G", msgs).top_emoji == [("😂", 3), ("❤️", 2), ("🎄", 1)]


def test_word_of_year_ignores_stopwords_and_short_words():
    msgs = [
        m(1, 1, "bugun bugun bugun https://palov.uz @palovbot uchun uchun uchun uchun"),
        m(2, 2, "Palov palov PALOV, osh!"),
        m(3, 3, "это это это это очень очень очень очень because because because because"),
        m(4, 1, "2026 2026 2026 2026 2026"),
    ]
    assert compute_stats("G", msgs).word_of_year == "palov"


def test_word_of_year_keeps_uzbek_apostrophes():
    msgs = [m(1, 1, "o'qish oʻqish o‘qish"), m(2, 2, "kitob")]
    assert compute_stats("G", msgs).word_of_year == "o'qish"


def test_fastest_replier_median_needs_5_replies():
    msgs = [m(0, 9, at=T0)]
    i = 1
    for k in range(5):  # P1 replies to P9 after 10s each
        msgs.append(m(i, 1, at=T0 + timedelta(seconds=10), reply_to=0)); i += 1
    for k in range(4):  # P2 is faster but only 4 replies
        msgs.append(m(i, 2, at=T0 + timedelta(seconds=1), reply_to=0)); i += 1
    for k in range(6):  # P3 replies to himself fast: ignored
        msgs.append(m(i, 3, at=T0 + timedelta(seconds=1), reply_to=i - 1 if k else 900)); i += 1
    msgs.append(m(900, 3, at=T0))
    s = compute_stats("G", msgs)
    assert s.fastest_replier == ("P1", 10.0)


def test_busiest_day():
    msgs = [m(1, 1, at=datetime(2026, 3, 8, 9)), m(2, 1, at=datetime(2026, 3, 8, 20)), m(3, 2, at=datetime(2026, 4, 1, 9))]
    assert compute_stats("G", msgs).busiest_day == (date(2026, 3, 8), 2)


def test_tiny_group_has_no_crash():
    s = compute_stats("G", [m(1, 1, "salom"), m(2, 1, "")])
    assert s.total == 2
    assert s.top_talkers == [("P1", 2)]
    assert s.night_owl is None and s.top_emoji == [] and s.fastest_replier is None
    assert s.word_of_year is None  # "salom" alone appears once; needs at least 2 uses


def test_empty():
    s = compute_stats("G", [])
    assert s.total == 0 and s.top_talkers == [] and s.busiest_day is None
