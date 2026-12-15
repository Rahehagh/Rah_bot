#!/usr/bin/env bash
set -eu

cd "$(dirname "$0")/.."

if [ -f "bot.py" ]; then
  echo "[start] Starting bot.py"
  exec python bot.py
fi

if [ -f "main.py" ]; then
  echo "[start] bot.py is absent; using main.py fallback"
  exec python main.py
fi

echo "[start] ERROR: neither bot.py nor main.py exists" >&2
exit 1
