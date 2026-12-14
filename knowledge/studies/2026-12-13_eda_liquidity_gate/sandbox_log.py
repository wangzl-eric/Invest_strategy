# 2026-12-13, night: written by researcher etf-pairs-rv (goal G131), for the train sandbox the owner allowed (DX136).
"""Every run on the years to 2021 that tries or reads something new after the looks gets a line in sandbox_log.jsonl.

Not a trial and not a look. A line says when, what was changed against the recorded rule, what was read and the numbers.
Building a page again from the same numbers adds no line."""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

FILE = Path(__file__).resolve().parent / "sandbox_log.jsonl"


def rows(file: Path = FILE) -> list[dict]:
    return (
        [json.loads(x) for x in file.read_text().splitlines() if x.strip()]
        if file.exists()
        else []
    )


def write(changed: str, read: str, result: dict, file: Path = FILE) -> dict:
    """Add a line, unless one with the same change, reading and numbers is there. Returns the line."""
    known = rows(file)
    for x in known:
        if (x["changed"], x["read"], x["result"]) == (changed, read, result):
            return x
    line = {
        "run": len(known) + 1,
        "time": datetime.now(ZoneInfo("Asia/Singapore")).isoformat(timespec="seconds"),
        "changed": changed,
        "read": read,
        "data_to": "2021-12-31",
        "result": result,
    }
    with file.open("a") as f:
        f.write(json.dumps(line, ensure_ascii=False) + "\n")
    return line
