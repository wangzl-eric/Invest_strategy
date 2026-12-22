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
    for run, r in J["runs"].items():
        d = Path(glob.glob(str(ROOT / "data/signal_runs" / run / "*" / "stages"))[0])
        if r["kind"] == "condition":
            a = pd.read_parquet(d / "05_portfolio/returns_gated.parquet")["value"]
            b = pd.read_parquet(d / "05_portfolio/returns_ungated.parquet")["value"]
            a.index = b.index = pd.to_datetime(a.index)
            bills = pd.read_parquet(d / "01_data/fred.value.parquet")["DTB3"]
            bills = bills.reindex(bills.index.union(a.index)).ffill().reindex(a.index)
            rf = (bills / 25200).fillna(0.0)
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
        if (
            r["kind"] == "condition"
        ):  # the recorded test's own same-volatility line, and the cover's old one
            seen = json.loads((d.parent / "condition_eval.json").read_text())
            seen = seen["vol_matched"]["ungated"]
            for key, name in (("cagr", "cagr"), ("max_drawdown", "maxdd")):
                if abs(100 * seen[key] - r["alt"][name]) > 0.02:
                    bad.append(f"{run}: {name} of the matched line against the test's")
            drawn = 100 * np.log(np.prod(1 + x) / np.prod(1 + k * y))
            if run.endswith("equity_leg") and (
                abs(drawn - J["gate"]["cover_lead_drawn"]) > 1e-6
            ):
                bad.append("086: the lead the cover drew")
        if abs(sum(p["adv"] for p in r["periods"]) - r["adv"]) > 1e-6:
            bad.append(f"{run}: periods do not add up")
        dd = np.cumprod(1 + x)
        dd = 100 * (dd / np.maximum(np.maximum.accumulate(dd), 1.0) - 1).min()
        if abs(dd - r["book"]["maxdd"]) > 1e-6:
            bad.append(f"{run}: max drawdown")
    bad += recount_outside()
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


def recount_outside() -> list[str]:
    """IDEA-047's gate again: ratios of wealth, and calendar months for the months in cash."""
    o, bad = J["outside"], []
    d = Path(glob.glob(str(ROOT / "data/signal_runs" / o["run"] / "*" / "stages"))[0])
    x = pd.read_parquet(d / "05_portfolio/returns_gated.parquet")["value"]
    y = pd.read_parquet(d / "05_portfolio/returns_ungated.parquet")["value"]
    x.index = y.index = pd.to_datetime(x.index)
    bills = pd.read_parquet(d / "01_data/fred.value.parquet")["DTB3"]
    bills = bills.reindex(bills.index.union(x.index)).ffill().reindex(x.index)
    k = x.std() / y.std()
    m = k * y + (1 - k) * (bills / 25200).fillna(0.0)
    ratio = (1 + x) / (1 + m)
    if abs(100 * np.log(ratio.prod()) - o["adv"]) > 1e-6:
        bad.append("047: advantage")
    by_month = 100 * np.log(ratio.groupby(x.index.strftime("%Y-%m")).prod())
    for month, seen in o["out"].items():
        if abs(by_month[month] - seen) > 1e-6:
            bad.append(f"047: {month}")
    if by_month.idxmax() != o["best_month"]:
        bad.append("047: the best month of all")
    g123 = HERE.parents[2] / (
        "alpha_research/research/conditions/cond_vix_term_gate_equity_rp/reads/reads_g123.md"
    )
    text = g123.read_text()
    for words in (
        f"{o['month_ends']} month-end rebalances",
        f"in cash (of {o['month_ends']}) | {o['n_out']} |",
        f"above 1.10 | {o['alarm_days']} |",
    ):
        if words not in text:
            bad.append(f"047: G123 does not say '{words}'")
    memo = HERE.parents[2] / "alpha_research/research/themes/stress-gate/close_memo.md"
    if "The other 33 alarms of 2008 to 2021 lost 0.32% each" not in memo.read_text():
        bad.append("089: the 33 other alarms")
    return bad


if __name__ == "__main__":
    problems = tags() + recount()
    print("\n".join(problems) or "all match")
    raise SystemExit(1 if problems else 0)
