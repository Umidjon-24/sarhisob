# Sarhisob

Group awards for 2026, inside Telegram. Add the bot to a group, members vote anonymously in private chat (joker of the year, always late, sticker king…), and the person who added the bot decides when the winners are revealed. Each winner gets a story-sized card posted in the group, plus group stats counted since the bot joined. Uzbek, Russian and English.

## How it works
- **Host** = whoever adds the bot to the group. The bot greets the group with two buttons: **Vote** and **Host panel**.
- **Voting** opens the bot in private chat (so every voter starts the bot). Votes are anonymous, can be changed, and you can't vote for yourself. Candidates are people who wrote in the group since the bot joined, or who opened the vote link.
- **Nominations**: 8 defaults per language. Anyone can suggest one; the host approves or rejects it. The host can also add or delete nominations (max 15).
- **Reveal**: from the host panel, reveal the next award, reveal all, or pick a time (Dec 24 / Dec 28 / Dec 31 20:00 / Jan 1 00:00 Tashkent) or "only manually". Default: Dec 31 at 20:00.
- After the last award: group stats cards (if 10+ messages were counted) and an "Add to your group" button.
- `/sarhisob` in the group re-posts the vote buttons with the voter count. `/lang` switches language.
- Extra: sending a Telegram Desktop JSON export to the bot in private chat gives a full-year stats recap.

Privacy: message texts are never stored. The bot keeps counters only (messages per person, emoji and word tallies, messages per day), group member names and IDs for the ballot, and anonymous votes (never shown per person). Removing the bot from a group deletes that group's data.

## Run it
1. Create a bot with [@BotFather](https://t.me/BotFather) (`/newbot`), copy the token.
2. Install and run:
   ```bash
   python3 -m venv .venv && . .venv/bin/activate
   pip install -r requirements.txt
   cp .env.example .env   # put your token in BOT_TOKEN; .env is never committed
   python -m sarhisob.bot
   ```
3. **Required BotFather setup** (once):
   - `/setprivacy` → pick your bot → **Disable** (otherwise the bot can't see group messages). Groups that added the bot *before* this need to remove and re-add it.
   - `/setjoingroups` → **Enable**.
   - `/setcommands` → `sarhisob - Ovoz berish / Голосовать / Vote` and `lang - Til / Язык / Language`.
   The bot logs a warning at startup if privacy mode is still on.

## Tests
```bash
pip install -r requirements-dev.txt
pytest -q
```

## Layout
- `bot.py` Telegram handlers · `awards.py` nominations/votes/reveal time · `live.py` live group counters · `cards.py` card images · `texts.py` all copy (uz/ru/en) · `db.py` user table · `parse.py` + `stats.py` + `pipeline.py` export recap · `schedule.py` Tashkent time.
- Fonts: Montserrat (OFL, see `assets/fonts/OFL.txt`) and Noto Color Emoji (OFL).
