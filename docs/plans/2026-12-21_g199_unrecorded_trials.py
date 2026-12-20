"""G199: what each late ledger entry would change. Reads only; writes no ledger row.

# 2026-12-21: created by researcher session spare-4 (research lead's goal G199).

1. Replays every ``signal_ledger`` row's Benjamini-Hochberg p-value from the rows before it.
2. Puts the unrecorded runs at their real time and replays again: which later value moves, and
   does a screen's value cross the line (0.067).
3. The largest raw p-value the next spec of a family may have, before and after.
4. The book side: the bar of the holdout run, and the deflated Sharpe of the two recorded
   risk-parity books and of the ladder's rung R1, under larger trial counts.
5. Tries late rows on a scratch copy of the one table (a temporary file) and reads what the
   audit, the scoreboard and the EDA check then say.

    PYTHONPATH=. python docs/plans/2026-12-21_g199_unrecorded_trials.py \
        --db <ledger database> --runs <data/backtest_runs>
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import math
import sqlite3
import tempfile
from datetime import date, datetime
from pathlib import Path
from typing import Dict, List, Optional

import numpy as np
import pandas as pd
import yaml

from alpha_research.backtests.stats.multiple_testing import fdr_correction
from alpha_research.backtests.stats.sharpe_tests import deflated_sharpe_ratio
from alpha_research.factory.config import load_factory_config

ROOT = Path(__file__).resolve().parents[2]
STUDIES = ROOT / "knowledge" / "studies"
OUT = Path(__file__).with_suffix(".json")
P_MAX = load_factory_config().quick_screen_p_max()

LADDER = STUDIES / "2026-12-16_ladder-r1-r2-r4"
HOLDOUT = STUDIES / "2026-12-15_eda_best-book" / "results" / "holdout.json"
LOOK = STUDIES / "2026-12-03_eda_etf_daily_timing" / "real_curve" / "look.json"
TRADING_DAYS = 252
LATE_FIELDS = ("recorded_late", "ran_at", "source_ref")


def sf(z: float) -> float:
    return 0.5 * math.erfc(z / math.sqrt(2))


def z_of(p: float) -> float:
    lo, hi = -9.0, 9.0
    for _ in range(80):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if sf(mid) > p else (lo, mid)
    return lo


def read_rows(db: Path) -> pd.DataFrame:
    """The signal ledger, oldest first. The connection is read-only."""
    with sqlite3.connect(f"file:{db}?mode=ro", uri=True) as c:
        rows = pd.read_sql("select * from signal_ledger order by id", c)
    if "recorded_late" in rows:  # G200 entered the missing look: leave it out here
        rows = rows[rows.recorded_late.fillna(0) == 0]
        rows = rows.drop(columns=list(LATE_FIELDS))
    return rows


def floors() -> Dict[str, int]:
    """The declared ``n_trials`` of every committed signal and condition spec, by id."""
    base = ROOT / "alpha_research" / "research"
    files = [
        *base.glob("signals/*/signal.yaml"),
        *base.glob("conditions/*/condition.yaml"),
    ]
    out = {}
    for f in files:
        y = yaml.safe_load(f.read_text())
        out[y.get("signal_id") or y.get("condition_id")] = int(y.get("n_trials", 1))
    return out


def adjust(pvals: Dict[str, float], key: str, floor: int) -> tuple:
    """``SignalLedger.bh_adjust`` on a plain dict: missing p = 1, padded with p = 1 to the floor."""
    v = [1.0 if x is None or np.isnan(x) else float(x) for x in pvals.values()]
    padded = np.array(v + [1.0] * max(0, floor - len(v)))
    _, adj = fdr_correction(padded)
    return float(adj[list(pvals).index(key)]), len(padded)


def replay(rows: pd.DataFrame, floor: Dict[str, int]) -> pd.DataFrame:
    """Every row's adjusted p from the rows of its family up to it, in time order."""
    seen: Dict[str, Dict[str, float]] = {}
    out = []
    for r in rows.sort_values("created_at", kind="stable").itertuples():
        fam = seen.setdefault(r.family, {})
        fam[r.spec_hash] = r.p_value
        bh, n = adjust(fam, r.spec_hash, floor.get(r.signal_id, 1))
        out.append({"id": r.id, "signal_id": r.signal_id, "bh": bh, "n": n})
    return pd.DataFrame(out).set_index("id")


def largest_p(pvals: List[float], declared: int = 1) -> float:
    """The largest raw p a new spec may have and still reach the line."""
    lo, hi = 0.0, 1.0
    for _ in range(60):
        mid = (lo + hi) / 2
        ok = adjust(
            {**{str(i): p for i, p in enumerate(pvals)}, "new": mid}, "new", declared
        )
        lo, hi = (mid, hi) if ok[0] <= P_MAX else (lo, mid)
    return lo


# --- the unrecorded runs ---------------------------------------------------------------------


def unrecorded() -> Dict[str, dict]:
    look = json.loads(LOOK.read_text())
    hold = json.loads(HOLDOUT.read_text())
    rungs = [
        json.loads(x)
        for x in (LADDER / "sandbox_log.jsonl").read_text().splitlines()
        if '"trial": true' in x
    ]
    years = len(pd.read_csv(LADDER / "results" / "ladder_daily.csv.gz")) / TRADING_DAYS
    utc = "%Y-%m-%d %H:%M:%S"
    return {
        # the lead's ruling of 2026-12-02 (close memo of etf-theme-xs): one look; no t was saved
        "IDEA070_look": {
            "family": "xs_momentum",
            "at": ["2026-12-02 12:00:00"],  # the day is known, the hour is not
            "p": [None],
            "label": ["look:IDEA-070"],
        },
        "G41_look": {
            "family": "ts_momentum",
            "at": [pd.Timestamp(look["time"]).tz_convert(None).strftime(utc)],
            # the look's own statistic: pooled within-ETF t, one-sided
            "p": [sf(look["p7_3_pooled_within"]["t"])],
            "label": ["eda:IDEA-071:P7-3"],
        },
        "G138_holdout": {
            "family": "defensive_vol",  # the card's
            "at": [
                pd.Timestamp(hold["run_at"], tz="Asia/Singapore")
                .tz_convert("UTC")
                .strftime(utc)
            ],
            # not the statistic of a screen: alpha t against SPY and the equal-weight mix
            "p": [sf(hold["verdict"]["alpha_t"])],
            "label": ["holdout:IDEA-095:G138"],
        },
        "G144_rungs": {
            "family": "rates_curve",  # the card's
            "at": [
                pd.Timestamp(r["time"]).tz_convert("UTC").strftime(utc) for r in rungs
            ],
            # not the statistic of a screen: the book's own Sharpe over cash, sqrt(years)
            "p": [sf(r["number"]["sharpe"] * math.sqrt(years)) for r in rungs],
            "label": [f"ladder:IDEA-096:{r['run'].split()[0]}" for r in rungs],
        },
    }


def with_late(rows: pd.DataFrame, case: dict, family: str, p_one: bool) -> pd.DataFrame:
    extra = pd.DataFrame(
        {
            "id": [f"late{i}" for i in range(len(case["p"]))],
            "signal_id": case["label"],
            "family": family,
            "spec_hash": [f"log:{x}" for x in case["label"]],
            "p_value": [None] * len(case["p"]) if p_one else case["p"],
            "verdict": "late",
            "created_at": case["at"],
        }
    )
    return pd.concat([rows, extra], ignore_index=True)


def effect(rows: pd.DataFrame, case: dict, family: str, p_one: bool, floor) -> dict:
    base, late = replay(rows, floor), replay(
        with_late(rows, case, family, p_one), floor
    )
    verdicts = rows.set_index("id")["verdict"]
    moved = {}
    for i in base.index:
        if abs(base.bh[i] - late.bh[i]) > 1e-12:
            moved[int(i)] = {
                "signal_id": base.signal_id[i],
                "verdict": verdicts[i],
                "was": base.bh[i],
                "would_be": late.bh[i],
                "crosses_line": bool((base.bh[i] <= P_MAX) != (late.bh[i] <= P_MAX)),
            }
    old = rows[rows.family == family].drop_duplicates("spec_hash", keep="last")
    now = old["p_value"].tolist()
    then = now + ([1.0] * len(case["p"]) if p_one else case["p"])
    before, after = largest_p(now), largest_p(then)
    passes = {}
    for r in old[old.verdict == "PASS"].itertuples():
        a = dict(zip(old.spec_hash, old.p_value))
        b = {
            **a,
            **{f"late{i}": (None if p_one else p) for i, p in enumerate(case["p"])},
        }
        n = floor.get(r.signal_id, 1)
        passes[r.signal_id] = {
            "recorded": r.bh_adjusted_p,
            "read_again_now": adjust(a, r.spec_hash, n)[0],
            "read_again_with_late_rows": adjust(b, r.spec_hash, n)[0],
        }
    return {
        "family": family,
        "late_rows_enter_at": "p = 1" if p_one else case["p"],
        "specs_in_family": [len(now), len(then)],
        "later_rows_that_move": moved,
        "recorded_pass_read_again": passes,
        "next_spec_largest_p": [before, after],
        "next_spec_smallest_t": [z_of(before), z_of(after)],
    }


# --- the books -------------------------------------------------------------------------------


def proposed() -> dict:
    """The rows this study proposes, every value copied from a committed file. Not written."""
    look = json.loads(LOOK.read_text())
    log = STUDIES / "2026-12-15_eda_best-book" / "sandbox_log.jsonl"
    hold = next(x for x in log.read_bytes().splitlines() if b'"holdout trial"' in x)
    rungs = [
        x
        for x in (LADDER / "sandbox_log.jsonl").read_bytes().splitlines()
        if b'"trial": true' in x
    ]
    ladder = json.loads((LADDER / "results" / "ladder.json").read_text())

    def key(b: bytes) -> str:
        return "log:" + hashlib.sha256(b).hexdigest()

    t = look["p7_3_pooled_within"]
    book = {"family": "etf_rotation", "evidence_tier": "novel", "recorded_late": True}
    out = {
        "signal_ledger": [
            {
                "signal_id": "eda:IDEA-071:P7-3",
                "family": look["family"],
                "spec_hash": key(LOOK.read_bytes()),
                "evidence_tier": "novel",
                "primary_horizon": look["settings"]["H"],
                "research_clock": look["data_end"],
                "ic_mean": t["ic_mean"],
                "ic_tstat": t["t"],
                "p_value": sf(t["t"]),
                "verdict": "EDA_LOOK",
                "idea_ids": "IDEA-071",
                "recorded_late": True,
                "ran_at": look["time"],
                "source_ref": f"PR 197 · c61a401e · {LOOK.relative_to(ROOT)}",
            }
        ],
        "experiment_ledger": [],
    }
    h = json.loads(hold)
    out["experiment_ledger"].append(
        {
            "hypothesis_id": "best_book",
            "strategy_id": "best_book_g138_candidate",
            **book,
            "manifest_hash": key(hold),
            "run_id": "late:G138",
            "verdict": h["number"]["verdict"],
            "sharpe": h["number"]["candidate_sharpe_out"],
            "n_trials_declared": 18,
            "n_trials_effective": 18,
            "idea_ids": "IDEA-095",
            "ran_at": h["time"],
            "source_ref": f"PR 316 · 67ccbab5 · {log.relative_to(ROOT)}",
        }
    )
    for raw in rungs:
        r = json.loads(raw)
        name = r["run"].split()[0]
        out["experiment_ledger"].append(
            {
                "hypothesis_id": "modular_base_book",
                "strategy_id": f"modular_base_book_{name.lower()}",
                **book,
                "manifest_hash": key(raw),
                "run_id": f"late:G144:{name}",
                "verdict": "BASE" if name == ladder["chosen"] else "NOT_PROMOTED",
                "sharpe": r["number"]["sharpe"],
                "dsr": ladder["dsr_chosen"] if name == ladder["chosen"] else None,
                "n_trials_declared": 5,
                "n_trials_effective": 5,
                "idea_ids": "IDEA-096",
                "ran_at": r["time"],
                "source_ref": (
                    "PR 322 · 89e70238 · "
                    f"{(LADDER / 'sandbox_log.jsonl').relative_to(ROOT)}"
                ),
            }
        )
    return out


def books(runs: Optional[Path]) -> dict:
    spec = importlib.util.spec_from_file_location(
        "bb_prior",
        ROOT / "alpha_research/research/strategies/base_book_v1/prior/prior.py",
    )
    prior = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(prior)
    hold = json.loads(HOLDOUT.read_text())
    yrs = hold["symptoms"]["years_out"]
    out: dict = {
        "holdout_bar": {
            "sharpe": hold["verdict"]["sharpe"],
            "saved_bar_18": hold["verdict"]["bars"]["novel|18"]["bar"],
            "novel": {
                n: max(prior.bar(yrs, n, 0.95), 0.30) for n in (1, 18, 29, 34, 39)
            },
        },
        "bar_20_years_novel": {n: prior.bar(20.0, n, 0.95) for n in (13, 29, 34, 39)},
    }
    r1 = pd.read_csv(LADDER / "results" / "ladder_daily.csv.gz", index_col=0)["R1"]
    out["ladder_R1_dsr"] = {
        n: deflated_sharpe_ratio(r1.to_numpy(), n_trials=n) for n in (1, 5, 34, 39)
    }
    out["recorded_books_dsr"] = {}
    for run in ("d8cba4eb", "cc1feaca"):
        f = runs / run / "stats_battery.json" if runs else None
        if f and f.exists():
            out["recorded_books_dsr"][run] = {
                "recorded": json.loads(f.read_text())["dsr"],
                "gate_novel": 0.95,
            }
    return out


# --- a late row on a scratch copy of the table -------------------------------------------------


def scratch(rows: pd.DataFrame) -> dict:
    """What today's readers do with a late row. The database is a temporary file."""
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker

    from alpha_research.audit import checks, sources
    from alpha_research.lead.scoreboard import trials_in_week
    from alpha_research.review.ledger import TrialLedger
    from alpha_research.signals.ledger import SignalLedger
    from core.models import Base, ExperimentLedger
    from core.models import SignalLedger as Row
    from knowledge.shared.eda.gate import gate

    specs, errors = sources.read_specs()
    cards, index_ids = sources.read_cards(), sources.read_index_ids()
    written = datetime(2026, 12, 21, 12, 0, 0)

    def state(session) -> dict:
        found, _ = sources.read_ledger(session=session)
        parts = {
            "audit 1, cards": checks.check_cards(found, specs, cards, errors),
            "audit 3, pre-checks": checks.check_prechecks(found, specs),
            "audit 4a, index": checks.check_index(found, index_ids),
        }
        g = gate("IDEA-071", ledger=SignalLedger(session=session))
        trial = TrialLedger(session=session).plan_trial("base_book", "a new spec", 29)
        return {
            **{k: [v.status, v.problems] for k, v in parts.items()},
            "scoreboard, week of 12-14": trials_in_week(found, date(2026, 12, 14)),
            "scoreboard, week of 12-21": trials_in_week(found, date(2026, 12, 21)),
            "eda check IDEA-071": [
                g["status"],
                [f["detail"] for f in g["findings"] if f["result"] != "ok"],
            ],
            "next base_book review counts": trial["n_trials_effective"],
        }

    def fresh(tmp: str, name: str):
        engine = create_engine(f"sqlite:///{tmp}/{name}.db")
        Base.metadata.create_all(
            engine, tables=[Row.__table__, ExperimentLedger.__table__]
        )
        session = sessionmaker(bind=engine)()
        for r in rows.to_dict("records"):
            r = {
                k: (None if isinstance(v, float) and math.isnan(v) else v)
                for k, v in r.items()
            }
            r["created_at"] = datetime.fromisoformat(r["created_at"])
            session.add(Row(**r))
        session.commit()
        return session

    def today(fields: dict) -> dict:
        return {k: v for k, v in fields.items() if k not in LATE_FIELDS}

    plan, out = proposed(), {}
    with tempfile.TemporaryDirectory() as tmp:
        s = fresh(tmp, "proposed")
        out["before"] = state(s)
        for r in plan["signal_ledger"]:
            SignalLedger(session=s).record(**today(r), created_at=written)
        for r in plan["experiment_ledger"]:
            s.add(ExperimentLedger(**today(r), version=1, created_at=written))
        s.commit()
        out["the rows proposed here"] = state(s)
        try:
            SignalLedger(session=s).record(**plan["signal_ledger"][0])
            out["late fields today"] = "accepted"
        except TypeError as exc:
            out["late fields today"] = f"refused: {exc}"
        s.close()

        s = fresh(tmp, "rungs")
        for r in plan["experiment_ledger"][1:]:
            SignalLedger(session=s).record(
                signal_id=r["strategy_id"],
                family="rates_curve",
                spec_hash=r["manifest_hash"],
                verdict="FAIL",
                idea_ids="IDEA-096",
                created_at=written,
            )
        out["the five rungs in signal_ledger instead"] = state(s)
        s.close()
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--db", type=Path, required=True)
    ap.add_argument("--runs", type=Path)
    a = ap.parse_args()
    rows, floor = read_rows(a.db), floors()
    again = replay(rows, floor)
    gap = (again.bh - rows.set_index("id").bh_adjusted_p).abs()
    n_gap = again.n != rows.set_index("id").n_family_specs
    cases = unrecorded()
    res = {
        "line": P_MAX,
        "rows": len(rows),
        "replay": {
            "largest_gap": float(gap.max()),
            "rows_off": [int(i) for i in gap[gap > 1e-9].index],
            "family_size_off": [int(i) for i in n_gap[n_gap].index],
        },
        "cases": {},
        "proposed_rows_not_written": proposed(),
        "books": books(a.runs),
        "scratch": scratch(rows),
    }
    families = {
        "IDEA070_look": ["xs_momentum"],
        "G41_look": ["ts_momentum"],
        "G138_holdout": ["defensive_vol", "multi_asset_risk_parity"],
        "G144_rungs": ["rates_curve", "multi_asset_risk_parity"],
    }
    for name, case in cases.items():
        res["cases"][name] = [
            effect(rows, case, fam, p_one, floor)
            for fam in families[name]
            for p_one in ((True,) if case["p"] == [None] else (True, False))
        ]
    OUT.write_text(json.dumps(res, indent=1, default=str) + "\n")
    print(json.dumps(res, indent=1, default=str))


if __name__ == "__main__":
    main()
