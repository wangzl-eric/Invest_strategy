# 2026-12-13: created by researcher etf-pairs-rv (lead goal G123). Diagnostic re-read of the recorded overlay study after
# the stale-Friday finding: same books, same prices, only the T-bill rate on Mondays differs. Not a trial; results.json
# and results.md stay as recorded.
"""Do the recorded numbers move when Friday's T-bill rate reaches Monday?

    PYTHONPATH=. python alpha_research/research/strategies/track_a_trend_overlay_2026-10-24/reread_g123.py

Writes reread_g123.json beside results.json. ``scripts/track_a_overlay_study.py`` stays as run.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[3] / "scripts"))

import track_a_overlay_study as study  # noqa: E402

KEYS = ("sharpe", "cagr", "vol", "max_drawdown", "turnover_annual")


def main() -> None:
    tr, adj_open, stale = study.load()
    raw = study.load_fred(
        ["DTB3"],
        pd.Timestamp("2004-01-01"),
        study.CLOCK,
        study.QuantDataSettings.from_env(),
    )["value"]["DTB3"]
    rate = raw.reindex(tr.index.union(raw.index)).ffill().reindex(tr.index)
    fixed = (rate / 100.0 / 252.0).fillna(0.0)
    core, overlay, _, _ = study.books(tr)

    recorded = json.loads((HERE / "results.json").read_text())
    worst = pd.DatetimeIndex(list(recorded["worst_months"]))  # the recorded C1 months
    c1 = recorded["criteria"]["C1_worst_decile_6040_months"]
    out = {"what": "diagnostic re-read; not a trial, the recorded verdict stays"}
    for name, weights in {"core": core, "overlay": overlay}.items():
        res = {
            k: study.run(weights, tr, adj_open, rf)
            for k, rf in {"old": stale, "new": fixed}.items()
        }
        old, new = study.stats(res["old"], stale), study.stats(res["new"], fixed)
        assert all(np.isclose(old[k], recorded[name][k], atol=1e-9) for k in KEYS), name
        out[name] = {k: {"recorded": old[k], "corrected": new[k]} for k in KEYS}
        months = {
            k: float(study.monthly(r.daily_returns).loc[worst].mean())
            for k, r in res.items()
        }
        assert np.isclose(months["old"], c1[name], atol=1e-9), name
        out[name]["C1_worst_months_mean"] = {
            "recorded": months["old"],
            "corrected": months["new"],
        }
        days = res["old"].daily_returns.index
    gap = (fixed - stale).loc[days[0] : days[-1]]
    out["cash_rate"] = {
        "sessions": int(len(gap)),
        "differ": int((gap.abs() > 1e-15).sum()),
        "mean_change_bp_a_year": round(float(gap.mean() * 252 * 1e4), 4),
        "largest_one_day_change_bp": round(float(gap.abs().max() * 1e4), 4),
    }
    (HERE / "reread_g123.json").write_text(json.dumps(out, indent=1) + "\n")
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
