#!/bin/bash
# Ops watchdog: send queued alert emails (LOCAL ONLY; 2026-11-16). Called by the Morning Brief app's launch.sh on every
# launch, so it runs with the app's Desktop permission. The repo path lives in config.json next to this file: when the
# repo moves, change it there (and in launch.sh).
WD="$HOME/Library/Application Support/pa-ops-watchdog"
ls "$WD"/outbox/*.json >/dev/null 2>&1 || exit 0
REPO=$(/usr/bin/python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["repo"])' "$WD/config.json") || exit 1
cd "$REPO" || exit 1
export PYTHONPATH=.:local/gs_sweep
python3 -u -W ignore "$WD/send_outbox.py"
