from datetime import datetime, timezone

from sarhisob.schedule import Cooldown, recap_due, to_local


def test_to_local_is_utc_plus_5_naive():
    assert to_local(datetime(2026, 12, 31, 15, 0, tzinfo=timezone.utc)) == datetime(2026, 12, 31, 20, 0)


def test_recap_due_only_dec_31_from_20():
    assert recap_due(datetime(2026, 12, 31, 19, 59)) is None
    assert recap_due(datetime(2026, 12, 31, 20, 0)) == 2026
    assert recap_due(datetime(2026, 12, 31, 23, 59)) == 2026
    assert recap_due(datetime(2027, 1, 1, 0, 0)) is None
    assert recap_due(datetime(2026, 12, 15, 21, 0)) is None


def test_cooldown():
    c = Cooldown(600)
    assert c.wait_minutes(1, now=1000) == 0
    c.hit(1, now=1000)
    assert c.wait_minutes(1, now=1100) == 9  # ceil(500/60)
    assert c.wait_minutes(2, now=1100) == 0
    assert c.wait_minutes(1, now=1600) == 0
