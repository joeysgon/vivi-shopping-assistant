#!/bin/bash
# run_render_check.sh - starts the real dashboard on port 8767 with a TEMP data folder,
# runs render_check.mjs in a fake browser (jsdom), stops the server and cleans up.
# Needs: `uv sync` done (nodejs-wheel-binaries) and jsdom installed in /tmp/shop_jsdom
# (cd /tmp/shop_jsdom && npm install jsdom). Never touches the project's data/ folder.
export PATH="$HOME/.local/bin:$PATH"
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
cd "$ROOT" || exit 1
NW="$ROOT/.venv/lib/python3.12/site-packages/nodejs_wheel"
export PATH="$NW/bin:$PATH"

DATA=/tmp/shop_86
PORT=8767
rm -rf "$DATA"
mkdir -p "$DATA"

WISHLIST_PATH="$DATA/wishlist.json" DASHBOARD_PORT=$PORT "$ROOT/.venv/bin/python" -m shopping_agent.web > "$DATA/server.log" 2>&1 &
SERVER_PID=$!

# Wait up to 30 seconds for the server.
READY=0
for i in $(seq 1 30); do
  if curl -s -o /dev/null "http://127.0.0.1:$PORT/api/language"; then READY=1; break; fi
  sleep 1
done

CODE=3
if [ "$READY" = "1" ]; then
  BASE_URL="http://127.0.0.1:$PORT" STATIC_DIR="$ROOT/src/shopping_agent/web/static" \
  JSDOM_DIR=/tmp/shop_jsdom REPORTS_PATH="$DATA/reports.json" \
  node "$ROOT/tests/frontend/render_check.mjs"
  CODE=$?
else
  echo "Server did not start"; cat "$DATA/server.log"
fi

kill $SERVER_PID 2>/dev/null
wait $SERVER_PID 2>/dev/null
rm -rf "$DATA"
if [ "$CLEAN_JSDOM" = "1" ]; then rm -rf /tmp/shop_jsdom; fi
exit $CODE
