"""IDEA-064 EDA — the card's own analyses (design §3a). One @eda_check per row of eda_plan.md §2.

Nine rows are descriptive (read to the exploratory cutoff, 2025-09-30). Two are the counted P7
looks of the plan (§4): they pair the month-end nearness rank with the next 21 sessions' total
return and read the training period only (to 2021-12-31, DX52) through ``predictive.run_look``.
A look is run once and written to the signal ledger; a later ``eda run`` reads the recorded
result back from ``p7_looks.json`` instead of running it again.

How each "expected" / "refuted if" cell of the plan becomes a status is written in each check:
``holds`` when the expected cell is met, ``refuted`` when the refuted cell is met, ``undecided``
in between.
"""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd

from knowledge.shared.eda import panels as P
from knowledge.shared.eda.checks import Outcome, eda_check
from knowledge.shared.eda.data import load_etf_panel, load_regimes
from knowledge.shared.eda.predictive import LOOKS_FILE, Look, declared_looks, run_look
from knowledge.shared.eda.stats import row_spearman, xs_rank

HERE = Path(__file__).resolve().parent
PLAN = HERE / "eda_plan.md"
CARD = "IDEA-064"
FAMILY = "xs_momentum"
TIER = "novel"
HORIZON = 21

# The theme pool's 77 equity picks (config/universe/core_etfs.yaml without the 17 bond picks,
# the 10 commodity picks and the 2 cash ETFs), in the file's order.
UNIVERSE = (
    "SPY IWM EFA EEM EWJ VGK INDA QUAL USMV IWD IWN IWO XLK XLF XLE XLV XLI XLY XLP XLU XLB "
    "IYR VOX SMH IGV FDN CIBR SKYY BOTZ KBE KRE KIE XBI IHI XHB XRT ITA IYT XOP OIH AMLP GDX "
    "GDXJ SILJ COPX XME URA ICLN LIT IGF MOO KWEB MTUM SCHD IJH RSP FXI EWT EWY EWZ EWW EWC "
    "EWU EWG EWQ EWL EWA EWH EZA EWS EWI EWP ILF AAXJ VNM KSA EIDO"
).split()
# Fixed in the plan for the mania condition.
THEMATIC = "SMH IGV FDN CIBR SKYY BOTZ XBI ICLN LIT URA KWEB GDXJ SILJ".split()
START = "2000-01-01"
SAMPLE_START = "2002-01-01"
WINDOW = 252


def _fresh(hit: pd.DataFrame, quiet: int = 21) -> pd.DataFrame:
    """A crossing after at least ``quiet`` sessions without one."""
    prior = hit.astype(float).shift(1).rolling(quiet, min_periods=quiet).sum()
    return hit & (prior == 0)


def split_adjusted_price(close: pd.DataFrame, ret: pd.DataFrame, band=(0.70, 1.40)):
    """As-traded price index without split jumps (plan amendment 2026-12-02).

    The daily change is the change of ``close``, except where ``close``'s change over the day's
    total return falls outside ``band`` (a split or reverse split): there the total return is
    used. Distributions stay in the index.
    """
    chg = close / close.ffill().shift(
        1
    )  # against the last valid close (bridges a missing day)
    ratio = chg / (1 + ret)
    split = (ratio < band[0]) | (ratio > band[1])
    step = chg.where(~split, 1 + ret)
    price = step.where(close.notna()).fillna(1.0).cumprod().where(close.notna())
    return price, split


def build_context(clock=None):
    """Everything the checks read, loaded once (lake only, cut at the cutoff)."""
    panel = load_etf_panel(UNIVERSE, start=START, clock=clock)
    close, ret = panel["close"], panel["ret"]
    idx = close.index
    price, splits = split_adjusted_price(close, ret)
    # Nearness at t uses the split-adjusted as-traded price up to and including t (end-of-day
    # signal; plan amendment 2026-12-02).
    hi = price.rolling(WINDOW, min_periods=WINDOW).max()
    near = price / hi
    prev_hi = price.shift(1).rolling(WINDOW, min_periods=WINDOW).max()
    prev_lo = price.shift(1).rolling(WINDOW, min_periods=WINDOW).min()
    fresh_hi = _fresh((price > prev_hi) & prev_hi.notna())
    fresh_lo = _fresh((price < prev_lo) & prev_lo.notna())
    vol = panel["volume"].where(panel["volume"] > 0)
    dv = close * vol
    abn = np.log(dv / dv.rolling(63, min_periods=40).median().shift(1))

    tr = (1 + ret.fillna(0)).cumprod().where(ret.notna() | close.notna())
    mom = P.momentum_12_1(tr).where(near.notna())
    invvol = 1.0 / ret.rolling(63, min_periods=50).std()
    beta = P.trailing_beta(ret, ret["SPY"], WINDOW)

    me = pd.DatetimeIndex(idx.to_series().groupby(idx.to_period("M")).max().to_numpy())
    regimes = load_regimes(
        ["equity_bear", "bear_rebound", "low_vol", "high_vol"], start=START, clock=clock
    )
    m = SimpleNamespace(
        near=near.reindex(me),
        mom=mom.reindex(me),
        invvol=invvol.reindex(me).where(near.reindex(me).notna()),
        beta=beta.reindex(me).where(near.reindex(me).notna()),
        regimes=regimes.reindex(me),
    )
    return SimpleNamespace(
        panel=panel,
        close=close,
        price=price,
        splits=splits,
        ret=ret,
        near=near,
        fresh_hi=fresh_hi,
        fresh_lo=fresh_lo,
        abn=abn,
        mom=mom,
        beta=beta,
        me=me,
        m=m,
    )


# ---------- helpers ----------


def _fe_cluster_ols(y, X, groups, clusters):
    """OLS of y on X with group (ETF) fixed effects and SEs clustered by date."""
    df = pd.DataFrame(X).assign(_y=y, _g=groups)
    dm = df.groupby("_g").transform(lambda s: s - s.mean())
    Xw, yw = dm.drop(columns="_y").to_numpy(float), dm["_y"].to_numpy(float)
    XtX_inv = np.linalg.pinv(Xw.T @ Xw)
    b = XtX_inv @ Xw.T @ yw
    e = yw - Xw @ b
    u = pd.DataFrame(Xw * e[:, None]).groupby(np.asarray(clusters)).sum().to_numpy()
    cov = XtX_inv @ (u.T @ u) @ XtX_inv
    se = np.sqrt(np.clip(np.diag(cov), 0, None))
    return pd.DataFrame(
        {"b": b, "se": se, "t": b / se}, index=list(pd.DataFrame(X).columns)
    )


def _long(ctx, extra: dict) -> pd.DataFrame:
    """Pooled ETF-days from SAMPLE_START: abnormal volume, |r| decile, plus ``extra`` frames."""
    cols = {"abn": ctx.abn, "absr": ctx.ret.abs(), **extra}
    d = pd.concat(
        {k: v.loc[SAMPLE_START:].stack(future_stack=True) for k, v in cols.items()},
        axis=1,
    )
    d.index.names = ["date", "etf"]
    d = d.dropna(subset=["abn", "absr"])
    d = d[np.isfinite(d["abn"])]
    d["dec"] = d.groupby(level="etf")["absr"].transform(
        lambda s: np.minimum(np.ceil(s.rank(pct=True) * 10), 10)
    )
    return d


def _dec_dummies(d: pd.DataFrame) -> pd.DataFrame:
    return pd.get_dummies(
        d["dec"].astype(int), prefix="absr_dec", drop_first=True, dtype=float
    )


def _ranks(frame: pd.DataFrame) -> pd.DataFrame:
    return xs_rank(frame)


def _top_third(frame: pd.DataFrame) -> pd.DataFrame:
    return _ranks(frame) >= 2 / 3


def _iqr(frame: pd.DataFrame) -> pd.Series:
    q = frame.quantile([0.25, 0.75], axis=1).T
    out = q[0.75] - q[0.25]
    return out.where(frame.notna().sum(axis=1) >= 5)


# ---------- who ----------


@eda_check(
    link="who",
    implication="Holders act at the reference point: trading jumps on the day a basket sets a fresh "
    "52-week high or low, more than its price move alone explains",
    refuted_if="fresh-high coefficient <= 0, or t < 1, after the |r| control",
)
def volume_jumps_at_the_high(ctx):
    fh, fl = ctx.fresh_hi.astype(float), ctx.fresh_lo.astype(float)
    d = _long(ctx, {"fh0": fh, "fh1": fh.shift(1), "fl0": fl, "fl1": fl.shift(1)})
    d = d.dropna(subset=["fh0", "fh1", "fl0", "fl1"])
    X = pd.concat([d[["fh0", "fh1", "fl0", "fl1"]], _dec_dummies(d)], axis=1)
    fit = _fe_cluster_ols(
        d["abn"].to_numpy(),
        X,
        d.index.get_level_values("etf"),
        d.index.get_level_values("date"),
    )
    nums = {
        "n_obs": int(len(d)),
        "n_fresh_high": int(d["fh0"].sum()),
        "n_fresh_low": int(d["fl0"].sum()),
    }
    for k in ("fh0", "fh1", "fl0", "fl1"):
        nums[f"b_{k}"] = float(fit.loc[k, "b"])
        nums[f"t_{k}"] = float(fit.loc[k, "t"])
    b, t = nums["b_fh0"], nums["t_fh0"]
    if b <= 0 or t < 1:
        return Outcome(
            "refuted",
            nums,
            f"fresh high {b:+.3f} log volume (t {t:.1f}) after the |r| control",
        )
    if b >= 0.05 and t >= 2 and nums["b_fl0"] > 0:
        return Outcome(
            "holds",
            nums,
            f"+{b:.3f} log dollar volume on a fresh high (t {t:.1f}), low {nums['b_fl0']:+.3f}",
        )
    return Outcome(
        "undecided", nums, f"fresh high {b:+.3f} (t {t:.1f}), low {nums['b_fl0']:+.3f}"
    )


# ---------- pressure ----------


@eda_check(
    link="pressure",
    implication="Disposition sellers meet buyers just below the high, so turnover is higher there "
    "than in the middle of the range",
    refuted_if="the [0.98, 1) band not above the base [0.90, 0.98) (<= 0)",
)
def turnover_high_just_below_the_high(ctx):
    cross = (
        ctx.fresh_hi
        | ctx.fresh_hi.shift(1, fill_value=False)
        | ctx.fresh_lo
        | ctx.fresh_lo.shift(1, fill_value=False)
    )
    d = _long(ctx, {"near": ctx.near, "cross": cross.astype(float)})
    d = d.dropna(subset=["near"])
    d = d[(d["cross"] == 0) & (d["near"] < 1.0)]
    n = d["near"]
    bands = pd.DataFrame(
        {
            "b98": (n >= 0.98).astype(float),
            "b80": ((n >= 0.80) & (n < 0.90)).astype(float),
            "blow": (n < 0.80).astype(float),
        },
        index=d.index,
    )
    X = pd.concat([bands, _dec_dummies(d)], axis=1)
    fit = _fe_cluster_ols(
        d["abn"].to_numpy(),
        X,
        d.index.get_level_values("etf"),
        d.index.get_level_values("date"),
    )
    nums = {"n_obs": int(len(d))}
    for k, lab in (("b98", "098_100"), ("b80", "080_090"), ("blow", "below_080")):
        nums[f"b_{lab}"] = float(fit.loc[k, "b"])
        nums[f"t_{lab}"] = float(fit.loc[k, "t"])
        nums[f"share_{lab}"] = float(bands[k].mean())
    b, t = nums["b_098_100"], nums["t_098_100"]
    if b <= 0:
        return Outcome(
            "refuted",
            nums,
            f"just below the high {b:+.3f} log volume vs the base (t {t:.1f})",
        )
    if b >= 0.02 and t >= 2:
        return Outcome(
            "holds", nums, f"+{b:.3f} log volume just below the high (t {t:.1f})"
        )
    return Outcome(
        "undecided", nums, f"{b:+.3f} log volume just below the high (t {t:.1f})"
    )


# ---------- trace ----------


@eda_check(
    link="trace",
    implication="The nearness rank is not 12-1 momentum relabelled and not a volatility or beta sort",
    refuted_if="mean correlation with 12-1 momentum >= 0.85, or with inverse volatility >= 0.6",
)
def nearness_is_its_own_trait(ctx):
    m = ctx.m
    nums = {}
    for name, other in (("mom_12_1", m.mom), ("inv_vol", m.invvol), ("beta", m.beta)):
        c = row_spearman(m.near, other).dropna()
        nums[f"rho_{name}"] = float(c.mean())
        nums[f"rho_{name}_p10"] = float(c.quantile(0.10))
        nums[f"rho_{name}_p90"] = float(c.quantile(0.90))
    red = P.redundancy(m.near, {"mom_12_1": m.mom, "inv_vol": m.invvol, "beta": m.beta})
    ctx.redundancy = red
    nums["residual_share"] = red["residual_share_mean"]
    nums["n_month_ends"] = int(row_spearman(m.near, m.mom).notna().sum())
    rm, rv, rb = nums["rho_mom_12_1"], nums["rho_inv_vol"], nums["rho_beta"]
    if rm >= 0.85 or rv >= 0.6:
        return Outcome(
            "refuted", nums, f"rank corr with 12-1 {rm:.2f}, with inverse vol {rv:.2f}"
        )
    if 0.5 <= rm <= 0.75 and rv < 0.4 and -rb < 0.4:
        return Outcome(
            "holds",
            nums,
            f"rank corr with 12-1 {rm:.2f}, inverse vol {rv:.2f}, beta {rb:.2f}",
        )
    return Outcome(
        "undecided",
        nums,
        f"rank corr with 12-1 {rm:.2f}, inverse vol {rv:.2f}, beta {rb:.2f}",
    )


@eda_check(
    link="trace",
    implication="The rank is slow enough for a monthly rebalance and the 30-day hold",
    refuted_if="1-month autocorrelation below 0.4, or under half of the top third still in it a month later",
)
def rank_persists_past_the_hold(ctx):
    near = ctx.m.near
    rp = P.rank_persistence(near, lags=(1, 3, 6, 12))
    top = _top_third(near).where(near.notna())
    nxt = top.shift(-1)
    both = (top == 1) & (nxt == 1)
    base = (top == 1) & nxt.notna()
    retain = float(both.sum().sum() / base.sum().sum())
    ten = P.leader_tenure(near)
    nums = {f"ac_{k}m": float(rp.loc[k, "mean_rank_corr"]) for k in rp.index}
    nums.update(
        {
            "top_third_kept_1m": retain,
            "tenure_mean_months": ten["mean"],
            "tenure_median_months": ten["median"],
        }
    )
    a1 = nums["ac_1m"]
    if a1 < 0.4 or retain < 0.5:
        return Outcome(
            "refuted",
            nums,
            f"1-month rank autocorrelation {a1:.2f}, {retain:.0%} of the top third kept",
        )
    if a1 >= 0.7 and retain >= 0.7:
        return Outcome(
            "holds",
            nums,
            f"1-month rank autocorrelation {a1:.2f}, {retain:.0%} of the top third kept",
        )
    return Outcome(
        "undecided",
        nums,
        f"1-month rank autocorrelation {a1:.2f}, {retain:.0%} of the top third kept",
    )


@eda_check(
    link="trace",
    implication="Nearness separates the names most of the time",
    refuted_if="interquartile range below 3 percentage points on more than half of the month-ends",
)
def nearness_spreads_the_names(ctx):
    near = ctx.m.near
    iqr = _iqr(near).dropna()
    within2 = (near >= 0.98).sum(axis=1) / near.notna().sum(axis=1)
    nums = {
        "iqr_median": float(iqr.median()),
        "iqr_p10": float(iqr.quantile(0.10)),
        "share_months_iqr_below_3pp": float((iqr < 0.03).mean()),
        "share_within_2pct_median": float(within2.dropna().median()),
        "n_month_ends": int(len(iqr)),
    }
    if nums["share_months_iqr_below_3pp"] > 0.5:
        return Outcome(
            "refuted",
            nums,
            f"IQR under 3 pp on {nums['share_months_iqr_below_3pp']:.0%} of month-ends",
        )
    if nums["iqr_median"] >= 0.05:
        return Outcome("holds", nums, f"median IQR {nums['iqr_median'] * 100:.1f} pp")
    return Outcome("undecided", nums, f"median IQR {nums['iqr_median'] * 100:.1f} pp")


# ---------- returns: the two counted P7 looks ----------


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


@eda_check(
    link="returns",
    implication="Baskets nearer their high earn more over the next month (P7-1)",
    refuted_if="mean rank IC <= 0",
    tier="predictive",
)
def p7_rank_ic_next_month(ctx):
    rec = _run_once(_look("P7-1"), ctx.m.near, ctx.ret)
    ctx.p7_1 = rec
    ic = rec["ic_mean"]
    nums = _look_nums(rec)
    if ic <= 0:
        return Outcome(
            "refuted",
            nums,
            f"mean rank IC {ic:+.4f} (t {rec['t']:.2f}), train to {rec['research_clock']}",
        )
    if ic >= 0.015:
        return Outcome(
            "holds",
            nums,
            f"mean rank IC {ic:+.4f} (t {rec['t']:.2f}), train to {rec['research_clock']}",
        )
    return Outcome(
        "undecided", nums, f"positive but under the prior: {ic:+.4f} (t {rec['t']:.2f})"
    )


def _residual_on(y: pd.DataFrame, x: pd.DataFrame) -> pd.DataFrame:
    """Per date, the residual of a cross-sectional OLS of rank(y) on rank(x)."""
    ry, rx = _ranks(y), _ranks(x)
    out = pd.DataFrame(np.nan, index=y.index, columns=y.columns)
    for dte in y.index:
        a, b = ry.loc[dte], rx.loc[dte]
        ok = a.notna() & b.notna()
        if ok.sum() < 5:
            continue
        A = np.column_stack([np.ones(ok.sum()), b[ok].to_numpy()])
        coef, *_ = np.linalg.lstsq(A, a[ok].to_numpy(), rcond=None)
        out.loc[dte, ok[ok].index] = a[ok].to_numpy() - A @ coef
    return out


@eda_check(
    link="returns",
    implication="Part of it is not in the 12-1 past return (P7-2)",
    refuted_if="mean rank IC <= 0: nearness adds nothing to 12-1, so the screen's momentum baseline "
    "cannot be beaten",
    tier="predictive",
)
def p7_beyond_momentum(ctx):
    score = _residual_on(ctx.m.near, ctx.m.mom)
    rec = _run_once(_look("P7-2"), score, ctx.ret)
    ic = rec["ic_mean"]
    nums = _look_nums(rec)
    p1 = getattr(ctx, "p7_1", None)
    half = None if p1 is None else 0.5 * p1["ic_mean"]
    nums["half_of_p7_1"] = half
    if ic <= 0:
        return Outcome(
            "refuted",
            nums,
            f"mean rank IC {ic:+.4f} (t {rec['t']:.2f}): nothing beyond 12-1",
        )
    if half is not None and ic >= half:
        return Outcome(
            "holds",
            nums,
            f"mean rank IC {ic:+.4f} (t {rec['t']:.2f}), at least half of P7-1",
        )
    return Outcome(
        "undecided",
        nums,
        f"mean rank IC {ic:+.4f} (t {rec['t']:.2f}), under half of P7-1",
    )


# ---------- failure conditions ----------


def _gap(frame_beta: pd.DataFrame, near: pd.DataFrame) -> pd.Series:
    """Per month-end: mean beta of the top third minus the bottom third of the nearness rank."""
    rk = _ranks(near)
    top = frame_beta.where(rk >= 2 / 3).mean(axis=1)
    bot = frame_beta.where(rk <= 1 / 3).mean(axis=1)
    return (top - bot).where(near.notna().sum(axis=1) >= 6)


@eda_check(
    link="failure:bear_rebound",
    implication="After a fall the baskets near their high are the low-beta ones, so a rebound hurts the top third",
    refuted_if="the gap inside is within +-0.1 (the crash exposure is not there)",
)
def defensive_at_the_top_after_a_fall(ctx):
    m = ctx.m
    g = _gap(m.beta, m.near)
    bear, reb = m.regimes["equity_bear"] == 1, m.regimes["bear_rebound"] == 1
    inside = bear | reb
    outside = (m.regimes["equity_bear"] == 0) & (m.regimes["bear_rebound"] == 0)
    nums = {
        "gap_inside_either": float(g[inside].mean()),
        "gap_equity_bear": float(g[bear].mean()),
        "gap_bear_rebound": float(g[reb].mean()),
        "gap_outside": float(g[outside].mean()),
        "months_inside": int(g[inside].notna().sum()),
        "months_bear_rebound": int(g[reb].notna().sum()),
    }
    gi = nums["gap_inside_either"]
    if abs(gi) <= 0.1:
        return Outcome(
            "refuted",
            nums,
            f"top-minus-bottom beta {gi:+.2f} inside, {nums['gap_outside']:+.2f} outside",
        )
    if gi <= -0.2:
        return Outcome(
            "holds",
            nums,
            f"top-minus-bottom beta {gi:+.2f} inside, {nums['gap_outside']:+.2f} outside",
        )
    return Outcome(
        "undecided",
        nums,
        f"top-minus-bottom beta {gi:+.2f} inside, {nums['gap_outside']:+.2f} outside",
    )


@eda_check(
    link="failure:low_vol",
    implication="In calm bull markets most baskets sit near their highs and the rank says little",
    refuted_if="interquartile range not smaller inside low_vol",
)
def calm_markets_flatten_the_rank(ctx):
    m = ctx.m
    iqr = _iqr(m.near)
    within2 = (m.near >= 0.98).sum(axis=1) / m.near.notna().sum(axis=1)
    lv = m.regimes["low_vol"]
    nums = {
        "iqr_in": float(iqr[lv == 1].mean()),
        "iqr_out": float(iqr[lv == 0].mean()),
        "within2_in": float(within2[lv == 1].mean()),
        "within2_out": float(within2[lv == 0].mean()),
        "months_in": int(iqr[lv == 1].notna().sum()),
    }
    nums["iqr_ratio"] = nums["iqr_in"] / nums["iqr_out"]
    r = nums["iqr_ratio"]
    if r >= 1.0:
        return Outcome(
            "refuted", nums, f"IQR inside low_vol is {r:.2f} times the IQR outside"
        )
    if r <= 0.75:
        return Outcome(
            "holds", nums, f"IQR inside low_vol is {r:.2f} times the IQR outside"
        )
    return Outcome(
        "undecided", nums, f"IQR inside low_vol is {r:.2f} times the IQR outside"
    )


@eda_check(
    link="failure:high_vol",
    implication="In a volatility shock nearness becomes a beta read",
    refuted_if="not more negative inside (difference above -0.1)",
)
def shocks_turn_nearness_into_beta(ctx):
    m = ctx.m
    c = row_spearman(m.near, m.beta)
    hv = m.regimes["high_vol"]
    nums = {
        "rho_beta_in": float(c[hv == 1].mean()),
        "rho_beta_out": float(c[hv == 0].mean()),
        "months_in": int(c[hv == 1].notna().sum()),
    }
    nums["diff"] = nums["rho_beta_in"] - nums["rho_beta_out"]
    d = nums["diff"]
    if d > -0.1:
        return Outcome(
            "refuted", nums, f"rank corr with beta {d:+.2f} inside high_vol vs outside"
        )
    if d <= -0.2:
        return Outcome(
            "holds", nums, f"rank corr with beta {d:+.2f} inside high_vol vs outside"
        )
    return Outcome(
        "undecided", nums, f"rank corr with beta {d:+.2f} inside high_vol vs outside"
    )


@eda_check(
    link="failure:mania",
    implication="A theme lifted to its high by a speculative rush is at its peak",
    refuted_if="the ratio never exceeds 1.5 (no rush shows in the rank, the condition does not bite here)",
)
def themes_crowd_the_top_in_a_rush(ctx):
    near = ctx.m.near
    alive = near.notna()
    top = _top_third(near) & alive
    th = [t for t in THEMATIC if t in near.columns]
    share_top = top[th].sum(axis=1) / top.sum(axis=1)
    share_alive = alive[th].sum(axis=1) / alive.sum(axis=1)
    ratio = (share_top / share_alive).where(alive[th].sum(axis=1) >= 1).dropna()
    ctx.mania_ratio = ratio
    n_alive = alive[th].sum(axis=1).reindex(ratio.index)
    over2 = ratio[ratio > 2]
    over2_5 = ratio[(ratio > 2) & (n_alive >= 5)]
    nums = {
        "ratio_max": float(ratio.max()),
        "ratio_median": float(ratio.median()),
        "months_over_2": int(len(over2)),
        "months_over_2_with_5_alive": int(len(over2_5)),
        "years_over_2": sorted({int(d.year) for d in over2.index}),
        "years_over_2_with_5_alive": sorted({int(d.year) for d in over2_5.index}),
    }
    mx = nums["ratio_max"]
    if mx <= 1.5:
        return Outcome("refuted", nums, f"ratio peaks at {mx:.2f}")
    if mx > 2:
        return Outcome(
            "holds", nums, f"ratio above 2 in {len(over2)} month-ends (peak {mx:.2f})"
        )
    return Outcome("undecided", nums, f"ratio peaks at {mx:.2f}")
