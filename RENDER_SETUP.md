# Render setup and fallback routes

This service is a Python Telegram bot using long polling and a small HTTP health server.

## Render service settings

- Runtime: Python 3
- Branch: `main` (or the reviewed deployment branch)
- Root Directory: leave empty (repository root)
- Build Command: `bash scripts/render_build.sh`
- Start Command: `bash scripts/render_start.sh`
- Health Check Path: `/health`
- Python version: `.python-version` pins 3.12; optionally set `PYTHON_VERSION=3.12` in Render.

The build script installs the pinned dependencies from `requirements.txt`, then tries `requirements-render.txt`. If both fail, it exits with an error. It deliberately does not hide dependency errors with a third, untracked install.

## Runtime and storage

- The bot uses `python-telegram-bot==22.8` and Python 3.12.
- The start script runs `bot.py` (or `main.py` only as a fallback).
- Settings and pending drafts are stored as atomic JSON files under `BOT_DATA_DIR`.
- For durable storage across restarts/redeploys, use a persistent disk on an eligible paid Render service and set `BOT_DATA_DIR` to its mount path.
- Free Render web services spin down after 15 minutes without inbound traffic and lose local filesystem changes when they spin down. Long polling alone does not count as inbound traffic. A free web service is therefore not a reliable always-on home for a polling bot. Use an always-on paid service or redesign deployment around webhooks with the corresponding Telegram webhook configuration.

## Environment variable priority

| Setting | Primary | Fallbacks |
|---|---|---|
| Telegram token | `BOT_TOKEN` | `TELEGRAM_BOT_TOKEN` |
| Admin IDs | `ADMIN_IDS` | `ADMIN_ID`, then `ADMIN_USER_ID` |
| Channel | `CHANNEL_ID` | `TELEGRAM_CHANNEL_ID` |
| HTTP port | `PORT` | `WEB_PORT`, then `10000` |
| Data directory | `BOT_DATA_DIR` | `DATA_DIR`, then repository root |

For admin IDs, the app tries the next alias if a higher-priority value is empty or malformed. For token/channel aliases, fallback is used when the primary value is empty or absent; an invalid but non-empty token is not silently replaced.

## Values to configure

Set real values in Render Environment, not in Git:
- `BOT_TOKEN`: current token from BotFather
- `ADMIN_IDS`: numeric Telegram user ID(s), comma-separated
- `CHANNEL_ID`: optional until publishing is configured
- `PORT`: normally supplied by Render; do not override unless necessary
- `BOT_DATA_DIR`: optional; persistent storage requires a persistent disk on a plan that supports it

Never commit a real `.env` file or token. Keep primary values set and aliases empty in normal operation.

## Important behavior and safety

- Ordinary member messages receive no automatic response.
- Only configured numeric admin IDs can use commands, and admin commands work only in private chats.
- Draft creation and publishing-after-explicit-approval are separate switches.
- Automatic replies and automatic publishing remain disabled and cannot be enabled from the panel.
- Search is clearly marked as unavailable until a real search provider is integrated; the panel no longer presents a nonfunctional search toggle.
- A failed publish keeps the draft. A successful publish removes it from the pending queue.
- Render dashboard settings are not changed by Git commits unless the service is managed through a synced Blueprint. Update Build Command, Start Command, and Health Check Path in the service dashboard.
