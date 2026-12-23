#!/bin/bash
# start-vivi.sh - starts Vivi and opens it in your Windows browser.
# The "Vivi" desktop icon runs this file. Keep the window open while you use Vivi.
export PATH="$HOME/.local/bin:$PATH"
cd "$(dirname "$0")/.." || exit 1
URL="http://127.0.0.1:8000"

open_browser() { explorer.exe "$URL" >/dev/null 2>&1 || true; }

echo "================================================"
echo "  Vivi - your shopping assistant"
echo "================================================"
if aws sts get-caller-identity >/dev/null 2>&1; then
  echo "  AWS: logged in. Research and chat will work."
else
  echo "  AWS: not logged in, or the session expired."
  echo "  Research and chat need it: double-click the"
  echo "  'Vivi - AWS login' icon on your desktop."
  echo "  Everything else in Vivi works without it."
fi
echo

if curl -s -o /dev/null "$URL/api/language"; then
  echo "  Vivi is already running. Opening $URL"
  open_browser
  echo
  read -r -p "  Press Enter to close this window..." _
  exit 0
fi

echo "  Starting Vivi at $URL"
echo "  Keep this window open while you use Vivi."
echo "  To stop Vivi: close this window, or press Ctrl+C."
echo
# Open the browser as soon as Vivi answers (at most 30 seconds).
( for i in $(seq 1 30); do
    if curl -s -o /dev/null "$URL/api/language"; then open_browser; exit 0; fi
    sleep 1
  done ) &
uv run python -m shopping_agent.web
echo
read -r -p "  Vivi has stopped. Press Enter to close this window..." _