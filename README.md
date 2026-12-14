# Sarhisob

A Telegram bot that turns a group chat export into a "Wrapped"-style 2026 recap: story-sized cards for total messages, top talkers, night owl, emoji of the year, word of the year, fastest replier and busiest day. Works in Uzbek, Russian and English.

## How people use it
1. Telegram Desktop → open the group → ⋮ → **Export chat history** → untick media, format **JSON**.
2. Send `result.json` to the bot.
3. Get 6–8 cards, forward them to the group.

The uploaded file is deleted right after processing. The bot keeps only Telegram user ID, language, news consent, recap count and first-seen time.

## Run it
1. Create a bot with [@BotFather](https://t.me/BotFather) (`/newbot`), copy the token.
2. Install and run:
   ```bash
   python3 -m venv .venv && . .venv/bin/activate
   pip install -r requirements.txt
   cp .env.example .env   # put your token in BOT_TOKEN
   export $(grep -v '^#' .env | xargs)
   python -m sarhisob.bot
   ```
3. Optional BotFather setup: `/setcommands` → `start - Boshlash` and `lang - Til / Язык / Language`.

## Tests
```bash
pip install -r requirements-dev.txt
pytest -q
```

## Layout
- `sarhisob/parse.py` reads the export, `stats.py` counts, `cards.py` draws, `texts.py` holds all copy, `db.py` the user table, `bot.py` the Telegram handlers.
- Fonts: Montserrat (OFL, see `assets/fonts/OFL.txt`) and Noto Color Emoji (OFL).
