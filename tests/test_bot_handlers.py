import asyncio
from datetime import datetime, timezone
from types import SimpleNamespace as NS

import pytest

import sarhisob.bot as b
from sarhisob.awards import AwardsStore
from sarhisob.db import UserDB
from sarhisob.live import LiveStore

CHAT = -100


@pytest.fixture(autouse=True)
def stores(tmp_path):
    b.db = UserDB(str(tmp_path / "u.db"))
    b.live = LiveStore(str(tmp_path / "l.db"))
    b.awards = AwardsStore(b.live.conn)
    b.BOT_USERNAME = "SarhisobBot"
    b.awaiting.clear()


def run(c):
    return asyncio.run(c)


class FakeBot:
    def __init__(self, members=None):
        self.sent = []
        self.members = members  # None = everyone is a member

    async def send_message(self, chat_id, text, **kw):
        self.sent.append(("msg", chat_id, text, kw.get("reply_markup")))

    async def send_photo(self, chat_id, photo, **kw):
        self.sent.append(("photo", chat_id, 1, None))

    async def send_media_group(self, chat_id, media):
        self.sent.append(("media", chat_id, len(media), None))

    async def get_chat_member(self, chat_id, user_id):
        ok = self.members is None or user_id in self.members
        return NS(status="member" if ok else "left")


class Out:
    """Collects what a handler replies or edits."""
    def __init__(self):
        self.texts, self.markups, self.alerts = [], [], []

    async def answer(self, text=None, reply_markup=None, show_alert=False, **kw):
        if text is not None:
            (self.alerts if show_alert else self.texts).append(text)
        self.markups.append(reply_markup)

    async def edit_text(self, text, reply_markup=None, **kw):
        self.texts.append(text)
        self.markups.append(reply_markup)


def user(uid, name=None, lang="uz"):
    return NS(id=uid, is_bot=False, full_name=name or f"User {uid}", language_code=lang)


def gmsg(i, uid, text="palov zo'r 😂"):
    return NS(chat=NS(id=CHAT, type="supergroup", title="10-B <sinf>"), from_user=user(uid), sender_chat=None,
              text=text, caption=None, message_id=i, date=datetime(2026, 12, 20, 10, tzinfo=timezone.utc),
              reply_to_message=None)


def add_bot(host=1, lang="uz"):
    ev = NS(chat=NS(id=CHAT, type="supergroup", title="10-B <sinf>"), from_user=user(host, "Host", lang),
            old_chat_member=NS(status="left"), new_chat_member=NS(status="member"))
    bot = FakeBot()
    run(b.on_added_or_removed(ev, bot))
    return bot


def cb(uid, data):
    out = Out()
    c = NS(data=data, from_user=user(uid), message=NS(chat=NS(id=uid, type="private"), edit_text=out.edit_text,
                                                       answer=out.answer, html_text="x"), answer=out.answer)
    return c, out


def pmsg(uid, text):
    out = Out()
    m = NS(chat=NS(id=uid, type="private"), from_user=user(uid), text=text, answer=out.answer)
    return m, out


def buttons(markup):
    return [bt for row in markup.inline_keyboard for bt in row]


def test_add_bot_sets_up_host_defaults_and_greets_with_buttons():
    bot = add_bot()
    assert b.awards.host_of(CHAT) == 1
    assert len(b.awards.nominations(CHAT)) == 8
    kind, chat, text, markup = bot.sent[0]
    assert "31-dekabr, 20:00" in text
    urls = [bt.url for bt in buttons(markup)]
    assert "https://t.me/SarhisobBot?start=v_-100" in urls and "https://t.me/SarhisobBot?start=h_-100" in urls


def test_group_messages_make_people_candidates_and_count():
    add_bot()
    run(b.on_group_message(gmsg(1, 2)))
    assert b.awards.is_member(CHAT, 2)
    assert b.live.stats(CHAT, 2026).total == 1


def test_vote_deep_link_rejects_non_members():
    add_bot()
    m, out = pmsg(5, "/start v_-100")
    run(b.on_start(m, NS(args="v_-100"), FakeBot(members={1, 2})))
    assert out.texts == [b.t("uz", "not_member")]


def test_full_vote_flow_and_no_self_vote():
    add_bot()
    for uid in (2, 3):
        run(b.on_group_message(gmsg(uid, uid)))
    m, out = pmsg(2, "/start v_-100")
    run(b.on_start(m, NS(args="v_-100"), FakeBot()))
    nom = b.awards.nominations(CHAT)[0]
    c, o = cb(2, f"vn:{nom.id}:0")
    run(b.on_pick_nom(c))
    cand_ids = [int(bt.callback_data.split(":")[2]) for bt in buttons([mk for mk in o.markups if mk][-1]) if bt.callback_data.startswith("vv:")]
    assert 2 not in cand_ids and 3 in cand_ids and 1 in cand_ids
    c, o = cb(2, f"vv:{nom.id}:3")
    run(b.on_vote(c))
    assert b.awards.my_votes(CHAT, 2) == {nom.id: 3}
    c, o = cb(2, f"vv:{nom.id}:2")
    run(b.on_vote(c))
    assert o.alerts == [b.t("uz", "vote_self")]


def test_host_panel_only_for_host():
    add_bot(host=1)
    m, out = pmsg(2, "/start h_-100")
    run(b.on_start(m, NS(args="h_-100"), FakeBot()))
    assert out.texts == [b.t("uz", "host_only")]
    c, o = cb(2, f"ha:{CHAT}")
    run(b.on_host_action(c, FakeBot()))
    assert o.alerts == [b.t("uz", "host_only")]
    assert len(b.awards.nominations(CHAT)) == 8  # nothing revealed


def test_proposal_goes_to_host_and_approval_activates_it():
    add_bot(host=1)
    run(b.on_group_message(gmsg(1, 3)))
    c, o = cb(3, f"pp:{CHAT}")
    run(b.on_propose(c))
    m, out = pmsg(3, "Doim <b>kechikadi</b>")
    bot = FakeBot()
    run(b.on_awaited_text(m, bot))
    pending = b.awards.nominations(CHAT, ("pending",))
    assert len(pending) == 1 and out.texts == [b.t("uz", "propose_sent")]
    host_msg = bot.sent[0]
    assert host_msg[1] == 1 and "&lt;b&gt;" in host_msg[2]  # user text is escaped
    c, o = cb(3, f"pa:{pending[0].id}")  # not the host
    run(b.on_nom_decision(c))
    assert b.awards.nomination(pending[0].id).status == "pending"
    c, o = cb(1, f"pa:{pending[0].id}")
    run(b.on_nom_decision(c))
    assert b.awards.nomination(pending[0].id).status == "active"


def test_host_adds_nomination_directly():
    add_bot(host=1)
    c, o = cb(1, f"hadd:{CHAT}")
    run(b.on_host_action(c, FakeBot()))
    m, out = pmsg(1, "Stiker qiroli")
    run(b.on_awaited_text(m, FakeBot()))
    assert "Stiker qiroli" in [n.title for n in b.awards.nominations(CHAT)]


def test_host_sets_manual_then_reveals_next_then_all():
    add_bot(host=1)
    for i, uid in enumerate((2, 3, 4)):
        run(b.on_group_message(gmsg(i, uid)))
    nom = b.awards.nominations(CHAT)[0]
    b.awards.vote(nom.id, 2, 3)
    c, o = cb(1, f"hs:{CHAT}:man")
    run(b.on_set_time(c))
    assert b.awards.reveal_at(CHAT) is None
    bot = FakeBot()
    c, o = cb(1, f"hn:{CHAT}")
    run(b.on_host_action(c, bot))
    assert [s[0] for s in bot.sent] == ["msg", "photo"]
    assert b.awards.nomination(nom.id).status == "revealed"
    bot = FakeBot()
    c, o = cb(1, f"ha:{CHAT}")
    run(b.on_host_action(c, bot))
    kinds = [s[0] for s in bot.sent]
    assert kinds[0] == "media" and kinds[-1] == "msg"  # no second intro, cards, then finale
    assert b.awards.nominations(CHAT) == []
    c, o = cb(1, f"ha:{CHAT}")
    run(b.on_host_action(c, FakeBot()))
    assert o.alerts == [b.t("uz", "nothing_left")]


def test_auto_reveal_uses_due_time(monkeypatch):
    add_bot(host=1)
    assert b.awards.due_reveals(datetime(2026, 12, 31, 20, 0)) == [CHAT]


def test_removed_from_group_forgets_everything():
    add_bot()
    run(b.on_group_message(gmsg(1, 2)))
    ev = NS(chat=NS(id=CHAT, type="supergroup", title="x"), from_user=user(1),
            old_chat_member=NS(status="member"), new_chat_member=NS(status="kicked"))
    run(b.on_added_or_removed(ev, FakeBot()))
    assert b.awards.host_of(CHAT) is None and b.live.stats(CHAT, 2026).total == 0


def test_reveal_presets_only_future():
    codes = [c for c, _ in b.reveal_presets(datetime(2026, 12, 26, 12))]
    assert codes == ["d28", "d31", "j1"]
    assert b.default_reveal(datetime(2026, 12, 15)) == datetime(2026, 12, 31, 20)
    assert b.default_reveal(datetime(2026, 12, 31, 21)) == datetime(2027, 12, 31, 20)
