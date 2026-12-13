# 2026-12-13: written by researcher ml-lit-basis on the plan committed in goal G114 (PR #294), before any data run.
"""IDEA-091 EDA: is the book's one-year risk window too high after a fall that is half won back?

    PYTHONPATH=. python -m knowledge.shared.eda run knowledge/studies/2026-12-13_eda_won_back_falls
    PYTHONPATH=. python knowledge/studies/2026-12-13_eda_won_back_falls/checks.py panels   # P1, P4, P8

One ``@eda_check`` per row of eda_plan.md §2. Weights, volatilities and volumes only: no return after a won-back month is
read, and the return of the core with the rule is never computed. Data stop at 2025-09-30 (DX42).

What the plan left open, settled here before the first run:

* **The core** is built with the allocator's own functions. The replay of its usual window must equal
  ``allocator.allocate`` on every rebalance, or ``build_context`` stops.
* **One list of months.** A month is judged on the core as it would run today (usual window). ``month_list`` also counts
  the months the core with the rule would flag on its own value.
* **The fall** runs from the last rebalance's close to this one's. Its high is the last session at the top before the low.
* **A month leaves the window** only if at least 126 sessions remain, the allocator's own minimum.
* **A case of the forecast check** is one month at one horizon (sessions 1 to 63, sessions 64 to 252), each with its own
  absolute log ratio. The share counts both horizons together and each is shown. The mean of a month's two errors would not
  do: it is the same for every forecast that lies between the two outcomes (seen on made-up prices). ``holds`` also needs
  the second half of the plan's sentence: without the month, the other falls are forecast better in at most half the cases.
* **Windows of equal length in other months** start at the same session of the month and have the same length.
* **A failure row** ``holds`` when leaving the month out helps less inside the state than outside it (mean error with the
  month minus mean error without it). Under three months on either side it is ``undecided``.
* **The effective number of months** (§6): won-back months less than a year apart are one. Its size is the sum of the
  extra invested share over the rebalances it touches, from the first month to the eleventh after the last.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Dict, Iterable, List, Optional, Tuple

import numpy as np
import pandas as pd
from scipy import stats

from knowledge.shared.eda.checks import Outcome, eda_check
from knowledge.shared.eda.data import load_etf_panel, load_fred, load_regimes

HERE = Path(__file__).resolve().parent
CUTOFF = pd.Timestamp("2025-09-30")
DATASETS = ("yfinance/bars/etf_us/1d", "fred/macro/global/native")
SLEEVES = {
    "equity": ["SPY", "IWM", "EFA", "EEM", "EWJ"],
    "rates": ["SHY", "IEF", "TLT"],
    "inflation": ["TIP"],
    "credit": ["LQD", "HYG", "EMB"],
    "commodity": ["GLD", "SLV", "USO", "CPER", "DBA", "GSG"],
}
CORE = [t for ts in SLEEVES.values() for t in ts]
CASH = ["SGOV", "BIL"]
SIX = ["SPY", "LQD", "EMB", "TIP", "IEF", "GLD"]
SLOW_BONDS = ["LQD", "HYG", "EMB", "TIP"]  # IDEA-090's four
TARGET, GROSS_MAX, MAX_WEIGHT, MAX_RISK = 0.021, 1.5, 0.25, 0.40
VOL_WINDOW, WINDOW, LEAST = 63, 252, 126
NORMAL_MONTH = TARGET / np.sqrt(12)  # 0.61% of the book
HALF = 0.5
KNOWN = (
    "2020-03",
    "2008-09",
    "2008-10",
)  # read before the plan; left out of every check
REGIMES = (
    "equity_bear",
    "rates_rising",
    "high_vol",
    "stock_bond_corr_positive",
    "vol_spike",
)
PRIOR_D, N_TRIALS, P_LINE, POWER_LINE = 0.20, 2, 0.067, 0.10
AT_STAKE_BP = 5.0


# ----------------------------------------------------------------------------- the core (plan §5)
class Core:
    """The five sleeves of the draft base book, weighed with the allocator's own functions."""

    def __init__(self, ret: pd.DataFrame):
        from alpha_research.portfolio.allocator import (
            inverse_vol_sleeve,
            sleeve_returns,
        )
        from alpha_research.review.engine import rebalance_dates

        self.ret = ret
        self.prices = level(ret)
        self.units = {
            n: inverse_vol_sleeve(self.prices, ts, VOL_WINDOW)
            for n, ts in SLEEVES.items()
        }
        self.sleeve_ret = sleeve_returns(self.units, self.prices)[list(SLEEVES)]
        self.fund_ret = self.prices[sorted(CORE)].ffill().pct_change(fill_method=None)
        self.rebal = rebalance_dates(self.prices.index, "monthly")

    def window(
        self, frame: pd.DataFrame, t: pd.Timestamp, out: Optional[pd.DatetimeIndex]
    ) -> pd.DataFrame:
        past = frame.loc[:t]
        if out is not None and len(out):
            past = past[~past.index.isin(out)]
        return past.tail(WINDOW)

    def weigh(
        self, t: pd.Timestamp, out: Optional[pd.DatetimeIndex] = None
    ) -> Optional[Dict[str, Any]]:
        """The allocator's steps at one rebalance; ``out`` lists sessions left out of the covariance window."""
        from alpha_research.portfolio.allocator import (
            cap_budgets,
            erc_weights,
            ledoit_wolf,
        )

        unit = {n: u.loc[t] for n, u in self.units.items()}
        if any(u.isna().all() for u in unit.values()):
            return None
        hist = self.window(self.sleeve_ret, t, out).dropna()
        funds = self.window(self.fund_ret, t, out)
        if len(hist) < LEAST or len(funds.dropna(how="all")) < LEAST:
            return None
        seen = funds.notna().sum()
        for n, u in unit.items():
            keep = u.where(seen.reindex(u.index) >= LEAST)
            total = float(keep.abs().sum())
            unit[n] = keep * float(u.abs().sum()) / total if total > 0 else keep * 0.0
        x = erc_weights(
            ledoit_wolf(hist.values), cap_budgets(np.ones(len(SLEEVES)), MAX_RISK)
        )
        net = pd.Series(0.0, index=self.fund_ret.columns)
        for n, xs in zip(SLEEVES, x):
            net = net + xs * unit[n].reindex(net.index).fillna(0.0)
        live = net.index[net.abs() > 0]
        cov = ledoit_wolf(funds[live].dropna().values)
        vol = float(np.sqrt(net[live] @ cov @ net[live]))
        free, cap = TARGET / vol, GROSS_MAX / float(net.abs().sum())
        k = min(free, cap)
        book = (net * k).clip(-MAX_WEIGHT, MAX_WEIGHT)
        return {
            "weights": book,
            "unscaled_vol": vol,
            "k": k,
            "invested": float(book.abs().sum()),
            "gross_binds": bool(cap < free),
            "cap_binds": bool((net * k).abs().max() > MAX_WEIGHT + 1e-12),
        }

    def forecast(
        self,
        weights: pd.Series,
        t: pd.Timestamp,
        out: Optional[pd.DatetimeIndex] = None,
    ) -> float:
        """Volatility of fixed weights over the covariance window, with the allocator's estimator."""
        from alpha_research.portfolio.allocator import ledoit_wolf

        live = weights.index[weights.abs() > 0]
        cov = ledoit_wolf(self.window(self.fund_ret[live], t, out).dropna().values)
        return float(np.sqrt(weights[live] @ cov @ weights[live]))

    def run(
        self, out_at: Optional[Dict[pd.Timestamp, pd.DatetimeIndex]] = None
    ) -> Tuple[pd.DataFrame, pd.DataFrame]:
        """Weights and facts at every rebalance; ``out_at`` gives the sessions left out at each."""
        rows, facts = {}, {}
        for t in self.rebal:
            w = self.weigh(t, None if out_at is None else out_at.get(t))
            if w is None:
                continue
            rows[t] = w.pop("weights")
            facts[t] = w
        return pd.DataFrame(rows).T, pd.DataFrame(facts).T.infer_objects()

    def value(self, weights: pd.DataFrame) -> pd.Series:
        """Growth of 1 of fixed weights held from the session after each rebalance, idle money in the cash fund."""
        days = self.prices.index[self.prices.index >= weights.index[0]]
        r = self.prices.ffill().pct_change(fill_method=None).fillna(0.0)
        held = weights.reindex(days).ffill().shift(1)
        idle = (1.0 - held.sum(axis=1)).clip(lower=0.0)
        fund = self.cash(r, days, weights.index)
        daily = (held * r.reindex(index=days, columns=held.columns)).sum(axis=1)
        return (1.0 + (daily + idle * fund).fillna(0.0)).cumprod()

    def cash(
        self, r: pd.DataFrame, days: pd.DatetimeIndex, rebal: pd.DatetimeIndex
    ) -> pd.Series:
        """Daily return of the cash fund chosen at the last rebalance: SGOV once it trades, BIL before, none before BIL."""
        live = self.prices[CASH].notna().reindex(rebal)
        pick = pd.DataFrame(
            {"SGOV": live["SGOV"], "BIL": live["BIL"] & ~live["SGOV"]}
        ).astype(float)
        use = pick.reindex(days).ffill().shift(1).fillna(0.0)
        return (use * r.reindex(index=days, columns=CASH)[["SGOV", "BIL"]]).sum(axis=1)


def level(ret: pd.DataFrame) -> pd.DataFrame:
    """Total-return level, 1 on the session before each fund's first return."""
    px = (1.0 + ret).cumprod()
    for c in px.columns:
        first = px[c].first_valid_index()
        i = px.index.get_loc(first)
        if i > 0:
            px.iloc[i - 1, px.columns.get_loc(c)] = 1.0
    return px


def deepest_fall(v: pd.Series) -> Dict[str, Any]:
    """The deepest fall inside one month, from its start value, and how much of it was won back at the end."""
    top = v.cummax()
    depth = 1.0 - v / top
    low = depth.idxmax()
    if depth[low] <= 0:
        return {"fall": 0.0, "won_back": np.nan, "high": v.index[0], "low": v.index[0]}
    before = v.loc[:low]
    high = before[before == before.max()].index[-1]
    return {
        "fall": float(depth[low]),
        "won_back": float((v.iloc[-1] - v[low]) / (v[high] - v[low])),
        "high": high,
        "low": low,
    }


def falls_table(value: pd.Series, rebal: Iterable[pd.Timestamp]) -> pd.DataFrame:
    """One row per month of the core: the deepest fall from one rebalance to the next."""
    dates = [t for t in rebal if t in value.index]
    rows = {}
    for a, b in zip(dates[:-1], dates[1:]):
        rows[b] = {"start": a, **deepest_fall(value.loc[a:b])}
    return pd.DataFrame(rows).T.infer_objects()


def flag(
    table: pd.DataFrame, size: float = 1.0, share: float = HALF
) -> Tuple[pd.Series, pd.Series]:
    """Won-back months, and falls of the same size that were not won back."""
    big = table["fall"] >= size * NORMAL_MONTH
    won = big & (table["won_back"] >= share)
    return won, big & ~won


def sessions_of(table: pd.DataFrame, months: Iterable[pd.Timestamp], index) -> Dict:
    return {t: index[(index > table.at[t, "start"]) & (index <= t)] for t in months}


def leave_out(
    core: Core, months: Dict[pd.Timestamp, pd.DatetimeIndex]
) -> Dict[pd.Timestamp, pd.DatetimeIndex]:
    """At each rebalance, the sessions of every flagged month so far, if 126 others remain."""
    out = {}
    first = core.fund_ret.dropna(how="all").index[0]
    for t in core.rebal:
        days: List[pd.Timestamp] = []
        for m in sorted(months):
            if m > t:
                break
            days += list(months[m])
        have = len(core.sleeve_ret.loc[first:t].dropna())
        if days and have - len(days) >= LEAST:
            out[t] = pd.DatetimeIndex(days)
    return out


def own_value_months(core: Core) -> List[pd.Timestamp]:
    """The months the core with the rule flags on its own value, one rebalance after the other."""
    flagged: Dict[pd.Timestamp, pd.DatetimeIndex] = {}
    index = core.prices.index
    dates = list(core.rebal)
    weights: Dict[pd.Timestamp, pd.Series] = {}
    last: Optional[pd.Timestamp] = None
    r = core.prices.ffill().pct_change(fill_method=None).fillna(0.0)
    for t in dates:
        if last is not None:
            span = index[(index > last) & (index <= t)]
            w = weights[last]
            idle = max(0.0, 1.0 - float(w.sum()))
            fund = next((c for c in CASH if pd.notna(core.prices.at[last, c])), None)
            day = r.loc[span, w.index] @ w
            if fund is not None:
                day = day + idle * r.loc[span, fund]
            v = pd.concat([pd.Series(1.0, index=[last]), (1.0 + day).cumprod()])
            f = deepest_fall(v)
            if f["fall"] >= NORMAL_MONTH and f["won_back"] >= HALF:
                flagged[t] = span
        out = leave_out_at(core, flagged, t)
        got = core.weigh(t, out)
        if got is not None:
            weights[t], last = got["weights"], t
    return sorted(flagged)


def leave_out_at(
    core: Core, months: Dict[pd.Timestamp, pd.DatetimeIndex], t: pd.Timestamp
) -> Optional[pd.DatetimeIndex]:
    days = [d for m in sorted(months) if m <= t for d in months[m]]
    have = len(core.sleeve_ret.loc[:t].dropna())
    return pd.DatetimeIndex(days) if days and have - len(days) >= LEAST else None


# ----------------------------------------------------------------------------- everything the checks read
def replay_equals_allocator(core: Core, weights: pd.DataFrame) -> float:
    """Largest difference between this file's weights and ``allocate`` on the same rebalances."""
    from alpha_research.portfolio.allocator import AllocatorLimits, allocate

    limits = AllocatorLimits(
        vol_target=TARGET,
        max_risk_contribution=MAX_RISK,
        gross_max=GROSS_MAX,
        drawdown_tiers=((-0.10, "halve_gross"), (-0.20, "flatten_and_review")),
        sources={},
    )
    res = allocate(
        core.units,
        core.prices,
        core.rebal,
        limits,
        cov_window=WINDOW,
        min_cov_obs=LEAST,
        max_weight=MAX_WEIGHT,
        cash_instruments=CASH,
        start=weights.index[0],
    )
    if res.events:
        raise RuntimeError(f"a drawdown tier acted on the core: {res.events[:3]}")
    theirs = res.weights.reindex(index=weights.index, columns=weights.columns)
    gap = float((theirs - weights).abs().max().max())
    nav_gap = float(
        (res.nav / core.value(weights).reindex(res.nav.index) - 1).abs().max()
    )
    return max(gap, nav_gap)


def forecast_table(
    core: Core, table: pd.DataFrame, weights: pd.DataFrame, months
) -> pd.DataFrame:
    """Per month: forecasts with and without it, for the weights held before the fall, against what came."""
    index = core.prices.index
    rows = {}
    for t in months:
        w = weights.loc[table.at[t, "start"]]
        live = w.index[w.abs() > 0]
        days = index[(index > table.at[t, "start"]) & (index <= t)]
        after = core.fund_ret.loc[core.fund_ret.index > t, live] @ w[live]
        usual, without = core.forecast(w, t), core.forecast(w, t, days)
        row = {"usual": usual, "without": without}
        errs: Dict[str, List[float]] = {"usual": [], "without": []}
        for name, lo, hi in (("quarter", 0, 63), ("rest", 63, 252)):
            if len(after) < hi:
                continue
            real = float(after.iloc[lo:hi].std() * np.sqrt(252))
            row[f"real_{name}"] = real
            for k, f in (("usual", usual), ("without", without)):
                e = abs(np.log(f / real))
                row[f"err_{k}_{name}"] = e
                errs[k].append(e)
        for k in errs:
            row[f"err_{k}"] = float(np.mean(errs[k])) if errs[k] else np.nan
        rows[t] = row
    out = pd.DataFrame(rows).T
    if len(out):
        out["gain"] = out["err_usual"] - out["err_without"]
    return out


def better_cases(f: pd.DataFrame) -> Dict[str, np.ndarray]:
    """Per horizon and both together: True where the window without the month had the smaller error."""
    out = {}
    for h in ("quarter", "rest"):
        x = f[[f"err_usual_{h}", f"err_without_{h}"]].dropna()
        out[h] = (x[f"err_without_{h}"] < x[f"err_usual_{h}"]).to_numpy()
    out["both"] = np.concatenate([out["quarter"], out["rest"]])
    return out


def known(t: pd.Timestamp) -> bool:
    return str(t.to_period("M")) in KNOWN


def build_context(clock=None):
    from alpha_research.quant_data import research

    used, _ = research.check_verified(list(DATASETS))
    stop = str(CUTOFF.date())
    panel = load_etf_panel([*CORE, *CASH], clock=stop, start="2002-01-01")
    fred = load_fred(
        ["DTB3", "VIXCLS", "VXVCLS", "DGS10"], clock=stop, start="2002-01-01"
    )
    reg = load_regimes(list(REGIMES), clock=stop, start="2002-01-01")
    return assemble(panel, fred, reg, used)


def assemble(
    panel: Dict[str, pd.DataFrame], fred: pd.DataFrame, reg: pd.DataFrame, used=()
) -> SimpleNamespace:
    """The core, its months and its forecasts from the raw frames (the tests pass made-up ones)."""
    calendar = panel["ret"]["SPY"].dropna().index
    ret = panel["ret"].reindex(calendar)
    core = Core(ret)
    weights, facts = core.run()
    gap = replay_equals_allocator(core, weights)
    if gap > 1e-9:
        raise RuntimeError(f"the replay of the core is off by {gap:.2e}")
    value = core.value(weights)
    table = falls_table(value, weights.index)
    won, other = flag(table)
    rule_months = {
        "with_known": sessions_of(table, table.index[won], ret.index),
        "without_known": sessions_of(
            table, [t for t in table.index[won] if not known(t)], ret.index
        ),
    }
    ruled = {k: core.run(leave_out(core, m)) for k, m in rule_months.items()}
    ctx = SimpleNamespace(
        used=used,
        panel=panel,
        ret=ret,
        fred=fred,
        reg=reg,
        core=core,
        weights=weights,
        facts=facts,
        gap=gap,
        value=value,
        table=table,
        won=won,
        other=other,
        ruled=ruled,
    )
    ctx.f_won = forecast_table(core, table, weights, table.index[won])
    ctx.f_other = forecast_table(core, table, weights, table.index[other])
    return ctx


# ----------------------------------------------------------------------------- helpers
def _f(x, n=3):
    return None if x is None or not np.isfinite(x) else round(float(x), n)


def unknown(frame: pd.DataFrame) -> pd.DataFrame:
    """Without the months read before the plan."""
    return frame[[not known(t) for t in frame.index]]


def state_at(ctx, name: str, dates) -> pd.Series:
    s = ctx.reg[name].reindex(ctx.ret.index, method="ffill")
    return s.reindex(pd.DatetimeIndex(dates)) == 1


def fall_windows(
    ctx, inside: pd.DatetimeIndex
) -> List[Tuple[str, pd.Timestamp, int, int]]:
    """(month, first session of the month, offset of the high, length to the low) for each fall."""
    out = []
    idx = ctx.ret.index
    for t in inside:
        a, hi, lo = (ctx.table.at[t, c] for c in ("start", "high", "low"))
        i = idx.get_loc(a)
        out.append(
            (str(t.date()), a, idx.get_loc(hi) - i, idx.get_loc(lo) - idx.get_loc(hi))
        )
    return out


def window_reads(ctx) -> Dict[str, pd.DataFrame]:
    """Volume ratio and direction of the six funds over each fall, and over equal windows of the calm months."""
    idx = ctx.ret.index
    px = level(ctx.ret[SIX])
    dollars = (ctx.panel["close"][SIX] * ctx.panel["volume"][SIX]).reindex(idx)
    usual = dollars.rolling(VOL_WINDOW, min_periods=VOL_WINDOW).median()
    big = ctx.won | ctx.other
    falls = [t for t in ctx.table.index[big] if not known(t)]
    calm = [t for t in ctx.table.index[~big] if not known(t)]

    def read(i: int, length: int) -> Tuple[pd.Series, pd.Series]:
        days = slice(i + 1, i + length + 1)
        ratio = dollars.iloc[days].mean() / usual.iloc[i]
        move = px.iloc[i + length] / px.iloc[i] - 1.0
        return ratio, (move < 0).where(move.notna())

    rows = {"volume": {}, "fell": {}, "volume_calm": {}, "fell_calm": {}}
    for (name, a, offset, length), t in zip(
        fall_windows(ctx, pd.DatetimeIndex(falls)), falls
    ):
        rows["volume"][t], rows["fell"][t] = read(idx.get_loc(a) + offset, length)
        for c in calm:
            i = idx.get_loc(ctx.table.at[c, "start"]) + offset
            if i + length < len(idx) and i + length <= idx.get_loc(c):
                rows["volume_calm"][(t, c)], rows["fell_calm"][(t, c)] = read(i, length)
    return {k: pd.DataFrame(v).T.astype(float) for k, v in rows.items()}


def extra_size(ctx, which: str = "without_known") -> pd.Series:
    """Invested share with the rule minus without it, at each rebalance."""
    return (ctx.ruled[which][1]["invested"] - ctx.facts["invested"]).astype(float)


def size_after(ctx) -> pd.DataFrame:
    """Per won-back month with a full year after it: invested share before, after and over the eleven months that follow."""
    g = ctx.facts["invested"].astype(float)
    dates = list(g.index)
    rows = {}
    for t in ctx.table.index[ctx.won]:
        i = dates.index(t)
        if i + 11 >= len(dates):
            continue
        before, later = g.iloc[i - 1], g.iloc[i : i + 12]
        rows[t] = {
            "before": before,
            "after": later.iloc[0],
            "lowest": later.min(),
            "all_lower": bool((later < before).all()),
            "back_in_3": bool((later.iloc[:4] >= before).any()),
        }
    return pd.DataFrame(rows).T.infer_objects()


def clusters(dates: Iterable[pd.Timestamp]) -> List[List[pd.Timestamp]]:
    """Won-back months less than twelve months apart share a risk window and count as one."""
    out: List[List[pd.Timestamp]] = []
    for t in sorted(dates):
        m = t.year * 12 + t.month
        if out and m - (out[-1][-1].year * 12 + out[-1][-1].month) < 12:
            out[-1].append(t)
        else:
            out.append([t])
    return out


def pass_probability(n: float, d: float = PRIOR_D) -> float:
    """One-sided paired t at BH p <= 0.067 with two trials (plan §6)."""
    tc = stats.t.isf(P_LINE / N_TRIALS, df=n - 1)
    return float(stats.nct.sf(tc, df=n - 1, nc=d * np.sqrt(n)))


# ----------------------------------------------------------------------------- chain rows (plan §2)
@eda_check(
    link="who",
    implication="Holders rush to sell what the book holds: dollar volume is high from the book's high to its low",
    refuted_if="mean ratio under 1.1 for three or more of the six",
)
def who_trade_in_falls(ctx):
    r = window_reads(ctx)
    ratio, calm = r["volume"].mean(), r["volume_calm"].mean()
    high, flat = int((ratio >= 1.3).sum()), int((ratio < 1.1).sum())
    return Outcome(
        "holds" if high >= 4 else ("refuted" if flat >= 3 else "undecided"),
        {
            "falls": int(len(r["volume"])),
            "ratio": {t: _f(ratio[t], 2) for t in SIX},
            "ratio_median": {t: _f(r["volume"][t].median(), 2) for t in SIX},
            "calm_months_ratio": {t: _f(calm[t], 2) for t in SIX},
            "funds_at_1.3_or_more": high,
        },
        "weak evidence: every sale has a buyer, so volume shows hurry, not direction",
    )


@eda_check(
    link="pressure",
    implication="A balanced book falls this much only when most of it falls together",
    refuted_if="under 4 of 6 on average",
)
def pressure_falls_are_broad(ctx):
    r = window_reads(ctx)
    n, calm = r["fell"].mean(axis=1) * 6, r["fell_calm"].mean(axis=1) * 6
    return Outcome(
        "holds" if n.mean() >= 4.5 else ("refuted" if n.mean() < 4 else "undecided"),
        {
            "falls": int(len(n)),
            "fell_of_six": _f(n.mean(), 2),
            "fell_of_six_calm_months": _f(calm.mean(), 2),
            "by_fund": {t: _f(r["fell"][t].mean(), 2) for t in SIX},
            "months_with_fewer_than_six_listed": int(
                r["fell"].isna().any(axis=1).sum()
            ),
        },
        "share of the listed funds that fell from the core's high to its low, times six",
    )


@eda_check(
    link="trace",
    implication="The window cuts the book and keeps it small for a year",
    refuted_if="back to the old share within three rebalances in half the cases or more",
)
def trace_cut_lasts(ctx):
    d = size_after(ctx)
    d = d[[not known(t) for t in d.index]]
    lower, back = float(d["all_lower"].mean()), float(d["back_in_3"].mean())
    return Outcome(
        "refuted" if back >= 0.5 else ("holds" if lower > 0.5 else "undecided"),
        {
            "cases": int(len(d)),
            "lower_all_year_share": _f(lower, 2),
            "back_within_three_share": _f(back, 2),
            "mean_invested_before": _f(d["before"].mean()),
            "mean_invested_after": _f(d["after"].mean()),
        },
        "weights only; month by month in data/months.csv",
    )


@eda_check(
    link="trace",
    implication="Once half is won back, leaving the month out forecasts risk better; before that, it forecasts worse",
    refuted_if="won-back months: no smaller error in half the cases or more",
)
def trace_better_forecast(ctx):
    a, b = (unknown(x).dropna(subset=["err_usual"]) for x in (ctx.f_won, ctx.f_other))
    won, rest = better_cases(a), better_cases(b)
    share, other = float(won["both"].mean()), float(rest["both"].mean())
    if share <= 0.5:
        status = "refuted"
    else:
        status = "holds" if share >= 2 / 3 and other <= 0.5 else "undecided"
    both = pd.concat([ctx.f_won, ctx.f_other]).sort_index()
    keys = ("usual", "without", "real_quarter", "real_rest")
    runs = {
        str(t.date()): {k: _f(x[k] * 100, 2) for k in keys}
        for t, x in both.iterrows()
        if known(t)
    }
    return Outcome(
        status,
        {
            "won_back_months": int(len(a)),
            "cases": int(len(won["both"])),
            "better_without_share": _f(share, 2),
            "by_horizon": {h: _f(won[h].mean(), 2) for h in ("quarter", "rest")},
            "mean_error_usual": _f(a["err_usual"].mean()),
            "mean_error_without": _f(a["err_without"].mean()),
            "other_falls": int(len(b)),
            "other_cases": int(len(rest["both"])),
            "other_better_without_share": _f(other, 2),
            "other_by_horizon": {h: _f(rest[h].mean(), 2) for h in ("quarter", "rest")},
            "other_mean_error_usual": _f(b["err_usual"].mean()),
            "other_mean_error_without": _f(b["err_without"].mean()),
            "known_runs_vol_pct": runs,
        },
        "volatility only; the weights held before the fall, kept fixed",
    )


def cash_return(ctx) -> pd.Series:
    """The T-bill rate per session on every trading day of the panel.

    The FRED frame holds several series, so a day on which only another one has a value is a hole in this one. Those
    holes are dropped before the last known rate is carried forward; otherwise cash would earn nothing on such a day.
    """
    rate = ctx.fred["DTB3"].dropna().reindex(ctx.ret.index, method="ffill")
    return rate / 100 / 252


@eda_check(
    link="returns",
    implication="The extra size is worth having: at least 5 bp of the book a year without the known runs",
    refuted_if="under 5 bp a year",
)
def returns_at_stake(ctx):
    cash = cash_return(ctx)
    daily = ctx.value.pct_change().dropna()
    held = (
        ctx.facts["invested"]
        .astype(float)
        .reindex(daily.index, method="ffill")
        .shift(1)
    )
    per_unit = float((daily - cash.reindex(daily.index)).mean() * 252 / held.mean())
    out = {}
    for k in ("without_known", "with_known"):
        x = extra_size(ctx, k)
        out[k] = {
            "extra_invested_mean": _f(x.mean(), 4),
            "bp_a_year": _f(x.mean() * per_unit * 1e4, 1),
            "rebalances_changed": int((x.abs() > 1e-6).sum()),
        }
    bp = out["without_known"]["bp_a_year"]
    return Outcome(
        "holds" if bp >= AT_STAKE_BP else "refuted",
        {
            "bp_a_year": bp,
            "core_excess_return_per_unit_invested_a_year": _f(per_unit, 4),
            **out,
        },
        "the ordinary premium times the extra size, averaged over all months; no return after a flagged month is read",
    )


# ----------------------------------------------------------------------------- failure rows
def _inside(ctx, state: pd.Series) -> Tuple[str, Dict[str, Any]]:
    a = unknown(ctx.f_won).dropna(subset=["gain"])
    s = state.reindex(a.index)
    i, o = (
        a.loc[s.fillna(False).astype(bool), "gain"],
        a.loc[~s.fillna(False).astype(bool), "gain"],
    )
    status = (
        "undecided"
        if min(len(i), len(o)) < 3
        else ("holds" if i.mean() < o.mean() else "refuted")
    )
    return status, {
        "months_inside": int(len(i)),
        "months_outside": int(len(o)),
        "gain_inside": _f(i.mean()),
        "gain_outside": _f(o.mean()),
    }


@eda_check(
    link="failure:equity_bear",
    implication="In a bear market the rebound is a pause and the run starts again",
    refuted_if="- (reported)",
)
def fail_pause(ctx):
    a = unknown(ctx.f_won).dropna(subset=["real_quarter"])
    status, n = _inside(ctx, state_at(ctx, "equity_bear", ctx.f_won.index))
    n["next_quarter_wilder_than_usual_window"] = int(
        (a["real_quarter"] > a["usual"]).sum()
    )
    n["next_quarter_read"] = int(len(a))
    return Outcome(status, n, "volatility only")


@eda_check(
    link="failure:rates_rising",
    implication="A fall on rising yields goes on after a short rebound",
    refuted_if="- (reported)",
)
def fail_rate_shock(ctx):
    return Outcome(*_inside(ctx, state_at(ctx, "rates_rising", ctx.f_won.index)))


@eda_check(
    link="failure:high_vol",
    implication="Prices came back but the daily moves did not shrink (VIX above 25 at the rebalance)",
    refuted_if="- (reported)",
)
def fail_vol_stays(ctx):
    return Outcome(*_inside(ctx, state_at(ctx, "high_vol", ctx.f_won.index)))


@eda_check(
    link="failure:stock_bond_corr_positive",
    implication="Stocks and bonds fall together afterwards, so nothing in the core cushions the rest",
    refuted_if="- (reported)",
)
def fail_no_hedge(ctx):
    return Outcome(
        *_inside(ctx, state_at(ctx, "stock_bond_corr_positive", ctx.f_won.index))
    )


# ----------------------------------------------------------------------------- points to settle
@eda_check(
    link="failure:coverage",
    implication="The inputs cover the window",
    refuted_if="- (reported)",
)
def coverage(ctx):
    return Outcome(
        "holds",
        {
            "first_return": {
                t: str(ctx.ret[t].first_valid_index().date()) for t in ctx.ret
            },
            "fred_first": {
                s: str(ctx.fred[s].first_valid_index().date()) for s in ctx.fred
            },
            "last_session": str(ctx.ret.index[-1].date()),
            "first_rebalance": str(ctx.weights.index[0].date()),
            "months": int(len(ctx.table)),
            "replay_gap": float(f"{ctx.gap:.1e}"),
        },
        "the core equals the repaired allocator's on every rebalance",
    )


@eda_check(
    link="failure:month_list",
    implication="Which months the rule touches",
    refuted_if="- (reported)",
)
def month_list(ctx):
    own = {str(t.to_period("M")) for t in own_value_months(ctx.core)}
    mine = {str(t.to_period("M")) for t in ctx.table.index[ctx.won]}
    rest = [str(t.to_period("M")) for t in ctx.table.index[ctx.other]]
    return Outcome(
        "holds",
        {
            "months": int(len(ctx.table)),
            "won_back": int(ctx.won.sum()),
            "not_won_back": int(ctx.other.sum()),
            "won_back_months": " ".join(sorted(mine)),
            "not_won_back_months": " ".join(rest),
            "flagged_on_the_rules_own_value": len(own),
            "only_there": " ".join(sorted(own - mine)) or "none",
            "only_here": " ".join(sorted(mine - own)) or "none",
        },
        "nothing after the rebalance is read; each month's facts in data/months.csv",
    )


@eda_check(
    link="failure:definition_sensitivity",
    implication="The count does not hang on the two round numbers",
    refuted_if="- (reported)",
)
def definition_sensitivity(ctx):
    out = {}
    for size in (0.75, 1.0, 1.5):
        for share, word in ((1 / 3, "third"), (0.5, "half"), (2 / 3, "two_thirds")):
            won, _ = flag(ctx.table, size, share)
            out[f"{size:g}_months_{word}"] = int(
                sum(not known(t) for t in ctx.table.index[won])
            )
    return Outcome("holds", out, "the rule stays at 1 and a half; known runs left out")


@eda_check(
    link="failure:realised_above_target",
    implication="Leaving months out makes the book riskier than meant",
    refuted_if="- (reported)",
)
def realised_above_target(ctx):
    def vol(w: pd.DataFrame) -> float:
        return float(ctx.core.value(w).pct_change().std() * np.sqrt(252))

    usual, ruled = vol(ctx.weights), vol(ctx.ruled["with_known"][0])
    return Outcome(
        "holds" if ruled > 0.023 else "refuted",
        {
            "target": TARGET,
            "usual_window": _f(usual, 4),
            "with_the_rule": _f(ruled, 4),
            "with_the_rule_known_runs_left_in": _f(
                vol(ctx.ruled["without_known"][0]), 4
            ),
        },
        "above 2.3% would mean the rule buys its size with more risk; volatility only",
    )


@eda_check(
    link="failure:limits_bind",
    implication="The risk limits stop the rule",
    refuted_if="- (reported)",
)
def limits_bind(ctx):
    a, b = ctx.facts, ctx.ruled["with_known"][1]
    gross = int((b["gross_binds"] & ~a["gross_binds"]).sum())
    cap = int((b["cap_binds"] & ~a["cap_binds"]).sum())
    return Outcome(
        "holds" if gross + cap else "refuted",
        {
            "rebalances": int(len(a)),
            "gross_binds_usual": int(a["gross_binds"].sum()),
            "gross_binds_only_with_rule": gross,
            "cap_binds_usual": int(a["cap_binds"].sum()),
            "cap_binds_only_with_rule": cap,
        },
    )


@eda_check(
    link="failure:power_measured",
    implication="Pass probability at the unit of analysis (won-back months, those under a year apart as one)",
    refuted_if="under 0.10",
)
def power_measured(ctx):
    x = extra_size(ctx)
    dates = list(x.index)
    groups = clusters([t for t in ctx.table.index[ctx.won] if not known(t)])
    sizes = []
    for c in groups:
        i, j = dates.index(c[0]), min(dates.index(c[-1]) + 11, len(dates) - 1)
        sizes.append(float(x.iloc[i : j + 1].sum()))
    s = np.array(sizes)
    eff = float(s.sum() ** 2 / (s**2).sum())
    n = len(groups)
    p_eff = pass_probability(max(eff, 2.0))
    return Outcome(
        "holds" if p_eff >= POWER_LINE else "refuted",
        {
            "won_back_months": int(sum(len(c) for c in groups)),
            "independent_groups": n,
            "effective_number": _f(eff, 1),
            "pass_probability": _f(p_eff),
            "pass_probability_if_all_groups_were_equal": _f(pass_probability(n)),
            "groups": [
                f"{c[0]:%Y-%m}" + (f" to {c[-1]:%Y-%m}" if len(c) > 1 else "")
                for c in groups
            ],
            "extra_size_sum": [_f(v, 2) for v in sizes],
            "prior_d": PRIOR_D,
            "n_trials": N_TRIALS,
        },
        "the plan's table gives 0.071 at five and 0.105 at ten",
    )


# ----------------------------------------------------------------------------- P1, P4, P8
def panels(ctx) -> Dict[str, Any]:
    from alpha_research.signals.bundle import load_bundle
    from alpha_research.signals.library.stress import rv_stress
    from alpha_research.signals.spec import SignalInput

    t = ctx.table
    b = load_bundle(
        [SignalInput(kind="etf_bars", ids=["SPY"])],
        research_clock=CUTOFF,
        start="1993-01-01",
    )
    stress = rv_stress(
        b, {"symbol": "SPY", "window": 21, "q": 0.975, "min_periods": 252}
    )["RV_STRESS"]
    curve = (ctx.fred["VIXCLS"] / ctx.fred["VXVCLS"]).dropna()
    idx = ctx.ret.index
    states = {
        "vol_spike": ctx.reg["vol_spike"].reindex(idx, method="ffill") == 1,
        "vix_curve_inverted": curve.reindex(idx, method="ffill") > 1,
        "rv_stress": stress.reindex(idx, method="ffill") > 1,
    }
    groups = {
        "won_back": [m for m in t.index[ctx.won] if not known(m)],
        "not_won_back": [m for m in t.index[ctx.other] if not known(m)],
        "all_months": list(t.index),
    }

    def touched(s: pd.Series, m: pd.Timestamp) -> bool:
        return bool(s[(s.index > t.at[m, "start"]) & (s.index <= m)].any())

    overlap = {
        name: {
            g: {
                "in_the_month": _f(np.mean([touched(s, m) for m in ms]), 2),
                "at_the_rebalance": _f(np.mean([bool(s.loc[m]) for m in ms]), 2),
            }
            for g, ms in groups.items()
        }
        for name, s in states.items()
    }
    sigma = ctx.core.fund_ret[SLOW_BONDS].rolling(VOL_WINDOW).std()
    calm = (sigma / sigma.cummax()).reindex(ctx.weights.index)
    slow = ctx.weights.copy()
    slow[SLOW_BONDS] = slow[SLOW_BONDS] * calm
    g, h = ctx.weights.abs().sum(axis=1), slow.abs().sum(axis=1)
    dates = list(g.index)
    cut = []
    for m in t.index[ctx.won]:
        i = dates.index(m)
        cut.append(
            {
                "month": str(m.to_period("M")),
                "cut": _f(1 - g.iloc[i] / g.iloc[i - 1]),
                "cut_with_idea_090": _f(1 - h.iloc[i] / h.iloc[i - 1]),
            }
        )
    fell = t["fall"].astype(float)
    me = ctx.reg.reindex(idx, method="ffill").reindex(t.index)
    return {
        "P1": {
            "fall_pct_quantiles": {
                str(q): _f(fell.quantile(q) * 100, 2)
                for q in (0.1, 0.25, 0.5, 0.75, 0.9, 1.0)
            },
            "months_with_a_normal_fall_share": _f((fell >= NORMAL_MONTH).mean(), 2),
            "won_back_share_of_those": _f(
                ctx.won.sum() / (ctx.won.sum() + ctx.other.sum()), 2
            ),
            "won_back_quantiles_when_it_fell": {
                str(q): _f(
                    t.loc[fell >= NORMAL_MONTH, "won_back"].astype(float).quantile(q), 2
                )
                for q in (0.25, 0.5, 0.75)
            },
            "invested_quantiles": {
                str(q): _f(ctx.facts["invested"].astype(float).quantile(q), 2)
                for q in (0.05, 0.25, 0.5, 0.75, 0.95)
            },
            "unscaled_vol_quantiles": {
                str(q): _f(ctx.facts["unscaled_vol"].astype(float).quantile(q), 3)
                for q in (0.05, 0.5, 0.95)
            },
        },
        "P4": {
            "won_back_by_year": {
                str(k): int(v) for k, v in ctx.won.groupby(t.index.year).sum().items()
            },
            "not_won_back_by_year": {
                str(k): int(v) for k, v in ctx.other.groupby(t.index.year).sum().items()
            },
            "by_state": {
                n: {
                    "share_of_all_months": _f((me[n] == 1).mean(), 2),
                    "share_of_won_back": _f((me.loc[ctx.won, n] == 1).mean(), 2),
                    "share_of_not_won_back": _f((me.loc[ctx.other, n] == 1).mean(), 2),
                }
                for n in REGIMES
            },
        },
        "P8": {"overlap": overlap, "cut_with_idea_090_sizing": cut},
    }


def months(ctx) -> pd.DataFrame:
    """Every fall of at least a normal month: the fall, how broad it was, the states, and the size after it."""
    broad = window_reads(ctx)["fell"].mean(axis=1) * 6
    after = size_after(ctx).rename(
        columns={
            "before": "invested_before",
            "after": "invested_after",
            "lowest": "lowest_in_the_year",
            "all_lower": "smaller_all_year",
            "back_in_3": "back_within_three",
        }
    )
    rows = {}
    for t in ctx.table.index[ctx.won | ctx.other]:
        x = ctx.table.loc[t]
        rows[str(t.to_period("M"))] = {
            "rebalance": str(t.date()),
            "kind": "won back" if ctx.won[t] else "not won back",
            "read_before_the_plan": known(t),
            "fall_pct": _f(x["fall"] * 100, 2),
            "won_back": _f(x["won_back"], 2),
            "high": str(x["high"].date()),
            "low": str(x["low"].date()),
            "fell_of_six": _f(broad.get(t, np.nan), 1),
            "states": " ".join(
                n for n in REGIMES if bool(state_at(ctx, n, [t]).iloc[0])
            ),
            **(
                {k: after.at[t, k] for k in after.columns}
                if t in after.index
                else {k: None for k in after.columns}
            ),
        }
    return pd.DataFrame(rows).T


def saved_series(ctx) -> pd.DataFrame:
    """What the charts draw: size and flags per rebalance. No return of the core with the rule."""
    out = pd.DataFrame(
        {
            "invested_usual": ctx.facts["invested"].astype(float),
            "invested_with_rule": ctx.ruled["with_known"][1]["invested"].astype(float),
            "invested_with_rule_known_runs_left_in": ctx.ruled["without_known"][1][
                "invested"
            ].astype(float),
        }
    )
    out["fall"] = ctx.table["fall"].astype(float)
    out["won_back"] = ctx.table["won_back"].astype(float)
    out["kind"] = np.where(
        ctx.won, "won back", np.where(ctx.other, "not won back", "")
    )[[ctx.table.index.get_loc(t) if t in ctx.table.index else -1 for t in out.index]]
    out.loc[~out.index.isin(ctx.table.index), "kind"] = ""
    return out


def write_panels(ctx, data: Path) -> Dict[str, Any]:
    """P1, P4 and P8, the size per rebalance, the forecasts and the month list, as files."""
    data.mkdir(parents=True, exist_ok=True)
    res = panels(ctx)
    (data / "panels.json").write_text(json.dumps(res, indent=1, default=str) + "\n")
    saved_series(ctx).round(5).to_csv(data / "size.csv", index_label="rebalance")
    both = pd.concat(
        {"won back": ctx.f_won, "not won back": ctx.f_other}, names=["kind", "month"]
    )
    both.astype(float).round(5).to_csv(data / "forecasts.csv")
    months(ctx).to_csv(data / "months.csv", index_label="month")
    return res


if __name__ == "__main__" and len(sys.argv) > 1:
    if sys.argv[1] == "panels":
        print(
            json.dumps(
                write_panels(build_context(), HERE / "data"), indent=1, default=str
            )
        )
