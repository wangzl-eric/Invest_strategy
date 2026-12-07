"""IDEA-077 EDA: standard panels P1, P4, P8 and three figures (descriptive; no score is paired
with a forward return). 2026-12-07: written by Claude (researcher event-flows, plan G73).

Usage (from the repo root): python knowledge/studies/2026-12-07_eda_idea077_turn_of_month/run_panels.py
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("idea077_checks", HERE / "checks.py")
checks = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(checks)


def _to_json(x):
    if isinstance(x, dict):
        return {str(k): _to_json(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_to_json(v) for v in x]
    if isinstance(x, (pd.DataFrame, pd.Series)):
        return _to_json(x.to_dict())
    if hasattr(x, "item"):
        try:
            return x.item()
        except (ValueError, AttributeError):
            pass
    if isinstance(x, float) and x != x:
        return None
    return x if isinstance(x, (int, float, str, bool, type(None))) else str(x)


def _offset_means(ctx, x: pd.Series, offs) -> pd.Series:
    """Mean of x by session offset from each month's last session (descriptive)."""
    sess = x.index
    ts = checks._desc(ctx.ts)
    last = ts[(ts["state"] == 1) & (ts["k"] == 0)].index
    rows = {}
    for e in last:
        k = sess.get_loc(e)
        rows[e] = [x.iloc[k + o] if 0 <= k + o < len(sess) else np.nan for o in offs]
    return pd.DataFrame(rows, index=list(offs)).T.mean()


def main() -> None:
    ctx = checks.build_context()
    p1, p4, p8 = checks.panel_p1(ctx), checks.panel_p4(ctx), checks.panel_p8(ctx)
    ret_aud = p1["audit"]["inputs"]["ret"]
    p1_small = {
        "calendar": p1["calendar"],
        "state_by_day_of_month": p1["state_by_day_of_month"],
        "ret_duplicates": ret_aud["duplicates"],
        "ret_sentinels": ret_aud["sentinels"],
        "fred_coverage": p1["audit"]["inputs"]["fred"]["coverage"],
        "score_acf_level": p1["audit"]["score"]["acf_level"],
    }
    out = {"P1": p1_small, "P4": p4, "P8": p8, "hold_counts": checks.hold_counts()}
    (HERE / "data").mkdir(exist_ok=True)
    (HERE / "data" / "panels.json").write_text(
        json.dumps(_to_json(out), indent=1, default=str) + "\n"
    )

    assets = HERE / "eda_assets"
    assets.mkdir(exist_ok=True)
    offs = range(-10, 8)

    by_year = pd.Series(p4["turn_volume_ratio_by_year"])
    fig, ax = plt.subplots(figsize=(7, 3.2))
    by_year.plot(ax=ax, marker="o", ms=3)
    ax.axhline(1, color="k", lw=0.6)
    ax.set_title("Equity ETFs: volume in the turn window / other sessions (median ETF)")
    fig.tight_layout()
    fig.savefig(assets / "turn_volume_by_year.png", dpi=120)
    plt.close(fig)

    fig, axes = plt.subplots(1, 2, figsize=(9, 3.2))
    v = np.log(checks._desc(ctx.vix)).diff() * 100
    _offset_means(ctx, v, offs).plot(kind="bar", ax=axes[0], color="tab:blue")
    axes[0].set_title("VIX, mean daily log change, %")
    y = checks._desc(ctx.dgs10).diff() * 100
    _offset_means(ctx, y, offs).plot(kind="bar", ax=axes[1], color="tab:green")
    axes[1].set_title("10-year yield, mean daily change, bp")
    for a in axes:
        a.axhline(0, color="k", lw=0.6)
        a.set_xlabel("sessions from the month's last session (0)")
        a.axvspan(
            -0.5 + (-7 - offs[0]), -0.5 + (-3 - offs[0]), color="tab:red", alpha=0.08
        )
        a.axvspan(
            -0.5 + (-3 - offs[0]), 0.5 + (3 - offs[0]), color="tab:green", alpha=0.08
        )
        a.tick_params(axis="x", labelsize=7)
    fig.suptitle(
        "Around the month turn, 2000 to 2025-09 (red: pre-turn window, green: turn window)",
        fontsize=9,
    )
    fig.tight_layout()
    fig.savefig(assets / "vix_yield_around_turn.png", dpi=120)
    plt.close(fig)

    sh = pd.DataFrame(p8["share_of_states_on_other_events"]).T
    fig, ax = plt.subplots(figsize=(8, 3.4))
    sh[["in_plus", "in_minus", "in_zero"]].plot(kind="bar", ax=ax)
    ax.set_title("Share of sessions on another card's event, by turn state")
    ax.legend(["turn window", "pre-turn window", "other"], fontsize=8)
    ax.tick_params(axis="x", labelrotation=35, labelsize=7)
    fig.tight_layout()
    fig.savefig(assets / "p8_overlap.png", dpi=120)
    plt.close(fig)
    print("wrote data/panels.json and eda_assets/*.png")


if __name__ == "__main__":
    main()
