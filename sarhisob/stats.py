"""Turn a list of messages into the numbers shown on the recap cards."""
from __future__ import annotations

import re
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import date
from statistics import median

import emoji

from .parse import Msg
from .stopwords import STOPWORDS

_URL = re.compile(r"https?://\S+|www\.\S+|t\.me/\S+", re.I)
_MENTION = re.compile(r"@\w+")
_APOS = re.compile(r"[ʻʼ‘’`´]")
_WORD = re.compile(r"[^\W\d_](?:[^\W\d_]|')*[^\W\d_]|[^\W\d_]")

MIN_REPLIES = 5
MIN_WORD_USES = 2


@dataclass
class Stats:
    group: str
    total: int
    top_talkers: list[tuple[str, int]] = field(default_factory=list)  # up to 3
    night_owl: tuple[str, int] | None = None
    top_emoji: list[tuple[str, int]] = field(default_factory=list)  # up to 3
    word_of_year: str | None = None
    fastest_replier: tuple[str, float] | None = None  # median seconds
    busiest_day: tuple[date, int] | None = None


def extract_emojis(text: str) -> list[str]:
    return [e["emoji"] for e in emoji.emoji_list(text)]


def extract_words(text: str):
    text = _MENTION.sub(" ", _URL.sub(" ", text))
    text = _APOS.sub("'", text).lower()
    for w in _WORD.findall(text):
        if len(w) >= 4 and w not in STOPWORDS:
            yield w


def compute_stats(group: str, msgs: list[Msg]) -> Stats:
    names: dict[str, str] = {}
    per_author: Counter[str] = Counter()
    night: Counter[str] = Counter()
    emojis: Counter[str] = Counter()
    words: Counter[str] = Counter()
    days: Counter[date] = Counter()
    by_id = {m.id: m for m in msgs}
    reply_secs: dict[str, list[float]] = defaultdict(list)

    for m in msgs:
        names[m.author_id] = m.author
        per_author[m.author_id] += 1
        days[m.date.date()] += 1
        if m.date.hour < 5:
            night[m.author_id] += 1
        if m.text:
            emojis.update(extract_emojis(m.text))
            words.update(extract_words(m.text))
        orig = by_id.get(m.reply_to) if m.reply_to is not None else None
        if orig and orig.author_id != m.author_id:
            delta = (m.date - orig.date).total_seconds()
            if delta >= 0:
                reply_secs[m.author_id].append(delta)

    def named(c: Counter, n: int):
        return [(names[k], v) for k, v in c.most_common(n)]

    fast = [(median(v), k) for k, v in reply_secs.items() if len(v) >= MIN_REPLIES]
    fastest = min(fast) if fast else None
    word = words.most_common(1)

    return Stats(
        group=group,
        total=len(msgs),
        top_talkers=named(per_author, 3),
        night_owl=named(night, 1)[0] if night else None,
        top_emoji=emojis.most_common(3),
        word_of_year=word[0][0] if word and word[0][1] >= MIN_WORD_USES else None,
        fastest_replier=(names[fastest[1]], float(fastest[0])) if fastest else None,
        busiest_day=days.most_common(1)[0] if days else None,
    )
