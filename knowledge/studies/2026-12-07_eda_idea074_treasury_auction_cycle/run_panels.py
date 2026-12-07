"""IDEA-074 EDA: standard panels P1, P4, P8 and three figures (descriptive; no score is paired
with a forward return). 2026-12-07: written by Claude (researcher event-flows, plan G62).

Usage (from the repo root): python knowledge/studies/2026-12-07_eda_idea074_treasury_auction_cycle/run_panels.py
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("idea074_checks", HERE / "checks.py")
checks = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(checks)


def _jsonable(x):
    if isinstance(x, dict):
        return {str(k): _jsonable(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_jsonable(v) for v in x]
    if isinstance(x, pd.DataFrame):
        return _jsonable(x.to_dict())
    if isinstance(x, pd.Series):
        return _jsonable(x.to_dict())
    if hasattr(x, "item"):
        try:
            return x.item()
        except (ValueError, AttributeError):
            pass
    if isinstance(x, float) and x != x:
        return None
    return x if isinstance(x, (int, float, str, bool, type(None))) else str(x)


def main() -> None:
    ctx = checks.build_context()
    p1, p4, p8 = checks.panel_p1(ctx), checks.panel_p4(ctx), checks.panel_p8(ctx)
    p1_small = {
        "calendar": p1["calendar"],
        "score_by_weekday": p1["score_by_weekday"],
        "score_by_day_of_month": p1["score_by_day_of_month"],
        "ret_coverage": p1["audit"]["inputs"]["ret"]["coverage"],
        "ret_duplicates": p1["audit"]["inputs"]["ret"]["duplicates"],
        "ret_sentinels": p1["audit"]["inputs"]["ret"]["sentinels"],
        "cmt_coverage": p1["audit"]["inputs"]["cmt"]["coverage"],
        "score_acf_level": p1["audit"]["score"]["acf_level"],
    }
    out = {"P1": p1_small, "P4": p4, "P8": p8, "hold_counts": checks.hold_counts()}
    (HERE / "data").mkdir(exist_ok=True)
    (HERE / "data" / "panels.json").write_text(
        json.dumps(_jsonable(out), indent=1, default=str) + "\n"
    )

    assets = HERE / "eda_assets"
    assets.mkdir(exist_ok=True)
    d = checks._dealer_share(ctx)
    fig, ax = plt.subplots(figsize=(7, 3.2))
    for etf, g in d.groupby("etf"):
        g.groupby("year")["share"].median().plot(ax=ax, label=etf)
    ax.set_title("Primary-dealer share of competitive awards, median by year")
    ax.set_ylabel("share")
    ax.legend(ncol=5, fontsize=8)
    fig.tight_layout()
    fig.savefig(assets / "dealer_share.png", dpi=120)
    plt.close(fig)

    a = ctx.auctions
    fig, ax = plt.subplots(figsize=(7, 3.2))
    (
        a.assign(eq10=a["offering_amt"] * a["tenor_years"] / 10 / 1e9)
        .groupby([a["date"].dt.year, "etf"])["eq10"]
        .sum()
        .unstack(1)
        .plot(kind="bar", stacked=True, ax=ax, width=0.85)
    )
    ax.set_title(
        "Coupon auction supply, 10-year-equivalent $bn per year, by ETF bucket"
    )
    ax.set_xlabel("")
    fig.tight_layout()
    fig.savefig(assets / "supply_by_year.png", dpi=120)
    plt.close(fig)

    res = {r["check"]: r for r in json.loads((HERE / "eda_results.json").read_text())}
    cheap = res["auction_clears_cheap"]["numbers"]
    tenors = ["2Y", "5Y", "10Y", "30Y"]
    fig, ax = plt.subplots(figsize=(6, 3.2))
    w = 0.38
    xs = range(len(tenors))
    ax.bar(
        [x - w / 2 for x in xs],
        [cheap[t]["to_2014"]["mean_bp"] for t in tenors],
        w,
        label="2002-2014",
    )
    ax.bar(
        [x + w / 2 for x in xs],
        [cheap[t]["2015_on"]["mean_bp"] for t in tenors],
        w,
        label="2015-2025.09",
    )
    ax.set_xticks(list(xs), tenors)
    ax.axhline(0, color="k", lw=0.6)
    ax.set_ylabel("bp")
    ax.set_title("Auction high yield minus previous-day CMT yield (mean)")
    ax.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(assets / "auction_concession.png", dpi=120)
    plt.close(fig)
    print("wrote data/panels.json and eda_assets/*.png")


if __name__ == "__main__":
    main()
