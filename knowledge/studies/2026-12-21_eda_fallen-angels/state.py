"""IDEA-110 EDA — the monthly frame every check reads, built exactly as eda_plan.md §2 fixes it (G225, 2026-12-22).

Written after the owner's sign-off of the six credit ETFs (2026-12-22 about 07:53 SGT, relayed by the lead) and before
any check ran. Reads the lake through the EDA data layer, so nothing after 2025-09-30 is visible.

- Monthly excess return: each calendar month's daily total returns minus what bills earned that day (DTB3,
  ``load_cash``), summed over the month's sessions (plan §2). A fund's first month is its first full calendar month.
  The sign-off allows monthly returns only for ANGL before 2015 and FALN before 2018 (zero-volume days): nothing
  here is daily except the cost and liquidity row, which reads volume, not returns, and only 2024-10 to 2025-09.
- Residual: ANGL (and FALN) excess on HYG, LQD, IEF excess, one OLS per fund on its months to 2021-12, Newey-West
  lag 3; the coefficients are then applied unchanged to 2022-01 to 2025-09.
- Wave clock: +1 in the 24 months after a wave start (W1 2015-12, W2 2020-02), -1 otherwise.
- Regime months: a month is in a regime when the regime is on at its last trading day.

    PYTHONPATH=. python knowledge/studies/2026-12-21_eda_fallen-angels/state.py   # writes results/monthly.csv
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from knowledge.shared.eda.stats import ols_hac

HERE = Path(__file__).resolve().parent
OUT = HERE / "results"
FUNDS = ["ANGL", "FALN", "HYBB"]
CONTROLS = ["HYG", "LQD", "IEF", "EMB", "SPY"]
TICKERS = FUNDS + CONTROLS
REGIMES = ["equity_bear", "rates_rising", "qe_expanding"]
WAVES = {"W1": "2015-12", "W2": "2020-02"}
WAVE_MONTHS = {"W1": ("2015-12", "2016-03"), "W2": ("2020-02", "2020-05")}
POST = 24
FIT_END = "2021-12"
FED = ("2020-04", "2020-12")
INDEX_CHANGE = "2020-02-28"


def wave_clock(months: pd.PeriodIndex) -> pd.Series:
    """+1 in the 24 months after each wave's start month, -1 otherwise (plan §2)."""
    w = pd.Series(-1.0, index=months)
    for start in WAVES.values():
        s = pd.Period(start, "M")
        w[(months > s) & (months <= s + POST)] = 1.0
    return w


def load_daily():
    from knowledge.shared.eda.data import load_cash, load_etf_panel, load_regimes

    panel = load_etf_panel(TICKERS, start="2012-01-01")
    days = panel["close"].index
    cash = load_cash(days)
    reg = load_regimes(REGIMES, start="2012-01-01").reindex(days)
    return panel, cash, reg


def monthly_excess(ret: pd.DataFrame, cash: pd.Series) -> pd.DataFrame:
    """Sum over each month's sessions of (daily total return - bill return); blank before a fund's first full month."""
    ex = ret.sub(cash, axis=0)
    m = ex.index.to_period("M")
    out = ex.groupby(m).sum(min_count=1)
    first = ret.apply(lambda c: c.first_valid_index())
    for t, d in first.items():
        if d is None:
            out[t] = np.nan
            continue
        p = pd.Timestamp(d).to_period("M")
        month_days = ex.index[m == p]
        full = pd.Timestamp(d) <= month_days.min()
        cut = p if full else p + 1
        out.loc[out.index < cut, t] = np.nan
    return out


def fit_residual(mx: pd.DataFrame, fund: str) -> dict:
    """OLS of the fund's monthly excess on HYG, LQD, IEF, fit to 2021-12 (NW lag 3), applied to every month."""
    cols = ["HYG", "LQD", "IEF"]
    d = mx[[fund] + cols].dropna()
    train = d[d.index <= pd.Period(FIT_END, "M")]
    X = np.column_stack([np.ones(len(train)), train[cols].to_numpy()])
    fit = ols_hac(train[fund].to_numpy(), X, lags=3)
    b = fit["beta"]
    pred = b[0] + d[cols].to_numpy() @ b[1:]
    resid = pd.Series(d[fund].to_numpy() - pred, index=d.index)
    names = ["alpha", "beta_HYG", "beta_LQD", "beta_IEF"]
    return {
        "resid": resid,
        "coef": {n: float(v) for n, v in zip(names, b)},
        "t": {n: float(v / s) for n, v, s in zip(names, b, fit["se"])},
        "n_train": int(len(train)),
        "r2_train": float(
            1
            - np.sum((train[fund].to_numpy() - X @ b) ** 2)
            / np.sum((train[fund] - train[fund].mean()) ** 2)
        ),
        "first": str(train.index.min()),
    }


def build():
    panel, cash, reg = load_daily()
    mx = monthly_excess(panel["ret"], cash)
    frame = mx.add_prefix("x_")
    fits = {}
    for f in ["ANGL", "FALN"]:
        r = fit_residual(mx, f)
        fits[f] = {k: v for k, v in r.items() if k != "resid"}
        frame[f"e_{f}"] = r["resid"]
    frame["wave"] = wave_clock(frame.index)
    days = reg.index
    me = pd.Series(days, index=days).groupby(days.to_period("M")).max()
    for r in REGIMES:
        frame[r] = reg[r].reindex(me.to_numpy()).to_numpy()
    frame["cash"] = cash.groupby(cash.index.to_period("M")).sum()
    OUT.mkdir(exist_ok=True)
    frame.index = frame.index.astype(str)
    frame.to_csv(OUT / "monthly.csv")
    (OUT / "fits.json").write_text(json.dumps(fits, indent=2) + "\n")
    return frame, fits


def read():
    f = pd.read_csv(OUT / "monthly.csv", index_col=0)
    f.index = pd.PeriodIndex(f.index, freq="M")
    return f, json.loads((OUT / "fits.json").read_text())


if __name__ == "__main__":
    fr, fits = build()
    print(fr.index.min(), fr.index.max(), len(fr))
    print(json.dumps(fits, indent=1))
