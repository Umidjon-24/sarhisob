# Sarhisob Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A Telegram bot that turns a Telegram Desktop group-chat JSON export into 6-8 story-sized year-recap cards, in Uzbek, Russian or English.

**Architecture:** Pure functions do the work (parse export → compute stats → render PNG cards); a thin aiogram 3 layer handles /start, file upload, buttons and the user table. Nothing from the chat is persisted.

**Tech Stack:** Python 3.12, aiogram 3, Pillow, sqlite3 (stdlib), pytest, `emoji` package for emoji detection.

**Spec:** `/mnt/project-files/sarhisob/design.md`

## Global Constraints
- Languages: `uz`, `ru`, `en`; pick by Telegram `language_code` prefix (`ru`→ru, `en`→en, `uz`→uz), anything else → `uz`. `/lang` lets the user switch.
- Max upload 20 MB (Bot API getFile limit); over that, reply with the "too big" text, do not download.
- Year filter: only messages dated 2026 (local time as in export).
- Night owl window: 00:00-04:59.
- Card size: 1080x1920 PNG; every card shows `@<bot_username>` at the bottom.
- Uploaded file deleted in a `finally` block after processing; no message text written to disk or DB.
- DB stores only: `user_id`, `lang`, `news_consent`, `recaps_made`, `first_seen`.

## Review Focus
1. Export with `text` as a list of strings/entity dicts (links, bold, mentions) → text joined correctly, not crashing.
2. Service messages (joins, pins) and messages with no `from` (deleted accounts / channels) → skipped from people stats.
3. A personal chat or channel export (not a group) or a non-JSON / random JSON file → friendly "this isn't a group export" message.
4. Group with fewer than 3 people or under 50 messages in 2026 → still produces cards; top-3 card shows however many exist.
5. Names with Cyrillic, Uzbek apostrophes (o', g') and emoji → render without tofu boxes (bundle a font covering Latin+Cyrillic, emoji drawn via a separate color-emoji font or replaced by text).

---

### Task 1: Parse the export
**Files:** Create `sarhisob/parse.py`; Test `tests/test_parse.py`, fixture `tests/fixtures/small_group.json`
**Interfaces — Produces:**
- `@dataclass Msg: id: int; author_id: str; author: str; date: datetime; text: str; reply_to: int | None`
- `class NotAGroupExport(Exception)`
- `parse_export(raw: bytes, year: int = 2026) -> tuple[str, list[Msg]]` (group name, messages)

- [ ] Write tests: `test_joins_list_text` (text `["hi ", {"type":"bold","text":"there"}]` → `"hi there"`), `test_skips_service_and_authorless`, `test_filters_year`, `test_rejects_personal_chat` (`type: "personal_chat"` → `NotAGroupExport`), `test_rejects_garbage` (`b"not json"` and `b"{}"` → `NotAGroupExport`). Accepted `type` values: `private_group`, `private_supergroup`, `public_supergroup`.
- [ ] Run `pytest tests/test_parse.py -v` → FAIL.
- [ ] Implement `parse_export`.
- [ ] Run → PASS. Commit.

### Task 2: Compute stats
**Files:** Create `sarhisob/stats.py`, `sarhisob/stopwords.py`; Test `tests/test_stats.py`
**Interfaces — Consumes:** `Msg`. **Produces:**
- `@dataclass Stats: group: str; total: int; top_talkers: list[tuple[str,int]]  # up to 3; night_owl: tuple[str,int] | None; top_emoji: list[tuple[str,int]]  # up to 3; word_of_year: str | None; fastest_replier: tuple[str, float] | None  # median seconds; busiest_day: tuple[date,int] | None`
- `compute_stats(group: str, msgs: list[Msg]) -> Stats`

- [ ] Tests with hand-built `Msg` lists: `test_top_talkers_order_and_cap_3`, `test_night_owl_counts_00_to_04_59`, `test_top_emoji`, `test_word_of_year_ignores_stopwords_and_short_words` (words < 4 chars, uz+ru+en stopwords, URLs, @mentions dropped; lowercase; keep `o'`/`g'`), `test_fastest_replier_median_needs_5_replies` (reply to someone else's message only; replier with < 5 replies ignored), `test_busiest_day`, `test_tiny_group_has_no_crash` (2 msgs, 1 author → `None`s where data missing).
- [ ] Run → FAIL. Implement. Run → PASS. Commit.

### Task 3: Texts (uz/ru/en)
**Files:** Create `sarhisob/texts.py`; Test `tests/test_texts.py`
**Produces:** `pick_lang(code: str | None) -> Literal["uz","ru","en"]`; `t(lang, key: str, **kw) -> str`
Keys: `welcome`, `privacy`, `guide_1..3`, `processing`, `too_big`, `not_group`, `error`, `share_btn`, `another_btn`, `share_text`, `news_consent_btn`, card titles `c_total`, `c_top`, `c_owl`, `c_emoji`, `c_word`, `c_fast`, `c_day`, `c_final`.
- [ ] Test `test_every_key_exists_in_all_three_langs` and `test_pick_lang` (`"ru"`, `"ru-RU"` → ru; `"en"`, `"en-US"` → en; `"uz"`, `"de"`, `None` → uz). FAIL → implement → PASS. Commit.

### Task 4: Render cards
**Files:** Create `sarhisob/cards.py`, `assets/fonts/` (Noto Sans Bold/Regular, Noto Color Emoji), `assets/bg/*.png` optional; Test `tests/test_cards.py`
**Consumes:** `Stats`, `t`. **Produces:** `render_cards(stats: Stats, lang: str, bot_username: str) -> list[bytes]` (PNG bytes; one card per non-None stat + total + final; 6-8 cards).
- [ ] Tests: `test_card_count_full_stats` (== 8), `test_card_count_tiny_group` (missing stats skipped, ≥ 3), `test_cards_are_1080x1920_png`, `test_renders_cyrillic_and_apostrophes` (no exception, non-empty), `test_long_name_is_truncated` (name > 24 chars ends with `…`).
- [ ] FAIL → implement (New Year palette, big number + title + subtitle, handle at bottom) → PASS. Commit.

### Task 5: Users DB
**Files:** Create `sarhisob/db.py`; Test `tests/test_db.py`
**Produces:** `class UserDB(path: str)`: `upsert(user_id: int, lang: str) -> None`, `set_consent(user_id: int, yes: bool) -> None`, `inc_recaps(user_id: int) -> None`, `count() -> int`.
- [ ] Tests on a temp file: upsert idempotent, consent toggles, recaps increment. FAIL → implement → PASS. Commit.

### Task 6: Bot wiring
**Files:** Create `sarhisob/bot.py`, `.env.example` (`BOT_TOKEN=`), `requirements.txt`, `README.md` (run + deploy steps, BotFather setup); Test `tests/test_pipeline.py`
**Consumes:** all above. **Produces:** `make_recap(raw: bytes, lang: str, bot_username: str) -> list[bytes]` (parse+stats+render; raises `NotAGroupExport`) and `main()`.
- [ ] Test `test_make_recap_on_fixture` returns 6-8 PNGs; `test_make_recap_garbage_raises`.
- [ ] Handlers: `/lang` → inline buttons uz/ru/en, saves choice; `/start` → upsert, welcome + privacy + 3-step guide + consent button; document → size check (`too_big`), `processing`, download to temp, `make_recap` in a thread, send as media group, then buttons (`share_btn` is a URL button to `https://t.me/share/url?url=https://t.me/<bot_username>&text=<t(lang,"share_text")>`, and the user forwards the cards themselves; `another_btn` re-sends the guide), `inc_recaps`, temp file deleted in `finally`; `NotAGroupExport` → `not_group`; other errors → `error` + log.
- [ ] Run full `pytest -v` → PASS. Commit.

### Task 7: Real export check
- [ ] Run `make_recap` on a real Telegram Desktop export the user provides; save cards to `/mnt/project-files/sarhisob/sample-cards/` for the user to look at.
- [ ] Fix any parsing/render issue found with a new test first.
