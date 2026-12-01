"""Compare a candidate daily-settle source with the signed CME chain (RF-TEAM G9, 2026-12-02).

A candidate file (CSV or Parquet) has one row per contract and session:
``session_date, root, contract, settle``, with ``contract`` as in the chain code
(``CLZ2026``) and ``settle`` in the lake's price units (``contracts.yaml``).

The chain is read point in time from the lake. Per session, the ``front`` and ``next``
legs are the ones ``curve_features`` picks; the report gives, per root and leg, how
many sessions the candidate has, how many agree within half a tick, the largest
difference in ticks, the missing sessions and the sessions where the leg changed
contract. It prints numbers only (no pass or fail), fetches nothing and writes nothing
to the lake.

    python scripts/compare_futures_live_source.py --targets-only
    python scripts/compare_futures_live_source.py candidate.csv --out report.json
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Mapping

import pandas as pd

from alpha_research.quant_data.futures.continuous import label_contracts, load_chain
from alpha_research.quant_data.futures.curve_features import curve_features
from alpha_research.quant_data.futures.spec import get_spec

ROOTS = ("CL", "NG", "GC", "SI", "HG", "ZC", "ZS", "ZW")
LEGS = ("front", "next")
KEYS = ["session_date", "root", "contract"]
# The last three months of the signed chain (the history is frozen at 2026-10-23, DX30).
DEFAULT_START = "2026-07-23"
DEFAULT_END = "2026-10-23"
# Calendar days read before the window, so its first session has a previous leg.
LEAD_IN_DAYS = 20


def target_rows(
    root: str,
    curve: pd.DataFrame,
    prices: pd.DataFrame,
    start: str,
    end: str,
) -> pd.DataFrame:
    """The chain's settle per session and leg, from ``curve_features`` output."""
    spec = get_spec(root)
    per_session = (
        curve.dropna(subset=["reference_date"])
        .sort_index()
        .drop_duplicates("reference_date", keep="last")
        .sort_values("reference_date")
    )
    settles = (
        label_contracts(prices.dropna(subset=["settle"]))
        .sort_values("date")
        .drop_duplicates(["contract", "reference_date"], keep="last")
    )[["reference_date", "contract", "settle"]]
    legs = []
    for leg in LEGS:
        held = per_session[["reference_date", leg]].rename(columns={leg: "contract"})
        # A change against the last contract the leg had, also across sessions
        # without one (depth-4 roots), marked before the window is cut.
        previous = held["contract"].ffill().shift()
        held["roll"] = (
            held["contract"].notna() & previous.notna() & held["contract"].ne(previous)
        )
        held = held.dropna(subset=["contract"])
        held = held[held["reference_date"].between(start, end)]
        rows = held.merge(settles, on=["reference_date", "contract"], how="left")
        rows["leg"] = leg
        rows["serial"] = [not spec.is_active(c[len(root)]) for c in rows["contract"]]
        legs.append(rows)
    out = pd.concat(legs, ignore_index=True).rename(
        columns={"reference_date": "session_date"}
    )
    out["root"] = root
    return out[[*KEYS, "leg", "settle", "serial", "roll"]]


def compare(
    target: pd.DataFrame, candidate: pd.DataFrame, ticks: Mapping[str, float]
) -> dict:
    """Per root and leg: coverage, agreement within half a tick, largest difference."""
    cand = candidate[[*KEYS, "settle"]].copy()
    cand["session_date"] = pd.to_datetime(cand["session_date"]).astype("datetime64[ns]")
    cand["settle"] = pd.to_numeric(cand["settle"])
    cand = cand.dropna(subset=["settle"])
    if cand.duplicated(KEYS).any():
        raise ValueError("candidate has two rows for one session, root and contract")
    tgt = target.copy()
    tgt["session_date"] = tgt["session_date"].astype("datetime64[ns]")
    merged = tgt.merge(cand, on=KEYS, how="left", suffixes=("", "_candidate"))
    tick = merged["root"].map(ticks)
    merged["diff_ticks"] = (merged["settle_candidate"] - merged["settle"]) / tick

    result: dict = {"legs": [], "extra_candidate_sessions": {}}
    for (root, leg), g in merged.groupby(["root", "leg"], sort=False):
        have = g.dropna(subset=["diff_ticks"])
        agree = have["diff_ticks"].abs() < 0.5
        rolls = g[g["roll"]]
        rolls_have = rolls.dropna(subset=["diff_ticks"])
        missing = g.loc[g["settle_candidate"].isna(), "session_date"]
        ratio = (have["settle_candidate"] / have["settle"]).median()
        result["legs"].append(
            {
                "root": root,
                "leg": leg,
                "sessions": int(len(g)),
                "present": int(len(have)),
                "agree": int(agree.sum()),
                "match_rate": round(float(agree.mean()), 4) if len(have) else None,
                "max_abs_diff_ticks": (
                    round(float(have["diff_ticks"].abs().max()), 2)
                    if len(have)
                    else None
                ),
                "missing_sessions": [d.strftime("%Y-%m-%d") for d in missing],
                "chain_settle_missing": int(g["settle"].isna().sum()),
                "roll_sessions": int(len(rolls)),
                "roll_sessions_agree": int(
                    (rolls_have["diff_ticks"].abs() < 0.5).sum()
                ),
                "serial_sessions": int(g["serial"].sum()),
                # Far from 1.0 means the candidate is in other price units.
                "median_ratio": round(float(ratio), 4) if len(have) else None,
            }
        )
    for root, g in tgt.groupby("root", sort=False):
        dates = cand.loc[cand["root"] == root, "session_date"]
        dates = dates[
            dates.between(g["session_date"].min(), g["session_date"].max())
        ].drop_duplicates()
        extra = sorted(set(dates) - set(g["session_date"]))
        if extra:
            result["extra_candidate_sessions"][root] = [
                d.strftime("%Y-%m-%d") for d in extra
            ]
    return result


def describe_targets(target: pd.DataFrame) -> list[dict]:
    """What a live source has to cover: contracts and leg changes per root and leg."""
    out = []
    for (root, leg), g in target.groupby(["root", "leg"], sort=False):
        out.append(
            {
                "root": root,
                "leg": leg,
                "sessions": int(len(g)),
                "contracts": list(dict.fromkeys(g["contract"])),
                "roll_sessions": [
                    d.strftime("%Y-%m-%d") for d in g.loc[g["roll"], "session_date"]
                ],
                "serial_sessions": int(g["serial"].sum()),
            }
        )
    return out


def load_targets(roots: list[str], start: str, end: str) -> pd.DataFrame:
    first = pd.Timestamp(start) - pd.Timedelta(days=LEAD_IN_DAYS)
    frames = []
    for root in roots:
        # No end date: the last session's rows become available after it.
        prices, liquidity = load_chain(root, first)
        curve = curve_features(prices, liquidity, get_spec(root))
        frames.append(target_rows(root, curve, prices, start, end))
    return pd.concat(frames, ignore_index=True)


def read_candidate(path: Path) -> pd.DataFrame:
    frame = pd.read_parquet(path) if path.suffix == ".parquet" else pd.read_csv(path)
    missing = [c for c in (*KEYS, "settle") if c not in frame.columns]
    if missing:
        raise ValueError(f"candidate file lacks columns: {', '.join(missing)}")
    return frame


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("candidate", nargs="?", type=Path)
    parser.add_argument("--targets-only", action="store_true")
    parser.add_argument("--roots", nargs="+", default=list(ROOTS))
    parser.add_argument("--start", default=DEFAULT_START)
    parser.add_argument("--end", default=DEFAULT_END)
    parser.add_argument("--out", type=Path, help="write the report as JSON")
    args = parser.parse_args(argv)
    if bool(args.candidate) == args.targets_only:
        parser.error("give a candidate file or --targets-only")

    try:
        candidate = None if args.targets_only else read_candidate(args.candidate)
        target = load_targets(args.roots, args.start, args.end)
        if candidate is None:
            report: dict = {"targets": describe_targets(target)}
        else:
            ticks = {root: get_spec(root).tick_size for root in args.roots}
            report = compare(target, candidate, ticks)
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    report = {"start": args.start, "end": args.end, **report}

    rows = report.get("targets") or report["legs"]
    table = pd.DataFrame(rows).drop(columns=["missing_sessions"], errors="ignore")
    with pd.option_context("display.width", 200, "display.max_colwidth", 80):
        print(table.to_string(index=False))
    if report.get("extra_candidate_sessions"):
        print("candidate sessions the chain does not have:")
        print(json.dumps(report["extra_candidate_sessions"], indent=2))
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(report, indent=2) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
