"""IDEA-075 EDA: standard panels P1, P4, P8 and two figures (descriptive; no score is paired with
a forward ETF return). 2026-12-07: written by Claude (researcher afml-etf-meta, plan G67).

Usage (from the repo root): python knowledge/studies/2026-12-07_eda_idea075_macro_announcement_days/run_panels.py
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
_spec = importlib.util.spec_from_file_location("idea075_checks", HERE / "checks.py")
checks = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(checks)


def _jsonable(x):
    if isinstance(x, dict):
        return {str(k): _jsonable(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_jsonable(v) for v in x]
    if isinstance(x, (pd.DataFrame, pd.Series)):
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
    out = {
        "P1": checks.panel_p1(ctx),
        "P4": checks.panel_p4(ctx),
        "P8": checks.panel_p8(ctx),
        "hold_counts": checks.hold_counts(),
    }
    (HERE / "data").mkdir(exist_ok=True)
    (HERE / "data" / "panels.json").write_text(
        json.dumps(_jsonable(out), indent=1, default=str) + "\n"
    )

    assets = HERE / "eda_assets"
    assets.mkdir(exist_ok=True)
    tab = checks._sd_ratio_table(ctx)
    fig, ax = plt.subplots(figsize=(7, 3.2))
    w = 0.25
    for j, k in enumerate(checks.KINDS):
        ax.bar(
            [i + (j - 1) * w for i in range(len(checks.CLASSES))],
            [tab[c][k]["ratio"] for c in checks.CLASSES],
            w,
            label=k,
        )
    ax.axhline(1, color="k", lw=0.6)
    ax.set_xticks(range(len(checks.CLASSES)), checks.CLASSES)
    ax.set_ylabel("sd on event sessions / sd on others")
    ax.set_title("Risk on announcement sessions, vol-scaled returns, 2000-2025.09")
    ax.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(assets / "risk_ratio_by_class.png", dpi=120)
    plt.close(fig)

    vix = checks._desc(ctx.fred["VIXCLS"]).dropna()
    dlv = np.log(vix).diff()
    days = checks._desc(ctx.days).reindex(dlv.index)
    fig, ax = plt.subplots(figsize=(7, 3.2))
    offs = range(-3, 4)
    for k in checks.KINDS:
        ev = np.where(days[k].to_numpy() == 1)[0]
        path = []
        for o in offs:
            idx = ev + o
            idx = idx[(idx > 0) & (idx < len(dlv))]
            path.append(100 * float(np.nanmean(dlv.to_numpy()[idx])))
        ax.plot(list(offs), np.cumsum(path), marker="o", label=k)
    ax.axvline(0, color="k", lw=0.6)
    ax.set_xlabel("sessions from the announcement session (0)")
    ax.set_ylabel("cumulative mean log VIX change, %")
    ax.set_title("VIX around scheduled announcements, 2000-2025.09")
    ax.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(assets / "vix_around_announcements.png", dpi=120)
    plt.close(fig)
    print("wrote data/panels.json and eda_assets/*.png")


if __name__ == "__main__":
    main()
