import json
from datetime import datetime
from pathlib import Path

import pytest

from sarhisob.parse import Msg, NotAGroupExport, parse_export

FIX = Path(__file__).parent / "fixtures" / "small_group.json"


def load():
    return FIX.read_bytes()


def test_returns_group_name():
    name, _ = parse_export(load())
    assert name == "10-B sinf"


def test_joins_list_text():
    _, msgs = parse_export(load())
    m = next(m for m in msgs if m.id == 4)
    assert m.text == "Sizga ham muborak 🎉"
    assert m.author == "Дилноза"
    assert m.author_id == "user2"
    assert m.reply_to == 3
    assert m.date == datetime(2026, 1, 1, 0, 31, 10)


def test_skips_service_and_authorless():
    _, msgs = parse_export(load())
    ids = {m.id for m in msgs}
    assert 1 not in ids  # service
    assert 6 not in ids  # from is null (deleted account)
    assert 8 not in ids  # channel post, not a person


def test_keeps_media_message_with_empty_text():
    _, msgs = parse_export(load())
    m = next(m for m in msgs if m.id == 7)
    assert m.text == ""


def test_filters_year():
    _, msgs = parse_export(load())
    assert 2 not in {m.id for m in msgs}
    assert all(m.date.year == 2026 for m in msgs)
    _, msgs25 = parse_export(load(), year=2025)
    assert [m.id for m in msgs25] == [2]


def test_rejects_personal_chat():
    data = json.loads(load())
    data["type"] = "personal_chat"
    with pytest.raises(NotAGroupExport):
        parse_export(json.dumps(data).encode())


@pytest.mark.parametrize("raw", [b"not json", b"{}", b"[]", b'{"type": "private_group"}', "﻿{}".encode()])
def test_rejects_garbage(raw):
    with pytest.raises(NotAGroupExport):
        parse_export(raw)


def test_accepts_utf8_bom():
    name, _ = parse_export(b"\xef\xbb\xbf" + load())
    assert name == "10-B sinf"


@pytest.mark.parametrize("t", ["private_group", "private_supergroup", "public_supergroup"])
def test_accepted_group_types(t):
    data = json.loads(load())
    data["type"] = t
    name, msgs = parse_export(json.dumps(data).encode())
    assert msgs
