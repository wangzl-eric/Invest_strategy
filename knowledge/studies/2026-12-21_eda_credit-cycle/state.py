"""IDEA-111 EDA — the monthly frame every check reads, built as eda_plan.md §2 fixes it (G226, 2026-12-22).

Written after the lead's go (2026-12-22, the six credit ETFs signed off by the owner the same morning) and before any
check ran. Reads the lake through the EDA data layer, so nothing after 2025-09-30 is visible; BAA10Y from 1993-01 only
(lead decision 2026-12-22, RES-001).

- Spread state p_t: BAA10Y as known at each business month-end (point in time), its percentile among the previous
  120 month-end values (at least 60): the share of them below the current value. First defined at 1998-01.
- Hedged return h_t = x^k_t - beta^k_I x^IEF_t for k in LQD, HYG, where x is the month's daily total returns minus
  bills (DTB3), summed over the month's sessions, and beta^k_I one OLS slope fit on the fund's months to 2021-12.
- Regime months: the regime at the month's last trading day. IDEA-094's alarm: VIX / VIX3M >= 1 on any day of the
  month. IDEA-090's ratio: 63-session volatility over its own running maximum, at the month's last session.

    PYTHONPATH=. python knowledge/studies/2026-12-21_eda_credit-cycle/state.py   # writes results/monthly.csv
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from knowledge.shared.eda.stats import ols_hac

HERE = Path(__file__).resolve().parent
OUT = HERE / "results"
FUNDS = ["LQD", "HYG"]
RUNGS = ["VCSH", "IGSB", "HYBB"]
ETFS = ["LQD", "HYG", "IEF", "SPY"] + RUNGS
REGIMES = ["equity_bear", "qe_expanding", "vol_spike", "rates_rising"]
FIT_END = "2021-12"
WIDE, TIGHT = 0.8, 0.2
EPISODES = {
    "Lehman": ("2008-09", "2009-03"),
    "2011": ("2011-08", "2011-10"),
    "2015-16": ("2015-12", "2016-02"),
    "2020 run": ("2020-02", "2020-04"),
    "2022": ("2022-01", "2022-12"),
}


def percentile_state(level: pd.Series, window=120, min_n=60) -> pd.Series:
    """Share of the previous ``window`` month-end values below the current one (needs ``min_n``)."""
    v = level.to_numpy()
    out = np.full(len(v), np.nan)
    for i in range(len(v)):
        past = v[max(0, i - window) : i]
        past = past[np.isfinite(past)]
        if len(past) >= min_n and np.isfinite(v[i]):
            out[i] = float((past < v[i]).mean())
    return pd.Series(out, index=level.index)


def spread_monthly() -> pd.DataFrame:
    from knowledge.shared.eda.data import load_fred

    ends = pd.bdate_range("1993-01-01", "2025-09-30", freq="BME")
    f = load_fred(["BAA10Y"], on=ends, start="1993-01-01")
    s = f["BAA10Y"]
    s.index = s.index.to_period("M")
    return pd.DataFrame({"baa10y": s, "p": percentile_state(s)})


def monthly_excess(ret: pd.DataFrame, cash: pd.Series) -> pd.DataFrame:
    ex = ret.sub(cash, axis=0)
    m = ex.index.to_period("M")
    out = ex.groupby(m).sum(min_count=1)
    for t in ret.columns:
        d = ret[t].first_valid_index()
        if d is None:
            continue
        p = pd.Timestamp(d).to_period("M")
        full = pd.Timestamp(d) <= ex.index[m == p].min()
        out.loc[out.index < (p if full else p + 1), t] = np.nan
    return out


def build():
    from knowledge.shared.eda.data import (
        load_cash,
        load_etf_panel,
        load_fred,
        load_regimes,
    )

    sp = spread_monthly()
    panel = load_etf_panel(ETFS, start="2002-07-01")
    days = panel["close"].index
    cash = load_cash(days)
    mx = monthly_excess(panel["ret"], cash)
    fits = {}
    frame = sp.join(mx.add_prefix("x_"), how="left")
    for k in FUNDS:
        d = mx[[k, "IEF"]].dropna()
        tr = d[d.index <= pd.Period(FIT_END, "M")]
        fit = ols_hac(
            tr[k].to_numpy(),
            np.column_stack([np.ones(len(tr)), tr["IEF"].to_numpy()]),
            lags=3,
        )
        b = float(fit["beta"][1])
        fits[k] = {
            "beta_IEF": b,
            "t": float(b / fit["se"][1]),
            "n_train": len(tr),
            "first": str(tr.index.min()),
        }
        frame[f"h_{k}"] = mx[k] - b * mx["IEF"]
    reg = load_regimes(REGIMES, start="2002-07-01").reindex(days)
    me = pd.Series(days, index=days).groupby(days.to_period("M")).max()
    for r in REGIMES:
        frame[r] = pd.Series(reg[r].reindex(me.to_numpy()).to_numpy(), index=me.index)
    vix = load_fred(["VIXCLS", "VXVCLS"], on=days, start="2002-07-01")
    alarm = (
        (vix["VIXCLS"] / vix["VXVCLS"] >= 1.0)
        .astype(float)
        .where(vix["VXVCLS"].notna())
    )
    frame["vix_alarm"] = alarm.groupby(days.to_period("M")).max()
    for k in FUNDS:
        vol = panel["ret"][k].rolling(63, min_periods=63).std()
        ratio = vol / vol.cummax()
        frame[f"vol63_{k}"] = pd.Series(
            vol.reindex(me.to_numpy()).to_numpy(), index=me.index
        ) * np.sqrt(252)
        frame[f"stress_ratio_{k}"] = pd.Series(
            ratio.reindex(me.to_numpy()).to_numpy(), index=me.index
        )
    frame["last_session"] = pd.Series(
        me.dt.strftime("%Y-%m-%d").to_numpy(), index=me.index
    )
    OUT.mkdir(exist_ok=True)
    out = frame.copy()
    out.index = out.index.astype(str)
    out.to_csv(OUT / "monthly.csv")
    (OUT / "fits.json").write_text(json.dumps(fits, indent=2) + "\n")
    return frame, fits


def read():
    f = pd.read_csv(OUT / "monthly.csv", index_col=0)
    f.index = pd.PeriodIndex(f.index, freq="M")
    return f, json.loads((OUT / "fits.json").read_text())


if __name__ == "__main__":
    fr, fits = build()
    print(
        fr.index.min(), fr.index.max(), len(fr), "p first:", fr["p"].first_valid_index()
    )
    print(json.dumps(fits, indent=1))
