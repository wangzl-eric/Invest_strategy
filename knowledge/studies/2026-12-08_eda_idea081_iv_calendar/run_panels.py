"""IDEA-081 EDA: standard panels P1, P4, P8 and the descriptive figure (entry prices only, no P&L).

2026-12-08: written by Claude (researcher event-flows, plan G79).

Usage (repo root): python knowledge/studies/2026-12-08_eda_idea081_iv_calendar/run_panels.py
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("idea081_checks", HERE / "checks.py")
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

    st = checks.ok_months(ctx, checks.cutoff())
    assets = HERE / "eda_assets"
    assets.mkdir(exist_ok=True)
    fig, axes = plt.subplots(2, 1, figsize=(8, 5), sharex=True)
    axes[0].plot(
        st["E"], st["iv_front_pts"], lw=0.8, label="front month ATM implied vol"
    )
    axes[0].plot(st["E"], st["iv_back_pts"], lw=0.8, label="next month ATM implied vol")
    axes[0].plot(
        st["E"], st["rv21_S"], lw=0.6, ls=":", label="trailing 21-session realised vol"
    )
    axes[0].set_ylabel("vol points")
    axes[0].legend(fontsize=7)
    axes[0].set_title(
        "E-mini S&P EW calendar at each entry, 2010-07 to 2025-09", fontsize=9
    )
    axes[1].bar(
        st["E"],
        st["slope_back_front"],
        width=20,
        color=["tab:red" if v < 0 else "tab:blue" for v in st["slope_back_front"]],
    )
    axes[1].axhline(0, color="k", lw=0.5)
    axes[1].set_ylabel("back minus front, vol pts")
    for mo in checks.CRASH.values():
        r = st[st["month"] == mo]
        for ax in axes:
            ax.axvline(r["E"].iloc[0], color="tab:red", lw=0.5, ls="--")
    fig.tight_layout()
    fig.savefig(assets / "entry_curve_history.png", dpi=120)
    plt.close(fig)
    print("wrote data/panels.json and eda_assets/entry_curve_history.png")


if __name__ == "__main__":
    main()
