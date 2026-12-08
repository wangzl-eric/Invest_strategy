"""IDEA-080 EDA: standard panels P1, P4, P8 and the descriptive figures (no P&L).

2026-12-08: written by Claude (researcher afml-etf-meta for the event-flows theme, plan G78).

Usage (repo root): python knowledge/studies/2026-12-08_eda_idea080_treasury_vrp/run_panels.py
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
_spec = importlib.util.spec_from_file_location("idea080_checks", HERE / "checks.py")
checks = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(checks)


def _json(x):
    return json.loads(json.dumps(x, default=str))


def main() -> None:
    ctx = checks.build_context()
    out = {
        "P1": checks.panel_p1(ctx),
        "P4": checks.panel_p4(ctx),
        "P8": checks.panel_p8(ctx),
    }
    (HERE / "data").mkdir(exist_ok=True)
    (HERE / "data" / "panels.json").write_text(json.dumps(_json(out), indent=1) + "\n")

    assets = HERE / "eda_assets"
    assets.mkdir(exist_ok=True)
    d = ctx.daily
    fig, axes = plt.subplots(2, 1, figsize=(8, 5), sharex=True)
    ax = axes[0]
    ax.plot(
        d.index, d["iv_pts"], lw=0.7, label="ATM implied vol, front OZB expiry (BAW)"
    )
    ax.plot(
        d.index,
        d["rv_pts"],
        lw=0.7,
        label="realised vol of its ZB contract, trailing 21 sessions",
    )
    ax.set_ylim(0, 30)
    ax.set_title(
        "30-year T-bond: implied against trailing realised vol (vol points), 2010-07 to 2025-09",
        fontsize=9,
    )
    ax.legend(fontsize=7)
    ax = axes[1]
    s = d["s"].rolling(63, min_periods=40).mean()
    ax.plot(
        d.index,
        s,
        lw=0.8,
        color="tab:green",
        label="implied minus realised, 63-session mean",
    )
    ax.axhline(0, color="k", lw=0.5)
    ax.axvline(pd.Timestamp("2021-12-31"), color="k", lw=0.6, ls="--")
    ax.set_ylim(-4, 4)
    ax.legend(fontsize=7)
    fig.tight_layout()
    fig.savefig(assets / "iv_rv_history.png", dpi=120)
    plt.close(fig)

    fig, axes = plt.subplots(1, 3, figsize=(10, 3.2))
    for ax, day in zip(axes, checks.SHOCKS):
        w = checks._window(d, day, 45)
        ax.plot(w.index, w["iv_pts"], label="ATM IV")
        ax.plot(w.index, w["rv_pts"], label="RV 21 (trailing)")
        ax.axvline(pd.Timestamp(day), color="tab:red", lw=0.6, ls="--")
        ax.set_title(f"flight to quality {day}", fontsize=9)
        ax.tick_params(axis="x", labelrotation=30, labelsize=7)
    axes[0].legend(fontsize=7)
    fig.tight_layout()
    fig.savefig(assets / "flight_to_quality_iv_rv.png", dpi=120)
    plt.close(fig)

    st = checks.ok_cycles(ctx, checks.cutoff())
    fig, ax = plt.subplots(figsize=(6, 3.4))
    ax.hist(st["s"].dropna().clip(-8, 8), bins=40)
    ax.axvline(0, color="k", lw=0.6)
    ax.set_xlabel(
        "s at the scoring session: ATM IV − RV 21 (vol points, clipped at ±8)"
    )
    ax.set_title("Entry score s, 182 cycles to 2025-09", fontsize=9)
    fig.tight_layout()
    fig.savefig(assets / "score_distribution.png", dpi=120)
    plt.close(fig)
    print("wrote data/panels.json and eda_assets/*.png")


if __name__ == "__main__":
    main()
