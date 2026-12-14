"""Group awards: nominations, members, anonymous votes and reveal timing."""
from __future__ import annotations

import sqlite3
import time
from dataclasses import dataclass
from datetime import datetime

MAX_NOMS = 15
MAX_TITLE = 60

SCHEMA = """
CREATE TABLE IF NOT EXISTS aw_groups (chat_id INTEGER PRIMARY KEY, host_id INTEGER NOT NULL,
    reveal_at TEXT, created INTEGER);
CREATE TABLE IF NOT EXISTS aw_members (chat_id INTEGER, user_id INTEGER, name TEXT, last_seen INTEGER,
    PRIMARY KEY (chat_id, user_id));
CREATE TABLE IF NOT EXISTS aw_noms (id INTEGER PRIMARY KEY AUTOINCREMENT, chat_id INTEGER, title TEXT,
    status TEXT NOT NULL, proposed_by INTEGER);
CREATE TABLE IF NOT EXISTS aw_votes (nom_id INTEGER, voter_id INTEGER, candidate_id INTEGER,
    PRIMARY KEY (nom_id, voter_id));
"""


class VoteError(Exception):
    """A vote or nomination that breaks the rules."""


@dataclass(frozen=True)
class Nom:
    id: int
    chat_id: int
    title: str
    status: str  # active | pending | revealed | deleted


class AwardsStore:
    def __init__(self, conn: sqlite3.Connection):
        self.conn = conn
        conn.executescript(SCHEMA)

    # groups ----------------------------------------------------------------
    def setup(self, chat_id: int, host_id: int, host_name: str, titles: list[str], reveal_at: datetime | None) -> None:
        c = self.conn
        exists = c.execute("SELECT 1 FROM aw_groups WHERE chat_id = ?", (chat_id,)).fetchone()
        if not exists:
            c.execute("INSERT INTO aw_groups VALUES (?, ?, ?, ?)",
                      (chat_id, host_id, reveal_at.isoformat() if reveal_at else None, int(time.time())))
            for title in titles:
                c.execute("INSERT INTO aw_noms (chat_id, title, status, proposed_by) VALUES (?, ?, 'active', ?)",
                          (chat_id, title, host_id))
        c.commit()
        self.touch_member(chat_id, host_id, host_name)

    def host_of(self, chat_id: int) -> int | None:
        row = self.conn.execute("SELECT host_id FROM aw_groups WHERE chat_id = ?", (chat_id,)).fetchone()
        return row[0] if row else None

    def reveal_at(self, chat_id: int) -> datetime | None:
        row = self.conn.execute("SELECT reveal_at FROM aw_groups WHERE chat_id = ?", (chat_id,)).fetchone()
        return datetime.fromisoformat(row[0]) if row and row[0] else None

    def set_reveal(self, chat_id: int, at: datetime | None) -> None:
        self.conn.execute("UPDATE aw_groups SET reveal_at = ? WHERE chat_id = ?",
                          (at.isoformat() if at else None, chat_id))
        self.conn.commit()

    def due_reveals(self, now: datetime) -> list[int]:
        rows = self.conn.execute(
            "SELECT g.chat_id FROM aw_groups g WHERE g.reveal_at IS NOT NULL AND g.reveal_at <= ? "
            "AND EXISTS (SELECT 1 FROM aw_noms n WHERE n.chat_id = g.chat_id AND n.status = 'active')",
            (now.isoformat(),)).fetchall()
        return [r[0] for r in rows]

    def forget(self, chat_id: int) -> None:
        c = self.conn
        c.execute("DELETE FROM aw_votes WHERE nom_id IN (SELECT id FROM aw_noms WHERE chat_id = ?)", (chat_id,))
        for table in ("aw_noms", "aw_members", "aw_groups"):
            c.execute(f"DELETE FROM {table} WHERE chat_id = ?", (chat_id,))
        c.commit()

    # members ---------------------------------------------------------------
    def touch_member(self, chat_id: int, user_id: int, name: str) -> None:
        self.conn.execute(
            "INSERT INTO aw_members VALUES (?, ?, ?, ?) ON CONFLICT DO UPDATE SET name = excluded.name, "
            "last_seen = excluded.last_seen", (chat_id, user_id, name, int(time.time())))
        self.conn.commit()

    def is_member(self, chat_id: int, user_id: int) -> bool:
        return self.conn.execute("SELECT 1 FROM aw_members WHERE chat_id = ? AND user_id = ?",
                                 (chat_id, user_id)).fetchone() is not None

    def candidates(self, chat_id: int, exclude: int | None, offset: int, limit: int) -> tuple[list[tuple[int, str]], int]:
        ex = exclude if exclude is not None else 0
        total = self.conn.execute("SELECT COUNT(*) FROM aw_members WHERE chat_id = ? AND user_id != ?",
                                  (chat_id, ex)).fetchone()[0]
        rows = self.conn.execute(
            "SELECT user_id, name FROM aw_members WHERE chat_id = ? AND user_id != ? "
            "ORDER BY last_seen DESC, user_id LIMIT ? OFFSET ?", (chat_id, ex, limit, offset)).fetchall()
        return [(r[0], r[1]) for r in rows], total

    # nominations -------------------------------------------------------------
    def nominations(self, chat_id: int, statuses: tuple[str, ...] = ("active",)) -> list[Nom]:
        marks = ",".join("?" * len(statuses))
        rows = self.conn.execute(f"SELECT id, chat_id, title, status FROM aw_noms WHERE chat_id = ? "
                                 f"AND status IN ({marks}) ORDER BY id", (chat_id, *statuses)).fetchall()
        return [Nom(*r) for r in rows]

    def nomination(self, nom_id: int) -> Nom | None:
        row = self.conn.execute("SELECT id, chat_id, title, status FROM aw_noms WHERE id = ?", (nom_id,)).fetchone()
        return Nom(*row) if row else None

    def add_nomination(self, chat_id: int, title: str, by: int, approved: bool) -> int:
        title = " ".join(title.split())
        if not title or len(title) > MAX_TITLE:
            raise VoteError("bad title")
        if len(self.nominations(chat_id, ("active", "pending"))) >= MAX_NOMS:
            raise VoteError("too many")
        cur = self.conn.execute("INSERT INTO aw_noms (chat_id, title, status, proposed_by) VALUES (?, ?, ?, ?)",
                                (chat_id, title, "active" if approved else "pending", by))
        self.conn.commit()
        return cur.lastrowid

    def set_nom_status(self, nom_id: int, status: str) -> None:
        self.conn.execute("UPDATE aw_noms SET status = ? WHERE id = ?", (status, nom_id))
        self.conn.commit()

    def next_unrevealed(self, chat_id: int) -> Nom | None:
        active = self.nominations(chat_id)
        return active[0] if active else None

    # votes -------------------------------------------------------------------
    def vote(self, nom_id: int, voter_id: int, candidate_id: int) -> None:
        nom = self.nomination(nom_id)
        if nom is None or nom.status != "active":
            raise VoteError("closed")
        if voter_id == candidate_id:
            raise VoteError("self")
        if not self.is_member(nom.chat_id, candidate_id):
            raise VoteError("not a member")
        self.conn.execute("INSERT INTO aw_votes VALUES (?, ?, ?) ON CONFLICT DO UPDATE SET "
                          "candidate_id = excluded.candidate_id", (nom_id, voter_id, candidate_id))
        self.conn.commit()

    def my_votes(self, chat_id: int, voter_id: int) -> dict[int, int]:
        rows = self.conn.execute("SELECT v.nom_id, v.candidate_id FROM aw_votes v JOIN aw_noms n ON n.id = v.nom_id "
                                 "WHERE n.chat_id = ? AND v.voter_id = ?", (chat_id, voter_id)).fetchall()
        return dict(rows)

    def voter_count(self, chat_id: int) -> int:
        return self.conn.execute("SELECT COUNT(DISTINCT v.voter_id) FROM aw_votes v JOIN aw_noms n ON n.id = v.nom_id "
                                 "WHERE n.chat_id = ?", (chat_id,)).fetchone()[0]

    def results(self, nom_id: int) -> tuple[list[tuple[str, int]], int]:
        rows = self.conn.execute(
            "SELECT m.name, COUNT(*) AS c FROM aw_votes v JOIN aw_noms n ON n.id = v.nom_id "
            "JOIN aw_members m ON m.chat_id = n.chat_id AND m.user_id = v.candidate_id "
            "WHERE v.nom_id = ? GROUP BY v.candidate_id ORDER BY c DESC, m.name", (nom_id,)).fetchall()
        return [(r[0], r[1]) for r in rows], sum(r[1] for r in rows)
