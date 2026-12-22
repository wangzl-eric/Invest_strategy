"""Check the page: every tagged number equals data/results.json, and the main numbers come out the same from a
second, separate calculation on the recorded files (ratio of final wealth instead of a sum of daily logs).

Run from the repo root: python knowledge/studies/2026-12-22_near-miss-review/check_page.py
"""

from __future__ import annotations

import glob
import json
import re
from pathlib import Path

import numpy as np
import pandas as pd

from core.paths import shared_root

HERE = Path(__file__).resolve().parent
ROOT = Path(shared_root())
PAGE = HERE / "2026-12-22_差一点没过的卡_复核.html"
J = json.loads((HERE / "data/results.json").read_text())


def value(path: str):
    x = J
    for k in path.split("/"):
        x = x[int(k)] if isinstance(x, list) else x[k]
    return x


def tags() -> list[str]:
    bad, n = [], 0
    for path, fmt, shown in re.findall(
        r'<span data-src="([^"]+)" data-fmt="([^"]+)">(.*?)</span>', PAGE.read_text()
    ):
        n += 1
        v = value(path)
        want = (
            "—"
            if v is None
            else (str(v) if fmt == "s" else format(v, fmt).replace("-", "−"))
        )
        if shown != want:
            bad.append(f"{path}: page {shown}, results {want}")
    print(f"{n} tagged numbers")
    return bad


def recount() -> list[str]:
    bad = []
    f = pd.read_parquet(
        ROOT
        / "data_lake/clean/fred/macro/global/native/series_id=DTB3/part-000.parquet"
    )
    dtb3 = f.set_index(pd.to_datetime(f["date"]))["value"].astype(float)
    dtb3 = dtb3[~dtb3.index.duplicated()].sort_index()
    for run, r in J["runs"].items():
        d = Path(glob.glob(str(ROOT / "data/signal_runs" / run / "*" / "stages"))[0])
        if r["kind"] == "condition":
            a = pd.read_parquet(d / "05_portfolio/returns_gated.parquet")["value"]
            b = pd.read_parquet(d / "05_portfolio/returns_ungated.parquet")["value"]
            a.index = b.index = pd.to_datetime(a.index)
            rf = (dtb3 / 25200).reindex(a.index, method="ffill").fillna(0.0)
        else:
            a = pd.read_parquet(d / "05_portfolio/portfolio_signal.parquet")["net"]
            b = pd.read_parquet(
                d / "05_portfolio/baseline_portfolio_equal_weight.parquet"
            )["net"]
            rf = (
                pd.read_parquet(d / "04_eval/risk_free_daily.parquet")
                .iloc[:, 0]
                .reindex(a.index)
                .fillna(0.0)
            )
            start = a.index[np.flatnonzero(a.to_numpy())[0]]
            a, b, rf = a[start:] + rf[start:], b[start:] + rf[start:], rf[start:]
        x, y, c = a.to_numpy(), b.to_numpy(), rf.to_numpy()
        k = r["k"]
        flat = np.std(y - c) < 0.01 * np.std(x - c)
        if not flat and abs(np.std(x, ddof=1) / np.std(y, ddof=1) - k) > 1e-9:
            bad.append(f"{run}: k")
        m = k * y + (1 - k) * c
        total = 100 * np.log(np.prod(1 + x) / np.prod(1 + m))
        if abs(total - r["adv"]) > 1e-6:
            bad.append(f"{run}: advantage {total} against {r['adv']}")
        if abs(sum(p["adv"] for p in r["periods"]) - r["adv"]) > 1e-6:
            bad.append(f"{run}: periods do not add up")
        dd = np.cumprod(1 + x)
        dd = 100 * (dd / np.maximum(np.maximum.accumulate(dd), 1.0) - 1).min()
        if abs(dd - r["book"]["maxdd"]) > 1e-6:
            bad.append(f"{run}: max drawdown")
    g = J["gate"]
    total = J["runs"]["cond_trend_gate_6040_equity_leg"]["adv"]
    if abs(g["fixed_total"] + g["timed_total"] - total) > 1e-6:
        bad.append("086: fixed + timed does not give the total")
    if abs(g["down_total"] + g["back_total"] + g["rest_total"] - total) > 1e-6:
        bad.append("086: falls + re-entry + rest does not give the total")
    reads = (
        HERE.parents[2]
        / "alpha_research/research/conditions/cond_trend_gate_6040_equity_leg/reads/reads.md"
    ).read_text()
    for key in ("crisis_base_scaled", "crisis_gated", "crisis_matched", "daily_corr"):
        v = J["quoted"]["reads_086"][key]
        if f"{v:.2f}" not in reads.replace("−", "-"):
            bad.append(f"quoted {key} {v} not found in reads.md")
    return bad


if __name__ == "__main__":
    problems = tags() + recount()
    print("\n".join(problems) or "all match")
    raise SystemExit(1 if problems else 0)
