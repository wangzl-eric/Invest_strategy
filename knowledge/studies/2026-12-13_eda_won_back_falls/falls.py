"""IDEA-091: what the EDA computes (goal G264, 2026-12-22). One module for the checks, the notebook and the page.

The plan is ``eda_plan.md`` (committed 2026-12-13, amended by its section 9 on 2026-12-22, both before any data).
Its definitions are used as written there. Description only: no look, no spec, no trial. No return of the core with
the rule is computed or shown (only its volatility), and no later return is grouped by the rule or the kind of fall.

Choices the plan leaves open, fixed here BEFORE the first run (eda.md lists them):

* **The core's value V** is the core as built WITHOUT the rule. A month is the sessions after one rebalance up to
  the next; the weights issued at the earlier rebalance are held, constant, over it (close to close, cash included).
  A fall is the deepest one inside that path, the month's opening value counting as a high.
* **Discovery months** (March 2020, September and October 2008) are left out as observations of every check and
  shown beside. They are not removed from the windows of other months.
* ``who_trade_in_falls``: the sessions of a fall are those after its high up to its low; the ratio is their mean
  dollar volume over the median of the 63 sessions ending at the high. "Windows of equal length in other months":
  every window of that length lying wholly inside a month with no fall of a normal month, averaged. The mean of the
  monthly ratios decides; the median is shown beside.
* ``trace_cut_lasts``: "before" is the invested share at the rebalance that opened the month. The cut lasts when the
  share is under it at the rebalance closing the month and at the eleven after it; it is back within three when the
  share is at or above it at any of the first three of those.
* ``trace_better_forecast``: forecasts are sample standard deviations of the fixed weights' daily returns, over the
  last 252 sessions on which all its risky ETFs trade (cash is left out;
  at least 126 when an ETF is young), with or without the month's own sessions. "Sessions 64 to
  252" are those after the rebalance. A case is improved when the error without the month is strictly smaller. The
  share that decides is the average of the two horizons' shares (amendment point 2), for both conditions.
* **Separate years** behind a share: walking the months in order, a new group starts when a month is 12 months or
  more after the first month of the current group.
* ``returns_at_stake``: the extra size is the invested share with the rule minus without it at each rebalance, with
  the rule never applied to the discovery months; the premium is the mean over all months of the core's monthly
  return above cash per unit invested. The product of the two means is the number; with the discovery months in is
  shown beside.
* **The comparator** is the pandas exponentially weighted standard deviation with a half-life of 63 sessions of the
  same fixed weights' returns, at least 126 sessions.
* A check with no refutation condition is recorded ``undecided`` with the direction it showed.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd
import yaml

from alpha_research.portfolio.allocator import (
    AllocatorLimits,
    allocate,
    cap_budgets,
    erc_weights,
    inverse_vol_sleeve,
    ledoit_wolf,
    sleeve_returns,
)
from alpha_research.quant_data.pit import as_of
from alpha_research.review.engine import rebalance_dates
from alpha_research.signals.bundle import load_bundle
from alpha_research.signals.library.stress import rv_stress
from alpha_research.signals.spec import SignalInput
from knowledge.shared.eda.data import (
    check_clock,
    load_etf_panel,
    load_fred,
    load_regimes,
)

FIRST = pd.Timestamp("1993-01-01")  # RES-001: nothing earlier is read
SLEEVES = {
    "equity": ["SPY", "IWM", "EFA", "EEM", "EWJ"],
    "rates": ["SHY", "IEF", "TLT"],
    "inflation": ["TIP"],
    "credit": ["LQD", "HYG", "EMB"],
    "commodity": ["GLD", "SLV", "USO", "CPER", "DBA", "GSG"],
}
CORE = [t for v in SLEEVES.values() for t in v]  # the 18 ETFs of the draft base book
CASH = ["SGOV", "BIL"]
SIX = ["SPY", "LQD", "EMB", "TIP", "IEF", "GLD"]  # the plan's six
ASSETS = ["SPY", "LQD", "HYG", "EMB", "TIP", "IEF", "GLD"]  # the page's assets
SLOW = ["LQD", "HYG", "EMB", "TIP"]  # IDEA-090's four
NAMES = {
    "SPY": "SPY 美股标普 500",
    "LQD": "LQD 投资级公司债",
    "HYG": "HYG 高收益公司债",
    "EMB": "EMB 新兴市场美元债",
    "TIP": "TIP 通胀保值国债",
    "IEF": "IEF 美国 7-10 年国债",
    "GLD": "GLD 黄金",
    "core": "底仓核心（18 只）",
}
TARGET, MAXW, GMAX = 0.021, 0.25, 1.5
NORMAL = TARGET / np.sqrt(12.0)  # a normal month of the book
COV, MIN_OBS, VOL_WINDOW, YEAR = 252, 126, 63, 252
SHORT, LONG = 63, 252
HALF_LIFE = 63
TRAIN_END = pd.Timestamp("2021-12-31")  # the failure review's guard (DX52)
DISCOVERY = [pd.Period(m, "M") for m in ("2008-09", "2008-10", "2020-03")]
STATES = [
    "equity_bear",
    "rates_rising",
    "high_vol",
    "stock_bond_corr_positive",
    "vol_spike",
]


def vol(x: pd.Series) -> float:
    return float(x.std() * np.sqrt(YEAR)) if len(x) > 1 else np.nan


def years(dates) -> int:
    """Separate one-year groups behind a set of months (they share a window when closer than that)."""
    n, start = 0, None
    for t in sorted(pd.DatetimeIndex(dates)):
        if start is None or t >= start + pd.DateOffset(months=12):
            n, start = n + 1, t
    return n


def deepest_fall(path: np.ndarray) -> tuple[float, float, int, int]:
    """(fall, share won back, index of the high, index of the low) of a value path starting at 1."""
    peak = np.maximum.accumulate(path)
    dd = 1.0 - path / peak
    low = int(np.argmax(dd))
    high = int(np.argmax(path[: low + 1]))
    fall = float(dd[low])
    span = path[high] - path[low]
    back = float((path[-1] - path[low]) / span) if span > 0 else np.nan
    return fall, back, high, low


# ---------------------------------------------------------------------------------------------- data and the core
@lru_cache(maxsize=4)
def load(clock: str | None = None) -> SimpleNamespace:
    """Everything the checks read, once: lake only, nothing before 1993, cut at the exploratory cutoff."""
    end = check_clock(clock)
    etf = load_etf_panel(CORE + CASH, start=FIRST, clock=end)
    ret = etf["ret"]
    days = ret.index
    # the total-return index of the book code; NaN before a fund's first return
    px = (1.0 + ret.fillna(0.0)).cumprod().where(ret.notna().cummax())
    rets = px.pct_change(fill_method=None)
    fred = load_fred(
        ["VIXCLS", "VXVCLS", "DTB3", "DGS10"], on=days, start=FIRST, clock=end
    )
    cpi = load_fred(["CPIAUCSL"], start=FIRST, clock=end)["CPIAUCSL"].dropna()
    yoy = cpi.pct_change(12, fill_method=None)
    rising = (yoy > yoy.shift(6)).astype(float).where(yoy.shift(6).notna())
    states = load_regimes(STATES, start=FIRST, clock=end).reindex(days)
    nber = yaml.safe_load(
        (
            Path(__file__).resolve().parents[3]
            / "knowledge/shared/eda/nber_cycles.yaml"
        ).read_text()
    )["recessions"]
    rec = pd.Series(0.0, index=days)
    for r in nber:  # a recession runs from the month after the peak through the trough
        months = days.to_period("M")
        rec[
            (months > pd.Period(r["peak"], "M"))
            & (months <= pd.Period(r["trough"], "M"))
        ] = 1.0
    states["nber"] = rec
    states["cpi_rising"] = as_of(rising.to_frame("x"), days)["x"]
    bundle = load_bundle(
        [SignalInput(kind="etf_bars", ids=["SPY"])], research_clock=end, start=FIRST
    )
    rv = rv_stress(
        bundle, {"symbol": "SPY", "window": 21, "q": 0.975, "min_periods": 252}
    )["RV_STRESS"].reindex(days)
    d = SimpleNamespace(
        end=end,
        days=days,
        px=px,
        ret=rets,
        dollar=etf["close"] * etf["volume"],
        states=states,
        vix=fred["VIXCLS"],
        curve=(fred["VIXCLS"] / fred["VXVCLS"]),
        rv=rv,
        fred=fred,
        cpi=cpi,
    )
    build_core(d)
    build_months(d)
    return d


def build_core(d) -> None:
    """The core as the repaired allocator builds it: five sleeves, 2.1% volatility, no trend gate."""
    risky = d.px[CORE]
    d.sleeves = {
        n: inverse_vol_sleeve(risky, t, VOL_WINDOW) for n, t in SLEEVES.items()
    }
    d.rebalances = rebalance_dates(d.days, "monthly")
    live = pd.Series(True, index=d.rebalances)
    for w in d.sleeves.values():
        live &= w.reindex(d.rebalances).notna().any(axis=1).values
    d.limits = AllocatorLimits.from_factory_config(vol_target=TARGET, gross_max=GMAX)
    res = allocate(
        d.sleeves,
        d.px,
        d.rebalances,
        d.limits,
        cov_window=COV,
        min_cov_obs=MIN_OBS,
        max_weight=MAXW,
        cash_instruments=CASH,
        start=live[live].index[0],
    )
    assert not res.events, "a drawdown tier acted on the core"
    d.weights = res.weights.dropna(how="all")
    d.srets = sleeve_returns(d.sleeves, d.px)
    d.irets = d.px[CORE].ffill().pct_change(fill_method=None)
    # my own copy of the allocator's step, which can leave sessions out; it must agree with the allocator
    mine = allocation(d, {})
    gap = (mine[CORE] - d.weights[CORE].reindex(mine.index)).abs().to_numpy().max()
    assert gap < 1e-9 and len(mine) == len(
        d.weights
    ), f"rebuilt core differs from the allocator: {gap}"
    d.base = mine
    d.share = mine[CORE].sum(axis=1)


def allocation(d, left_out: dict) -> pd.DataFrame:
    """Targets at every rebalance, leaving ``left_out`` = {closing rebalance: its month's sessions} out of the
    252-session windows from that rebalance on. Also which limits bind."""
    names = list(d.sleeves)
    units = {n: d.sleeves[n] for n in names}
    rows, flags = {}, {}
    instruments = sorted(CORE)
    for t in d.rebalances:
        if t < d.weights.index[0]:
            continue
        drop = pd.DatetimeIndex([])
        for end, sessions in left_out.items():
            if end <= t:
                drop = drop.append(sessions)
        hist = d.srets.loc[:t, names]
        ihist = d.irets.loc[:t, instruments]
        if len(drop):
            hist, ihist = (
                hist.loc[~hist.index.isin(drop)],
                ihist.loc[~ihist.index.isin(drop)],
            )
        hist, ihist = hist.tail(COV).dropna(), ihist.tail(COV)
        unit = {n: units[n].loc[t] for n in names}
        n_obs = ihist.notna().sum()
        short = [
            c
            for c in instruments
            if n_obs[c] < MIN_OBS and any(abs(u.get(c, 0.0)) > 0 for u in unit.values())
        ]
        if short:
            unit = {n: _without(u, short) for n, u in unit.items()}
        x = erc_weights(
            ledoit_wolf(hist.values),
            cap_budgets(np.ones(len(names)), d.limits.max_risk_contribution),
        )
        net = pd.Series(0.0, index=instruments)
        for n, xs in zip(names, x):
            net = net + xs * unit[n].reindex(instruments).fillna(0.0)
        live = net[net.abs() > 0].index
        cov = ledoit_wolf(ihist[live].dropna().values)
        w = net[live].values
        sigma = float(np.sqrt(w @ cov @ w))
        k_vol, k_gross = TARGET / sigma, GMAX / np.abs(w).sum()
        k = min(k_vol, k_gross)
        rows[t] = (net * k).clip(-MAXW, MAXW)
        flags[t] = {
            "gross_binds": bool(k_gross < k_vol),
            "cap_binds": bool((net * k).abs().max() > MAXW + 1e-12),
        }
    out = pd.DataFrame(rows).T[CORE]
    return out.join(pd.DataFrame(flags).T)


def _without(unit: pd.Series, drop: list) -> pd.Series:
    """The allocator's rule for a young ETF: the rest of its sleeve carries its weight."""
    kept = unit.drop([c for c in drop if c in unit.index])
    left = float(kept.abs().sum())
    return kept * (float(unit.abs().sum()) / left) if left > 0 else kept


def held(d, weights: pd.DataFrame, t_prev, t) -> pd.Series:
    """Daily return of the weights issued at ``t_prev`` over the sessions after it up to ``t``."""
    w = weights.loc[t_prev]
    w = w[w.abs() > 0]
    r = d.ret.loc[(d.days > t_prev) & (d.days <= t), w.index].fillna(0.0)
    return r @ w


def with_cash(d, weights: pd.DataFrame) -> pd.DataFrame:
    """Risky weights plus the rest in the first cash ETF that trades that day."""
    out = weights[CORE].copy()
    out["SGOV"], out["BIL"] = 0.0, 0.0
    for t in out.index:
        live = [c for c in CASH if pd.notna(d.px.at[t, c])]
        if live:  # before any cash ETF trades, the idle money earns nothing
            out.at[t, live[0]] = max(0.0, 1.0 - float(weights.loc[t, CORE].sum()))
    return out


def risk_series(d, t_prev) -> pd.Series:
    """Daily returns of the risky weights issued at ``t_prev``, held fixed, on the days all of them trade.

    Cash is left out: it has no volatility to speak of, and BIL (2007) and SGOV (2020) would cut the history.
    """
    w = d.base.loc[t_prev, CORE].astype(float)
    w = w[w.abs() > 0]
    return d.ret[w.index].dropna() @ w


def build_months(d) -> None:
    """One row per month of the core: its deepest fall, the share won back, what fell with it."""
    full = with_cash(d, d.base)
    d.full = full
    marks = list(full.index)
    rows = {}
    for t_prev, t in zip(marks[:-1], marks[1:]):
        r = held(d, full, t_prev, t)
        path = np.concatenate([[1.0], np.cumprod(1.0 + r.to_numpy())])
        fall, back, hi, lo = deepest_fall(path)
        dates = [t_prev] + list(r.index)
        six = d.px.loc[dates[lo], SIX] / d.px.loc[dates[hi], SIX] - 1.0
        rows[t] = {
            "t_prev": t_prev,
            "fall": fall,
            "back": back,
            "high": dates[hi],
            "low": dates[lo],
            "length": lo - hi,
            "n_fell": int((six < 0).sum()),
            "month_return": float(path[-1] - 1.0),
            "share_before": float(d.share[t_prev]),
            "share_after": float(d.share[t]),
        }
    m = pd.DataFrame(rows).T
    for c in (
        "fall",
        "back",
        "length",
        "n_fell",
        "month_return",
        "share_before",
        "share_after",
    ):
        m[c] = m[c].astype(float)
    m["discovery"] = [t.to_period("M") in DISCOVERY for t in m.index]
    m["falls"] = m["fall"] >= NORMAL
    m["won"] = m["falls"] & (m["back"] >= 0.5)
    m["other_fall"] = m["falls"] & ~(m["back"] >= 0.5)
    for s in d.states.columns:
        m[s] = d.states[s].reindex(m.index).to_numpy()
    d.months = m


def sessions_of(d, t) -> pd.DatetimeIndex:
    t_prev = d.months.at[t, "t_prev"]
    return d.days[(d.days > t_prev) & (d.days <= t)]


def rule_allocation(d, with_discovery: bool = True) -> pd.DataFrame:
    """The core with the rule: every won-back month leaves the windows at its own rebalance and after."""
    m = d.months[d.months["won"]]
    if not with_discovery:
        m = m[~m["discovery"]]
    return allocation(d, {t: sessions_of(d, t) for t in m.index})


# ---------------------------------------------------------------------------------------------- the plan's rows
def who_trade(d) -> pd.DataFrame:
    """Dollar volume and number of assets down, in falls and in windows of equal length of other months."""
    m = d.months[~d.months["discovery"]]
    falls, calm = m[m["falls"]], m[~m["falls"]]
    pos = pd.Series(np.arange(len(d.days)), index=d.days)
    cache: dict = {}

    def windows(length: int):
        """Ratios and counts for every window of ``length`` sessions wholly inside a calm month."""
        if length not in cache:
            ends = []
            for t, row in calm.iterrows():
                lo, hi = pos[row["t_prev"]] + length, pos[t]
                ends.extend(range(lo, hi + 1))
            mean = d.dollar[SIX].rolling(length).mean()
            base = d.dollar[SIX].rolling(63).median().shift(length)
            ratio = (mean / base).iloc[ends]
            down = (d.px[SIX] / d.px[SIX].shift(length) - 1.0).iloc[ends] < 0
            cache[length] = (ratio.mean(), float(down.sum(axis=1).mean()))
        return cache[length]

    rows = []
    for t, row in falls.iterrows():
        length = int(row["length"])
        hi, lo = pos[row["high"]], pos[row["low"]]
        base = d.dollar[SIX].iloc[hi - 62 : hi + 1].median()
        ratio = d.dollar[SIX].iloc[hi + 1 : lo + 1].mean() / base
        other_ratio, other_down = windows(length)
        for a in SIX:
            rows.append(
                {
                    "month": t,
                    "asset": a,
                    "ratio": ratio[a],
                    "other": other_ratio[a],
                    "n_fell": row["n_fell"],
                    "other_fell": other_down,
                }
            )
    return pd.DataFrame(rows)


def cut_lasts(d) -> pd.DataFrame:
    """For each won-back month: the invested share before it and at the rebalance closing it and after."""
    marks = list(d.share.index)
    rows = []
    for t, row in d.months[d.months["won"]].iterrows():
        i = marks.index(t)
        if i + 11 >= len(marks):
            continue
        before = row["share_before"]
        after = d.share.iloc[i : i + 13]
        ratio = after / before
        rows.append(
            {
                "month": t,
                "discovery": row["discovery"],
                "before": before,
                "after": float(after.iloc[0]),
                "ratio": float(ratio.iloc[0]),
                "lasts": bool((after.iloc[:12] < before).all()),
                "back_in_three": bool((after.iloc[:3] >= before).any()),
                "lasts_tenth": bool((ratio.iloc[:12] < 0.9).all()),
                "path": [float(v) for v in ratio],
            }
        )
    return pd.DataFrame(rows)


@lru_cache(maxsize=4)
def forecasts(clock: str | None = None) -> pd.DataFrame:
    """Risk forecasts and what came after, for every month with a fall of a normal month (weights held before)."""
    d = load(clock)
    rows = []
    for t, row in d.months[d.months["falls"]].iterrows():
        p = risk_series(d, row["t_prev"])
        past = p.loc[:t]
        month = sessions_of(d, t)
        usual = past.tail(COV)
        without = past.loc[~past.index.isin(month)].tail(COV)
        after = p.loc[p.index > t]
        ewma = past.ewm(halflife=HALF_LIFE, min_periods=MIN_OBS).std().iloc[-1]
        rec = {
            "month": t,
            "group": "won" if row["won"] else "other",
            "discovery": row["discovery"],
            "n_window": len(usual),
            "usual": vol(usual),
            "without": vol(without),
            "ewma": float(ewma * np.sqrt(YEAR)),
        }
        for name, lo, hi in (("short", 0, SHORT), ("long", SHORT, LONG)):
            real = vol(after.iloc[lo:hi]) if len(after) >= hi else np.nan
            rec[f"{name}_real"] = real
            for f in ("usual", "without", "ewma"):
                rec[f"{name}_{f}"] = (
                    abs(np.log(rec[f] / real)) if np.isfinite(real) else np.nan
                )
        rows.append(rec)
    out = pd.DataFrame(rows).set_index("month")
    for s in d.states.columns:
        out[s] = d.states[s].reindex(out.index).to_numpy()
    return out


def shares(f: pd.DataFrame, forecast: str = "without") -> dict:
    """Share of months where ``forecast`` beats the usual window, per horizon and averaged, with its evidence."""
    out: dict = {}
    for h in ("short", "long"):
        x = f.dropna(subset=[f"{h}_real"])
        better = x[f"{h}_{forecast}"] < x[f"{h}_usual"]
        out[h] = {
            "share": float(better.mean()) if len(x) else np.nan,
            "n": int(len(x)),
            "better": int(better.sum()),
            "years": years(x.index),
            "error_usual": float(x[f"{h}_usual"].mean()),
            "error_new": float(x[f"{h}_{forecast}"].mean()),
        }
    out["share"] = float(np.mean([out["short"]["share"], out["long"]["share"]]))
    return out


def at_stake(d, with_discovery: bool = False) -> dict:
    """Extra invested share under the rule, times the ordinary premium per unit invested."""
    rule = rule_allocation(d, with_discovery=with_discovery)
    extra = rule[CORE].sum(axis=1) - d.share
    m = d.months
    cash = []
    rf = d.fred["DTB3"].ffill() / 100.0 / YEAR
    for t in m.index:
        cash.append(float(rf.loc[sessions_of(d, t)].fillna(0.0).sum()))
    per_unit = ((m["month_return"] - np.array(cash)) / m["share_before"]).mean() * 12.0
    won = m[m["won"] & (with_discovery | ~m["discovery"])]
    return {
        "extra_share": float(extra.mean()),
        "premium_per_unit": float(per_unit),
        "bp_a_year": float(extra.mean() * per_unit * 1e4),
        "months_left_out": int(len(won)),
        "largest_extra": float(extra.max()),
        "smallest_extra": float(extra.min()),
    }


def book_risk(d) -> dict:
    """Volatility (only) of the core with and without the rule, and the limits that bind."""
    rule = rule_allocation(d)
    full = with_cash(d, rule)
    marks = list(full.index)
    out = {}
    for name, w in (("without", d.full), ("with", full)):
        daily = pd.concat([held(d, w, a, b) for a, b in zip(marks[:-1], marks[1:])])
        out[name] = vol(daily)
    binds = {
        "gross_with_only": int((rule["gross_binds"] & ~d.base["gross_binds"]).sum()),
        "cap_with_only": int((rule["cap_binds"] & ~d.base["cap_binds"]).sum()),
        "gross_without": int(d.base["gross_binds"].sum()),
        "cap_without": int(d.base["cap_binds"].sum()),
        "gross_with": int(rule["gross_binds"].sum()),
        "cap_with": int(rule["cap_binds"].sum()),
        "rebalances": int(len(rule)),
    }
    return {
        "vol": out,
        "binds": binds,
        "share_with": rule[CORE].sum(axis=1),
        "share_without": d.share,
    }


def sensitivity(d) -> pd.DataFrame:
    m = d.months[~d.months["discovery"]]
    rows = {}
    for k in (0.75, 1.0, 1.5):
        falls = m["fall"] >= k * NORMAL
        rows[f"{k:g} 个普通月"] = {
            "跌幅够的月份": int(falls.sum()),
            "涨回三分之一以上": int((falls & (m["back"] >= 1 / 3)).sum()),
            "涨回一半以上": int((falls & (m["back"] >= 0.5)).sum()),
            "涨回三分之二以上": int((falls & (m["back"] >= 2 / 3)).sum()),
        }
    return pd.DataFrame(rows).T


def state_errors(f: pd.DataFrame, state: str) -> pd.DataFrame:
    """The deciding comparison inside and outside one state, won-back months (discovery left out)."""
    w = f[(f["group"] == "won") & ~f["discovery"]].dropna(subset=[state])
    rows = {}
    for label, x in (("状态内", w[w[state] > 0]), ("状态外", w[w[state] == 0])):
        s = shares(x) if len(x) else None
        hot = x.dropna(subset=["short_real"])
        rows[label] = {
            "月份": int(len(x)),
            "去掉后更准的比例": s["share"] if s else np.nan,
            "原窗口误差": float(x[["short_usual", "long_usual"]].stack().mean()),
            "去掉后误差": float(x[["short_without", "long_without"]].stack().mean()),
            "之后一季波动高于原窗口的月份": int((hot["short_real"] > hot["usual"]).sum()),
        }
    return pd.DataFrame(rows).T


def redundancy(d) -> pd.DataFrame:
    """How often won-back months coincide with states already known, beside the rate in all months."""
    m = d.months[~d.months["discovery"]]
    flags = {
        "VIX 急升（21 日低点的 1.5 倍以上）": d.states["vol_spike"],
        "VIX 期限倒挂（VIX 高于 VIX3M）": (d.curve > 1).astype(float).where(d.curve.notna()),
        "已实现波动压力（rv_stress）": (d.rv > 1).astype(float).where(d.rv.notna()),
    }
    rows = {}
    for name, s in flags.items():
        any_day = pd.Series(
            {t: s.loc[sessions_of(d, t)].max() for t in m.index}, dtype=float
        )
        at_end = s.reindex(m.index)
        rows[name] = {
            "涨回月：当月出现过": float(any_day[m["won"]].mean()),
            "全部月份：当月出现过": float(any_day.mean()),
            "涨回月：月末仍在": float(at_end[m["won"]].mean()),
            "全部月份：月末仍在": float(at_end.mean()),
        }
    return pd.DataFrame(rows).T


def slow_funds_cut(d) -> dict:
    """The cut around won-back months if the four slow bond funds were sized on their worst quarter (IDEA-090)."""
    sigma = d.ret[SLOW].rolling(63).std()
    g = (sigma / sigma.expanding().max()).reindex(d.base.index)
    w = d.base[CORE].copy()
    w[SLOW] = w[SLOW] * g[SLOW].fillna(1.0)
    share = w.sum(axis=1)
    m = d.months[d.months["won"] & ~d.months["discovery"]]
    ratio = share.reindex(m.index).to_numpy() / share.reindex(m["t_prev"]).to_numpy()
    plain = (m["share_after"] / m["share_before"]).to_numpy()
    return {
        "median_cut_usual": float(1 - np.median(plain)),
        "median_cut_slow_sized": float(1 - np.median(ratio)),
        "mean_cut_usual": float(1 - np.mean(plain)),
        "mean_cut_slow_sized": float(1 - np.mean(ratio)),
    }


# ---------------------------------------------------------------------------------------------- page material
def asset_months(d, asset: str) -> pd.DataFrame:
    """One asset, every month of the core's record: deepest fall inside it, share won back, its own normal month."""
    rows = {}
    r = d.ret[asset]
    level = r.rolling(YEAR, min_periods=MIN_OBS).std() * np.sqrt(YEAR)
    for t, row in d.months.iterrows():
        x = r.loc[sessions_of(d, t)]
        if x.isna().any() or not np.isfinite(level.get(row["t_prev"], np.nan)):
            continue
        path = np.concatenate([[1.0], np.cumprod(1.0 + x.to_numpy())])
        fall, back, _, _ = deepest_fall(path)
        rows[t] = {
            "fall": fall,
            "back": back,
            "normal": level[row["t_prev"]] / np.sqrt(12.0),
            "level": level[row["t_prev"]],
            "discovery": row["discovery"],
        }
    out = pd.DataFrame(rows).T
    for c in ("fall", "back", "normal", "level"):
        out[c] = out[c].astype(float)
    out["discovery"] = out["discovery"].astype(bool)
    out["falls"] = out["fall"] >= out["normal"]
    return out


def vol_after(d, series: pd.Series, events: pd.DataFrame, level: pd.Series):
    """21-session volatility over the 252 sessions after each event's month-end, over the level before.

    Returns (paths, table): the ratio paths (event × sessions) and per event the sessions until half of the
    extra volatility at the month-end is gone (NaN where there was no extra, 252 = not within a year).
    """
    v21 = series.rolling(21).std() * np.sqrt(YEAR)
    days = series.index
    paths, rows = {}, {}
    for t in events.index:
        i = days.get_loc(t)
        if i + LONG >= len(days):
            continue
        base = level[t]
        path = v21.iloc[i : i + LONG + 1].to_numpy()
        if not np.isfinite(base) or not np.isfinite(path).all():
            continue
        ratio = path / base
        extra = ratio[0] - 1.0
        half = np.nan
        if extra > 0:
            hit = np.flatnonzero(ratio - 1.0 <= extra / 2.0)
            half = float(hit[0]) if len(hit) else float(LONG)
        paths[t] = ratio
        rows[t] = {"start": ratio[0], "half": half}
    return pd.DataFrame(paths).T, pd.DataFrame(rows).T


def persistence(d) -> dict:
    """Volatility after falls: each asset after its own falls, and the core split by whether all six fell."""
    out = {}
    for a in ASSETS:
        m = asset_months(d, a)
        ev = m[m["falls"] & ~m["discovery"]]
        out[a] = vol_after(d, d.ret[a], ev, ev["level"])
    core = pd.concat(
        [held(d, d.full, row["t_prev"], t) for t, row in d.months.iterrows()]
    )
    fm = d.months[d.months["falls"] & ~d.months["discovery"]]
    # the level before: the fixed weights' own 252 sessions up to the rebalance that opened the month
    level = {}
    for t, row in fm.iterrows():
        level[t] = vol(risk_series(d, row["t_prev"]).loc[: row["t_prev"]].tail(COV))
    paths, table = vol_after(d, core, fm, pd.Series(level))
    out["core"] = (paths, table)
    for name, pick in (
        ("core_all_six", fm["n_fell"] == 6),
        ("core_rest", fm["n_fell"] < 6),
    ):
        ids = table.index.intersection(fm[pick].index)
        out[name] = (paths.loc[ids], table.loc[ids])
    return out


def alternatives(d) -> pd.DataFrame:
    """The deciding forecast comparison under choices the card assumed and did not compare (post hoc, description,
    volatility only): another share won back, only the fall's own sessions left out, and a faster estimate.
    """
    f = forecasts(None)
    base = f[~f["discovery"]]
    m = d.months[~d.months["discovery"]]
    rows = {}

    def add(name, won_ids, other_ids, column="without", table=base):
        row = {}
        for label, until in (("", None), ("（只到 2021-12）", TRAIN_END)):
            t2 = table
            if (
                until is not None
            ):  # nothing after the training period is read, the forecast windows included
                t2 = table.copy()
                for h, n in (("short", SHORT), ("long", LONG)):
                    pos = d.days.searchsorted(t2.index)
                    late = pos + n >= d.days.searchsorted(until, side="right")
                    t2.loc[late, f"{h}_real"] = np.nan
                t2 = t2[t2.index <= until]
            a = shares(t2.loc[t2.index.intersection(won_ids)], column)
            b = shares(t2.loc[t2.index.intersection(other_ids)], column)
            row.update(
                {
                    "涨回组月份" + label: int(a["short"]["n"]),
                    "涨回组更准的比例" + label: a["share"],
                    "其他大跌组月份" + label: int(b["short"]["n"]),
                    "其他大跌组更准的比例" + label: b["share"],
                }
            )
        rows[name] = row

    falls = m[m["falls"]]
    for name, cut in (
        ("涨回一半以上（卡片的规则）", 0.5),
        ("涨回三分之一以上", 1 / 3),
        ("涨回三分之二以上", 2 / 3),
    ):
        add(name, falls.index[falls["back"] >= cut], falls.index[falls["back"] < cut])
    only = base.copy()
    for t in only.index:
        row = d.months.loc[t]
        p = risk_series(d, row["t_prev"]).loc[:t]
        drop = d.days[(d.days > row["high"]) & (d.days <= row["low"])]
        only.at[t, "without"] = vol(p.loc[~p.index.isin(drop)].tail(COV))
    for h in ("short", "long"):
        err = np.abs(np.log(only["without"] / only[f"{h}_real"]))
        only[f"{h}_without"] = err
    add(
        "只去掉下跌的那几天",
        falls.index[falls["back"] >= 0.5],
        falls.index[falls["back"] < 0.5],
        table=only,
    )
    add(
        "不去掉任何月份，改用半衰期 63 日的指数加权",
        falls.index[falls["back"] >= 0.5],
        falls.index[falls["back"] < 0.5],
        column="ewma",
    )
    return pd.DataFrame(rows).T


def after_vs_window(d) -> pd.DataFrame:
    """Volatility after the rebalance over the usual window's forecast, after a fall month and after other months."""
    rows = []
    for t, row in d.months[~d.months["discovery"]].iterrows():
        p = risk_series(d, row["t_prev"])
        usual, after = vol(p.loc[:t].tail(COV)), p.loc[p.index > t]
        rows.append(
            {
                "month": t,
                "falls": bool(row["falls"]),
                "short": vol(after.iloc[:SHORT]) / usual
                if len(after) >= SHORT
                else np.nan,
                "long": vol(after.iloc[SHORT:LONG]) / usual
                if len(after) >= LONG
                else np.nan,
            }
        )
    x = pd.DataFrame(rows).set_index("month")
    out = {}
    for name, g in (
        ("大跌月之后", x[x["falls"]]),
        ("其他月份之后", x[~x["falls"]]),
        ("全部月份之后", x),
    ):
        a, b = g["short"].dropna(), g["long"].dropna()
        out[name] = {
            "月份": int(len(a)),
            "下一季：中位数": float(a.median()),
            "下一季：高于原窗口的比例": float((a > 1).mean()),
            "第 64–252 日：中位数": float(b.median()),
            "第 64–252 日：高于原窗口的比例": float((b > 1).mean()),
        }
    return pd.DataFrame(out).T
