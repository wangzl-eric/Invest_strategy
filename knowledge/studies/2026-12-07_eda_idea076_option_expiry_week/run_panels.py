"""IDEA-076 EDA: standard panels P1, P4, P8 and three figures (descriptive; no score is paired
with a forward return). 2026-12-07: written by Claude (researcher event-flows, plan G72).

Usage (from the repo root): python knowledge/studies/2026-12-07_eda_idea076_option_expiry_week/run_panels.py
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
_spec = importlib.util.spec_from_file_location("idea076_checks", HERE / "checks.py")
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


def main(out_dir: Path = HERE) -> None:
    """2026-12-22 (G242): ``out_dir`` lets the corrected calendar's panels go beside the December ones."""
    ctx = checks.build_context()
    p1, p4, p8 = checks.panel_p1(ctx), checks.panel_p4(ctx), checks.panel_p8(ctx)
    ret_aud = p1["audit"]["inputs"]["ret"]
    p1_small = {
        "calendar": p1["calendar"],
        "state_by_day_of_month": p1["state_by_day_of_month"],
        "ret_duplicates": ret_aud["duplicates"],
        "ret_sentinels": ret_aud["sentinels"],
        "vix_coverage": p1["audit"]["inputs"]["vix"]["coverage"],
        "score_acf_level": p1["audit"]["score"]["acf_level"],
    }
    out = {"P1": p1_small, "P4": p4, "P8": p8, "hold_counts": checks.hold_counts()}
    (out_dir / "data").mkdir(parents=True, exist_ok=True)
    (out_dir / "data" / "panels.json").write_text(
        json.dumps(_jsonable(out), indent=1, default=str) + "\n"
    )

    assets = out_dir / "eda_assets"
    assets.mkdir(parents=True, exist_ok=True)

    by_year = pd.DataFrame(p4["expiry_day_volume_ratio_by_year"]).T
    fig, ax = plt.subplots(figsize=(7, 3.2))
    by_year.plot(ax=ax, marker="o", ms=3)
    ax.axhline(1, color="k", lw=0.6)
    ax.set_title("Equity ETFs: volume on expiration days / other Fridays (median ETF)")
    ax.legend(["all expirations", "quarterly"], fontsize=8)
    fig.tight_layout()
    fig.savefig(assets / "expiry_day_volume.png", dpi=120)
    plt.close(fig)

    # mean daily log VIX change by session offset from the expiration day (descriptive)
    v = np.log(ctx.vix).diff()
    sess = v.index
    offs = range(-7, 8)
    rows = {}
    for e in checks._desc(ctx.exp.set_index("E")).index:
        k = sess.get_loc(e)
        rows[e] = [v.iloc[k + o] if 0 <= k + o < len(sess) else np.nan for o in offs]
    m = pd.DataFrame(rows, index=list(offs)).T
    fig, ax = plt.subplots(figsize=(7, 3.2))
    (m.mean() * 100).plot(kind="bar", ax=ax, color="tab:blue")
    ax.axhline(0, color="k", lw=0.6)
    ax.set_xlabel("sessions from the expiration day (0)")
    ax.set_ylabel("mean daily change, % (log)")
    ax.set_title("VIX around the monthly expiration, 2000 to 2025-09")
    fig.tight_layout()
    fig.savefig(assets / "vix_around_expiry.png", dpi=120)
    plt.close(fig)

    sh = pd.DataFrame(p8["share_of_states_on_other_events"]).T
    fig, ax = plt.subplots(figsize=(7, 3.2))
    sh[["in_plus", "in_minus", "in_zero"]].plot(kind="bar", ax=ax)
    ax.set_title("Share of sessions on another card's event, by expiration state")
    ax.legend(["expiration week", "week after", "other"], fontsize=8)
    ax.tick_params(axis="x", labelrotation=20, labelsize=8)
    fig.tight_layout()
    fig.savefig(assets / "p8_overlap.png", dpi=120)
    plt.close(fig)
    print("wrote data/panels.json and eda_assets/*.png")


if __name__ == "__main__":
    main()
