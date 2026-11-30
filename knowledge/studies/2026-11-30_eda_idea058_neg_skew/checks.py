"""IDEA-058 EDA — the card's own analyses (design §3a). One @eda_check per row of eda_plan.md §2.

All descriptive: none pairs the score with returns that come after it.
"""

from __future__ import annotations

from types import SimpleNamespace

import numpy as np
import pandas as pd

from knowledge.shared.eda import panels as P
from knowledge.shared.eda.checks import Outcome, eda_check
from knowledge.shared.eda.data import load_etf_panel, load_regimes
from knowledge.shared.eda.stats import mean_nw, row_spearman, xs_rank

CLASSES = {
    "SPY": "equity",
    "IWM": "equity",
    "EFA": "equity",
    "EEM": "equity",
    "EWJ": "equity",
    "SHY": "rates",
    "IEF": "rates",
    "TLT": "rates",
    "TIP": "inflation",
    "LQD": "credit",
    "HYG": "credit",
    "EMB": "credit",
    "GLD": "commodity",
    "SLV": "commodity",
    "USO": "commodity",
    "CPER": "commodity",
    "DBA": "commodity",
    "GSG": "commodity",
}
UNIVERSE = list(CLASSES)
START = "2006-01-01"
WINDOW = 252


def build_context(clock=None):
    """Everything the checks read, loaded once (lake only, cut at the cutoff)."""
    panel = load_etf_panel(UNIVERSE, start=START, clock=clock)
    ret = panel["ret"]
    logret = np.log1p(ret)
    # the score at t uses returns up to and including t (end-of-day signal)
    score = -logret.rolling(WINDOW, min_periods=200).skew()
    regimes = load_regimes(
        ["equity_bear", "vol_spike", "post_2021"], start=START, clock=clock
    )
    return SimpleNamespace(
        panel=panel,
        ret=ret,
        logret=logret,
        score=score,
        regimes=regimes.reindex(ret.index),
        classes=CLASSES,
    )


def _placebo(score: pd.DataFrame, seed: int = 0) -> pd.DataFrame:
    """The same score with names permuted afresh each month (persistence within a month kept)."""
    rng = np.random.default_rng(seed)
    out = score.copy()
    for _, idx in score.groupby(score.index.to_period("M")).groups.items():
        perm = rng.permutation(score.shape[1])
        out.loc[idx] = score.loc[idx].to_numpy()[:, perm]
    return out


@eda_check(
    link="who",
    implication="The skew ranking is stable enough to be priced",
    refuted_if="63-session rank correlation not above placebo (t < 2)",
)
def skew_rank_persistence(ctx):
    real = P.rank_persistence(ctx.score, lags=(21, 63, 126, 252))
    plac = P.rank_persistence(_placebo(ctx.score), lags=(63,))
    r63, p63 = real.loc[63], plac.loc[63]
    nums = {f"rho_{k}": float(real.loc[k, "mean_rank_corr"]) for k in real.index}
    nums.update({"t_63": float(r63["t"]), "placebo_63": float(p63["mean_rank_corr"])})
    ok = r63["mean_rank_corr"] > p63["mean_rank_corr"] and r63["t"] >= 2
    return Outcome(
        "holds" if ok else "refuted",
        nums,
        "the ranking persists for months"
        if ok
        else "no more persistent than a reshuffle",
    )


@eda_check(
    link="pressure",
    implication="Volume swells after up-jumps more than after down-jumps",
    refuted_if="no difference (|t| < 2) or the opposite sign",
)
def volume_after_jumps(ctx):
    ret, vol = ctx.ret, ctx.panel["volume"].where(ctx.panel["volume"] > 0)
    sigma = ret.rolling(WINDOW, min_periods=126).std().shift(1)  # known before the day
    abn = vol / vol.rolling(63, min_periods=40).median().shift(1)
    post5 = (
        abn[::-1].rolling(5, min_periods=5).mean()[::-1].shift(-1)
    )  # sessions t+1..t+5
    up = (ret > 3 * sigma) & post5.notna()
    dn = (ret < -3 * sigma) & post5.notna()
    a, b = post5[up].stack(), post5[dn].stack()
    diff = float(a.mean() - b.mean())
    se = float(np.sqrt(a.var() / len(a) + b.var() / len(b)))
    t = diff / se if se > 0 else float("nan")
    nums = {
        "n_up": int(len(a)),
        "n_down": int(len(b)),
        "abn_vol_up": float(a.mean()),
        "abn_vol_down": float(b.mean()),
        "diff": diff,
        "t": t,
        "day0_up": float(abn[up].stack().mean()),
        "day0_down": float(abn[dn].stack().mean()),
    }
    ok = diff > 0 and t >= 2
    note = (
        "buying chases up-jumps"
        if ok
        else "down-jumps draw as much or more volume than up-jumps (no sign of lottery buying)"
    )
    return Outcome("holds" if ok else "refuted", nums, note)


@eda_check(
    link="trace",
    implication="Skew is not volatility, beta, momentum or asset class in disguise",
    refuted_if="residual share < 0.30 (70% or more explained)",
)
def skew_not_relabelled(ctx):
    weekly = ctx.score.index[::5]
    chars = {
        "vol_252": P.trailing_vol(ctx.ret, WINDOW),
        "beta_spy_252": P.trailing_beta(ctx.ret, ctx.ret["SPY"], WINDOW),
        "mom_12_1": P.momentum_12_1(ctx.panel["close"]),
    }
    chars = {k: v.reindex(weekly) for k, v in chars.items()}
    out = P.redundancy(ctx.score.reindex(weekly), chars, classes=ctx.classes)
    ctx.redundancy = out
    nums = {
        f"rho_{k}": float(out["table"].loc[k, "mean_rank_corr"])
        for k in out["table"].index
    }
    nums["residual_share"] = out["residual_share_mean"]
    ok = out["residual_share_mean"] >= 0.30
    return Outcome(
        "holds" if ok else "refuted",
        nums,
        "most of the ranking is its own" if ok else "a relabelled trait",
    )


@eda_check(
    link="returns",
    implication="In each calendar year, assets with more negative realised skew had higher realised Sharpe",
    refuted_if="mean Spearman >= 0",
)
def same_window_skew_vs_sharpe(ctx):
    rows = {}
    for year, g in ctx.logret.groupby(ctx.logret.index.year):
        g = g.dropna(axis=1, thresh=200)
        if g.shape[1] < 8:
            continue
        sk = g.skew()
        sh = g.mean() / g.std() * np.sqrt(252)
        rows[year] = float(sk.corr(sh, method="spearman"))
    s = pd.Series(rows)
    r = mean_nw(s, lags=1)
    nums = {
        "mean_spearman": r["mean"],
        "t": r["t"],
        "years": r["n"],
        "share_negative": float((s < 0).mean()),
    }
    ctx.skew_sharpe_by_year = s
    if r["mean"] >= 0:
        return Outcome(
            "refuted", nums, "positively skewed assets did as well or better"
        )
    if r["t"] <= -2:
        return Outcome(
            "holds", nums, "negative skew went with higher Sharpe, same window"
        )
    return Outcome("undecided", nums, "right sign, not distinguishable from zero")


def _avg_pair_corr(frame: pd.DataFrame) -> float:
    c = frame.corr().to_numpy()
    n = c.shape[0]
    return float((c.sum() - n) / (n * (n - 1))) if n > 1 else float("nan")


@eda_check(
    link="failure:equity_bear",
    implication="In crashes the negatively skewed assets fall together",
    refuted_if="the correlation rise in equity_bear is no larger for the negative-skew third",
)
def crash_comovement(ctx):
    sk = ctx.logret.skew().sort_values()
    k = len(sk) // 3
    neg, pos = list(sk.index[:k]), list(sk.index[-k:])
    bear = ctx.regimes["equity_bear"]
    nums = {}
    for name, names in (("neg", neg), ("pos", pos)):
        inside = _avg_pair_corr(ctx.ret.loc[bear == 1, names])
        outside = _avg_pair_corr(ctx.ret.loc[bear == 0, names])
        nums.update(
            {
                f"{name}_corr_in": inside,
                f"{name}_corr_out": outside,
                f"{name}_rise": inside - outside,
            }
        )
    nums["neg_third"] = ", ".join(neg)
    nums["pos_third"] = ", ".join(pos)
    ok = nums["neg_rise"] > nums["pos_rise"]
    return Outcome(
        "holds" if ok else "refuted",
        nums,
        "the negative-skew third locks together in crashes"
        if ok
        else "crashes do not bind the negative-skew names more than the others",
    )


@eda_check(
    link="failure:vol_spike",
    implication="In a vol shock one day dominates the trailing skew, so the ranking is noise",
    refuted_if="no difference in the single-day share (ratio < 1.1)",
)
def single_day_dominance(ctx):
    cube = ctx.logret.abs() ** 3
    share = (
        cube.rolling(WINDOW, min_periods=200).max()
        / cube.rolling(WINDOW, min_periods=200).sum()
    ).mean(axis=1)
    spike = ctx.regimes["vol_spike"]
    s_in, s_out = share[spike == 1].mean(), share[spike == 0].mean()
    pers = row_spearman(ctx.score, ctx.score.shift(21), min_names=5)
    p_in, p_out = pers[spike == 1].mean(), pers[spike == 0].mean()
    nums = {
        "share_in": float(s_in),
        "share_out": float(s_out),
        "ratio": float(s_in / s_out),
        "rho21_in": float(p_in),
        "rho21_out": float(p_out),
        "days_in": int((spike == 1).sum()),
    }
    ok = s_in / s_out >= 1.1
    return Outcome(
        "holds" if ok else "refuted",
        nums,
        "one day weighs more in the skew during spikes"
        if ok
        else "single days do not dominate more in spikes",
    )


@eda_check(
    link="failure:post_2021",
    implication="After publication the effect is traded away: dispersion or persistence of the score falls",
    refuted_if="no fall in either",
)
def post_publication(ctx):
    disp = ctx.score.std(axis=1)
    pers = row_spearman(ctx.score, ctx.score.shift(63), min_names=5)
    pre = (disp.index >= "2008-01-01") & (disp.index < "2021-01-01")
    post = disp.index >= "2021-01-01"
    nums = {
        "disp_pre": float(disp[pre].mean()),
        "disp_post": float(disp[post].mean()),
        "rho63_pre": float(pers[pre].mean()),
        "rho63_post": float(pers[post].mean()),
    }
    nums["disp_ratio"] = nums["disp_post"] / nums["disp_pre"]
    fell = nums["disp_ratio"] < 0.9 or nums["rho63_post"] < nums["rho63_pre"] - 0.05
    return Outcome(
        "holds" if fell else "refuted",
        nums,
        "the score flattened or churned more after 2021"
        if fell
        else "no sign the ordering was arbitraged away (not proof the premium survives)",
    )


@eda_check(
    link="failure:fixed_trait",
    implication="The ranking is not a fixed ordering of assets or classes",
    refuted_if="fixed per-ETF effect >= 50% of the rank's variance",
)
def not_a_fixed_ordering(ctx):
    rk = xs_rank(ctx.score).iloc[::5]
    long = rk.stack().rename("r").reset_index()
    long.columns = ["date", "etf", "r"]
    long["cls"] = long["etf"].map(ctx.classes)
    tot = ((long["r"] - long["r"].mean()) ** 2).sum()
    fixed = long.groupby("etf")["r"].transform("mean")
    cls_t = long.groupby(["date", "cls"])["r"].transform("mean")
    nums = {
        "fixed_etf_share": float(((fixed - long["r"].mean()) ** 2).sum() / tot),
        "class_by_date_share": float(((cls_t - long["r"].mean()) ** 2).sum() / tot),
    }
    ok = nums["fixed_etf_share"] < 0.5
    return Outcome(
        "holds" if ok else "refuted",
        nums,
        "the ranking moves; it is not a static allocation"
        if ok
        else "mostly a fixed ordering",
    )
