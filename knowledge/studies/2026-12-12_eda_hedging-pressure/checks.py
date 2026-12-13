"""IDEA-061 EDA — the card's own analyses (design §3a). One @eda_check per row of eda_plan.md §2.

All descriptive: nothing pairs the score with returns that come after it. Definitions (hedging pressure, the
score, when a report may be used, month ends, the carry rank, momentum, regimes) are the ones fixed in
eda_plan.md before any data run (commit d69f338).
"""

from __future__ import annotations

import json
import warnings
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd

from alpha_research.quant_data.futures.continuous import build_continuous, load_chain
from alpha_research.quant_data.futures.curve_features import curve_features
from alpha_research.quant_data.futures.returns import continuous_returns
from alpha_research.quant_data.futures.spec import get_spec
from alpha_research.quant_data.pipelines.ingest_cftc_cot import load_cot
from knowledge.shared.eda.checks import Outcome, eda_check
from knowledge.shared.eda.data import check_clock, load_regimes

HERE = Path(__file__).parent
G56 = HERE.parent / "2026-12-07_cme_ext_breadth" / "results.json"

#: root -> (CFTC contract market code, class); every CME commodity root with prices from 2010-06
MARKETS = {
    "CL": ("067651", "energy"),
    "NG": ("023651", "energy"),
    "HO": ("022651", "energy"),
    "RB": ("111659", "energy"),
    "BZ": ("06765T", "energy"),
    "GC": ("088691", "metals"),
    "SI": ("084691", "metals"),
    "HG": ("085692", "metals"),
    "PL": ("076651", "metals"),
    "PA": ("075651", "metals"),
    "ZC": ("002602", "grains"),
    "ZS": ("005602", "grains"),
    "ZW": ("001602", "grains"),
    "ZM": ("026603", "grains"),
    "ZL": ("007601", "grains"),
    "ZO": ("004603", "grains"),
    "ZR": ("039601", "grains"),
    "LE": ("057642", "livestock"),
    "HE": ("054642", "livestock"),
    "GF": ("061641", "livestock"),
}
ROOTS = list(MARKETS)
CODE = {r: v[0] for r, v in MARKETS.items()}
ROOT_OF = {v[0]: r for r, v in MARKETS.items()}
CLASSES = {r: v[1] for r, v in MARKETS.items()}
#: breadth count only (eda_plan.md, Inputs)
BREADTH_COMMODITY = {
    "KE": "001612",
    "CC": "073732",
    "KC": "083731",
    "SB": "080732",
    "CT": "033661",
}
BREADTH_FINANCIAL = {
    "ES": "13874A",
    "NQ": "209742",
    "YM": "124603",
    "EMD": "33874A",
    "NKD": "240741",
    "RTY": "239742",
    "ZT": "042601",
    "ZF": "044601",
    "ZN": "043602",
    "ZB": "020601",
    "UB": "020604",
    "TN": "043607",
    "ZQ": "045601",
    "SR3": "134741",
    "6E": "099741",
    "6J": "097741",
    "6B": "096742",
    "6A": "232741",
    "6C": "090741",
    "6S": "092741",
    "6N": "112741",
    "6M": "095741",
}
REGIMES = ["equity_bear", "dollar_rally", "post_2021", "vol_spike", "high_vol"]

POSITIONS_START = pd.Timestamp("2006-06-13")
PRICE_START = "2010-06-01"
USE_LAG = np.timedelta64(7, "D")
#: (first as-of, last as-of, used from): reports published weeks late in two federal shutdowns
SHUTDOWNS = [
    ("2013-10-01", "2013-11-19", "2013-12-02"),
    ("2018-12-25", "2019-03-12", "2019-03-25"),
]
WINDOW_DAYS, MIN_WEEKS = 364, 46
MIN_NAMES = 15
MIN_MONTH_DAYS = 15
SCORE_ROWS = ("2007-06", "2025-09")

DISAGG = {
    "oi": "open_interest_all",
    "pm_l": "prod_merc_positions_long_all",
    "pm_s": "prod_merc_positions_short_all",
    "sd_l": "swap_positions_long_all",
    "sd_s": "swap_positions_short_all",
    "sd_sp": "swap_positions_spread_all",
    "mm_l": "m_money_positions_long_all",
    "mm_s": "m_money_positions_short_all",
    "mm_sp": "m_money_positions_spread_all",
    "or_l": "other_rept_positions_long_all",
    "or_s": "other_rept_positions_short_all",
    "or_sp": "other_rept_positions_spread_all",
    "nr_l": "nonrept_positions_long_all",
    "nr_s": "nonrept_positions_short_all",
}
LEGACY = {
    "oi": "open_interest_all",
    "c_l": "commercial_positions_long_all",
    "c_s": "commercial_positions_short_all",
}


# --------------------------------------------------------------------------- positions


def _cot_rows(report: str, codes: dict, when: pd.Timestamp, cols: dict) -> pd.DataFrame:
    """One row per (root, as-of date) for the given codes, as-of dates from 2006-06-13 to the clock."""
    raw = load_cot(report)
    raw = raw[raw["cftc_contract_market_code"].isin(list(codes.values()))].copy()
    raw["report_date"] = pd.to_datetime(raw["report_date"])
    raw = raw[(raw["report_date"] >= POSITIONS_START) & (raw["report_date"] <= when)]
    back = {v: k for k, v in codes.items()}
    raw["root"] = raw["cftc_contract_market_code"].map(back)
    keep = ["root", "report_date", "market_and_exchange_names"] + list(cols.values())
    out = raw[keep].rename(columns={v: k for k, v in cols.items()})
    for k in cols:
        out[k] = pd.to_numeric(out[k], errors="coerce")
    return out.sort_values(["root", "report_date"])


def _weekly(rows: pd.DataFrame, values: pd.Series) -> pd.DataFrame:
    """As-of date x root."""
    w = rows.assign(v=values.to_numpy()).pivot_table(
        index="report_date", columns="root", values="v", aggfunc="last"
    )
    return w.reindex(columns=ROOTS).sort_index()


def usable_from(asof: pd.DatetimeIndex) -> np.ndarray:
    """First date a report can be used: as-of + 7 days; the two shutdown windows later (eda_plan.md)."""
    a = asof.to_numpy("datetime64[ns]")
    use = a + USE_LAG
    for lo, hi, d in SHUTDOWNS:
        inside = (a >= np.datetime64(lo)) & (a <= np.datetime64(hi))
        use = np.where(inside, np.maximum(use, np.datetime64(d)), use)
    assert np.all(
        np.diff(use) >= np.timedelta64(0, "D")
    ), "usable dates must not go back"
    return use


def score_at(hp: pd.DataFrame, sessions: pd.DatetimeIndex) -> pd.DataFrame:
    """S at each session: mean of the usable weekly HP of the latest 52 report weeks (364 days back from the latest
    usable as-of date); missing below 46 weeks."""
    dates = hp.index.to_numpy("datetime64[ns]")
    use = usable_from(hp.index)
    values = hp.to_numpy(float)
    out = np.full((len(sessions), hp.shape[1]), np.nan)
    for i, t in enumerate(sessions):
        last = np.searchsorted(use, np.datetime64(t), side="right")
        if last == 0:
            continue
        first = np.searchsorted(
            dates, dates[last - 1] - np.timedelta64(WINDOW_DAYS, "D"), side="right"
        )
        win = values[first:last]
        n = np.isfinite(win).sum(axis=0)
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", RuntimeWarning)
            mean = np.nanmean(win, axis=0)
        out[i] = np.where(n >= MIN_WEEKS, mean, np.nan)
    return pd.DataFrame(out, index=sessions, columns=hp.columns)


# --------------------------------------------------------------------------- prices


def _root(root: str, when: pd.Timestamp) -> SimpleNamespace:
    """Held-contract daily returns and the curve carry (IDEA-067's loader, FUT-KI-5 workaround)."""
    prices, liquidity = load_chain(root, PRICE_START, when)
    spec = get_spec(root)
    # dated="available": the index this study was recorded on (G111)
    cs = build_continuous(prices, liquidity, spec)
    ret = continuous_returns(cs, dated="available").dropna()
    curve = curve_features(prices, liquidity, spec)
    carry = curve["carry"]
    carry = carry[~carry.index.duplicated(keep="last")].sort_index()
    return SimpleNamespace(ret=ret[ret.index <= when], carry=carry[carry.index <= when])


def _month_end_rows(frame: pd.DataFrame) -> pd.DataFrame:
    """The last row of each calendar month, indexed by month."""
    month = frame.index.to_period("M")
    last = ~pd.Series(month).duplicated(keep="last").to_numpy()
    out = frame.iloc[np.flatnonzero(last)]
    out.index = month[last]
    return out


def _monthly(r: pd.DataFrame) -> pd.DataFrame:
    month = r.index.to_period("M")
    value = np.expm1(np.log1p(r).groupby(month).sum(min_count=1))
    return value.where(r.groupby(month).count() >= MIN_MONTH_DAYS)


def _month_end_carry(c: pd.Series) -> pd.Series:
    c = c.dropna()
    g = c.groupby(c.index.to_period("M"))
    return g.last().where(g.count() >= MIN_MONTH_DAYS)


def within_class_rank(panel: pd.DataFrame, classes: dict) -> pd.DataFrame:
    """Centred within-class rank (r - (n+1)/2)/(n-1), classes with two or more names in the row (IDEA-067)."""
    cls = pd.Series(classes)
    out = pd.DataFrame(np.nan, index=panel.index, columns=panel.columns)
    for c in cls.unique():
        cols = [r for r in panel.columns if cls.get(r) == c]
        sub = panel[cols]
        n = sub.notna().sum(axis=1)
        w = sub.rank(axis=1).sub((n + 1) / 2, axis=0).div(n - 1, axis=0)
        out[cols] = w.where(n >= 2, axis=0)
    return out


def month_end_sessions(ret: pd.DataFrame, when: pd.Timestamp) -> pd.DatetimeIndex:
    """Last session of each month: the union calendar of the 20 roots; before their prices start (2010-06), the
    last weekday of the month (no price calendar exists there)."""
    union = ret.index[ret.notna().any(axis=1)]
    price_ends = pd.DatetimeIndex(
        pd.Series(union, index=union).groupby(union.to_period("M")).max().to_numpy()
    )
    early = pd.date_range(POSITIONS_START, union.min(), freq="BME")
    early = early[early.to_period("M") < union.min().to_period("M")]
    out = early.append(price_ends)
    return out[out <= when]


# --------------------------------------------------------------------------- context


def build_context(clock=None):
    """Everything the checks read, loaded once (lake only, cut at the cutoff)."""
    when = check_clock(clock)
    rows = _cot_rows("disaggregated", CODE, when, DISAGG)
    leg = _cot_rows("legacy", CODE, when, LEGACY)
    oi = _weekly(rows, rows["oi"])
    net = {
        "PM": _weekly(rows, (rows["pm_l"] - rows["pm_s"]) / rows["oi"]),
        "SD": _weekly(rows, (rows["sd_l"] - rows["sd_s"]) / rows["oi"]),
        "MM": _weekly(rows, (rows["mm_l"] - rows["mm_s"]) / rows["oi"]),
        "OR": _weekly(rows, (rows["or_l"] - rows["or_s"]) / rows["oi"]),
        "NR": _weekly(rows, (rows["nr_l"] - rows["nr_s"]) / rows["oi"]),
    }
    hp = _weekly(rows, (rows["pm_s"] - rows["pm_l"]) / (rows["pm_s"] + rows["pm_l"]))
    hp_leg = _weekly(leg, (leg["c_s"] - leg["c_l"]) / (leg["c_s"] + leg["c_l"]))
    mm_long = _weekly(rows, rows["mm_l"] / rows["oi"])
    mm_gross = _weekly(
        rows, (rows["mm_l"] + rows["mm_s"] + 2 * rows["mm_sp"]) / (2 * rows["oi"])
    )

    prices = {r: _root(r, when) for r in ROOTS}
    es = _root("ES", when).ret
    ret = pd.DataFrame({r: x.ret for r, x in prices.items()}).sort_index()
    ret = ret[ret.index <= when]
    sessions = month_end_sessions(ret, when)
    S = score_at(hp, sessions)
    S.index = S.index.to_period("M")
    S_leg = score_at(hp_leg, sessions)
    S_leg.index = S_leg.index.to_period("M")

    own = {r: x.ret.dropna() for r, x in prices.items()}
    lr = {r: np.log1p(s) for r, s in own.items()}
    vol = pd.DataFrame(
        {
            r: s.rolling(252, min_periods=230).std() * np.sqrt(252)
            for r, s in own.items()
        }
    ).sort_index()
    mom = pd.DataFrame(
        {
            r: np.expm1(s.rolling(231, min_periods=210).sum().shift(21))
            for r, s in lr.items()
        }
    ).sort_index()
    r252 = pd.DataFrame(
        {r: np.expm1(s.rolling(252, min_periods=230).sum()) for r, s in lr.items()}
    ).sort_index()
    beta = {}
    for r, s in own.items():
        both = pd.concat([s, es], axis=1, join="inner").dropna()
        cov = both.iloc[:, 0].rolling(252, min_periods=230).cov(both.iloc[:, 1])
        var = both.iloc[:, 1].rolling(252, min_periods=230).var()
        beta[r] = cov / var
    beta = pd.DataFrame(beta).sort_index()

    def me(frame):
        return _month_end_rows(frame.reindex(ret.index).ffill(limit=5))

    vol_m, mom_m, r252_m, beta_m = me(vol), me(mom), me(r252), me(beta)
    carry_m = pd.DataFrame(
        {r: _month_end_carry(x.carry) for r, x in prices.items()}
    ).sort_index()
    carry12 = carry_m.rolling(12, min_periods=10).mean()
    carry_score = (carry12 / vol_m.reindex(carry12.index)).reindex(columns=ROOTS)
    carry_rank = within_class_rank(carry_score, CLASSES)
    mret = _monthly(ret)

    regimes = load_regimes(REGIMES, start="2006-01-01", clock=when)
    in_state = regimes.groupby(regimes.index.to_period("M")).mean() > 0.5
    return SimpleNamespace(
        clock=when,
        rows=rows,
        legacy_rows=leg,
        oi=oi,
        net=net,
        hp=hp,
        hp_leg=hp_leg,
        mm_long=mm_long,
        mm_gross=mm_gross,
        prices=prices,
        ret=ret,
        es=es,
        sessions=sessions,
        S=S,
        S_leg=S_leg,
        vol_m=vol_m,
        mom_m=mom_m,
        r252_m=r252_m,
        beta_m=beta_m,
        carry_m=carry_m,
        carry_score=carry_score,
        carry_rank=carry_rank,
        mret=mret,
        regimes=regimes,
        in_state=in_state,
    )


# --------------------------------------------------------------------------- helpers


def _r(x, n: int = 3):
    return None if x is None or not np.isfinite(x) else round(float(x), n)


def _months(frame: pd.DataFrame, lo: str, hi: str) -> pd.DataFrame:
    return frame.loc[pd.Period(lo, "M") : pd.Period(hi, "M")]


def scored(
    S: pd.DataFrame, lo: str = SCORE_ROWS[0], hi: str = SCORE_ROWS[1]
) -> pd.DataFrame:
    """Month ends with 15 or more scored roots."""
    x = _months(S, lo, hi)
    return x[x.notna().sum(axis=1) >= MIN_NAMES]


def rank_corr(a: pd.Series, b: pd.Series, min_names: int = MIN_NAMES) -> float:
    both = pd.concat([a, b], axis=1).dropna()
    if len(both) < min_names:
        return np.nan
    return both.iloc[:, 0].rank().corr(both.iloc[:, 1].rank())


def monthly_rank_corr(a: pd.DataFrame, b: pd.DataFrame) -> pd.Series:
    idx = a.index.intersection(b.index)
    return pd.Series(
        {t: rank_corr(a.loc[t], b.loc[t]) for t in idx}, dtype=float
    ).dropna()


def residual_share(
    y: pd.DataFrame, chars: dict, classes: dict | None = None
) -> pd.Series:
    """Per month end: residual variance over total of the score's ranks regressed on the characteristics' ranks
    (plus class dummies), the method of ``panels.redundancy`` at every month end."""
    out = {}
    dummies = None
    if classes:
        dummies = pd.get_dummies(pd.Series(classes), drop_first=True, dtype=float)
    for t in y.index:
        if any(t not in c.index for c in chars.values()):
            continue
        d = pd.concat(
            [y.loc[t].rank(pct=True).rename("y")]
            + [c.loc[t].rank(pct=True).rename(k) for k, c in chars.items()],
            axis=1,
        )
        if dummies is not None:
            d = pd.concat([d, dummies], axis=1)
        d = d.dropna()
        if len(d) < max(MIN_NAMES, d.shape[1] + 2):
            continue
        X = np.column_stack([np.ones(len(d)), d.drop(columns="y").to_numpy()])
        coef, *_ = np.linalg.lstsq(X, d["y"].to_numpy(), rcond=None)
        res = d["y"].to_numpy() - X @ coef
        tot = float(((d["y"] - d["y"].mean()) ** 2).sum())
        if tot > 0:
            out[t] = float((res**2).sum() / tot)
    return pd.Series(out, dtype=float)


def effective_bets(m: pd.DataFrame, demean: bool) -> float:
    x = m.dropna()
    if demean:
        x = x.sub(x.mean(axis=1), axis=0)
    lam = np.clip(np.linalg.eigvalsh(np.corrcoef(x.to_numpy().T)), 0, None)
    return float(lam.sum() ** 2 / (lam**2).sum())


def mean_pair_corr(r: pd.DataFrame, min_periods: int = 20) -> float:
    c = r.corr(min_periods=min_periods).to_numpy()
    iu = np.triu_indices_from(c, k=1)
    return float(np.nanmean(c[iu]))


def by_class(series: pd.Series) -> dict:
    return {
        c: _r(series[[r for r in ROOTS if CLASSES[r] == c]].median())
        for c in ("energy", "metals", "grains", "livestock")
    }


def absorbed(ctx) -> pd.DataFrame:
    """Per root, on weekly changes: absorbed share and the two correlations (row 2)."""
    out = {}
    for r in ROOTS:
        d = (
            pd.DataFrame({k: ctx.net[k][r] for k in ("PM", "MM", "SD")})
            .dropna()
            .diff()
            .dropna()
        )
        if len(d) < 100:
            continue
        v = d["PM"].var()
        out[r] = {
            "absorbed": float(np.cov(-d["PM"], d["MM"] + d["SD"])[0, 1] / v),
            "corr_mm": float(d["PM"].corr(d["MM"])),
            "corr_sd": float(d["PM"].corr(d["SD"])),
            "weeks": len(d),
        }
    return pd.DataFrame(out).T


def net_short_share(ctx) -> pd.Series:
    hp = ctx.hp
    return (hp > 0).sum() / hp.notna().sum()


# --------------------------------------------------------------------------- the checks (eda_plan.md §2)


@eda_check(
    link="who",
    implication="Producers who sell output forward make the producer-merchant class net short in most "
    "commodities most of the time",
    refuted_if="fewer than 10 of 20 roots net short in 60% or more of weeks",
)
def physical_hedgers_are_net_short(ctx):
    share = net_short_share(ctx)
    n60 = int((share >= 0.6).sum())
    status = "holds" if n60 >= 14 else "refuted" if n60 < 10 else "undecided"
    below = {r: _r(v, 2) for r, v in share.items() if v < 0.6}
    return Outcome(
        status,
        {
            "roots_net_short_60pct": n60,
            "of": len(share),
            "median_share_of_weeks": _r(share.median()),
            "below_60pct": below,
            "by_class_median_share": by_class(share),
        },
        f"{n60} of {len(share)} roots have the producer-merchant class net short in 60% or more of weeks",
    )


@eda_check(
    link="pressure",
    implication="The hedgers' changes are taken by managed money and swap dealers, not by small or other traders",
    refuted_if="median absorbed share under 0.5",
)
def speculators_and_swap_dealers_absorb_hedging(ctx):
    a = absorbed(ctx)
    med = float(a["absorbed"].median())
    status = "holds" if med >= 0.7 else "refuted" if med < 0.5 else "undecided"
    return Outcome(
        status,
        {
            "median_absorbed_share": _r(med),
            "median_corr_pm_mm": _r(a["corr_mm"].median()),
            "median_corr_pm_sd": _r(a["corr_sd"].median()),
            "roots_absorbed_under_0_5": sorted(a.index[a["absorbed"] < 0.5].tolist()),
            "by_class_absorbed": by_class(a["absorbed"]),
            "by_class_corr_mm": by_class(a["corr_mm"]),
            "by_class_corr_sd": by_class(a["corr_sd"]),
        },
        f"managed money and swap dealers take a median {med:.2f} of the hedgers' weekly changes",
    )


def spike_weeks(ctx) -> pd.Series:
    """Report weeks holding a vol_spike session (sessions after the previous as-of date up to this one)."""
    spike = ctx.regimes["vol_spike"]
    spike = spike[spike > 0].index
    dates = ctx.hp.index
    prev = dates.to_series().shift(1)
    out = pd.Series(False, index=dates)
    for t, p in zip(dates, prev):
        lo = p if pd.notna(p) else t - pd.Timedelta(days=7)
        out[t] = bool(((spike > lo) & (spike <= t)).any())
    return out


@eda_check(
    link="pressure",
    implication="The capital that takes the long is limited and leaves in a crash",
    refuted_if="after-spike mean 4-week change of managed money long no lower than the rest",
)
def speculative_capital_leaves_in_crashes(ctx):
    mm = ctx.mm_long
    chg = mm.shift(-4) - mm
    sw = spike_weeks(ctx).reindex(chg.index).fillna(False).astype(bool)
    after = chg[sw.to_numpy()].stack().dropna()
    rest = chg[~sw.to_numpy()].stack().dropna()
    diff = float(after.mean() - rest.mean())
    per_root = (chg[sw.to_numpy()].mean() - chg[~sw.to_numpy()].mean()).dropna()
    status = "holds" if diff <= -0.01 else "refuted" if diff >= 0 else "undecided"
    return Outcome(
        status,
        {
            "mean_4wk_change_after_spike": _r(after.mean(), 4),
            "mean_4wk_change_other": _r(rest.mean(), 4),
            "difference": _r(diff, 4),
            "spike_weeks": int(sw.sum()),
            "roots_lower_after_spike": int((per_root < 0).sum()),
            "of": len(per_root),
        },
        f"managed money long changes by {diff:+.4f} of open interest more after a spike week than otherwise",
    )


def lean_persistence(ctx) -> dict:
    S = scored(ctx.S)
    ac = {}
    for lag in (1, 3, 6, 12):
        ac[lag] = pd.Series(
            {
                t: rank_corr(S.loc[t], S.loc[t - lag])
                for t in S.index
                if t - lag in S.index
            },
            dtype=float,
        ).dropna()
    R = S.rank(axis=1, pct=True)
    long = R.stack().dropna()
    grand = long.mean()
    tot = float(((long - grand) ** 2).sum())
    means = R.mean()
    counts = R.notna().sum()
    between = float((counts * (means - grand) ** 2).sum())
    return {
        "ac": ac,
        "between_share": between / tot,
        "months": len(S),
        "mean_rank": means,
    }


@eda_check(
    link="pressure",
    implication="The lean is not a fixed ordering of roots; otherwise a sort on it cannot be told from any other "
    "fixed trait of the roots",
    refuted_if="12-month rank autocorrelation 0.9 or more, or between-root share of rank variance 0.85 or more",
)
def lean_moves_across_roots(ctx):
    p = lean_persistence(ctx)
    a12 = float(p["ac"][12].mean())
    share = p["between_share"]
    if a12 < 0.8 and share < 0.7:
        status = "holds"
    elif a12 >= 0.9 or share >= 0.85:
        status = "refuted"
    else:
        status = "undecided"
    return Outcome(
        status,
        {
            "rank_autocorr": {f"{k}m": _r(v.mean()) for k, v in p["ac"].items()},
            "between_root_share": _r(share),
            "months": p["months"],
        },
        f"12-month rank autocorrelation {a12:.2f}; {share:.0%} of the rank variance is between roots",
    )


@eda_check(
    link="trace",
    implication="Net-short hedging comes with backwardation, without being carry read again",
    refuted_if="median 0 or below (no link), or 0.7 or above (carry read again)",
)
def lean_goes_with_the_curve(ctx):
    c = monthly_rank_corr(
        scored(ctx.S, "2010-07"), _months(ctx.carry_m, "2010-07", "2025-09")
    )
    med = float(c.median())
    status = (
        "holds"
        if 0.1 <= med <= 0.6
        else "refuted"
        if (med <= 0 or med >= 0.7)
        else "undecided"
    )
    return Outcome(
        status,
        {
            "median_rank_corr": _r(med),
            "share_positive": _r((c > 0).mean()),
            "months": len(c),
        },
        f"median month-end rank correlation of the lean with the curve carry {med:.2f}",
    )


@eda_check(
    link="trace",
    implication="The lean comes from the hedgers' business, not from last year's price move",
    refuted_if="absolute median rank correlation with the last 252 sessions' return 0.5 or more",
)
def lean_is_not_last_years_price(ctx):
    c = monthly_rank_corr(
        scored(ctx.S, "2011-06"), _months(ctx.r252_m, "2011-06", "2025-09")
    )
    med = float(c.median())
    status = (
        "holds" if -0.3 <= med <= 0.4 else "refuted" if abs(med) >= 0.5 else "undecided"
    )
    return Outcome(
        status,
        {
            "median_rank_corr": _r(med),
            "share_positive": _r((c > 0).mean()),
            "months": len(c),
        },
        f"median month-end rank correlation of the lean with the last year's return {med:.2f}",
    )


def overlap(ctx) -> dict:
    S = scored(ctx.S, "2011-06")
    chars = {
        "carry_rank": _months(ctx.carry_rank, "2011-06", "2025-09"),
        "mom_12_1": _months(ctx.mom_m, "2011-06", "2025-09"),
    }
    rs = residual_share(S, chars)
    rs_cls = residual_share(S, chars, CLASSES)
    corr = {k: monthly_rank_corr(S, v) for k, v in chars.items()}
    return {"rs": rs, "rs_cls": rs_cls, "corr": corr}


@eda_check(
    link="trace",
    implication="The lean is information the base book's carry and trend ranks do not already hold",
    refuted_if="median residual share under 0.4",
)
def lean_is_not_carry_or_momentum(ctx):
    o = overlap(ctx)
    med = float(o["rs"].median())
    status = "holds" if med >= 0.6 else "refuted" if med < 0.4 else "undecided"
    return Outcome(
        status,
        {
            "median_residual_share": _r(med),
            "median_residual_share_with_class_dummies": _r(o["rs_cls"].median()),
            "median_rank_corr": {k: _r(v.median()) for k, v in o["corr"].items()},
            "months": len(o["rs"]),
        },
        f"carry rank and 12-1 momentum leave {med:.0%} of the lean's rank variance unexplained (median month)",
    )


@eda_check(
    link="returns",
    implication="The returns the score must rank are independent enough",
    refuted_if="under 5 effective bets after removing the cross-sectional mean (2010-07 to 2021-12)",
)
def twenty_roots_are_enough_bets(ctx):
    train = _months(ctx.mret, "2010-07", "2021-12")
    full = _months(ctx.mret, "2010-07", "2025-09")
    b = effective_bets(train, demean=True)
    status = "holds" if b >= 8 else "refuted" if b < 5 else "undecided"
    return Outcome(
        status,
        {
            "bets_xs_train": _r(b, 2),
            "bets_raw_train": _r(effective_bets(train, demean=False), 2),
            "bets_xs_to_2025_09": _r(effective_bets(full, demean=True), 2),
            "months_train": int(len(train.dropna())),
            "roots": int(train.shape[1]),
        },
        f"{b:.2f} effective bets in the 20 roots' monthly returns after removing the cross-sectional mean",
    )


def class_share(ctx) -> dict:
    S = scored(ctx.S)
    cls = pd.Series(CLASSES)
    eta, top = {}, {}
    for t in S.index:
        r = S.loc[t].dropna().rank(pct=True)
        g = cls.reindex(r.index)
        tot = float(((r - r.mean()) ** 2).sum())
        btw = float((r.groupby(g).transform("mean") - r.mean()).pow(2).sum())
        eta[t] = btw / tot if tot > 0 else np.nan
        hi = S.loc[t].dropna().nlargest(7).index
        top[t] = int(cls.reindex(hi).value_counts().max() >= 5)
    return {"eta": pd.Series(eta).dropna(), "top": pd.Series(top)}


@eda_check(
    link="returns",
    implication="The sort ranks roots, not four asset classes (a class bet holds at most three bets)",
    refuted_if="median share of the rank variance explained by the class labels 0.7 or more",
)
def lean_is_not_a_class_label(ctx):
    c = class_share(ctx)
    med = float(c["eta"].median())
    status = "holds" if med < 0.5 else "refuted" if med >= 0.7 else "undecided"
    S = scored(ctx.S)
    mean_rank = S.rank(axis=1, pct=True).mean()
    return Outcome(
        status,
        {
            "median_class_share": _r(med),
            "share_months_top7_one_class": _r(c["top"].mean()),
            "mean_rank_by_class": {
                k: _r(v)
                for k, v in mean_rank.groupby(pd.Series(CLASSES)).mean().items()
            },
            "months": len(c["eta"]),
        },
        f"the four class labels explain a median {med:.0%} of the lean's month-end rank variance",
    )


@eda_check(
    link="failure:commercial_mix",
    implication="The legacy commercial class (the papers' hedgers) measures the same lean as the producer-merchant "
    "class",
    refuted_if="median weekly correlation under 0.5, or 5 or more roots under 0.3",
)
def producers_and_legacy_commercials_agree(ctx):
    corr = pd.Series(
        {r: ctx.hp[r].corr(ctx.hp_leg[r], min_periods=100) for r in ROOTS}
    ).dropna()
    med = float(corr.median())
    low = corr[corr < 0.3]
    rc = monthly_rank_corr(scored(ctx.S), scored(ctx.S_leg))
    rmed = float(rc.median())
    if med >= 0.7 and rmed >= 0.8:
        status = "holds"
    elif med < 0.5 or len(low) >= 5:
        status = "refuted"
    else:
        status = "undecided"
    return Outcome(
        status,
        {
            "median_weekly_corr": _r(med),
            "roots_under_0_3": {r: _r(v, 2) for r, v in low.items()},
            "median_month_end_rank_corr": _r(rmed),
            "by_class_weekly_corr": by_class(corr),
        },
        f"weekly legacy and producer-merchant lean correlate at a median {med:.2f}; {len(low)} roots under 0.3",
    )


@eda_check(
    link="failure:post_2021",
    implication="More index and trend capital absorbs hedging cheaply, so the leans narrow",
    refuted_if="median cross-sectional standard deviation of the lean after 2021 at least as large as before",
)
def lean_shrinks_after_2021(ctx):
    S = scored(ctx.S)
    sd = S.std(axis=1)
    post = ctx.in_state["post_2021"].reindex(sd.index).fillna(False).astype(bool)
    before = sd.loc[: pd.Period("2020-12", "M")]
    after = sd[post.to_numpy()]
    ratio = float(after.median() / before.median())
    g = ctx.mm_gross
    pre = g.loc[:"2020-12-31"].mean()
    aft = g.loc["2021-01-01":].mean()  # the post_2021 state starts 2021-01
    status = "holds" if ratio < 1.0 else "refuted"
    return Outcome(
        status,
        {
            "median_xs_sd_before": _r(before.median()),
            "median_xs_sd_post_2021": _r(after.median()),
            "ratio": _r(ratio),
            "months_after": int(len(after)),
            "mm_gross_share_of_oi_median_root": {
                "before": _r(pre.median()),
                "after": _r(aft.median()),
            },
        },
        f"the cross-sectional spread of the lean after 2021 is {ratio:.2f} times its earlier level",
    )


def regime_pair_corr(ctx, name: str) -> dict:
    r = ctx.ret.loc["2010-06-01" : ctx.clock]
    state = (
        ctx.in_state[name]
        .reindex(r.index.to_period("M"))
        .fillna(False)
        .astype(bool)
        .to_numpy()
    )
    inside, outside = mean_pair_corr(r[state]), mean_pair_corr(r[~state])
    return {
        "inside": inside,
        "outside": outside,
        "diff": inside - outside,
        "days_inside": int(state.sum()),
    }


@eda_check(
    link="failure:equity_bear",
    implication="In an equity bear market commodities fall together and the cross-section has less to sort",
    refuted_if="pairwise correlation inside equity_bear months higher by less than 0.05",
)
def roots_fall_together_in_bear(ctx):
    x = regime_pair_corr(ctx, "equity_bear")
    status = (
        "holds" if x["diff"] >= 0.10 else "refuted" if x["diff"] < 0.05 else "undecided"
    )
    return Outcome(
        status,
        {k: (_r(v) if isinstance(v, float) else v) for k, v in x.items()},
        f"mean pairwise correlation {x['inside']:.2f} inside equity_bear months, {x['outside']:.2f} outside",
    )


@eda_check(
    link="failure:dollar_rally",
    implication="A dollar rally pushes dollar-priced commodities together whatever the hedging",
    refuted_if="pairwise correlation inside dollar_rally months higher by 0 or less",
)
def roots_fall_together_in_dollar_rally(ctx):
    x = regime_pair_corr(ctx, "dollar_rally")
    status = (
        "holds" if x["diff"] >= 0.05 else "refuted" if x["diff"] <= 0 else "undecided"
    )
    return Outcome(
        status,
        {k: (_r(v) if isinstance(v, float) else v) for k, v in x.items()},
        f"mean pairwise correlation {x['inside']:.2f} inside dollar_rally months, {x['outside']:.2f} outside",
    )


# --------------------------------------------------------------------------- panels (eda_plan.md §3)


def breadth_table(when: pd.Timestamp) -> pd.DataFrame:
    """Every lake root with a COT market and prices (P1): first as-of date, weeks, first price date."""
    import duckdb

    from alpha_research.quant_data.qconfig import QuantDataSettings

    g56 = {x["root"]: x for x in json.loads(G56.read_text())["R1_coverage"]}
    rows = []
    comm = {**{r: c for r, c in CODE.items()}, **BREADTH_COMMODITY}
    for report, codes in (("disaggregated", comm), ("financial", BREADTH_FINANCIAL)):
        raw = load_cot(report)
        raw["report_date"] = pd.to_datetime(raw["report_date"])
        raw = raw[raw["report_date"] <= when]
        for root, code in codes.items():
            x = raw[raw["cftc_contract_market_code"] == code]
            rows.append(
                {
                    "root": root,
                    "report": report,
                    "code": code,
                    "first_asof": x["report_date"].min(),
                    "weeks": int(x["report_date"].nunique()),
                    "first_price": pd.Timestamp(g56[root]["first_return"])
                    if root in g56
                    else pd.NaT,
                    "chain": g56[root]["chain"] if root in g56 else None,
                }
            )
    lake = Path(QuantDataSettings.from_env().data_lake_root)
    ice = lake / "clean" / "databento" / "futures_bars" / "ice" / "1d"
    for r in rows:
        if r["chain"] is None and (ice / f"root={r['root']}").exists():
            f = str(ice / f"root={r['root']}" / "*.parquet")
            r["first_price"] = pd.Timestamp(
                duckdb.sql(f"select min(date) from read_parquet('{f}')").fetchall()[0][
                    0
                ]
            )
            r["chain"] = "ice"
    out = pd.DataFrame(rows).set_index("root")
    out["in_score"] = out.index.isin(ROOTS)
    out["before_2011"] = out["first_price"] < pd.Timestamp("2011-01-01")
    return out


def cot_audit(ctx) -> pd.DataFrame:
    """P1: weeks, gaps, duplicates, names per code, the open-interest identity of the five classes."""
    rows = ctx.rows
    out = {}
    for r in ROOTS:
        x = rows[rows["root"] == r]
        d = x["report_date"].sort_values()
        gaps = d.diff().dt.days
        longs = x[
            ["pm_l", "sd_l", "sd_sp", "mm_l", "mm_sp", "or_l", "or_sp", "nr_l"]
        ].sum(axis=1)
        shorts = x[
            ["pm_s", "sd_s", "sd_sp", "mm_s", "mm_sp", "or_s", "or_sp", "nr_s"]
        ].sum(axis=1)
        ok = ((longs - x["oi"]).abs() <= 1) & ((shorts - x["oi"]).abs() <= 1)
        out[r] = {
            "first": d.min().date(),
            "last": d.max().date(),
            "weeks": int(d.nunique()),
            "duplicates": int(d.duplicated().sum()),
            "gaps_over_7d": int((gaps > 8).sum()),
            "longest_gap_days": int(gaps.max()) if len(gaps) > 1 else 0,
            "names": int(x["market_and_exchange_names"].nunique()),
            "identity_ok_share": round(float(ok.mean()), 4),
            "score_from": ctx.S[r].first_valid_index(),
        }
    return pd.DataFrame(out).T
