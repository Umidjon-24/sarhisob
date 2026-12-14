"""Tiny user table. Stores no chat content, only who used the bot."""
from __future__ import annotations

import sqlite3
import time


class UserDB:
    def __init__(self, path: str):
        self.conn = sqlite3.connect(path, check_same_thread=False)
        self.conn.execute(
            """CREATE TABLE IF NOT EXISTS users (
                user_id INTEGER PRIMARY KEY,
                lang TEXT NOT NULL,
                news_consent INTEGER NOT NULL DEFAULT 0,
                recaps_made INTEGER NOT NULL DEFAULT 0,
                first_seen INTEGER NOT NULL
            )"""
        )
        self.conn.commit()

    def upsert(self, user_id: int, lang: str) -> None:
        self.conn.execute(
            "INSERT INTO users (user_id, lang, first_seen) VALUES (?, ?, ?) "
            "ON CONFLICT(user_id) DO UPDATE SET lang = excluded.lang",
            (user_id, lang, int(time.time())),
        )
        self.conn.commit()

    def _one(self, sql: str, user_id: int):
        row = self.conn.execute(sql, (user_id,)).fetchone()
        return row[0] if row else None

    def get_lang(self, user_id: int) -> str | None:
        return self._one("SELECT lang FROM users WHERE user_id = ?", user_id)

    def set_consent(self, user_id: int, yes: bool) -> None:
        self.conn.execute("UPDATE users SET news_consent = ? WHERE user_id = ?", (int(yes), user_id))
        self.conn.commit()

    def consent(self, user_id: int) -> bool:
        return bool(self._one("SELECT news_consent FROM users WHERE user_id = ?", user_id))

    def inc_recaps(self, user_id: int) -> None:
        self.conn.execute("UPDATE users SET recaps_made = recaps_made + 1 WHERE user_id = ?", (user_id,))
        self.conn.commit()

    def recaps(self, user_id: int) -> int:
        return self._one("SELECT recaps_made FROM users WHERE user_id = ?", user_id) or 0

    def count(self) -> int:
        return self.conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
