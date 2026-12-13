"""IDEA-058 EDA, futures form: the card's own analyses (design §3a). One @eda_check per row of eda_plan.md §2,
and the standard panels of §3 in :func:`panels`.

Nine rows are descriptive (read to the exploratory cutoff, 2025-09-30). Three are the counted P7 looks: they pair
the score with the returns after it and read the training period only (to 2021-12-31, DX52) through
``predictive.run_look``. Nothing else here relates the score to a later return. Definitions are those of
eda_plan.md §0 and its §8 amendment, fixed before any check ran.
"""

from __future__ import annotations

import json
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
from knowledge.shared.eda.predictive import LOOKS_FILE, Look, declared_looks, run_look
from knowledge.shared.eda.stats import mean_nw

HERE = Path(__file__).parent
PLAN = HERE / "eda_plan.md"
CARD, FAMILY, TIER, HORIZON = "IDEA-058", "defensive_vol", "novel", 21
G56 = HERE.parent / "2026-12-07_cme_ext_breadth" / "results.json"
#: G56's 39 roots with full history, less ZQ (a money-market future, not a bond future; plan §0)
ROOTS = [r for r in json.loads(G56.read_text())["sets"]["d_all"] if r != "ZQ"]
#: the papers' four classes from the lake's seven (plan §0)
CLASS4 = {
    "energy": "commodity",
    "metals": "commodity",
    "agriculture": "commodity",
    "livestock": "commodity",
    "equity": "equity",
    "rates": "rates",
    "fx": "fx",
}
START = "2010-06-01"
WINDOW, MIN_OBS = 252, 230
MIN_CLASS, MIN_SCORED, MIN_COMMODITY = 3, 20, 10
MIN_MONTH_DAYS = (
    15  # month-end carry needs 15 days of carry in the month (the carry EDA's rule)
)
FFILL = 5  # a root's last value stands at a month-end for up to five sessions
REGIMES = ["vol_spike", "equity_bear", "post_2021"]
WEEKS = (pd.Timestamp("2010-07-01"), pd.Timestamp("2021-12-31"))  # G56's weekly window
TABLE_PERIODS = 257  # non-overlapping 21-session periods of the UP-26 tables
TABLE_BETS = {"theme104": 10.49, "equity12": 5.14, "track_a": 4.96}
PRIOR_IC, FULL_IC, N_TRIALS = 0.015, 0.03, 4
JUMP_SIGMA, OI_AHEAD, OI_BASE = 3.0, 5, 252
DESCRIPTIVE_END = pd.Period("2025-09", "M")
TRAIN_END = pd.Period("2021-12", "M")
#: CFTC legacy codes of the ten commodities IDEA-073's EDA mapped, and the earlier codes it joined
COT = {
    "088691": "GC",
    "084691": "SI",
    "085692": "HG",
    "076651": "PL",
    "075651": "PA",
    "067651": "CL",
    "023651": "NG",
    "002602": "ZC",
    "005602": "ZS",
    "001602": "ZW",
}
OLD_CODES = {"002601": "002602", "005601": "005602", "001601": "001602"}
USE_LAG = pd.Timedelta(
    days=7
)  # a report is used from its as-of Tuesday + 7 calendar days
EVENTS = ["2014-11", "2020-03", "2020-04", "2022-06", "2022-12"]


# ----------------------------------------------------------------------------- data


def _root(root: str, when: pd.Timestamp) -> SimpleNamespace:
    """One root on its own sessions (plan §8.1): returns, held contract, rolls, open interest, carry."""
    prices, liquidity = load_chain(root, START, when)
    spec = get_spec(root)
    cs = build_continuous(prices, liquidity, spec)
    by_day = continuous_returns(cs, dated="available")  # compounded by session below
    raw = pd.DataFrame({"ret": by_day, "session": cs.series["reference_date"]})
    raw = raw[raw.index <= when].dropna()
    # rows of one session compounded: a session the lake repeats carries a zero return in its copy
    ret = (1.0 + raw["ret"]).groupby(raw["session"]).prod() - 1.0
    ret.index = pd.DatetimeIndex(ret.index, name="session")
    series = cs.series[cs.series.index <= when].dropna(subset=["reference_date"])
    held = series.drop_duplicates("reference_date", keep="last").set_index(
        "reference_date"
    )["contract"]
    rolls = cs.rolls[(cs.rolls["reason"] != "start") & (cs.rolls["date"] <= when)]
    liq = liquidity[liquidity["date"] <= when].sort_values("date")
    liq = liq.drop_duplicates(["raw_symbol", "reference_date"], keep="last")
    oi = liq.groupby("reference_date")["open_interest"].sum(min_count=1)
    oi.index = pd.DatetimeIndex(oi.index, name="session")
    curve = curve_features(prices, liquidity, spec)
    curve = curve[curve.index <= when].dropna(subset=["reference_date"]).sort_index()
    curve = curve.drop_duplicates("reference_date", keep="last")
    carry = pd.Series(
        curve["carry"].to_numpy(float),
        index=pd.DatetimeIndex(curve["reference_date"], name="session"),
    ).sort_index()
    return SimpleNamespace(
        ret=ret.sort_index(),
        held=held,
        rolls=pd.DatetimeIndex(rolls["reference_date"].dropna()),
        oi=oi.sort_index(),
        carry=carry,
        cls=CLASS4[spec.asset_class],
        sector=spec.asset_class,
    )


def _month_end(frame: pd.DataFrame, sessions: pd.DatetimeIndex) -> pd.DataFrame:
    """Each column at the last union session of each month, a root's last value standing up to FFILL sessions."""
    f = frame.reindex(sessions).ffill(limit=FFILL)
    month = sessions.to_period("M")
    last = ~pd.Series(month).duplicated(keep="last").to_numpy()
    out = f.iloc[np.flatnonzero(last)]
    out.index = month[last]
    return out


def _month_end_carry(c: pd.Series) -> pd.Series:
    c = c.dropna()
    g = c.groupby(c.index.to_period("M"))
    return g.last().where(g.count() >= MIN_MONTH_DAYS)


def within_class_rank(
    panel: pd.DataFrame, classes: dict, min_class: int = MIN_CLASS
) -> pd.DataFrame:
    """Centred within-class rank (r - (n+1)/2)/(n-1), for classes with min_class or more names in the row."""
    cls = pd.Series(classes)
    out = pd.DataFrame(np.nan, index=panel.index, columns=panel.columns)
    for c in cls.unique():
        cols = [r for r in panel.columns if cls.get(r) == c]
        sub = panel[cols]
        n = sub.notna().sum(axis=1)
        w = sub.rank(axis=1).sub((n + 1) / 2, axis=0).div(n - 1, axis=0)
        out[cols] = w.where(n >= min_class, axis=0)
    return out


def _look_returns(
    roots: dict, sessions: pd.DatetimeIndex, classes: dict
) -> pd.DataFrame:
    """Plan §8.2: x = (z - class mean of z) x 1%, z = r / sigma to the session before; 0 on a missed session."""
    z, inside = {}, {}
    for r, x in roots.items():
        sig = x.ret.rolling(WINDOW, min_periods=MIN_OBS).std().shift(1)
        z[r] = (x.ret / sig).reindex(sessions)
        first, last = sig.first_valid_index(), x.ret.last_valid_index()
        inside[r] = pd.Series(
            (sessions >= first) & (sessions <= last) if first is not None else False,
            index=sessions,
        )
    z = pd.DataFrame(z)[ROOTS]
    cls = pd.Series(classes)[ROOTS]
    zbar = z.T.groupby(cls).transform("mean").T
    out = (z - zbar) * 0.01
    inside = pd.DataFrame(inside)[ROOTS]
    return out.mask(inside & out.isna(), 0.0).where(inside)


def build_context(clock=None):
    """Everything the checks read, loaded once (lake only, cut at the cutoff)."""
    when = check_clock(clock)
    roots = {r: _root(r, when) for r in ROOTS}
    classes = {r: x.cls for r, x in roots.items()}
    ret = pd.DataFrame({r: x.ret for r, x in roots.items()}).sort_index()[ROOTS]
    sessions = pd.DatetimeIndex(ret.index, name="session")
    month = sessions.to_period("M")
    last = ~pd.Series(month).duplicated(keep="last").to_numpy()
    ends = pd.Series(
        sessions[last], index=month[last]
    )  # month -> its last union session

    own = {r: x.ret for r, x in roots.items()}
    assert min(float(s.min()) for s in own.values()) > -1.0
    skew_d = pd.DataFrame(
        {r: s.rolling(WINDOW, min_periods=MIN_OBS).skew() for r, s in own.items()}
    )[ROOTS]
    vol_d = pd.DataFrame(
        {
            r: s.rolling(WINDOW, min_periods=MIN_OBS).std() * np.sqrt(252)
            for r, s in own.items()
        }
    )[ROOTS]
    mom_d = pd.DataFrame(
        {
            r: np.expm1(np.log1p(s).rolling(WINDOW, min_periods=MIN_OBS).sum())
            for r, s in own.items()
        }
    )[ROOTS]
    skew_m = _month_end(skew_d, sessions)
    score_m = -skew_m
    vol_m = _month_end(vol_d, sessions)
    mom_m = _month_end(mom_d, sessions)
    carry_m = pd.DataFrame(
        {r: _month_end_carry(x.carry) for r, x in roots.items()}
    ).sort_index()[ROOTS]
    carry12 = carry_m.rolling(12, min_periods=10).mean()
    carry_score = carry12 / vol_m.reindex(
        carry12.index
    )  # IDEA-067's score (the carry EDA)

    scored = score_m.notna().sum(axis=1)
    keep = score_m.index[(scored >= MIN_SCORED) & (score_m.index <= DESCRIPTIVE_END)]
    w = within_class_rank(score_m.loc[keep], classes)
    w_carry = within_class_rank(carry_score.reindex(keep), classes)
    w_mom = within_class_rank(mom_m.reindex(keep), classes)
    w_vol = within_class_rank(vol_m.reindex(keep), classes)

    regimes = load_regimes(REGIMES, start=START, clock=when)
    rm = regimes.index.to_period("M")
    in_state = regimes.groupby(rm).mean() > 0.5  # more than half of the sessions
    any_day = regimes.groupby(rm).max() > 0
    return SimpleNamespace(
        clock=when,
        roots=roots,
        classes=classes,
        ret=ret,
        sessions=sessions,
        ends=ends,
        skew_d=skew_d,
        skew_m=skew_m,
        score_m=score_m,
        vol_m=vol_m,
        mom_m=mom_m,
        carry_m=carry_m,
        carry_score=carry_score,
        w=w,
        w_carry=w_carry,
        w_mom=w_mom,
        w_vol=w_vol,
        regimes=regimes,
        in_state=in_state,
        any_day=any_day,
    )


# ----------------------------------------------------------------------------- helpers


def _r(x, n: int = 3):
    return None if x is None or not np.isfinite(x) else round(float(x), n)


def rank_corr(a: pd.Series, b: pd.Series, min_names: int = MIN_SCORED) -> float:
    both = pd.concat([a, b], axis=1).dropna()
    if len(both) < min_names:
        return np.nan
    return both.iloc[:, 0].rank().corr(both.iloc[:, 1].rank())


def rank_autocorr(
    panel: pd.DataFrame, lag: int, min_names: int = MIN_SCORED
) -> pd.Series:
    out = {
        t: rank_corr(panel.loc[t], panel.loc[t - lag], min_names)
        for t in panel.index
        if t - lag in panel.index
    }
    return pd.Series(out, dtype=float).dropna()


def _monthly_corr(
    a: pd.DataFrame, b: pd.DataFrame, min_names: int = MIN_SCORED
) -> pd.Series:
    return pd.Series(
        {t: rank_corr(a.loc[t], b.loc[t], min_names) for t in a.index if t in b.index},
        dtype=float,
    ).dropna()


def _flag(series_index: pd.Index, flag: pd.Series) -> pd.Series:
    return flag.reindex(series_index).fillna(False).astype(bool)


def _residual(y: pd.DataFrame, xs: list, min_names: int = MIN_SCORED) -> pd.DataFrame:
    """Per date, the residual of an OLS across names of y on the frames xs (with an intercept)."""
    out = pd.DataFrame(np.nan, index=y.index, columns=y.columns)
    for t in y.index:
        cols = [y.loc[t]] + [
            x.loc[t] if t in x.index else y.loc[t] * np.nan for x in xs
        ]
        d = pd.concat(cols, axis=1).dropna()
        if len(d) < min_names:
            continue
        A = np.column_stack(
            [np.ones(len(d))] + [d.iloc[:, k + 1] for k in range(len(xs))]
        )
        coef, *_ = np.linalg.lstsq(A, d.iloc[:, 0].to_numpy(), rcond=None)
        out.loc[t, d.index] = d.iloc[:, 0].to_numpy() - A @ coef
    return out


def _r2(y: pd.DataFrame, xs: list, min_names: int = MIN_SCORED) -> pd.Series:
    """Per date, R^2 of an OLS across names of y on the frames xs (with an intercept)."""
    out = {}
    for t in y.index:
        d = pd.concat([y.loc[t]] + [x.loc[t] for x in xs], axis=1).dropna()
        if len(d) < min_names:
            continue
        A = np.column_stack(
            [np.ones(len(d))] + [d.iloc[:, k + 1] for k in range(len(xs))]
        )
        yy = d.iloc[:, 0].to_numpy()
        coef, *_ = np.linalg.lstsq(A, yy, rcond=None)
        ss = ((yy - yy.mean()) ** 2).sum()
        out[t] = 1.0 - ((yy - A @ coef) ** 2).sum() / ss if ss > 0 else np.nan
    return pd.Series(out, dtype=float).dropna()


def _pr(lam: np.ndarray) -> float:
    lam = np.clip(lam, 0.0, None)
    return float(lam.sum() ** 2 / (lam**2).sum())


def _bets(ret: pd.DataFrame, classes: dict, start, end) -> dict:
    """G56's weekly count, the carry EDA's code: weekly returns z-scored per root, less the week's class mean."""
    d = ret.loc[start:end]
    grp = (1.0 + d).resample("W-WED")
    weekly = (grp.prod(min_count=1) - 1.0).where(grp.count() > 0)
    m = weekly.dropna()
    z = (m - m.mean()) / m.std()
    cls = pd.Series(classes)[list(d.columns)]
    within = z - z.T.groupby(cls).transform("mean").T
    return {
        "bets": _pr(np.linalg.eigvalsh(np.cov(within.to_numpy(), rowvar=False))),
        "weeks": int(len(m)),
        "first": str(m.index.min().date()),
        "last": str(m.index.max().date()),
    }


def power_read(bets: float, months: int) -> dict:
    """Plan §6: B_eq = bets x T_w / 257, the largest table B_eq reaches, and its pass probability."""
    from alpha_research.factory.config import load_factory_config
    from alpha_research.lead.prior import pass_probability

    b_eq = bets * months / TABLE_PERIODS
    table = next(
        (u for u, v in sorted(TABLE_BETS.items(), key=lambda kv: -kv[1]) if b_eq >= v),
        "track_a",
    )
    rules = load_factory_config().screen_rules_version()
    out = {
        "bets_within_class": _r(bets, 2),
        "months_T_w": int(months),
        "table_periods": TABLE_PERIODS,
        "bets_equivalent": _r(b_eq, 2),
        "table": table,
        "below_smallest": bool(b_eq < TABLE_BETS["track_a"]),
        "gate_rules": rules,
        "n_trials": N_TRIALS,
    }
    for ic in (0.01, PRIOR_IC, 0.02, FULL_IC):
        p, method = pass_probability(
            "screen", table, "cross_sectional", ic, N_TRIALS, gate_rules=rules
        )
        out[f"power_ic_{ic}"] = _r(p)
        out["method"] = method
    return out


# ----------------------------------------------------------------------------- who


def _cot_share(when: pd.Timestamp) -> SimpleNamespace:
    legacy = load_cot("legacy")
    legacy = legacy.assign(market_code=legacy["market_code"].replace(OLD_CODES))
    legacy = legacy[
        legacy["market_code"].isin(list(COT)) & (legacy["report_date"] <= when)
    ]
    oi = legacy["open_interest_all"]

    def weekly(v: pd.Series) -> pd.DataFrame:
        f = legacy.assign(v=v).pivot_table(
            index="report_date", columns="market_code", values="v", aggfunc="last"
        )
        f = f.rename(columns=COT).sort_index()
        f.index = pd.DatetimeIndex(f.index) + USE_LAG  # the day a report may be used
        return f

    small = weekly(
        (
            legacy["nonreportable_positions_long_all"]
            - legacy["nonreportable_positions_short_all"]
        )
        / oi
    )
    spec = weekly(
        (
            legacy["noncommercial_positions_long_all"]
            - legacy["noncommercial_positions_short_all"]
        )
        / oi
    )
    return SimpleNamespace(small=small, spec=spec)


def _at_month_ends(weekly: pd.DataFrame, ends: pd.Series) -> pd.DataFrame:
    f = weekly.reindex(pd.DatetimeIndex(ends.to_numpy()), method="ffill")
    f.index = ends.index
    return f


@eda_check(
    link="who",
    implication="If lottery buyers are behind it, small traders hold more of the positively skewed commodities",
    refuted_if="the median month-end Spearman across the 10 commodities of skewness with small traders' net "
    "long / open interest is 0 or below",
)
def small_traders_hold_positive_skew(ctx):
    cot = _cot_share(ctx.clock)
    names = list(COT.values())
    months = ctx.w.index
    ends = ctx.ends.reindex(months)
    skew = ctx.skew_m.loc[months, names]
    out = {}
    for label, frame in (("small_traders", cot.small), ("non_commercials", cot.spec)):
        share = _at_month_ends(frame, ends)[names]
        c = _monthly_corr(skew, share, min_names=8)
        nw = mean_nw(c, lags=12)
        out[label] = {
            "median": _r(c.median()),
            "mean": _r(nw["mean"]),
            "t_nw12": _r(nw["t"], 2),
            "share_above_0": _r((c > 0).mean()),
            "months": int(len(c)),
            "median_share_by_root": {k: _r(v) for k, v in share.median().items()},
        }
    med = out["small_traders"]["median"]
    status = "refuted" if med <= 0 else ("holds" if med >= 0.1 else "undecided")
    return Outcome(
        status,
        out,
        f"median {med:+.3f} (t {out['small_traders']['t_nw12']}); non-commercials "
        f"{out['non_commercials']['median']:+.3f}",
    )


# ----------------------------------------------------------------------------- pressure


@eda_check(
    link="pressure",
    implication="Buyers pile in after an upside jump: open interest grows more after up-jumps than after "
    "down-jumps",
    refuted_if="mean abnormal 5-session open-interest growth after up-jumps minus after down-jumps is 0 or below",
)
def oi_grows_after_up_jumps(ctx):
    up, dn, by_class = [], [], {}
    end = ctx.ends[DESCRIPTIVE_END]
    for r, x in ctx.roots.items():
        ret = x.ret[x.ret.index <= end]
        sig = ret.rolling(WINDOW, min_periods=MIN_OBS).std().shift(1)
        z = ret / sig
        lo = np.log(x.oi.where(x.oi > 0)).reindex(ret.index)
        ahead = lo.shift(-OI_AHEAD) - lo
        past = lo - lo.shift(OI_AHEAD)
        base = past.shift(OI_AHEAD).rolling(OI_BASE, min_periods=200).median()
        ab = (ahead - base).dropna()
        u = ab[ab.index.isin(z.index[z > JUMP_SIGMA])]
        d = ab[ab.index.isin(z.index[z < -JUMP_SIGMA])]
        up.append(u)
        dn.append(d)
        c = by_class.setdefault(x.cls, {"up": [], "down": []})
        c["up"].append(u)
        c["down"].append(d)
    u, d = pd.concat(up), pd.concat(dn)
    diff = float(u.mean() - d.mean())
    se = float(np.sqrt(u.var() / len(u) + d.var() / len(d)))
    cls_out = {}
    for c, v in by_class.items():
        cu, cd = pd.concat(v["up"]), pd.concat(v["down"])
        cls_out[c] = {
            "diff_pp": _r((cu.mean() - cd.mean()) * 100, 2),
            "n_up": int(len(cu)),
            "n_down": int(len(cd)),
        }
    nums = {
        "diff_pp": _r(diff * 100, 2),
        "welch_t": _r(diff / se, 2),
        "mean_up_pp": _r(u.mean() * 100, 2),
        "mean_down_pp": _r(d.mean() * 100, 2),
        "n_up": int(len(u)),
        "n_down": int(len(d)),
        "by_class": cls_out,
    }
    status = "refuted" if diff <= 0 else ("holds" if diff >= 0.005 else "undecided")
    return Outcome(
        status,
        nums,
        f"{diff * 100:+.2f} pp (Welch t {diff / se:.2f}); {len(u)} up-jumps, {len(d)} down-jumps",
    )


# ----------------------------------------------------------------------------- trace


@eda_check(
    link="trace",
    implication="Skew is a lasting trait of each future, so buyers can see and pay for it",
    refuted_if="the mean 12-month within-class rank autocorrelation (non-overlapping windows) is 0.1 or below",
)
def skew_is_a_lasting_trait(ctx):
    lags = {}
    for h in (1, 3, 6, 12, 24):
        ac = rank_autocorr(ctx.w, h)
        nw = mean_nw(ac, lags=max(h, 1))
        lags[h] = {"mean": _r(ac.mean()), "t_nw": _r(nw["t"], 2), "pairs": int(len(ac))}
    m12 = lags[12]["mean"]
    status = "refuted" if m12 <= 0.1 else ("holds" if m12 >= 0.2 else "undecided")
    return Outcome(
        status,
        {"by_lag": lags},
        f"12-month {m12:+.3f} (t {lags[12]['t_nw']}); 1-month {lags[1]['mean']:+.3f}",
    )


@eda_check(
    link="trace",
    implication="The score is skew, not carry, momentum or volatility under another name (P8, P6)",
    refuted_if="any median within-class rank correlation with carry, momentum or volatility is 0.5 or more in "
    "absolute value, or the median residual share 1-R^2 is under 0.4",
)
def skew_not_carry_or_momentum(ctx):
    corr = {}
    for name, other in (
        ("carry", ctx.w_carry),
        ("momentum_12m", ctx.w_mom),
        ("vol_252", ctx.w_vol),
    ):
        c = _monthly_corr(ctx.w, other)
        corr[name] = {
            "median": _r(c.median()),
            "mean": _r(c.mean()),
            "months": int(len(c)),
        }
    r2 = _r2(ctx.w, [ctx.w_carry, ctx.w_mom, ctx.w_vol])
    resid = float((1.0 - r2).median())
    meds = [abs(v["median"]) for v in corr.values()]
    if max(meds) >= 0.5 or resid < 0.4:
        status = "refuted"
    elif max(meds) < 0.3 and resid >= 0.6:
        status = "holds"
    else:
        status = "undecided"
    return Outcome(
        status,
        {
            "rank_corr": corr,
            "residual_share_median": _r(resid),
            "r2_months": int(len(r2)),
        },
        "carry {:+.2f}, momentum {:+.2f}, volatility {:+.2f}; residual share {:.2f}".format(
            corr["carry"]["median"],
            corr["momentum_12m"]["median"],
            corr["vol_252"]["median"],
            resid,
        ),
    )


# ----------------------------------------------------------------------------- returns: breadth and power


@eda_check(
    link="returns",
    implication="The 38 roots hold enough separate bets inside their classes for a rank to work",
    refuted_if="weekly within-class bets (G56's count, 2010-07 to 2021-12) are under 5",
)
def within_class_bets(ctx):
    b = _bets(ctx.ret, ctx.classes, *WEEKS)
    months = int(len(ctx.w.loc[:DESCRIPTIVE_END]))
    power = power_read(b["bets"], months)
    bets = b["bets"]
    status = "refuted" if bets < 5 else ("holds" if bets >= 10 else "undecided")
    return Outcome(
        status,
        {**b, "bets": _r(bets, 2), "power": power},
        f"{bets:.2f} weekly within-class bets; B_eq {power['bets_equivalent']} -> {power['table']}, "
        f"power at IC {PRIOR_IC} = {power[f'power_ic_{PRIOR_IC}']}",
    )


# ----------------------------------------------------------------------------- returns: the three counted P7 looks


def _look(look_id: str) -> Look:
    q = declared_looks(PLAN)[look_id]
    return Look(CARD, look_id, FAMILY, TIER, HORIZON, q, "cross_sectional")


def _run_once(look: Look, score: pd.DataFrame, returns: pd.DataFrame) -> dict:
    """Run a declared look once; afterwards read the recorded result (a look is never repeated)."""
    f = HERE / LOOKS_FILE
    if f.exists():
        for rec in json.loads(f.read_text()):
            if rec.get("spec_hash") == look.spec_hash() and rec.get("recorded"):
                return rec
    return run_look(look, score, returns, plan_path=PLAN)


def _look_nums(rec: dict) -> dict:
    keys = (
        "ic_mean",
        "t",
        "n",
        "p_value",
        "bh_adjusted_p",
        "n_family_specs",
        "research_clock",
        "ledger_id",
    )
    return {k: rec.get(k) for k in keys}


def _on_sessions(frame: pd.DataFrame, ends: pd.Series) -> pd.DataFrame:
    """Month rows re-indexed by the month's last union session (the look aligns them with daily returns)."""
    out = frame.copy()
    out.index = pd.DatetimeIndex(ends.reindex(frame.index).to_numpy(), name="session")
    return out


def look_inputs(ctx) -> SimpleNamespace:
    """The scores and the return of the three looks (plan §4, §8.2), built once."""
    if getattr(ctx, "_looks", None) is not None:
        return ctx._looks
    x = _look_returns(ctx.roots, ctx.sessions, ctx.classes)
    resid = _residual(ctx.w, [ctx.w_carry, ctx.w_mom])
    com = [r for r in ROOTS if ctx.classes[r] == "commodity"]
    s_com = ctx.score_m[com]
    s_com = s_com[
        (s_com.notna().sum(axis=1) >= MIN_COMMODITY) & (s_com.index <= DESCRIPTIVE_END)
    ]
    ctx._looks = SimpleNamespace(
        x=x,
        p1=_on_sessions(ctx.w, ctx.ends),
        p2=_on_sessions(resid.dropna(how="all"), ctx.ends),
        p3=_on_sessions(s_com, ctx.ends),
        commodity=com,
    )
    return ctx._looks


@eda_check(
    link="returns",
    implication="Inside each class, the most negatively skewed futures earn more over the next month (P7-1)",
    refuted_if="mean rank IC <= 0",
    tier="predictive",
)
def p7_within_class_ic(ctx):
    li = look_inputs(ctx)
    rec = _run_once(_look("P7-1"), li.p1, li.x)
    ctx.p7_1 = rec
    ic = rec["ic_mean"]
    status = "refuted" if ic <= 0 else ("holds" if ic >= 0.010 else "undecided")
    return Outcome(
        status,
        _look_nums(rec),
        f"mean rank IC {ic:+.4f} (t {rec['t']:.2f}, {rec['n']} month-ends), train to {rec['research_clock']}",
    )


@eda_check(
    link="returns",
    implication="Part of it is not in carry or momentum, so it adds to the base book (P7-2)",
    refuted_if="mean rank IC <= 0",
    tier="predictive",
)
def p7_beyond_carry_momentum(ctx):
    li = look_inputs(ctx)
    rec = _run_once(_look("P7-2"), li.p2, li.x)
    ic = rec["ic_mean"]
    first = getattr(ctx, "p7_1", None)
    half = 0.5 * first["ic_mean"] if first and first["ic_mean"] > 0 else None
    if ic <= 0:
        status = "refuted"
    elif half is not None and ic >= half:
        status = "holds"
    else:
        status = "undecided"
    return Outcome(
        status,
        {**_look_nums(rec), "half_of_p7_1": _r(half, 4) if half is not None else None},
        f"mean rank IC {ic:+.4f} (t {rec['t']:.2f}, {rec['n']} month-ends), train to {rec['research_clock']}",
    )


@eda_check(
    link="returns",
    implication="Among commodities alone, where the published evidence is strongest, the most negatively "
    "skewed earn more (P7-3)",
    refuted_if="mean rank IC <= 0",
    tier="predictive",
)
def p7_commodities(ctx):
    li = look_inputs(ctx)
    rec = _run_once(_look("P7-3"), li.p3, li.x[li.commodity])
    ic = rec["ic_mean"]
    status = "refuted" if ic <= 0 else ("holds" if ic >= 0.015 else "undecided")
    return Outcome(
        status,
        _look_nums(rec),
        f"mean rank IC {ic:+.4f} (t {rec['t']:.2f}, {rec['n']} month-ends), train to {rec['research_clock']}",
    )


# ----------------------------------------------------------------------------- failure conditions


def tail_betas(ctx) -> pd.DataFrame:
    """Month-end tail beta of each root to ES over the trailing 252 ES sessions (ES's lowest-decile days)."""
    if getattr(ctx, "_tail", None) is not None:
        return ctx._tail
    es = ctx.roots["ES"].ret
    others = [r for r in ROOTS if r != "ES"]
    out = pd.DataFrame(np.nan, index=ctx.w.index, columns=ROOTS)
    for m in ctx.w.index:
        t = ctx.ends[m]
        win = es[es.index <= t].iloc[-WINDOW:]
        if len(win) < MIN_OBS:
            continue
        days = win.index[win <= win.quantile(0.10)]
        e = win.loc[days].to_numpy()
        for r in others:
            y = ctx.ret[r].reindex(days).to_numpy()
            ok = np.isfinite(y)
            if ok.sum() < 15:
                continue
            ee, yy = e[ok], y[ok]
            v = ((ee - ee.mean()) ** 2).sum()
            out.loc[m, r] = (
                ((ee - ee.mean()) * (yy - yy.mean())).sum() / v if v > 0 else np.nan
            )
    ctx._tail = out
    return out


@eda_check(
    link="failure:equity_bear",
    implication="The negatively skewed futures are the ones that fall with an equity crash, so the long side "
    "loses together in a bear market (P3)",
    refuted_if="the median month-end within-class Spearman of skewness with tail beta to ES is 0 or above",
)
def negative_skew_is_crash_exposure(ctx):
    tb = tail_betas(ctx)
    w_skew = within_class_rank(
        ctx.skew_m.reindex(ctx.w.index).drop(columns="ES"), ctx.classes
    )
    w_tb = within_class_rank(tb.drop(columns="ES"), ctx.classes)
    c = _monthly_corr(w_skew, w_tb)
    med = float(c.median())
    ac, f = _rank_ac_by_flag(ctx.w, ctx.in_state["equity_bear"])
    status = "refuted" if med >= 0 else ("holds" if med <= -0.1 else "undecided")
    return Outcome(
        status,
        {
            "median": _r(med),
            "mean": _r(c.mean()),
            "share_below_0": _r((c < 0).mean()),
            "months": int(len(c)),
            "median_tail_beta_by_class": {
                k: _r(v)
                for k, v in tb.median().groupby(pd.Series(ctx.classes)).median().items()
            },
            "rank_autocorr_1m": {
                "equity_bear_months": _r(ac[f].mean()),
                "other_months": _r(ac[~f].mean()),
                "months_inside": int(f.sum()),
            },
        },
        f"median {med:+.3f} over {len(c)} month-ends",
    )


def _rank_ac_by_flag(w: pd.DataFrame, flag: pd.Series, lag: int = 1):
    ac = rank_autocorr(w, lag)
    return ac, _flag(ac.index, flag)


def largest_day_share(ctx) -> pd.DataFrame:
    """Month-end share of the largest single day in sum |r - mean|^3 over each root's trailing 252 sessions."""
    out = pd.DataFrame(np.nan, index=ctx.w.index, columns=ROOTS)
    for r, x in ctx.roots.items():
        for m in ctx.w.index:
            win = x.ret[x.ret.index <= ctx.ends[m]].iloc[-WINDOW:]
            if len(win) < MIN_OBS:
                continue
            a = np.abs(win.to_numpy() - win.mean()) ** 3
            out.loc[m, r] = a.max() / a.sum()
    return out


@eda_check(
    link="failure:vol_spike",
    implication="In a volatility shock one day sets the trailing skew, so the ranking is noise",
    refuted_if="the largest-day share, months with a vol_spike day over others, is under 1.1 and the 1-month "
    "within-class rank autocorrelation is not lower in those months",
)
def one_day_sets_the_skew(ctx):
    share = largest_day_share(ctx).median(axis=1)
    f = _flag(share.index, ctx.any_day["vol_spike"])
    ratio = float(share[f].mean() / share[~f].mean())
    ac, fa = _rank_ac_by_flag(ctx.w, ctx.any_day["vol_spike"])
    diff = float(ac[fa].mean() - ac[~fa].mean())
    if ratio >= 1.1 and diff < 0:
        status = "holds"
    elif ratio < 1.1 and diff >= 0:
        status = "refuted"
    else:
        status = "undecided"
    return Outcome(
        status,
        {
            "share_ratio": _r(ratio),
            "share_inside": _r(share[f].mean()),
            "share_outside": _r(share[~f].mean()),
            "share_median_all": _r(share.median()),
            "months_inside": int(f.sum()),
            "rank_autocorr_1m_inside": _r(ac[fa].mean()),
            "rank_autocorr_1m_outside": _r(ac[~fa].mean()),
            "difference": _r(diff),
        },
        f"share ratio {ratio:.2f}; persistence {ac[fa].mean():.2f} inside vs {ac[~fa].mean():.2f} outside",
    )


@eda_check(
    link="failure:post_2021",
    implication="After publication the effect is traded away: the within-class spread of skew or its "
    "persistence falls",
    refuted_if="the within-class IQR ratio, post_2021 over earlier months, is 1 or more and the later 12-month "
    "persistence is not lower",
)
def dispersion_after_2021(ctx):
    s = ctx.score_m.reindex(ctx.w.index).where(ctx.w.notna())
    cls = pd.Series(ctx.classes)[ROOTS]
    flag = _flag(s.index, ctx.in_state["post_2021"])
    ratios = {}
    for c in cls.unique():
        sub = s[cls[cls == c].index]
        ok = sub.notna().sum(axis=1) >= MIN_CLASS
        iqr = (sub.quantile(0.75, axis=1) - sub.quantile(0.25, axis=1))[ok]
        fl = flag.reindex(iqr.index)
        ratios[c] = _r(float(iqr[fl].median() / iqr[~fl].median()))
    ratio = float(np.median([v for v in ratios.values() if v is not None]))
    ac12 = rank_autocorr(ctx.w, 12)
    f12 = _flag(ac12.index, ctx.in_state["post_2021"])
    after, before = float(ac12[f12].mean()), float(ac12[~f12].mean())
    fell = ratio < 1 or after < before
    return Outcome(
        "holds" if fell else "refuted",
        {
            "iqr_ratio_median_over_classes": _r(ratio),
            "iqr_ratio_by_class": ratios,
            "rank_autocorr_12m_after": _r(after),
            "rank_autocorr_12m_before": _r(before),
            "months_post": int(flag.sum()),
            "pairs_after": int(f12.sum()),
        },
        f"IQR ratio {ratio:.2f}; 12-month persistence {after:.2f} after vs {before:.2f} before",
    )


@eda_check(
    link="failure:static_allocation",
    implication="The within-class ranking is not a fixed ordering, so a return would not be a static "
    "allocation (thesis condition 4, checked on the signal alone)",
    refuted_if="each root's own mean rank explains 50% or more of the variance of the month-end within-class rank",
)
def not_a_fixed_ordering(ctx):
    long = ctx.w.stack().dropna().rename("w").reset_index()
    long.columns = ["month", "root", "w"]
    grand = long["w"].mean()
    total = ((long["w"] - grand) ** 2).sum()
    means = long.groupby("root")["w"].transform("mean")
    share = float(((means - grand) ** 2).sum() / total)
    com = long[long["root"].map(ctx.classes) == "commodity"].copy()
    com["sector"] = com["root"].map({r: x.sector for r, x in ctx.roots.items()})
    sec = com.groupby("sector")["w"].transform("mean")
    sector_share = float(
        ((sec - com["w"].mean()) ** 2).sum() / ((com["w"] - com["w"].mean()) ** 2).sum()
    )
    by_class = {}
    for c, g in long.groupby(long["root"].map(ctx.classes)):
        m = g.groupby("root")["w"].transform("mean")
        by_class[c] = _r(
            float(
                ((m - g["w"].mean()) ** 2).sum() / ((g["w"] - g["w"].mean()) ** 2).sum()
            )
        )
    return Outcome(
        "refuted" if share >= 0.5 else "holds",
        {
            "fixed_root_share": _r(share),
            "by_class": by_class,
            "commodity_sector_share": _r(sector_share),
            "root_months": int(len(long)),
        },
        f"fixed per-root share {share:.2f}; commodity sectors {sector_share:.2f}",
    )


# ----------------------------------------------------------------------------- standard panels (plan §3)


def panels(ctx) -> dict:
    """P1, P4, P5, P6 of plan §3 (P3 and P8 are rows of §2; P2 is not used). Descriptive only."""
    w, s = ctx.w, ctx.score_m.reindex(ctx.w.index)
    cls = pd.Series(ctx.classes)[ROOTS]
    # P1: coverage, largest days, CL in April 2020, the score by class
    cov, big = {}, {}
    for r, x in ctx.roots.items():
        span = ctx.sessions[
            (ctx.sessions >= x.ret.index.min()) & (ctx.sessions <= x.ret.index.max())
        ]
        first_score = ctx.skew_d[r].first_valid_index()
        cov[r] = {
            "class": x.cls,
            "sector": x.sector,
            "first_return": str(x.ret.index.min().date()),
            "first_score": str(first_score.date()) if first_score is not None else None,
            "scored_month_ends": int(w[r].notna().sum()),
            "sessions_missing_in_span": int(len(span) - x.ret.index.isin(span).sum()),
            "rolls": int(len(x.rolls)),
        }
        top = x.ret.abs().sort_values(ascending=False).head(5).index
        after_roll = set(x.rolls) | {
            ctx.sessions[min(i + 1, len(ctx.sessions) - 1)]
            for i in ctx.sessions.get_indexer(x.rolls)
            if i >= 0
        }
        big[r] = [
            {
                "session": str(d.date()),
                "ret": _r(x.ret[d], 4),
                "roll_or_next": bool(d in after_roll),
            }
            for d in top
        ]
    cl = ctx.roots["CL"]
    april = {
        str(d.date()): {"ret": _r(cl.ret.get(d, np.nan), 4), "held": cl.held.get(d)}
        for d in pd.to_datetime(
            ["2020-04-17", "2020-04-20", "2020-04-21", "2020-04-22"]
        )
    }
    drop = pd.to_datetime(["2020-04-20", "2020-04-21"])
    cl_wo = cl.ret.drop(drop, errors="ignore")
    cl_skew = {}
    for m in ["2020-04", "2020-06", "2020-12", "2021-03"]:
        t = ctx.ends[pd.Period(m, "M")]
        a = cl.ret[cl.ret.index <= t].iloc[-WINDOW:]
        b = cl_wo[cl_wo.index <= t].iloc[-WINDOW:]
        cl_skew[m] = {"with": _r(a.skew()), "without_04_20_21": _r(b.skew())}
    dist = {
        c: {
            q: _r(v)
            for q, v in s[cls[cls == c].index]
            .stack()
            .dropna()
            .quantile([0.1, 0.25, 0.5, 0.75, 0.9])
            .items()
        }
        for c in cls.unique()
    }
    # P4: within-class IQR by year and class; the classes around the events
    iqr_year = {}
    for c in cls.unique():
        sub = s[cls[cls == c].index]
        iqr = sub.quantile(0.75, axis=1) - sub.quantile(0.25, axis=1)
        iqr_year[c] = {
            str(k): _r(v) for k, v in iqr.groupby(iqr.index.year).median().items()
        }
    events = {}
    for m in EVENTS:
        p = pd.Period(m, "M")
        if p not in s.index:
            continue
        row = s.loc[p]
        events[m] = {
            c: {
                "median_score": _r(row[cls[cls == c].index].median()),
                "most_negative_skew": row[cls[cls == c].index].idxmax(),
                "most_positive_skew": row[cls[cls == c].index].idxmin(),
            }
            for c in cls.unique()
        }
    # P5: leader tenure in the class's top third; commodity sectors in the top and bottom thirds
    pct = pd.DataFrame(np.nan, index=w.index, columns=ROOTS)
    for c in cls.unique():
        cols = list(cls[cls == c].index)
        pct[cols] = w[cols].rank(axis=1, pct=True)
    top = pct > 2 / 3
    bottom = pct <= 1 / 3
    runs = {}
    for r in ROOTS:
        t = top[r][w[r].notna()].astype(int).to_numpy()
        lengths, n = [], 0
        for v in t:
            if v:
                n += 1
            elif n:
                lengths.append(n)
                n = 0
        if n:
            lengths.append(n)
        runs[r] = lengths
    tenure = {
        c: _r(
            float(np.median(sum((runs[r] for r in cls[cls == c].index), [])) or np.nan),
            1,
        )
        for c in cls.unique()
    }
    com = list(cls[cls == "commodity"].index)
    sector = pd.Series({r: ctx.roots[r].sector for r in com})
    names = sector.value_counts(normalize=True)
    fill = {}
    for label, f in (("top_third", top), ("bottom_third", bottom)):
        sub = f[com].stack().dropna().astype(bool)
        sub = sub[sub]
        got = sector.reindex(sub.index.get_level_values(1)).value_counts(normalize=True)
        fill[label] = {k: _r(got.get(k, 0.0)) for k in names.index}
    # P6: the curve overlap inside commodities
    com_carry = _monthly_corr(w[com], ctx.w_carry[com], min_names=MIN_COMMODITY)
    return {
        "P1": {
            "coverage": cov,
            "largest_days": big,
            "cl_april_2020": april,
            "cl_skew_with_without": cl_skew,
            "score_by_class": dist,
            "month_ends": {
                "first": str(w.index.min()),
                "last": str(w.index.max()),
                "n": int(len(w)),
            },
            "roots_per_month": {
                "median": float(w.notna().sum(axis=1).median()),
                "min": int(w.notna().sum(axis=1).min()),
            },
        },
        "P4": {"within_class_iqr_by_year": iqr_year, "events": events},
        "P5": {
            "median_top_third_run_months": tenure,
            "commodity_sector_share_of_names": {k: _r(v) for k, v in names.items()},
            "commodity_sector_fill": fill,
        },
        "P6": {
            "commodity_rank_corr_with_carry": {
                "median": _r(com_carry.median()),
                "mean": _r(com_carry.mean()),
                "months": int(len(com_carry)),
            }
        },
    }


if __name__ == "__main__":
    # PYTHONPATH=. python knowledge/studies/2026-12-12_eda_skew-premium/checks.py  (the panels of plan §3)
    (HERE / "panels.json").write_text(
        json.dumps(panels(build_context()), indent=1, default=str) + "\n"
    )
