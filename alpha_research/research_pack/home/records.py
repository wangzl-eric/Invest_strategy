"""The signal ledger and the strategy pool, read without changing anything (G191).

The database also holds account tables. This module opens it read-only and names two tables, ``signal_ledger`` and
``strategy_pool``; nothing else in the package opens it.
"""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Tuple

from alpha_research.lead.scoreboard import is_rerun
from alpha_research.research_pack.home.gitsrc import SGT


def _at(value: str) -> datetime:
    """The ledger's naive times are UTC."""
    return datetime.fromisoformat(value).replace(tzinfo=timezone.utc).astimezone(SGT)


def read(db: Path) -> Tuple[List[Dict], List[Dict]]:
    """(ledger rows oldest first, pool rows). Raises ``sqlite3.Error`` or ``FileNotFoundError``."""
    if not db.exists():
        raise FileNotFoundError(db.name)
    con = sqlite3.connect(f"file:{db}?mode=ro", uri=True, timeout=5)
    try:
        rows = con.execute(
            "SELECT id, signal_id, family, spec_hash, verdict, idea_ids, created_at FROM signal_ledger ORDER BY id"
        ).fetchall()
        pool = con.execute(
            "SELECT strategy_id, state, latest_run_id, latest_verdict, state_history_json, registered_at, updated_at "
            "FROM strategy_pool ORDER BY id"
        ).fetchall()
    finally:
        con.close()
    ledger, seen = [], set()
    for rid, signal_id, family, spec_hash, verdict, ideas, at in rows:
        look = verdict == "EDA_LOOK"
        trial = not look and not is_rerun(spec_hash) and spec_hash not in seen
        if trial:
            seen.add(spec_hash)
        ledger.append(
            {
                "id": rid,
                "signal_id": signal_id,
                "family": family,
                "verdict": verdict or "",
                "ideas": [i.strip() for i in (ideas or "").split(",") if i.strip()],
                "at": _at(at),
                "look": look,
                "trial": trial,
            }
        )
    return ledger, [
        {
            "strategy_id": s,
            "state": state,
            "run": run or "",
            "verdict": verdict or "",
            "history": json.loads(hist or "[]"),
            "at": _at(updated or registered),
        }
        for s, state, run, verdict, hist, registered, updated in pool
    ]
