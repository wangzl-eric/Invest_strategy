# 2026-12-13: written by researcher event-flows (goal G119) on the plan of 01ca9575 and 46418b01, before any data run.
"""IDEA-092 EDA: one @eda_check per row of eda_plan.md §2, the points the card must settle, and the power read of §6.

    PYTHONPATH=. python -m knowledge.shared.eda run knowledge/studies/2026-12-13_eda_real_yield_gate [--only <names>]
    PYTHONPATH=. python knowledge/studies/2026-12-13_eda_real_yield_gate/checks.py panels   # P1, P4, P8

Definitions are those of plan §5 and §9. The descriptive rows read yields, volatility, futures positions and weights, never
what bonds earned after an alarm. Those returns are read in the two counted looks only (``run_look``, training period,
DX52); a look runs once and is read back from ``p7_looks.json`` afterwards.

Inputs load on first use, so the first group of checks never opens Treasury data before 2003 (plan §9, point 2). The
saved stages of the two recorded books are read from the main checkout (git-ignored, found through ``core.paths``).
"""

from __future__ import annotations

import json
import sys
from functools import cached_property
from pathlib import Path
from types import SimpleNamespace
from typing import Dict, List, Optional, Sequence

import numpy as np
import pandas as pd
from scipy import stats

from alpha_research.quant_data import research
from core.paths import shared_path
from knowledge.shared.eda import panels
from knowledge.shared.eda.checks import Outcome, eda_check
from knowledge.shared.eda.data import (
    cut,
    cutoff,
    load_etf_panel,
    load_regimes,
    train_end,
)
from knowledge.shared.eda.predictive import LOOKS_FILE, Look, declared_looks, run_look

HERE = Path(__file__).resolve().parent
PLAN, DATA = HERE / "eda_plan.md", HERE / "data"
STUDIES = HERE.parent
CARD, FAMILY, TIER = "IDEA-092", "ts_momentum", "novel"
CUTOFF, TRAIN = cutoff(), train_end()
OLD_END = pd.Timestamp("2002-12-31")
#: The commit that froze goal G127's design (pushed 2026-12-13 11:03 SGT). Until it was filled in, Treasury data before
#: 2003 stayed closed (plan §9.2).
G127_DESIGN = "86e0398e878c7ffcae633c124042e2c2405671de"

# the gate (plan §5)
WINDOW, YEAR, LEAST = 21, 252, 200
SEED, DRAWS, MIN_SHIFT = 20261213, 2000, 63

# the books
SLEEVES = {
    "rates": ["SHY", "IEF", "TLT"],
    "inflation": ["TIP"],
    "credit": ["LQD", "HYG", "EMB"],
}
SEVEN = [t for names in SLEEVES.values() for t in names]
CORE = "data/signal_runs/cond_thresh_disp_gate_track_a_rp"
GATED = "data/backtest_runs/d8cba4eb/stages/05_portfolio/effective_weights.parquet"
TREND_SPEC = (
    HERE.parents[2]
    / "alpha_research/research/conditions/cond_trend_gate_equity_rp/condition.yaml"
)
#: the review's three stretches inside the training period; the second look has no score there (plan §4)
KNOWN = (
    ("2013-04-19", "2013-07-12"),
    ("2017-12-29", "2018-03-02"),
    ("2021-01-25", "2021-04-16"),
)
COST_1X, COST_3X = 0.0002, 0.0006  # one way

# inputs of the descriptive rows
JUMPS = STUDIES / "2026-12-13_rate_shock_episodes/data/shocks.csv"
BOND_VOL = STUDIES / "2026-12-08_eda_idea080_treasury_vrp/data/daily_vol.csv"
#: CFTC market code -> (name, fixed duration in years). All five contracts have a face value of 100,000 dollars.
#: sessions after an alarm at which the path is shown
HORIZONS = (5, 10, 21, 42, 63)
CONTRACTS = {
    "044601": ("5-year", 4.0),
    "043602": ("10-year", 6.0),
    "043607": ("ultra 10-year", 8.5),
    "020601": ("bond", 12.0),
    "020604": ("ultra bond", 17.0),
}
PROXIES = ["rates_falling", "vol_spike", "qe_expanding", "hiking_cycle"]

# the prior and the pass line (plan §6)
PRIOR_IR, PRIOR_PRECISION, OLD_YEARS, TEST_YEARS = 0.15, 69.4, 40.0, 13.6
PASS_T = float(stats.norm.isf(0.067 / 3))


# --------------------------------------------------------------------------------------------- the gate
def normal_move(y: pd.Series, window: int = WINDOW) -> pd.Series:
    """One standard deviation of a ``window``-session move, from the last 252 daily changes of the yield."""
    return y.diff().rolling(YEAR, min_periods=LEAST).std() * np.sqrt(window)


def gate(y: pd.Series, window: int = WINDOW, multiple: float = 1.0) -> pd.Series:
    """1 while the bond sleeves are in cash, 0 while they are held, NaN before the first row with a year of changes.

    ``y`` is the yield each row shows. Out from the first row whose rise over ``window`` sessions is above the normal
    move; in again from the first row whose rise is zero or less.
    """
    rise = (y - y.shift(window)).to_numpy()
    limit = (multiple * normal_move(y, window)).to_numpy()
    out, state = np.full(len(y), np.nan), 0.0
    for i in np.flatnonzero(y.diff().notna().cumsum().to_numpy() >= YEAR):
        if state == 0.0 and rise[i] > limit[i]:
            state = 1.0
        elif state == 1.0 and rise[i] <= 0:
            state = 0.0
        out[i] = state
    return pd.Series(out, index=y.index)


def round_trips(out: pd.Series) -> pd.DataFrame:
    """One row per out spell: the alarm, the first row back in (NaT while open), sessions out, and both positions."""
    edge = np.diff(np.r_[False, out.eq(1.0).to_numpy(), False].astype(int))
    start, stop = np.flatnonzero(edge == 1), np.flatnonzero(edge == -1)
    back = [out.index[j] if j < len(out) else pd.NaT for j in stop]
    return pd.DataFrame(
        {
            "alarm": out.index[start],
            "back": pd.to_datetime(back),
            "sessions": stop - start,
            "a": start,
            "b": stop,
        }
    )


def visible(series: pd.Series, calendar: pd.DatetimeIndex) -> pd.Series:
    """The last value published on or before each date; ``series`` is keyed by its availability date.

    The union keeps a Friday value, which becomes available on a Saturday; reindexing first would drop it.
    """
    s = series.dropna()
    return s.reindex(s.index.union(calendar)).ffill().reindex(calendar)


# --------------------------------------------------------------------------------------------- returns
def par_price(y, coupon, years):
    """Price per 1 of face of a bond with a semiannual coupon, ``years`` to run, at yield ``y`` (plan §9, point 4)."""
    q = (1 + y / 2) ** (-2 * years)
    return coupon / y * (1 - q) + q


def treasury_excess(yields: pd.Series, bills: pd.Series) -> pd.Series:
    """Daily return over cash of a ten-year par bond bought at the last yield and valued at the new one.

    ``yields`` and ``bills`` (a bank discount) are in percent, keyed by the day they describe. Cash is the bill of the
    day before.
    """
    y = yields.dropna() / 100
    years = y.index.to_series().diff().dt.days / 365
    before = y.shift(1)
    bond = par_price(y, before, 10 - years) - 1 + before * years
    d = (visible(bills, y.index) / 100).shift(1)
    return (bond - 365 * d / (360 - 91 * d) * years).rename("excess")


def constant_risk(excess: pd.Series) -> pd.DataFrame:
    """The multiple known at row t that brings the bond to 10% volatility, and the excess return earned with it."""
    scale = 0.10 / (excess.rolling(63).std().shift(1) * np.sqrt(YEAR))
    return pd.DataFrame({"scale": scale, "excess": excess * scale.shift(1)})


# --------------------------------------------------------------------------------------------- the three readings
def next_return(
    out: pd.Series, ret: pd.Series, counted: Optional[pd.Series] = None
) -> pd.Series:
    """The return each row's decision earns, blank on rows that do not count."""
    nxt = ret.reindex(out.index).shift(-1)
    return (
        nxt if counted is None else nxt.where(counted.reindex(out.index).astype(bool))
    )


def placebo(out: pd.Series, nxt: pd.Series) -> Dict[str, float]:
    """The slope (mean return while in minus mean return while out) against the same states shifted in a circle."""
    state, r = out.to_numpy() == 1.0, nxt.to_numpy()
    use, n = np.isfinite(r), len(r)

    def slope(s: np.ndarray) -> float:
        return float(r[use & ~s].mean() - r[use & s].mean())

    actual = slope(state)
    shifts = np.random.default_rng(SEED).integers(
        MIN_SHIFT, n - MIN_SHIFT, DRAWS, endpoint=True
    )
    drawn = np.array([slope(np.roll(state, k)) for k in shifts])
    return {
        "slope": actual,
        "p": float((drawn >= actual).mean()),
        "shifted_mean": float(drawn.mean()),
        "shifted_sd": float(drawn.std(ddof=1)),
    }


def payoffs(out: pd.Series, nxt: pd.Series) -> pd.Series:
    """Per round trip: minus the compounded excess return of what was sold. NaN where no row of the trip counts."""
    trips, r = round_trips(out), nxt.to_numpy()
    got = []
    for a, b in zip(trips.a, trips.b):
        part = r[a:b][np.isfinite(r[a:b])]
        got.append(-(np.prod(1 + part) - 1) if len(part) else np.nan)
    return pd.Series(got, index=trips.index, dtype=float)


def mean_test(x: pd.Series) -> Dict[str, float]:
    """Mean over its standard error, and the one-sided p from Student's t."""
    x = pd.Series(x).dropna()
    n, sd = len(x), x.std(ddof=1)
    t = float(x.mean() / (sd / np.sqrt(n))) if n > 2 and sd > 0 else np.nan
    return {
        "n": n,
        "mean": float(x.mean()),
        "median": float(x.median()),
        "share_positive": float((x > 0).mean()),
        "t": t,
        "p": float(stats.t.sf(t, n - 1)) if np.isfinite(t) else np.nan,
    }


def information_ratio(out: pd.Series, nxt: pd.Series) -> Dict[str, float]:
    """Gated over ungated at matched volatility (plan §9, point 8); what the recorded Sharpe test reads."""
    r = nxt.dropna()
    held = r * (1 - out.reindex(r.index))
    diff = held / held.std() - r / r.std()
    ratio = float(diff.mean() / diff.std() * np.sqrt(YEAR))
    return {
        "ratio": ratio,
        "years": len(r) / YEAR,
        "t": ratio * float(np.sqrt(len(r) / YEAR)),
        "sharpe_held": float(r.mean() / r.std() * np.sqrt(YEAR)),
        "sharpe_gated": float(held.mean() / held.std() * np.sqrt(YEAR)),
    }


def pass_probability(ratio: float, years: float = TEST_YEARS) -> float:
    return float(stats.norm.cdf(ratio * np.sqrt(years) - PASS_T))


# --------------------------------------------------------------------------------------------- inputs
def _pivot(frame: pd.DataFrame, by: str) -> pd.DataFrame:
    return frame.pivot(index=by, columns="id", values="value")


def _stages() -> Path:
    return next(p for p in sorted(shared_path(CORE).iterdir()) if p.is_dir()) / "stages"


def core_bonds(bills: pd.Series) -> pd.DataFrame:
    """Weight and daily profit over cash of the seven bond ETFs in the recorded plain core, in shares of the book.

    A weight decided at a close is in force from the next open, as the review engine holds it: yesterday's weight earns
    the overnight gap, today's weight earns open to close.
    """
    folder = _stages()

    def read(name: str) -> pd.DataFrame:
        return pd.read_parquet(folder / name)[SEVEN]

    target = read("03_scores/weights_ungated.parquet").dropna(how="all")
    total = read("01_data/etf_bars.tr_index.parquet")
    opens = (
        read("01_data/etf_bars.open.parquet")
        * total
        / read("01_data/etf_bars.close.parquet")
    )
    held = target.reindex(total.index).ffill().shift(1)
    profit = (held.shift(1) * (opens / total.shift(1) - 1)).fillna(0) + (
        held * (total / opens - 1)
    ).fillna(0)
    weight = held.sum(axis=1, min_count=1)
    cash = visible(bills, total.index) / 100 / YEAR
    frame = held.add_prefix("w_").join(
        profit.sub(held.mul(cash, axis=0)).add_prefix("p_")
    )
    frame["weight"], frame["excess"] = weight, profit.sum(axis=1) - weight * cash
    return frame.loc[target.index[0] :]


class Context:
    """Every input, loaded on first use."""

    # ------------------------------------------------------------------ 2003 and later
    @cached_property
    def etf(self) -> Dict[str, pd.DataFrame]:
        panel = load_etf_panel([*SEVEN, "SPY", "MBB"], start="2003-01-01")
        days = panel["ret"]["SPY"].dropna().index
        return {k: v.reindex(days) for k, v in panel.items()}

    @cached_property
    def sessions(self) -> pd.DatetimeIndex:
        return self.etf["ret"].index

    @cached_property
    def _fred(self) -> pd.DataFrame:
        series = ["DGS10", "DFII10", "DGS2", "DTB3", "VIXCLS", "VXVCLS"]
        return research.load(
            "fred", series, "2003-01-01", CUTOFF, research_clock=CUTOFF
        )

    @cached_property
    def dated(self) -> pd.DataFrame:
        """Values on the day they describe."""
        return _pivot(self._fred, "reference_date")

    @cached_property
    def shown(self) -> pd.DataFrame:
        """What each SPY session shows at its close."""
        known = _pivot(self._fred, "date")
        return pd.DataFrame({c: visible(known[c], self.sessions) for c in known})

    @cached_property
    def out(self) -> pd.Series:
        return gate(self.shown["DFII10"]).dropna()

    @cached_property
    def trips(self) -> pd.DataFrame:
        return round_trips(self.out)

    @cached_property
    def out_nominal(self) -> pd.Series:
        return gate(self.shown["DGS10"]).dropna()

    @cached_property
    def regimes(self) -> pd.DataFrame:
        return load_regimes([*PROXIES, "rates_rising"], start="2003-01-01").reindex(
            self.sessions
        )

    @cached_property
    def core(self) -> pd.DataFrame:
        return core_bonds(_pivot(self._fred, "date")["DTB3"])

    @cached_property
    def gated_weights(self) -> pd.DataFrame:
        return pd.read_parquet(shared_path(GATED))[SEVEN]

    @cached_property
    def positions(self) -> pd.DataFrame:
        from alpha_research.quant_data.pipelines.ingest_cftc_cot import load_cot

        raw = load_cot("financial")
        raw = raw[raw.market_code.isin(CONTRACTS) & (raw.report_date <= CUTOFF)]
        return raw.assign(
            years=raw.market_code.map({k: v[1] for k, v in CONTRACTS.items()})
        )

    @cached_property
    def jumps(self) -> pd.DataFrame:
        table = pd.read_csv(JUMPS, parse_dates=["low", "high"])
        return table.dropna(subset=["gated"]).reset_index(drop=True)

    @cached_property
    def bond_vol(self) -> pd.Series:
        frame = pd.read_csv(BOND_VOL, parse_dates=["date"])
        return frame[frame.status == "ok"].set_index("date")["iv"] * 100

    # ------------------------------------------------------------------ the Treasury history before 2003
    @cached_property
    def old(self) -> SimpleNamespace:
        """1962 to 2002 on the days with a 10-year yield; row t shows the yield of the day before."""
        if not G127_DESIGN:
            raise RuntimeError(
                "Treasury data before 2003 waits for the design commit of goal G127 (plan §9, point 2)"
            )
        raw = research.load(
            "fred",
            ["DGS10", "DTB3", "DGS2", "DFF"],
            "1962-01-01",
            OLD_END,
            research_clock=OLD_END,
        )
        dated, known = _pivot(raw, "reference_date"), _pivot(raw, "date")
        yields = dated["DGS10"].dropna()
        days, shown = yields.index, yields.shift(1)
        excess = treasury_excess(yields, dated["DTB3"])
        risk = constant_risk(excess)
        funds = visible(known["DFF"], days)
        falling = shown - shown.shift(63)
        out = gate(shown).dropna()
        return SimpleNamespace(
            yields=yields,
            shown=shown,
            two=visible(known["DGS2"], days),
            excess=excess,
            scale=risk["scale"],
            risk_excess=risk["excess"],
            out=out,
            trips=round_trips(out),
            regimes=pd.DataFrame(
                {
                    "rates_falling": (falling < -0.5)
                    .astype(float)
                    .where(falling.notna()),
                    "hiking_cycle": ((funds - funds.shift(126)) > 0.75)
                    .astype(float)
                    .where(funds.shift(126).notna()),
                }
            ),
        )


def build_context(clock=None) -> Context:
    if clock is not None and pd.Timestamp(clock) != CUTOFF:
        raise ValueError(
            "this EDA reads to the exploratory cutoff; a look stops at the training end by itself"
        )
    return Context()


# --------------------------------------------------------------------------------------------- helpers
def _f(x, n: int = 2):
    return None if x is None or not np.isfinite(float(x)) else round(float(x), n)


def _years(out: pd.Series) -> float:
    return (out.index[-1] - out.index[0]).days / 365.25


def _d(day) -> Optional[str]:
    return None if pd.isna(day) else str(pd.Timestamp(day).date())


def _status(value: float, holds: bool, refuted: bool) -> str:
    if not np.isfinite(value):
        return "undecided"
    return "refuted" if refuted else ("holds" if holds else "undecided")


def spell_facts(out: pd.Series) -> Dict[str, float]:
    """How often the gate trades. No return is read."""
    t = round_trips(out)
    gap = t.a.to_numpy()[1:] - t.b.to_numpy()[:-1]
    return {
        "alarms": len(t),
        "a_year": _f(len(t) / _years(out)),
        "median_sessions_out": _f(t.sessions.median(), 0),
        "share_of_sessions_out": _f(out.mean(), 3),
        "new_alarm_within_10": _f((gap <= 10).mean(), 3) if len(gap) else None,
    }


def around(days: pd.Index, alarm, after: int, before: int = 63, skip: int = 21):
    """Positions of the sessions after an alarm, and of the ``before`` sessions that end ``skip`` sessions before it."""
    i = days.get_loc(alarm)
    late, early = slice(i + 1, i + after + 1), slice(
        i - skip - before + 1, i - skip + 1
    )
    return (
        (early, late) if early.start >= 0 and late.stop <= len(days) else (None, None)
    )


def volatility_ratio(change: pd.Series, alarms: Sequence, after: int = 21) -> pd.Series:
    """Standard deviation of a daily change after each alarm over its value before the rise."""
    got = {}
    for alarm in alarms:
        early, late = around(change.index, alarm, after)
        if early is not None:
            got[alarm] = change.iloc[late].std() / change.iloc[early].std()
    return pd.Series(got, dtype=float).dropna()


# --------------------------------------------------------------------------------------------- who
def position_change(
    ctx, who: Sequence[str], weeks: int, fixed_size: bool = False
) -> tuple[pd.Series, float]:
    """Change of the groups' net long Treasury futures around each alarm, in standard deviations of all such changes.

    Counted from the last report published before the alarm, ``weeks`` ahead (or back, if negative). Contracts are
    weighted by duration and divided by open interest weighted the same way; ``fixed_size`` keeps open interest at its
    value in that last report. The second value is the median change from any week, alarm or not.
    """
    p = ctx.positions
    net = sum(p[f"{w}_positions_long_all"] - p[f"{w}_positions_short_all"] for w in who)
    net = (net * p.years).groupby(p.report_date).sum()
    size = (p.open_interest_all * p.years).groupby(p.report_date).sum()
    if fixed_size:
        change = (net.shift(-weeks) - net) / size
    else:
        change = (net / size).shift(-weeks) - net / size
    change = np.sign(weeks) * change / change.std()
    # the report of a Tuesday is published on the Friday after
    at = {
        a: net.index.searchsorted(a - pd.Timedelta(days=3)) - 1 for a in ctx.trips.alarm
    }
    after = pd.Series({a: change.iloc[i] for a, i in at.items() if i >= 0}).dropna()
    return after, float(change.median())


BOTH = ("asset_mgr", "lev_money")


@eda_check(
    link="who",
    implication="Asset managers and leveraged funds cut their net long Treasury futures after an alarm",
    refuted_if="8-week median change at or above zero",
)
def who_slow_holders_sell(ctx):
    main, usual = position_change(ctx, BOTH, 8)
    m = float(main.median())
    numbers = {
        "both, 8 weeks": _f(m),
        "alarms": len(main),
        "share of alarms with a cut": _f((main < 0).mean()),
        "both, any 8 weeks": _f(usual),
    }
    for k in (4, 13):
        numbers[f"both, {k} weeks"] = _f(position_change(ctx, BOTH, k)[0].median())
    for k in (4, 8, 13):
        numbers[f"asset managers, {k} weeks"] = _f(
            position_change(ctx, BOTH[:1], k)[0].median()
        )
    return Outcome(
        _status(m, m <= -0.25, m >= 0),
        numbers,
        "median change in standard deviations of all such changes; a futures short of a leveraged fund may be the other "
        "side of a cash bond",
    )


@eda_check(
    link="who",
    implication="The same holders had already sold when the alarm came, and the answer above is not an effect of open interest",
    refuted_if="— (reported)",
    post_hoc=True,
)
def who_sold_before(ctx):
    numbers = {}
    for name, who in (
        ("both", BOTH),
        ("asset managers", BOTH[:1]),
        ("leveraged funds", BOTH[1:]),
    ):
        for k, word in ((-8, "8 weeks up to the alarm"), (8, "8 weeks after")):
            got, usual = position_change(ctx, who, k, fixed_size=True)
            numbers[f"{name}, {word}"] = _f(got.median())
            numbers[f"{name}, {word}: share of alarms with a cut"] = _f(
                (got < 0).mean()
            )
        numbers[f"{name}, any 8 weeks"] = _f(usual)
    return Outcome(
        "undecided",
        numbers,
        "reported: open interest held at its value before the alarm",
    )


@eda_check(
    link="who",
    implication="The books still hold the three sleeves when the alarm comes",
    refuted_if="gated book: median weight under 10% of NAV",
)
def who_weight_at_stake(ctx):
    gated, core = ctx.gated_weights.sum(axis=1), ctx.core["weight"]
    at = {
        name: w.reindex(ctx.trips.alarm).dropna()
        for name, w in (("gated", gated), ("core", core))
    }
    m = float(at["gated"].median())
    return Outcome(
        _status(m, m >= 0.15, m < 0.10),
        {
            "gated book, median weight": _f(m, 3),
            "quartiles": f"{at['gated'].quantile(0.25):.3f} to {at['gated'].quantile(0.75):.3f}",
            "gated book, all days": _f(gated.median(), 3),
            "alarms with under 5%": _f((at["gated"] < 0.05).mean()),
            "alarms": len(at["gated"]),
            "plain core, median weight": _f(at["core"].median(), 3),
            "plain core, alarms": len(at["core"]),
        },
        "the gated book from 2005-09, the plain core from 2012-03, both to 2025-03",
    )


# --------------------------------------------------------------------------------------------- pressure
@eda_check(
    link="pressure",
    implication="Mortgage bonds behave like longer bonds after the alarm",
    refuted_if="median ratio of the slopes at or below 1.0",
)
def pressure_mortgage_extension(ctx):
    frame = pd.DataFrame(
        {
            "ret": ctx.etf["ret"]["MBB"],
            "dy": ctx.dated["DGS10"].reindex(ctx.sessions).diff(),
        }
    ).dropna()
    rows = {}
    for alarm in ctx.trips.alarm:
        if alarm not in frame.index:
            alarm = frame.index[min(frame.index.searchsorted(alarm), len(frame) - 1)]
        early, late = around(frame.index, alarm, 63)
        if early is not None:
            rows[alarm] = [
                np.polyfit(frame.dy.iloc[s], frame.ret.iloc[s], 1)[0]
                for s in (early, late)
            ]
    slope = pd.DataFrame(rows, index=["before", "after"]).T
    ratio = slope.after / slope.before
    m = float(ratio.median())
    return Outcome(
        _status(m, m >= 1.1, m <= 1.0),
        {
            "median ratio": _f(m),
            "quartiles": f"{ratio.quantile(0.25):.2f} to {ratio.quantile(0.75):.2f}",
            "share of alarms above 1": _f((ratio > 1).mean()),
            "median slope before": _f(slope.before.median() * 100),
            "median slope after": _f(slope.after.median() * 100),
            "alarms": len(ratio),
        },
        "slope = % return of MBB for a rise of one percentage point in the 10-year yield on the same day",
    )


@eda_check(
    link="pressure",
    implication="Bond volatility is higher after the alarm, so volatility-targeted holders must cut",
    refuted_if="median ratio at or below 1.0 in either period",
)
def pressure_volatility_rises(ctx):
    old = volatility_ratio(ctx.old.yields.diff(), ctx.old.trips.alarm)
    daily = ctx.dated["DGS10"].reindex(ctx.sessions).ffill().diff()
    new = volatility_ratio(daily, ctx.trips.alarm)
    iv = ctx.bond_vol.reindex(ctx.sessions).ffill(limit=5)
    implied = {}
    for alarm in ctx.trips.alarm:
        early, late = around(iv.index, alarm, 21)
        if (
            early is not None
            and iv.iloc[early].notna().all()
            and iv.iloc[late].notna().all()
        ):
            implied[alarm] = iv.iloc[late].mean() / iv.iloc[early].mean()
    implied = pd.Series(implied, dtype=float)
    low, high = sorted((float(old.median()), float(new.median())))
    return Outcome(
        _status(low, low >= 1.15, low <= 1.0),
        {
            "1963 to 2002, median ratio": _f(old.median()),
            "alarms then": len(old),
            "2004 to 2025, median ratio": _f(new.median()),
            "alarms since": len(new),
            "implied volatility since 2010, median ratio": _f(implied.median()),
            "alarms with implied volatility": len(implied),
        },
        "volatility of the 10-year yield over 21 sessions after the alarm against 63 sessions before the rise",
    )


# --------------------------------------------------------------------------------------------- trace
def first_alarm(ctx) -> pd.DataFrame:
    """Per dated jump: sessions from the low to the first row out, and the share of the rise gone by then.

    Same reading as ``seen_in_time`` of the review. The jumps were cut with hindsight.
    """
    out, real = ctx.out, ctx.dated["DFII10"].ffill()
    days, rows = out.index, []
    for jump in ctx.jumps.itertuples():
        i, j = days.searchsorted(jump.low), days.searchsorted(jump.high)
        on = np.flatnonzero(out.iloc[i : j + 1].to_numpy() == 1.0)
        row = {
            "low": jump.low,
            "high": jump.high,
            "real_bp": jump.real_bp,
            "alarm": pd.NaT,
            "after": np.nan,
            "gone": np.nan,
        }
        if len(on):
            row["alarm"], row["after"] = days[i + on[0]], int(on[0])
            row["gone"] = float(
                (real.asof(row["alarm"]) - real.asof(jump.low)) * 100 / jump.real_bp
            )
        rows.append(row)
    return pd.DataFrame(rows)


@eda_check(
    link="trace",
    implication="The alarm comes while a good part of the jump is ahead",
    refuted_if="fewer than 15 of 29 jumps seen, or median share gone above 67%",
)
def trace_early_enough(ctx):
    table = first_alarm(ctx)
    seen, later = int(table.after.notna().sum()), table[table.after > 0]
    gone = float(later.gone.median())
    return Outcome(
        _status(gone, seen >= 22 and gone <= 0.50, seen < 15 or gone > 0.67),
        {
            "jumps": len(table),
            "seen": seen,
            "already out at the low": int((table.after == 0).sum()),
            "median sessions from the low": _f(later.after.median(), 0),
            "median share of the rise gone": _f(gone),
            "fixed 0.25-point sign of the review": "25 seen, 0.49 gone",
        },
        "jumps of 0.40 points or more in the 10-year real yield since 2005, dated with hindsight",
    )


@eda_check(
    link="trace",
    implication="The alarm marks shocks, not every wiggle",
    refuted_if="more than 6 alarms a year, or out on more than 45% of sessions",
)
def trace_round_trips(ctx):
    now = spell_facts(ctx.out)
    ok = now["median_sessions_out"] >= 24 and now["a_year"] <= 4
    bad = now["a_year"] > 6 or now["share_of_sessions_out"] > 0.45
    old = spell_facts(ctx.old.out)
    return Outcome(
        _status(now["a_year"], ok, bad),
        {
            **{f"{k}, 2004 to 2025": v for k, v in now.items()},
            **{f"{k}, 1963 to 2002": v for k, v in old.items()},
        },
        "a yield with no memory gives 3.3 alarms a year, 20 sessions, 30% out, 9% (simulated, plan §6)",
    )


# --------------------------------------------------------------------------------------------- returns: the two looks
def _look(look_id: str) -> Look:
    return Look(
        CARD, look_id, FAMILY, TIER, 1, declared_looks(PLAN)[look_id], "time_series"
    )


def _run_once(look: Look, score: pd.Series, returns: pd.Series) -> dict:
    """Run a declared look once; afterwards read the recorded result (a look is never repeated)."""
    file = HERE / LOOKS_FILE
    for rec in json.loads(file.read_text()) if file.exists() else []:
        if rec.get("spec_hash") == look.spec_hash() and rec.get("recorded"):
            return rec
    return run_look(
        look, score.to_frame("score"), returns.to_frame("excess"), plan_path=PLAN
    )


def readings(out: pd.Series, nxt: pd.Series, rec: dict) -> Dict[str, dict]:
    """The three readings of plan §4, the word they give and the information ratio of §6."""
    trips = mean_test(payoffs(out, nxt))
    shifted = placebo(out, nxt)
    if not np.isclose(shifted["slope"], rec["slope"], rtol=1e-6):
        raise RuntimeError("the placebo's slope is not the recorded look's slope")
    ps = [rec["p_value"], shifted["p"], trips["p"]]
    word = (
        "refuted"
        if rec["slope"] <= 0
        else ("holds" if max(ps) <= 0.10 else "undecided")
    )
    return {
        "recorded": {k: rec[k] for k in ("slope", "t", "p_value", "n")},
        "placebo": shifted,
        "round_trips": trips,
        "weakest_p": max(ps),
        "word": word,
        "information_ratio": information_ratio(out, nxt),
    }


def shown_with(
    out: pd.Series,
    nxt: pd.Series,
    ret: pd.Series,
    regimes: pd.DataFrame,
    ten: pd.Series,
    two: pd.Series,
) -> tuple[pd.DataFrame, Dict[str, object]]:
    """Every round trip, and what plan §4 shows beside a look without a claim."""
    trips = round_trips(out)
    trips["payoff"] = payoffs(out, nxt)
    for name in regimes:
        trips[name] = regimes[name].reindex(trips.alarm).to_numpy()
    rise = (two - two.shift(WINDOW)) - (ten - ten.shift(WINDOW))
    lead = rise.reindex(trips.alarm).to_numpy()
    trips["led_by"] = np.where(
        np.isnan(lead), None, np.where(lead >= 0, "2-year", "10-year")
    )
    trips["decade"] = trips.alarm.dt.year // 10 * 10

    def split(by: pd.Series) -> Dict[str, dict]:
        return {
            str(k): {
                "n": int(g.count()),
                "mean": _f(g.mean(), 5),
                "share_positive": _f((g > 0).mean()),
            }
            for k, g in trips.payoff.dropna().groupby(by)
        }

    grown = np.log1p(ret.reindex(out.index)).fillna(0).cumsum().to_numpy()
    path = {}
    for k in HORIZONS:
        got = [
            np.expm1(grown[a + k] - grown[a])
            for a in trips.a[nxt.iloc[trips.a].notna().to_numpy()]
            if a + k < len(grown)
        ]
        path[k] = {
            "n": len(got),
            "mean": _f(np.mean(got), 5),
            "share_negative": _f(np.mean(np.array(got) < 0)),
        }
    return trips, {
        "by_decade": split(trips.decade),
        "by_leader": split(trips.led_by),
        "by_proxy": {name: split(trips[name]) for name in regimes},
        "excess_after_alarm": path,
    }


def _save(name: str, trips: pd.DataFrame, record: dict) -> None:
    DATA.mkdir(exist_ok=True)
    trips.drop(columns=["a", "b"]).to_csv(
        DATA / f"round_trips_{name}.csv", index=False, float_format="%.6f"
    )
    (DATA / f"look_{name}.json").write_text(
        json.dumps(record, indent=2, default=float) + "\n"
    )


def outside_known(days: pd.DatetimeIndex) -> pd.Series:
    """False inside the review's three stretches, which gave the idea."""
    counted = pd.Series(True, days)
    for start, end in KNOWN:
        counted.loc[start:end] = False
    return counted


def _look_numbers(r: dict) -> Dict[str, object]:
    trip, ir = r["round_trips"], r["information_ratio"]
    return {
        "slope, bp a day": _f(r["recorded"]["slope"] * 1e4),
        "t": _f(r["recorded"]["t"]),
        "p": _f(r["recorded"]["p_value"], 3),
        "p against shifted states": _f(r["placebo"]["p"], 3),
        "round trips": trip["n"],
        "mean payoff %": _f(trip["mean"] * 100),
        "t of the payoffs": _f(trip["t"]),
        "p of the payoffs": _f(trip["p"], 3),
        "information ratio": _f(ir["ratio"]),
    }


@eda_check(
    link="returns",
    implication="The 10-year Treasury earns less than cash after the alarm, in years no episode came from",
    refuted_if="slope at or below zero",
    tier="predictive",
)
def look_old_treasuries(ctx):
    o = ctx.old
    out = cut(o.out, OLD_END)
    rec = _run_once(_look("P7-1"), -out, cut(o.risk_excess, OLD_END).reindex(out.index))
    nxt, raw = next_return(out, o.risk_excess), next_return(out, o.excess)
    r = readings(out, nxt, rec)
    trips, beside = shown_with(out, nxt, o.risk_excess, o.regimes, o.shown, o.two)
    trips["payoff_unscaled"] = payoffs(out, raw)
    trips["after_cost_1x"], trips["after_cost_3x"] = (
        trips.payoff_unscaled - 2 * c for c in (COST_1X, COST_3X)
    )
    r["unscaled"] = {
        k: mean_test(trips[k])
        for k in ("payoff_unscaled", "after_cost_1x", "after_cost_3x")
    }
    _save(
        "p7_1", trips, {**r, **beside, "window": [_d(out.index[0]), _d(out.index[-1])]}
    )
    return Outcome(
        r["word"], _look_numbers(r), "1963 to 2002, every position at 10% volatility"
    )


@eda_check(
    link="returns",
    implication="The plain core's own bond sleeves do the same, with the real yield as the signal",
    refuted_if="slope at or below zero",
    tier="predictive",
)
def look_core_bonds(ctx):
    core = cut(ctx.core, TRAIN)
    out, counted = ctx.out.reindex(core.index), outside_known(core.index)
    if out.isna().any():
        raise RuntimeError("the gate has no state on some session of the plain core")
    rec = _run_once(_look("P7-2"), (-out).where(counted), core["excess"])
    nxt, full = next_return(out, core["excess"], counted), next_return(
        out, core["excess"]
    )
    r = readings(out, nxt, rec)
    trips, beside = shown_with(
        out,
        nxt,
        core["excess"],
        ctx.regimes[PROXIES],
        ctx.shown["DGS10"],
        ctx.shown["DGS2"],
    )
    weight = core["weight"].ffill().bfill().reindex(trips.alarm).to_numpy()
    trips["weight"], trips["payoff_with_known"] = weight, payoffs(out, full)
    trips["after_cost_1x"], trips["after_cost_3x"] = (
        trips.payoff - 2 * c * weight for c in (COST_1X, COST_3X)
    )
    r["after_cost"] = {
        k: mean_test(trips[k]) for k in ("after_cost_1x", "after_cost_3x")
    }
    with_known = {
        "placebo": placebo(out, full),
        "round_trips": mean_test(trips.payoff_with_known),
    }
    with_known["information_ratio"] = information_ratio(out, full)
    _save(
        "p7_2",
        trips,
        {
            **r,
            **beside,
            "with_the_three_stretches": with_known,
            "window": [_d(out.index[0]), _d(out.index[-1])],
        },
    )
    numbers = _look_numbers(r)
    numbers["mean payoff % after 3x cost"] = _f(
        r["after_cost"]["after_cost_3x"]["mean"] * 100, 3
    )
    numbers["slope with the three stretches, bp a day"] = _f(
        with_known["placebo"]["slope"] * 1e4
    )
    return Outcome(
        r["word"],
        numbers,
        "March 2012 to 2021, without the review's three stretches, in % of the book",
    )


# --------------------------------------------------------------------------------------------- failure conditions
def inside_outside(out: pd.Series, state: pd.Series) -> Dict[str, Dict[str, float]]:
    """Alarms a year, share of sessions out and quick new alarms, while a proxy is on and while it is off."""
    state, trips = state.reindex(out.index), round_trips(out)
    quick = pd.Series(
        np.r_[False, (trips.a.to_numpy()[1:] - trips.b.to_numpy()[:-1]) <= 10],
        trips.index,
    )
    at = state.reindex(trips.alarm).to_numpy()
    got = {}
    for name, v in (("on", 1.0), ("off", 0.0)):
        rows, hit = state == v, at == v
        got[name] = {
            "years": _f(rows.sum() / YEAR, 1),
            "alarms": int(hit.sum()),
            "a_year": _f(hit.sum() / (rows.sum() / YEAR)) if rows.any() else None,
            "share_out": _f(out[rows].mean(), 3) if rows.any() else None,
            "new_alarm_within_10": int(quick[hit].sum()),
        }
    return got


@eda_check(
    link="failure:rates_falling",
    implication="An alarm inside a falling trend of yields is the false one",
    refuted_if="— (reported)",
)
def fail_reversal(ctx):
    parts = []
    for out, state in (
        (ctx.old.out, ctx.old.regimes["rates_falling"]),
        (ctx.out, ctx.regimes["rates_falling"]),
    ):
        recent = state.rolling(
            64, min_periods=1
        ).max()  # the alarm's own row and the 63 sessions before it
        parts.append(recent.reindex(round_trips(out).alarm))
    hit = pd.concat(parts).dropna()
    by = hit.groupby(hit.index.year // 10 * 10).agg(["mean", "size"])
    numbers = {"all alarms": _f(hit.mean()), "alarms": len(hit)}
    numbers.update(
        {f"{d}s": f"{r['mean']:.2f} of {int(r['size'])}" for d, r in by.iterrows()}
    )
    return Outcome(
        "undecided",
        numbers,
        "reported: share of alarms within 63 sessions after a falling-rates day",
    )


@eda_check(
    link="failure:vol_spike",
    implication="In a dash for cash more of the jump is over when the alarm comes",
    refuted_if="— (reported)",
)
def fail_dash_for_cash(ctx):
    table = first_alarm(ctx)
    spike = ctx.regimes["vol_spike"].reindex(ctx.trips.alarm)
    vix, later = ctx.shown["VIXCLS"], ctx.shown["VXVCLS"]
    state = (vix > later).astype(float).where(later.notna())
    inverted = pd.Series(
        [state.iloc[ctx.sessions.searchsorted(d)] for d in table.low], table.index
    )
    late = table.after > 0
    return Outcome(
        "undecided",
        {
            "alarms during a volatility spike": _f(spike.mean()),
            "alarms": int(spike.notna().sum()),
            "jumps that began with the VIX above its three-month value": int(
                (inverted == 1).sum()
            ),
            "share gone in those": _f(table.gone[late & (inverted == 1)].median()),
            "never seen of those": int(table.after[inverted == 1].isna().sum()),
            "other jumps": int((inverted == 0).sum()),
            "share gone in the others": _f(table.gone[late & (inverted == 0)].median()),
            "never seen of the others": int(table.after[inverted == 0].isna().sum()),
        },
        "reported: the split by the VIX was already known from the review",
    )


@eda_check(
    link="failure:qe_expanding",
    implication="While the Fed buys, jumps are rarer",
    refuted_if="— (reported)",
)
def fail_fed_buying(ctx):
    got = inside_outside(ctx.out, ctx.regimes["qe_expanding"])
    return Outcome(
        "undecided",
        {
            f"{k}, buying {side}": v
            for side, part in got.items()
            for k, v in part.items()
            if k != "new_alarm_within_10"
        },
        "reported: alarms on the real yield, 2004 to 2025-09",
    )


@eda_check(
    link="failure:hiking_cycle",
    implication="In an announced hiking cycle the rule trades back and forth",
    refuted_if="— (reported)",
)
def fail_slow_rise(ctx):
    numbers = {}
    for era, out, state in (
        ("1963 to 2002", ctx.old.out, ctx.old.regimes["hiking_cycle"]),
        ("2004 to 2025", ctx.out, ctx.regimes["hiking_cycle"]),
    ):
        got = inside_outside(out, state)
        for side, part in got.items():
            word = "hiking" if side == "on" else "not hiking"
            numbers[f"{era}, {word}: alarms a year"] = part["a_year"]
            numbers[
                f"{era}, {word}: quick new alarms"
            ] = f"{part['new_alarm_within_10']} of {part['alarms']}"
    return Outcome(
        "undecided",
        numbers,
        "reported: a quick new alarm comes within 10 sessions of a return",
    )


# --------------------------------------------------------------------------------------------- points the card must settle
@eda_check(
    link="trace",
    implication="The inputs cover the window, and a row shows the yield of the day before",
    refuted_if="a row shows a yield of its own day or later",
)
def coverage(ctx):
    raw = research.load(
        "fred",
        ["DGS10", "DFII10", "DGS2", "DTB3"],
        "1954-01-01",
        CUTOFF,
        research_clock=CUTOFF,
    )
    numbers = {}
    for name, part in raw.groupby("id"):
        days = part.reference_date
        numbers[
            name
        ] = f"{_d(days.min())} to {_d(days.max())}, {len(days)} days, longest gap {days.diff().dt.days.max():.0f}"
    real = raw[raw.id == "DFII10"].set_index("date")["reference_date"]
    seen = (
        real.reindex(real.index.union(ctx.sessions))
        .ffill()
        .reindex(ctx.sessions)
        .dropna()
    )
    before = pd.Series(ctx.sessions, ctx.sessions).shift(1).reindex(seen.index)
    ahead = int((seen >= seen.index).sum())
    etf = ctx.etf["ret"]
    numbers["ETFs, loaded from 2003"] = ", ".join(
        f"{t} {_d(etf[t].first_valid_index())}" for t in [*SEVEN, "MBB"]
    )
    numbers["ETF sessions without a return"] = int(
        sum(
            etf[t].loc[etf[t].first_valid_index() :].isna().sum()
            for t in [*SEVEN, "MBB"]
        )
    )
    first = ctx.positions.groupby("market_code").report_date.agg(["min", "max", "size"])
    numbers["futures positions"] = ", ".join(
        f"{CONTRACTS[c][0]} from {_d(r['min'])} ({r['size']} weeks)"
        for c, r in first.iterrows()
    )
    numbers["rows that show the session before"] = _f((seen == before).mean(), 3)
    numbers["rows that show their own day or later"] = ahead
    numbers["first row of the gate"] = _d(ctx.out.index[0])
    numbers["sessions checked"] = len(seen)
    return Outcome(
        "refuted" if ahead else "holds",
        numbers,
        "dates only; the other rows follow a day on which one of the two markets was closed",
    )


@eda_check(
    link="trace",
    implication="The nominal yield may stand in for the real yield before 2003",
    refuted_if="under 70% of alarms matched within 10 sessions, either way",
)
def nominal_matches_real(ctx):
    days = ctx.out.index.intersection(ctx.out_nominal.index)
    real, nominal = ctx.out.reindex(days), ctx.out_nominal.reindex(days)
    a, b = round_trips(real).a.to_numpy(), round_trips(nominal).a.to_numpy()
    near = [
        float(np.mean([np.abs(y - x).min() <= 10 for x in xs]))
        for xs, y in ((a, b), (b, a))
    ]
    ok = min(near) >= 0.70
    return Outcome(
        "holds" if ok else "refuted",
        {
            "real alarms with a nominal one near": _f(near[0]),
            "real alarms": len(a),
            "nominal alarms with a real one near": _f(near[1]),
            "nominal alarms": len(b),
            "sessions with the same state": _f((real == nominal).mean()),
            "both out": _f(((real == 1) & (nominal == 1)).sum() / (real == 1).sum()),
        },
        "" if ok else "the first look speaks about nominal yields only",
    )


@eda_check(
    link="trace",
    implication="The counts do not hang on the exact window and threshold",
    refuted_if="— (reported; the rule does not change)",
)
def filter_counts(ctx):
    numbers = {}
    for era, y in (
        ("1963 to 2002", ctx.old.shown),
        ("2004 to 2025", ctx.shown["DFII10"]),
    ):
        for window in (10, 21, 42):
            facts = [
                spell_facts(gate(y, window, m).dropna()) for m in (0.75, 1.0, 1.25, 1.5)
            ]
            numbers[f"{era}, {window} sessions"] = "; ".join(
                f"{f['a_year']:.1f} a year, {f['share_of_sessions_out']:.0%}"
                for f in facts
            )
    return Outcome(
        "undecided",
        numbers,
        "reported: alarms a year and share out at 0.75, 1, 1.25 and 1.5 normal moves",
    )


@eda_check(
    link="returns",
    implication="A round trip costs little beside the moves it tries to miss",
    refuted_if="— (reported)",
)
def cost_per_round_trip(ctx):
    from alpha_research.backtests.costs.screen_costs import etf_costs

    floored, info = etf_costs(SEVEN, capital=100_000, floor_bps=2.0, missing_bps=5.0)
    measured, _ = etf_costs(SEVEN, capital=100_000, floor_bps=0.0, missing_bps=5.0)
    weights = ctx.core[[f"w_{t}" for t in SEVEN]].reindex(ctx.trips.alarm).dropna()
    trip = 2 * (weights.to_numpy() @ np.array([floored[t] for t in SEVEN]))
    return Outcome(
        "undecided",
        {
            "measured, bp one way": ", ".join(f"{t} {measured[t]:.1f}" for t in SEVEN),
            "ETFs on the 2 bp floor": info["n_on_floor"],
            "median round trip at 1x, bp of the book": _f(np.median(trip), 1),
            "at 3x": _f(3 * np.median(trip), 1),
            "alarms": len(weights),
            "cost table": info["table_date"],
        },
        "reported: the seven ETFs at the plain core's weights on each alarm, sold and bought back",
    )


@eda_check(
    link="returns",
    implication="After the looks, a recorded test would pass with a probability of at least 10%",
    refuted_if="updated pass probability under 10%",
)
def power_measured(ctx):
    r = json.loads((DATA / "look_p7_1.json").read_text())["information_ratio"]
    updated = (PRIOR_IR * PRIOR_PRECISION + r["ratio"] * OLD_YEARS) / (
        PRIOR_PRECISION + OLD_YEARS
    )
    p = pass_probability(updated)
    return Outcome(
        "holds" if p >= 0.10 else "refuted",
        {
            "information ratio, 1963 to 2002": _f(r["ratio"]),
            "prior": PRIOR_IR,
            "updated": _f(updated, 3),
            "pass probability before": _f(pass_probability(PRIOR_IR), 3),
            "pass probability after": _f(p, 3),
            "with a start in 2004": _f(pass_probability(updated, 21.3), 3),
        },
        "the line for a new idea is 10% (DX130); 13.6 years, BH p at most 0.067 over three tests",
    )


# --------------------------------------------------------------------------------------------- added after the looks (post hoc)
@eda_check(
    link="trace",
    implication="The daily yields of the 1960s and 1970s are prices one could have traded at",
    refuted_if="— (reported)",
    post_hoc=True,
)
def old_quotes_are_smooth(ctx):
    new = ctx.dated["DGS10"].dropna()
    y = pd.concat([ctx.old.yields, new[new.index > OLD_END]])
    change = y.diff().dropna()
    size = ctx.old.scale.reindex(ctx.old.out.index)
    numbers = {}
    for ten, part in change.groupby(change.index.year // 10 * 10):
        month = part.rolling(WINDOW).sum().std() / (part.std() * np.sqrt(WINDOW))
        numbers[f"{ten}s"] = (
            f"{part.autocorr(1):.2f}, {(part.abs() < 0.005).mean():.0%} of days unchanged, "
            f"a month moves {month:.2f} times what its days imply"
        )
    for name, years in (
        ("1963 to 1965", (1963, 1965)),
        ("1966 to 1989", (1966, 1989)),
        ("1990 to 2002", (1990, 2002)),
    ):
        part = size[(size.index.year >= years[0]) & (size.index.year <= years[1])]
        numbers[f"bond held for 10% volatility, {name}"] = f"{part.median():.1f} times"
    return Outcome(
        "undecided",
        numbers,
        "reported: correlation of one day's change of the 10-year yield with the next; a traded price has about none, "
        "and its month moves about as much as its days imply",
    )


def no_memory_spells(paths: int = 60, years: int = 41) -> Dict[str, float]:
    """Share of the rule's out spells longer than 42 sessions on a yield whose days are independent (simulated)."""
    rng = np.random.default_rng(20261213)
    n = years * YEAR
    days = pd.bdate_range("1962-01-02", periods=n)
    got = {}
    for name, draw in (
        ("normal days", lambda: rng.standard_normal(n)),
        ("fat-tailed days", lambda: rng.standard_t(4, n)),
    ):
        sessions = pd.concat(
            round_trips(gate(pd.Series(draw().cumsum(), index=days))).dropna().sessions
            for _ in range(paths)
        )
        got[name] = float((sessions > 42).mean())
    return got


@eda_check(
    link="trace",
    implication="Rises that go on for two months were more common when the rule paid",
    refuted_if="— (reported)",
    post_hoc=True,
)
def long_rises_are_rarer(ctx):
    old, new = ctx.old.trips, ctx.trips
    numbers = {}
    for name, t in (
        ("1963 to 1989", old[old.alarm < "1990"]),
        ("1990 to 2002", old[old.alarm >= "1990"]),
        (
            "2012 to 2021, real yield",
            new[(new.alarm >= "2012-02-29") & (new.alarm <= TRAIN)],
        ),
        ("2022 to 2025, real yield", new[new.alarm > TRAIN]),
    ):
        numbers[
            name
        ] = f"{int((t.sessions > 21).sum())} of {len(t)} over 21 sessions, {int((t.sessions > 42).sum())} over 42"
    chance = no_memory_spells()
    numbers["a yield with no memory, simulated"] = (
        " to ".join(f"{share:.0%}" for share in sorted(chance.values()))
        + " over 42 sessions"
    )
    early = old[old.alarm < "1990"].sessions > 42
    numbers["p of so many in 1963 to 1989 by chance"] = _f(
        stats.binom.sf(early.sum() - 1, len(early), max(chance.values()))
    )
    table = first_alarm(ctx)
    inside = [bool(((table.low <= a) & (a <= table.high)).any()) for a in new.alarm]
    numbers[
        "alarms inside a dated jump, 2004 to 2025"
    ] = f"{sum(inside)} of {len(inside)}"
    return Outcome(
        "undecided", numbers, "reported: length of the out spells; no return is read"
    )


@eda_check(
    link="returns",
    implication="What the saved round trips of the two looks say beyond their average (no new look)",
    refuted_if="— (reported)",
    tier="predictive",
    post_hoc=True,
)
def round_trips_read_again(ctx):
    old, whole = (
        pd.read_csv(DATA / f"round_trips_{k}.csv", parse_dates=["alarm"])
        for k in ("p7_1", "p7_2")
    )
    new = whole.dropna(subset=["payoff"])

    def word(x: pd.Series) -> str:
        m = mean_test(x)
        return f"{m['mean'] * 100:+.2f}%, t {m['t']:.2f}, {m['n']} trips"

    def paid(t: pd.DataFrame, least: int, most: float) -> str:
        part = t.payoff[(t.sessions > least) & (t.sessions <= most)]
        return f"{int((part > 0).sum())} of {len(part)}"

    early = old.alarm < "1990"
    return Outcome(
        "undecided",
        {
            "alarms of 1963 to 1989, 10% volatility": word(old.payoff[early]),
            "alarms of 1990 to 2002, 10% volatility": word(old.payoff[~early]),
            "alarms of 1963 to 1989, one bond": word(old.payoff_unscaled[early]),
            "alarms of 1990 to 2002, one bond": word(old.payoff_unscaled[~early]),
            "ten best trips' share of the total, 1963 to 2002": _f(
                old.payoff.nlargest(10).sum() / old.payoff.sum()
            ),
            "2012 to 2021 without March 2020": word(
                new.payoff[new.alarm != "2020-03-18"]
            ),
            "2012 to 2021, sum of all trips, % of the book": _f(
                new.payoff.sum() * 100, 1
            ),
            "with the three stretches counted in": _f(
                whole.payoff_with_known.sum() * 100, 1
            ),
            **{
                f"trips of {label} that paid, {years}": paid(t, *span)
                for t, years in ((old, "1963 to 2002"), (new, "2012 to 2021"))
                for label, span in (
                    ("up to 21 sessions", (0, 21)),
                    ("22 to 42", (21, 42)),
                    ("more than 42", (42, np.inf)),
                )
            },
        },
        "reported: read off data/round_trips_p7_1.csv and data/round_trips_p7_2.csv",
    )


@eda_check(
    link="returns",
    implication="After the second look a recorded test, which would read March 2012 to September 2025, could still pass",
    refuted_if="— (reported)",
    tier="predictive",
    post_hoc=True,
)
def what_a_test_would_need(ctx):
    """The information ratio the rule must earn after 2021 to lift the whole test to its line (no new look)."""
    look = json.loads((DATA / "look_p7_2.json").read_text())
    seen = look["with_the_three_stretches"]["information_ratio"]
    left = TEST_YEARS - seen["years"]

    def needed(noise: float) -> float:
        """``noise``: the volatility of the years after 2021 over that of the years read."""
        total = PASS_T * np.sqrt(seen["years"] + noise**2 * left)
        return (total - seen["ratio"] * seen["years"]) / (noise * left)

    first = json.loads((DATA / "look_p7_1.json").read_text())["information_ratio"]
    return Outcome(
        "undecided",
        {
            "years of the test already read": _f(seen["years"], 1),
            "years left": _f(left, 1),
            "information ratio in the years read, three stretches counted in": _f(
                seen["ratio"]
            ),
            "t the test asks for": _f(PASS_T, 2),
            "information ratio needed after 2021": _f(needed(1.0), 1),
            "needed if those years were 1.5 times as volatile": _f(needed(1.5), 1),
            "for comparison, the first look": _f(first["ratio"]),
        },
        "reported: the bond sleeves stand in for the whole book, as in plan §6; arithmetic on the saved looks",
    )


# --------------------------------------------------------------------------------------------- panels P1, P4, P8
def any_day(ret: pd.Series, counted: pd.Series) -> Dict[str, Dict[str, float]]:
    """Return over cash from every session of a look's window: what the path after an alarm is read against."""
    grown = np.log1p(ret).fillna(0).cumsum().to_numpy()
    start = np.flatnonzero(counted.to_numpy())
    got = {}
    for k in HORIZONS:
        a = start[start + k < len(grown)]
        move = np.expm1(grown[a + k] - grown[a])
        got[str(k)] = {
            "mean": _f(move.mean(), 5),
            "share_negative": _f((move < 0).mean()),
        }
    return got


def unconditional(ctx) -> Dict[str, dict]:
    """``any_day`` for the windows of the two looks. No signal is read."""
    old = ctx.old.risk_excess.reindex(cut(ctx.old.out, OLD_END).index)
    core = cut(ctx.core, TRAIN)["excess"]
    return {
        "p7_1": any_day(old, pd.Series(True, old.index)),
        "p7_2": any_day(core, outside_known(core.index)),
    }


#: round trips of the second look shown day by day: the two worst and the best
TRIPS = {
    "2020": ("2020-03-18", "2020-03-02", "2020-04-15"),
    "2017": ("2017-03-10", "2017-02-21", "2017-04-20"),
    "2018": ("2018-09-19", "2018-09-04", "2018-12-04"),
}


def trip_frames(ctx) -> tuple[Dict[str, pd.DataFrame], Dict[str, dict]]:
    """Daily yield and fund prices around each trip of ``TRIPS``, and the trip's result split by holding."""
    total = pd.read_parquet(_stages() / "01_data/etf_bars.tr_index.parquet")[SEVEN]
    trips = ctx.trips.set_index("alarm")
    frames, split = {}, {}
    for key, (alarm, first, last) in TRIPS.items():
        alarm, back = pd.Timestamp(alarm), trips.back[alarm]
        days = total.loc[first:last].index
        frame = total.loc[days].div(total.loc[alarm]).mul(100).add_prefix("price.")
        frame.insert(0, "real_yield", ctx.dated["DFII10"].reindex(days))
        frame.index.name = "date"
        frames[key] = frame.round(4)
        held = ctx.core.loc[alarm:back].iloc[1:]  # the sessions the rule was out
        split[key] = {
            "alarm": _d(alarm),
            "back": _d(back),
            "real_yield": [_f(ctx.dated["DFII10"].asof(d)) for d in (alarm, back)],
            "by_holding": {
                t: {
                    "weight": _f(ctx.core.at[alarm, f"w_{t}"], 4),
                    "price_change": _f(total.at[back, t] / total.at[alarm, t] - 1, 5),
                    "left_on_the_table": _f(held[f"p_{t}"].sum(), 5),
                }
                for t in SEVEN
            },
        }
    return frames, split


def neighbour_states(ctx) -> pd.DataFrame:
    """Off (0) / on (1) states of P8 on the gate's sessions, each in the direction "bonds are in trouble"."""
    days = ctx.out.index
    price = (1 + ctx.etf["ret"]["IEF"].fillna(0)).cumprod()
    bill = (1 + (ctx.shown["DTB3"].fillna(0) / 100 / 360).shift(1).fillna(0)).cumprod()
    got = {}
    for k, name in (
        (21, "IEF behind cash over 21 sessions"),
        (63, "over 63 sessions"),
        (252, "over 252 sessions"),
    ):
        gap = price / price.shift(k) - bill / bill.shift(k)
        got[name] = (gap < 0).astype(float).where(gap.notna())
    ret = ctx.etf["ret"][["SPY", "IEF"]]
    corr = ret.SPY.rolling(60, min_periods=50).corr(ret.IEF)
    got["10-year yield up more than 0.50 in 63 sessions"] = ctx.regimes["rates_rising"]
    got["SPY and IEF move together"] = (corr > 0).astype(float).where(corr.notna())
    vix, later = ctx.shown["VIXCLS"], ctx.shown["VXVCLS"]
    got["VIX above its three-month value"] = (
        (vix > later).astype(float).where(later.notna())
    )
    return pd.DataFrame(got).reindex(days)


def trend_gate() -> pd.DataFrame:
    """The recorded trend gate on the seven ETFs (1 = full weight, 0 = in cash)."""
    from alpha_research.signals.bundle import load_bundle
    from alpha_research.signals.condition import gate_frame, load_condition_spec
    from alpha_research.signals.spec import SignalInput

    bundle = load_bundle(
        [SignalInput(kind="etf_bars", ids=SEVEN)],
        research_clock=CUTOFF,
        start="2002-01-01",
    )
    return gate_frame(load_condition_spec(TREND_SPEC).conditioner, bundle, SEVEN)


def overlap(out: pd.Series, other: pd.Series) -> Dict[str, float]:
    d = pd.concat([out, other], axis=1, keys=["out", "other"]).dropna()
    a, b = d.out == 1, d.other == 1
    return {
        "sessions": len(d),
        "on_while_out": _f(b[a].mean(), 3),
        "on_while_in": _f(b[~a].mean(), 3),
        "out_while_on": _f(a[b].mean(), 3),
        "correlation": _f(d.out.corr(d.other)),
    }


def decades(out: pd.Series) -> Dict[str, Dict[str, float]]:
    """Alarms a year and share of sessions out, decade by decade."""
    ten = out.index.year // 10 * 10
    alarms = round_trips(out).alarm.dt.year // 10 * 10
    return {
        f"{d}s": {
            "years": _f(len(part) / YEAR, 1),
            "alarms": int((alarms == d).sum()),
            "a_year": _f((alarms == d).sum() / (len(part) / YEAR)),
            "share_out": _f(part.mean(), 3),
        }
        for d, part in out.groupby(ten)
    }


def named_event(
    alarm: pd.Timestamp, back: pd.Timestamp, events: pd.DataFrame
) -> List[str]:
    """Events from ten days before an alarm to the return."""
    end = back if pd.notna(back) else alarm + pd.Timedelta(days=30)
    near = events[(events.date >= alarm - pd.Timedelta(days=10)) & (events.date <= end)]
    return list(near.name)


def bond_against_ief(ctx) -> Dict[str, float]:
    """The ten-year bond built from yields beside IEF (7 to 10 years) on the same days: is the series of the first look sound?"""
    built = treasury_excess(ctx.dated["DGS10"], ctx.dated["DTB3"])
    bill = visible(ctx.dated["DTB3"], ctx.sessions).shift(1) / 100 / YEAR
    pair = pd.concat(
        [built, ctx.etf["ret"]["IEF"] - bill], axis=1, keys=["built", "ief"]
    ).dropna()
    months = (1 + pair).groupby(pair.index.to_period("M")).prod() - 1
    return {
        "days": len(pair),
        "correlation_daily": _f(pair.built.corr(pair.ief), 3),
        "correlation_monthly": _f(months.built.corr(months.ief), 3),
        "volatility_built": _f(pair.built.std() * np.sqrt(YEAR) * 100),
        "volatility_ief": _f(pair.ief.std() * np.sqrt(YEAR) * 100),
        "sharpe_built": _f(pair.built.mean() / pair.built.std() * np.sqrt(YEAR)),
        "sharpe_ief": _f(pair.ief.mean() / pair.ief.std() * np.sqrt(YEAR)),
    }


def positions_around(ctx) -> Dict[str, dict]:
    """Median net futures position from 8 weeks before to 13 weeks after an alarm, as a change from the last report
    before it, in standard deviations of an 8-week change. Open interest is held at its value in that report.
    """
    got = {}
    p = ctx.positions
    size = (p.open_interest_all * p.years).groupby(p.report_date).sum()
    at = [
        size.index.searchsorted(a - pd.Timedelta(days=3)) - 1 for a in ctx.trips.alarm
    ]
    for name, who in (
        ("asset managers", BOTH[:1]),
        ("leveraged funds", BOTH[1:]),
        ("both", BOTH),
    ):
        net = sum(
            p[f"{w}_positions_long_all"] - p[f"{w}_positions_short_all"] for w in who
        )
        net = (net * p.years).groupby(p.report_date).sum()
        unit = ((net.shift(-8) - net) / size).std()
        path = {}
        for k in range(-8, 14):
            change = (net.shift(-k) - net) / size / unit
            path[k] = {
                "after an alarm": _f(
                    pd.Series([change.iloc[i] for i in at if i >= 0]).median(), 3
                ),
                "any week": _f(change.median(), 3),
            }
        got[name] = path
    return got


def daily_states(shown: pd.Series) -> pd.DataFrame:
    """What the gate saw each day: the yield, its rise over 21 sessions, the normal move and the state."""
    out = gate(shown)
    frame = pd.DataFrame(
        {
            "yield": shown,
            "rise": shown - shown.shift(WINDOW),
            "normal_move": normal_move(shown),
            "out": out,
        }
    )
    frame.index.name = "date"
    return frame[out.notna()].round(4)


def build_panels(ctx) -> Dict[str, object]:
    from knowledge.shared.eda.events import load_events

    events = load_events()
    inputs = pd.DataFrame(
        {
            "real yield": ctx.dated["DFII10"],
            "10-year yield": ctx.dated["DGS10"],
            "bill": ctx.dated["DTB3"],
        }
    )
    trips = ctx.trips.assign(
        events=[
            ", ".join(named_event(a, b, events))
            for a, b in zip(ctx.trips.alarm, ctx.trips.back)
        ]
    )
    eras = {
        "10-year yield, 1963 to 2002": ctx.old.out,
        "10-year yield, 2004 to 2025": ctx.out_nominal,
        "real yield, 2004 to 2025": ctx.out,
    }
    states, trend = neighbour_states(ctx), trend_gate().reindex(ctx.out.index)
    monthly = ctx.out.groupby(ctx.out.index.to_period("M")).mean().to_timestamp()

    def table(frame: pd.DataFrame) -> dict:
        return json.loads(frame.round(4).to_json(orient="index", date_format="iso"))

    return {
        "P1": {
            "coverage": table(panels.coverage(inputs)["per_column"].astype(str)),
            "distribution_of_daily_changes": table(panels.distribution(inputs.diff())),
            "share_out_by_year": {
                era: {
                    int(y): _f(v, 3)
                    for y, v in out.groupby(out.index.year).mean().items()
                }
                for era, out in eras.items()
            },
            "spells": {era: spell_facts(out) for era, out in eras.items()},
            "bond_built_from_yields_against_IEF": bond_against_ief(ctx),
            "return_over_cash_from_any_day": unconditional(ctx),
        },
        "P4": {
            "alarms": [
                {
                    "alarm": _d(r.alarm),
                    "back": _d(r.back),
                    "sessions": int(r.sessions),
                    "events": r.events,
                }
                for r in trips.itertuples()
            ],
            "by_decade": {era: decades(out) for era, out in eras.items()},
            "inside_proxies": {
                name: inside_outside(ctx.out, ctx.regimes[name]) for name in ctx.regimes
            },
            "futures_positions_around_an_alarm": positions_around(ctx),
            "dated_jumps": [
                {
                    "low": _d(j.low),
                    "high": _d(j.high),
                    "points": _f(j.real_bp / 100),
                    "first_day_out": _d(j.alarm),
                    "sessions_after_the_low": None
                    if pd.isna(j.after)
                    else int(j.after),
                    "share_gone": _f(j.gone),
                }
                for j in first_alarm(ctx).itertuples()
            ],
            "trips_by_holding": trip_frames(ctx)[1],
            "breaks_of_the_monthly_share_out": table(
                panels.mean_breaks(monthly, min_size=24)["segments"].astype(str)
            ),
        },
        "P8": {
            "states": {name: overlap(ctx.out, states[name]) for name in states},
            "trend_gate_level": {
                "while_out": _f(trend[ctx.out == 1].mean(axis=1).mean(), 3),
                "while_in": _f(trend[ctx.out == 0].mean(axis=1).mean(), 3),
                "correlation_of_the_cut": _f((1 - trend.mean(axis=1)).corr(ctx.out)),
                "by_etf_while_out": {
                    t: _f(trend.loc[ctx.out == 1, t].mean(), 2) for t in SEVEN
                },
            },
        },
    }


def main() -> None:
    from alpha_research.backtests.reporting.ml_deliverable.schema import GZIP

    ctx = build_context()
    DATA.mkdir(exist_ok=True)
    (DATA / "panels.json").write_text(
        json.dumps(build_panels(ctx), indent=2, default=str) + "\n"
    )
    for name, shown in (
        ("real", ctx.shown["DFII10"]),
        ("nominal", ctx.shown["DGS10"]),
        ("old", ctx.old.shown),
    ):
        daily_states(shown).to_csv(DATA / f"daily_{name}.csv.gz", compression=GZIP)
    for key, frame in trip_frames(ctx)[0].items():
        frame.to_csv(DATA / f"trip_{key}.csv.gz", compression=GZIP)
    print(
        f"wrote panels.json, three daily files and {len(TRIPS)} trips in {DATA.relative_to(HERE)}"
    )


if __name__ == "__main__":
    if sys.argv[1:] != ["panels"]:
        sys.exit("usage: python checks.py panels")
    main()
