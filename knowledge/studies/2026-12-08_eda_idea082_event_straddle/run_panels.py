"""IDEA-082 EDA: standard panels P1, P4, P8 and the descriptive figure (entry prices only, no P&L).

2026-12-08: written by Claude (researcher event-flows, plan G80).

Usage (repo root): python knowledge/studies/2026-12-08_eda_idea082_event_straddle/run_panels.py
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("idea082_checks", HERE / "checks.py")
checks = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(checks)


def _keys(o):
    """JSON keys must be strings: groupby tables keyed on (year, type) tuples are joined with '|'."""
    if isinstance(o, dict):
        return {
            ("|".join(map(str, k)) if isinstance(k, tuple) else str(k)): _keys(v)
            for k, v in o.items()
        }
    if isinstance(o, list):
        return [_keys(v) for v in o]
    return o


def main() -> None:
    ctx = checks.build_context()
    out = {
        "P1": checks.panel_p1(ctx),
        "P4": checks.panel_p4(ctx),
        "P8": checks.panel_p8(ctx),
    }
    (HERE / "data").mkdir(exist_ok=True)
    (HERE / "data" / "panels.json").write_text(
        json.dumps(_keys(out), indent=1, default=str) + "\n"
    )

    ev = checks.events(ctx, checks.cutoff())
    od = checks.ordinary(ctx, checks.cutoff())
    assets = HERE / "eda_assets"
    assets.mkdir(exist_ok=True)
    fig, axes = plt.subplots(2, 1, figsize=(8, 5.2), sharex=True)
    axes[0].scatter(
        od["t"], od["iv_pts"], s=3, color="0.7", label="ordinary expiry days"
    )
    for typ, c in (("NFP", "tab:blue"), ("CPI", "tab:orange"), ("FOMC", "tab:red")):
        x = ev[ev["event_type"].str.contains(typ)]
        axes[0].scatter(x["t"], x["iv_pts"], s=8, color=c, label=typ)
    axes[0].set_ylim(0, 60)
    axes[0].set_ylabel("one-day straddle implied vol")
    axes[0].legend(fontsize=7, ncol=4)
    axes[0].set_title(
        "E-mini S&P straddle expiring the next session, priced at the prior settle (2010-07 to 2025-09)",
        fontsize=9,
    )
    axes[1].bar(
        ev["t"],
        ev["iv_premium_pts"],
        width=6,
        color=[
            "tab:blue" if v > 0 else "tab:red" for v in ev["iv_premium_pts"].fillna(0)
        ],
    )
    axes[1].axhline(0, color="k", lw=0.5)
    axes[1].set_ylim(-20, 30)
    axes[1].set_ylabel("event minus local baseline, vol pts")
    fig.tight_layout()
    fig.savefig(assets / "event_iv_premium.png", dpi=120)
    plt.close(fig)
    print("wrote data/panels.json and eda_assets/event_iv_premium.png")


if __name__ == "__main__":
    main()
