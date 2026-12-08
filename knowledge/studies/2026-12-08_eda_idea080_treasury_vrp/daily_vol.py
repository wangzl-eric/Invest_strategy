"""IDEA-080 EDA: daily at-the-money implied vol and trailing realised vol of the front OZB expiry.

2026-12-08: written by Claude (researcher afml-etf-meta for the event-flows theme, plan G78). The
descriptive vol paths of eda_plan.md §2 (the failure rows, P4), with no P&L.
- Front expiry: the nearest OZB expiry with at least 7 calendar days left.
- Implied vol: the mean BAW American implied vol of its call and put at the listed strike nearest
  the ZB settle it settles into. The rate is as in straddles.py: parity discount, DTB3 fallback.
- Realised vol: sqrt(252) times the sd of the last 21 daily log settle changes of that ZB contract,
  or missing with fewer than 15.

Usage (repo root): python knowledge/studies/2026-12-08_eda_idea080_treasury_vrp/daily_vol.py
writes data/daily_vol.csv, 2010-07 to the exploratory cutoff.
"""

from __future__ import annotations

import importlib.util
import logging
from pathlib import Path

import numpy as np
import pandas as pd

from alpha_research.quant_data import lake
from alpha_research.quant_data.options.surface import OPTION_COLUMNS, fred_rate

HERE = Path(__file__).resolve().parent
OUT = HERE / "data" / "daily_vol.csv"
_spec = importlib.util.spec_from_file_location(
    "idea080_straddles", HERE / "straddles.py"
)
S = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(S)
MIN_DAYS = 7
log = logging.getLogger("idea080.daily")


def month_rows(lo, hi) -> pd.DataFrame:
    raw = lake.get_option_chain(
        "OZB", lo, hi, columns=OPTION_COLUMNS + ["settle_theoretical"]
    )
    if raw.empty:
        return raw
    raw["reference_date"] = pd.to_datetime(raw["reference_date"])
    raw = raw[~raw["reference_date"].isin(S.MISSING_SESSIONS.union(S.NON_SESSIONS))]
    d, _ = S.prep(raw)
    d["reference_date"] = pd.to_datetime(d["reference_date"])
    return d


def build(start="2010-07-01", end=S.CUTOFF) -> pd.DataFrame:
    zb = S.zb_futures("2010-03-01", end)
    settle = zb.groupby(["raw_symbol", "session_date"])["settle"].last()
    dtb3 = fred_rate("DTB3", start="2010-01-01").set_index("date")["rate"].sort_index()
    rows = []
    for m in pd.period_range(pd.Timestamp(start), pd.Timestamp(end), freq="M"):
        d = month_rows(m.start_time, m.end_time)
        if d.empty:
            continue
        d = d[d["T"] * 365 >= MIN_DAYS]
        for t, dt in d.groupby("reference_date"):
            exp = dt["expiration"].min()
            e = dt[dt["expiration"] == exp]
            und = e["underlying"].mode().iloc[0]
            F = settle.get((und, t), np.nan)
            if F != F:
                rows.append({"date": t, "status": "no_future"})
                continue
            T = float(e["T"].median())
            v = dtb3.loc[:t].dropna()
            st = S.session_state(e, F, T, float(v.iloc[-1]) if len(v) else np.nan)
            rv = S.realised_vol(zb, und, t)
            rows.append(
                {
                    "date": t,
                    "status": "ok",
                    "expiry": exp.tz_convert("America/Chicago").date(),
                    "underlying": und,
                    "F": F,
                    "T_days": T * 365,
                    "iv": st.get("iv_atm", np.nan),
                    "rr25": st.get("rr25", np.nan),
                    "rv21": rv,
                    "rate": st["rate"],
                    "rate_source": st["rate_source"],
                }
            )
        log.info("%s %d sessions", m, len(rows))
    out = pd.DataFrame(rows)
    out["s"] = (out["iv"] - out["rv21"]) * 100
    return out


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    out = build()
    OUT.parent.mkdir(exist_ok=True)
    out.to_csv(OUT, index=False)
    print(out["status"].value_counts().to_string())
