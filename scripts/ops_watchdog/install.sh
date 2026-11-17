#!/bin/bash
# Install or update the ops watchdog for the current user (no sudo). Copies the scripts to
# ~/Library/Application Support/pa-ops-watchdog (launchd cannot read the repo on the Desktop), writes config.json with
# the main checkout's path, and (re)loads the two LaunchAgents. Overwritten files are kept as *.bak-<date>.
# The launch.sh hook and the root wake job are separate steps: see README.md.
set -euo pipefail
SRC="$(cd "$(dirname "$0")" && pwd)"
WD="$HOME/Library/Application Support/pa-ops-watchdog"
LA="$HOME/Library/LaunchAgents"
STAMP=$(date +%Y-%m-%d-%H%M)
REPO="$(cd "$SRC" && git rev-parse --path-format=absolute --git-common-dir)"; REPO="${REPO%/.git}"
mkdir -p "$WD/outbox" "$WD/sent" "$WD/wake"

backup() { [ -f "$1" ] && ! cmp -s "$1" "$2" && cp -p "$1" "$1.bak-$STAMP" && echo "backup: $1.bak-$STAMP"; return 0; }

for f in watchdog.py send_outbox.py send_outbox.sh; do
  backup "$WD/$f" "$SRC/$f"; cp "$SRC/$f" "$WD/$f"
done
cp "$SRC/wake/schedule_wakes.sh" "$SRC/wake/com.pa-ops.wake-schedule.plist" "$WD/wake/"
chmod +x "$WD/watchdog.py" "$WD/send_outbox.sh"
/usr/bin/python3 -c 'import json,sys; json.dump({"repo": sys.argv[2]}, open(sys.argv[1], "w"), indent=1)' "$WD/config.json" "$REPO"
echo "repo for sending: $REPO"

for label in com.zelin.ops-watchdog com.zelin.ops-keepawake; do
  tmp=$(mktemp)
  sed "s|__HOME__|$HOME|g" "$SRC/$label.plist" > "$tmp"
  backup "$LA/$label.plist" "$tmp"
  launchctl bootout "gui/$(id -u)/$label" 2>/dev/null || true
  mv "$tmp" "$LA/$label.plist"; chmod 644 "$LA/$label.plist"
  launchctl bootstrap "gui/$(id -u)" "$LA/$label.plist"
  echo "loaded $label"
done
