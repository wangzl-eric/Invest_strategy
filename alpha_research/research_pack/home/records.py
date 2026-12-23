"""The signal ledger and the strategy pool, read without changing anything (G191).

The database also holds account tables. This module opens it read-only and names three tables, ``signal_ledger``,
``experiment_ledger`` (only its late rows, G200) and ``strategy_pool``; nothing else in the package opens it.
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
    """The ledger's naive times are UTC; a time that carries its own offset (a late row's ``ran_at``) keeps it."""
    t = datetime.fromisoformat(value)
    return (t if t.tzinfo else t.replace(tzinfo=timezone.utc)).astimezone(SGT)


def _columns(con: sqlite3.Connection, table: str) -> set:
    return {r[1] for r in con.execute(f"PRAGMA table_info({table})")}


def stamp(db: Path) -> Tuple[Tuple[int, int], ...]:
    """What changes when the ledger file or its write-ahead log does; () without one."""
    return tuple(
        (p.stat().st_mtime_ns, p.stat().st_size)
        for p in (db, Path(f"{db}-wal"))
        if p.exists()
    )


def read(db: Path) -> Tuple[List[Dict], List[Dict]]:
    """(ledger rows oldest first, pool rows). Raises ``sqlite3.Error`` or ``FileNotFoundError``."""
    if not db.exists():
        raise FileNotFoundError(db.name)
    con = sqlite3.connect(f"file:{db}?mode=ro", uri=True, timeout=5)
    try:
        late = "ran_at" in _columns(con, "signal_ledger")
        rows = con.execute(
            "SELECT id, signal_id, family, spec_hash, verdict, idea_ids, created_at"
            + (", ran_at" if late else ", NULL")
            + " FROM signal_ledger ORDER BY id"
        ).fetchall()
        # Runs entered after the fact (G200): book trials sit in experiment_ledger; only those are read, each is one trial.
        book_late = (
            con.execute(
                "SELECT id, run_id, family, verdict, idea_ids, created_at, ran_at FROM experiment_ledger "
                "WHERE recorded_late = 1 ORDER BY id"
            ).fetchall()
            if {"ran_at", "recorded_late"} <= _columns(con, "experiment_ledger")
            else []
        )
        pool = con.execute(
            "SELECT strategy_id, state, latest_run_id, latest_verdict, state_history_json, registered_at, updated_at "
            "FROM strategy_pool ORDER BY id"
        ).fetchall()
    finally:
        con.close()
    ledger, seen = [], set()
    for rid, signal_id, family, spec_hash, verdict, ideas, created, ran in rows:
        at = (
            ran or created
        )  # a late row is dated by the run, not by the day it was written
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
                "late": bool(ran),
            }
        )
    for rid, run_id, family, verdict, ideas, created, ran in book_late:
        ledger.append(
            {
                "id": rid,
                "book": True,  # a row of experiment_ledger, not of signal_ledger
                "signal_id": run_id,
                "family": family or "",
                "verdict": verdict or "",
                "ideas": [i.strip() for i in (ideas or "").split(",") if i.strip()],
                "at": _at(ran or created),
                "look": False,
                "trial": True,
                "late": True,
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


def runs(db: Path) -> List[Dict]:
    """Every recorded run a card's cover can be drawn from (G213): screens and condition tests of ``signal_ledger``
    (not looks), and the rows of ``experiment_ledger`` that name a card. Oldest first; read-only.
    """
    if not db.exists():
        raise FileNotFoundError(db.name)
    con = sqlite3.connect(f"file:{db}?mode=ro", uri=True, timeout=5)
    try:
        sig = con.execute(
            "SELECT id, signal_id, spec_hash, verdict, idea_ids, created_at FROM signal_ledger "
            "WHERE verdict != 'EDA_LOOK' ORDER BY id"
        ).fetchall()
        cols = _columns(con, "experiment_ledger")
        late = {"ran_at", "recorded_late", "source_ref"} <= cols
        book = (
            con.execute(
                "SELECT id, strategy_id, run_id, verdict, sharpe, idea_ids, created_at"
                + (", recorded_late, ran_at, source_ref" if late else ", 0, NULL, NULL")
                + " FROM experiment_ledger ORDER BY id"
            ).fetchall()
            if cols
            else []
        )
    finally:
        con.close()
    out: List[Dict] = []
    seen = set()
    for rid, signal_id, spec_hash, verdict, ideas, created in sig:
        if is_rerun(spec_hash) or spec_hash in seen:
            continue
        seen.add(spec_hash)
        out.append(
            {
                "table": "signal_ledger",
                "id": rid,
                "run": f"{signal_id}@{spec_hash[:12]}",
                "signal_id": signal_id,
                "spec_hash": spec_hash,
                "verdict": verdict or "",
                "ideas": [i.strip() for i in (ideas or "").split(",") if i.strip()],
                "at": _at(created),
            }
        )
    for (
        rid,
        strategy,
        run_id,
        verdict,
        sharpe,
        ideas,
        created,
        is_late,
        ran,
        ref,
    ) in book:
        cards = [i.strip() for i in (ideas or "").split(",") if i.strip()]
        if not cards:
            continue
        out.append(
            {
                "table": "experiment_ledger",
                "id": rid,
                "run": run_id,
                "strategy_id": strategy,
                "verdict": verdict or "",
                "sharpe": sharpe,
                "ideas": cards,
                "at": _at(ran or created),
                "late": bool(is_late),
                "source_ref": ref or "",
            }
        )
    return out
