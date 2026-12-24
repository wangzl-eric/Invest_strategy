"""IDEA-071 EDA — the card's own analyses (design §3a). One @eda_check per row of eda_plan.md §2.

Descriptive rows only in this module: they read inputs (prices, vol, VIX, regimes) and, for
`drift_bar` and `vol_clusters`, unconditional return statistics not grouped by any signal.
The three P7 looks live in `looks.py` and run only after the synthetic power check (plan §10).
"""

from __future__ import annotations

from types import SimpleNamespace

import numpy as np
import pandas as pd
import yaml

from alpha_research.quant_data.pit import as_of
from knowledge.shared.eda.checks import Outcome, eda_check
from knowledge.shared.eda.data import load_etf_panel, load_fred, load_regimes

MODEL_START = pd.Timestamp("2008-01-02")
TRAIN_END = pd.Timestamp("2021-12-31")
POST_START = pd.Timestamp("2022-01-01")

RATES = {
    "ust_short",
    "ust_belly",
    "ust_intermediate",
    "ust_long",
    "ust_strips",
    "tips",
    "mbs",
    "munis",
    "us_aggregate",
}
CREDIT = {
    "ig_credit",
    "hy_credit",
    "em_debt_usd",
    "em_local_debt",
    "bank_loans",
    "convertibles",
    "preferreds",
    "floating_rate",
}
COMMODITIES = {
    "gold",
    "silver",
    "crude_oil",
    "copper",
    "agriculture",
    "broad_commodity",
    "natural_gas",
    "wheat",
    "platinum",
    "palladium",
}
US_BROAD = {
    "us_equity_large",
    "us_equity_small",
    "us_quality",
    "us_min_vol",
    "us_value",
    "us_small_value",
    "us_growth",
    "us_momentum",
    "us_dividend",
    "us_midcap",
    "us_equal_weight",
}
INTL = {
    "dev_ex_us_equity",
    "em_equity",
    "japan_equity",
    "europe_equity",
    "india_equity",
    "china",
    "taiwan",
    "korea",
    "brazil",
    "mexico",
    "canada",
    "uk",
    "germany",
    "france",
    "switzerland",
    "australia",
    "hong_kong",
    "south_africa",
    "singapore",
    "italy",
    "spain",
    "latin_america",
    "asia_ex_japan",
    "vietnam",
    "saudi_arabia",
    "indonesia",
    "china_internet",
}


def asset_class(bucket: str) -> str:
    """The six-class tag of eda_plan.md §6 (fixed before any data)."""
    for name, members in (
        ("rates", RATES),
        ("credit", CREDIT),
        ("commodities", COMMODITIES),
        ("equity_us_broad_style", US_BROAD),
        ("equity_international", INTL),
    ):
        if bucket in members:
            return name
    return "equity_us_sector_theme"


def core_universe() -> pd.Series:
    rows = yaml.safe_load(open("config/universe/core_etfs.yaml"))["etfs"]
    return pd.Series(
        {r["ticker"]: asset_class(r["bucket"]) for r in rows if r["role"] == "core"}
    )


def ewm_cross(close: pd.DataFrame, fast: int, slow: int) -> pd.DataFrame:
    return (
        close.ewm(span=fast, adjust=False).mean()
        - close.ewm(span=slow, adjust=False).mean()
    )


def build_context(clock=None):
    """Everything the checks read, loaded once (lake only, cut at the cutoff)."""
    classes = core_universe()
    panel = load_etf_panel(list(classes.index), start="2005-01-01", clock=clock)
    ret = panel["ret"]
    tr = (1 + ret.fillna(0)).cumprod().where(ret.notna() | ret.shift(-1).notna())
    fred = load_fred(["VIXCLS", "VXVCLS", "DTB3"], start="2005-01-01", clock=clock)
    # the last value known on each session: a plain reindex loses a Friday value dated Saturday (Monday then repeats
    # Thursday). The saved results of 2026-12-03 were run the old way; corrected here on 2026-12-24.
    fred = as_of(fred, ret.index)
    regimes = (
        load_regimes(
            ["bear_rebound", "vol_spike", "high_vol", "equity_bear", "post_2021"],
            start="2005-01-01",
            clock=clock,
        )
        .reindex(ret.index)
        .ffill()
    )
    rv21 = ret.rolling(21, min_periods=15).std() * np.sqrt(252)
    fast = np.sign(ewm_cross(tr, 16, 64)).where(tr.notna())
    slow = np.sign(tr / tr.shift(252) - 1)
    return SimpleNamespace(
        classes=classes,
        ret=ret,
        tr=tr,
        fred=fred,
        regimes=regimes,
        rv21=rv21,
        fast=fast,
        slow=slow,
    )


def _flips_per_year(sign: pd.DataFrame, start, end) -> pd.Series:
    s = sign.loc[start:end]
    flips = (s != s.shift()).where(s.notna() & s.shift().notna()).sum()
    years = s.notna().sum() / 252.0
    return (flips / years).where(years >= 1)


@eda_check(
    link="who",
    implication="fast and slow trend agree most days and disagree around turns",
    refuted_if="agreement under 50% of days",
)
def who_trend_agreement(ctx):
    r21 = np.sign(ctx.tr / ctx.tr.shift(21) - 1)
    both = (r21.notna() & ctx.slow.notna()).loc[MODEL_START:]
    agree = (r21 == ctx.slow).loc[MODEL_START:].where(both)
    share = float(agree.stack().mean())
    by_year = (
        agree.stack().groupby(level=0).mean().groupby(lambda d: d.year).mean().round(3)
    )
    status = "refuted" if share < 0.5 else "holds" if share >= 0.6 else "undecided"
    return Outcome(
        status,
        {"agreement_share": round(share, 3), "by_year": by_year.to_dict()},
        "sign of the 21- and 252-session total return, 2008-01 to the cutoff",
    )


@eda_check(
    link="pressure",
    implication="high realised vol now means high vol over the next weeks",
    refuted_if="median Spearman across ETFs under 0.3",
)
def vol_clusters(ctx):
    me = ctx.rv21.loc[MODEL_START:].resample("ME").last()
    nxt = me.shift(-1)
    rho = pd.Series(
        {
            c: me[c].corr(nxt[c], method="spearman")
            for c in me.columns
            if me[c].count() > 24
        }
    )
    med = float(rho.median())
    status = "refuted" if med < 0.3 else "holds" if med >= 0.5 else "undecided"
    return Outcome(
        status,
        {
            "median": round(med, 3),
            "p10": round(float(rho.quantile(0.1)), 3),
            "n_etfs": int(rho.count()),
        },
        "month-end 21-session vol vs the next month's, non-overlapping; future vol, not mean returns",
    )


@eda_check(
    link="trace",
    implication="the VIX curve inverts in short bursts and equity ETF vol moves with VIX",
    refuted_if="no bursts, or median equity-ETF correlation with VIX under 0.2",
)
def vix_term_bursts(ctx):
    ratio = (ctx.fred["VIXCLS"] / ctx.fred["VXVCLS"]).loc[MODEL_START:].dropna()
    inv = ratio > 1
    runs = (inv != inv.shift()).cumsum()[inv]
    lengths = runs.value_counts()
    eq = ctx.classes[ctx.classes.str.startswith("equity")].index
    vix = ctx.fred["VIXCLS"].loc[MODEL_START:]
    corr = ctx.rv21.loc[MODEL_START:, eq].corrwith(vix)
    med = float(corr.median())
    status = "refuted" if (len(lengths) == 0 or med < 0.2) else "holds"
    return Outcome(
        status,
        {
            "inverted_share": round(float(inv.mean()), 3),
            "bursts": int(len(lengths)),
            "burst_len_median": float(lengths.median()) if len(lengths) else None,
            "burst_len_p90": float(lengths.quantile(0.9)) if len(lengths) else None,
            "equity_rv_vix_corr_median": round(med, 3),
        },
        "VIX/VIX3M above 1; correlation of 21-session realised vol with VIX, equity classes",
    )


@eda_check(
    link="trace",
    implication="slow trend flips 1-3 times a year, fast 4-12; turnover sets the cost bar",
    refuted_if="median fast flips above 20 a year",
)
def trend_flip_rates(ctx):
    fast = _flips_per_year(ctx.fast, MODEL_START, None)
    slow = _flips_per_year(ctx.slow, MODEL_START, None)
    mf, ms = float(fast.median()), float(slow.median())
    # a flip of a long/cash rule moves one unit of weight; 5 bp per unit is the proportional part of
    # the repo's default equity cost model, a floor for the ibkr_tiered model used in the looks
    drag_bp = mf * 5.0
    status = (
        "refuted"
        if mf > 20
        else "holds"
        if (4 <= mf <= 12 and 1 <= ms <= 3)
        else "undecided"
    )
    return Outcome(
        status,
        {
            "fast_median": round(mf, 1),
            "slow_median": round(ms, 1),
            "fast_p90": round(float(fast.quantile(0.9)), 1),
            "fast_cost_drag_bp_per_year_at_5bp": round(drag_bp, 1),
        },
        "flips per year of sign(EWMAC 16/64) and sign(252-session return), 2008-01 to the cutoff",
    )


@eda_check(
    link="returns",
    implication="the share of up 10-session windows sets the bar a long-only timer must beat",
    refuted_if="cannot refute: sets the bar",
)
def drift_bar(ctx):
    cash = (ctx.fred["DTB3"] / 100.0 / 252.0).reindex(ctx.ret.index).ffill()
    ex = ctx.ret.sub(cash, axis=0).loc[MODEL_START:TRAIN_END]
    lr = np.log1p(ex)
    win = lr.rolling(10, min_periods=10).sum()
    share = (win > 0).where(win.notna()).mean()
    mean_bp = ex.mean() * 1e4
    return Outcome(
        "holds",
        {
            "up_share_median": round(float(share.median()), 3),
            "up_share_p10": round(float(share.quantile(0.1)), 3),
            "up_share_p90": round(float(share.quantile(0.9)), 3),
            "mean_excess_bp_per_day_median": round(float(mean_bp.median()), 2),
            "by_class_up_share": share.groupby(ctx.classes).median().round(3).to_dict(),
        },
        "unconditional, not grouped by any signal; 2008-01 to 2021-12-31",
    )


@eda_check(
    link="failure:bear_rebound",
    implication="trend rules flip more in V-shaped turns",
    refuted_if="cannot refute: describes exposure",
)
def failure_bear_rebound(ctx):
    state = ctx.regimes["bear_rebound"].loc[MODEL_START:].fillna(0)
    out = {"days_share": round(float(state.mean()), 3)}
    for name, sign in (("fast", ctx.fast), ("slow", ctx.slow)):
        s = sign.loc[MODEL_START:]
        flip = (s != s.shift()) & s.notna() & s.shift().notna()
        per_day = flip.sum(axis=1)
        out[f"{name}_flip_share_in_state"] = round(
            float(per_day[state == 1].sum() / per_day.sum()), 3
        )
    return Outcome(
        "holds"
        if max(out["fast_flip_share_in_state"], out["slow_flip_share_in_state"])
        > out["days_share"]
        else "undecided",
        out,
        "flips only, no returns",
    )


@eda_check(
    link="failure:vol_spike",
    implication="vol sizing about halves the size in spikes",
    refuted_if="cannot refute: the return side is P7-2",
)
def failure_vol_spike(ctx):
    state = ctx.regimes["vol_spike"].loc[MODEL_START:].fillna(0)
    rv63 = ctx.ret.rolling(63, min_periods=42).std() * np.sqrt(252)
    ref = rv63.expanding(min_periods=252).median()
    size = (ref / rv63).clip(upper=1.0).loc[MODEL_START:]
    avg = size.mean(axis=1)
    return Outcome(
        "holds",
        {
            "days_share": round(float(state.mean()), 3),
            "b3_size_in_state": round(float(avg[state == 1].mean()), 3),
            "b3_size_out_of_state": round(float(avg[state == 0].mean()), 3),
        },
        "plain vol target size (B3) with trailing 63-session vol; no returns ahead",
    )


@eda_check(
    link="failure:choppy",
    implication="choppy stretches cluster in a few years",
    refuted_if="cannot refute: describes exposure",
)
def failure_choppy(ctx):
    s = ctx.fast.loc[MODEL_START:]
    flip = ((s != s.shift()) & s.notna() & s.shift().notna()).astype(float)
    cnt = flip.rolling(63, min_periods=63).sum().mean(axis=1).dropna()
    top = cnt >= cnt.quantile(0.8)
    by_year = top.groupby(top.index.year).mean().sort_values(ascending=False)
    return Outcome(
        "holds" if by_year.head(3).mean() > 2 * top.mean() else "undecided",
        {
            "top3_years": by_year.head(3).round(3).to_dict(),
            "base": round(float(top.mean()), 3),
        },
        "63-session flip count of the plain fast rule, averaged over ETFs; top fifth of days",
    )


@eda_check(
    link="failure:post_2021",
    implication="feature behaviour after 2021 is like 2008-2021",
    refuted_if="flip rates or vol persistence move by more than half",
)
def failure_post_2021(ctx):
    def stats(a, b):
        me = ctx.rv21.loc[a:b].resample("ME").last()
        pers = float(
            pd.Series(
                {
                    c: me[c].corr(me[c].shift(-1), method="spearman")
                    for c in me.columns
                    if me[c].count() > 12
                }
            ).median()
        )
        return {
            "fast_flips": float(_flips_per_year(ctx.fast, a, b).median()),
            "slow_flips": float(_flips_per_year(ctx.slow, a, b).median()),
            "vol_persistence": pers,
            "vix_inverted_share": float(
                ((ctx.fred["VIXCLS"] / ctx.fred["VXVCLS"]).loc[a:b] > 1).mean()
            ),
        }

    pre, post = stats(MODEL_START, TRAIN_END), stats(POST_START, None)
    moved = {
        k: (post[k] / pre[k] - 1) if pre[k] else np.nan
        for k in ("fast_flips", "slow_flips", "vol_persistence")
    }
    status = (
        "refuted"
        if any(abs(v) > 0.5 for v in moved.values() if np.isfinite(v))
        else "holds"
    )
    return Outcome(
        status,
        {
            "pre": {k: round(v, 3) for k, v in pre.items()},
            "post": {k: round(v, 3) for k, v in post.items()},
            "relative_change": {k: round(v, 3) for k, v in moved.items()},
        },
        "inputs only; 2022-01 to the cutoff against 2008-2021",
    )


# 2026-12-03, added after the synthetic power check (post-hoc): the card's fifth failure condition
# (costs) had no row in the plan's table. It reads the plain fast rule's flips and the synthetic
# worlds of power.py / oracle.py only, never a real forward return.
@eda_check(
    link="failure:costs",
    implication="daily turnover costs and the hold eat a plausible timing edge",
    refuted_if="an oracle trading the planted signal at IC 0.01 keeps alpha t >= 1.645 after 1x costs",
    post_hoc=True,
)
def failure_costs(ctx):
    from pathlib import Path

    data = Path(__file__).resolve().parent / "data"
    ml = pd.read_csv(data / "power_runs.csv")
    orc = pd.read_csv(data / "oracle_runs.csv")
    m, o = ml[ml.strength == 0.01], orc[orc.strength == 0.01]
    fast = _flips_per_year(ctx.fast, MODEL_START, TRAIN_END).median()
    oracle_pass = float((o.net_alpha_t >= 1.645).mean())
    return Outcome(
        "refuted" if oracle_pass >= 0.5 else "holds",
        {
            "fast_rule_flips_per_year": round(float(fast), 2),
            "ml_turnover_per_year": round(float(m.turnover_ann.mean()), 1),
            "ml_alpha_pct_per_year_net": round(100 * float(m.alpha_ann.mean()), 2),
            "oracle_alpha_pct_per_year_gross": round(
                100 * float(o.gross_alpha_ann.mean()), 2
            ),
            "oracle_alpha_pct_per_year_net": round(
                100 * float(o.net_alpha_ann.mean()), 2
            ),
            "oracle_pass_share_net": oracle_pass,
        },
        "post-hoc; synthetic worlds at planted IC 0.01 (5 bp, the hold) and the plain fast rule's flips",
    )
