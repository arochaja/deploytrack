#!/bin/sh
# Start the presentation demo: fictional people shaped like the real tracker, fresh every time.
# Your real tracker (data/deploytrack.db) is never touched. AI uses whatever .env says (Ollama locally).
#   ./run-demo.sh        then open http://127.0.0.1:8000
cd "$(dirname "$0")"
rm -f data/demo.db data/demo.db-shm data/demo.db-wal   # demo data only: regenerated on start
if grep -q '^AI_BASE_URL=http://127.0.0.1:11434' .env 2>/dev/null && ! curl -sf -m 2 http://127.0.0.1:11434/api/version >/dev/null; then
  echo "Starting Ollama..." && brew services start ollama >/dev/null
fi
DEMO_MODE=true DB_PATH=data/demo.db exec ./run.sh "$@"
