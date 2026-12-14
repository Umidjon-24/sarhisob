"""Export bytes in, card PNGs out. No Telegram code here, so it is easy to test."""
from __future__ import annotations

from .cards import render_cards
from .parse import parse_export
from .stats import compute_stats

YEAR = 2026


class EmptyExport(Exception):
    """A valid group export with no messages in the recap year."""


def make_recap(raw: bytes, lang: str, bot_username: str) -> list[bytes]:
    group, msgs = parse_export(raw, year=YEAR)
    if not msgs:
        raise EmptyExport(group)
    return render_cards(compute_stats(group, msgs), lang, bot_username)
