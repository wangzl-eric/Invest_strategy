#!/usr/bin/env python3
"""Send the ops watchdog's queued alert emails through the morning brief's mail path (LOCAL ONLY; 2026-11-16).

Started by the Morning Brief app's launch.sh (the app holds the Desktop permission; launchd itself cannot read the
repo). Uses local/gs_sweep/run_brief.py as is: `send()` (Gmail SMTP, app password from the repo's .env, retries) and
`TO` (the owner, sender and only recipient). The address and the password stay in those files: this script never
reads, prints or logs them.

  send_outbox.py            # send every outbox/*.json, move each to sent/ when it went out
"""
from __future__ import annotations

import json
import os
import sys
from datetime import datetime
from email.message import EmailMessage
from email.utils import formatdate, make_msgid
from pathlib import Path

WD = Path(
    os.environ.get("OPS_WATCHDOG_HOME")
    or Path.home() / "Library/Application Support/pa-ops-watchdog"
)
LOG = Path.home() / "Library/Logs/ops-watchdog.log"


def log(msg: str) -> None:
    line = f"{datetime.now():%Y-%m-%d %H:%M:%S} send: {msg}"
    print(line, flush=True)
    with LOG.open("a") as f:
        f.write(line + "\n")


def main() -> int:
    files = sorted((WD / "outbox").glob("*.json"))
    if not files:
        return 0
    import run_brief as rb  # needs cwd = repo and PYTHONPATH=.:local/gs_sweep (send_outbox.sh)

    (WD / "sent").mkdir(exist_ok=True)
    bad = 0
    for p in files:
        try:
            m = json.loads(p.read_text())
            msg = EmailMessage()
            msg["Subject"] = m["subject"]
            msg["From"] = msg["To"] = rb.TO
            msg["Date"] = formatdate(localtime=True)
            msg["Message-ID"] = make_msgid(domain="pa-ops.local")
            msg.set_content(m["body"])
            rb.send(msg)
            p.replace(WD / "sent" / p.name)
            log(f"sent {p.name}: {m['subject'][:80]}")
        except (
            Exception
        ) as exc:  # keep the file for the next try; never echo the exception text (it may hold SMTP detail)
            bad += 1
            log(f"NOT sent {p.name}: {type(exc).__name__}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
