#!/usr/bin/env bash
# Start everything HospitalMind needs and open the live demo.
#   ./scripts/start_demo.sh          # start ollama + dashboard, open browser, auto-start sim
#   ./scripts/start_demo.sh --stop   # stop the dashboard server
set -euo pipefail

cd "$(dirname "$0")/.."
PORT=8000
export PATH="$HOME/.local/bin:$PATH"

if [[ "${1:-}" == "--stop" ]]; then
  pkill -f "uvicorn dashboard.app" 2>/dev/null || true
  echo "Dashboard stopped."
  exit 0
fi

# 1. Ollama (LLM backend)
if ! curl -sf http://localhost:11434/api/tags >/dev/null; then
  echo "Starting ollama..."
  ollama serve >/tmp/ollama.log 2>&1 &
  until curl -sf http://localhost:11434/api/tags >/dev/null; do sleep 1; done
fi
echo "Ollama up."

# 2. Dashboard server (replaces any stale one)
pkill -f "uvicorn dashboard.app" 2>/dev/null || true
sleep 1
poetry run uvicorn dashboard.app:app --port "$PORT" >/tmp/hospitalmind_dashboard.log 2>&1 &
until curl -sf "http://localhost:$PORT/" >/dev/null; do sleep 1; done
echo "Dashboard up at http://localhost:$PORT"

# 3. Kick off the simulation and open the browser
curl -sf -X POST "http://localhost:$PORT/control/start" >/dev/null
open "http://localhost:$PORT"
echo "Simulation running. Logs: /tmp/hospitalmind_dashboard.log"
