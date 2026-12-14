"""All user-facing copy, in Uzbek (default), Russian and English."""
from __future__ import annotations

from typing import Literal

Lang = Literal["uz", "ru", "en"]
LANGS: tuple[str, ...] = ("uz", "ru", "en")

TEXTS: dict[str, dict[str, str]] = {
    "uz": {
        "welcome": "🎄 <b>Sarhisob</b> — guruhingizning 2026-yilgi sarhisobi!\n\nKim eng ko'p yozdi, kim tunda uxlamadi, guruhning yil so'zi qaysi? Chat faylini yuboring, men chiroyli kartochkalar tayyorlab beraman.",
        "privacy": "🔒 Fayl faqat hisoblash uchun ishlatiladi va darhol o'chiriladi. Xabarlaringiz hech qayerda saqlanmaydi.",
        "guide_1": "1️⃣ Kompyuterda <b>Telegram Desktop</b>ni oching va guruhga kiring.",
        "guide_2": "2️⃣ Yuqori o'ng burchakdagi ⋮ → <b>Chat tarixini eksport qilish</b>. Rasm va videolardan belgini olib tashlang, formatni <b>JSON</b> qiling.",
        "guide_3": "3️⃣ Tayyor bo'lgan <b>result.json</b> faylini shu yerga yuboring.",
        "processing": "⏳ Hisoblayapman… bir necha soniya.",
        "too_big": "😔 Fayl 20 MB dan katta. Eksportda rasm/video belgisini olib tashlang yoki faqat 2026-yilni tanlang.",
        "not_group": "🤔 Bu guruh eksporti emasga o'xshaydi. Telegram Desktop'dan guruh chatini JSON formatida eksport qiling.",
        "error": "😕 Nimadir xato ketdi. Birozdan keyin qayta urinib ko'ring.",
        "empty": "📭 Bu faylda 2026-yilgi xabarlar topilmadi.",
        "done": "✨ Mana guruhingiz sarhisobi! Kartochkalarni guruhga yuboring 👇",
        "share_btn": "📤 Do'stlarga ulashish",
        "another_btn": "🔁 Boshqa guruh uchun",
        "share_text": "Guruhingizning 2026-yilgi sarhisobini bilib oling 🎄",
        "news_consent_btn": "🔔 Yangi funksiyalar haqida xabar bering",
        "news_consent_ok": "✅ Kelishdik! Yangiliklar bo'lsa xabar beraman.",
        "lang_prompt": "Tilni tanlang:",
        "lang_set": "✅ Til: O'zbekcha",
        "c_total": "2026-yilda guruhda",
        "c_total_unit": "ta xabar yozildi",
        "c_top": "Eng faol a'zolar",
        "c_top_row": "{n} ta xabar",
        "c_owl": "Tungi boyo'g'li 🦉",
        "c_owl_sub": "yarim tundan keyin {n} ta xabar",
        "c_emoji": "Yilning emojisi",
        "c_emoji_sub": "{n} marta ishlatildi",
        "c_word": "Yilning so'zi",
        "c_word_sub": "guruh buni eng ko'p aytdi",
        "c_fast": "Eng tez javob beruvchi ⚡",
        "c_fast_sub": "o'rtacha {t} ichida javob beradi",
        "c_day": "Eng qizg'in kun",
        "c_day_sub": "{n} ta xabar",
        "c_final": "Yangi yil muborak! 🎆",
        "c_final_sub": "{group} — 2026-yil sarhisobi",
        "sec": "{n} soniya",
        "min": "{n} daqiqa",
        "hour": "{n} soat",
        "months": "yanvar fevral mart aprel may iyun iyul avgust sentabr oktabr noyabr dekabr",
    },
    "ru": {
        "welcome": "🎄 <b>Sarhisob</b> — итоги 2026 года вашей группы!\n\nКто писал больше всех, кто не спал ночами, какое слово года у группы? Пришлите файл чата, и я сделаю красивые карточки.",
        "privacy": "🔒 Файл используется только для подсчёта и сразу удаляется. Ваши сообщения нигде не сохраняются.",
        "guide_1": "1️⃣ Откройте <b>Telegram Desktop</b> на компьютере и зайдите в группу.",
        "guide_2": "2️⃣ ⋮ в правом верхнем углу → <b>Экспорт истории чата</b>. Снимите галочки с фото и видео, формат — <b>JSON</b>.",
        "guide_3": "3️⃣ Пришлите сюда готовый файл <b>result.json</b>.",
        "processing": "⏳ Считаю… пара секунд.",
        "too_big": "😔 Файл больше 20 МБ. Уберите фото/видео при экспорте или выберите только 2026 год.",
        "not_group": "🤔 Похоже, это не экспорт группы. Экспортируйте групповой чат из Telegram Desktop в формате JSON.",
        "error": "😕 Что-то пошло не так. Попробуйте чуть позже.",
        "empty": "📭 В этом файле нет сообщений за 2026 год.",
        "done": "✨ Вот итоги вашей группы! Отправьте карточки в группу 👇",
        "share_btn": "📤 Поделиться с друзьями",
        "another_btn": "🔁 Для другой группы",
        "share_text": "Узнай итоги 2026 года своей группы 🎄",
        "news_consent_btn": "🔔 Сообщать о новых функциях",
        "news_consent_ok": "✅ Договорились! Напишу, когда будут новости.",
        "lang_prompt": "Выберите язык:",
        "lang_set": "✅ Язык: Русский",
        "c_total": "В 2026 году группа написала",
        "c_total_unit": "сообщений",
        "c_top": "Самые активные",
        "c_top_row": "{n} сообщ.",
        "c_owl": "Ночная сова 🦉",
        "c_owl_sub": "{n} сообщений после полуночи",
        "c_emoji": "Эмодзи года",
        "c_emoji_sub": "использован {n} раз",
        "c_word": "Слово года",
        "c_word_sub": "группа говорила это чаще всего",
        "c_fast": "Самый быстрый ответ ⚡",
        "c_fast_sub": "отвечает в среднем за {t}",
        "c_day": "Самый жаркий день",
        "c_day_sub": "{n} сообщений",
        "c_final": "С Новым годом! 🎆",
        "c_final_sub": "{group} — итоги 2026",
        "sec": "{n} сек",
        "min": "{n} мин",
        "hour": "{n} ч",
        "months": "января февраля марта апреля мая июня июля августа сентября октября ноября декабря",
    },
    "en": {
        "welcome": "🎄 <b>Sarhisob</b> — your group's 2026 recap!\n\nWho wrote the most, who never slept, what was the group's word of the year? Send me the chat file and I'll make shareable cards.",
        "privacy": "🔒 The file is only used to count stats and is deleted right away. Your messages are never stored.",
        "guide_1": "1️⃣ Open <b>Telegram Desktop</b> on a computer and go to the group.",
        "guide_2": "2️⃣ Tap ⋮ in the top right → <b>Export chat history</b>. Untick photos and videos, set format to <b>JSON</b>.",
        "guide_3": "3️⃣ Send the <b>result.json</b> file here.",
        "processing": "⏳ Crunching the numbers… a few seconds.",
        "too_big": "😔 The file is over 20 MB. Untick photos/videos when exporting, or pick only 2026.",
        "not_group": "🤔 This doesn't look like a group export. Export a group chat from Telegram Desktop as JSON.",
        "error": "😕 Something went wrong. Please try again in a bit.",
        "empty": "📭 No 2026 messages found in this file.",
        "done": "✨ Here's your group's recap! Send the cards to the group 👇",
        "share_btn": "📤 Share with friends",
        "another_btn": "🔁 Another group",
        "share_text": "Get your group's 2026 recap 🎄",
        "news_consent_btn": "🔔 Tell me about new features",
        "news_consent_ok": "✅ Deal! I'll let you know when there's news.",
        "lang_prompt": "Choose a language:",
        "lang_set": "✅ Language: English",
        "c_total": "In 2026 the group sent",
        "c_total_unit": "messages",
        "c_top": "Top talkers",
        "c_top_row": "{n} msgs",
        "c_owl": "Night owl 🦉",
        "c_owl_sub": "{n} messages after midnight",
        "c_emoji": "Emoji of the year",
        "c_emoji_sub": "used {n} times",
        "c_word": "Word of the year",
        "c_word_sub": "the group said it most",
        "c_fast": "Fastest replier ⚡",
        "c_fast_sub": "replies in {t} on average",
        "c_day": "Busiest day",
        "c_day_sub": "{n} messages",
        "c_final": "Happy New Year! 🎆",
        "c_final_sub": "{group} — 2026 recap",
        "sec": "{n} sec",
        "min": "{n} min",
        "hour": "{n} h",
        "months": "January February March April May June July August September October November December",
    },
}

KEYS = tuple(TEXTS["uz"].keys())


def pick_lang(code: str | None) -> Lang:
    code = (code or "").lower()
    if code.startswith("ru"):
        return "ru"
    if code.startswith("en"):
        return "en"
    return "uz"


def t(lang: str, key: str, **kw) -> str:
    table = TEXTS.get(lang, TEXTS["uz"])
    s = table[key]
    return s.format(**kw) if kw else s
