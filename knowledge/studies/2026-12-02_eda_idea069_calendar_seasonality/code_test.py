"""IDEA-069 EDA: the score code on made-up prices (a code check only; nothing here is a research result).

2026-12-22: researcher session rf-team-g160-bond-state (G269).
Usage (repo root): python knowledge/studies/2026-12-02_eda_idea069_calendar_seasonality/code_test.py
"""

from __future__ import annotations

import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd

from knowledge.shared.eda.predictive import forward_returns
from knowledge.shared.eda.stats import mean_nw, row_spearman

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("idea069_season", HERE / "season.py")
season = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(season)


def made_up(seed: int, size: float) -> pd.DataFrame:
    """22 years of daily returns for the 77 names. ``size``: monthly mean that differs by name and month."""
    rng = np.random.default_rng(seed)
    # 252 sessions in every year, as the score assumes: the weekdays of each year, evenly thinned
    days = []
    for year in range(2000, 2022):
        weekdays = pd.bdate_range(f"{year}-01-01", f"{year}-12-31")
        days += list(
            weekdays[np.linspace(0, len(weekdays) - 1, 252).round().astype(int)]
        )
    idx = pd.DatetimeIndex(days)
    names = season.UNIVERSE
    vol = np.where(np.isin(names, season.COUNTRY), 0.015, 0.011)
    ret = rng.standard_normal((len(idx), len(names))) * vol
    month_mean = rng.standard_normal((12, len(names))) * size / 21
    ret = ret + month_mean[idx.month - 1]
    return pd.DataFrame(np.exp(np.cumsum(ret, axis=0)), index=idx, columns=names)


def read(tr: pd.DataFrame) -> dict:
    s = season.scores(tr, start=str(tr.index[252 * 8].date()))
    r = season.spread_ratio(s)
    d = season.country_minus_us(s)
    fwd = forward_returns(tr.pct_change(fill_method=None), 21)
    ic = row_spearman(s["Z"], fwd).dropna()
    return {
        "spread_ratio": round(float(r.ratio.median()), 3),
        "spread_ratio_as_written": round(float(r.as_written.median()), 3),
        "country_minus_us_pp": round(float(d.real.mean() * 100), 2),
        "same_on_placebo_pp": round(float(d.placebo.mean() * 100), 2),
        "rank_ic": round(float(mean_nw(ic, lags=1)["mean"]), 4),
        "noise_units_squared": round(
            float((season.noise_units(tr, s) ** 2).stack().mean()), 3
        ),
    }


if __name__ == "__main__":
    print(
        "funds",
        len(season.UNIVERSE),
        "us",
        len(season.US),
        "countries",
        len(season.COUNTRY),
        "themes",
        len(season.THEMES),
    )
    tr = made_up(1, 0.0)
    a, b = season.score(tr), season.placebo(tr, 0)
    print(
        "offset 0 equals the library score:",
        bool(np.allclose(a, b, equal_nan=True)),
        int(a.notna().sum().sum()),
    )
    print("no calendar at all   ", read(tr))
    print("a calendar of 1% a month", read(made_up(1, 0.01)))
