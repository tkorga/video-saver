#!/usr/bin/env bash
# Start Video Saver. The first run sets everything up (about a minute); later runs start right away.
#
#   ./start.sh                  start the server and open the page
#   ./start.sh --update         update yt-dlp first (do this when a site stops working)
#   ./start.sh --autostart on   start it by itself whenever you log in to this Mac (off: stop that)
set -euo pipefail
ROOT="$(cd "$(dirname "$0")" && pwd)"
cd "$ROOT/server"

LABEL="io.github.tkorga.videosaver"
AGENT="$HOME/Library/LaunchAgents/$LABEL.plist"
LOG="$HOME/Library/Logs/VideoSaver.log"
if [ "${1:-}" = "--autostart" ]; then
  launchctl bootout "gui/$(id -u)/$LABEL" 2>/dev/null || true
  case "${2:-}" in
    on)
      # Stop a copy started by hand, so the two don't fight over the port.
      for pid in $(lsof -ti "tcp:${PORT:-8000}" -sTCP:LISTEN 2>/dev/null); do
        if ps -o command= -p "$pid" | grep -q "app.py"; then kill "$pid"; fi
      done
      mkdir -p "$(dirname "$AGENT")" "$(dirname "$LOG")"
      cat > "$AGENT" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key><string>$LABEL</string>
  <key>ProgramArguments</key><array><string>/bin/bash</string><string>$ROOT/start.sh</string></array>
  <key>EnvironmentVariables</key>
  <dict>
    <key>VIDEO_SAVER_NO_BROWSER</key><string>1</string>
    <key>VIDEO_SAVER_KEEP_AWAKE</key><string>1</string>
    <key>PATH</key><string>/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin</string>
  </dict>
  <key>RunAtLoad</key><true/>
  <key>KeepAlive</key><true/>
  <key>ThrottleInterval</key><integer>30</integer>
  <key>StandardOutPath</key><string>$LOG</string>
  <key>StandardErrorPath</key><string>$LOG</string>
</dict>
</plist>
PLIST
      launchctl bootstrap "gui/$(id -u)" "$AGENT"
      echo "Video Saver now starts by itself when you log in, and is starting now."
      echo "Its messages (including your links) are in: $LOG"
      echo "To stop that: ./start.sh --autostart off"
      ;;
    off)
      rm -f "$AGENT"
      echo "Video Saver no longer starts by itself, and has been stopped."
      ;;
    *)
      echo "Use: ./start.sh --autostart on   or   ./start.sh --autostart off"
      exit 1
      ;;
  esac
  exit 0
fi

# Python 3.10 or newer is needed. macOS's built-in python3 is often 3.9, so look for a newer one first.
PYTHON=""
[ -x .venv/bin/python ] && PYTHON=.venv/bin/python
for candidate in python3.13 python3.12 python3.11 python3.10 python3; do
  [ -n "$PYTHON" ] && break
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

# Started at login (--autostart): keep the Mac from going to sleep on its own while the server runs.
if [ "${VIDEO_SAVER_KEEP_AWAKE:-}" = "1" ]; then
  exec /usr/bin/caffeinate -i .venv/bin/python app.py
fi
exec .venv/bin/python app.py
