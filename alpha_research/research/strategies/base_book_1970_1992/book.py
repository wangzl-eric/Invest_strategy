"""The simplified base book on 1970-1992 (lead goal G127, theme base-book, 2026-12-13). Written before any data.

US stocks, the 10-year Treasury and an equal-weight basket of commodity futures (gold and silver among them) are three
sleeves. The fourth is the trend of six things: stocks, the Treasury and four parts of the basket, each the counterpart
of a fund ``base_book_v1`` trades. The four go together the way ``base_book_v1`` does it: equal risk on a Ledoit-Wolf
covariance, a 2.1% volatility target, once a month. Everything runs on weekly returns in excess of bills.

This module never reads a file of prices. It takes frames, so the tests and ``chances.py`` run it on made-up data.
Rows are Fridays. Row *t* of a weight uses returns up to *t* only; it is traded at the close of *t + 1* and earns from
*t + 2* on.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Mapping, Optional, Sequence

import numpy as np
import pandas as pd
import yaml

from alpha_research.backtests.stats.minimum_backtest import minimum_backtest_length
from alpha_research.backtests.stats.sharpe_tests import (
    deflated_sharpe_ratio,
    expected_max_z,
    probabilistic_sharpe_ratio,
)
from alpha_research.backtests.stats.spanning import spanning_alpha
from alpha_research.portfolio.allocator import (
    TRADING_DAYS,
    cap_budgets,
    erc_weights,
    ledoit_wolf,
    risk_contributions,
)

HERE = Path(__file__).resolve().parent
WEEKS = 52
CLASSES = ("stocks", "treasury", "basket")
SLEEVES = CLASSES + ("trend",)


def load_design(path: Path = HERE / "design.yaml") -> Dict[str, Any]:
    return yaml.safe_load(path.read_text())


# ------------------------------------------------------------------ returns from the raw series
def par_bond_return(
    y0: np.ndarray, y1: np.ndarray, years: float = 10.0, dt: float = 7.0 / 365.25
) -> np.ndarray:
    """Return of a par bond bought at yield ``y0`` and priced ``dt`` years later at yield ``y1``.

    Coupon ``y0`` paid twice a year, yields as decimals, maturity held at ``years`` (Swinkels 2019 does the same with the
    duration and convexity terms; this is the exact price). An unchanged yield earns the yield.
    """
    v = (1.0 + y1 / 2.0) ** (-2.0 * years)
    price = y0 / y1 * (1.0 - v) + v
    return price * (1.0 + y1 / 2.0) ** (2.0 * dt) - 1.0


def futures_return(adjusted: pd.DataFrame, price: pd.DataFrame) -> pd.DataFrame:
    """Weekly return of the held contract: change of the back-adjusted price over last week's actual price."""
    return adjusted.diff() / price.shift(1)


def compound_week(daily: pd.Series) -> pd.Series:
    """Daily returns compounded to Friday weeks; a week without a session returns zero."""
    return (1.0 + daily).resample("W-FRI").prod() - 1.0


def last_of_week(daily: pd.DataFrame) -> pd.DataFrame:
    """Last price of each Friday week, carried over a week without one."""
    return daily.resample("W-FRI").last().ffill()


@dataclass
class Weekly:
    """Weekly inputs on one Friday index, all returns in excess of bills."""

    assets: pd.DataFrame  # stocks, treasury
    markets: pd.DataFrame  # one column per futures market, NaN before its first return
    fresh: pd.DataFrame  # True where the market traded in that week
    rolls: pd.DataFrame  # contract changes in that week


def month_ends(index: pd.DatetimeIndex) -> pd.DatetimeIndex:
    """The last Friday of each calendar month in ``index`` (a month still running at the end is dropped)."""
    s = pd.Series(index, index=index.to_period("M")).groupby(level=0).max()
    last = index[-1]
    return pd.DatetimeIndex(
        [d for d in s if (d + pd.Timedelta(days=7)).month != d.month or d != last]
    )


# ------------------------------------------------------------------ the basket
def basket_members(
    w: Weekly, dates: pd.DatetimeIndex, p: Mapping[str, Any]
) -> pd.DataFrame:
    """True where a market is in the basket from month-end *t* on: it traded this week and has ``min_weeks`` returns."""
    enough = w.markets.notna().cumsum() >= int(p["min_weeks"])
    return (enough & w.fresh).reindex(dates)


def basket_return(w: Weekly, members: pd.DataFrame) -> pd.Series:
    """Equal amounts in the members at each month-end, left to drift until the next. Before costs; NaN while empty."""
    r = w.markets.to_numpy()
    member = {t: i for i, t in enumerate(members.index)}
    m = members.to_numpy()
    out = np.full(len(r), np.nan)
    held: Optional[np.ndarray] = None
    for s, t in enumerate(w.markets.index):
        if held is not None:
            x = np.nan_to_num(r[s])
            out[s] = held @ x
            held = held * (1.0 + x)
            held = held / held.sum()
        if t in member:
            live = m[member[t]]
            held = live / live.sum() if live.any() else None
    return pd.Series(out, index=w.markets.index)


def part_members(
    members: pd.DataFrame, parts: Mapping[str, Sequence[str]]
) -> Dict[str, pd.DataFrame]:
    """Who is in the whole basket and in each of its parts, per month-end."""
    out = {"basket": members}
    for name, markets in parts.items():
        out[name] = members & members.columns.isin(list(markets))
    return out


# ------------------------------------------------------------------ the trend sleeve
def trend_units(returns: pd.DataFrame, p: Mapping[str, Any]) -> pd.DataFrame:
    """Mean sign of the 4-, 13- and 52-week excess return over volatility, one vote per live column.

    The rule of ``base_book.tsmom_sleeve``: sign x 10% / volatility / number of live columns.
    """
    growth = (1.0 + returns.fillna(0.0)).cumprod()
    seen = returns.notna().cumsum()
    signs = [
        np.sign(growth / growth.shift(int(k)) - 1.0).where(seen >= int(k))
        for k in p["lookbacks"]
    ]
    com = int(p["vol_com"])
    vol = returns.ewm(com=com, min_periods=com).std() * np.sqrt(WEEKS)
    raw = sum(signs) / len(signs) * 0.10 / vol.where(vol > 0)
    live = raw.notna().sum(axis=1)
    return raw.div(live.where(live > 0), axis=0)


# ------------------------------------------------------------------ four sleeves into one book
def _cov(x: np.ndarray) -> np.ndarray:
    return ledoit_wolf(x) * WEEKS / TRADING_DAYS


@dataclass
class Targets:
    weights: pd.DataFrame  # decision date x (stocks, treasury, basket, the basket's parts)
    members: Dict[str, pd.DataFrame]  # basket and parts: month-end x market
    sleeve_weights: pd.DataFrame
    risk_shares: pd.DataFrame
    scale: pd.Series
    series: pd.DataFrame  # weekly excess return of what the weights name, before costs
    sleeves: pd.DataFrame  # weekly excess return of the four sleeves, before costs


def build_targets(w: Weekly, design: Mapping[str, Any]) -> Targets:
    """The book's weights at every month-end from the first one the rules allow."""
    bp, c = design["instruments"]["basket"], design["combine"]
    trades = list(design["trend"]["trades"])
    members = basket_members(w, month_ends(w.markets.index), bp)
    full = members.sum(axis=1) >= int(bp["min_markets"])
    if not full.any():
        raise ValueError("the basket never reaches its minimum number of markets")
    members = members.loc[full.idxmax() :]
    parts = part_members(members, bp["parts"])
    series = w.assets.assign(**{n: basket_return(w, m) for n, m in parts.items()})
    units = trend_units(series[trades], design["trend"])
    sleeves = series[list(CLASSES)].assign(
        trend=(units.shift(1) * series[trades]).sum(axis=1, min_count=1)
    )
    window, least = int(c["cov_window"]), int(c["min_cov_obs"])
    rows: Dict[str, Dict[pd.Timestamp, Any]] = {"w": {}, "x": {}, "rc": {}, "k": {}}
    budget = cap_budgets(np.ones(len(SLEEVES)), float(c["max_risk_contribution"]))
    for t in members.index:
        past = sleeves.loc[:t].tail(window).dropna()
        unit = units.loc[t].dropna()
        if len(past) < least or unit.empty:
            continue
        s_cov = _cov(past.to_numpy())
        x = erc_weights(s_cov, budget)
        net = pd.Series(0.0, index=series.columns)
        net[list(CLASSES)] += x[: len(CLASSES)]
        net[unit.index] += x[-1] * unit
        held = net.index[net != 0]
        i_cov = _cov(series.loc[:t, held].tail(window).dropna().to_numpy())
        vol = float(np.sqrt(net[held] @ i_cov @ net[held]))
        k = min(float(c["vol_target"]) / vol, float(c["gross_max"]) / net.abs().sum())
        rows["w"][t], rows["x"][t] = net * k, x * k
        rows["rc"][t], rows["k"][t] = risk_contributions(x, s_cov), k
    if not rows["w"]:
        raise ValueError("no month-end has four live sleeves with enough history")
    return Targets(
        pd.DataFrame(rows["w"]).T,
        parts,
        pd.DataFrame(rows["x"], index=list(SLEEVES)).T,
        pd.DataFrame(rows["rc"], index=list(SLEEVES)).T,
        pd.Series(rows["k"]),
        series,
        sleeves,
    )


# ------------------------------------------------------------------ what holding it returns
@dataclass
class Held:
    net: pd.Series  # weekly excess return after costs, from the first trade on
    gross: pd.Series  # the same before costs
    turnover: pd.Series  # trades, share of capital
    rolled: pd.Series  # amount rolled, share of capital
    exposure: pd.DataFrame  # stocks, treasury, all commodities net, at each week's close


def hold(
    w: Weekly,
    weights: pd.DataFrame,
    members: Mapping[str, pd.DataFrame],
    cost: Mapping[str, float],
    *,
    delay: int = 1,
    until: Optional[pd.Timestamp] = None,
) -> Held:
    """Trade ``weights`` ``delay`` weeks after each decision, let them drift, charge trades and rolls.

    The weight of the basket, or of a part, is split equally over its members on the decision date; one market's shares
    are netted before it trades. ``cost`` is the one-way cost per class; a roll is two trades. Returns are in excess of
    bills, so cash earns zero here.
    """
    index, n_a = w.markets.index, 2
    r = np.nan_to_num(np.column_stack([w.assets[["stocks", "treasury"]], w.markets]))
    rolls = np.column_stack([np.zeros((len(index), n_a)), w.rolls])
    c = np.r_[
        cost["stocks"], cost["treasury"], np.full(w.markets.shape[1], cost["basket"])
    ]
    on_markets = np.zeros((len(weights), w.markets.shape[1]))
    for name, m in members.items():
        if name in weights:
            live = m.reindex(weights.index).to_numpy(float)
            share = live / np.maximum(live.sum(axis=1, keepdims=True), 1.0)
            on_markets += weights[[name]].to_numpy() * share
    target = np.column_stack([weights[["stocks", "treasury"]], on_markets])
    when = {int(i) + delay: n for n, i in enumerate(index.get_indexer(weights.index))}
    first = min(when)
    last = (
        len(index) - 1
        if until is None
        else int(index.searchsorted(until, side="right")) - 1
    )
    v = np.zeros(r.shape[1])
    rows = []
    for s in range(first, last + 1):
        earned = float(v @ r[s])
        rolled = float(np.abs(v) @ rolls[s])
        charge = float(2.0 * (np.abs(v) * rolls[s]) @ c)
        growth = 1.0 + earned - charge
        v = v * (1.0 + r[s]) / growth
        traded = 0.0
        if s in when:
            step = np.abs(target[when[s]] - v)
            traded, trade_cost = float(step.sum()), float(step @ c)
            growth *= 1.0 - trade_cost
            v = target[when[s]].copy()
        rows.append((growth - 1.0, earned, traded, rolled, v[0], v[1], v[n_a:].sum()))
    out = pd.DataFrame(rows, index=index[first : last + 1])
    exposure = out.iloc[:, 4:].set_axis(list(CLASSES), axis=1)
    return Held(out[0], out[1], out[2], out[3], exposure)


def fixed_mix(targets: Targets, mix: Sequence[float]) -> pd.DataFrame:
    """The same weights every month (60/40, or a third each), on the book's own decision dates."""
    return pd.DataFrame(
        [list(mix)] * len(targets.weights), targets.weights.index, list(CLASSES)
    )


# ------------------------------------------------------------------ the verdict
def sharpe(x: pd.Series) -> float:
    return float(x.mean() / x.std() * np.sqrt(WEEKS))


def max_drawdown(x: pd.Series) -> float:
    nav = np.r_[1.0, (1.0 + x.to_numpy()).cumprod()]
    return float((nav / np.maximum.accumulate(nav) - 1.0).min())


def sharpe_needed(years: float, n_trials: int, confidence: float) -> float:
    """The smallest measured Sharpe that clears DSR and length at this confidence (normal returns)."""
    from scipy.stats import norm

    return float((expected_max_z(n_trials) + norm.ppf(confidence)) / np.sqrt(years))


def judge(
    book: Mapping[float, pd.Series],
    stocks: pd.Series,
    equal_weight: pd.Series,
    *,
    n_trials: int,
    tier: str,
    rules: Mapping[str, Any],
) -> Dict[str, Any]:
    """The review's checks on weekly returns. ``book`` maps a cost multiple (1, 2, 3) to the net return at that cost."""
    x = book[1.0]
    a, n, sr = x.to_numpy(), len(x), sharpe(x)
    per_week = float(x.mean() / x.std())
    level = float(rules["min_length_confidence"][tier])
    need = minimum_backtest_length(
        per_week * np.sqrt(TRADING_DAYS), n_trials, confidence=level
    )
    alpha = spanning_alpha(
        x, {"equal_weight": equal_weight, "stocks": stocks}, periods_per_year=WEEKS
    )
    checks = {
        "psr": (float(probabilistic_sharpe_ratio(a)), float(rules["min_psr"])),
        "dsr": (
            float(deflated_sharpe_ratio(a, n_trials)),
            float(rules["min_dsr"][tier]),
        ),
        "sharpe": (sr, float(rules["standalone_sharpe_min"])),
        "alpha_t": (
            float(alpha["alpha_tstat"]),
            float(rules["spanning_alpha_min_tstat"]),
        ),
        "sharpe_at_3x_cost": (sharpe(book[3.0]), float(rules["cost_3x_sharpe_min"])),
        "max_drawdown": (max_drawdown(x), float(rules["max_drawdown"])),
    }
    out = {
        k: {"value": v, "line": line, "ok": bool(v >= line)}
        for k, (v, line) in checks.items()
    }
    at_2x = sharpe(book[float(rules["cost_multiplier_survival"])])
    out["sharpe_at_2x_cost"] = {"value": at_2x, "line": 0.0, "ok": bool(at_2x > 0)}
    out["weeks"] = {"value": n, "line": int(need), "ok": bool(n >= need)}
    return {
        "verdict": "PASS" if all(c["ok"] for c in out.values()) else "FAIL",
        "n_trials": int(n_trials),
        "evidence_tier": tier,
        "weeks": n,
        "years": n / WEEKS,
        "checks": out,
        "alpha": alpha,
    }


def run_book(
    w: Weekly, design: Mapping[str, Any], until: Optional[pd.Timestamp] = None
) -> Dict[str, Any]:
    """Targets, the book at one, two and three times the cost, at the costs of the time, and the two simple mixes."""
    targets = build_targets(w, design)
    side, delay = float(design["costs"]["per_side"]), int(
        design["combine"]["trade_delay_weeks"]
    )

    def at(weights: pd.DataFrame, cost: Mapping[str, float]) -> Held:
        return hold(w, weights, targets.members, cost, delay=delay, until=until)

    flat = {m: dict.fromkeys(CLASSES, m * side) for m in (1.0, 2.0, 3.0)}
    book = {m: at(targets.weights, c) for m, c in flat.items()}
    return {
        "targets": targets,
        "book": book,
        "of_the_time": at(targets.weights, design["costs"]["of_the_time"]),
        "equal_weight": at(fixed_mix(targets, (1 / 3, 1 / 3, 1 / 3)), flat[1.0]),
        "sixty_forty": at(fixed_mix(targets, (0.6, 0.4, 0.0)), flat[1.0]),
        "stocks": targets.series["stocks"].reindex(book[1.0].net.index),
    }
