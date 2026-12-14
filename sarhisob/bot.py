"""Telegram bot: Sarhisob group awards.

- Someone adds the bot to a group and becomes its host.
- Members vote anonymously in private chat (deep link from the group).
- The host picks when winners are revealed (one by one, all at once, or a set time;
  default Dec 31 20:00 Tashkent). Winner cards go to the group, plus live group stats.
- Extra: a Telegram Desktop JSON export sent in private chat gets a full-year stats recap.
"""
from __future__ import annotations

import asyncio
import html
import logging
import os
import tempfile
from datetime import datetime
from pathlib import Path
from urllib.parse import quote

from aiogram import Bot, Dispatcher, F, Router
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ChatMemberStatus, ParseMode
from aiogram.filters import Command, CommandObject, CommandStart
from aiogram.types import (BufferedInputFile, CallbackQuery, ChatMemberUpdated, InlineKeyboardButton,
                           InlineKeyboardMarkup, InputMediaPhoto, Message)

from .awards import AwardsStore, VoteError
from .cards import render_award_card, render_cards
from .db import UserDB
from .env import load_env_file
from .live import LiveStore
from .parse import NotAGroupExport
from .pipeline import EmptyExport, make_recap
from .schedule import Cooldown, now_local, to_local
from .texts import LANGS, default_nominations, format_when, pick_lang, t

log = logging.getLogger("sarhisob")

MAX_BYTES = 20 * 1024 * 1024  # Bot API getFile limit
MIN_LIVE_MSGS = 10            # group stats cards only once there is something to show
PAGE = 8                      # candidates per page
LANG_NAMES = {"uz": "🇺🇿 O'zbekcha", "ru": "🇷🇺 Русский", "en": "🇬🇧 English"}
GROUPS = {"group", "supergroup"}
GONE = (ChatMemberStatus.LEFT, ChatMemberStatus.KICKED)

router = Router()
db: UserDB
live: LiveStore
awards: AwardsStore
BOT_USERNAME = ""
status_cooldown = Cooldown(60)
awaiting: dict[int, tuple[str, int]] = {}  # user_id -> ("propose" | "add", chat_id)
_render_slots: asyncio.Semaphore | None = None


def slots() -> asyncio.Semaphore:
    global _render_slots
    if _render_slots is None:
        _render_slots = asyncio.Semaphore(int(os.getenv("RENDER_CONCURRENCY", "2")))
    return _render_slots


def btn(text: str, data: str | None = None, url: str | None = None) -> InlineKeyboardButton:
    return InlineKeyboardButton(text=text, callback_data=data) if data else InlineKeyboardButton(text=text, url=url)


def kb(*rows) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[list(r) for r in rows])


# languages -----------------------------------------------------------------
def user_lang(user) -> str:
    return db.get_lang(user.id) or pick_lang(user.language_code)


def group_lang(chat_id: int) -> str:
    return live.chat_lang(chat_id) or "uz"


def group_title(chat_id: int) -> str:
    """Group title, HTML-escaped for use inside messages."""
    row = live.conn.execute("SELECT title FROM chats WHERE chat_id = ?", (chat_id,)).fetchone()
    return html.escape((row[0] if row else "") or "—")


def esc(s: str) -> str:
    return html.escape(s, quote=False)


# links -----------------------------------------------------------------------
def add_group_url() -> str:
    return f"https://t.me/{BOT_USERNAME}?startgroup=true"


def vote_url(chat_id: int) -> str:
    return f"https://t.me/{BOT_USERNAME}?start=v_{chat_id}"


def host_url(chat_id: int) -> str:
    return f"https://t.me/{BOT_USERNAME}?start=h_{chat_id}"


def group_kb(chat_id: int, lang: str) -> InlineKeyboardMarkup:
    return kb([btn(t(lang, "vote_btn"), url=vote_url(chat_id))],
              [btn(t(lang, "host_btn"), url=host_url(chat_id))])


def add_group_kb(lang: str) -> InlineKeyboardMarkup:
    return kb([btn(t(lang, "add_group_btn"), url=add_group_url())])


def default_reveal(now: datetime) -> datetime:
    at = datetime(now.year, 12, 31, 20, 0)
    return at if at > now else datetime(now.year + 1, 12, 31, 20, 0)


def reveal_presets(now: datetime) -> list[tuple[str, datetime]]:
    y = now.year
    opts = [("d24", datetime(y, 12, 24, 20)), ("d28", datetime(y, 12, 28, 20)),
            ("d31", datetime(y, 12, 31, 20)), ("j1", datetime(y + 1, 1, 1, 0, 0))]
    return [(code, dt) for code, dt in opts if dt > now]


# group: added / removed ------------------------------------------------------
@router.my_chat_member(F.chat.type.in_(GROUPS))
async def on_added_or_removed(ev: ChatMemberUpdated, bot: Bot) -> None:
    new, old = ev.new_chat_member.status, ev.old_chat_member.status
    if new in (ChatMemberStatus.MEMBER, ChatMemberStatus.ADMINISTRATOR) and old in GONE:
        lang = user_lang(ev.from_user)
        db.upsert(ev.from_user.id, lang)
        live.add_chat(ev.chat.id, ev.chat.title or "", lang)
        awards.setup(ev.chat.id, host_id=ev.from_user.id, host_name=ev.from_user.full_name,
                     titles=default_nominations(lang), reveal_at=default_reveal(now_local()))
        when = format_when(awards.reveal_at(ev.chat.id), lang)
        await bot.send_message(ev.chat.id, t(lang, "group_hello", when=when), reply_markup=group_kb(ev.chat.id, lang))
    elif new in GONE:
        live.forget_chat(ev.chat.id)
        awards.forget(ev.chat.id)


# group: commands and messages ----------------------------------------------------
@router.message(Command("sarhisob", "vote", "ovoz"), F.chat.type.in_(GROUPS))
async def on_group_status(msg: Message) -> None:
    if status_cooldown.wait_minutes(msg.chat.id):
        return
    status_cooldown.hit(msg.chat.id)
    lang = group_lang(msg.chat.id)
    await msg.answer(t(lang, "group_status", n=awards.voter_count(msg.chat.id)), reply_markup=group_kb(msg.chat.id, lang))


@router.message(Command("lang"), F.chat.type.in_(GROUPS))
async def on_group_lang(msg: Message) -> None:
    rows = [[btn(LANG_NAMES[c], f"lang:{c}")] for c in LANGS]
    await msg.answer(t(group_lang(msg.chat.id), "lang_prompt"), reply_markup=kb(*rows))


@router.message(F.chat.type.in_(GROUPS))
async def on_group_message(msg: Message) -> None:
    u = msg.from_user
    if u is None or u.is_bot or msg.sender_chat is not None:
        return
    text = msg.text or msg.caption or ""
    if text.startswith("/"):
        return
    awards.touch_member(msg.chat.id, u.id, u.full_name)
    live.record(chat_id=msg.chat.id, title=msg.chat.title or "", user_id=u.id, name=u.full_name,
                at=to_local(msg.date), text=text, msg_id=msg.message_id,
                reply_to=msg.reply_to_message.message_id if msg.reply_to_message else None)


# private: start, deep links ----------------------------------------------------
async def is_group_member(bot: Bot, chat_id: int, user_id: int) -> bool:
    try:
        m = await bot.get_chat_member(chat_id, user_id)
    except Exception:
        return False
    return m.status not in GONE


@router.message(CommandStart(), F.chat.type == "private")
async def on_start(msg: Message, command: CommandObject, bot: Bot) -> None:
    lang = user_lang(msg.from_user)
    db.upsert(msg.from_user.id, lang)
    arg = command.args or ""
    try:
        kind, chat_id = arg.split("_", 1)
        chat_id = int(chat_id)
    except ValueError:
        kind, chat_id = "", 0
    if kind == "v" and awards.host_of(chat_id) is not None:
        if not await is_group_member(bot, chat_id, msg.from_user.id):
            await msg.answer(t(lang, "not_member"))
            return
        awards.touch_member(chat_id, msg.from_user.id, msg.from_user.full_name)
        text, markup = vote_menu(chat_id, msg.from_user.id, lang)
        await msg.answer(text, reply_markup=markup)
        return
    if kind == "h" and awards.host_of(chat_id) is not None:
        if awards.host_of(chat_id) != msg.from_user.id:
            await msg.answer(t(lang, "host_only"))
            return
        text, markup = host_panel(chat_id, lang)
        await msg.answer(text, reply_markup=markup)
        return
    if kind in ("v", "h"):
        await msg.answer(t(lang, "no_awards"))
        return
    rows = [[btn(t(lang, "add_group_btn"), url=add_group_url())]]
    if not db.consent(msg.from_user.id):
        rows.append([btn(t(lang, "news_consent_btn"), "consent")])
    await msg.answer(t(lang, "welcome") + "\n\n" + t(lang, "privacy"), reply_markup=kb(*rows))


@router.message(Command("lang"), F.chat.type == "private")
async def on_lang(msg: Message) -> None:
    rows = [[btn(LANG_NAMES[c], f"lang:{c}")] for c in LANGS]
    await msg.answer(t(user_lang(msg.from_user), "lang_prompt"), reply_markup=kb(*rows))


@router.callback_query(F.data.startswith("lang:"))
async def on_lang_pick(cb: CallbackQuery) -> None:
    code = cb.data.split(":", 1)[1]
    if code in LANGS:
        if cb.message.chat.type in GROUPS:
            live.add_chat(cb.message.chat.id, cb.message.chat.title or "", code)
            live.set_chat_lang(cb.message.chat.id, code)
        else:
            db.upsert(cb.from_user.id, code)
        await cb.message.edit_text(t(code, "lang_set"))
    await cb.answer()


@router.callback_query(F.data == "consent")
async def on_consent(cb: CallbackQuery) -> None:
    lang = user_lang(cb.from_user)
    db.upsert(cb.from_user.id, lang)
    db.set_consent(cb.from_user.id, True)
    await cb.message.edit_reply_markup(reply_markup=add_group_kb(lang))
    await cb.answer(t(lang, "news_consent_ok"))


# voting --------------------------------------------------------------------------
def vote_menu(chat_id: int, user_id: int, lang: str) -> tuple[str, InlineKeyboardMarkup]:
    mine = awards.my_votes(chat_id, user_id)
    noms = awards.nominations(chat_id)
    rows = [[btn(("✅ " if n.id in mine else "▫️ ") + n.title, f"vn:{n.id}:0")] for n in noms]
    rows.append([btn(t(lang, "propose_btn"), f"pp:{chat_id}")])
    if noms and all(n.id in mine for n in noms):
        text = t(lang, "all_voted", when=format_when(awards.reveal_at(chat_id), lang))
    else:
        text = t(lang, "vote_menu", group=group_title(chat_id))
    return text, kb(*rows)


@router.callback_query(F.data.startswith("vm:"))
async def on_vote_menu(cb: CallbackQuery) -> None:
    chat_id = int(cb.data.split(":")[1])
    text, markup = vote_menu(chat_id, cb.from_user.id, user_lang(cb.from_user))
    await cb.message.edit_text(text, reply_markup=markup)
    await cb.answer()


@router.callback_query(F.data.startswith("vn:"))
async def on_pick_nom(cb: CallbackQuery) -> None:
    _, nom_id, off = cb.data.split(":")
    lang = user_lang(cb.from_user)
    nom = awards.nomination(int(nom_id))
    if nom is None or nom.status != "active":
        await cb.answer(t(lang, "vote_closed"), show_alert=True)
        return
    if not awards.is_member(nom.chat_id, cb.from_user.id):
        await cb.answer(t(lang, "not_member"), show_alert=True)
        return
    off = int(off)
    cands, total = awards.candidates(nom.chat_id, exclude=cb.from_user.id, offset=off, limit=PAGE)
    if total == 0:
        await cb.answer(t(lang, "no_candidates"), show_alert=True)
        return
    current = awards.my_votes(nom.chat_id, cb.from_user.id).get(nom.id)
    rows = [[btn(("✅ " if uid == current else "") + name[:40], f"vv:{nom.id}:{uid}")] for uid, name in cands]
    nav = [btn(t(lang, "back_btn"), f"vm:{nom.chat_id}")]
    if total > PAGE:
        nav.append(btn(t(lang, "more_btn"), f"vn:{nom.id}:{off + PAGE if off + PAGE < total else 0}"))
    rows.append(nav)
    await cb.message.edit_text(t(lang, "vote_pick", title=esc(nom.title)), reply_markup=kb(*rows))
    await cb.answer()


@router.callback_query(F.data.startswith("vv:"))
async def on_vote(cb: CallbackQuery) -> None:
    _, nom_id, cand = cb.data.split(":")
    lang = user_lang(cb.from_user)
    nom = awards.nomination(int(nom_id))
    try:
        if nom is None or not awards.is_member(nom.chat_id, cb.from_user.id):
            raise VoteError("not a member")
        awards.vote(int(nom_id), cb.from_user.id, int(cand))
    except VoteError as e:
        key = "vote_self" if str(e) == "self" else "vote_closed"
        await cb.answer(t(lang, key), show_alert=True)
        return
    text, markup = vote_menu(nom.chat_id, cb.from_user.id, lang)
    await cb.message.edit_text(text, reply_markup=markup)
    await cb.answer(t(lang, "vote_saved"))


@router.callback_query(F.data.startswith("pp:"))
async def on_propose(cb: CallbackQuery) -> None:
    chat_id = int(cb.data.split(":")[1])
    if not awards.is_member(chat_id, cb.from_user.id):
        await cb.answer(t(user_lang(cb.from_user), "not_member"), show_alert=True)
        return
    awaiting[cb.from_user.id] = ("propose", chat_id)
    await cb.message.answer(t(user_lang(cb.from_user), "propose_ask"))
    await cb.answer()


# host panel ------------------------------------------------------------------------
def host_panel(chat_id: int, lang: str) -> tuple[str, InlineKeyboardMarkup]:
    text = t(lang, "host_panel", group=group_title(chat_id), voters=awards.voter_count(chat_id),
             noms=len(awards.nominations(chat_id)), when=format_when(awards.reveal_at(chat_id), lang))
    return text, kb([btn(t(lang, "reveal_next_btn"), f"hn:{chat_id}")],
                    [btn(t(lang, "reveal_all_btn"), f"ha:{chat_id}")],
                    [btn(t(lang, "time_btn"), f"ht:{chat_id}")],
                    [btn(t(lang, "noms_btn"), f"hl:{chat_id}"), btn(t(lang, "add_nom_btn"), f"hadd:{chat_id}")])


def host_check(cb: CallbackQuery, chat_id: int) -> bool:
    return awards.host_of(chat_id) == cb.from_user.id


@router.callback_query(F.data.regexp(r"^(hp|hn|ha|ht|hl|hadd):-?\d+$"))
async def on_host_action(cb: CallbackQuery, bot: Bot) -> None:
    action, chat_id = cb.data.split(":")
    chat_id = int(chat_id)
    lang = user_lang(cb.from_user)
    if not host_check(cb, chat_id):
        await cb.answer(t(lang, "host_only"), show_alert=True)
        return
    if action == "hn":
        if not await reveal_next(bot, chat_id):
            await cb.answer(t(lang, "nothing_left"), show_alert=True)
            return
    elif action == "ha":
        if not await reveal_all(bot, chat_id):
            await cb.answer(t(lang, "nothing_left"), show_alert=True)
            return
    elif action == "ht":
        rows = [[btn(format_when(dt, lang), f"hs:{chat_id}:{code}")] for code, dt in reveal_presets(now_local())]
        rows.append([btn(t(lang, "manual_btn"), f"hs:{chat_id}:man")])
        rows.append([btn(t(lang, "back_btn"), f"hp:{chat_id}")])
        await cb.message.edit_text(t(lang, "time_prompt"), reply_markup=kb(*rows))
        await cb.answer()
        return
    elif action == "hl":
        rows = [[btn("🗑 " + n.title, f"hd:{n.id}")] for n in awards.nominations(chat_id)]
        rows.append([btn(t(lang, "back_btn"), f"hp:{chat_id}")])
        await cb.message.edit_text(t(lang, "noms_list"), reply_markup=kb(*rows))
        await cb.answer()
        return
    elif action == "hadd":
        awaiting[cb.from_user.id] = ("add", chat_id)
        await cb.message.answer(t(lang, "add_nom_ask"))
        await cb.answer()
        return
    text, markup = host_panel(chat_id, lang)
    await cb.message.edit_text(text, reply_markup=markup)
    await cb.answer()


@router.callback_query(F.data.startswith("hs:"))
async def on_set_time(cb: CallbackQuery) -> None:
    _, chat_id, code = cb.data.split(":")
    chat_id = int(chat_id)
    lang = user_lang(cb.from_user)
    if not host_check(cb, chat_id):
        await cb.answer(t(lang, "host_only"), show_alert=True)
        return
    presets = dict(reveal_presets(now_local()))
    if code == "man":
        awards.set_reveal(chat_id, None)
    elif code in presets:
        awards.set_reveal(chat_id, presets[code])
    await cb.answer(t(lang, "time_set", when=format_when(awards.reveal_at(chat_id), lang)))
    text, markup = host_panel(chat_id, lang)
    await cb.message.edit_text(text, reply_markup=markup)


@router.callback_query(F.data.regexp(r"^(hd|pa|pr):\d+$"))
async def on_nom_decision(cb: CallbackQuery) -> None:
    action, nom_id = cb.data.split(":")
    nom = awards.nomination(int(nom_id))
    lang = user_lang(cb.from_user)
    if nom is None or not host_check(cb, nom.chat_id):
        await cb.answer(t(lang, "host_only"), show_alert=True)
        return
    if action == "hd":
        awards.set_nom_status(nom.id, "deleted")
        await cb.answer(t(lang, "nom_deleted"))
        rows = [[btn("🗑 " + n.title, f"hd:{n.id}")] for n in awards.nominations(nom.chat_id)]
        rows.append([btn(t(lang, "back_btn"), f"hp:{nom.chat_id}")])
        await cb.message.edit_text(t(lang, "noms_list"), reply_markup=kb(*rows))
        return
    if nom.status != "pending":
        await cb.answer()
        return
    approve = action == "pa"
    if approve and len(awards.nominations(nom.chat_id)) >= 15:
        await cb.answer(t(lang, "noms_full"), show_alert=True)
        return
    awards.set_nom_status(nom.id, "active" if approve else "deleted")
    await cb.message.edit_text(cb.message.html_text + "\n\n" + t(lang, "approved" if approve else "rejected"))
    await cb.answer()


# private: typed text (proposals, host adding), files, fallback ----------------------------
def _is_awaited(msg: Message) -> bool:
    return msg.from_user is not None and msg.from_user.id in awaiting


@router.message(F.chat.type == "private", F.text, ~F.text.startswith("/"), _is_awaited)
async def on_awaited_text(msg: Message, bot: Bot) -> None:
    kind, chat_id = awaiting.pop(msg.from_user.id)
    lang = user_lang(msg.from_user)
    host_id = awards.host_of(chat_id)
    is_host = host_id == msg.from_user.id
    try:
        nom_id = awards.add_nomination(chat_id, msg.text, by=msg.from_user.id, approved=(kind == "add" and is_host))
    except VoteError as e:
        await msg.answer(t(lang, "noms_full" if str(e) == "too many" else "bad_title"))
        return
    nom = awards.nomination(nom_id)
    if nom.status == "active":
        await msg.answer(t(lang, "nom_added", title=esc(nom.title)))
        text, markup = host_panel(chat_id, lang)
        await msg.answer(text, reply_markup=markup)
        return
    await msg.answer(t(lang, "propose_sent"))
    if host_id:
        hlang = db.get_lang(host_id) or group_lang(chat_id)
        try:
            await bot.send_message(host_id, t(hlang, "propose_to_host", group=group_title(chat_id), title=esc(nom.title)),
                                   reply_markup=kb([btn(t(hlang, "approve_btn"), f"pa:{nom.id}"),
                                                    btn(t(hlang, "reject_btn"), f"pr:{nom.id}")]))
        except Exception:
            log.info("could not reach host %s", host_id)


@router.message(F.document, F.chat.type == "private")
async def on_file(msg: Message, bot: Bot) -> None:
    lang = user_lang(msg.from_user)
    db.upsert(msg.from_user.id, lang)
    doc = msg.document
    if doc.file_size and doc.file_size > MAX_BYTES:
        await msg.answer(t(lang, "too_big"))
        return
    wait = await msg.answer(t(lang, "processing"))
    fd, tmp = tempfile.mkstemp(suffix=".json")
    os.close(fd)
    try:
        await bot.download(doc, destination=tmp)
        raw = Path(tmp).read_bytes()
        async with slots():
            cards = await asyncio.to_thread(make_recap, raw, lang, BOT_USERNAME)
        del raw
        await send_cards(bot, msg.chat.id, cards)
        share = f"https://t.me/share/url?url={quote('https://t.me/' + BOT_USERNAME)}&text={quote(t(lang, 'share_text'))}"
        await msg.answer(t(lang, "done"), reply_markup=kb([btn(t(lang, "add_group_btn"), url=add_group_url())],
                                                         [btn(t(lang, "share_btn"), url=share)]))
        db.inc_recaps(msg.from_user.id)
    except NotAGroupExport:
        await msg.answer(t(lang, "not_group"))
    except EmptyExport:
        await msg.answer(t(lang, "empty"))
    except Exception:
        log.exception("file recap failed")
        await msg.answer(t(lang, "error"))
    finally:
        Path(tmp).unlink(missing_ok=True)
        try:
            await wait.delete()
        except Exception:
            pass


@router.message(F.chat.type == "private")
async def on_private_other(msg: Message) -> None:
    lang = user_lang(msg.from_user)
    await msg.answer(t(lang, "welcome"), reply_markup=add_group_kb(lang))


# reveal -------------------------------------------------------------------------------
async def send_cards(bot: Bot, chat_id: int, cards: list[bytes]) -> None:
    for i in range(0, len(cards), 10):
        chunk = cards[i:i + 10]
        if len(chunk) == 1:
            await bot.send_photo(chat_id, BufferedInputFile(chunk[0], "sarhisob.png"))
        else:
            await bot.send_media_group(chat_id, [InputMediaPhoto(media=BufferedInputFile(p, f"sarhisob-{i + j}.png"))
                                                 for j, p in enumerate(chunk)])


async def _award_card(chat_id: int, nom, lang: str) -> bytes:
    results, total = awards.results(nom.id)
    async with slots():
        return await asyncio.to_thread(render_award_card, nom.title, results, total, lang, BOT_USERNAME)


async def reveal_next(bot: Bot, chat_id: int) -> bool:
    nom = awards.next_unrevealed(chat_id)
    if nom is None:
        return False
    lang = group_lang(chat_id)
    if not awards.nominations(chat_id, ("revealed",)):
        await bot.send_message(chat_id, t(lang, "reveal_intro", group=group_title(chat_id)))
    card = await _award_card(chat_id, nom, lang)
    awards.set_nom_status(nom.id, "revealed")
    await bot.send_photo(chat_id, BufferedInputFile(card, "award.png"))
    if awards.next_unrevealed(chat_id) is None:
        await _finale(bot, chat_id, lang)
    return True


async def reveal_all(bot: Bot, chat_id: int) -> bool:
    noms = awards.nominations(chat_id)
    if not noms:
        return False
    lang = group_lang(chat_id)
    if not awards.nominations(chat_id, ("revealed",)):
        await bot.send_message(chat_id, t(lang, "reveal_intro", group=group_title(chat_id)))
    cards = [await _award_card(chat_id, n, lang) for n in noms]
    for n in noms:
        awards.set_nom_status(n.id, "revealed")
    await send_cards(bot, chat_id, cards)
    await _finale(bot, chat_id, lang)
    return True


async def _finale(bot: Bot, chat_id: int, lang: str) -> None:
    stats = live.stats(chat_id, now_local().year)
    if stats.total >= MIN_LIVE_MSGS:
        async with slots():
            cards = await asyncio.to_thread(render_cards, stats, lang, BOT_USERNAME)
        await bot.send_message(chat_id, t(lang, "stats_intro"))
        await send_cards(bot, chat_id, cards)
    await bot.send_message(chat_id, t(lang, "after_reveal"), reply_markup=add_group_kb(lang))


async def auto_reveal_loop(bot: Bot) -> None:
    while True:
        try:
            for chat_id in awards.due_reveals(now_local()):
                try:
                    await reveal_all(bot, chat_id)
                except Exception:
                    log.exception("auto reveal failed for %s", chat_id)
                    for n in awards.nominations(chat_id):  # never retry-spam a group
                        awards.set_nom_status(n.id, "revealed")
                await asyncio.sleep(1)
        except Exception:
            log.exception("auto reveal loop error")
        await asyncio.sleep(30)


async def main() -> None:
    global db, live, awards, BOT_USERNAME
    logging.basicConfig(level=logging.INFO)
    load_env_file()
    token = os.environ.get("BOT_TOKEN")
    if not token:
        raise SystemExit("BOT_TOKEN is missing: put it in a .env file (see .env.example)")
    db = UserDB(os.getenv("DB_PATH", "sarhisob.db"))
    live = LiveStore(os.getenv("LIVE_DB_PATH", "sarhisob_live.db"))
    awards = AwardsStore(live.conn)
    bot = Bot(token, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    me = await bot.get_me()
    BOT_USERNAME = me.username
    if not me.can_read_all_group_messages:
        log.warning("Privacy mode is ON: in @BotFather send /setprivacy, pick @%s, choose Disable. "
                    "Then remove and re-add the bot to existing groups.", BOT_USERNAME)
    dp = Dispatcher()
    dp.include_router(router)
    task = asyncio.create_task(auto_reveal_loop(bot))
    try:
        await dp.start_polling(bot, allowed_updates=dp.resolve_used_update_types())
    finally:
        task.cancel()


if __name__ == "__main__":
    asyncio.run(main())
