# Sarhisob: design (short)

Date: 2026-12-14 · Status: approved in thread (name picked: Sarhisob)

## Intent
A Telegram bot that turns an exported group chat into a "Spotify Wrapped"-style year recap for the group. Goal is **gathering users**: every person who makes a recap starts the bot (reachable later), and every recap posted back into a group advertises the bot to all members.

## Goals / non-goals / anti-goals
- Goals: live by ~Dec 23, 2026; peak use Dec 25-31; Uzbek, Russian and English; recap in ~30 s.
- Non-goals: payments, Mini App, AI generation, media analysis, personal (non-group) recaps.
- Anti-goals: storing anyone's message text; anything that makes people feel spied on.

## Approaches considered
- Spotify Wrapped for groups via Telegram Desktop JSON export (picked): zero AI cost, every result spreads to a whole group.
- Elf Yourself-style face-swap video: very shareable, but per-video cost.
- Portable North Pole-style Santa video: hard to make a good Uzbek voice.
- Wordle-style countdown puzzle: retention, slower start.

## How it works
1. /start: language from Telegram (uz/ru/en, switchable with /lang), privacy line, 3-step illustrated guide to export a group chat on Telegram Desktop (JSON, no media).
2. User sends result.json (up to 20 MB, the Bot API download limit; larger files get a clear message).
3. Bot replies with 6-8 story-sized (1080x1920) cards: total messages, top 3 talkers, night owl (00:00-05:00), top emoji, word of the year (stop-words removed, uz/ru/en), fastest replier, busiest day, closing "2026 in one line" card.
4. Buttons: "Share to the group", "Make one for another group".
5. Every card carries the bot handle.

## Privacy
File deleted right after processing; message text never stored. Kept: Telegram user ID, language, consent to news, count of recaps made.

## Builder's calls (Claude)
Python + aiogram 3, Pillow for card images, SQLite for users, one small VPS. Filters 2026 messages only.
