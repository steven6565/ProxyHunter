#!/usr/bin/env bash
set -euo pipefail
DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$DIR"
SERVICE_NAME="proxyhunter-backend"
SERVICE_FILE="/etc/systemd/system/${SERVICE_NAME}.service"
if [ "$(id -u)" -eq 0 ]; then SUDO=""; else SUDO="sudo"; fi

# shellcheck disable=SC1091
set -a; source .env 2>/dev/null || true; set +a
PORT="${PROXYHUNTER_PORT:-8000}"

if [ -f "$SERVICE_FILE" ] && command -v systemctl >/dev/null 2>&1 && [ -d /run/systemd/system ]; then
  $SUDO systemctl stop "$SERVICE_NAME"
  echo "Stopped $SERVICE_NAME (systemd)"
  exit 0
fi

# Kill the tracked PID, then any orphaned backend still holding the API port.
if [ -f server/server.pid ]; then
  PID="$(cat server/server.pid 2>/dev/null || true)"
  if [ -n "$PID" ]; then
    kill "$PID" 2>/dev/null || true
    for _ in $(seq 1 20); do
      if ! kill -0 "$PID" 2>/dev/null; then break; fi
      sleep 0.5
    done
    kill -9 "$PID" 2>/dev/null || true
  fi
  rm -f server/server.pid
fi

# An older process may own the port without being in server.pid (restart races).
pkill -f 'server/main.py' 2>/dev/null || true
if command -v fuser >/dev/null 2>&1; then
  $SUDO fuser -k "${PORT}/tcp" 2>/dev/null || true
elif command -v ss >/dev/null 2>&1; then
  OWNER="$(ss -ltnp 2>/dev/null | awk -v p=":${PORT}" 'index($0,p) { for(i=1;i<=NF;i++) if($i ~ /pid=/) { gsub(/.*pid=|,.*/,"",$i); print $i; exit } }')"
  if [ -n "${OWNER:-}" ]; then kill -9 "$OWNER" 2>/dev/null || true; fi
fi
echo "Stopped (port ${PORT} cleared)"
