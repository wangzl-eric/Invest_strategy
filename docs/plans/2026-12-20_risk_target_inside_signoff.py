# 2026-12-21: created by researcher session rf-team-g162-credit-hedge (lead goal G185, after G197).
"""The 1994-2011 futures rows of the G185 page, read again inside the pysystemtrade sign-off.

The sign-off allows weekly and monthly returns to 2010-05 only. The first two scripts read M-129, M-130 and IDEA-105 (M-131)
daily and to 2011-05, which is outside it (found by G197). Here: G197's saved month-end returns, 1995-02 to 2010-05, nothing
else from that vendor. A month-end drawdown is shallower than a daily one, so the 60/40 beside them is read monthly too.
Post hoc, no trial, nothing simulated or resampled; the page's lines and the overlay function are the first script's, unchanged.

  books     M-129 (60/40) and M-130 (stocks, bonds, commodities) at 10% volatility and at a 10% maximum drawdown
  overlay   IDEA-105: M-131 against M-130, whole window and halves
  sources   the same 60/40 from two vendors, daily, same days: how far the data source alone moves a drawdown. Two measures,
            both relative: rho (the volatility that brings each to a 10% drawdown) and the drawdown at the same 10% volatility

Run: PYTHONPATH=. python docs/plans/2026-12-20_risk_target_inside_signoff.py
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
OUT = HERE / "2026-12-20_risk_target_inside_signoff.json"
SAVED = "2026-12-19_eda_commodity-trend-carry/results/signoff_reread_monthly.csv"
END = "2010-05-31"


def first_script():
    spec = importlib.util.spec_from_file_location("risk_lines", HERE / "2026-12-20_risk_target_and_overlay_lines.py")  # fmt: skip
    mod = importlib.util.module_from_spec(spec)
    sys.modules["risk_lines"] = mod
    spec.loader.exec_module(mod)
    return mod


L = first_script()


def both_rulers(r: pd.Series) -> dict:
    v = r * 0.10 / L.vol(r)
    d = r * L.s10(r) / L.vol(r)
    per = float(np.sqrt(L.TD))
    return {"from": str(r.index[0].date())[:7], "to": str(r.index[-1].date())[:7], "n": len(r), "sharpe": round(float(r.mean() / r.std()) * per, 2),
            "at_10pct_vol": {"excess_pct": round(100 * L.TD * float(v.mean()), 2), "maxdd_pct": round(100 * L.maxdd(v), 1)},
            "at_10pct_drawdown": {"excess_pct": round(100 * L.TD * float(d.mean()), 2), "vol_pct": round(100 * L.vol(d), 1)}}  # fmt: skip


def main() -> None:
    books, _ = L.series()
    pair = pd.concat({k: books[k] for k in ("M-103", "M-001")}, axis=1).dropna()
    sources = {}
    for a, b in (("2005-09-01", "2011-05-31"), ("2005-09-01", "2021-12-31")):
        x = {k: L.read(pair[k].loc[a:b]) for k in pair}
        rho = {k: x[k]["rho"] for k in x}
        dd = {
            k: L.maxdd(pair[k].loc[a:b] * 0.10 / L.vol(pair[k].loc[a:b])) for k in pair
        }
        sources[f"{a}..{b}"] = {
            "rho": rho,
            "difference_pct": round(
                100 * (1 - min(rho.values()) / max(rho.values())), 1
            ),
            "maxdd_at_10pct_vol_pct": {k: round(100 * v, 2) for k, v in dd.items()},
            "maxdd_difference_pct": round(
                100 * (1 - min(dd.values()) / max(dd.values())), 1
            ),
        }
    m = pd.read_csv(L.STUDIES / SAVED, index_col=0, parse_dates=True)
    if str(m.index[-1].date()) != END:
        raise SystemExit("the saved months run past the sign-off")
    m = m[["label_6040", "book_LO", "book_TC"]].dropna()
    proxy = L.month(books["M-103"])
    proxy.index = proxy.index.to_timestamp("M").normalize()
    m["M-103"] = proxy.reindex(m.index)
    if m.isna().any().any():
        raise SystemExit("a month is missing")
    L.TD = 12  # every reading below is monthly
    mid = len(m) // 2
    parts = {"whole": m, "first_half": m.iloc[:mid], "second_half": m.iloc[mid:]}
    out = {"kind": "G197's saved month-end returns inside the pysystemtrade sign-off, and formulas; post hoc, no trial",
           "window": f"{m.index[0].date()}..{m.index[-1].date()}", "months": len(m),
           "books_monthly": {k: both_rulers(m[c]) for k, c in (("M-129", "label_6040"), ("M-103", "M-103"), ("M-130", "book_LO"))},
           "overlay_IDEA-105_M-131_on_M-130": {k: L.overlay(x["book_TC"], x["book_LO"]) for k, x in parts.items()},
           "same_60_40_two_vendors_daily": sources}  # fmt: skip
    OUT.write_text(json.dumps(out, indent=1, default=float) + "\n")
    print(json.dumps(out, default=float, indent=1))


if __name__ == "__main__":
    main()
