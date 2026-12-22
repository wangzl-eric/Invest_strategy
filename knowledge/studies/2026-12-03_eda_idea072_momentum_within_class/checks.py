"""IDEA-072 EDA: the nine rows of eda_plan.md §2.

2026-12-22: researcher session rf-team-g160-bond-state (G267). Lake only, cut at 2025-09-30; the two looks are
read from p7_looks.json once run_looks.py has recorded them (a look is never repeated, training data only).
Where the plan gives no number for a failure row ("no difference"), the reading fixed here before any run is:
holds = the expected direction with a Newey-West t of 2 or more, refuted = the wrong direction or t under 1,
undecided in between.
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd

from knowledge.shared.eda.checks import Outcome, eda_check
from knowledge.shared.eda.data import load_regimes
from knowledge.shared.eda.predictive import LOOKS_FILE, Look, declared_looks, run_look
from knowledge.shared.eda.stats import mean_nw, ols_hac, row_spearman

HERE = Path(__file__).resolve().parent
PLAN = HERE / "eda_plan.md"
CARD, FAMILY, TIER, HORIZON = "IDEA-072", "xs_momentum", "novel", 21
PROXIES = ["bear_rebound", "high_vol", "low_vol", "vol_spike", "post_2021"]

_spec = importlib.util.spec_from_file_location("idea072_within", HERE / "within.py")
within = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(within)


def build_context(clock=None):
    """Everything the checks read, loaded once (lake only, cut at the cutoff)."""
    m = within.load(clock=clock)
    reg = load_regimes(PROXIES, clock=clock)
    reg = reg.reindex(m.ret.index, method="ffill").loc[m.ends]
    top, bottom = within.thirds(m.z, m.cls)
    return SimpleNamespace(m=m, ends=m.ends, reg=reg, top=top, bottom=bottom)


def class_mean(x: pd.DataFrame, mask: pd.DataFrame, cls: pd.Series) -> pd.DataFrame:
    """Per month-end and class, the mean of x over the funds the mask picks."""
    picked = x.where(mask)
    return pd.DataFrame(
        {c: picked[names].mean(axis=1) for c, names in within.members(cls).items()}
    )


def difference(x: pd.Series, state: pd.Series, lags: int = 12) -> dict:
    """Mean of x inside a state less outside it, with a Newey-West t."""
    d = pd.concat([x.rename("x"), state.rename("s")], axis=1).dropna()
    on = (d.s > 0.5).to_numpy(float)
    fit = ols_hac(d.x.to_numpy(), np.column_stack([np.ones(len(d)), on]), lags)
    se = float(fit["se"][1])
    return {
        "inside": float(d.x[on > 0].mean()),
        "outside": float(d.x[on == 0].mean()),
        "diff": float(fit["beta"][1]),
        "t": float(fit["beta"][1]) / se if se > 0 else float("nan"),
        "n_inside": int(on.sum()),
        "n_outside": int(len(d) - on.sum()),
    }


def reading(d: dict, sign: int) -> str:
    t = d["t"] * sign
    return "holds" if t >= 2 else ("refuted" if not t >= 1 else "undecided")


@eda_check(
    link="who",
    implication="Investors keep buying a class's past winners after the rank is set: the change in log dollar "
    "volume (63 sessions after against 63 before) is higher for the top third than the bottom third of each class",
    refuted_if="difference <= 0, or t < 1",
)
def who_flow_after_rank(ctx):
    before = ctx.m.dollars.rolling(63, min_periods=42).mean()
    after = before.shift(-63)
    change = np.log(after.where(after > 0)) - np.log(before.where(before > 0))
    change = within.demean_within(
        change.loc[ctx.ends].where(ctx.m.z.notna()), ctx.m.cls
    )
    gap = class_mean(change, ctx.top, ctx.m.cls) - class_mean(
        change, ctx.bottom, ctx.m.cls
    )
    r = mean_nw(gap.mean(axis=1), lags=12)
    nums = {"diff": r["mean"], "t": r["t"], "month_ends": r["n"]}
    nums.update({f"diff_{c}": v for c, v in gap.mean().items()})
    status = "holds" if r["mean"] > 0 and r["t"] >= 1 else "refuted"
    return Outcome(
        status,
        nums,
        f"top less bottom {r['mean']:+.3f} in log dollar volume (t {r['t']:.1f}, {r['n']} month-ends)",
    )


@eda_check(
    link="pressure",
    implication="The pressure is slow, so the within-class rank at one month-end correlates 0.8 or more with the "
    "rank at the next",
    refuted_if="correlation < 0.6",
)
def pressure_rank_persistence(ctx):
    z = ctx.m.z
    nxt = z.shift(-1)
    pooled = row_spearman(z, nxt).dropna()
    nums = {"pooled": float(pooled.mean()), "month_ends": int(len(pooled))}
    for c, names in within.members(ctx.m.cls).items():
        nums[f"corr_{c}"] = float(
            row_spearman(z[names], nxt[names], min_names=3).mean()
        )
    v = nums["pooled"]
    status = "holds" if v >= 0.8 else ("refuted" if v < 0.6 else "undecided")
    return Outcome(status, nums, f"month-to-month rank correlation {v:.2f}")


def turnover_log_ratio(m, top: pd.DataFrame, bottom: pd.DataFrame) -> pd.DataFrame:
    """Per month-end and class: log of winners' share turnover over losers', turnover over the last 21 sessions."""
    turn = m.shares / m.shares.rolling(252, min_periods=200).mean()
    turn = turn.rolling(21, min_periods=15).mean().loc[m.ends]
    a = class_mean(turn, top, m.cls)
    b = class_mean(turn, bottom, m.cls)
    return np.log(a.where(a > 0) / b.where(b > 0))


@eda_check(
    link="trace",
    implication="Winners draw more trading than losers inside the class: the share-turnover ratio of the top third "
    "over the bottom third is above 1 in most years",
    refuted_if="ratio <= 1 in more than half the years",
)
def trace_turnover_skew(ctx):
    x = turnover_log_ratio(ctx.m, ctx.top, ctx.bottom)
    yearly = x.mean(axis=1).dropna()
    yearly = yearly.groupby(yearly.index.year).mean()
    share = float((yearly > 0).mean())
    nums = {
        "median_year_ratio": float(np.exp(yearly.median())),
        "share_of_years_above_1": share,
        "years": int(len(yearly)),
    }
    for c in x.columns:
        v = x[c].dropna()
        nums[f"share_years_above_1_{c}"] = float(
            (v.groupby(v.index.year).mean() > 0).mean()
        )
    status = "holds" if share > 0.5 else ("refuted" if share < 0.5 else "undecided")
    return Outcome(
        status,
        nums,
        f"above 1 in {share:.0%} of {len(yearly)} years, median year {np.exp(yearly.median()):.3f}",
    )


def _look(look_id: str) -> Look:
    question = declared_looks(PLAN)[look_id]
    return Look(CARD, look_id, FAMILY, TIER, HORIZON, question, "cross_sectional")


def run_once(look: Look, score: pd.DataFrame, returns: pd.DataFrame) -> dict:
    """The recorded result of a look, running it once if it has none."""
    f = HERE / LOOKS_FILE
    if f.exists():
        for rec in json.loads(f.read_text()):
            if rec.get("spec_hash") == look.spec_hash() and rec.get("recorded"):
                return rec
    return run_look(look, score, returns, plan_path=PLAN)


def _outcome(rec: dict) -> Outcome:
    keys = (
        "ic_mean",
        "t",
        "n",
        "nw_lag",
        "p_value",
        "bh_adjusted_p",
        "n_family_specs",
        "research_clock",
        "ledger_id",
    )
    n = {k: rec.get(k) for k in keys}
    ic = n["ic_mean"]
    status = "refuted" if ic <= 0 else ("holds" if n["p_value"] < 0.05 else "undecided")
    return Outcome(status, n, f"rank IC {ic:+.4f} (t {n['t']:.2f}, n {n['n']})")


@eda_check(
    link="returns",
    implication="Within-class 12-1 ranks the next 21 sessions against class-relative returns, mean rank IC "
    "positive, near 0.0185",
    refuted_if="mean rank IC <= 0",
    tier="predictive",
)
def p7_within_class_rank_ic(ctx):
    return _outcome(run_once(_look("P7-1"), ctx.m.z, ctx.m.rel))


@eda_check(
    link="returns",
    implication="The within-class rank adds to the one-list rank: rank IC of what is left of it, against raw "
    "returns, positive",
    refuted_if="mean rank IC <= 0",
    tier="predictive",
)
def p7_beyond_one_list(ctx):
    first = run_once(_look("P7-1"), ctx.m.z, ctx.m.rel)
    if not first["ic_mean"] > 0:
        return Outcome(
            "undecided", {}, "not read: the plan reads it only if P7-1 is positive"
        )
    return _outcome(run_once(_look("P7-2"), ctx.m.resid, ctx.m.ret))


@eda_check(
    link="failure:bear_rebound",
    implication="After a bear market a class's winners are its low-beta funds: the rank correlation of the "
    "within-class rank with beta to SPY is more negative in bear_rebound month-ends",
    refuted_if="no difference",
)
def fail_bear_rebound_beta(ctx):
    beta = within.beta_to(ctx.m.ret, ctx.m.ret["SPY"]).loc[ctx.ends]
    beta = within.demean_within(beta.where(ctx.m.z.notna()), ctx.m.cls)
    d = difference(row_spearman(ctx.m.z, beta), ctx.reg["bear_rebound"])
    return Outcome(
        reading(d, -1),
        d,
        f"correlation {d['inside']:+.2f} in bear_rebound against {d['outside']:+.2f} outside (t {d['t']:.1f})",
    )


def dispersion(m) -> pd.Series:
    """Median over classes of the cross-sectional standard deviation of the 12-1 score."""
    x = m.mom.where(m.z.notna())
    per = pd.DataFrame(
        {c: x[names].std(axis=1) for c, names in within.members(m.cls).items()}
    )
    return per.median(axis=1)


def pair_corr(m) -> pd.Series:
    """Mean over classes of the average pairwise correlation of daily returns, 63 sessions to the month-end."""
    out = {}
    for t in m.ends:
        w = m.ret.loc[:t].tail(63)
        vals = []
        for names in within.members(m.cls).values():
            sub = w[names].loc[:, w[names].notna().sum() >= 50]
            if sub.shape[1] >= within.MIN_NAMES:
                c = sub.corr().to_numpy()
                vals.append(np.nanmean(c[~np.eye(len(c), dtype=bool)]))
        out[t] = np.mean(vals) if vals else np.nan
    return pd.Series(out)


@eda_check(
    link="failure:high_vol",
    implication="In a volatility shock the names inside a class move together: the 12-1 scores spread out less and "
    "pairwise correlation is higher in high_vol than in low_vol month-ends",
    refuted_if="no difference",
)
def fail_high_vol_dispersion(ctx):
    high, low = ctx.reg["high_vol"], ctx.reg["low_vol"]
    state = high.where((high > 0.5) | (low > 0.5))
    spread = difference(dispersion(ctx.m), state)
    corr = difference(pair_corr(ctx.m), state)
    both = [reading(spread, -1), reading(corr, +1)]
    status = both[0] if both[0] == both[1] else "undecided"
    nums = {f"spread_{k}": v for k, v in spread.items()}
    nums.update({f"corr_{k}": v for k, v in corr.items()})
    return Outcome(
        status,
        nums,
        f"spread {spread['inside']:.3f} against {spread['outside']:.3f} (t {spread['t']:.1f}), "
        f"correlation {corr['inside']:.2f} against {corr['outside']:.2f} (t {corr['t']:.1f})",
    )


@eda_check(
    link="failure:post_2021",
    implication="Crowding after publication: only the count of month-ends and names is read here",
    refuted_if="not applicable (count only)",
)
def fail_post_2021_count(ctx):
    late = ctx.reg["post_2021"] > 0.5
    names = ctx.m.z.notna().sum(axis=1)
    nums = {
        "month_ends": int(late.sum()),
        "all_month_ends": int(len(late)),
        "names_min": int(names[late].min()),
        "names_max": int(names[late].max()),
    }
    return Outcome(
        "undecided",
        nums,
        f"{nums['month_ends']} month-ends after 2021, {nums['names_min']} to {nums['names_max']} funds ranked",
    )


@eda_check(
    link="failure:vol_spike",
    implication="A funding shock unwinds momentum: the trailing volatility of the within-class winners-less-losers "
    "spread (past returns) is higher in vol_spike month-ends",
    refuted_if="no difference",
)
def fail_funding(ctx):
    vol = {}
    for t in ctx.ends:
        w = ctx.m.ret.loc[:t].tail(63)
        per = []
        for names in within.members(ctx.m.cls).values():
            up = [n for n in names if ctx.top.at[t, n]]
            down = [n for n in names if ctx.bottom.at[t, n]]
            if up and down:
                gap = w[up].mean(axis=1) - w[down].mean(axis=1)
                per.append(gap.std() * np.sqrt(252))
        vol[t] = np.mean(per) if per else np.nan
    d = difference(pd.Series(vol), ctx.reg["vol_spike"])
    d["share_in_vol_spike"] = float((ctx.reg["vol_spike"] > 0.5).mean())
    return Outcome(
        reading(d, +1),
        d,
        f"spread volatility {d['inside']:.1%} in vol_spike against {d['outside']:.1%} (t {d['t']:.1f}); "
        f"{d['share_in_vol_spike']:.0%} of month-ends",
    )
