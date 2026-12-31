#!/usr/bin/env bash
# Start Video Saver. The first run sets everything up (about a minute); later runs start right away.
#
#   ./start.sh            start the server and open the page
#   ./start.sh --update   update yt-dlp first (do this when a site stops working)
set -euo pipefail
cd "$(dirname "$0")/server"

# Python 3.10 or newer is needed. macOS's built-in python3 is often 3.9, so look for a newer one first.
PYTHON=""
for candidate in python3.13 python3.12 python3.11 python3.10 python3; do
  if command -v "$candidate" >/dev/null 2>&1 && "$candidate" -c 'import sys; sys.exit(sys.version_info < (3, 10))' 2>/dev/null; then
    PYTHON="$candidate"
    break
  fi
done
if [ -z "$PYTHON" ]; then
  echo "Video Saver needs Python 3.10 or newer."
  echo "Install it with Homebrew (brew install python) or from https://www.python.org/downloads/ and run ./start.sh again."
  exit 1
fi

if [ ! -x .venv/bin/python ]; then
  echo "First run: setting up (this takes about a minute)..."
  "$PYTHON" -m venv .venv
fi

# Install or update the packages when requirements.txt changes.
STAMP=.venv/.requirements-installed
if [ ! -f "$STAMP" ] || ! cmp -s requirements.txt "$STAMP"; then
  .venv/bin/python -m pip install --quiet --upgrade pip
  .venv/bin/python -m pip install --quiet -r requirements.txt
  cp requirements.txt "$STAMP"
fi

if [ "${1:-}" = "--update" ]; then
  echo "Updating yt-dlp..."
  .venv/bin/python -m pip install --quiet --upgrade "yt-dlp[default]"
  .venv/bin/python -c 'import yt_dlp; print("yt-dlp", yt_dlp.version.__version__)'
fi

if ! command -v deno >/dev/null 2>&1; then
  echo "Tip: for the most reliable YouTube downloads, install Deno once: brew install deno"
fi

exec .venv/bin/python app.py
