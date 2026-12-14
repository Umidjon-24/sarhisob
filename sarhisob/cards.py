"""Draw the story-sized (1080x1920) recap cards as PNG bytes."""
from __future__ import annotations

import io
import random
from functools import lru_cache
from pathlib import Path

import emoji
from PIL import Image, ImageDraw, ImageFont

from .stats import Stats
from .texts import t

W, H = 1080, 1920
MAX_NAME = 24
FONTS = Path(__file__).resolve().parent.parent / "assets" / "fonts"
EMOJI_NATIVE = 109  # Noto Color Emoji is a bitmap font with one strike size

BG_TOP = (11, 24, 54)
BG_BOTTOM = (10, 66, 52)
GOLD = (255, 205, 96)
WHITE = (255, 255, 255)
SOFT = (200, 214, 235)

_APOS = str.maketrans({"ʻ": "’", "ʼ": "’"})


@lru_cache(maxsize=None)
def _font(size: int, bold: bool = True) -> ImageFont.FreeTypeFont:
    name = "Montserrat-ExtraBold.ttf" if bold else "Montserrat-SemiBold.ttf"
    return ImageFont.truetype(str(FONTS / name), size)


@lru_cache(maxsize=1)
def _emoji_font() -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(FONTS / "NotoColorEmoji.ttf"), EMOJI_NATIVE)


def fit_name(name: str, limit: int = MAX_NAME) -> str:
    name = " ".join(name.split())
    return name if len(name) <= limit else name[: limit - 1] + "…"


def format_duration(secs: float, lang: str) -> str:
    s = int(secs + 0.5)
    if s < 60:
        return t(lang, "sec", n=s)
    if s < 3600:
        return t(lang, "min", n=max(1, int(s / 60 + 0.5)))
    return t(lang, "hour", n=int(s / 3600 + 0.5))


def _format_day(d, lang: str) -> str:
    month = t(lang, "months").split()[d.month - 1]
    if lang == "en":
        return f"{month} {d.day}"
    if lang == "uz":
        return f"{d.day}-{month}"
    return f"{d.day} {month}"


def _num(n: int) -> str:
    return f"{n:,}".replace(",", " ")


def _runs(text: str):
    """Split text into (is_emoji, chunk) runs."""
    pos = 0
    for e in emoji.emoji_list(text):
        if e["match_start"] > pos:
            yield False, text[pos:e["match_start"]]
        yield True, e["emoji"]
        pos = e["match_end"]
    if pos < len(text):
        yield False, text[pos:]


def _line_image(text: str, size: int, color, bold: bool = True) -> Image.Image:
    """Render one line (text mixed with color emoji) onto a transparent image."""
    text = text.translate(_APOS)
    font = _font(size, bold)
    ascent, descent = font.getmetrics()
    h = ascent + descent
    pieces = []
    for is_emoji, chunk in _runs(text):
        if is_emoji:
            ef = _emoji_font()
            l, tp, r, b = ef.getbbox(chunk)
            img = Image.new("RGBA", (max(1, r), max(1, b)), (0, 0, 0, 0))
            ImageDraw.Draw(img).text((0, 0), chunk, font=ef, embedded_color=True)
            scale = (size * 1.05) / EMOJI_NATIVE
            img = img.resize((max(1, int(img.width * scale)), max(1, int(img.height * scale))), Image.LANCZOS)
            pieces.append(img)
        else:
            w = max(1, int(font.getlength(chunk)))
            img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
            ImageDraw.Draw(img).text((0, 0), chunk, font=font, fill=color)
            pieces.append(img)
    total_w = sum(p.width for p in pieces) or 1
    line_h = max([h] + [p.height for p in pieces])
    out = Image.new("RGBA", (total_w, line_h), (0, 0, 0, 0))
    x = 0
    for p in pieces:
        out.alpha_composite(p, (x, (line_h - p.height) // 2))
        x += p.width
    return out


def _put(canvas: Image.Image, text: str, y: int, size: int, color=WHITE, bold: bool = True) -> int:
    """Draw centered text at y, shrinking it to fit the width. Returns the bottom y."""
    max_w = W - 140
    img = _line_image(text, size, color, bold)
    while img.width > max_w and size > 28:
        size = int(size * 0.9)
        img = _line_image(text, size, color, bold)
    if img.width > max_w:
        img = img.resize((max_w, int(img.height * max_w / img.width)), Image.LANCZOS)
    canvas.alpha_composite(img, ((W - img.width) // 2, y))
    return y + img.height


@lru_cache(maxsize=1)
def _background() -> Image.Image:
    bg = Image.new("RGBA", (W, H))
    d = ImageDraw.Draw(bg)
    for y in range(H):
        k = y / (H - 1)
        d.line([(0, y), (W, y)], fill=tuple(int(a + (b - a) * k) for a, b in zip(BG_TOP, BG_BOTTOM)) + (255,))
    rnd = random.Random(2026)
    for _ in range(140):  # snow
        x, y, r = rnd.randrange(W), rnd.randrange(H), rnd.choice([2, 3, 3, 4, 6])
        a = rnd.randrange(60, 200)
        d.ellipse([x - r, y - r, x + r, y + r], fill=(255, 255, 255, a))
    return bg


def _card(lines: list[tuple[str, int, tuple, bool, int]], handle: str) -> bytes:
    """lines: (text, size, color, bold, gap_after)."""
    c = _background().copy()
    _put(c, "SARHISOB · 2026", 120, 44, GOLD)
    total_h = sum(_line_image(tx, s, col, b).height + gap for tx, s, col, b, gap in lines)
    y = max(320, (H - total_h) // 2)
    for tx, s, col, b, gap in lines:
        y = _put(c, tx, y, s, col, b) + gap
    _put(c, "@" + handle.lstrip("@"), H - 150, 46, SOFT, False)
    buf = io.BytesIO()
    c.convert("RGB").save(buf, "PNG", optimize=True)
    return buf.getvalue()


def render_cards(stats: Stats, lang: str, bot_username: str) -> list[bytes]:
    cards: list[bytes] = []
    add = lambda lines: cards.append(_card(lines, bot_username))  # noqa: E731

    add([(t(lang, "c_total"), 64, SOFT, False, 40),
         (_num(stats.total), 200, GOLD, True, 30),
         (t(lang, "c_total_unit"), 64, WHITE, True, 0)])

    if stats.top_talkers:
        lines = [(t(lang, "c_top"), 76, GOLD, True, 90)]
        for i, (name, n) in enumerate(stats.top_talkers):
            medal = "🥇🥈🥉"[i]
            lines.append((f"{medal} {fit_name(name)}", 72, WHITE, True, 10))
            lines.append((t(lang, "c_top_row", n=_num(n)), 50, SOFT, False, 70))
        add(lines)

    if stats.night_owl:
        name, n = stats.night_owl
        add([(t(lang, "c_owl"), 76, GOLD, True, 80), (fit_name(name), 110, WHITE, True, 40),
             (t(lang, "c_owl_sub", n=_num(n)), 56, SOFT, False, 0)])

    if stats.top_emoji:
        e, n = stats.top_emoji[0]
        lines = [(t(lang, "c_emoji"), 76, GOLD, True, 80), (e, 260, WHITE, True, 50),
                 (t(lang, "c_emoji_sub", n=_num(n)), 56, SOFT, False, 60)]
        if len(stats.top_emoji) > 1:
            lines.append(("   ".join(x for x, _ in stats.top_emoji[1:]), 110, WHITE, True, 0))
        add(lines)

    if stats.word_of_year:
        add([(t(lang, "c_word"), 76, GOLD, True, 80), (f"«{stats.word_of_year}»", 130, WHITE, True, 40),
             (t(lang, "c_word_sub"), 56, SOFT, False, 0)])

    if stats.fastest_replier:
        name, secs = stats.fastest_replier
        add([(t(lang, "c_fast"), 76, GOLD, True, 80), (fit_name(name), 110, WHITE, True, 40),
             (t(lang, "c_fast_sub", t=format_duration(secs, lang)), 56, SOFT, False, 0)])

    if stats.busiest_day:
        d, n = stats.busiest_day
        add([(t(lang, "c_day"), 76, GOLD, True, 80), (_format_day(d, lang), 130, WHITE, True, 40),
             (t(lang, "c_day_sub", n=_num(n)), 56, SOFT, False, 0)])

    add([("🎄", 300, WHITE, True, 60), (t(lang, "c_final"), 90, GOLD, True, 40),
         (t(lang, "c_final_sub", group=fit_name(stats.group or "", 30)), 56, WHITE, False, 0)])
    return cards


def award_lines(title: str, results: list[tuple[str, int]], total: int, lang: str):
    lines = [(title, 76, GOLD, True, 60), ("🏆", 240, WHITE, True, 50)]
    if not results or total == 0:
        lines.append((t(lang, "c_award_nobody"), 64, SOFT, False, 0))
        return lines
    top = results[0][1]
    winners = [name for name, n in results if n == top]
    lines.append((" & ".join(fit_name(w, 16) for w in winners[:3]), 110, WHITE, True, 30))
    lines.append((t(lang, "c_award_sub", p=round(100 * top / total), n=total), 50, SOFT, False, 80))
    for name, n in results[len(winners):len(winners) + 2]:
        lines.append((t(lang, "c_award_runner", name=fit_name(name), p=round(100 * n / total)), 48, SOFT, False, 16))
    return lines


def render_award_card(title: str, results: list[tuple[str, int]], total: int, lang: str, bot_username: str) -> bytes:
    return _card(award_lines(title, results, total, lang), bot_username)
