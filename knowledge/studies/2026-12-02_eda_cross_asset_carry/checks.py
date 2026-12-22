"""IDEA-067 EDA — the card's own analyses (design §3a). One @eda_check per row of eda_plan.md §2, and the power
levers of §2b in :func:`levers`.

All descriptive: nothing pairs the score with returns that come after it. Definitions are the ones in eda_plan.md
as amended on 2026-12-07 (G64), before any data run.
"""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd

from alpha_research.quant_data.futures.continuous import build_continuous, load_chain
from alpha_research.quant_data.futures.curve_features import (
    curve_features,
    futures_curve,
)
from alpha_research.quant_data.futures.returns import continuous_returns
from alpha_research.quant_data.futures.spec import get_spec
from knowledge.shared.eda.checks import Outcome, eda_check
from knowledge.shared.eda.data import check_clock, load_regimes

HERE = Path(__file__).parent
G56 = HERE.parent / "2026-12-07_cme_ext_breadth" / "results.json"
ROOTS = json.loads(G56.read_text())["sets"]["d_all"]  # G56's 39 roots with full history
LATE = ["KE", "SDA", "TN", "RTY", "SR3"]
RATES = ["ZQ", "ZT", "ZF", "ZN", "ZB", "UB"]
REGIMES = ["vol_spike", "equity_bear", "hiking_cycle", "post_2021"]
START = "2010-06-01"
MIN_MONTH_DAYS = 15
MIN_SCORED = 20
WEEKS = (pd.Timestamp("2010-07-01"), pd.Timestamp("2021-12-31"))  # G56's weekly window
THEME104_BETS = 10.49


def _root(root: str, when: pd.Timestamp) -> SimpleNamespace:
    prices, liquidity = load_chain(root, START, when)
    spec = get_spec(root)
    # dated="available": the index this study was recorded on (G111)
    cs = build_continuous(prices, liquidity, spec)
    ret = continuous_returns(cs, dated="available").dropna()
    curve = curve_features(prices, liquidity, spec)
    carry = curve["carry"]
    carry = carry[~carry.index.duplicated(keep="last")].sort_index()
    return SimpleNamespace(
        ret=ret[ret.index <= when],
        carry=carry[carry.index <= when],
        cls=spec.asset_class,
    )


def _month_end_carry(c: pd.Series) -> pd.Series:
    c = c.dropna()
    g = c.groupby(c.index.to_period("M"))
    return g.last().where(g.count() >= MIN_MONTH_DAYS)


def _month_end(frame: pd.DataFrame) -> pd.DataFrame:
    month = frame.index.to_period("M")
    last = ~pd.Series(month).duplicated(keep="last").to_numpy()
    out = frame.iloc[np.flatnonzero(last)]
    out.index = month[last]
    return out


def build_context(clock=None):
    """Everything the checks read, loaded once (lake only, cut at the cutoff)."""
    when = check_clock(clock)
    roots = {r: _root(r, when) for r in ROOTS}
    classes = {r: x.cls for r, x in roots.items()}
    ret = pd.DataFrame({r: x.ret for r, x in roots.items()}).sort_index()
    carry_m = pd.DataFrame(
        {r: _month_end_carry(x.carry) for r, x in roots.items()}
    ).sort_index()
    carry12 = carry_m.rolling(12, min_periods=10).mean()
    # over each root's own sessions (the union calendar of 39 roots has more rows than any one root trades)
    own = {r: x.ret.dropna() for r, x in roots.items()}
    vol = pd.DataFrame(
        {
            r: s.rolling(252, min_periods=230).std() * np.sqrt(252)
            for r, s in own.items()
        }
    ).sort_index()
    mom = pd.DataFrame(
        {
            r: np.expm1(np.log1p(s).rolling(252, min_periods=230).sum())
            for r, s in own.items()
        }
    ).sort_index()
    vol_m = _month_end(vol.ffill(limit=5))
    mom = _month_end(mom.ffill(limit=5))
    score = (carry12 / vol_m.reindex(carry12.index)).reindex(columns=ROOTS)
    panel = score[score.notna().sum(axis=1) >= MIN_SCORED]

    regimes = load_regimes(REGIMES, start=START, clock=when)
    month = regimes.index.to_period("M")
    in_state = regimes.groupby(month).mean() > 0.5
    any_day = regimes.groupby(month).max() > 0
    return SimpleNamespace(
        clock=when,
        roots=roots,
        classes=classes,
        ret=ret,
        carry_m=carry_m,
        carry12=carry12,
        vol_m=vol_m,
        mom=mom,
        score=score,
        panel=panel,
        regimes=regimes,
        in_state=in_state,
        any_day=any_day,
    )


def _r(x, n: int = 3):
    return None if x is None or not np.isfinite(x) else round(float(x), n)


def rank_corr(a: pd.Series, b: pd.Series, min_names: int = MIN_SCORED) -> float:
    both = pd.concat([a, b], axis=1).dropna()
    if len(both) < min_names:
        return np.nan
    return both.iloc[:, 0].rank().corr(both.iloc[:, 1].rank())


def rank_autocorr(panel: pd.DataFrame, lag: int) -> pd.Series:
    out = {
        t: rank_corr(panel.loc[t], panel.loc[t - lag])
        for t in panel.index
        if t - lag in panel.index
    }
    return pd.Series(out, dtype=float).dropna()


@eda_check(
    link="who",
    implication="a standing holder on one side keeps each root's carry on one sign",
    refuted_if="fewer than half of the scored roots keep their 12-month mean carry on its more frequent sign on 70% of scored month-ends",
)
def carry_keeps_its_sign(ctx):
    c = ctx.carry12.reindex(ctx.panel.index)
    share = {}
    for r in ROOTS:
        s = np.sign(c[r].dropna())
        s = s[s != 0]
        share[r] = _r(max((s > 0).mean(), (s < 0).mean())) if len(s) else None
    scored = [r for r, v in share.items() if v is not None]
    n = sum(1 for r in scored if share[r] >= 0.7)
    status = (
        "holds"
        if n > len(scored) / 2
        else "refuted"
        if n < len(scored) / 2
        else "undecided"
    )
    return Outcome(
        status,
        {"share_on_main_sign": share, "roots_at_0_7": n, "scored_roots": len(scored)},
        f"{n} of {len(scored)} roots keep one sign on 70% of month-ends",
    )


def _ends(panel: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    pct = panel.rank(axis=1, pct=True)
    return pct <= 0.2, pct > 0.8


@eda_check(
    link="pressure",
    implication="the high and low ends of the ranking are not one asset class against another",
    refuted_if="the share of scored months whose top fifth and bottom fifth each hold at least three classes is 0.5 or less",
)
def ends_span_classes(ctx):
    top, bottom = _ends(ctx.panel)
    cls = pd.Series(ctx.classes)
    ok = []
    n_top, n_bot = [], []
    for t in ctx.panel.index:
        a = cls[top.loc[t][top.loc[t]].index].nunique()
        b = cls[bottom.loc[t][bottom.loc[t]].index].nunique()
        n_top.append(a)
        n_bot.append(b)
        ok.append(a >= 3 and b >= 3)
    share = float(np.mean(ok))
    return Outcome(
        "holds" if share > 0.5 else "refuted",
        {
            "share": _r(share),
            "median_classes_top": float(np.median(n_top)),
            "median_classes_bottom": float(np.median(n_bot)),
            "months": len(ok),
        },
        f"share {share:.2f}",
    )


@eda_check(
    link="trace",
    implication="the roots at the ends change over time",
    refuted_if="fewer than 20 roots spend 10% of scored months in the top or bottom fifth, or the 12-month rank autocorrelation is 0.8 or more",
)
def ranks_move_between_roots(ctx):
    top, bottom = _ends(ctx.panel)
    at_end = top | bottom
    share = {r: _r(at_end[r][ctx.panel[r].notna()].mean()) for r in ROOTS}
    moving = sum(1 for v in share.values() if v is not None and v >= 0.10)
    ac = float(rank_autocorr(ctx.panel, 12).mean())
    status = "refuted" if moving < 20 or ac >= 0.8 else "holds"
    return Outcome(
        status,
        {
            "roots_at_10pct": moving,
            "rank_autocorr_12m": _r(ac),
            "share_at_an_end": share,
            "months": len(ctx.panel),
            "first": str(ctx.panel.index.min()),
            "last": str(ctx.panel.index.max()),
        },
        f"{moving} roots reach 10%; 12-month rank autocorrelation {ac:.2f}",
    )


@eda_check(
    link="trace",
    implication="carry is its own input, not 12-month momentum read again",
    refuted_if="the median month-end rank correlation of the score with the 12-month held-contract return is 0.5 or more in absolute value",
)
def score_is_not_momentum(ctx):
    c = pd.Series(
        {
            t: rank_corr(ctx.panel.loc[t], ctx.mom.loc[t])
            for t in ctx.panel.index
            if t in ctx.mom.index
        }
    )
    c = c.dropna()
    med = float(c.median())
    return Outcome(
        "holds" if abs(med) < 0.5 else "refuted",
        {"median_rank_corr": _r(med), "mean_rank_corr": _r(c.mean()), "months": len(c)},
        f"median rank correlation with momentum {med:.2f}",
    )


@eda_check(
    link="returns",
    implication="the 39 roots are enough separate bets (G56's weekly cross-sectional count, reused)",
    refuted_if="G56's weekly cross-sectional effective bets of the 39 roots are under 5",
)
def roots_give_enough_bets(ctx):
    r = json.loads(G56.read_text())["R2_bets"]["d_all"]["weekly"]
    bets = float(r["bets_xs"])
    return Outcome(
        "holds" if bets >= 5 else "refuted",
        {
            "bets_xs_weekly": bets,
            "bets_raw_weekly": r["bets_raw"],
            "weeks": r["periods"],
            "source": "G56 results.json",
        },
        f"{bets:.2f} weekly cross-sectional bets (G56)",
    )


@eda_check(
    link="returns",
    implication="the ranking lasts over the holding period",
    refuted_if="the mean 1-month rank autocorrelation of the score is under 0.5",
)
def score_lasts_a_month(ctx):
    ac = rank_autocorr(ctx.panel, 1)
    m = float(ac.mean())
    return Outcome(
        "holds" if m >= 0.5 else "refuted",
        {"rank_autocorr_1m": _r(m), "pairs": len(ac)},
        f"{m:.2f}",
    )


@eda_check(
    link="failure:vol_spike",
    implication="a volatility spike reshuffles the ranking",
    refuted_if="the 1-month rank autocorrelation in months with a vol_spike day minus months without is 0 or above",
)
def vol_spike_reshuffles_ranks(ctx):
    ac = rank_autocorr(ctx.panel, 1)
    flag = ctx.any_day["vol_spike"].reindex(ac.index).fillna(False).astype(bool)
    diff = float(ac[flag].mean() - ac[~flag].mean())
    return Outcome(
        "holds" if diff < 0 else "refuted",
        {
            "with_spike": _r(ac[flag].mean()),
            "without": _r(ac[~flag].mean()),
            "difference": _r(diff),
            "months_with": int(flag.sum()),
            "months_without": int((~flag).sum()),
        },
        f"difference {diff:+.3f}",
    )


def _mean_pair_corr(r: pd.DataFrame) -> float:
    c = r.corr(min_periods=20).to_numpy()
    return float(np.nanmean(c[np.triu_indices(len(c), 1)]))


@eda_check(
    link="failure:equity_bear",
    implication="in an equity bear market the roots move together",
    refuted_if="mean pairwise daily correlation inside equity_bear months exceeds outside by under 0.05",
)
def equity_bear_joins_the_roots(ctx):
    r = ctx.ret.loc["2010-07-01":][ROOTS]
    flag = (
        ctx.in_state["equity_bear"]
        .reindex(r.index.to_period("M"))
        .fillna(False)
        .to_numpy(bool)
    )
    inside, outside = _mean_pair_corr(r[flag]), _mean_pair_corr(r[~flag])
    diff = inside - outside
    return Outcome(
        "holds" if diff >= 0.05 else "refuted",
        {
            "inside": _r(inside),
            "outside": _r(outside),
            "difference": _r(diff),
            "days_inside": int(flag.sum()),
            "days_outside": int((~flag).sum()),
        },
        f"correlation {outside:.2f} outside, {inside:.2f} inside",
    )


@eda_check(
    link="failure:hiking_cycle",
    implication="in a hiking cycle the rate roots' carry moves more",
    refuted_if="the median over ZQ, ZT, ZF, ZN, ZB, UB of mean |monthly change of carry| inside over outside hiking_cycle is 1.0 or less",
)
def hiking_moves_rate_carry(ctx):
    flag = ctx.in_state["hiking_cycle"]
    ratios, inside = {}, {}
    for r in RATES:
        d = ctx.carry_m[r].diff().abs().dropna()
        f = flag.reindex(d.index).fillna(False).astype(bool)
        ratios[r] = _r(d[f].mean() / d[~f].mean())
        inside[r] = int(f.sum())
    med = float(np.nanmedian([v for v in ratios.values() if v is not None]))
    return Outcome(
        "holds" if med > 1 else "refuted",
        {"median_ratio": _r(med), "ratio_by_root": ratios, "months_inside": inside},
        f"median ratio {med:.2f}",
    )


@eda_check(
    link="failure:post_2021",
    implication="the carry differences are smaller from 2021 on",
    refuted_if="median cross-sectional interquartile range of the score in post_2021 months over earlier months is 1.0 or more",
)
def dispersion_shrinks_after_2021(ctx):
    iqr = ctx.panel.quantile(0.75, axis=1) - ctx.panel.quantile(0.25, axis=1)
    flag = ctx.in_state["post_2021"].reindex(iqr.index).fillna(False).astype(bool)
    ratio = float(iqr[flag].median() / iqr[~flag].median())
    return Outcome(
        "holds" if ratio < 1 else "refuted",
        {
            "ratio": _r(ratio),
            "median_post": _r(iqr[flag].median()),
            "median_before": _r(iqr[~flag].median()),
            "months_post": int(flag.sum()),
            "months_before": int((~flag).sum()),
        },
        f"ratio {ratio:.2f}",
    )


FX = [
    "6A",
    "6B",
    "6C",
    "6E",
    "6J",
    "6M",
    "6N",
    "6S",
]  # the card's currency form (G244, G262)
PRIVATE = HERE.parent / "2026-12-22_exploration_currency-carry" / "data"  # git-ignored


@eda_check(
    link="failure:zero_rates",
    implication="with every central bank near zero the gap between the high and the low currencies is small",
    refuted_if="median month-end gap (three highest less three lowest currencies) in the zero_rates state is not below the median outside it",
)
def zero_rates_shrink_the_gap(ctx):
    """Loads its own eight currencies, so it runs without the 39-root context. The numbers come from CME settles:
    they stay in PRIVATE; the committed result is the word only."""
    start, end = START, "2025-09-30"
    out = {}
    for root in FX:
        x = futures_curve(root, start, end).set_index("reference_date")["carry"]
        out[root] = x[~x.index.duplicated(keep="last")]
    g = pd.DataFrame(out).sort_index().ffill(limit=5)
    days = pd.DatetimeIndex(g.index.to_series().groupby(g.index.to_period("M")).last())
    m = g.loc[days].dropna(thresh=6)
    gap = m.apply(
        lambda row: row.dropna().nlargest(3).mean() - row.dropna().nsmallest(3).mean(),
        axis=1,
    )
    state = load_regimes(["zero_rates"], start=start, clock=check_clock(end))[
        "zero_rates"
    ]
    state = state.reindex(state.index.union(gap.index)).ffill().reindex(gap.index)
    near_zero = state.fillna(0).astype(bool)
    inside, outside = float(gap[near_zero].median()), float(gap[~near_zero].median())
    PRIVATE.mkdir(exist_ok=True)
    (PRIVATE / "zero_rates.json").write_text(
        json.dumps(
            {
                "median_gap_inside": inside,
                "median_gap_outside": outside,
                "months_inside": int(near_zero.sum()),
                "months_outside": int((~near_zero).sum()),
                "first": str(gap.index.min().date()),
                "last": str(gap.index.max().date()),
            }
        )
    )
    return Outcome(
        "holds" if inside < outside else "refuted",
        {},
        "numbers kept on the owner's computer (exchange terms)",
    )


# ----------------------------------------------------------------- §2b power levers (not chain rows)


def _pr(lam: np.ndarray) -> float:
    lam = np.clip(lam, 0.0, None)
    return float(lam.sum() ** 2 / (lam**2).sum())


def levers(ctx) -> dict:
    """The four power levers of eda_plan.md §2b, each read once by the rule written there."""
    daily = ctx.ret.loc[WEEKS[0] : WEEKS[1], ROOTS]
    grp = (1.0 + daily).resample("W-WED")
    weekly = (grp.prod(min_count=1) - 1.0).where(grp.count() > 0)
    m = weekly.dropna()
    z = (m - m.mean()) / m.std()
    xs = z.sub(z.mean(axis=1), axis=0)
    cls = pd.Series(ctx.classes)[ROOTS]
    within = z - z.T.groupby(cls).transform("mean").T
    bets_xs = _pr(np.linalg.eigvalsh(np.cov(xs.to_numpy(), rowvar=False)))
    bets_within = _pr(np.linalg.eigvalsh(np.cov(within.to_numpy(), rowvar=False)))

    shares = []
    for _, row in ctx.panel.iterrows():
        row = row.dropna()
        total = ((row - row.mean()) ** 2).sum()
        if total <= 0:
            continue
        w = sum(
            ((x - x.mean()) ** 2).sum() for _, x in row.groupby(cls.reindex(row.index))
        )
        shares.append(w / total)

    persistence = {h: _r(rank_autocorr(ctx.panel, h).mean()) for h in (1, 3, 6)}
    defs = {}
    for name, other in (
        ("raw_month_end_carry", ctx.carry_m),
        ("carry12_unscaled", ctx.carry12),
    ):
        c = pd.Series(
            {
                t: rank_corr(ctx.panel.loc[t], other.loc[t])
                for t in ctx.panel.index
                if t in other.index
            }
        )
        defs[name] = _r(c.dropna().median())
    return {
        "within_class_bets": {
            "weeks": int(len(m)),
            "first": str(m.index.min().date()),
            "last": str(m.index.max().date()),
            "bets_xs_recomputed": _r(bets_xs, 2),
            "bets_within_class": _r(bets_within, 2),
            "line": THEME104_BETS,
            "lifts": bool(bets_within >= THEME104_BETS),
        },
        "score_within_class_share": _r(float(np.median(shares))),
        "horizon_persistence": persistence,
        "carry_definitions": defs,
    }


# ----------------------------------------------------------------- §2c addendum G66: the within-class score

TABLE_PERIODS = 257  # non-overlapping 21-session periods of the UP-26 tables (results.jsonl n_nonoverlap)
TABLE_BETS = {"theme104": 10.49, "equity12": 5.14, "track_a": 4.96}


def within_class_rank(panel: pd.DataFrame, classes: dict) -> pd.DataFrame:
    """Centred within-class rank (r - (n+1)/2)/(n-1), classes with two or more names in the row."""
    cls = pd.Series(classes)
    out = pd.DataFrame(np.nan, index=panel.index, columns=panel.columns)
    for c in cls.unique():
        cols = [r for r in panel.columns if cls.get(r) == c]
        sub = panel[cols]
        n = sub.notna().sum(axis=1)
        w = sub.rank(axis=1).sub((n + 1) / 2, axis=0).div(n - 1, axis=0)
        out[cols] = w.where(n >= 2, axis=0)
    return out


def wc(ctx) -> SimpleNamespace:
    """The §2c objects, built once from the §2 context."""
    if getattr(ctx, "_wc", None) is not None:
        return ctx._wc
    w_all = within_class_rank(ctx.score, ctx.classes)
    w = w_all[w_all.notna().sum(axis=1) >= MIN_SCORED]
    w = w.loc[:, w.notna().any()]
    mom_w = within_class_rank(ctx.mom.reindex(columns=ROOTS), ctx.classes)
    roots = list(w.columns)
    ctx._wc = SimpleNamespace(w=w, mom=mom_w, roots=roots)
    return ctx._wc


def _rank_ac_by_flag(w: pd.DataFrame, flag: pd.Series, min_names: int = MIN_SCORED):
    ac = pd.Series(
        {
            t: rank_corr(w.loc[t], w.loc[t - 1], min_names=min_names)
            for t in w.index
            if t - 1 in w.index
        },
        dtype=float,
    ).dropna()
    f = flag.reindex(ac.index).fillna(False).astype(bool)
    return ac, f


def _flag_outcome(ac: pd.Series, f: pd.Series):
    diff = float(ac[f].mean() - ac[~f].mean())
    return Outcome(
        "holds" if diff < 0 else "refuted",
        {
            "inside": _r(ac[f].mean()),
            "outside": _r(ac[~f].mean()),
            "difference": _r(diff),
            "months_inside": int(f.sum()),
            "months_outside": int((~f).sum()),
        },
        f"difference {diff:+.3f}",
    )


@eda_check(
    link="trace",
    implication="(2c) inside a class the leader changes over time",
    refuted_if="the 12-month rank autocorrelation of w is 0.8 or more, or fewer than 20 roots spend 10% of months at an end",
)
def wc_ranks_move_between_roots(ctx):
    w = wc(ctx).w
    top, bottom = _ends(w)
    at_end = top | bottom
    share = {r: _r(at_end[r][w[r].notna()].mean()) for r in w.columns}
    moving = sum(1 for v in share.values() if v is not None and v >= 0.10)
    ac = float(rank_autocorr(w, 12).mean())
    return Outcome(
        "refuted" if moving < 20 or ac >= 0.8 else "holds",
        {
            "roots_at_10pct": moving,
            "roots_in_w": len(w.columns),
            "rank_autocorr_12m": _r(ac),
            "share_at_an_end": share,
            "months": len(w),
            "first": str(w.index.min()),
            "last": str(w.index.max()),
        },
        f"{moving} of {len(w.columns)} roots reach 10%; 12-month rank autocorrelation {ac:.2f}",
    )


@eda_check(
    link="returns",
    implication="(2c) the within-class ranking lasts over the holding period",
    refuted_if="the mean 1-month rank autocorrelation of w is under 0.5",
)
def wc_score_lasts_a_month(ctx):
    ac = rank_autocorr(wc(ctx).w, 1)
    m = float(ac.mean())
    return Outcome(
        "holds" if m >= 0.5 else "refuted",
        {"rank_autocorr_1m": _r(m), "pairs": len(ac)},
        f"{m:.2f}",
    )


@eda_check(
    link="trace",
    implication="(2c) within-class carry is its own input",
    refuted_if="the median month-end rank correlation of w with within-class momentum is 0.5 or more in absolute value",
)
def wc_score_is_not_momentum(ctx):
    x = wc(ctx)
    c = pd.Series(
        {t: rank_corr(x.w.loc[t], x.mom.loc[t]) for t in x.w.index if t in x.mom.index}
    ).dropna()
    med = float(c.median())
    return Outcome(
        "holds" if abs(med) < 0.5 else "refuted",
        {"median_rank_corr": _r(med), "mean_rank_corr": _r(c.mean()), "months": len(c)},
        f"median rank correlation with within-class momentum {med:.2f}",
    )


def wc_bets(ctx) -> dict:
    """Weekly cross-sectional bets of the w roots' returns less the week's class mean (G56's weeks and code)."""
    roots = wc(ctx).roots
    daily = ctx.ret.loc[WEEKS[0] : WEEKS[1], roots]
    grp = (1.0 + daily).resample("W-WED")
    weekly = (grp.prod(min_count=1) - 1.0).where(grp.count() > 0)
    m = weekly.dropna()
    z = (m - m.mean()) / m.std()
    cls = pd.Series(ctx.classes)[roots]
    within = z - z.T.groupby(cls).transform("mean").T
    bets = _pr(np.linalg.eigvalsh(np.cov(within.to_numpy(), rowvar=False)))
    return {
        "bets_within_class": bets,
        "roots": len(roots),
        "weeks": int(len(m)),
        "first": str(m.index.min().date()),
        "last": str(m.index.max().date()),
    }


@eda_check(
    link="returns",
    implication="(2c) the within-class book holds enough separate bets",
    refuted_if="weekly cross-sectional bets of the w roots' returns less the class mean are under 5",
)
def wc_roots_give_enough_bets(ctx):
    b = wc_bets(ctx)
    return Outcome(
        "holds" if b["bets_within_class"] >= 5 else "refuted",
        {**b, "bets_within_class": _r(b["bets_within_class"], 2)},
        f"{b['bets_within_class']:.2f} weekly within-class bets on {b['roots']} roots",
    )


@eda_check(
    link="failure:vol_spike",
    implication="(2c) a volatility spike reshuffles the within-class ranking",
    refuted_if="the 1-month rank autocorrelation of w with a vol_spike day minus without is 0 or above",
)
def wc_vol_spike_reshuffles(ctx):
    return _flag_outcome(*_rank_ac_by_flag(wc(ctx).w, ctx.any_day["vol_spike"]))


@eda_check(
    link="failure:equity_bear",
    implication="(2c) a recession moves curves and reshuffles the within-class ranking",
    refuted_if="the 1-month rank autocorrelation of w in equity_bear months minus other months is 0 or above",
)
def wc_equity_bear_reshuffles(ctx):
    return _flag_outcome(*_rank_ac_by_flag(wc(ctx).w, ctx.in_state["equity_bear"]))


@eda_check(
    link="failure:hiking_cycle",
    implication="(2c) a hiking cycle turns the currency ranking over",
    refuted_if="the 1-month rank autocorrelation of w among the eight currencies in hiking_cycle months minus others is 0 or above",
)
def wc_hiking_turns_fx(ctx):
    fx = [r for r in wc(ctx).w.columns if ctx.classes[r] == "fx"]
    return _flag_outcome(
        *_rank_ac_by_flag(wc(ctx).w[fx], ctx.in_state["hiking_cycle"], min_names=6)
    )


@eda_check(
    link="failure:post_2021",
    implication="(2c) the within-class carry differences are smaller from 2021 on",
    refuted_if="the median over classes of the within-class IQR of the score, post_2021 over earlier months, is 1.0 or more",
)
def wc_dispersion_after_2021(ctx):
    x = wc(ctx)
    s = ctx.score.loc[x.w.index, x.roots].where(x.w.notna())
    cls = pd.Series(ctx.classes)[x.roots]
    flag = ctx.in_state["post_2021"].reindex(s.index).fillna(False).astype(bool)
    ratios = {}
    for c in cls.unique():
        sub = s[cls[cls == c].index]
        iqr = (sub.quantile(0.75, axis=1) - sub.quantile(0.25, axis=1))[
            sub.notna().sum(axis=1) >= 2
        ]
        f = flag.reindex(iqr.index)
        ratios[c] = _r(float(iqr[f].median() / iqr[~f].median()))
    med = float(np.median([v for v in ratios.values() if v is not None]))
    return Outcome(
        "holds" if med < 1 else "refuted",
        {"median_ratio": _r(med), "by_class": ratios, "months_post": int(flag.sum())},
        f"median ratio over classes {med:.2f}",
    )


def wc_report(ctx) -> dict:
    """The §2c reported items and the power read by the rule written there."""
    x = wc(ctx)
    pooled = pd.Series(
        {t: rank_corr(x.w.loc[t], ctx.score.loc[t]) for t in x.w.index}
    ).dropna()
    cls = pd.Series(ctx.classes)[x.roots]
    n_by_class = x.w.notna().T.groupby(cls).sum().T
    full = {
        c: _r(float((n_by_class[c] == (cls == c).sum()).mean())) for c in cls.unique()
    }
    b = wc_bets(ctx)["bets_within_class"]
    t_w = int(len(x.w.loc[: pd.Period("2025-09", "M")]))
    b_eq = b * t_w / TABLE_PERIODS
    table = next(
        (u for u, v in sorted(TABLE_BETS.items(), key=lambda kv: -kv[1]) if b_eq >= v),
        "track_a",
    )
    return {
        "rank_corr_with_pooled_score": _r(float(pooled.median())),
        "roots_per_month": {
            "median": float(x.w.notna().sum(axis=1).median()),
            "min": int(x.w.notna().sum(axis=1).min()),
            "max": int(x.w.notna().sum(axis=1).max()),
        },
        "classes_per_month_median": float((n_by_class > 0).sum(axis=1).median()),
        "share_of_months_class_full": full,
        "power_rule": {
            "bets_within_class": _r(b, 2),
            "months_T_w": t_w,
            "table_periods": TABLE_PERIODS,
            "bets_equivalent": _r(b_eq, 2),
            "table": table,
            "below_smallest": bool(b_eq < TABLE_BETS["track_a"]),
        },
    }


# ----------------------------------------------------------------- §2d addendum G82: the ICE roots in the power read

ICE_DATASET = "databento/futures_bars/ice/1d"
ICE_CLASSES = {
    "G": "energy",
    "C": "agriculture",
    "CC": "agriculture",
    "KC": "agriculture",
    "SB": "agriculture",
    "CT": "agriculture",
    "Z": "equity",
    "MFS": "equity",
    "MME": "equity",
    "R": "rates",
    "I": "rates",
    "SO3": "rates",
}
ICE_DEADLINE_DAYS = 30
ICE_PREV_SESSIONS = 5
WC_BETS_RECORDED = 13.44  # §2c, wc_report.json
TRAIN_END = pd.Period("2021-12", "M")
DESCRIPTIVE_END = pd.Timestamp("2025-09-30")


def ice_root(clean: pd.DataFrame, root: str, when: pd.Timestamp) -> SimpleNamespace:
    """§2d carry and front-contract returns of one ICE root, from two ICE closes of one date."""
    g = clean[(clean["root"] == root) & clean["traded_cycle"] & clean["close"].notna()]
    g = g[g["date"] <= when].drop_duplicates(["date", "instrument_id"])
    g = g[g["expiration"] > g["date"] + pd.Timedelta(days=ICE_DEADLINE_DAYS)]
    g = g.sort_values(["date", "expiration"])
    pos = g.groupby("date").cumcount()
    front = g[pos == 0].set_index("date")
    nxt = g[pos == 1].set_index("date")
    both = front.join(nxt, rsuffix="_n", how="inner")
    days = (both["expiration_n"] - both["expiration"]).dt.days
    carry = (np.log(both["close"]) - np.log(both["close_n"])) * 365.0 / days
    # front return: the held contract's close over its own previous close (any rank), within five sessions
    px = (
        clean[
            (clean["root"] == root) & clean["close"].notna() & (clean["date"] <= when)
        ]
        .drop_duplicates(["date", "instrument_id"])
        .pivot(index="date", columns="instrument_id", values="close")
        .sort_index()
    )
    prev = px.ffill(limit=ICE_PREV_SESSIONS - 1).shift(1)
    held = front["instrument_id"]
    idx = px.index.get_indexer(held.index)
    col = px.columns.get_indexer(held.to_numpy())
    now = px.to_numpy()[idx, col]
    before = prev.to_numpy()[idx, col]
    ret = pd.Series(now / before - 1.0, index=held.index).dropna()
    return SimpleNamespace(
        carry=carry.sort_index(), ret=ret.sort_index(), cls=ICE_CLASSES[root]
    )


def _score(carry: pd.Series, ret: pd.Series) -> pd.Series:
    carry12 = _month_end_carry(carry).rolling(12, min_periods=10).mean()
    vol = ret.rolling(252, min_periods=230).std() * np.sqrt(252)
    vol_m = _month_end(vol.ffill(limit=5).to_frame("v"))["v"]
    return carry12 / vol_m.reindex(carry12.index)


def _bets(daily: pd.DataFrame, classes: dict, start, end) -> dict:
    """§2c's weekly within-class bets (the code of wc_bets) for any set of roots and weeks."""
    d = daily.loc[start:end]
    grp = (1.0 + d).resample("W-WED")
    weekly = (grp.prod(min_count=1) - 1.0).where(grp.count() > 0)
    m = weekly.dropna()
    z = (m - m.mean()) / m.std()
    cls = pd.Series(classes)[list(d.columns)]
    within = z - z.T.groupby(cls).transform("mean").T
    return {
        "bets": _pr(np.linalg.eigvalsh(np.cov(within.to_numpy(), rowvar=False))),
        "weeks": int(len(m)),
        "first": str(m.index.min().date()) if len(m) else None,
        "last": str(m.index.max().date()) if len(m) else None,
    }


def g82(ctx) -> SimpleNamespace:
    """The §2d objects: the ICE roots read from the signed-off clean layer, w over CME and ICE."""
    if getattr(ctx, "_g82", None) is not None:
        return ctx._g82
    from alpha_research.quant_data import research
    from alpha_research.quant_data.pipelines.ingest_ice_bars import load_ice_bars

    used, _ = research.check_verified([ICE_DATASET])
    clean = load_ice_bars()
    clean = clean[clean["publisher_id"].isin([57, 97, 99])]
    ice = {r: ice_root(clean, r, ctx.clock) for r in ICE_CLASSES}
    ice_score = pd.DataFrame({r: _score(x.carry, x.ret) for r, x in ice.items()})
    cme_roots = wc(ctx).roots
    score = pd.concat([ctx.score[cme_roots], ice_score], axis=1).sort_index()
    classes = {**{r: ctx.classes[r] for r in cme_roots}, **ICE_CLASSES}
    w_all = within_class_rank(score, classes)
    w = w_all[w_all.notna().sum(axis=1) >= MIN_SCORED]
    w = w.loc[:, w.notna().any()]
    ice_in = [r for r in ICE_CLASSES if r in w.columns]
    daily = pd.concat(
        [ctx.ret[cme_roots], pd.DataFrame({r: ice[r].ret for r in ice_in})], axis=1
    ).sort_index()
    ctx._g82 = SimpleNamespace(
        signoff=used,
        ice=ice,
        score=score,
        classes=classes,
        w=w,
        cme_roots=cme_roots,
        ice_in=ice_in,
        daily=daily,
    )
    return ctx._g82


def _k(x, roots_ice: list, end) -> dict:
    """k = bets(CME + ICE) / bets(CME) on the same weeks: rows where every root of the larger set has a return."""
    big = x.cme_roots + roots_ice
    d = x.daily[big].loc[WEEKS[0] : end]
    grp = (1.0 + d).resample("W-WED")
    weekly = (grp.prod(min_count=1) - 1.0).where(grp.count() > 0)
    weeks = weekly.dropna().index
    # restrict both counts to the common weeks: daily rows inside those weeks only
    wk = d.index.to_series().dt.to_period("W-WED").dt.end_time.dt.normalize()
    keep = wk.isin(weeks.normalize())
    b_big = _bets(d[keep.to_numpy()], x.classes, WEEKS[0], end)
    b_cme = _bets(d[keep.to_numpy()][x.cme_roots], x.classes, WEEKS[0], end)
    return {
        "k": b_big["bets"] / b_cme["bets"],
        "bets_cme_ice": b_big["bets"],
        "bets_cme": b_cme["bets"],
        "weeks": b_big["weeks"],
        "weeks_cme": b_cme["weeks"],
        "first": b_big["first"],
        "last": b_big["last"],
    }


def g82_report(ctx) -> dict:
    """§2d: k, bets per month, B_eq, the table; the per-root and sensitivity items beside them."""
    x = g82(ctx)
    end_m = pd.Period("2025-09", "M")
    w = x.w.loc[:end_m]
    has_ice = (
        w[x.ice_in].notna().any(axis=1) if x.ice_in else pd.Series(False, index=w.index)
    )
    kk = _k(x, x.ice_in, WEEKS[1])
    b_t = np.where(has_ice, WC_BETS_RECORDED * kk["k"], WC_BETS_RECORDED)
    b_eq = float(b_t.sum()) / TABLE_PERIODS
    table = next(
        (u for u, v in sorted(TABLE_BETS.items(), key=lambda kv: -kv[1]) if b_eq >= v),
        "track_a",
    )
    per_root = {}
    for r in ICE_CLASSES:
        s = w[r].dropna() if r in w.columns else pd.Series(dtype=float)
        carry_m = _month_end_carry(x.ice[r].carry)
        per_root[r] = {
            "class": ICE_CLASSES[r],
            "carry_days": int(x.ice[r].carry.notna().sum()),
            "carry_months": int(carry_m.notna().sum()),
            "scored_months": int(len(s)),
            "first_scored": str(s.index.min()) if len(s) else None,
            "share_to_2021_12": _r(float((s.index <= TRAIN_END).mean()))
            if len(s)
            else None,
        }
    loo = {
        r: _r(_k(x, [q for q in x.ice_in if q != r], WEEKS[1])["k"]) for r in x.ice_in
    }
    k_long = _k(x, x.ice_in, DESCRIPTIVE_END)
    n_by_class = w.notna().T.groupby(pd.Series(x.classes)[w.columns]).sum().T
    return {
        "signoff_used": x.signoff,
        "months_T_w": int(len(w)),
        "months_with_ice": int(has_ice.sum()),
        "first_month_with_ice": str(w.index[has_ice.to_numpy()].min())
        if has_ice.any()
        else None,
        "roots_in_w": {"cme": len(x.cme_roots), "ice": x.ice_in},
        "roots_per_month_with_ice_median": float(
            w[has_ice].notna().sum(axis=1).median()
        )
        if has_ice.any()
        else None,
        "rates_class_months": int(
            (n_by_class.get("rates", pd.Series(0, index=w.index)) >= 2).sum()
        ),
        "k_rule": {
            key: (_r(v, 3) if isinstance(v, float) else v) for key, v in kk.items()
        },
        "power_rule": {
            "bets_recorded_cme": WC_BETS_RECORDED,
            "bets_months_with_ice": _r(WC_BETS_RECORDED * kk["k"], 2),
            "bet_months": _r(float(b_t.sum()), 1),
            "table_periods": TABLE_PERIODS,
            "bets_equivalent": _r(b_eq, 2),
            "table": table,
            "theme104_needs": TABLE_BETS["theme104"],
        },
        "per_root": per_root,
        "k_leave_one_out": loo,
        "k_weeks_to_2025_09": {
            key: (_r(v, 3) if isinstance(v, float) else v) for key, v in k_long.items()
        },
    }


if __name__ == "__main__":
    # G82: PYTHONPATH=. python knowledge/studies/2026-12-02_eda_cross_asset_carry/checks.py
    (HERE / "g82_report.json").write_text(
        json.dumps(g82_report(build_context()), indent=1, default=str) + "\n"
    )
