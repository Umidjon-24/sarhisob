"""Read a Telegram Desktop chat export (result.json) into plain messages."""
from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime

GROUP_TYPES = {"private_group", "private_supergroup", "public_supergroup"}


class NotAGroupExport(Exception):
    """The file is not a Telegram Desktop JSON export of a group chat."""


@dataclass(frozen=True)
class Msg:
    id: int
    author_id: str
    author: str
    date: datetime
    text: str
    reply_to: int | None


def _flatten(text) -> str:
    if isinstance(text, str):
        return text
    if isinstance(text, list):
        parts = []
        for p in text:
            if isinstance(p, str):
                parts.append(p)
            elif isinstance(p, dict):
                parts.append(str(p.get("text", "")))
        return "".join(parts)
    return ""


def parse_export(raw: bytes, year: int = 2026) -> tuple[str, list[Msg]]:
    try:
        data = json.loads(raw.decode("utf-8-sig"))
    except (UnicodeDecodeError, ValueError) as e:
        raise NotAGroupExport("not json") from e
    if not isinstance(data, dict) or data.get("type") not in GROUP_TYPES:
        raise NotAGroupExport("not a group export")
    messages = data.get("messages")
    if not isinstance(messages, list):
        raise NotAGroupExport("no messages")

    out: list[Msg] = []
    for m in messages:
        if not isinstance(m, dict) or m.get("type") != "message":
            continue
        author, author_id = m.get("from"), m.get("from_id")
        if not author or not isinstance(author_id, str) or not author_id.startswith("user"):
            continue
        try:
            date = datetime.fromisoformat(m["date"])
        except (KeyError, TypeError, ValueError):
            continue
        if date.year != year:
            continue
        reply = m.get("reply_to_message_id")
        out.append(Msg(
            id=int(m.get("id", 0)),
            author_id=author_id,
            author=str(author),
            date=date,
            text=_flatten(m.get("text", "")),
            reply_to=reply if isinstance(reply, int) else None,
        ))
    return str(data.get("name") or ""), out
