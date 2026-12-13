# 2026-12-13: created by researcher event-flows (lead goal G119, theme rate-shock).
"""Rate shocks and the base book: every number of the episode review.

Re-reads two recorded runs and the signed-off lake. No backtest is run and no signal is tested.

    PYTHONPATH=. python knowledge/studies/2026-12-13_rate_shock_episodes/episodes.py --root <checkout with data/>

Writes ``data/results.json`` and the CSV files the report reads. The loss by holding comes from the event-study
module of goal G116 (``alpha_research.backtests.reporting.event_study``, PR #281), so this script runs once that
module is on the branch.

Two books:

* ``gated``: ``rp_trend_book_v1``, pool run ``d8cba4eb``: five sleeves at equal risk, each ETF cut by its own trend gate.
* ``core``: the same five sleeves without the gate, the ungated arm of the recorded condition test
  ``cond_thresh_disp_gate_track_a_rp`` (gross at most 1.0 where the gated book may reach 1.5).
"""

from __future__ import annotations

import argparse
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Sequence, Tuple

import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy import stats as sps

from alpha_research.backtests.costs.ibkr import ibkr_cost
from alpha_research.backtests.reporting.event_study import Book, Window, load_run
from alpha_research.backtests.reporting.event_study.book import (
    RESIDUAL,
    holding_returns,
    level,
    profit_by_holding,
    worst_stretches,
)
from alpha_research.backtests.reporting.ml_deliverable.schema import GZIP
from alpha_research.quant_data import research

HERE = Path(__file__).resolve().parent
DATA = HERE / "data"
REPO = HERE.parents[2]
CUTOFF = "2025-09-30"
RUN = "d8cba4eb"
CORE = "cond_thresh_disp_gate_track_a_rp"
SLEEVES = {
    "equity": ["SPY", "IWM", "EFA", "EEM", "EWJ"],
    "rates": ["SHY", "IEF", "TLT"],
    "inflation": ["TIP"],
    "credit": ["LQD", "HYG", "EMB"],
    "commodity": ["GLD", "SLV", "USO", "CPER", "DBA", "GSG"],
}
CASH = ("SGOV", "BIL")
YIELDS = ["DGS2", "DGS5", "DGS10", "DGS30", "DFII10", "T10YIE"]
SERIES = YIELDS + ["DTWEXBGS", "VIXCLS", "VXVCLS", "DTB3"]
BOND_VOL = (
    REPO / "knowledge/studies/2026-12-08_eda_idea080_treasury_vrp/data/daily_vol.csv"
)
SHOCK = 0.40  # percentage points of the 10-year real yield
TD = 252
SEED = 20261213


@dataclass(frozen=True)
class Episode:
    key: str
    title: str
    chart: Tuple[str, str]  # first and last day drawn
    loss: Tuple[str, str]  # the stretch measured


EPISODES = (
    Episode(
        "2013",
        "May and June 2013",
        ("2013-04-19", "2013-07-12"),
        ("2013-05-02", "2013-06-25"),
    ),
    Episode(
        "2018",
        "January and February 2018",
        ("2017-12-29", "2018-03-02"),
        ("2018-01-26", "2018-02-08"),
    ),
    Episode(
        "2021",
        "February and March 2021",
        ("2021-01-25", "2021-04-16"),
        ("2021-02-10", "2021-03-31"),
    ),
    Episode(
        "2022",
        "January to October 2022",
        ("2021-12-20", "2022-11-30"),
        ("2022-01-03", "2022-10-24"),
    ),
    Episode(
        "2023",
        "August to October 2023",
        ("2023-07-17", "2023-11-17"),
        ("2023-07-31", "2023-10-19"),
    ),
    Episode(
        "2014_16",
        "2014 to 2016",
        ("2013-12-31", "2016-12-30"),
        ("2013-12-31", "2016-12-30"),
    ),
)
#: the ETFs whose prices the episode charts draw
DRAWN = [
    "TIP",
    "IEF",
    "TLT",
    "LQD",
    "HYG",
    "EMB",
    "SPY",
    "EFA",
    "EEM",
    "GLD",
    "GSG",
    "USO",
]
#: the dash for cash of the sister theme, as a yardstick only
MARCH_2020 = ("2020-03-06", "2020-03-18")


# ---------------------------------------------------------------------------
# Inputs
# ---------------------------------------------------------------------------


def load_core(root: Path) -> Tuple[Book, pd.DataFrame]:
    """The ungated core from the stages of its recorded condition test, and its saved weights from 2004."""
    folder = next((root / "data/signal_runs" / CORE).iterdir()) / "stages"

    def read(name: str) -> pd.DataFrame:
        return pd.read_parquet(folder / name)

    net = read("05_portfolio/returns_ungated.parquet").iloc[:, 0]
    target = read("03_scores/weights_ungated.parquet")
    total = read("01_data/etf_bars.tr_index.parquet")[target.columns]
    raw_open = read("01_data/etf_bars.open.parquet")[target.columns]
    raw_close = read("01_data/etf_bars.close.parquet")[target.columns]
    target = target[target.notna().any(axis=1)].fillna(0.0)
    # a decision at the close of t is in force from the open of t+1, as the review engine holds it
    held = target.reindex(total.index).ffill().shift(1)
    bills = read("01_data/fred.value.parquet")["DTB3"]
    recorded = json.loads((folder.parent / "condition_eval.json").read_text())
    book = Book(
        name="plain core",
        net=net,
        weights=held.reindex(net.index),
        prices=total,
        opens=raw_open * total / raw_close,
        cash_rate=bills.reindex(bills.index.union(total.index))
        .ffill()
        .reindex(total.index)
        / 100
        / TD,
        sleeves=SLEEVES,
        cash=CASH,
        run=CORE,
        made=recorded["screened_at"][:10],
        costs="IBKR Tiered commission + 5 bps slippage",
        trading="monthly rebalance, decided at the close, filled at the next open",
    )
    return book, held.dropna(how="all")


def load_macro() -> pd.DataFrame:
    """Yields, the dollar, VIX and VIX3M on the day each value describes."""
    frame = research.load(
        "fred", SERIES, "2003-01-01", CUTOFF, research_clock="2025-12-31"
    )
    return frame.pivot(index="reference_date", columns="id", values="value")[
        SERIES
    ].loc[:CUTOFF]


def load_bond_vol() -> pd.Series:
    """Implied volatility of the front 30-year Treasury bond option (IDEA-080's saved series), in %."""
    frame = pd.read_csv(BOND_VOL, parse_dates=["date"])
    return frame[frame.status == "ok"].set_index("date")["iv"] * 100


# ---------------------------------------------------------------------------
# Shocks
# ---------------------------------------------------------------------------


def shocks(
    series: pd.Series, size: float
) -> List[Tuple[pd.Timestamp, pd.Timestamp, float, float]]:
    """Rises of at least ``size`` from a low, before any fall of ``size``, up to the high. Cut with hindsight."""
    out, rising = [], None
    low = high = series.iloc[0]
    low_day = high_day = series.index[0]
    for day, value in series.items():
        if rising is None:
            if value < low:
                low, low_day = value, day
            if value > high:
                high, high_day = value, day
            if value - low >= size:
                rising, high, high_day = True, value, day
            elif high - value >= size:
                rising, low, low_day = False, value, day
        elif rising:
            if value > high:
                high, high_day = value, day
            elif high - value >= size:
                out.append((low_day, high_day, low, high))
                rising, low, low_day = False, value, day
        elif value < low:
            low, low_day = value, day
        elif value - low >= size:
            rising, high, high_day = True, value, day
    if rising:
        out.append((low_day, high_day, low, high))
    return out


def between(net: pd.Series, start, end) -> float:
    """Compound return in % from the close of ``start`` to the close of ``end``."""
    part = net[(net.index > pd.Timestamp(start)) & (net.index <= pd.Timestamp(end))]
    return float(((1 + part).prod() - 1) * 100)


def moves(macro: pd.DataFrame, start, end) -> Dict[str, float]:
    """Changes over a window: yields in basis points, the dollar in %."""
    last = macro.ffill()
    a, z = last.loc[:start].iloc[-1], last.loc[:end].iloc[-1]
    out = {c: round(float(z[c] - a[c]) * 100) for c in YIELDS}
    out["dollar_pct"] = round(float(z["DTWEXBGS"] / a["DTWEXBGS"] - 1) * 100, 1)
    return out


def rolling_beta(
    prices: pd.DataFrame, change_bp: pd.Series, window: int = 252, least: int = 126
) -> pd.DataFrame:
    """Each ETF's % return per +1 bp of the real yield, trailing one year, known the evening before."""
    ret = prices.pct_change(fill_method=None) * 100
    out = {}
    for name in prices.columns:
        pair = pd.concat([ret[name], change_bp], axis=1, keys=["y", "x"]).dropna()
        cov = pair.y.rolling(window, min_periods=least).cov(pair.x)
        var = pair.x.rolling(window, min_periods=least).var()
        out[name] = (cov / var).reindex(prices.index).ffill(limit=5)
    return pd.DataFrame(out).shift(1)


def duration(
    weights: pd.DataFrame, prices: pd.DataFrame, real: pd.Series
) -> pd.DataFrame:
    """Real-yield duration by sleeve, in years: % of the book lost when the 10-year real yield rises 100 bp."""
    beta = rolling_beta(
        prices[weights.columns], real.reindex(prices.index).diff() * 100
    )
    years = -(weights * beta.reindex(weights.index)) * 100
    parts = {
        name: years[[t for t in names if t in years]].sum(axis=1)
        for name, names in SLEEVES.items()
    }
    out = pd.DataFrame(parts)
    out["book"] = years.sum(axis=1, min_count=1)
    return out.dropna(subset=["book"])


def shock_table(
    macro: pd.DataFrame,
    gated: Book,
    core: Book,
    years: pd.DataFrame,
    marks: Dict[str, pd.Series],
) -> pd.DataFrame:
    """Every shock with what the two books, the benchmarks and four ETFs did inside it."""
    real = macro["DFII10"].dropna()
    sessions = gated.net.index
    parts = holding_returns(gated)
    prices = gated.prices.ffill()
    rows = []
    for low_day, high_day, low, high in shocks(real, SHOCK):
        row = {
            "low": low_day,
            "high": high_day,
            "sessions": int(((sessions > low_day) & (sessions <= high_day)).sum()),
            "real_bp": round((high - low) * 100),
            "nominal_bp": moves(macro, low_day, high_day)["DGS10"],
            "breakeven_bp": moves(macro, low_day, high_day)["T10YIE"],
        }
        if low_day >= sessions[0] and high_day <= sessions[-1]:
            inside = (
                parts[(parts.index > low_day) & (parts.index <= high_day)].sum() * 100
            )
            row["gated"] = between(gated.net, low_day, high_day)
            row["gated_worst_holding"] = inside.idxmin()
            for ticker in ("SPY", "IEF", "TIP", "GLD"):
                leg = prices[ticker]
                row[ticker] = float(
                    (leg.loc[:high_day].iloc[-1] / leg.loc[:low_day].iloc[-1] - 1) * 100
                )
        if low_day >= core.net.index[0] and high_day <= core.net.index[-1]:
            row["core"] = between(core.net, low_day, high_day)
            row["core_duration"] = float(years["book"].asof(low_day))
            row.update(
                {name: between(net, low_day, high_day) for name, net in marks.items()}
            )
        rows.append(row)
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# What could be seen at the time
# ---------------------------------------------------------------------------


def visible(series: pd.Series, sessions: pd.DatetimeIndex) -> pd.Series:
    """At the close of a session the newest usable value is the one dated the day before, at most a week old."""
    known = series.dropna()
    known.index = known.index + pd.Timedelta(days=1)
    return known.reindex(known.index.union(sessions)).ffill(limit=7).reindex(sessions)


def signals(
    macro: pd.DataFrame, prices: pd.DataFrame, bond_vol: pd.Series, sessions
) -> pd.DataFrame:
    """On (1) / off (0) states on each session, blank where an input is missing. None was tuned."""
    ret = prices[["SPY", "IEF"]].pct_change(fill_method=None)
    corr = ret.SPY.rolling(60, min_periods=50).corr(ret.IEF).reindex(sessions)
    real, be = visible(macro.DFII10, sessions), visible(macro.T10YIE, sessions)
    vol = visible(bond_vol, sessions)
    vix, vix3 = visible(macro.VIXCLS, sessions), visible(macro.VXVCLS, sessions)
    year = vol.rolling(TD, min_periods=126)
    states = {
        "SPY and IEF move together (60-session correlation above 0)": (corr > 0).where(
            corr.notna()
        ),
        "real yield higher than 63 sessions ago": (real > real.shift(63)).where(
            real.shift(63).notna()
        ),
        "real yield up 25 bp in 21 sessions": (real - real.shift(21) >= 0.25).where(
            real.shift(21).notna()
        ),
        "breakeven inflation higher than 63 sessions ago": (be > be.shift(63)).where(
            be.shift(63).notna()
        ),
        "Treasury implied volatility in the top fifth of its year": (
            year.rank(pct=True) > 0.8
        ).where(year.count() >= 126),
        "VIX above VIX3M": (vix > vix3).where(vix3.notna()),
    }
    return pd.DataFrame(states).astype(float)


def seen_in_time(
    states: pd.DataFrame, table: pd.DataFrame, macro: pd.DataFrame
) -> Tuple[pd.DataFrame, pd.DataFrame]:
    """For each shock and signal: sessions from the low to the first 'on', and the share of the rise gone by then."""
    sessions, real = states.index, macro["DFII10"].ffill()
    rows = []
    for shock in table.dropna(subset=["gated"]).itertuples():
        i, j = sessions.searchsorted(shock.low), sessions.searchsorted(shock.high)
        for name in states:
            part = states[name].iloc[i : j + 1]
            if part.isna().all():
                continue
            on = np.flatnonzero(part.values == 1.0)
            row = {
                "low": shock.low,
                "high": shock.high,
                "signal": name,
                "after": np.nan,
                "gone": np.nan,
            }
            if len(on):
                seen = sessions[i + on[0]]
                row["after"] = int(on[0])
                row["gone"] = float(
                    (real.asof(seen) - real.asof(shock.low)) * 100 / shock.real_bp
                )
            rows.append(row)
    each = pd.DataFrame(rows)
    out = []
    for name, part in each.groupby("signal", sort=False):
        later = part[part.after > 0]
        out.append(
            {
                "signal": name,
                "shocks": len(part),
                "on_at_low": int((part.after == 0).sum()),
                "on_later": len(later),
                "median_sessions_late": float(later.after.median())
                if len(later)
                else None,
                "median_share_gone": float(later.gone.median()) if len(later) else None,
                "never": int(part.after.isna().sum()),
                "share_of_days_on": float(states[name].mean()),
            }
        )
    return pd.DataFrame(out), each


def seen_in_episode(
    states: pd.DataFrame, macro: pd.DataFrame, ep: Episode
) -> Dict[str, dict]:
    """Per signal: on or off at the episode's first close, its first day on, and the share of the rise gone by then."""
    part, real = states.loc[ep.loss[0] : ep.loss[1]], macro["DFII10"].ffill()
    rise = real.asof(part.index[-1]) - real.asof(part.index[0])
    out = {}
    for name in states:
        if part[name].isna().all():
            out[name] = {
                "at_start": None,
                "first_on": None,
                "gone": None,
                "days_on": None,
            }
            continue
        on = part.index[part[name] == 1.0]
        gone = (
            float((real.asof(on[0]) - real.asof(part.index[0])) / rise)
            if len(on)
            else None
        )
        out[name] = {
            "at_start": bool(part[name].iloc[0] == 1.0),
            "first_on": str(on[0].date()) if len(on) else None,
            "gone": None if gone is None else round(gone, 2),
            "days_on": round(float(part[name].mean()), 2),
        }
    return out


# ---------------------------------------------------------------------------
# What drives the books
# ---------------------------------------------------------------------------


def explained(
    net: pd.Series, macro: pd.DataFrame, prices: pd.DataFrame, sessions
) -> Dict[str, float]:
    """Share of the daily variance explained by the real yield, breakevens and SPY, and the slope in years."""
    raw = macro.reindex(sessions)
    frame = pd.DataFrame(
        {
            "y": net.reindex(sessions) * 100,
            "real": raw.DFII10.diff() * 100,
            "breakeven": raw.T10YIE.diff() * 100,
            "spy": prices.SPY.reindex(sessions).pct_change(fill_method=None) * 100,
        }
    ).dropna()
    out = {"days": len(frame)}
    for names in (["real"], ["breakeven"], ["spy"], ["real", "spy"]):
        fit = sm.OLS(frame.y, sm.add_constant(frame[names])).fit()
        out["+".join(names)] = float(fit.rsquared)
        if names == ["real"]:
            out["years"] = float(-fit.params["real"] * 100)
    return out


def bets(book: Book) -> Dict[str, object]:
    """How separate the five sleeves are: their share of the money, of the variance, and their correlations."""
    ret = book.prices.pct_change(fill_method=None).reindex(book.net.index)
    sleeve = pd.DataFrame(
        {s: (book.weights[n] * ret[n]).sum(axis=1) for s, n in SLEEVES.items()}
    )
    corr, total = sleeve.corr(), sleeve.sum(axis=1)
    share = sleeve.cov().sum(axis=1) / total.var()
    bonds = ["rates", "inflation", "credit"]
    pairs = [
        corr.loc[a, b]
        for a, b in (
            ("rates", "inflation"),
            ("rates", "credit"),
            ("inflation", "credit"),
        )
    ]
    money = (
        book.weights[[t for s in bonds for t in SLEEVES[s]]].sum(axis=1).mean() * 100
    )
    return {
        "variance_share": {s: float(v) for s, v in share.items()},
        "bond_money": float(money),
        "bond_variance_share": float(share[bonds].sum()),
        "bond_correlations": [float(v) for v in pairs],
        "equity_rates_correlation": float(corr.loc["equity", "rates"]),
        # equal bets with no correlation would give 5; five copies of one bet would give 1
        "independent_bets": float(len(sleeve.columns) ** 2 / corr.to_numpy().sum()),
    }


def worst_and_yields(
    net: pd.Series, macro: pd.DataFrame, count: int, draws: int = 20_000
) -> Dict[str, object]:
    """The deepest drawdowns with the yield changes inside them, and how often random windows do the same."""
    table = worst_stretches(net, count)
    last = macro.reindex(macro.index.union(net.index)).ffill().reindex(net.index)
    rows, lengths = [], []
    for row in table.itertuples(index=False):
        peak, trough = pd.Timestamp(row.peak), pd.Timestamp(row.trough)
        change = (last.loc[trough] - last.loc[peak]) * 100
        lengths.append(net.index.get_loc(trough) - net.index.get_loc(peak))
        rows.append(
            {
                "peak": str(row.peak),
                "trough": str(row.trough),
                "regained": str(row.regained),
                "depth": float(row[3]),
                "real_bp": round(float(change.DFII10)),
                "nominal_bp": round(float(change.DGS10)),
                "breakeven_bp": round(float(change.T10YIE)),
            }
        )
    rng = np.random.default_rng(SEED)
    real = last.DFII10.to_numpy()
    ups = np.zeros(draws, int)
    for n in lengths:
        start = rng.integers(0, len(real) - n, draws)
        ups += real[start + n] > real[start]
    seen = sum(r["real_bp"] > 0 for r in rows)
    return {
        "stretches": rows,
        "real_up": seen,
        "nominal_up": sum(r["nominal_bp"] > 0 for r in rows),
        "breakeven_up": sum(r["breakeven_bp"] > 0 for r in rows),
        "random_mean_up": float(ups.mean()),
        "random_share_at_least": float((ups >= seen).mean()),
        "draws": draws,
    }


def worst_days(
    book: Book, macro: pd.DataFrame, share: float = 0.05
) -> Dict[str, object]:
    net, six = book.net, ["SPY", "TLT", "IEF", "TIP", "LQD", "GLD"]
    bad = net <= net.quantile(share)
    ret = book.prices[six].reindex(net.index).pct_change(fill_method=None) * 100
    change = macro.reindex(net.index).diff() * 100
    return {
        "days": int(bad.sum()),
        "threshold": float(net.quantile(share) * 100),
        "mean_return": {t: round(float(ret[bad][t].mean()), 2) for t in six},
        "share_down": float((ret[bad] < 0).mean().mean()),
        "share_down_other_days": float((ret[~bad] < 0).mean().mean()),
        "real_bp": float(change.DFII10[bad].mean()),
        "breakeven_bp": float(change.T10YIE[bad].mean()),
    }


# ---------------------------------------------------------------------------
# Returns on the owner's two scales
# ---------------------------------------------------------------------------


def benchmark(
    prices: pd.DataFrame,
    sessions: pd.DatetimeIndex,
    mix: Dict[str, float],
    monthly: bool,
) -> pd.Series:
    """SPY or the 60/40 with the books' cost model: reset at each month's first session, or bought once."""
    ret = prices[list(mix)].pct_change(fill_method=None).reindex(sessions).fillna(0.0)
    target = pd.Series(mix)
    cost = ibkr_cost("ibkr_tiered", nav=100_000.0, slippage_bps=5.0)
    held, value, trades = (
        pd.Series(0.0, index=target.index),
        [],
        pd.DataFrame(0.0, sessions, list(mix)),
    )
    month = None
    for day in sessions:
        if month is None or (monthly and day.to_period("M") != month):
            trades.loc[day] = (target - held).abs()
            held = target.copy()
        month = day.to_period("M")
        grown = held * (1 + ret.loc[day])
        value.append(grown.sum() - 1)
        held = grown / grown.sum()
    raw = prices[list(mix)].reindex(sessions)
    return pd.Series(value, sessions) - cost(trades, raw).reindex(sessions).fillna(0.0)


def deepest(returns: pd.Series) -> float:
    value = (1 + returns).cumprod()
    return float((value / np.maximum(value.cummax(), 1.0) - 1).min())


def scale_to_drawdown(returns: pd.Series, cash: pd.Series, target: float) -> float:
    low, high = 0.01, 20.0
    for _ in range(80):
        mid = (low + high) / 2
        low, high = (
            (low, mid)
            if abs(deepest(cash + mid * (returns - cash))) > target
            else (mid, high)
        )
    return low


def describe(returns: pd.Series, cash: pd.Series, k: float = 1.0) -> Dict[str, float]:
    scaled = cash + k * (returns - cash)
    excess = scaled - cash
    month = (1 + scaled).groupby(scaled.index.to_period("M")).prod() - 1
    worst = deepest(scaled)
    in_2022 = scaled[scaled.index.year == 2022]
    return {
        "k": k,
        "vol": float(scaled.std() * np.sqrt(TD) * 100),
        "excess": float(excess.mean() * TD * 100),
        "sharpe": float(excess.mean() / excess.std() * np.sqrt(TD)),
        "max_drawdown": worst * 100,
        "calmar_excess": float(excess.mean() * TD / abs(worst)),
        "skew_monthly": float(month.skew()),
        "return_2022": float(((1 + in_2022).prod() - 1) * 100)
        if len(in_2022)
        else None,
    }


def performance(
    streams: Dict[str, pd.Series], cash: pd.Series
) -> Tuple[dict, Dict[str, pd.DataFrame]]:
    out: dict = {
        "as_run": {},
        "vol_10": {},
        "maxdd_10": {},
        "before_2021_11_09": {},
        "by_year": {},
    }
    curves: Dict[str, Dict[str, pd.Series]] = {"vol_10": {}, "maxdd_10": {}}
    for name, returns in streams.items():
        out["as_run"][name] = describe(returns, cash)
        k = {
            "vol_10": 0.10 / float((returns - cash).std() * np.sqrt(TD)),
            "maxdd_10": scale_to_drawdown(returns, cash, 0.10),
        }
        for scale, multiple in k.items():
            out[scale][name] = describe(returns, cash, multiple)
            curves[scale][name] = (1 + cash + multiple * (returns - cash)).cumprod()
        early = returns.loc[:"2021-11-08"]
        out["before_2021_11_09"][name] = describe(early, cash.loc[early.index])
        out["by_year"][name] = {
            int(y): float(((1 + part).prod() - 1) * 100)
            for y, part in returns.groupby(returns.index.year)
        }
    return out, {scale: pd.DataFrame(lines) for scale, lines in curves.items()}


# ---------------------------------------------------------------------------
# Episodes
# ---------------------------------------------------------------------------


def episode_numbers(
    ep: Episode,
    gated: Book,
    core: Book,
    marks: Dict[str, pd.Series],
    macro: pd.DataFrame,
) -> Tuple[dict, pd.DataFrame]:
    start, end = ep.loss
    sleeve_of = {t: s for s, names in SLEEVES.items() for t in names} | {
        t: "cash" for t in CASH
    }
    out = {
        "window": [start, end],
        "calendar_days": len(pd.date_range(start, end)),
        "trading_days": len(gated.net.loc[start:end]),
        "moves": moves(macro, start, end),
        "books": {},
    }
    tables = []
    for name, book in (("gated", gated), ("core", core)):
        window = Window.of(book, start, end)
        profit = profit_by_holding(book, window).iloc[-1]
        weight = book.weights.reindex(window.sessions) * 100
        price = book.prices.reindex(window.sessions)
        traded = [t for t in weight if weight[t].abs().max() > 0]
        held = profit[traded].groupby(sleeve_of).sum()
        ends = {}
        for label, row in (("first", weight.iloc[0]), ("last", weight.iloc[-1])):
            parts = {s: float(row[n].sum()) for s, n in SLEEVES.items()}
            parts["cash"] = 100 - sum(parts.values())
            ends[f"weight_{label}"] = {s: round(v, 1) for s, v in parts.items()}
        total = float(level(book.net, window).iloc[-1] - 100)
        out["books"][name] = {
            "return": total,
            "by_sleeve": held.round(2).to_dict(),
            "interest_minus_costs": float(profit[RESIDUAL]),
            **ends,
            "largest_losers": {
                t: round(float(v), 2) for t, v in profit[traded].nsmallest(4).items()
            },
        }
        part = pd.DataFrame(
            {
                f"{name} weight, first day %": weight[traded].iloc[0],
                f"{name} weight, last day %": weight[traded].iloc[-1],
                "price change %": (price[traded].iloc[-1] / price[traded].iloc[0] - 1)
                * 100,
                f"{name} profit, % of the book": profit[[*traded, RESIDUAL]],
            }
        ).rename_axis("holding")
        part.loc["the book", f"{name} profit, % of the book"] = total
        tables.append(part)
    both = tables[0].join(tables[1].drop(columns="price change %"), how="outer")
    price = tables[0]["price change %"].combine_first(tables[1]["price change %"])
    both["price change %"] = price
    both["sleeve"] = [sleeve_of.get(t, "") for t in both.index]
    order = [*(t for n in SLEEVES.values() for t in n), *CASH, RESIDUAL, "the book"]
    both = both.reindex([t for t in order if t in both.index]).reset_index()
    out["sixty_forty"] = between(marks["60/40"], start, end)
    out["spy"] = between(marks["SPY"], start, end)
    both.insert(0, "episode", ep.key)
    return out, both


def hard_days(
    ep: Episode, core: Book, gated: Book, macro: pd.DataFrame, count: int = 4
) -> List[dict]:
    """The plain book's worst days in the stretch, with the recorded book, the real yield and SPY beside them."""
    start, end = ep.loss
    net = core.net.loc[start:end].iloc[1:] * 100
    real = macro["DFII10"].diff() * 100
    spy = core.prices.SPY.pct_change(fill_method=None) * 100
    return [
        {
            "day": str(day.date()),
            "core": round(float(value), 2),
            "gated": round(float(gated.net[day] * 100), 2),
            "real_bp": round(float(real.get(day, np.nan)))
            if np.isfinite(real.get(day, np.nan))
            else None,
            "spy": round(float(spy[day]), 2),
        }
        for day, value in net.nsmallest(count).items()
    ]


def rebalances(book: Book, ep: Episode) -> Dict[str, Dict[str, float]]:
    """Weight by class on the first day drawn and after each later trade, in % of the book."""
    weight = book.weights.loc[ep.chart[0] : ep.chart[1]]
    moved = weight.diff().abs().sum(axis=1)
    parts = pd.DataFrame({s: weight[n].sum(axis=1) * 100 for s, n in SLEEVES.items()})
    parts["cash"] = 100 - parts.sum(axis=1)
    days = [weight.index[0], *moved[moved > 1e-6].index]
    return {str(d.date()): parts.loc[d].round(1).to_dict() for d in days}


def episode_daily(
    ep: Episode,
    gated: Book,
    core: Book,
    marks: Dict[str, pd.Series],
    macro: pd.DataFrame,
    bond_vol: pd.Series,
) -> pd.DataFrame:
    """Everything the episode's charts draw, one row per trading day. A value missing that day stays blank."""
    window = Window.of(gated, *ep.chart)
    days, base = window.sessions, window.base
    out = {
        "level.core": level(core.net, window),
        "level.gated": level(gated.net, window),
        "level.mix": level(marks["60/40"], window),
        "level.spy": level(marks["SPY"], window),
    }
    price = gated.prices.reindex(days)
    for ticker in DRAWN:
        out[f"price.{ticker}"] = price[ticker] / price[ticker].loc[base] * 100
    for name in YIELDS:
        out[f"yield.{name}"] = (
            macro[name].reindex(days) - macro[name].loc[:base].ffill().iloc[-1]
        ) * 100
    dollar = macro["DTWEXBGS"]
    out["dollar"] = dollar.reindex(days) / dollar.loc[:base].ffill().iloc[-1] * 100
    out["vix"], out["vix3m"] = macro["VIXCLS"].reindex(days), macro["VXVCLS"].reindex(
        days
    )
    out["bond_vol"] = bond_vol.reindex(days)
    ret = gated.prices[["SPY", "IEF"]].pct_change(fill_method=None)
    out["corr"] = ret.SPY.rolling(60, min_periods=50).corr(ret.IEF).reindex(days)
    for key, book in (("core", core), ("gated", gated)):
        weight = book.weights.reindex(days) * 100
        profit = profit_by_holding(book, window)
        for sleeve, names in SLEEVES.items():
            out[f"weight_{key}.{sleeve}"] = weight[names].sum(axis=1)
            out[f"profit_{key}.{sleeve}"] = profit[names].sum(axis=1)
        out[f"weight_{key}.cash"] = 100 - sum(out[f"weight_{key}.{s}"] for s in SLEEVES)
        # bills and interest less costs: what the five sleeves leave over
        out[f"profit_{key}.cash"] = profit[[*CASH, RESIDUAL]].sum(axis=1)
        out[f"profit_{key}.book"] = out[f"level.{key}"] - 100
    frame = pd.DataFrame(out).round(3)
    frame.index.name = "date"
    return frame


def flat_years(
    gated: Book, core: Book, macro: pd.DataFrame, cash: pd.Series, table: pd.DataFrame
) -> dict:
    """2014 to 2016: what paid, what the books held, and how much the trend gate's timing cost."""
    first, last = "2014-01-02", "2016-12-30"
    prices = gated.prices.ffill()
    gain = {
        t: float(
            (prices[t].loc[:last].iloc[-1] / prices[t].loc[:"2013-12-31"].iloc[-1] - 1)
            * 100
        )
        for t in prices
    }
    weight = gated.weights.loc[first:last]
    ret = prices.pct_change(fill_method=None).reindex(weight.index)
    profit = holding_returns(gated).loc[first:last].sum() * 100
    still = (weight.mean() * ret).sum() * 100
    sleeve = {t: s for s, names in SLEEVES.items() for t in names} | {
        t: "cash" for t in CASH
    }
    timing = (profit - still).groupby(sleeve).sum()
    sessions = gated.net.loc[first:last].index
    rising = pd.Series(False, sessions)
    for row in table.itertuples():
        rising |= pd.Series((sessions > row.low) & (sessions <= row.high), sessions)
    out = {
        "gain_by_etf": gain,
        "moves": moves(macro, "2013-12-31", last),
        "static_part": float(still.sum()),
        "timing_part": float(timing.sum()),
        "timing_by_sleeve": {s: float(v) for s, v in timing.items()},
        "cash_return": float(((1 + cash.reindex(sessions).fillna(0)).prod() - 1) * 100),
        "rising_days": int(rising.sum()),
        "other_days": int((~rising).sum()),
        "average_weight": {},
        "by_year": {},
    }
    for name, book in (("gated", gated), ("core", core)):
        w = book.weights.loc[first:last] * 100
        parts = {s: float(w[n].sum(axis=1).mean()) for s, n in SLEEVES.items()}
        out["average_weight"][name] = {
            **parts,
            "cash": 100 - sum(parts.values()),
            "SPY": float(w.SPY.mean()),
        }
        net = book.net.loc[first:last]
        excess = net - cash.reindex(net.index).fillna(0)
        out[f"{name}_excess_rising"] = float(excess[rising].sum() * 100)
        out[f"{name}_excess_other"] = float(excess[~rising].sum() * 100)
        out[f"{name}_sharpe"] = float(excess.mean() / excess.std() * np.sqrt(TD))
        out["by_year"][name] = {
            int(y): float(((1 + p).prod() - 1) * 100)
            for y, p in net.groupby(net.index.year)
        }
    return out


def split_by_shock(
    streams: Dict[str, pd.Series], cash: pd.Series, table: pd.DataFrame
) -> Dict[str, dict]:
    """Return over cash while the real yield was in a shock, and on all other days. Hindsight dates."""
    sessions = next(iter(streams.values())).index
    rising = pd.Series(False, sessions)
    for row in table.itertuples():
        rising |= pd.Series((sessions > row.low) & (sessions <= row.high), sessions)
    out = {}
    for name, returns in streams.items():
        excess = returns - cash
        out[name] = {
            label: {
                "days": int(mask.sum()),
                "sum": float(excess[mask].sum() * 100),
                "sharpe": float(excess[mask].mean() / excess[mask].std() * np.sqrt(TD)),
            }
            for label, mask in (("in a shock", rising), ("other days", ~rising))
        }
    return out


def exposure_numbers(
    years: pd.DataFrame, macro: pd.DataFrame, table: pd.DataFrame
) -> dict:
    """The core's real-yield duration: size, where it sits, and whether it foretells the loss."""
    book = years["book"]
    real = (
        macro["DFII10"]
        .reindex(macro.index.union(years.index))
        .ffill()
        .reindex(years.index)
    )
    vol = (
        real.diff().mul(100).rolling(63, min_periods=40).std().shift(1)
        * np.sqrt(TD)
        / 100
    )
    known = table.dropna(subset=["core"]).assign(
        implied=lambda t: -t.core_duration * t.real_bp / 100
    )
    quick = known[known.sessions <= 63]
    return {
        "mean": float(book.mean()),
        "p10": float(book.quantile(0.1)),
        "p90": float(book.quantile(0.9)),
        "max": [float(book.max()), str(book.idxmax().date())],
        "by_sleeve": {s: float(years[s].mean()) for s in SLEEVES},
        "corr_with_level_of_real_yield": float(book.corr(real)),
        "corr_with_real_yield_volatility": float(book.corr(vol)),
        "loss_vs_duration_at_low": float(known.core.corr(known.core_duration)),
        "loss_vs_size": float(known.core.corr(known.real_bp)),
        "loss_vs_duration_times_size": float(known.core.corr(known.implied)),
        "loss_vs_duration_times_size_rank": float(
            sps.spearmanr(known.core, known.implied)[0]
        ),
        "quick_shocks": len(quick),
        "quick_loss_vs_duration_times_size": float(quick.core.corr(quick.implied)),
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument(
        "--root", type=Path, default=REPO, help="checkout that holds data/backtest_runs"
    )
    args = parser.parse_args(argv)
    DATA.mkdir(exist_ok=True)
    gated = load_run(args.root / "data/backtest_runs" / RUN)
    core, held = load_core(args.root)
    macro, bond_vol = load_macro(), load_bond_vol()
    years = duration(held.loc["2005-01-01":], core.prices, macro["DFII10"])
    common = core.net.index.intersection(gated.net.index)
    cash = core.cash_rate.reindex(common).ffill().fillna(0.0)
    streams = {
        "core": core.net.reindex(common),
        "gated": gated.net.reindex(common),
        "60/40": benchmark(core.prices, common, {"SPY": 0.6, "IEF": 0.4}, monthly=True),
        "SPY": benchmark(core.prices, common, {"SPY": 1.0}, monthly=False),
    }
    marks = {"sixty_forty": streams["60/40"], "spy_hold": streams["SPY"]}
    table = shock_table(macro, gated, core, years, marks)
    states = signals(macro, gated.prices, bond_vol, gated.net.index)
    seen, each = seen_in_time(states, table, macro)
    perf, curves = performance(streams, cash)
    for name, book in (("core", core), ("gated", gated)):
        invested = (
            book.weights[[s for n in SLEEVES.values() for s in n]]
            .sum(axis=1)
            .reindex(common)
        )
        perf["as_run"][name] |= {
            "invested_mean": float(invested.mean()),
            "invested_max": float(invested.max()),
        }
    results = {
        "made": pd.Timestamp.now().date().isoformat(),
        "runs": {
            "gated": {
                "run": RUN,
                "made": gated.made,
                "saved": gated.saved,
                "window": _span(gated.net),
            },
            "core": {"run": CORE, "made": core.made, "window": _span(core.net)},
        },
        "shock_count": {
            "all": len(table),
            "gated": int(table["gated"].notna().sum()),
            "core": int(table["core"].notna().sum()),
            "gated_lost": int((table["gated"] < 0).sum()),
            "core_lost": int((table["core"] < 0).sum()),
            "core_sum": float(table["core"].sum()),
            "gated_sum_same": float(table.loc[table["core"].notna(), "gated"].sum()),
            "core_mean": float(table["core"].mean()),
            "gated_mean_same": float(table.loc[table["core"].notna(), "gated"].mean()),
            "gated_lost_same": int(
                (table.loc[table["core"].notna(), "gated"] < 0).sum()
            ),
            "sixty_forty_mean": float(table["sixty_forty"].mean()),
            "sixty_forty_lost": int((table["sixty_forty"] < 0).sum()),
            "spy_mean": float(table["spy_hold"].mean()),
            "gated_worst_is_TIP": int((table["gated_worst_holding"] == "TIP").sum()),
        },
        "explained": {
            name: explained(streams[name], macro, core.prices, common)
            for name in ("core", "gated", "60/40")
        },
        "worst_gated": worst_and_yields(gated.net, macro, 15),
        "worst_core": worst_and_yields(core.net, macro, 10),
        "worst_days_core": worst_days(core, macro),
        "split": split_by_shock(streams, cash, table),
        "exposure_core": exposure_numbers(years, macro, table),
        "bets_core": bets(core),
        "average_weight_core": {
            s: float(core.weights[n].sum(axis=1).mean() * 100)
            for s, n in SLEEVES.items()
        },
        "at_cap_share": {
            t: float((core.weights[t] > 0.2499).mean()) for t in ("SHY", "TIP")
        },
        "performance": perf,
        "march_2020": {
            name: between(stream, *MARCH_2020) for name, stream in streams.items()
        },
        "episodes": {},
        "flat_years": flat_years(gated, core, macro, cash, table),
    }
    holdings = []
    for ep in EPISODES:
        numbers, part = episode_numbers(ep, gated, core, streams, macro)
        numbers["hard_days"] = hard_days(ep, core, gated, macro)
        numbers["signals"] = seen_in_episode(states, macro, ep)
        numbers["weights_after_trades"] = {
            "gated": rebalances(gated, ep),
            "core": rebalances(core, ep),
        }
        results["episodes"][ep.key] = {
            "title": ep.title,
            "drawn": list(ep.chart),
            **numbers,
        }
        holdings.append(part)
        daily = episode_daily(ep, gated, core, streams, macro, bond_vol)
        daily.to_csv(DATA / f"daily_{ep.key}.csv.gz", compression=GZIP)
    pd.concat(holdings).round(3).to_csv(DATA / "loss_by_holding.csv", index=False)
    table.round(3).to_csv(DATA / "shocks.csv", index=False)
    seen.round(3).to_csv(DATA / "signals_seen.csv", index=False)
    each.round(3).to_csv(DATA / "signals_by_shock.csv", index=False)
    years.resample("W-FRI").last().round(3).to_csv(DATA / "core_duration_weekly.csv")
    for scale, frame in curves.items():
        frame.round(5).to_csv(DATA / f"curves_{scale}.csv")
    (DATA / "results.json").write_text(
        json.dumps(results, indent=1, sort_keys=False) + "\n"
    )
    print(json.dumps(results["shock_count"], indent=1))
    return 0


def _span(series: pd.Series) -> List[str]:
    return [str(series.index[0].date()), str(series.index[-1].date()), str(len(series))]


if __name__ == "__main__":
    raise SystemExit(main())
