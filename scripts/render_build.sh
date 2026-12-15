#!/usr/bin/env bash
set -u

cd "$(dirname "$0")/.."

echo "[build] Python: $(python --version 2>&1)"

echo "[build] Primary route: requirements.txt"
if [ -f "requirements.txt" ] && python -m pip install -r requirements.txt; then
  echo "[build] Dependencies installed from requirements.txt"
  exit 0
fi

echo "[build] Primary route unavailable or failed; trying requirements-render.txt"
if [ -f "requirements-render.txt" ] && python -m pip install -r requirements-render.txt; then
  echo "[build] Dependencies installed from requirements-render.txt"
  exit 0
fi

echo "[build] Manifest routes failed; final fallback: install the bot's pinned runtime dependency"
exec python -m pip install --no-cache-dir "python-telegram-bot==21.10"
