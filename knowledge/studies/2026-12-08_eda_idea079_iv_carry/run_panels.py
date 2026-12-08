"""IDEA-079 EDA: standard panels P1, P4, P8 and the descriptive figures (no P&L).

2026-12-08: written by Claude (researcher event-flows, plan G76).

Usage (repo root): python knowledge/studies/2026-12-08_eda_idea079_iv_carry/run_panels.py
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
_spec = importlib.util.spec_from_file_location("idea079_checks", HERE / "checks.py")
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
    f = ctx.feat.loc["2010-06-01":]
    fig, ax = plt.subplots(figsize=(8, 3.2))
    ax.plot(f.index, f["atm_iv_30"] * 100, lw=0.7, label="ATM implied vol, 30 days")
    ax.plot(
        f.index, f["rv_21"] * 100, lw=0.7, label="realised vol, trailing 21 sessions"
    )
    ax.set_ylim(0, 80)
    ax.set_title(
        "E-mini S&P: implied against trailing realised vol (vol points), 2010-06 to 2025-09",
        fontsize=9,
    )
    ax.legend(fontsize=7)
    fig.tight_layout()
    fig.savefig(assets / "iv_rv_history.png", dpi=120)
    plt.close(fig)

    fig, axes = plt.subplots(1, 2, figsize=(9, 3.2))
    for ax, (name, day) in zip(
        axes, (("2018-02-05", "2018-02-05"), ("2020-03", "2020-03-09"))
    ):
        d = pd.Timestamp(day)
        w = f.loc[d - pd.Timedelta(days=45) : d + pd.Timedelta(days=45)]
        ax.plot(w.index, w["atm_iv_30"] * 100, label="ATM IV 30d")
        ax.plot(w.index, w["rv_21"] * 100, label="RV 21d (trailing)")
        ax.axvline(d, color="tab:red", lw=0.6, ls="--")
        ax.set_title(f"crash leg {name}", fontsize=9)
        ax.tick_params(axis="x", labelrotation=30, labelsize=7)
    axes[0].legend(fontsize=7)
    fig.tight_layout()
    fig.savefig(assets / "crash_legs_iv_rv.png", dpi=120)
    plt.close(fig)
    print("wrote data/panels.json and eda_assets/*.png")


if __name__ == "__main__":
    main()
