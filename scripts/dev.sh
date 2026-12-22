#!/usr/bin/env bash
# One-command launcher for Ember on macOS and Linux: API + frontend + browser. On Windows use dev.ps1.
#
#   scripts/dev.sh [--demo] [--port N] [--force] [--no-browser]
#
#   --demo        synthetic data instead of GRID data
#   --port N      preferred API port (default 8000); the next free one is used if it is taken
#   --force       rebuild the data cache
#   --no-browser  do not open the browser
#
# Creates the venv if missing, installs dependencies, builds the data cache (unless in demo mode)
# and starts both servers. Ctrl+C stops both. Works with the bash 3.2 that macOS ships.

set -euo pipefail

say() { printf '\033[36m[ember] %s\033[0m\n' "$1"; }
fail() {
  printf '\033[31m[ember] %s\033[0m\n' "$1" >&2
  exit 1
}

demo=0 port=8000 force=0 browser=1
while [ $# -gt 0 ]; do
  case "$1" in
    --demo) demo=1 ;;
    --port)
      case "${2:-}" in '' | *[!0-9]*) fail "--port needs a number" ;; esac
      port=$2
      shift
      ;;
    --force) force=1 ;;
    --no-browser) browser=0 ;;
    *) fail "Unknown argument: $1" ;;
  esac
  shift
done

cd "$(dirname "$0")/.."
python=.venv/bin/python
api='' web=''

stop() {
  trap - EXIT INT TERM
  for pid in $web $api; do kill "$pid" 2>/dev/null || true; done
  wait 2>/dev/null || true
}
trap stop EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

# --- 1. Dependencies ---
node -e 'const [a, b] = process.versions.node.split(".").map(Number); process.exit(a > 22 || (a === 22 && b >= 12) ? 0 : 1)' \
  2>/dev/null || fail "Node.js 22.12 or later is required. Install it from https://nodejs.org and run this again."

if [ ! -x "$python" ]; then
  base=''
  for candidate in python3.13 python3 python python3.14; do
    if "$candidate" -c 'import sys; sys.exit(sys.version_info < (3, 13))' 2>/dev/null; then
      base=$candidate
      break
    fi
  done
  [ -n "$base" ] || fail "Python 3.13 or later is required. Install it from https://www.python.org and run this again."
  say "Creating virtual environment..."
  if ! "$base" -m venv .venv; then
    rm -rf .venv # half made: the next run would take it for a good one
    fail "The virtual environment could not be created. On Debian and Ubuntu, install the python3-venv package for $base."
  fi
fi
say "Installing Python dependencies (about a minute the first time)..."
"$python" -m pip install -q --disable-pip-version-check -e ".[dev]" || fail "Installing Python dependencies failed"

if [ ! -d frontend/node_modules ]; then
  say "Installing frontend dependencies..."
  npm --prefix frontend ci || fail "Installing frontend dependencies failed"
fi

# --- 2. Data ---
if [ "$demo" = 1 ]; then
  export EMBER_DEMO=1
  say "DEMO mode: synthetic data"
else
  export EMBER_DEMO=''
  # The builder checks its own fingerprint and returns at once if nothing changed
  say "Checking data cache (the first build takes a minute)..."
  if [ "$force" = 1 ]; then set -- --force; else set --; fi
  "$python" -m ember_data "$@" || fail "Reading the GRID data failed"
  say "Checking accuracy results (measured once, about half a minute)..."
  "$python" -m ember_model --backtest --patch-weight --if-missing >/dev/null || fail "Measuring accuracy failed"
fi

# --- 3. Backend ---
free_port=$("$python" - "$port" <<'PY'
import socket, sys

port = int(sys.argv[1])
while True:
    with socket.socket() as s:
        if s.connect_ex(("127.0.0.1", port)) != 0:
            break
    port += 1
print(port)
PY
)
[ "$free_port" = "$port" ] || say "Port $port is in use, using $free_port for the API"
export EMBER_API_PORT=$free_port
"$python" -m uvicorn backend.app:app --reload --reload-dir backend --reload-dir ember_data --reload-dir ember_model \
  --host 127.0.0.1 --port "$free_port" &
api=$!

tries=0
until "$python" -c "import urllib.request as r; r.urlopen('http://127.0.0.1:$free_port/api/meta/info', timeout=2)" 2>/dev/null; do
  kill -0 "$api" 2>/dev/null || fail "The API stopped while starting. See its output above."
  tries=$((tries + 1))
  [ "$tries" -lt 120 ] || fail "The API did not answer within 60 seconds."
  sleep 0.5
done

# --- 4. Frontend (runs until Ctrl+C) ---
say "API ready on port $free_port. Starting the frontend..."
if [ "$browser" = 1 ]; then set -- --open; else set --; fi
(cd frontend && exec node node_modules/vite/bin/vite.js "$@") &
web=$!
wait "$web"
