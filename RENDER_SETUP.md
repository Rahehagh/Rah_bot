# Render setup and fallback routes

This service is a Python Telegram polling bot with a small HTTP health server.
Keep automatic replies to members disabled. Publishing must remain approval-only.

## Render service settings

- Runtime: Python 3
- Root Directory: leave empty (repository root)
- Build Command: `bash scripts/render_build.sh`
- Start Command: `bash scripts/render_start.sh`
- Health Check Path: `/health`
- Python version: `.python-version` pins 3.12; optionally set `PYTHON_VERSION=3.12` in Render.

The build script tries, in order:
1. `requirements.txt`
2. `requirements-render.txt`
3. Direct pinned install of `python-telegram-bot==21.10`

The start script tries `bot.py`, then `main.py`. It does not start a second bot process.

## Environment variable priority

The application uses the first non-empty value in this order:

| Setting | Primary | Fallbacks |
|---|---|---|
| Telegram token | `BOT_TOKEN` | `TELEGRAM_BOT_TOKEN` |
| Admin IDs | `ADMIN_IDS` | `ADMIN_ID`, then `ADMIN_USER_ID` |
| Channel | `CHANNEL_ID` | `TELEGRAM_CHANNEL_ID` |
| HTTP port | `PORT` | `WEB_PORT`, then `10000` |
| Data directory | `BOT_DATA_DIR` | `DATA_DIR`, then repository root |

For admin IDs, the app tries the next alias if a higher-priority value is empty or malformed.
For token/channel aliases, fallback is used when the primary value is empty or absent; an invalid but non-empty token is not silently replaced.

## Values to configure

Set the real values in Render Environment, not in Git:
- `BOT_TOKEN`: the current token from BotFather
- `ADMIN_IDS`: numeric Telegram user ID(s), comma-separated
- `CHANNEL_ID`: optional until publishing is configured
- `PORT`: normally supplied by Render; do not override unless necessary
- `BOT_DATA_DIR`: optional; persistent storage requires a persistent disk on a plan that supports it

Do not create multiple competing token values unless deliberately migrating. Keep the primary value set and leave aliases empty in normal operation. Never commit a real `.env` file or token.

## Important limits

- A fallback install cannot fix a Render service configured with the wrong Root Directory. Keep Root Directory empty for this repository layout.
- A fallback start script cannot repair a missing token or invalid admin ID; it reports the configuration error clearly.
- Render dashboard settings are not changed by committing these files. Update Build Command, Start Command, and Health Check Path in the service settings (or apply a reviewed Blueprint).
- Free instance storage is ephemeral; `BOT_DATA_DIR` does not make data persistent by itself.
