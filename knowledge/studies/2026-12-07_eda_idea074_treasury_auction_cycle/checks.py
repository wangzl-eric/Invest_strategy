"""IDEA-074 EDA — the card's own analyses (design §3a). One @eda_check per row of eda_plan.md §2.

2026-12-07: written by Claude (researcher event-flows, plan G62) after the plan was committed
(9117306) and before any ETF return, yield or auction result was read.

The definitions (buckets, sessions, availability, cycle score, vol-scaled and level-neutral
returns) are fixed in eda_plan.md; this file only codes them. The P7 rows read the records that
``run_looks.py`` wrote through ``predictive.run_look``; no check here pairs the score with a
real forward return.
"""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd

from knowledge.shared.eda import panels as P
from knowledge.shared.eda.checks import Outcome, eda_check
from knowledge.shared.eda.data import (
    cut,
    cutoff,
    load_etf_panel,
    load_fred,
    load_regimes,
    train_end,
)
from knowledge.shared.eda.predictive import pooled_within
from knowledge.shared.eda.stats import mean_nw

HERE = Path(__file__).resolve().parent
UNIVERSE = ["SHY", "IEI", "IEF", "TLT", "TIP"]
NOMINAL = ["SHY", "IEI", "IEF", "TLT"]
BUCKET = {
    "2Y": "SHY",
    "3Y": "SHY",
    "5Y": "IEI",
    "7Y": "IEI",
    "10Y": "IEF",
    "20Y": "TLT",
    "30Y": "TLT",
}
CMT = {"SHY": "DGS2", "IEI": "DGS5", "IEF": "DGS10", "TLT": "DGS30", "TIP": "DGS10"}
TENOR_CMT = {"2Y": "DGS2", "5Y": "DGS5", "10Y": "DGS10", "30Y": "DGS30"}
WINDOW = 5
VOL_TARGET = 0.08 / np.sqrt(252)  # daily
VOL_LOOKBACK = 63
PRIOR_MU = 0.04  # in units of one daily sd, per session in each window (card prior)
COST_BP = 1.0  # a side
REGIMES = ["qe_expanding", "high_vol", "zero_rates", "rates_rising", "post_2021"]
N_DRAWS = 200
SEED = 20261207
LOOKS_FILE = HERE / "p7_looks.json"
START = pd.Timestamp("2002-07-01")  # the ETF era (SHY, IEF, TLT from 2002-07-30)


# ---------------------------------------------------------------- inputs


def load_auctions(clock=None) -> pd.DataFrame:
    """Coupon auctions of the lake (no bills, FRNs or CMBs; offering above $100mn), one row each,
    with the ETF bucket. Cut at the clock by auction date."""
    from alpha_research.quant_data.paths import DataLakeConfig, dataset_root
    from alpha_research.quant_data.pipelines.ingest_treasury_auctions import AUCTIONS_ID
    from alpha_research.quant_data.qconfig import QuantDataSettings
    from alpha_research.quant_data.spec import DatasetLayer

    settings = QuantDataSettings.from_env()
    root = dataset_root(
        DataLakeConfig(root=settings.data_lake_root),
        layer=DatasetLayer.CLEAN,
        dataset_id=AUCTIONS_ID,
    )
    df = pd.concat(
        [pd.read_parquet(f) for f in sorted(root.rglob("*.parquet"))], ignore_index=True
    )
    df = df[
        (~df["frn"])
        & (~df["cmb"])
        & (df["tenor_years"] >= 1.9)
        & (df["offering_amt"] > 1e8)
    ].copy()
    df["etf"] = np.where(df["tips"], "TIP", df["tenor"].map(BUCKET))
    df = df[df["etf"].notna()]
    for c in ("date", "announcement_date"):
        df[c] = pd.to_datetime(df[c]).dt.tz_localize(None).dt.normalize()
    when = pd.Timestamp(clock) if clock is not None else cutoff()
    df = df[(df["date"] >= START) & (df["date"] <= when)]
    return df.sort_values("date").reset_index(drop=True)


def load_macro_days(sessions: pd.DatetimeIndex) -> pd.DataFrame:
    """1/0 per session: FOMC, CPI, payrolls (lake macro calendar)."""
    from alpha_research.quant_data.paths import DataLakeConfig
    from alpha_research.quant_data.qconfig import QuantDataSettings

    settings = QuantDataSettings.from_env()
    root = (
        Path(DataLakeConfig(root=settings.data_lake_root).root)
        / "clean/official/events/us_macro/native"
    )
    out = pd.DataFrame(0.0, index=sessions, columns=["FOMC", "CPI", "NFP"])
    for k in out.columns:  # the event kind is the partition folder event=<kind>
        files = sorted((root / f"event={k}").rglob("*.parquet"))
        days = pd.concat([pd.read_parquet(f, columns=["date"]) for f in files])["date"]
        days = pd.to_datetime(days).dt.normalize()
        pos = sessions.searchsorted(days.to_numpy())
        pos = pos[(pos < len(sessions)) & (days.to_numpy() >= sessions[0])]
        out.iloc[np.unique(pos), out.columns.get_loc(k)] = 1.0
    return out


# ---------------------------------------------------------------- score and returns


def cycle_score(auctions: pd.DataFrame, ret: pd.DataFrame) -> pd.DataFrame:
    """The plan's cycle score s_{i,t} (−1 / 0 / +1), NaN where the ETF has no return yet."""
    sessions = ret.index
    s = pd.DataFrame(0.0, index=sessions, columns=UNIVERSE)
    for etf, grp in auctions.groupby("etf"):
        col = np.zeros(len(sessions))
        A = sessions.searchsorted(grp["date"].to_numpy())  # first session on or after
        ann = grp["announcement_date"].to_numpy()
        for a, an in zip(A, ann):
            if a >= len(sessions):
                continue
            for t in range(
                a - WINDOW, a
            ):  # next return is one of the last 5 up to the auction day
                if t >= 0 and sessions[t] >= an:
                    col[t] -= 1
            for t in range(
                a, min(a + WINDOW, len(sessions))
            ):  # next return is one of 5 after
                col[t] += 1
        s[etf] = np.clip(col, -1, 1)
    return s.where(ret.notna())


def vol_scaled(ret: pd.DataFrame) -> pd.DataFrame:
    """r_{i,t} × target / sd_{i,t-1}: the return of a position sized at t-1 to an 8% vol."""
    sd = ret.rolling(VOL_LOOKBACK, min_periods=VOL_LOOKBACK).std()
    return ret * (VOL_TARGET / sd.shift(1))


def level_neutral(r: pd.DataFrame) -> pd.DataFrame:
    """Each ETF minus the mean of the other Treasury ETFs live that day."""
    tot, n = r.sum(axis=1, min_count=1), r.notna().sum(axis=1)
    others = (tot.to_numpy()[:, None] - r.to_numpy()) / (n.to_numpy()[:, None] - 1)
    out = r - pd.DataFrame(others, index=r.index, columns=r.columns)
    keep = np.repeat((n > 1).to_numpy()[:, None], r.shape[1], axis=1)
    return out.where(keep & r.notna().to_numpy())


def cmt_on_sessions(fred: pd.DataFrame, sessions: pd.DatetimeIndex) -> pd.DataFrame:
    """PIT FRED yields (keyed by availability, lag 1 business day) moved back to the day observed."""
    y = fred.copy()
    y.index = y.index - pd.offsets.BDay(1)
    return y.reindex(sessions).ffill(limit=3)


def build_context(clock=None):
    """Everything the checks read, loaded once (lake only, cut at the cutoff)."""
    panel = load_etf_panel(UNIVERSE, start="2002-07-01", clock=clock)
    ret = panel["ret"][UNIVERSE].dropna(how="all")
    auctions = load_auctions(clock)
    score = cycle_score(auctions, ret)
    rv = vol_scaled(ret)
    rln = level_neutral(rv)
    fred_pit = load_fred(sorted(set(CMT.values())), start="2002-01-01", clock=clock)
    regimes = load_regimes(REGIMES, start="2002-01-01", clock=clock).reindex(ret.index)
    return SimpleNamespace(
        panel=panel,
        ret=ret,
        auctions=auctions,
        score=score,
        rv=rv,
        rln=rln,
        fred_pit=fred_pit,
        cmt=cmt_on_sessions(fred_pit, ret.index),
        regimes=regimes,
    )


# ---------------------------------------------------------------- helpers


def _dealer_share(ctx) -> pd.DataFrame:
    a = ctx.auctions.dropna(subset=["primary_dealer_accepted", "comp_accepted"])
    a = a[a["comp_accepted"] > 0]
    return a.assign(
        share=a["primary_dealer_accepted"] / a["comp_accepted"], year=a["date"].dt.year
    )


def _r2_by_etf(ctx) -> dict:
    out = {}
    dy = ctx.cmt.diff() * 100.0  # percentage points → bp
    for etf in UNIVERSE:
        y = ctx.ret[etf]
        x = dy[CMT[etf]]
        d = pd.concat([y, x], axis=1).dropna()
        d = d[d.index >= "2003-01-01"]
        fit = P.beta_hac(d.iloc[:, 0], d.iloc[:, 1], lags=5)
        r2 = float(d.iloc[:, 0].corr(d.iloc[:, 1]) ** 2)
        out[etf] = {
            "beta_per_bp": fit.get("beta"),
            "t": fit.get("t"),
            "r2": r2,
            "n": len(d),
        }
    return out


def _look(look_id: str):
    if not LOOKS_FILE.exists():
        return None
    rows = [
        r for r in json.loads(LOOKS_FILE.read_text()) if r.get("look_id") == look_id
    ]
    return rows[-1] if rows else None


def _look_outcome(look_id: str, can_refute: bool = True) -> Outcome:
    r = _look(look_id)
    if r is None:
        return Outcome("undecided", {}, f"{look_id} not run yet (run_looks.py)")
    nums = {
        k: r.get(k)
        for k in (
            "slope",
            "t",
            "p_value",
            "ic_mean",
            "n",
            "n_dates",
            "bh_adjusted_p",
            "ledger_id",
        )
    }
    slope, p = r.get("slope"), r.get("p_value")
    if slope is not None and p is not None and slope > 0 and p <= 0.05:
        return Outcome("holds", nums, "slope > 0 with one-sided p ≤ 0.05")
    if can_refute and slope is not None and slope <= 0:
        return Outcome("refuted", nums, "slope ≤ 0")
    return Outcome(
        "undecided",
        nums,
        "slope > 0 but p > 0.05"
        if (slope or 0) > 0
        else "slope ≤ 0 (failure-condition read)",
    )


def _train(x):
    return cut(x, train_end())


# ---------------------------------------------------------------- checks (plan §2, in order)


@eda_check(
    link="who",
    implication="Primary dealers take a material share of each auction, so they carry inventory",
    refuted_if="median share below 10% in every bucket",
)
def dealers_carry_the_supply(ctx):
    d = _dealer_share(ctx)
    by_bucket = d.groupby("etf")["share"].median().round(3).to_dict()
    by_year = d.groupby("year")["share"].median().round(3).to_dict()
    nums = {
        "median_by_bucket": by_bucket,
        "median_by_year": by_year,
        "n_auctions": len(d),
        "first": str(d["date"].min().date()),
    }
    if all(v < 0.10 for v in by_bucket.values()):
        return Outcome("refuted", nums, "dealers take under 10% in every bucket")
    ok = all(0.20 <= v <= 0.60 for v in by_bucket.values())
    return Outcome(
        "holds" if ok else "undecided",
        nums,
        "every bucket's median dealer share in 20%-60%"
        if ok
        else "some bucket outside 20%-60%, none under 10% everywhere",
    )


@eda_check(
    link="pressure",
    implication="Each bucket faces a steady cycle of large auctions",
    refuted_if="a bucket with fewer than 4 auctions a year in most training years",
)
def supply_is_large_and_regular(ctx):
    a = ctx.auctions.assign(year=ctx.auctions["date"].dt.year)
    tr = a[(a["year"] >= 2009) & (a["year"] <= 2021)]
    per_year = tr.groupby(["etf", "year"]).size().unstack(0).fillna(0)
    sessions = ctx.ret.index
    gaps = {}
    for etf, g in a.groupby("etf"):
        pos = np.unique(sessions.searchsorted(g["date"].to_numpy()))
        gaps[etf] = float(np.median(np.diff(pos))) if len(pos) > 1 else float("nan")
    offer = a.assign(eq10=a["offering_amt"] * a["tenor_years"] / 10.0 / 1e9)
    eq10_year = (
        offer[offer["year"].between(2009, 2025)]
        .groupby(["etf", "year"])["eq10"]
        .sum()
        .unstack(0)
        .round(1)
    )
    nums = {
        "auctions_per_year_min_2009_2021": per_year.min().to_dict(),
        "auctions_per_year_median_2009_2021": per_year.median().to_dict(),
        "median_gap_sessions": gaps,
        "offering_10y_equiv_bn_by_year": {
            str(k): v for k, v in eq10_year.to_dict(orient="index").items()
        },
        "median_offering_bn": (a.groupby("etf")["offering_amt"].median() / 1e9)
        .round(1)
        .to_dict(),
    }
    all_years = (
        a[(a["year"] >= 2003) & (a["year"] <= 2021)]
        .groupby(["etf", "year"])
        .size()
        .unstack(0)
        .fillna(0)
    )
    if ((all_years < 4).mean() > 0.5).any():
        return Outcome(
            "refuted",
            nums,
            "a bucket has under 4 auctions a year in most training years",
        )
    need = {e: (5 if e == "TIP" else 8) for e in UNIVERSE}
    gap_cap = {e: (60 if e == "TIP" else 25) for e in UNIVERSE}
    ok = all(per_year[e].min() >= need[e] for e in UNIVERSE) and all(
        gaps[e] <= gap_cap[e] for e in UNIVERSE
    )
    return Outcome(
        "holds" if ok else "undecided", nums, "counts and gaps against the plan's lines"
    )


@eda_check(
    link="trace",
    implication="The auction clears at a yield above the market's the day before",
    refuted_if="mean below 0 in every tenor, or |t| < 1 in all four",
)
def auction_clears_cheap(ctx):
    pit = ctx.fred_pit
    rows, nums = [], {}
    a = ctx.auctions[(~ctx.auctions["tips"]) & ctx.auctions["tenor"].isin(TENOR_CMT)]
    a = a[a["date"] >= "2002-07-01"].dropna(subset=["high_yield"])
    for tenor, g in a.groupby("tenor"):
        s = pit[TENOR_CMT[tenor]].dropna()
        # PIT value on the auction date = the previous business day's close (lag 1)
        prev = s.reindex(g["date"], method="ffill").to_numpy()
        diff = pd.Series(
            (g["high_yield"].to_numpy() - prev) * 100.0, index=g["date"].to_numpy()
        ).dropna()
        out = {}
        for lab, part in (
            ("all", diff),
            ("to_2014", diff[diff.index <= "2014-12-31"]),
            ("2015_on", diff[diff.index >= "2015-01-01"]),
        ):
            r = mean_nw(part, lags=5)
            out[lab] = {
                "mean_bp": round(float(r["mean"]), 3),
                "t": round(float(r["t"]), 2),
                "n": int(r["n"]),
            }
        nums[tenor] = out
        rows.append(out["all"])
    means = [r["mean_bp"] for r in rows]
    ts = [r["t"] for r in rows]
    if all(m < 0 for m in means) or all(abs(t) < 1 for t in ts):
        return Outcome(
            "refuted", nums, "no tenor clears above yesterday's market yield"
        )
    ok = sum(1 for m, t in zip(means, ts) if m > 0 and t >= 2) >= 2
    return Outcome(
        "holds" if ok else "undecided", nums, "high yield minus previous-day CMT, bp"
    )


@eda_check(
    link="trace",
    implication="Each ETF moves with the yield of the maturity auctioned into it",
    refuted_if="R² below 0.3 for any of SHY, IEI, IEF, TLT",
)
def etf_carries_the_auctioned_yield(ctx):
    nums = _r2_by_etf(ctx)
    r2 = [nums[e]["r2"] for e in NOMINAL]
    if min(r2) < 0.3:
        return Outcome("refuted", nums, "a nominal ETF barely moves with its CMT yield")
    return Outcome(
        "holds" if min(r2) > 0.6 else "undecided",
        nums,
        "daily return on daily CMT change (bp), HAC lag 5",
    )


@eda_check(
    link="returns",
    implication="P7-1: within-ETF timing",
    refuted_if="slope ≤ 0",
    tier="predictive",
)
def p7_1_within_etf_timing(ctx):
    return _look_outcome("P7-1")


@eda_check(
    link="returns",
    implication="P7-2: level-neutral timing",
    refuted_if="slope ≤ 0",
    tier="predictive",
)
def p7_2_level_neutral_timing(ctx):
    return _look_outcome("P7-2")


@eda_check(
    link="failure:dealer_share",
    implication="P7-3: the level-neutral read in 2015-2021",
    refuted_if="— (failure-condition read)",
    tier="predictive",
)
def p7_3_non_dealer_era(ctx):
    return _look_outcome("P7-3", can_refute=False)


@eda_check(
    link="returns",
    implication="The score is tradable: both states common, costs well under the prior effect",
    refuted_if="cost per year above the prior gain in every ETF",
)
def score_shape_and_costs(ctx):
    s = cut(ctx.score, cutoff())
    sd_bp = ctx.ret.std() * 1e4
    nums, worse, ok = {}, 0, True
    for e in UNIVERSE:
        x = s[e].dropna()
        years = len(x) / 252.0
        pos = (x + 1.0) / 2.0  # long-flat: 1 in +1, 0.5 in 0, 0 in −1
        turnover = float(pos.diff().abs().sum()) / years
        cost = turnover * COST_BP
        gain = 0.5 * PRIOR_MU * float(sd_bp[e]) * float((x != 0).sum()) / years
        share = (
            x.value_counts(normalize=True).reindex([-1.0, 0.0, 1.0]).fillna(0).round(3)
        )
        nums[e] = {
            "share_-1": share[-1.0],
            "share_0": share[0.0],
            "share_+1": share[1.0],
            "switches_per_year": round(float((x.diff() != 0).sum()) / years, 1),
            "cost_bp_per_year": round(cost, 1),
            "prior_gain_bp_per_year": round(gain, 1),
            "daily_sd_bp": round(float(sd_bp[e]), 1),
        }
        worse += cost > gain
        ok &= (
            (0.10 <= share[-1.0] <= 0.45)
            and (0.10 <= share[1.0] <= 0.45)
            and cost < gain / 3
        )
    if worse == len(UNIVERSE):
        return Outcome("refuted", nums, "costs above the prior gain in every ETF")
    return Outcome(
        "holds" if ok else "undecided", nums, "long-flat (s+1)/2, 1 bp a side"
    )


def _power_stats(
    score: pd.DataFrame, rv: pd.DataFrame, rng: np.random.Generator, plant: bool
) -> tuple:
    idx = rv.index
    perm = rv.to_numpy()[rng.permutation(len(idx))]
    r = pd.DataFrame(perm, index=idx, columns=rv.columns)
    if plant:
        # the score at t-1 sets the next return's mean: plant μ on r_t where s_{t-1} = ±1
        r = r + score.shift(1).fillna(0.0) * PRIOR_MU * VOL_TARGET
    fwd = r.shift(-1)
    t1 = pooled_within(score, fwd, 1)["t"]
    t2 = pooled_within(score, level_neutral(r).shift(-1), 1)["t"]
    return t1, t2


@eda_check(
    link="returns",
    implication="The P7 reads can detect the prior effect (0.04 sd a session)",
    refuted_if="detection below 0.2 for both P7-1 and P7-2",
)
def power_at_prior(ctx):
    # sample where all five ETFs are live, training period only
    rv = _train(ctx.rv).dropna()
    score = ctx.score.reindex(rv.index)
    rng = np.random.default_rng(SEED)
    null = np.array([_power_stats(score, rv, rng, False) for _ in range(N_DRAWS)])
    planted = np.array([_power_stats(score, rv, rng, True) for _ in range(N_DRAWS)])
    z = 1.6449
    det = (planted > z).mean(axis=0)
    nums = {
        "sample": f"{rv.index[0].date()} to {rv.index[-1].date()}",
        "n_dates": len(rv),
        "draws": N_DRAWS,
        "null_t_p5_p50_p95_P7_1": np.round(
            np.percentile(null[:, 0], [5, 50, 95]), 2
        ).tolist(),
        "null_t_p5_p50_p95_P7_2": np.round(
            np.percentile(null[:, 1], [5, 50, 95]), 2
        ).tolist(),
        "null_reject_rate": np.round((null > z).mean(axis=0), 3).tolist(),
        "planted_median_t": np.round(np.median(planted, axis=0), 2).tolist(),
        "detection_P7_1": round(float(det[0]), 3),
        "detection_P7_2": round(float(det[1]), 3),
    }
    np.save(HERE / "data" / "power_draws.npy", np.stack([null, planted]))
    if det.max() < 0.2:
        return Outcome("refuted", nums, "the looks cannot see the prior effect")
    return Outcome(
        "holds" if det[1] >= 0.5 else "undecided", nums, "detection at one-sided 5%"
    )


@eda_check(
    link="failure:dealer_share",
    implication="Funds buy more at auction over time, so the dealer share falls",
    refuted_if="— (descriptive)",
)
def dealer_share_falls(ctx):
    d = _dealer_share(ctx)
    yearly = d.groupby("year")["share"].median()
    early = float(d.loc[d["year"].between(2008, 2014), "share"].median())
    late = float(d.loc[d["year"] >= 2015, "share"].median())
    x = pd.Series(yearly.index.astype(float), index=yearly.index)
    fit = P.beta_hac(yearly, x, lags=2)
    nums = {
        "median_2008_2014": round(early, 3),
        "median_2015_on": round(late, 3),
        "slope_per_year": fit.get("beta"),
        "t": fit.get("t"),
        "yearly": yearly.round(3).to_dict(),
    }
    return Outcome(
        "holds" if early - late >= 0.10 else "undecided",
        nums,
        "falls by 10 points or more?",
    )


@eda_check(
    link="failure:qe_expanding",
    implication="Fed purchases absorb supply in part of the sample",
    refuted_if="— (descriptive)",
)
def qe_share_of_windows(ctx):
    s = _train(ctx.score)
    q = ctx.regimes["qe_expanding"].reindex(s.index)
    nums = {e: round(float(q[s[e].fillna(0) != 0].mean()), 3) for e in UNIVERSE}
    ok = all(0.2 <= v <= 0.5 for v in nums.values())
    return Outcome(
        "holds" if ok else "undecided",
        nums,
        "share of score-nonzero sessions inside qe_expanding",
    )


@eda_check(
    link="failure:high_vol",
    implication="Rate news swamps the concession when vol is high",
    refuted_if="— (descriptive)",
)
def noise_to_concession(ctx):
    r = cut(ctx.ret, cutoff())
    h = ctx.regimes["high_vol"].reindex(r.index)
    nums = {}
    for e in UNIVERSE:
        inside, outside = r.loc[h == 1, e].std() * 1e4, r.loc[h == 0, e].std() * 1e4
        nums[e] = {
            "sd_in_bp": round(float(inside), 1),
            "sd_out_bp": round(float(outside), 1),
            "ratio": round(float(inside / outside), 2),
            "prior_bp_per_session_out": round(PRIOR_MU * float(outside), 2),
        }
    ok = all(1.5 <= v["ratio"] <= 2.5 for v in nums.values())
    return Outcome(
        "holds" if ok else "undecided", nums, "daily sd inside / outside high_vol"
    )


@eda_check(
    link="failure:zero_rates",
    implication="At the zero lower bound the short buckets barely move",
    refuted_if="— (descriptive)",
)
def front_end_pinned(ctx):
    r = cut(ctx.ret, cutoff())
    z = ctx.regimes["zero_rates"].reindex(r.index)
    nums = {}
    for e in ("SHY", "IEI"):
        nums[e] = {
            "sd_in_bp": round(float(r.loc[z == 1, e].std() * 1e4), 1),
            "sd_out_bp": round(float(r.loc[z == 0, e].std() * 1e4), 1),
        }
    shy = ctx.auctions[ctx.auctions["etf"] == "SHY"]
    zz = z.reindex(shy["date"].to_numpy(), method="ffill")
    nums["share_SHY_auctions_in_zero_rates"] = round(
        float(np.nanmean(zz.to_numpy())), 3
    )
    ok = nums["SHY"]["sd_in_bp"] < 0.5 * nums["SHY"]["sd_out_bp"]
    return Outcome(
        "holds" if ok else "undecided", nums, "SHY sd inside under half outside?"
    )


@eda_check(
    link="failure:dilution",
    implication="The ETF holds the whole bucket; the concession sits in the on-the-run issue",
    refuted_if="— (not measurable; R² is the upper bound)",
)
def dilution_bound(ctx):
    nums = {e: round(v["r2"], 3) for e, v in _r2_by_etf(ctx).items()}
    return Outcome(
        "undecided",
        nums,
        "not measurable from daily closes; R² of each ETF on its CMT change",
    )


# ---------------------------------------------------------------- standard panels (P1, P4, P8)


def panel_p1(ctx) -> dict:
    a = ctx.auctions
    cal = {
        "n_auctions": len(a),
        "duplicates_date_cusip": int(a.duplicated(["date", "cusip"]).sum()),
        "announce_after_auction": int((a["announcement_date"] > a["date"]).sum()),
        "offering_nonpositive": int((a["offering_amt"] <= 0).sum()),
        "per_bucket_year": a.groupby([a["date"].dt.year, "etf"])
        .size()
        .unstack(1)
        .fillna(0)
        .astype(int)
        .to_dict(orient="index"),
        "lead_bdays_quantiles": np.percentile(
            np.busday_count(
                a["announcement_date"].to_numpy().astype("datetime64[D]"),
                a["date"].to_numpy().astype("datetime64[D]"),
            ),
            [0, 5, 50, 95, 100],
        ).tolist(),
    }
    s = cut(ctx.score, cutoff())
    aud = P.audit(
        {"ret": cut(ctx.ret, cutoff()), "cmt": cut(ctx.cmt, cutoff())}, score=s
    )
    wd = {
        e: s[e].groupby(s.index.dayofweek).mean().round(3).to_dict() for e in UNIVERSE
    }
    dom = {
        e: s[e]
        .groupby(pd.cut(s.index.day, [0, 7, 14, 21, 31]))
        .mean()
        .round(3)
        .to_dict()
        for e in UNIVERSE
    }
    return {
        "calendar": cal,
        "audit": aud,
        "score_by_weekday": wd,
        "score_by_day_of_month": {
            e: {str(k): v for k, v in d.items()} for e, d in dom.items()
        },
    }


def panel_p4(ctx) -> dict:
    from knowledge.shared.eda import events as E

    s = cut(ctx.score, cutoff())
    reg = ctx.regimes.reindex(s.index)
    by_regime = {
        r: {
            e: round(float(reg.loc[s[e].fillna(0) != 0, r].mean()), 3) for e in UNIVERSE
        }
        for r in REGIMES
    }
    base = {r: round(float(reg[r].mean()), 3) for r in REGIMES}
    ev = E.load_events()
    ev = ev[pd.to_datetime(ev["date"]) >= "2002-07-01"]
    in_event = {}
    for _, row in ev.iterrows():
        d0 = pd.Timestamp(row["date"])
        w = ctx.auctions[
            (ctx.auctions["date"] >= d0 - pd.Timedelta(days=7))
            & (ctx.auctions["date"] <= d0 + pd.Timedelta(days=7))
        ]
        in_event[row["name"]] = len(w)
    a = ctx.auctions
    yearly = a.groupby(a["date"].dt.year).agg(
        n=("date", "size"),
        offering_bn=("offering_amt", lambda x: round(float(x.sum()) / 1e9, 0)),
    )
    return {
        "nonzero_share_by_regime": by_regime,
        "regime_base_rate": base,
        "auctions_within_7d_of_event": in_event,
        "yearly_supply": yearly.to_dict(orient="index"),
    }


def panel_p8(ctx) -> dict:
    s = cut(ctx.score, cutoff())
    sessions = s.index
    month = sessions.to_period("M")
    pos_in_month = pd.Series(1, index=sessions).groupby(month).cumcount()
    n_in_month = pd.Series(1, index=sessions).groupby(month).transform("size")
    # the next session is one of the last 3 or first 2 of a month (score at t is about r_{t+1})
    month_end_next = ((pos_in_month >= n_in_month - 4) | (pos_in_month <= 0)).astype(
        float
    )
    macro = load_macro_days(sessions).shift(-1)  # the next session is a release day
    monday_next = pd.Series((sessions.dayofweek == 4).astype(float), index=sessions)
    others = {
        "month_end_next": month_end_next,
        "FOMC_next": macro["FOMC"],
        "CPI_next": macro["CPI"],
        "NFP_next": macro["NFP"],
        "monday_next": monday_next,
    }
    out = {}
    for e in UNIVERSE:
        red = P.redundancy_ts(s[e], others)
        out[e] = {
            "corr_level": red["corr_level"].round(3).to_dict(),
            "r2_all": round(float(red.attrs.get("r2_all", float("nan"))), 3),
        }
        nz = s[e].fillna(0) != 0
        out[e]["share_nonzero_on_macro_next"] = round(
            float((macro[["FOMC", "CPI", "NFP"]].max(axis=1)[nz] > 0).mean()), 3
        )
        out[e]["share_zero_on_macro_next"] = round(
            float((macro[["FOMC", "CPI", "NFP"]].max(axis=1)[~nz] > 0).mean()), 3
        )
    return out


def hold_counts() -> dict:
    """DX38: how many of the five carry the 30-day hold, counts only (never names)."""
    try:
        from core.universe import TradableRegistry

        reg = TradableRegistry.load()
        if not reg.available:
            return {"available": False}
        holds = reg.hold_map(UNIVERSE)
        return {
            "available": True,
            "free": len(UNIVERSE) - len(holds),
            "with_hold": len(holds),
        }
    except Exception as exc:  # noqa: BLE001 — reported, not raised
        return {"available": False, "error": type(exc).__name__}
