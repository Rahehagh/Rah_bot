#!/usr/bin/env bash
set -u

cd "$(dirname "$0")/.."

echo "[build] Python: $(python --version 2>&1)"
echo "[build] Installing the pinned production dependencies"
if [ -f "requirements.txt" ] && python -m pip install --no-cache-dir -r requirements.txt; then
  echo "[build] Dependencies installed from requirements.txt"
  exit 0
fi

echo "[build] Primary dependency manifest failed; trying the Render manifest"
if [ -f "requirements-render.txt" ] && python -m pip install --no-cache-dir -r requirements-render.txt; then
  echo "[build] Dependencies installed from requirements-render.txt"
  exit 0
fi

echo "[build] ERROR: all dependency installation routes failed" >&2
exit 1
