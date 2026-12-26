# 2026-12-09: written by researcher ml-lit-basis (goal G87) on the plan committed in c514174 and amended in 9a93852,
# both before any data run.
"""IDEA-083 EDA — the card's own analyses (design §3a). One @eda_check per row of eda_plan.md §2,
plus the points the card must settle (plan §2, second table) and the power read of plan §6.

    PYTHONPATH=. python -m knowledge.shared.eda run knowledge/studies/2026-12-09_eda_etf_yield_carry
    PYTHONPATH=. python knowledge/studies/2026-12-09_eda_etf_yield_carry/checks.py panels   # P1/P4/P5/P8 + figures

Descriptive data stop at 2025-09-30 (DX42). No check pairs the yield score with returns after it: the two
P7 rows run only if `power_measured` reaches 0.20 (plan §4), and they call no look otherwise.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd
import yaml

from knowledge.shared.eda import explore_nb as nb
from knowledge.shared.eda.checks import Outcome, eda_check
from knowledge.shared.eda.data import load_etf_panel, load_fred, load_regimes
from knowledge.shared.eda.stats import mean_nw, norm_sf, row_spearman

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
CUTOFF = pd.Timestamp("2025-09-30")
TRAIN_END = pd.Timestamp("2021-12-31")
START = pd.Timestamp("2000-01-01")
WINDOW_DAYS = 365
MIN_CLASS = 3
PRIOR_IC = 0.015  # the card's written prior (IDEAS.md, IDEA-083)
BASELINE_IC = 0.024  # plan §6: the screen's baselines on the theme pool (theme file; drift study 2026-12-03)
N_TRIALS = 10  # plan §6
POWER_LINE = 0.20
SPECIAL_MULT = (
    3.0  # plan §2: a payment over 3x the median of the fund's previous 8 payments
)
SPECIAL_MIN_PRIOR = 4
SPECIAL_WARN = 0.10
DATASETS = (
    "yfinance/bars/etf_us/1d",
    "yfinance/corporate_actions/etf_us/1d",
    "fred/macro/global/native",
)
REGIMES = (
    "vol_spike",
    "equity_bear",
    "dollar_rally",
    "rates_rising",
    "curve_inverted",
    "post_2021",
)
US_EQUITY = ("equity_us_sector_theme", "equity_us_broad_style")


def _class_map() -> dict:
    """The six-class map fixed 2026-12-03 (daily-timing EDA, checks.py `asset_class`), used unchanged."""
    path = ROOT / "knowledge/studies/2026-12-03_eda_etf_daily_timing/checks.py"
    spec = importlib.util.spec_from_file_location("_daily_timing_checks", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    rows = yaml.safe_load(open(ROOT / "config/universe/core_etfs.yaml"))["etfs"]
    return {
        e["ticker"]: (mod.asset_class(e["bucket"]), e["bucket"])
        for e in rows
        if e["role"] == "core"
    }


# ----------------------------------------------------------------------------- the score (plan §5)
def load_actions(tickers) -> pd.DataFrame:
    from alpha_research.quant_data.lake import scan

    a = scan(
        kind="corporate_actions",
        universe="etf_us",
        provider="yfinance",
        start="1990-01-01",
        end=str(CUTOFF.date()),
        filters={"symbol": list(tickers)},
    )
    a = a.assign(ex_date=pd.to_datetime(a["ex_date"]).dt.normalize())
    # the reader does not cut on the ex-date (splits after the cutoff come back): cut here
    return a[a["ex_date"] <= CUTOFF].reset_index(drop=True)


def month_ends(index: pd.DatetimeIndex) -> pd.DatetimeIndex:
    s = pd.Series(index, index=index)
    me = s.groupby([index.year, index.month]).max()
    return pd.DatetimeIndex(me.values)


def yield_frame(close: pd.DataFrame, actions: pd.DataFrame, dates) -> dict:
    """Trailing 12-month cash dividends per current share over the as-traded close (plan §5).

    Returns the yield, the capital-gains share of the window's distributions, the number of payments
    in the window and whether a special payment sits in it, each date x ticker.
    """
    dates = pd.DatetimeIndex(dates)
    shape = (len(dates), len(close.columns))
    y = np.full(shape, np.nan)
    cg_share = np.full(shape, np.nan)
    n_pay = np.full(shape, np.nan)
    special = np.full(shape, np.nan)
    for j, t in enumerate(close.columns):
        c = close[t]
        first = c.first_valid_index()
        if first is None:
            continue
        a = actions[actions["symbol"] == t].sort_values("ex_date")
        div = a[a["dividend"] > 0]
        cg = a[a["capital_gain"] > 0]
        spl = a[a["split_ratio"].notna() & ~a["split_ratio"].isin([0.0, 1.0])]
        dx, dv = div["ex_date"].to_numpy(), div["dividend"].to_numpy()
        sx, sv = spl["ex_date"].to_numpy(), spl["split_ratio"].to_numpy()
        # a special: over 3x the median of the previous 8 payments (at least 4 before it)
        spec = np.zeros(len(dv), dtype=bool)
        for k in range(len(dv)):
            prev = dv[max(0, k - 8) : k]
            if len(prev) >= SPECIAL_MIN_PRIOR and dv[k] > SPECIAL_MULT * np.median(
                prev
            ):
                spec[k] = True
        px = c.reindex(dates, method="ffill")
        for i, d in enumerate(dates):
            if first > d - pd.Timedelta(days=WINDOW_DAYS) or not np.isfinite(
                px.iloc[i]
            ):
                continue
            lo = d - pd.Timedelta(days=WINDOW_DAYS)
            w = (dx > np.datetime64(lo)) & (dx <= np.datetime64(d))
            # each payment restated per share at d: divided by the splits after its ex-date, up to d
            adj = np.ones(w.sum())
            for s_day, ratio in zip(sx, sv):
                if s_day <= np.datetime64(d):
                    adj = np.where(dx[w] < s_day, adj * ratio, adj)
            total = float((dv[w] / adj).sum()) if w.any() else 0.0
            y[i, j] = total / px.iloc[i]
            n_pay[i, j] = int(w.sum())
            special[i, j] = float(spec[w].any()) if w.any() else 0.0
            wc = (cg["ex_date"] > lo) & (cg["ex_date"] <= d)
            gains = float(cg.loc[wc, "capital_gain"].sum())
            cg_share[i, j] = (
                gains / (gains + float(dv[w].sum()))
                if gains + dv[w].sum() > 0
                else np.nan
            )
    mk = lambda v: pd.DataFrame(v, index=dates, columns=close.columns)  # noqa: E731
    return {
        "yield": mk(y),
        "cg_share": mk(cg_share),
        "n_pay": mk(n_pay),
        "special": mk(special),
    }


def wc_centred(
    frame: pd.DataFrame, groups: dict, min_names: int = MIN_CLASS
) -> pd.DataFrame:
    """Centred rank (r - (n+1)/2)/(n-1) inside each class with at least `min_names` names (plan §5)."""
    out = pd.DataFrame(np.nan, index=frame.index, columns=frame.columns)
    for cols in groups.values():
        sub = frame[cols]
        r = sub.rank(axis=1)
        n = sub.notna().sum(axis=1)
        cen = r.sub((n + 1) / 2, axis=0).div((n - 1).where(n > 1), axis=0)
        out[cols] = cen.where(n >= min_names, axis=0)
    return out


def pooled_wc_corr(
    a: pd.DataFrame, b: pd.DataFrame, groups: dict, min_names: int = 10
) -> pd.Series:
    """Per date: Pearson correlation of the two within-class centred ranks over every ranked fund."""
    ca, cb = wc_centred(a, groups), wc_centred(b.reindex_like(a), groups)
    m = ca.notna() & cb.notna()
    ca, cb = ca.where(m), cb.where(m)
    n = m.sum(axis=1)
    da, db = ca.sub(ca.mean(axis=1), axis=0), cb.sub(cb.mean(axis=1), axis=0)
    num = (da * db).sum(axis=1)
    den = np.sqrt((da**2).sum(axis=1) * (db**2).sum(axis=1))
    return (num / den).where(n >= min_names)


def class_rhos(a: pd.DataFrame, b: pd.DataFrame, groups: dict, names=None) -> dict:
    """Per class: the per-date Spearman of a and b inside the class (min 3 names)."""
    out = {}
    for c, cols in groups.items():
        if names and c not in names:
            continue
        out[c] = row_spearman(a[cols], b.reindex_like(a)[cols], min_names=MIN_CLASS)
    return out


def _nw(s: pd.Series, lags: int = 12) -> dict:
    r = mean_nw(s.dropna(), lags=lags)
    return {"mean": round(r["mean"], 4), "t": round(r["t"], 2), "n": int(r["n"])}


def _in_out(s: pd.Series, state: pd.Series) -> dict:
    st = state.reindex(s.index).fillna(0).astype(bool)
    a, b = s[st].dropna(), s[~st].dropna()
    return {
        "in": round(float(a.mean()), 4) if len(a) else None,
        "out": round(float(b.mean()), 4) if len(b) else None,
        "n_in": int(len(a)),
        "n_out": int(len(b)),
    }


# ----------------------------------------------------------------------------- context
def build_context(clock=None):
    from alpha_research.quant_data import research

    used, _ = research.check_verified(list(DATASETS))
    cmap = _class_map()
    tickers = list(cmap)
    panel = load_etf_panel(tickers, clock=str(CUTOFF.date()))
    close, ret = panel["close"], panel["ret"]
    close = close.loc[START:]
    ret = ret.loc[START:]
    actions = load_actions(tickers)
    dates = month_ends(close.index)
    yf = yield_frame(close, actions, dates)
    cls = {t: c for t, (c, _) in cmap.items()}
    ranked_groups = {}
    for t, c in cls.items():
        if c != "commodities":
            ranked_groups.setdefault(c, []).append(t)
    all_groups = {}
    for t, c in cls.items():
        all_groups.setdefault(c, []).append(t)
    ranked = [t for g in ranked_groups.values() for t in g]
    y = yf["yield"][ranked]
    score = wc_centred(y, ranked_groups)
    regimes = load_regimes(list(REGIMES), clock=str(CUTOFF.date()), start="1999-01-01")
    regimes = regimes.reindex(dates, method="ffill")
    fred = load_fred(
        ["DGS10", "DTWEXBGS"], clock=str(CUTOFF.date()), start="1999-01-01"
    )
    fred = fred.reindex(ret.index, method="ffill")
    tr = (1 + ret.fillna(0)).cumprod().where(close.notna())
    return SimpleNamespace(
        used=[str(u) for u in used],
        cmap=cmap,
        cls=cls,
        tickers=tickers,
        ranked=ranked,
        groups=ranked_groups,
        all_groups=all_groups,
        close=close,
        ret=ret,
        tr=tr,
        actions=actions,
        dates=dates,
        yf=yf,
        y=y,
        score=score,
        regimes=regimes,
        fred=fred,
    )


def _trailing_at(ctx, fn, window: int = 252, min_obs: int = 126) -> pd.DataFrame:
    """fn(window returns frame) -> Series per ticker, evaluated at every month-end."""
    rows = {}
    idx = ctx.ret.index
    for d in ctx.dates:
        end = idx.searchsorted(d, side="right")
        if end < min_obs:
            continue
        w = ctx.ret.iloc[max(0, end - window) : end]
        rows[d] = fn(w)
    return pd.DataFrame(rows).T.reindex(ctx.dates)


# ----------------------------------------------------------------------------- the chain (plan §2)
@eda_check(
    link="who",
    implication="The high-yield side of each class bears more market risk (trailing downside beta to SPY)",
    refuted_if="pooled within-class rank correlation of the yield score with downside beta <= 0, or NW t < 1",
)
def who_downside_beta(ctx):
    def down_beta(w):
        m = w["SPY"] < 0
        if m.sum() < 60:
            return pd.Series(np.nan, index=w.columns)
        x = w.loc[m, "SPY"]
        cov = w.loc[m].apply(
            lambda c: c.cov(x) if c.notna().sum() >= 0.8 * m.sum() else np.nan
        )
        return cov / x.var()

    beta = _trailing_at(ctx, down_beta)[ctx.ranked]
    ctx.down_beta = beta
    pooled = pooled_wc_corr(ctx.y, beta, ctx.groups)
    by_class = {c: _nw(s) for c, s in class_rhos(ctx.y, beta, ctx.groups).items()}
    p = _nw(pooled)
    ok = p["mean"] > 0 and p["t"] >= 1
    return Outcome(
        "holds" if ok else "refuted",
        {"pooled": p, "by_class": by_class},
        "positive in credit and the US equity classes expected; rates set by the curve",
    )


@eda_check(
    link="pressure",
    implication="The income gap is persistent: the within-class yield rank at t and t+1 (and t+12) agree",
    refuted_if="pooled rank correlation at one month < 0.6",
)
def pressure_rank_persistence(ctx):
    out = {}
    for lag in (1, 12):
        pooled = pooled_wc_corr(ctx.y, ctx.y.shift(lag), ctx.groups)
        out[f"pooled_lag{lag}"] = _nw(pooled, lags=lag)
        out[f"by_class_lag{lag}"] = {
            c: round(float(s.mean()), 3)
            for c, s in class_rhos(ctx.y, ctx.y.shift(lag), ctx.groups).items()
        }
    m1, m12 = out["pooled_lag1"]["mean"], out["pooled_lag12"]["mean"]
    status = (
        "holds"
        if m1 >= 0.8 and m12 >= 0.5
        else ("refuted" if m1 < 0.6 else "undecided")
    )
    return Outcome(status, out, "expected >= 0.8 at one month, >= 0.5 at twelve")


def _tercile_spread(y: pd.DataFrame, cols) -> pd.Series:
    sub = y[cols]
    r = sub.rank(axis=1, pct=True)
    n = sub.notna().sum(axis=1)
    top = sub.where(r > 2 / 3).mean(axis=1)
    bot = sub.where(r <= 1 / 3).mean(axis=1)
    return (top - bot).where(n >= MIN_CLASS)


@eda_check(
    link="trace",
    implication="The within-class yield gap widens in risk-off states (vol_spike, equity_bear)",
    refuted_if="no difference or narrower in risk-off",
)
def trace_gap_widens_risk_off(ctx):
    out, rel = {}, {"vol_spike": [], "equity_bear": []}
    for c, cols in ctx.groups.items():
        s = _tercile_spread(ctx.y, cols)
        out[c] = {}
        for state in rel:
            io = _in_out(s, ctx.regimes[state])
            out[c][state] = io
            if io["in"] is not None and io["out"]:
                rel[state].append(io["in"] / io["out"] - 1)
    summary = {k: round(float(np.mean(v)), 3) for k, v in rel.items()}
    wider = {k: int(sum(x > 0 for x in v)) for k, v in rel.items()}
    ok = all(v > 0 for v in summary.values())
    status = (
        "holds"
        if ok
        else ("refuted" if all(v <= 0 for v in summary.values()) else "undecided")
    )
    return Outcome(
        status,
        {"mean_relative_widening": summary, "classes_wider": wider, "by_class": out},
        "spread = mean yield of the class's top third minus its bottom third, in yield units",
    )


# ----------------------------------------------------------------------------- returns (P7; plan §4)
def _power(ctx) -> dict:
    from alpha_research.lead.prior import (
        load_power_table,
        pass_probability,
        power_table_path,
    )

    p_table, method = pass_probability(
        "screen",
        "theme104",
        "cross_sectional",
        PRIOR_IC,
        n_trials=N_TRIALS,
        gate_rules=3,
    )
    table = load_power_table(power_table_path("screen", 3), tests=("screen",))
    grid = table[("screen", "theme104", "cross_sectional")]
    sds = [v.get("ic_sd") for ic, v in grid if ic > 0 and v.get("ic_sd") is not None]
    sigma = float(np.median(sds)) if sds else 0.007
    p_base = norm_sf((BASELINE_IC - PRIOR_IC) / sigma)
    train = ctx.score.loc[:TRAIN_END].notna().sum(axis=1)
    train = train[train > 0]
    return {
        "p_table": round(float(p_table), 3),
        "method": method,
        "sigma_ic_table": round(sigma, 4),
        "p_base": round(float(p_base), 3),
        "power_measured": round(float(min(p_table, p_base)), 3),
        "median_scored_names_to_2021_12": int(train.median()) if len(train) else 0,
        "months_scored_to_2021_12": int(len(train)),
    }


@eda_check(
    link="returns",
    implication="Inside each class, the yield ranks the next 21 sessions (P7-1, pooled within-class rank IC)",
    refuted_if="IC <= 0; not run unless power_measured >= 0.20 (plan §4)",
    tier="predictive",
)
def p7_1_within_class_ic(ctx):
    pw = _power(ctx)
    ctx.power = pw
    if pw["power_measured"] < POWER_LINE:
        return Outcome(
            "undecided",
            {"run": False, **pw},
            "not run: power_measured under 0.20 (plan §4); no look spent",
        )
    raise RuntimeError(
        "power_measured reached 0.20: run P7-1 through predictive.run_look (not written)"
    )


@eda_check(
    link="returns",
    implication="It beats the screen's baselines (P7-2, IC minus the universe-wide 12-1 rank's IC)",
    refuted_if="difference <= 0; read only if P7-1 ran and was positive",
    tier="predictive",
)
def p7_2_vs_momentum(ctx):
    pw = getattr(ctx, "power", None) or _power(ctx)
    return Outcome(
        "undecided",
        {"run": False, "power_measured": pw["power_measured"]},
        "not run: P7-1 not run (plan §4); no look spent",
    )


# ----------------------------------------------------------------------------- failure rows
@eda_check(
    link="failure:vol_spike",
    implication="In a volatility spike the funds of a class move together (trailing 63-session pairwise correlation)",
    refuted_if="no difference between vol_spike and other month-ends",
)
def fail_vol_spike(ctx):
    res = {}
    idx = ctx.ret.index
    series = {c: {} for c in ctx.groups}
    for d in ctx.dates:
        end = idx.searchsorted(d, side="right")
        w = ctx.ret.iloc[max(0, end - 63) : end]
        for c, cols in ctx.groups.items():
            sub = w[cols].dropna(axis=1, thresh=50)
            if sub.shape[1] < MIN_CLASS:
                continue
            m = sub.corr().to_numpy()
            series[c][d] = float(m[np.triu_indices_from(m, 1)].mean())
    gaps = []
    for c, s in series.items():
        s = pd.Series(s)
        res[c] = _in_out(s, ctx.regimes["vol_spike"])
        if res[c]["in"] is not None:
            gaps.append(res[c]["in"] - res[c]["out"])
    share = float(ctx.regimes["vol_spike"].reindex(ctx.dates).fillna(0).mean())
    higher = int(sum(g > 0 for g in gaps))
    status = "holds" if higher >= 4 else ("refuted" if higher <= 1 else "undecided")
    return Outcome(
        status,
        {
            "share_vol_spike_month_ends": round(share, 3),
            "classes_higher": higher,
            "by_class": res,
        },
        "average pairwise correlation inside the class, trailing 63 sessions",
    )


@eda_check(
    link="failure:equity_bear",
    implication="In a long bear market the high-yield side is the distressed side (yield vs trailing 252-session drawdown)",
    refuted_if="no difference between equity_bear and other month-ends",
)
def fail_equity_bear(ctx):
    tr = ctx.tr[ctx.ranked]
    dd = (tr / tr.rolling(252, min_periods=126).max() - 1).reindex(
        ctx.dates, method="ffill"
    )
    names = (*US_EQUITY, "credit")
    out, gaps = {}, []
    for c, s in class_rhos(ctx.y, dd, ctx.groups, names=names).items():
        out[c] = _in_out(s, ctx.regimes["equity_bear"])
        if out[c]["in"] is not None:
            gaps.append(out[c]["in"] - out[c]["out"])
    share = float(ctx.regimes["equity_bear"].reindex(ctx.dates).fillna(0).mean())
    more_neg = int(sum(g < 0 for g in gaps))
    status = "holds" if more_neg >= 2 else ("refuted" if more_neg == 0 else "undecided")
    return Outcome(
        status,
        {
            "share_equity_bear_month_ends": round(share, 3),
            "classes_more_negative": more_neg,
            "by_class": out,
        },
        "Spearman of yield with drawdown: negative = high yield is the fallen side",
    )


def _own_days(series: str, days: pd.DatetimeIndex) -> pd.Series:
    """A FRED level on its own dates, put on the sessions of the returns: what happened that day.

    The saved eda_results.json of 2026-12-09 took these changes from ``ctx.fred``, which is dated by the day a
    value was known: one day late beside that day's returns. Corrected here on 2026-12-24.
    """
    own = nb.fred(series, "2000-01-01", str(days[-1].date()))
    return own.reindex(own.index.union(days)).ffill().reindex(days)


def _beta_to(ctx, x: pd.Series) -> pd.DataFrame:
    def b(w):
        xx = x.reindex(w.index)
        v = xx.var()
        return w.apply(lambda c: c.cov(xx) if c.notna().sum() >= 126 else np.nan) / v

    return _trailing_at(ctx, b)[ctx.ranked]


@eda_check(
    link="failure:dollar_rally",
    implication="High-yield countries and local-currency debt lose in a dollar rally (yield vs trailing beta to the broad dollar)",
    refuted_if="rank correlation >= 0 in the international class",
)
def fail_dollar_rally(ctx):
    dx = _own_days("DTWEXBGS", ctx.ret.index).pct_change()
    beta = _beta_to(ctx, dx)
    rh = class_rhos(ctx.y, beta, ctx.groups, names=("equity_international", "credit"))
    intl = _nw(rh["equity_international"])
    emlc_rank = wc_centred(ctx.y, ctx.groups)["EMLC"].mean()
    emlc_beta_rank = wc_centred(beta, ctx.groups)["EMLC"].mean()
    status = (
        "holds"
        if intl["mean"] < 0 and intl["t"] <= -1
        else ("refuted" if intl["mean"] >= 0 else "undecided")
    )
    return Outcome(
        status,
        {
            "international": intl,
            "credit": _nw(rh["credit"]),
            "EMLC_mean_centred_yield_rank": round(float(emlc_rank), 3),
            "EMLC_mean_centred_dollar_beta_rank": round(float(emlc_beta_rank), 3),
        },
        "negative = the high-yield funds fall when the dollar rises",
    )


@eda_check(
    link="failure:rates_rising",
    implication="High-dividend US equity funds trade as bond proxies (yield vs trailing beta to daily DGS10 changes)",
    refuted_if="rank correlation >= 0 in the US equity classes",
)
def fail_rates_rising(ctx):
    dy = _own_days("DGS10", ctx.ret.index).diff()
    beta = _beta_to(ctx, dy)
    rh = {
        c: _nw(s)
        for c, s in class_rhos(ctx.y, beta, ctx.groups, names=US_EQUITY).items()
    }
    neg = sum(v["mean"] < 0 for v in rh.values())
    status = "holds" if neg == 2 else ("refuted" if neg == 0 else "undecided")
    share = float(ctx.regimes["rates_rising"].reindex(ctx.dates).fillna(0).mean())
    return Outcome(
        status,
        {"by_class": rh, "share_rates_rising_month_ends": round(share, 3)},
        "negative = high-yield funds fall when the ten-year yield rises",
    )


@eda_check(
    link="failure:curve_inverted",
    implication="With an inverted curve the rates rank stops being a term-premium rank (yield vs trailing volatility)",
    refuted_if="no difference between curve_inverted and other month-ends",
)
def fail_curve_inverted(ctx):
    vol = _trailing_at(ctx, lambda w: w.std() * np.sqrt(252))[ctx.ranked]
    s = class_rhos(ctx.y, vol, ctx.groups, names=("rates",))["rates"]
    io = _in_out(s, ctx.regimes["curve_inverted"])
    ok = io["in"] is not None and io["in"] < io["out"]
    status = (
        "holds"
        if ok and io["out"] > 0
        else ("refuted" if io["in"] is not None and not ok else "undecided")
    )
    return Outcome(
        status,
        {"rates_yield_vs_vol": io},
        "positive outside expected, lower or negative inside",
    )


@eda_check(
    link="failure:post_2021",
    implication="Crowding after publication; only the count is read",
    refuted_if="— (count only)",
)
def fail_post_2021(ctx):
    st = ctx.regimes["post_2021"].reindex(ctx.dates).fillna(0).astype(bool)
    n = ctx.score.notna()
    per_class = {
        c: {
            "2021-12": int(n.loc[:TRAIN_END, cols].iloc[-1].sum()),
            "2025-09": int(n[cols].iloc[-1].sum()),
        }
        for c, cols in ctx.groups.items()
    }
    return Outcome(
        "undecided",
        {"post_2021_month_ends": int(st.sum()), "scored_names": per_class},
        "count only (plan)",
    )


@eda_check(
    link="failure:measurement",
    implication="Specials are rare enough that the yield reads the carry (share of ranked fund-months with a special in the window)",
    refuted_if="over 10% of fund-months in a class",
)
def fail_measurement(ctx):
    sp = ctx.yf["special"][ctx.ranked].where(ctx.score.notna())
    by = {c: round(float(sp[cols].stack().mean()), 4) for c, cols in ctx.groups.items()}
    bad = [c for c, v in by.items() if v > SPECIAL_WARN]
    return Outcome(
        "refuted" if bad else "holds",
        {"share_with_special": by, "classes_over_10pct": bad},
        "a special = a payment over 3x the median of the fund's previous 8 payments",
    )


# ----------------------------------------------------------------------------- points the card must settle
@eda_check(
    link="failure:coverage",
    implication="The distribution data cover the theme pool (theme stop condition: at least half of the 104 with 12 months of history in the train window)",
    refuted_if="under half of the 104 at 2021-12-31",
)
def coverage_by_year_class(ctx):
    have = ctx.yf[
        "yield"
    ].notna()  # 12 months of price history and a yield (0 when nothing paid)
    syms = set(ctx.actions["symbol"])
    ye = ctx.dates[ctx.dates.month == 12].append(pd.DatetimeIndex([ctx.dates[-1]]))
    table = {}
    for d in ye:
        row = {c: int(have.loc[d, cols].sum()) for c, cols in ctx.all_groups.items()}
        row["ranked_94"] = int(ctx.score.loc[d].notna().sum())
        row["all_104"] = int(have.loc[d].sum())
        table[str(d.date())] = row
    at_train = table[str(ctx.dates[ctx.dates <= TRAIN_END][-1].date())]["all_104"]
    share = at_train / len(ctx.tickers)
    return Outcome(
        "holds" if share >= 0.5 else "refuted",
        {
            "share_of_104_at_2021_12": round(share, 3),
            "funds_with_no_action_rows": sorted(set(ctx.tickers) - syms),
            "by_year_end": table,
        },
        "a fund counts once it has 12 months of price history; no payment gives a yield of 0",
    )


@eda_check(
    link="failure:pit",
    implication="The action dates are ex-dates: the as-traded close falls by about the payment on the date, not the day before",
    refuted_if="pooled slope on the date outside [-1.5, -0.5], or the day before outside [-0.3, 0.3]",
)
def pit_ex_date(ctx):
    close = ctx.close
    r = close.pct_change(fill_method=None)
    rows = []
    for a in ctx.actions[ctx.actions["dividend"] > 0].itertuples():
        if a.symbol not in close.columns or a.ex_date not in close.index:
            continue
        i = close.index.get_loc(a.ex_date)
        if i < 2:
            continue
        p0 = close[a.symbol].iloc[i - 1]
        p1 = close[a.symbol].iloc[i - 2]
        if not (np.isfinite(p0) and np.isfinite(p1)) or p0 <= 0:
            continue
        rows.append(
            (
                a.dividend / p0,
                r[a.symbol].iloc[i],
                a.dividend / p1,
                r[a.symbol].iloc[i - 1],
            )
        )
    x = pd.DataFrame(rows, columns=["y_on", "r_on", "y_before", "r_before"]).dropna()
    slope_on = float((x.r_on * x.y_on).sum() / (x.y_on**2).sum())
    slope_before = float((x.r_before * x.y_before).sum() / (x.y_before**2).sum())
    ok = -1.5 <= slope_on <= -0.5 and -0.3 <= slope_before <= 0.3
    return Outcome(
        "holds" if ok else "refuted",
        {
            "payments": int(len(x)),
            "slope_on_date": round(slope_on, 3),
            "slope_day_before": round(slope_before, 3),
            "median_payment_over_prior_close": round(float(x.y_on.median()), 5),
        },
        "slope of the close-to-close return on the payment over the prior close (through the origin)",
    )


@eda_check(
    link="failure:measurement",
    implication="Capital-gains distributions are a small share of the window's distributions (they are excluded from the score)",
    refuted_if="— (reported; the score excludes them)",
)
def noise_capital_gains(ctx):
    cg = ctx.yf["cg_share"][ctx.ranked].where(ctx.score.notna())
    by = {c: round(float(cg[cols].stack().mean()), 4) for c, cols in ctx.groups.items()}
    by_year = (
        cg.stack()
        .groupby(level=0)
        .mean()
        .groupby(lambda d: d.year)
        .mean()
        .round(4)
        .to_dict()
    )
    return Outcome(
        "undecided", {"mean_share_by_class": by, "by_year": by_year}, "reported"
    )


@eda_check(
    link="failure:measurement",
    implication="Specials by class and year",
    refuted_if="— (reported; over 10% of fund-months in a class is a warning, see fail_measurement)",
)
def noise_specials(ctx):
    a = ctx.actions[
        (ctx.actions["dividend"] > 0) & ctx.actions["symbol"].isin(ctx.ranked)
    ]
    cnt = {}
    for t, g in a.sort_values("ex_date").groupby("symbol"):
        dv = g["dividend"].to_numpy()
        for k in range(len(dv)):
            prev = dv[max(0, k - 8) : k]
            if len(prev) >= SPECIAL_MIN_PRIOR and dv[k] > SPECIAL_MULT * np.median(
                prev
            ):
                c = ctx.cls[t]
                yr = int(g["ex_date"].iloc[k].year)
                cnt.setdefault(c, {}).setdefault(yr, 0)
                cnt[c][yr] += 1
    total = {c: int(sum(v.values())) for c, v in cnt.items()}
    return Outcome(
        "undecided", {"specials_by_class": total, "by_class_year": cnt}, "reported"
    )


@eda_check(
    link="failure:measurement",
    implication="Payment frequency per fund (monthly, quarterly, semiannual, annual, none)",
    refuted_if="— (reported)",
)
def noise_frequency(ctx):
    n = ctx.yf["n_pay"][ctx.ranked].where(ctx.score.notna())
    mode = n.apply(lambda s: s.dropna().mode().iloc[0] if s.notna().any() else np.nan)

    def label(k):
        if not np.isfinite(k):
            return "no history"
        if k >= 10:
            return "monthly"
        if k >= 3:
            return "quarterly"
        if k == 2:
            return "semiannual"
        if k == 1:
            return "annual"
        return "none"

    lab = mode.map(label)
    by = {c: lab[cols].value_counts().to_dict() for c, cols in ctx.groups.items()}
    zero = ctx.y.where(ctx.score.notna()) == 0
    zero_share = {
        c: round(float(zero[cols].stack().mean()), 4) for c, cols in ctx.groups.items()
    }
    return Outcome(
        "undecided",
        {"modal_frequency_by_class": by, "share_zero_yield": zero_share},
        "reported",
    )


@eda_check(
    link="failure:measurement",
    implication="TIP's inflation accrual makes its yield swing against the rates class",
    refuted_if="— (reported; TIP stays in)",
)
def noise_tips_accrual(ctx):
    rates = ctx.groups["rates"]
    tip = ctx.y["TIP"]
    med = ctx.y[rates].median(axis=1)
    ye = ctx.dates[ctx.dates.month == 12]
    rows = {
        str(d.year): {
            "TIP": round(float(tip.loc[d]), 4),
            "rates_median": round(float(med.loc[d]), 4),
        }
        for d in ye
        if np.isfinite(tip.loc[d])
    }
    return Outcome("undecided", {"year_end": rows}, "reported")


@eda_check(
    link="failure:measurement",
    implication="Per-share amounts are continuous across splits once restated",
    refuted_if="a jump over 50% at a split (median of 4 payments after over 4 before, restated)",
)
def split_check(ctx):
    a = ctx.actions
    out, bad = [], []
    for s in a[
        a["split_ratio"].notna() & ~a["split_ratio"].isin([0.0, 1.0])
    ].itertuples():
        if s.symbol not in ctx.ranked:
            continue
        d = a[(a["symbol"] == s.symbol) & (a["dividend"] > 0)].sort_values("ex_date")
        before = d[d["ex_date"] < s.ex_date]["dividend"].tail(4) / s.split_ratio
        after = d[d["ex_date"] > s.ex_date]["dividend"].head(4)
        if len(before) < 2 or len(after) < 2:
            continue
        jump = float(after.median() / before.median())
        out.append(
            {
                "symbol": s.symbol,
                "date": str(s.ex_date.date()),
                "ratio": s.split_ratio,
                "after_over_before": round(jump, 2),
            }
        )
        if abs(jump - 1) > 0.5:
            bad.append(s.symbol)
    return Outcome(
        "refuted" if bad else "holds",
        {"splits_checked": len(out), "jumps_over_50pct": bad, "rows": out},
        "restated = each payment before the split divided by the split ratio",
    )


@eda_check(
    link="returns",
    implication="Pass probability at the measured breadth, against the screen's baselines (plan §6)",
    refuted_if="power_measured < 0.20",
)
def power_measured(ctx):
    pw = getattr(ctx, "power", None) or _power(ctx)
    return Outcome(
        "holds" if pw["power_measured"] >= POWER_LINE else "refuted",
        pw,
        "P_measured = min(P_table, Phi((IC_prior - 0.024) / sigma)); descriptive, no forward return read",
    )


# ----------------------------------------------------------------------------- post hoc (2026-12-09, after run 1)
@eda_check(
    link="failure:measurement",
    implication="POST HOC: the jumps split_check found are real changes in payments, not amounts in the wrong per-share basis "
    "(the close falls by about the recorded payment both before and after each split)",
    refuted_if="the pooled close-drop slope on the payments in the two years before a split is outside [-1.5, -0.5]",
    post_hoc=True,
)
def posthoc_split_basis(ctx):
    close = ctx.close
    r = close.pct_change(fill_method=None)
    a = ctx.actions
    rows = []
    for s in a[
        a["split_ratio"].notna() & ~a["split_ratio"].isin([0.0, 1.0])
    ].itertuples():
        if s.symbol not in ctx.ranked:
            continue
        d = a[(a["symbol"] == s.symbol) & (a["dividend"] > 0)]
        out = {"symbol": s.symbol, "date": str(s.ex_date.date())}
        for side, sel in (
            (
                "before",
                (d["ex_date"] < s.ex_date)
                & (d["ex_date"] >= s.ex_date - pd.Timedelta(days=730)),
            ),
            (
                "after",
                (d["ex_date"] > s.ex_date)
                & (d["ex_date"] <= s.ex_date + pd.Timedelta(days=730)),
            ),
        ):
            ys, rs = [], []
            for p in d[sel].itertuples():
                if p.ex_date not in close.index:
                    continue
                i = close.index.get_loc(p.ex_date)
                p0 = close[s.symbol].iloc[i - 1]
                if np.isfinite(p0) and p0 > 0 and np.isfinite(r[s.symbol].iloc[i]):
                    ys.append(p.dividend / p0)
                    rs.append(r[s.symbol].iloc[i])
            ys, rs = np.array(ys), np.array(rs)
            out[side] = (
                round(float((rs * ys).sum() / (ys**2).sum()), 2) if len(ys) else None
            )
            out[f"n_{side}"] = int(len(ys))
        rows.append(out)
    pre = [x for x in rows if x["before"] is not None]
    bad = [x["symbol"] for x in pre if not -1.5 <= x["before"] <= -0.5]
    return Outcome(
        "refuted" if len(bad) > len(pre) / 2 else "holds",
        {"splits": len(rows), "before_outside_band": bad, "rows": rows},
        "one fund's slope over a few payments is noisy (a day's return is several times a payment); read the count",
    )


@eda_check(
    link="failure:measurement",
    implication="POST HOC: the vendor folds capital-gains distributions into dividends (no capital_gain rows), so specials are "
    "mostly year-end gains distributions",
    refuted_if="capital_gain rows exist for the ranked funds, or under half of the specials are in December",
    post_hoc=True,
)
def posthoc_capital_gains_in_dividends(ctx):
    a = ctx.actions[ctx.actions["symbol"].isin(ctx.ranked)]
    n_cg = int((a["capital_gain"] > 0).sum())
    d = a[a["dividend"] > 0].sort_values(["symbol", "ex_date"])
    months = []
    for _, g in d.groupby("symbol"):
        dv = g["dividend"].to_numpy()
        for k in range(len(dv)):
            prev = dv[max(0, k - 8) : k]
            if len(prev) >= SPECIAL_MIN_PRIOR and dv[k] > SPECIAL_MULT * np.median(
                prev
            ):
                months.append(int(g["ex_date"].iloc[k].month))
    dec = float(np.mean([m == 12 for m in months])) if months else float("nan")
    return Outcome(
        "holds" if n_cg == 0 and dec >= 0.5 else "refuted",
        {
            "capital_gain_rows_ranked": n_cg,
            "specials": len(months),
            "share_of_specials_in_december": round(dec, 3),
        },
        "a year-end special in an equity fund is usually a capital-gains distribution",
    )


# ----------------------------------------------------------------------------- panels P1/P4/P5/P8 (plan §3)
def panels(ctx) -> dict:
    out = {}
    # P1
    first_px = ctx.close.apply(lambda c: c.first_valid_index())
    a = ctx.actions[ctx.actions["dividend"] > 0]
    first_div = a.groupby("symbol")["ex_date"].min()
    per_year = (
        a.groupby(["symbol", a["ex_date"].dt.year]).size().groupby("symbol").median()
    )
    out["P1"] = {
        "first_price_by_class": {
            c: str(min(first_px[cols]).date())
            + " .. "
            + str(max(first_px[cols]).date())
            for c, cols in ctx.all_groups.items()
        },
        "first_distribution_by_class": {
            c: str(first_div.reindex(cols).min().date())
            + " .. "
            + str(first_div.reindex(cols).max().date())
            for c, cols in ctx.all_groups.items()
            if first_div.reindex(cols).notna().any()
        },
        "funds_with_no_cash_distribution": sorted(
            set(ctx.tickers) - set(first_div.index)
        ),
        "median_payments_per_year_by_class": {
            c: round(float(per_year.reindex(cols).median()), 1)
            for c, cols in ctx.all_groups.items()
        },
        "scored_names_by_month": {
            str(d.date()): int(v)
            for d, v in ctx.score.notna().sum(axis=1).items()
            if d.month == 12
        },
        "median_yield_by_class": {
            c: round(float(ctx.y[cols].stack().median()), 4)
            for c, cols in ctx.groups.items()
        },
    }
    # P4
    st = ctx.regimes.reindex(ctx.dates).fillna(0)
    out["P4"] = {
        "share_of_month_ends": {k: round(float(st[k].mean()), 3) for k in REGIMES},
        "spread_by_class_mean": {
            c: round(float(_tercile_spread(ctx.y, cols).mean()), 4)
            for c, cols in ctx.groups.items()
        },
    }
    # P5
    top = ctx.score > 1 / 6
    bot = ctx.score < -1 / 6
    comp = {}
    for c, cols in ctx.groups.items():
        t = top[cols].sum().sort_values(ascending=False)
        b = bot[cols].sum().sort_values(ascending=False)
        n = ctx.score[cols].notna().sum()
        comp[c] = {
            "most_in_top_third": {
                f"{k}:{ctx.cmap[k][1]}": round(float(t[k] / n[k]), 2)
                for k in t.index[:4]
                if n[k]
            },
            "most_in_bottom_third": {
                f"{k}:{ctx.cmap[k][1]}": round(float(b[k] / n[k]), 2)
                for k in b.index[:4]
                if n[k]
            },
            "turnover_mean_abs_change": round(
                float(ctx.score[cols].diff().abs().stack().mean()), 3
            ),
        }
    out["P5"] = comp
    # P8
    from knowledge.shared.eda.panels import redundancy

    tr_me = ctx.tr.reindex(ctx.dates, method="ffill")
    mom_u = (ctx.tr.shift(21) / ctx.tr.shift(252) - 1).reindex(ctx.dates)
    inv_vol = -(ctx.ret.rolling(252, min_periods=126).std()).reindex(ctx.dates)
    mom_wc = wc_centred(mom_u[ctx.ranked], ctx.groups)
    rev5 = wc_centred((tr_me / tr_me.shift(60) - 1)[ctx.ranked], ctx.groups)
    chars = {
        "momentum_12_1 (universe-wide, baseline)": mom_u[ctx.ranked],
        "inverse_vol (universe-wide, baseline)": inv_vol[ctx.ranked],
        "momentum_12_1 within class (IDEA-072)": mom_wc,
        "five-year past return within class (IDEA-062)": rev5,
    }
    red = redundancy(ctx.score, chars, classes=ctx.cls)
    out["P8"] = {
        "table": red["table"].round(3).reset_index().to_dict(orient="records"),
        "residual_share_mean": round(red["residual_share_mean"], 3),
    }
    return out


def figures(ctx) -> list:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig_dir = HERE / "figures"
    fig_dir.mkdir(exist_ok=True)
    paths = []
    # 1 coverage
    n = ctx.score.notna()
    counts = pd.DataFrame({c: n[cols].sum(axis=1) for c, cols in ctx.groups.items()})
    ax = counts.plot.area(figsize=(9, 4), lw=0)
    ax.set_title(
        "IDEA-083: funds with a within-class yield score, by class (month-ends)"
    )
    ax.set_ylabel("funds scored")
    ax.axvline(TRAIN_END, color="k", ls="--", lw=0.8)
    p = fig_dir / "coverage_by_class.png"
    plt.tight_layout()
    plt.savefig(p, dpi=110)
    plt.close()
    paths.append(p)
    # 2 median yield by class
    med = (
        pd.DataFrame({c: ctx.y[cols].median(axis=1) for c, cols in ctx.groups.items()})
        * 100
    )
    ax = med.plot(figsize=(9, 4))
    ax.set_title("IDEA-083: median trailing 12-month distribution yield by class (%)")
    ax.set_ylabel("%")
    p = fig_dir / "median_yield_by_class.png"
    plt.tight_layout()
    plt.savefig(p, dpi=110)
    plt.close()
    paths.append(p)
    # 3 within-class spread
    sp = (
        pd.DataFrame(
            {c: _tercile_spread(ctx.y, cols) for c, cols in ctx.groups.items()}
        )
        * 100
    )
    ax = sp.plot(figsize=(9, 4))
    st = ctx.regimes["vol_spike"].reindex(ctx.dates).fillna(0).astype(bool)
    for d in st[st].index:
        ax.axvspan(
            d - pd.Timedelta(days=15), d + pd.Timedelta(days=15), color="0.85", lw=0
        )
    ax.set_title(
        "IDEA-083: yield gap, top third minus bottom third inside each class (%; gray = vol_spike)"
    )
    ax.set_ylabel("yield points, %")
    p = fig_dir / "yield_gap_by_class.png"
    plt.tight_layout()
    plt.savefig(p, dpi=110)
    plt.close()
    paths.append(p)
    return [str(x.relative_to(HERE)) for x in paths]


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "panels":
        c = build_context()
        res = panels(c)
        res["figures"] = figures(c)
        res["signoffs_used"] = c.used
        (HERE / "data").mkdir(exist_ok=True)
        (HERE / "data" / "panels.json").write_text(
            json.dumps(res, indent=1, default=str) + "\n"
        )
        print(json.dumps(res, indent=1, default=str)[:6000])
