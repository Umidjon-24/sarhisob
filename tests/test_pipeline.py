import io
from pathlib import Path

import pytest
from PIL import Image

from sarhisob.parse import NotAGroupExport
from sarhisob.pipeline import EmptyExport, make_recap

FIX = (Path(__file__).parent / "fixtures" / "small_group.json").read_bytes()


def test_make_recap_on_fixture():
    cards = make_recap(FIX, "uz", "SarhisobBot")
    assert 3 <= len(cards) <= 8
    assert all(Image.open(io.BytesIO(c)).size == (1080, 1920) for c in cards)


def test_make_recap_garbage_raises():
    with pytest.raises(NotAGroupExport):
        make_recap(b"hello", "en", "SarhisobBot")


def test_make_recap_no_2026_messages_raises_empty():
    raw = b'{"name": "G", "type": "private_group", "messages": []}'
    with pytest.raises(EmptyExport):
        make_recap(raw, "ru", "SarhisobBot")
