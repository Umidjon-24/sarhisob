"""Feed real Telegram updates through aiogram's dispatcher to check filters and routing."""
import asyncio
from datetime import datetime, timezone

import pytest
from aiogram import Bot, Dispatcher
from aiogram.methods import GetChatMember, SendMessage
from aiogram.types import ChatMemberMember, Update, User

import sarhisob.bot as b
from sarhisob.awards import AwardsStore
from sarhisob.db import UserDB
from sarhisob.live import LiveStore

CHAT = -1001234


class CaptureBot(Bot):
    def __init__(self):
        super().__init__("42:TEST")
        self.calls = []

    async def __call__(self, method, request_timeout=None):
        self.calls.append(method)
        if isinstance(method, GetChatMember):
            return ChatMemberMember(user=User(id=method.user_id, is_bot=False, first_name="x"))
        return True


@pytest.fixture
def env(tmp_path):
    b.db = UserDB(str(tmp_path / "u.db"))
    b.live = LiveStore(str(tmp_path / "l.db"))
    b.awards = AwardsStore(b.live.conn)
    b.BOT_USERNAME = "SarhisobBot"
    b.awaiting.clear()
    dp = Dispatcher()
    dp.include_router(b.router)
    return dp, CaptureBot()


TS = int(datetime(2026, 12, 20, 10, tzinfo=timezone.utc).timestamp())


def msg_update(uid, chat_id, chat_type, text, mid=1):
    chat = {"id": chat_id, "type": chat_type}
    if chat_type != "private":
        chat["title"] = "10-B"
    else:
        chat["first_name"] = "U"
    return Update.model_validate({"update_id": mid, "message": {
        "message_id": mid, "date": TS, "chat": chat, "text": text,
        "from": {"id": uid, "is_bot": False, "first_name": f"U{uid}", "language_code": "en"},
        **({"entities": [{"type": "bot_command", "offset": 0, "length": len(text.split()[0])}]} if text.startswith("/") else {}),
    }})


def added_update():
    u = {"id": 1, "is_bot": False, "first_name": "Host", "language_code": "en"}
    me = {"id": 42, "is_bot": True, "first_name": "Sarhisob"}
    return Update.model_validate({"update_id": 100, "my_chat_member": {
        "chat": {"id": CHAT, "type": "supergroup", "title": "10-B"}, "from": u, "date": TS,
        "old_chat_member": {"status": "left", "user": me},
        "new_chat_member": {"status": "member", "user": me}}})


def texts(bot):
    return [c.text for c in bot.calls if isinstance(c, SendMessage)]


def test_end_to_end_routing(env):
    dp, bot = env

    async def go():
        await dp.feed_update(bot, added_update())
        assert "this group's 2026 awards" in texts(bot)[-1]
        await dp.feed_update(bot, msg_update(2, CHAT, "supergroup", "hello there friends", 2))
        assert b.awards.is_member(CHAT, 2)
        await dp.feed_update(bot, msg_update(2, 2, "private", f"/start v_{CHAT}", 3))
        assert "pick a nomination" in texts(bot)[-1]
        b.awaiting[2] = ("propose", CHAT)
        await dp.feed_update(bot, msg_update(2, 2, "private", "Always late again", 4))
        assert b.awards.nominations(CHAT, ("pending",))[0].title == "Always late again"
        await dp.feed_update(bot, msg_update(3, 3, "private", "random text", 5))
        assert "Add me to a group" in texts(bot)[-1]
        n_before = len(bot.calls)
        await dp.feed_update(bot, msg_update(2, CHAT, "supergroup", "just chatting", 6))
        assert len(bot.calls) == n_before  # bot stays quiet on normal group messages

    asyncio.run(go())
