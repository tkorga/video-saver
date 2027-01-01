#!/usr/bin/env bash
# Start Video Saver. The first run sets everything up (about a minute); later runs start right away.
#
#   ./start.sh                  start the server and open the page
#   ./start.sh --update         update yt-dlp first (do this when a site stops working)
#   ./start.sh --autostart on   start it by itself whenever you log in to this Mac (off: stop that)
#   ./start.sh --status         is it running, does it start at login, and what are the links
set -euo pipefail
ROOT="$(cd "$(dirname "$0")" && pwd)"
cd "$ROOT/server"

LABEL="io.github.tkorga.videosaver"
AGENT="$HOME/Library/LaunchAgents/$LABEL.plist"
LOG="$HOME/Library/Logs/VideoSaver.log"
# macOS doesn't let programs started at login read Desktop, Documents or Downloads, so the login copy runs
# from here. ./start.sh --autostart on (re)installs it from this folder.
INSTALL="$HOME/Library/Application Support/VideoSaver"
if [ "${1:-}" = "--status" ]; then
  port="${PORT:-8000}"
  if health=$(curl -fsS --max-time 3 "http://localhost:$port/api/health" 2>/dev/null); then
    echo "Running on this Mac (port $port), version $(echo "$health" | sed -E 's/.*"version":"([^"]*)".*/\1/')."
  else
    echo "Not running on port $port. Start it with ./start.sh"
  fi
  if [ -f "$AGENT" ]; then echo "Starts by itself at login: yes (./start.sh --autostart off to stop that)"; else echo "Starts by itself at login: no (./start.sh --autostart on)"; fi
  if [ -f "$LOG" ]; then
    echo "Links (they include your key, keep them private):"
    grep -E "On this Mac:|On your phone|From anywhere:" "$LOG" | tail -3
  fi
  exit 0
fi

if [ "${1:-}" = "--autostart" ]; then
  launchctl bootout "gui/$(id -u)/$LABEL" 2>/dev/null || true
  case "${2:-}" in
    on)
      # Stop a copy started by hand, so the two don't fight over the port.
      for pid in $(lsof -ti "tcp:${PORT:-8000}" -sTCP:LISTEN 2>/dev/null); do
        if ps -o command= -p "$pid" | grep -q "app.py"; then kill "$pid"; fi
      done
      mkdir -p "$(dirname "$AGENT")" "$(dirname "$LOG")" "$INSTALL"
      if [ "$ROOT" != "$INSTALL" ]; then
        # First make sure this folder is set up (Python environment, packages and API key)...
        VIDEO_SAVER_SETUP_ONLY=1 "$ROOT/start.sh"
        # ...then copy it, environment and key included, to where the login copy is allowed to run.
        rsync -a --delete --exclude '.pytest_cache' --exclude '__pycache__' --exclude 'tests' "$ROOT/server/" "$INSTALL/server/"
        cp "$ROOT/start.sh" "$INSTALL/start.sh"
      fi
      cat > "$AGENT" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key><string>$LABEL</string>
  <key>ProgramArguments</key><array><string>/bin/bash</string><string>$INSTALL/start.sh</string></array>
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
      echo "After changing or updating Video Saver, run ./start.sh --autostart on again to refresh the login copy."
      ;;
    off)
      rm -f "$AGENT"
      rm -rf "$INSTALL"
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

# Sites change often and yt-dlp keeps up, so it's updated on request (--update) and by itself once a week.
# A failed weekly update (no internet, say) is skipped quietly and tried again next start.
YTDLP_STAMP=.venv/.yt-dlp-updated
weekly_update_due() {
  [ ! -f "$YTDLP_STAMP" ] || [ -n "$(find "$YTDLP_STAMP" -mtime +6 2>/dev/null)" ]
}
if [ "${1:-}" = "--update" ] || { [ -z "${VIDEO_SAVER_NO_AUTO_UPDATE:-}" ] && weekly_update_due; }; then
  [ "${1:-}" = "--update" ] && echo "Updating yt-dlp..." || echo "Weekly check for a newer yt-dlp..."
  if .venv/bin/python -m pip install --quiet --upgrade "yt-dlp[default,curl-cffi]" 2>/dev/null; then
    touch "$YTDLP_STAMP"
    .venv/bin/python -c 'import yt_dlp; print("yt-dlp", yt_dlp.version.__version__)'
  else
    echo "Couldn't update yt-dlp right now; carrying on with the installed version."
  fi
fi

if ! command -v deno >/dev/null 2>&1; then
  echo "Tip: for the most reliable YouTube downloads, install Deno once: brew install deno"
fi

[ "${VIDEO_SAVER_SETUP_ONLY:-}" = "1" ] && exit 0

# Started at login (--autostart): keep the Mac from going to sleep on its own while the server runs.
if [ "${VIDEO_SAVER_KEEP_AWAKE:-}" = "1" ]; then
  exec /usr/bin/caffeinate -i .venv/bin/python app.py
fi
exec .venv/bin/python app.py
