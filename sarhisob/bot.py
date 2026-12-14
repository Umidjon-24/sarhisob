"""Telegram bot: /start, /lang, and turning an uploaded export into recap cards."""
from __future__ import annotations

import asyncio
import logging
import os
import tempfile
from pathlib import Path
from urllib.parse import quote

from aiogram import Bot, Dispatcher, F, Router
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.filters import Command, CommandStart
from aiogram.types import (BufferedInputFile, CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup,
                           InputMediaPhoto, Message)

from .db import UserDB
from .env import load_env_file
from .parse import NotAGroupExport
from .pipeline import EmptyExport, make_recap
from .texts import LANGS, pick_lang, t

log = logging.getLogger("sarhisob")

MAX_BYTES = 20 * 1024 * 1024  # Bot API getFile limit
LANG_NAMES = {"uz": "🇺🇿 O'zbekcha", "ru": "🇷🇺 Русский", "en": "🇬🇧 English"}

router = Router()
db: UserDB
BOT_USERNAME = ""
_render_slots = asyncio.Semaphore(int(os.getenv("RENDER_CONCURRENCY", "2")))


def lang_of(user) -> str:
    return db.get_lang(user.id) or pick_lang(user.language_code)


def guide(lang: str) -> str:
    return "\n\n".join(t(lang, k) for k in ("guide_1", "guide_2", "guide_3"))


def after_kb(lang: str) -> InlineKeyboardMarkup:
    share = f"https://t.me/share/url?url={quote('https://t.me/' + BOT_USERNAME)}&text={quote(t(lang, 'share_text'))}"
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=t(lang, "share_btn"), url=share)],
        [InlineKeyboardButton(text=t(lang, "another_btn"), callback_data="guide")],
    ])


def consent_kb(lang: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=t(lang, "news_consent_btn"), callback_data="consent")]])


@router.message(CommandStart())
async def on_start(msg: Message) -> None:
    lang = lang_of(msg.from_user)
    db.upsert(msg.from_user.id, lang)
    await msg.answer(t(lang, "welcome") + "\n\n" + t(lang, "privacy"))
    await msg.answer(guide(lang), reply_markup=None if db.consent(msg.from_user.id) else consent_kb(lang))


@router.message(Command("lang"))
async def on_lang(msg: Message) -> None:
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=LANG_NAMES[code], callback_data=f"lang:{code}")] for code in LANGS])
    await msg.answer(t(lang_of(msg.from_user), "lang_prompt"), reply_markup=kb)


@router.callback_query(F.data.startswith("lang:"))
async def on_lang_pick(cb: CallbackQuery) -> None:
    code = cb.data.split(":", 1)[1]
    if code in LANGS:
        db.upsert(cb.from_user.id, code)
        await cb.message.edit_text(t(code, "lang_set"))
    await cb.answer()


@router.callback_query(F.data == "consent")
async def on_consent(cb: CallbackQuery) -> None:
    lang = lang_of(cb.from_user)
    db.upsert(cb.from_user.id, lang)
    db.set_consent(cb.from_user.id, True)
    await cb.message.edit_reply_markup(reply_markup=None)
    await cb.answer(t(lang, "news_consent_ok"), show_alert=False)


@router.callback_query(F.data == "guide")
async def on_guide(cb: CallbackQuery) -> None:
    await cb.message.answer(guide(lang_of(cb.from_user)))
    await cb.answer()


@router.message(F.document)
async def on_file(msg: Message, bot: Bot) -> None:
    lang = lang_of(msg.from_user)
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
        async with _render_slots:
            cards = await asyncio.to_thread(make_recap, raw, lang, BOT_USERNAME)
        del raw
        media = [InputMediaPhoto(media=BufferedInputFile(png, f"sarhisob-{i + 1}.png")) for i, png in enumerate(cards)]
        await msg.answer_media_group(media)
        await msg.answer(t(lang, "done"), reply_markup=after_kb(lang))
        db.inc_recaps(msg.from_user.id)
    except NotAGroupExport:
        await msg.answer(t(lang, "not_group"))
    except EmptyExport:
        await msg.answer(t(lang, "empty"))
    except Exception:
        log.exception("recap failed")
        await msg.answer(t(lang, "error"))
    finally:
        Path(tmp).unlink(missing_ok=True)
        try:
            await wait.delete()
        except Exception:
            pass


@router.message()
async def on_other(msg: Message) -> None:
    await msg.answer(guide(lang_of(msg.from_user)))


async def main() -> None:
    global db, BOT_USERNAME
    logging.basicConfig(level=logging.INFO)
    load_env_file()
    token = os.environ.get("BOT_TOKEN")
    if not token:
        raise SystemExit("BOT_TOKEN is missing: put it in a .env file (see .env.example)")
    db = UserDB(os.getenv("DB_PATH", "sarhisob.db"))
    bot = Bot(token, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    BOT_USERNAME = (await bot.get_me()).username
    dp = Dispatcher()
    dp.include_router(router)
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
