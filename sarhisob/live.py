"""Count group activity live, as messages arrive. Stores counters only, never message text."""
from __future__ import annotations

import sqlite3
import time
from datetime import date, datetime

from .stats import MIN_REPLIES, MIN_WORD_USES, Stats, extract_emojis, extract_words

MAX_REPLY_SECS = 3600  # a reply after an hour is not "fast" or "slow", it's a new conversation

SCHEMA = """
CREATE TABLE IF NOT EXISTS chats (chat_id INTEGER PRIMARY KEY, title TEXT, lang TEXT NOT NULL DEFAULT 'uz',
    added_at INTEGER, recap_year INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS people (chat_id INTEGER, year INTEGER, user_id INTEGER, name TEXT,
    msgs INTEGER NOT NULL DEFAULT 0, night INTEGER NOT NULL DEFAULT 0,
    replies INTEGER NOT NULL DEFAULT 0, reply_secs REAL NOT NULL DEFAULT 0,
    PRIMARY KEY (chat_id, year, user_id));
CREATE TABLE IF NOT EXISTS emojis (chat_id INTEGER, year INTEGER, emoji TEXT, n INTEGER, PRIMARY KEY (chat_id, year, emoji));
CREATE TABLE IF NOT EXISTS words (chat_id INTEGER, year INTEGER, word TEXT, n INTEGER, PRIMARY KEY (chat_id, year, word));
CREATE TABLE IF NOT EXISTS days (chat_id INTEGER, day TEXT, n INTEGER, PRIMARY KEY (chat_id, day));
CREATE TABLE IF NOT EXISTS recent (chat_id INTEGER, msg_id INTEGER, user_id INTEGER, ts REAL, PRIMARY KEY (chat_id, msg_id));
"""


class LiveStore:
    def __init__(self, path: str, recent_keep: int = 3000):
        self.conn = sqlite3.connect(path, check_same_thread=False)
        self.conn.executescript(SCHEMA)
        self.recent_keep = recent_keep

    # chats ---------------------------------------------------------------
    def add_chat(self, chat_id: int, title: str, lang: str) -> None:
        self.conn.execute(
            "INSERT INTO chats (chat_id, title, lang, added_at) VALUES (?, ?, ?, ?) "
            "ON CONFLICT(chat_id) DO UPDATE SET title = excluded.title",
            (chat_id, title, lang, int(time.time())))
        self.conn.commit()

    def chat_lang(self, chat_id: int) -> str | None:
        row = self.conn.execute("SELECT lang FROM chats WHERE chat_id = ?", (chat_id,)).fetchone()
        return row[0] if row else None

    def set_chat_lang(self, chat_id: int, lang: str) -> None:
        self.conn.execute("UPDATE chats SET lang = ? WHERE chat_id = ?", (lang, chat_id))
        self.conn.commit()

    def chats_needing_recap(self, year: int, min_msgs: int) -> list[int]:
        rows = self.conn.execute(
            "SELECT c.chat_id FROM chats c JOIN people p ON p.chat_id = c.chat_id AND p.year = ? "
            "WHERE c.recap_year < ? GROUP BY c.chat_id HAVING SUM(p.msgs) >= ?", (year, year, min_msgs)).fetchall()
        return [r[0] for r in rows]

    def mark_recap_sent(self, chat_id: int, year: int) -> None:
        self.conn.execute("UPDATE chats SET recap_year = ? WHERE chat_id = ?", (year, chat_id))
        self.conn.commit()

    def forget_chat(self, chat_id: int) -> None:
        for table in ("chats", "people", "emojis", "words", "days", "recent"):
            self.conn.execute(f"DELETE FROM {table} WHERE chat_id = ?", (chat_id,))
        self.conn.commit()

    # messages ------------------------------------------------------------
    def record(self, *, chat_id: int, title: str, user_id: int, name: str, at: datetime,
               text: str, msg_id: int, reply_to: int | None) -> None:
        c = self.conn
        y = at.year
        c.execute("INSERT INTO chats (chat_id, title, added_at) VALUES (?, ?, ?) "
                  "ON CONFLICT(chat_id) DO UPDATE SET title = excluded.title", (chat_id, title, int(time.time())))
        c.execute(
            "INSERT INTO people (chat_id, year, user_id, name, msgs, night) VALUES (?, ?, ?, ?, 1, ?) "
            "ON CONFLICT DO UPDATE SET name = excluded.name, msgs = msgs + 1, night = night + excluded.night",
            (chat_id, y, user_id, name, int(at.hour < 5)))
        c.execute("INSERT INTO days VALUES (?, ?, 1) ON CONFLICT DO UPDATE SET n = n + 1",
                  (chat_id, at.date().isoformat()))
        if text:
            for e in extract_emojis(text):
                c.execute("INSERT INTO emojis VALUES (?, ?, ?, 1) ON CONFLICT DO UPDATE SET n = n + 1", (chat_id, y, e))
            for w in extract_words(text):
                c.execute("INSERT INTO words VALUES (?, ?, ?, 1) ON CONFLICT DO UPDATE SET n = n + 1", (chat_id, y, w))
        if reply_to is not None:
            row = c.execute("SELECT user_id, ts FROM recent WHERE chat_id = ? AND msg_id = ?", (chat_id, reply_to)).fetchone()
            if row and row[0] != user_id:
                delta = at.timestamp() - row[1]
                if 0 <= delta <= MAX_REPLY_SECS:
                    c.execute("UPDATE people SET replies = replies + 1, reply_secs = reply_secs + ? "
                              "WHERE chat_id = ? AND year = ? AND user_id = ?", (delta, chat_id, y, user_id))
        c.execute("INSERT OR REPLACE INTO recent VALUES (?, ?, ?, ?)", (chat_id, msg_id, user_id, at.timestamp()))
        if msg_id % self.recent_keep == 0:
            self._prune(chat_id)
        c.commit()

    def _prune(self, chat_id: int) -> None:
        self.conn.execute(
            "DELETE FROM recent WHERE chat_id = ? AND msg_id NOT IN "
            "(SELECT msg_id FROM recent WHERE chat_id = ? ORDER BY msg_id DESC LIMIT ?)",
            (chat_id, chat_id, self.recent_keep))

    # stats ---------------------------------------------------------------
    def stats(self, chat_id: int, year: int) -> Stats:
        c = self.conn
        title = (c.execute("SELECT title FROM chats WHERE chat_id = ?", (chat_id,)).fetchone() or [""])[0]
        people = c.execute("SELECT name, msgs, night, replies, reply_secs FROM people "
                           "WHERE chat_id = ? AND year = ? ORDER BY msgs DESC, user_id", (chat_id, year)).fetchall()
        total = sum(p[1] for p in people)
        owl = max(people, key=lambda p: p[2], default=None)
        fast = [(p[4] / p[3], p[0]) for p in people if p[3] >= MIN_REPLIES]
        emojis = c.execute("SELECT emoji, n FROM emojis WHERE chat_id = ? AND year = ? ORDER BY n DESC, emoji LIMIT 3",
                           (chat_id, year)).fetchall()
        word = c.execute("SELECT word, n FROM words WHERE chat_id = ? AND year = ? ORDER BY n DESC, word LIMIT 1",
                         (chat_id, year)).fetchone()
        day = c.execute("SELECT day, n FROM days WHERE chat_id = ? AND day LIKE ? ORDER BY n DESC, day LIMIT 1",
                        (chat_id, f"{year}-%")).fetchone()
        best = min(fast) if fast else None
        return Stats(
            group=title or "",
            total=total,
            top_talkers=[(p[0], p[1]) for p in people[:3]],
            night_owl=(owl[0], owl[2]) if owl and owl[2] > 0 else None,
            top_emoji=[(e, n) for e, n in emojis],
            word_of_year=word[0] if word and word[1] >= MIN_WORD_USES else None,
            fastest_replier=(best[1], float(best[0])) if best else None,
            busiest_day=(date.fromisoformat(day[0]), day[1]) if day else None,
        )
