"""IDEA-063 EDA — the card's own analyses (design §3a). One @eda_check per row of eda_plan.md §2.

All descriptive: none pairs a signal with returns that come after it. The one regression that
uses returns (TIP minus IEF) is a same-window regression on same-window changes.
"""

from __future__ import annotations

from types import SimpleNamespace

import numpy as np
import pandas as pd

from knowledge.shared.eda.checks import Outcome, eda_check
from knowledge.shared.eda.data import load_etf_panel, load_fred, load_regimes
from knowledge.shared.eda.stats import ols_hac

FRED = ["T10YIE", "DFII10", "DGS10", "EXPINF10YR", "VIXCLS"]
ETFS = ["TIP", "IEF", "USO"]
REGIMES = [
    "vol_spike",
    "high_vol",
    "equity_drawdown",
    "rates_rising",
    "qe_expanding",
    "high_inflation",
    "post_2021",
]
START = "2004-01-01"  # TIP and IEF both trade from 2003-12
OIL_START = "2007-01-01"  # USO from 2006-04; its 126-session return from late 2006
MEDIAN_WINDOW = 1260  # five years of sessions
CHEAP = -0.30  # pp, the card's sketch threshold
OIL_FALL = -0.25  # 126-session USO return that marks an oil collapse
MERGE_GAP = 3  # cheap runs fewer than three months apart are one episode


def _gap(s: pd.Series) -> pd.Series:
    """The series minus its own trailing five-year median (known on the day)."""
    return s - s.rolling(MEDIAN_WINDOW, min_periods=252).median()


def _episodes(cheap_m: pd.Series) -> list:
    """Runs of cheap month-ends; runs fewer than MERGE_GAP months apart are merged."""
    months = list(cheap_m.index[cheap_m.fillna(False)])
    pos = {d: i for i, d in enumerate(cheap_m.index)}
    out: list = []
    for d in months:
        if out and pos[d] - pos[out[-1][-1]] < MERGE_GAP:
            out[-1].append(d)
        else:
            out.append([d])
    return out


def build_context(clock=None):
    """Everything the checks read, loaded once (lake only, cut at the cutoff)."""
    panel = load_etf_panel(ETFS, start="2003-12-01", clock=clock)
    days = panel["ret"]["TIP"].dropna().index
    fred_raw = load_fred(FRED, start="1999-01-01", clock=clock)
    # carried onto trading days: each value is the last one available on that day
    fred = fred_raw.reindex(fred_raw.index.union(days)).ffill().reindex(days)
    be, real, nom = fred["T10YIE"], fred["DFII10"], fred["DGS10"]
    exp, vix = fred["EXPINF10YR"], fred["VIXCLS"]
    liq = exp - be  # L: model expected inflation minus the breakeven
    g, lgap = _gap(be), _gap(liq)
    idx = (1 + panel["ret"].fillna(0)).cumprod().where(panel["ret"].notna())
    uso126 = idx["USO"] / idx["USO"].shift(126) - 1
    uso21 = idx["USO"] / idx["USO"].shift(21) - 1
    regimes = load_regimes(REGIMES, start="2003-12-01", clock=clock).reindex(days)
    daily = pd.DataFrame(
        {
            "be": be,
            "real": real,
            "nom": nom,
            "exp": exp,
            "vix": vix,
            "liq": liq,
            "g": g,
            "lgap": lgap,
            "uso126": uso126,
            "uso21": uso21,
            "tip_idx": idx["TIP"],
            "ief_idx": idx["IEF"],
        }
    ).loc[START:]
    regimes = regimes.loc[START:]
    me = daily.groupby(daily.index.to_period("M")).tail(1)  # last session of each month
    reg_m = regimes.reindex(me.index)
    cheap_d = daily["g"] < CHEAP
    cheap_m = me["g"] < CHEAP
    eps = _episodes(cheap_m)
    return SimpleNamespace(
        panel=panel,
        fred_raw=fred_raw,
        daily=daily,
        me=me,
        regimes=regimes,
        reg_m=reg_m,
        cheap_d=cheap_d,
        cheap_m=cheap_m,
        episodes=eps,
        ep_table=_episode_table(daily, me, reg_m, eps),
    )


def _episode_table(daily, me, reg_m, eps) -> pd.DataFrame:
    """One row per episode: span, worst window split, stress share, oil, path of L."""
    d21 = daily[["be", "real", "nom"]].diff(21)
    stress_m = (reg_m["high_vol"] == 1) | (reg_m["vol_spike"] == 1)
    pos = {d: i for i, d in enumerate(me.index)}
    rows = []
    for ep in eps:
        first, last = ep[0], ep[-1]
        start = me.index[max(pos[first] - 1, 0)]  # the month before the first cheap one
        span = d21.loc[start:last]
        worst_day = span["be"].idxmin()
        w = span.loc[worst_day]
        worst_month = me.loc[first:last, "g"].idxmin()
        lg = me.loc[first:last, "lgap"]
        peak_month = lg.idxmax() if lg.notna().any() else pd.NaT
        after = me.loc[peak_month:, "lgap"] if peak_month is not pd.NaT else pd.Series()
        halved = after[after <= lg.max() / 2] if len(after) else after
        rows.append(
            {
                "first": first.date(),
                "last": last.date(),
                "months": int(pos[last] - pos[first] + 1),
                "cheap_months": len(ep),
                "deepest_g": float(me.loc[first:last, "g"].min()),
                "worst_window_end": worst_day.date(),
                "d21_be": float(w["be"]),
                "d21_nom": float(w["nom"]),
                "d21_real": float(w["real"]),
                "real_rose": bool(w["real"] > 0),
                "stress_share": float(stress_m.loc[first:last].mean()),
                "uso126_at_worst": float(me.loc[worst_month, "uso126"]),
                "lgap_first": float(lg.iloc[0]),
                "lgap_peak": float(lg.max()),
                "months_to_peak": (
                    int(pos[peak_month] - pos[first])
                    if peak_month is not pd.NaT
                    else None
                ),
                "months_to_halve": (
                    int(pos[halved.index[0]] - pos[peak_month]) if len(halved) else None
                ),
            }
        )
    t = pd.DataFrame(rows)
    if len(t):
        squeeze = (t["stress_share"] >= 0.5) & t["real_rose"]
        oil = (t["uso126_at_worst"] <= OIL_FALL) & ~squeeze
        t["label"] = np.where(squeeze, "squeeze", np.where(oil, "oil", "other"))
    return t


def _z(s: pd.Series) -> pd.Series:
    return (s - s.mean()) / s.std()


def _fit(y: pd.Series, xs: dict) -> dict:
    d = pd.concat([y.rename("y")] + [v.rename(k) for k, v in xs.items()], axis=1)
    d = d.dropna()
    X = np.column_stack([np.ones(len(d))] + [d[k].to_numpy() for k in xs])
    f = ols_hac(d["y"].to_numpy(), X)
    out = {"n": int(f["n"]), "r2": float(f["r2"])}
    for i, k in enumerate(xs, start=1):
        out[f"b_{k}"] = float(f["beta"][i])
        out[f"t_{k}"] = float(f["beta"][i] / f["se"][i]) if f["se"][i] > 0 else np.nan
    return out


def _pair_fit(ctx, mask=None) -> dict:
    """Monthly TIP-minus-IEF total return (%) on same-window changes (pp)."""
    me = ctx.me
    rel = (me["tip_idx"].pct_change() - me["ief_idx"].pct_change()) * 100
    xs = {"dL": me["liq"].diff(), "dE": me["exp"].diff(), "dNom": me["nom"].diff()}
    if mask is not None:
        rel = rel[mask.reindex(rel.index).fillna(False)]
    return _fit(rel, xs)


@eda_check(
    link="who",
    implication="TIPS are cheap when funding is scarce",
    refuted_if="lift below 1.2 for `high_vol` on the $L$-gap days",
)
def cheap_days_are_stress_days(ctx):
    d, reg = ctx.daily, ctx.regimes
    high_l = d["lgap"] > 0.30
    nums = {"n_cheap_days": int(ctx.cheap_d.sum()), "n_high_l_days": int(high_l.sum())}
    for name in ("vol_spike", "high_vol", "equity_drawdown"):
        st = reg[name] == 1
        base = float(st.mean())
        nums[f"base_{name}"] = base
        nums[f"lift_cheap_{name}"] = float(st[ctx.cheap_d].mean() / base)
        nums[f"lift_high_l_{name}"] = float(st[high_l].mean() / base)
    # block count: month-ends, so one long episode is not thousands of observations
    hv_m = ctx.reg_m["high_vol"] == 1
    nums["high_l_months"] = int((ctx.me["lgap"] > 0.30).sum())
    nums["high_l_months_in_high_vol"] = int((hv_m & (ctx.me["lgap"] > 0.30)).sum())
    lift = nums["lift_high_l_high_vol"]
    status = "holds" if lift >= 2 else "refuted" if lift < 1.2 else "undecided"
    return Outcome(
        status, nums, f"high_vol is {lift:.1f} times as common on high-L days"
    )


@eda_check(
    link="pressure",
    implication="When the breakeven collapses, it is the TIPS real yield rising, "
    "not only the nominal yield falling",
    refuted_if="the real yield rose in fewer than 2 episodes' worst window, or the "
    "pooled share from the real yield is under 20%",
)
def real_yield_rises_in_the_fall(ctx):
    t = ctx.ep_table
    d21 = ctx.daily[["be", "real", "nom"]].diff(21).dropna()
    worst = d21[d21["be"] <= d21["be"].quantile(0.05)]
    share_pos = float((worst["real"] > 0).mean())
    share_real = float(worst["real"].mean() / -worst["be"].mean())
    rose = int(t["real_rose"].sum())
    yrs = {str(r["first"])[:4]: bool(r["real_rose"]) for _, r in t.iterrows()}
    squeeze_ok = all(
        any(v for k, v in yrs.items() if k in grp)
        for grp in (("2008", "2009"), ("2020",))
    )
    nums = {
        "episodes": int(len(t)),
        "episodes_real_rose": rose,
        "rose_2008_and_2020": squeeze_ok,
        "pooled_days": int(len(worst)),
        "pooled_share_days_real_up": share_pos,
        "pooled_share_of_fall_from_real": share_real,
        "pooled_mean_d21_be": float(worst["be"].mean()),
        "pooled_mean_d21_nom": float(worst["nom"].mean()),
        "pooled_mean_d21_real": float(worst["real"].mean()),
    }
    if rose < 2 or share_real < 0.2:
        status = "refuted"
    elif rose >= len(t) / 2 and squeeze_ok and share_real >= 0.4:
        status = "holds"
    else:
        status = "undecided"
    return Outcome(
        status,
        nums,
        f"real yield rose in {rose} of {len(t)} episodes; "
        f"{share_real:.0%} of the pooled fall came from the real yield",
    )


@eda_check(
    link="trace",
    implication="$L$ moves with funding stress, not with oil",
    refuted_if="VIX $t < 2$ in changes, or oil's standardised loading at least as "
    "large as VIX's in both forms",
)
def liquidity_part_tracks_stress_not_oil(ctx):
    me = ctx.me.loc[OIL_START:]
    lev = _fit(me["lgap"], {"vix": _z(me["vix"]), "oil": _z(me["uso126"])})
    chg = _fit(me["liq"].diff(), {"vix": _z(me["vix"].diff()), "oil": _z(me["uso21"])})
    nums = {f"lev_{k}": v for k, v in lev.items()}
    nums.update({f"chg_{k}": v for k, v in chg.items()})
    vix_bigger = [abs(f["b_vix"]) > abs(f["b_oil"]) for f in (lev, chg)]
    vix_sig = [f["b_vix"] > 0 and f["t_vix"] >= 2 for f in (lev, chg)]
    if not vix_sig[1] or not any(vix_bigger):
        status = "refuted"
    elif all(vix_sig) and all(vix_bigger):
        status = "holds"
    else:
        status = "undecided"
    return Outcome(
        status,
        nums,
        f"changes: VIX {chg['b_vix']:+.3f} (t {chg['t_vix']:.1f}), "
        f"oil {chg['b_oil']:+.3f} (t {chg['t_oil']:.1f}) pp per sd",
    )


@eda_check(
    link="returns",
    implication="The liquidity part reverts within the holding horizon",
    refuted_if="12-month autocorrelation 0.6 or more, or median time to halve over "
    "12 months",
)
def liquidity_part_reverts(ctx):
    lg = ctx.me["lgap"].dropna()
    ac = {k: float(lg.autocorr(k)) for k in (1, 6, 12)}
    half = float(np.log(0.5) / np.log(ac[1])) if 0 < ac[1] < 1 else float("nan")
    th = ctx.ep_table["months_to_halve"].dropna()
    med = float(th.median()) if len(th) else float("nan")
    nums = {
        "n_months": int(len(lg)),
        "ac_1": ac[1],
        "ac_6": ac[6],
        "ac_12": ac[12],
        "ar1_half_life_months": half,
        "median_months_to_halve": med,
        "episodes_never_halved": int(ctx.ep_table["months_to_halve"].isna().sum()),
    }
    if ac[12] >= 0.6 or med > 12:
        status = "refuted"
    elif ac[12] < 0.3 and med <= 9:
        status = "holds"
    else:
        status = "undecided"
    return Outcome(
        status,
        nums,
        f"12-month autocorrelation {ac[12]:.2f}; median {med:.0f} months to halve",
    )


@eda_check(
    link="returns",
    implication="TIP minus IEF moves with $L$ in the same window, so the pair can "
    "earn the gap",
    refuted_if="$R^2$ under 0.2 or the loading on $\\Delta L$ not negative",
)
def pair_carries_the_liquidity_part(ctx):
    f = _pair_fit(ctx)
    if f["r2"] < 0.2 or f["b_dL"] >= 0:
        status = "refuted"
    elif f["r2"] > 0.5 and f["t_dL"] < -5:
        status = "holds"
    else:
        status = "undecided"
    return Outcome(
        status,
        f,
        f"{f['b_dL']:.1f}% per pp of L (t {f['t_dL']:.1f}), R2 {f['r2']:.2f}",
    )


@eda_check(
    link="failure:inflation_news",
    implication="Many cheap months are honest inflation news (oil collapses), not a "
    "liquidity discount",
    refuted_if="under 25% of cheap months in oil episodes (the failure does not "
    "bite). Over 50% settles the card without a trial, as the card says",
)
def cheap_months_mostly_oil(ctx):
    t = ctx.ep_table
    total = int(t["cheap_months"].sum())
    by = t.groupby("label")["cheap_months"].sum()
    share = {k: float(by.get(k, 0) / total) for k in ("squeeze", "oil", "other")}
    nums = {
        "cheap_months": total,
        "share_oil": share["oil"],
        "share_squeeze": share["squeeze"],
        "share_other": share["other"],
        "episodes": {
            f"{r['first']}": f"{r['label']} ({r['cheap_months']}m)"
            for _, r in t.iterrows()
        },
        "settles_card": share["oil"] > 0.5,
    }
    if share["oil"] < 0.25:
        status = "refuted"
    elif share["oil"] >= 0.40:
        status = "holds"
    else:
        status = "undecided"
    return Outcome(status, nums, f"{share['oil']:.0%} of cheap months in oil episodes")


@eda_check(
    link="failure:vol_spike",
    implication="In a squeeze the gap keeps widening after it first looks cheap",
    refuted_if="every squeeze episode peaks in its first month",
)
def gap_widens_before_it_closes(ctx):
    t = ctx.ep_table
    sq = t[t["label"] == "squeeze"]
    nums = {
        "squeeze_episodes": int(len(sq)),
        "all_months_to_peak": [
            None if pd.isna(x) else int(x) for x in t["months_to_peak"]
        ],
        "all_peak_over_first": [
            float(p / f) if f and f > 0 else None
            for p, f in zip(t["lgap_peak"], t["lgap_first"])
        ],
    }
    if not len(sq):
        return Outcome("undecided", nums, "no episode is labelled a squeeze")
    late = sq["months_to_peak"] >= 1
    big = sq["lgap_peak"] >= 1.5 * sq["lgap_first"]
    nums["squeeze_late_peak"] = int(late.sum())
    nums["squeeze_late_and_1p5x"] = int((late & big).sum())
    if not late.any():
        status = "refuted"
    elif (late & big).mean() > 0.5:
        status = "holds"
    else:
        status = "undecided"
    return Outcome(
        status,
        nums,
        f"{int(late.sum())} of {len(sq)} squeeze episodes peak after the first month",
    )


@eda_check(
    link="failure:rates_rising",
    implication="A rise in yields moves TIP against IEF even with the breakeven "
    "unchanged",
    refuted_if="1.5% or more per 50 bp (the mismatch is a first-order risk of the "
    "pair)",
)
def duration_mismatch(ctx):
    f = _pair_fit(ctx)
    rr = ctx.reg_m["rates_rising"] == 1
    fin, fout = _pair_fit(ctx, rr), _pair_fit(ctx, ~rr)
    per50 = 0.5 * f["b_dNom"]
    nums = {
        "b_dNom": f["b_dNom"],
        "t_dNom": f["t_dNom"],
        "pct_per_50bp": per50,
        "pct_per_50bp_in_rates_rising": 0.5 * fin["b_dNom"],
        "n_in_rates_rising": fin["n"],
        "pct_per_50bp_outside": 0.5 * fout["b_dNom"],
    }
    # the plan's expectation is "durations close": holds = under 1% per 50 bp
    if abs(per50) >= 1.5:
        status = "refuted"
    elif abs(per50) < 1.0:
        status = "holds"
    else:
        status = "undecided"
    return Outcome(status, nums, f"{per50:+.2f}% for a 50 bp rise in the nominal yield")


@eda_check(
    link="failure:qe_expanding",
    implication="When the Fed is buying, the discount closes from outside",
    refuted_if="no difference ($\\lvert t \\rvert < 2$): no evidence the Fed's "
    "buying drives the closing",
)
def fed_buying_removes_the_discount(ctx):
    dl = ctx.me["lgap"].diff()
    qe = (
        (ctx.reg_m["qe_expanding"] == 1)
        .astype(float)
        .where(ctx.reg_m["qe_expanding"].notna())
    )
    allm = _fit(dl, {"qe": qe})
    cheap = ctx.cheap_m.shift(1).fillna(False)  # cheap at the start of the month
    inch = _fit(dl[cheap], {"qe": qe})
    nums = {
        "diff_all_pp": allm["b_qe"],
        "t_all": allm["t_qe"],
        "n_all": allm["n"],
        "qe_months": int(qe.sum()),
        "diff_cheap_pp": inch["b_qe"],
        "t_cheap": inch["t_qe"],
        "n_cheap": inch["n"],
    }
    status = "holds" if allm["b_qe"] < 0 and allm["t_qe"] <= -2 else "refuted"
    return Outcome(
        status,
        nums,
        f"L gap changes by {allm['b_qe'] * 100:+.1f} bp a month more inside "
        f"qe_expanding (t {allm['t_qe']:.1f})",
    )
