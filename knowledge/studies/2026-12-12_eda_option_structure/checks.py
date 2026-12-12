"""IDEA-088 EDA — the card's own analyses (design §3a). One @eda_check per row of eda_plan.md §2.

2026-12-12: written by Claude (researcher afml-etf-meta, theme option-structure, goal G102), with every
definition fixed in eda_plan.md §0 before any data run.
- The daily measures come from build_measures.py (data/measures.csv).
- All reads are descriptive and stop at the exploratory cutoff 2025-09-30. No row reads a forward
  return as a prediction: the lead reads time each measure's alarm against falls, fall by fall.
- The circular-shift baseline next to each lead count is post hoc (added after the plan): it shifts a
  measure's alarm series by a random offset and recounts, to show how often an alarm that fires as
  often lands first by chance. The plan's rule decides the row, not the baseline.
"""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd

from knowledge.shared.eda.checks import Outcome, eda_check
from knowledge.shared.eda.data import cut, cutoff, load_regimes
from knowledge.shared.eda.stats import ols_hac

HERE = Path(__file__).resolve().parent
DATA = HERE / "data"
ES = ["es_skew", "es_term", "es_pc_oi", "es_pc_vol", "es_otm_put"]
OZB = ["ozb_pc_oi", "ozb_pc_vol", "ozb_skew"]
MEASURES = ES + OZB
Z_WIN, Z_MIN, Z_LINE, GAP = 252, 126, 1.5, 21
PRE = 63  # sessions before the peak the alarm window opens
AFTER = 21  # sessions after the trough a fall window keeps for false alarms
REBOUND = 63
CLUSTER = 126
FAST = {
    "2018-02": ("2018-01-26", "2018-02-08"),
    "2020-02": ("2020-02-19", "2020-03-23"),
    "2025-02": ("2025-02-19", "2025-04-08"),
}
FAST_TOL = 10  # sessions between a named date and the zigzag's
REGIMES = ["vol_spike", "low_vol", "high_vol", "bear_rebound", "post_2021"]
N_SHIFT = 1000
SEED = 20261212 + 88
POWER_AT_PRIOR = 0.023  # the card's manual read: n 18 crisis months, n_trials 8, d 0.10


# ------------------------------------------------------------------ building blocks


def zscore(x: pd.Series) -> pd.Series:
    m = x.rolling(Z_WIN, min_periods=Z_MIN).mean()
    s = x.rolling(Z_WIN, min_periods=Z_MIN).std()
    return (x - m) / s


def onsets(alarm: pd.Series) -> pd.Series:
    """Alarm sessions after at least GAP sessions out of alarm."""
    a = alarm.fillna(False).astype(bool).values
    out = np.zeros(len(a), bool)
    quiet = GAP  # the first alarm of the sample counts as an onset
    for i, on in enumerate(a):
        if on and quiet >= GAP:
            out[i] = True
        quiet = 0 if on else quiet + 1
    return pd.Series(out, index=alarm.index)


def zigzag(c: pd.Series, thr: float) -> list:
    """Falls of at least ``thr``: (peak, trough) positions on closes ``c`` (eda_plan.md §0)."""
    v = c.values
    falls = []
    i_hi, i_lo, mode = 0, 0, "up"
    for i in range(1, len(v)):
        if mode == "up":
            if v[i] > v[i_hi]:
                i_hi = i
            elif v[i] <= v[i_hi] * (1 - thr):
                mode, i_lo = "down", i
        else:
            if v[i] < v[i_lo]:
                i_lo = i
            elif v[i] >= v[i_lo] * (1 + thr):
                falls.append((i_hi, i_lo))
                mode, i_hi = "up", i
    if mode == "down":
        falls.append((i_hi, i_lo))
    return falls


def fall_table(
    c: pd.Series, thr: float, spot_frac: float, first_z: pd.Timestamp
) -> pd.DataFrame:
    rows = []
    idx = c.index
    for p, t in zigzag(c, thr):
        seg = c.iloc[p : t + 1]
        spot = p + int(np.argmax(seg.values <= c.iloc[p] * spot_frac))
        rows.append(
            {
                "peak": idx[p],
                "trough": idx[t],
                "p": p,
                "t": t,
                "spot": spot,
                "spot_date": idx[spot],
                "depth": c.iloc[t] / c.iloc[p] - 1,
                "sessions": t - p,
                "data": idx[max(p - PRE, 0)] >= first_z,
            }
        )
    f = pd.DataFrame(rows)
    if f.empty:
        return f
    cl, last_end = [], None
    for _, r in f.iterrows():
        start = r["p"] - PRE
        if last_end is None or start > last_end + CLUSTER:
            cl.append(cl[-1] + 1 if cl else 1)
        else:
            cl.append(cl[-1])
        last_end = r["t"] if last_end is None else max(last_end, r["t"])
    f["cluster"] = cl
    return f


def first_alarm(alarm: np.ndarray, lo: int, hi: int):
    lo = max(lo, 0)
    hit = np.flatnonzero(alarm[lo : hi + 1])
    return lo + int(hit[0]) if len(hit) else None


def lead_reads(
    c: pd.Series, falls: pd.DataFrame, alarm: pd.Series, ref: pd.Series
) -> pd.DataFrame:
    """Per fall: the measure's first alarm, its lead over spot, over the reference and over the peak."""
    a, r = alarm.fillna(False).values, ref.fillna(False).values
    rows = []
    for _, f in falls.iterrows():
        lo, hi = f["p"] - PRE, f["t"]
        A, R = first_alarm(a, lo, hi), first_alarm(r, lo, hi)
        if A is None:
            ahead, l_spot, l_ref, l_peak = 0.0, np.nan, np.nan, np.nan
        else:
            cp, ct, ca = c.iloc[f["p"]], c.iloc[f["t"]], c.iloc[A]
            ahead = 1.0 if A <= f["p"] else float(np.clip((ca - ct) / (cp - ct), 0, 1))
            l_spot, l_peak = f["spot"] - A, f["p"] - A
            l_ref = (R - A) if R is not None else np.inf
        rows.append(
            {
                "peak": f["peak"],
                "alarm": c.index[A] if A is not None else pd.NaT,
                "missed": A is None,
                "lead_spot": l_spot,
                "lead_ref": l_ref,
                "lead_peak": l_peak,
                "first_spot": bool(A is not None and l_spot > 0),
                "first_ref": bool(A is not None and l_ref > 0),
                "ahead": ahead,
            }
        )
    out = pd.DataFrame(rows)
    out["first_both"] = out["first_spot"] & out["first_ref"]
    return out


def shift_null(c, falls, alarm, ref, rng) -> dict:
    """Post hoc: 'first on both' counts of the same alarm series shifted circularly at random."""
    obs = int(lead_reads(c, falls, alarm, ref)["first_both"].sum())
    a = alarm.fillna(False).values
    n = len(a)
    counts = []
    for k in rng.integers(GAP * 3, n - GAP * 3, N_SHIFT):
        s = pd.Series(np.roll(a, int(k)), index=alarm.index)
        counts.append(int(lead_reads(c, falls, s, ref)["first_both"].sum()))
    counts = np.array(counts)
    return {
        "null_mean": round(float(counts.mean()), 2),
        "p_shift": round(float((counts >= obs).mean()), 3),
    }


def _with_data(falls: pd.DataFrame) -> pd.DataFrame:
    return falls[falls["data"]].reset_index(drop=True)


# ------------------------------------------------------------------ context


def build_context(clock=None):
    clock = clock or cutoff()
    m = pd.read_csv(DATA / "measures.csv", index_col=0, parse_dates=True)
    m = cut(m, clock)
    z = pd.DataFrame({k: zscore(m[k]) for k in MEASURES})
    for k in ("vix", "es_atm30", "spy_rv21", "vix_vix3m", "ozb_iv", "ief_rv21"):
        z[k] = zscore(m[k])
    alarm = z >= Z_LINE
    vix_alarm = alarm["vix"] | alarm["es_atm30"]
    bond_alarm = alarm["ozb_iv"] | alarm["ief_rv21"]
    first_z_es = z[ES].dropna(how="all").index.min()
    first_z_ozb = z[OZB].dropna(how="all").index.min()
    spy, ief = m["spy_tr"], m["ief_tr"]
    sf = fall_table(spy, 0.10, 0.95, first_z_es)
    bf = fall_table(ief, 0.05, 0.975, first_z_ozb)
    leads = {}
    for k in ES:
        leads[k] = lead_reads(spy, _with_data(sf), alarm[k], vix_alarm)
    for k in OZB:
        leads[k] = lead_reads(ief, _with_data(bf), alarm[k], bond_alarm)
    leads["vix_alarm"] = lead_reads(spy, _with_data(sf), vix_alarm, vix_alarm)
    leads["bond_alarm"] = lead_reads(ief, _with_data(bf), bond_alarm, bond_alarm)
    DATA.mkdir(exist_ok=True)
    pd.concat({"spy": sf, "ief": bf}, names=["asset", "i"]).to_csv(DATA / "falls.csv")
    pd.concat(leads, names=["measure", "i"]).to_csv(DATA / "leads.csv")
    regimes = load_regimes(REGIMES, start=m.index[0], clock=clock).reindex(m.index)
    return SimpleNamespace(
        m=m,
        z=z,
        alarm=alarm,
        vix_alarm=vix_alarm,
        bond_alarm=bond_alarm,
        spy_falls=sf,
        ief_falls=bf,
        leads=leads,
        regimes=regimes,
        rng=np.random.default_rng(SEED),
    )


def _windows_mask(index: pd.DatetimeIndex, falls: pd.DataFrame) -> np.ndarray:
    inside = np.zeros(len(index), bool)
    for _, f in falls.iterrows():
        inside[max(f["p"] - PRE, 0) : min(f["t"] + AFTER, len(index) - 1) + 1] = True
    return inside


def false_rate(alarm: pd.Series, falls: pd.DataFrame, valid: pd.Series) -> float:
    on = onsets(alarm)
    outside = ~_windows_mask(alarm.index, falls) & valid.values
    years = outside.sum() / 252
    return float(on.values[outside].sum() / years) if years > 0 else float("nan")


# ------------------------------------------------------------------ who / pressure


@eda_check(
    link="who",
    implication="Standing hedgers are net long index puts: ES put open interest exceeds call open interest",
    refuted_if="the put/call open-interest ratio is at or below 1 in most years",
)
def put_side_dominates(ctx):
    pc = ctx.m["es_pc_oi"].dropna()
    by_year = pc.groupby(pc.index.year).median()
    above = int((by_year > 1).sum())
    status = "holds" if above > len(by_year) / 2 else "refuted"
    return Outcome(
        status,
        {
            "median_by_year": {int(y): round(float(v), 2) for y, v in by_year.items()},
            "years_above_1": f"{above} of {len(by_year)}",
        },
        f"ES put/call open interest above 1 in {above} of {len(by_year)} years",
    )


@eda_check(
    link="pressure",
    implication="Put buying raises put prices: when put/call volume rises, skew rises with it",
    refuted_if="the correlation of 5-session changes in es_pc_vol z and es_skew z is at or below 0",
)
def demand_moves_price(ctx):
    d = ctx.z[["es_pc_vol", "es_skew"]].diff(5).iloc[::5].dropna()
    corr = float(d.corr().iloc[0, 1])
    y = (d["es_skew"] - d["es_skew"].mean()) / d["es_skew"].std()
    x = (d["es_pc_vol"] - d["es_pc_vol"].mean()) / d["es_pc_vol"].std()
    fit = ols_hac(y.values, np.column_stack([np.ones(len(x)), x.values]), lags=4)
    t = float(fit["beta"][1] / fit["se"][1])
    return Outcome(
        "holds" if corr > 0 else "refuted",
        {"corr": round(corr, 3), "t_nw": round(t, 2), "n": int(len(d))},
        f"corr {corr:.3f} (NW t {t:.2f}) over {len(d)} 5-session steps",
    )


# ------------------------------------------------------------------ trace: the lead reads


def _lead_outcome(ctx, key: str, asset: str) -> Outcome:
    L = ctx.leads[key]
    falls = _with_data(ctx.spy_falls if asset == "spy" else ctx.ief_falls)
    n = len(L)
    both = int(L["first_both"].sum())
    ref = ctx.vix_alarm if asset == "spy" else ctx.bond_alarm
    c = ctx.m["spy_tr" if asset == "spy" else "ief_tr"]
    null = shift_null(c, falls, ctx.alarm[key], ref, ctx.rng)
    finite_ref = L["lead_ref"].replace(np.inf, np.nan)
    numbers = {
        "falls_with_data": n,
        "first_on_both": both,
        "first_on_spot": int(L["first_spot"].sum()),
        "first_on_vol": int(L["first_ref"].sum()),
        "missed": int(L["missed"].sum()),
        "median_lead_spot": float(L["lead_spot"].median())
        if L["lead_spot"].notna().any()
        else None,
        "median_lead_vol": float(finite_ref.median())
        if finite_ref.notna().any()
        else None,
        "by_fall": {
            str(r.peak.date()): (
                "missed"
                if r.missed
                else f"spot {int(r.lead_spot):+d}, vol "
                + ("none" if np.isinf(r.lead_ref) else f"{int(r.lead_ref):+d}")
            )
            for r in L.itertuples()
        },
        "shift_baseline_post_hoc": null,
    }
    status = "holds" if both > n / 2 else "refuted"
    yard = "VIX" if asset == "spy" else "bond vol"
    return Outcome(
        status,
        numbers,
        f"first on both spot and {yard} in {both} of {n} falls ({int(L['missed'].sum())} missed); "
        f"by chance (shifted alarms, post hoc) {null['null_mean']} of {n}",
    )


@eda_check(
    link="trace",
    implication="es_skew alarms before the spot alarm and before the VIX alarm",
    refuted_if="not first on both in most falls",
)
def lead_es_skew(ctx):
    return _lead_outcome(ctx, "es_skew", "spy")


@eda_check(
    link="trace",
    implication="es_term alarms before the spot alarm and before the VIX alarm",
    refuted_if="not first on both in most falls",
)
def lead_es_term(ctx):
    return _lead_outcome(ctx, "es_term", "spy")


@eda_check(
    link="trace",
    implication="es_pc_oi alarms before the spot alarm and before the VIX alarm",
    refuted_if="not first on both in most falls",
)
def lead_es_pc_oi(ctx):
    return _lead_outcome(ctx, "es_pc_oi", "spy")


@eda_check(
    link="trace",
    implication="es_pc_vol alarms before the spot alarm and before the VIX alarm",
    refuted_if="not first on both in most falls",
)
def lead_es_pc_vol(ctx):
    return _lead_outcome(ctx, "es_pc_vol", "spy")


@eda_check(
    link="trace",
    implication="es_otm_put alarms before the spot alarm and before the VIX alarm",
    refuted_if="not first on both in most falls",
)
def lead_es_otm_put(ctx):
    return _lead_outcome(ctx, "es_otm_put", "spy")


@eda_check(
    link="trace",
    implication="ozb_pc_oi alarms before IEF's spot alarm and before the bond vol alarm",
    refuted_if="not first on both in most falls",
)
def lead_ozb_pc_oi(ctx):
    return _lead_outcome(ctx, "ozb_pc_oi", "ief")


@eda_check(
    link="trace",
    implication="ozb_pc_vol alarms before IEF's spot alarm and before the bond vol alarm",
    refuted_if="not first on both in most falls",
)
def lead_ozb_pc_vol(ctx):
    return _lead_outcome(ctx, "ozb_pc_vol", "ief")


@eda_check(
    link="trace",
    implication="ozb_skew alarms before IEF's spot alarm and before the bond vol alarm",
    refuted_if="not first on both in most falls",
)
def lead_ozb_skew(ctx):
    return _lead_outcome(ctx, "ozb_skew", "ief")


@eda_check(
    link="trace",
    implication="The chain carries something VIX and realized vol do not",
    refuted_if="the larger absolute correlation with the vol yardsticks is at or above 0.8 for most measures",
)
def beyond_vix_rv(ctx):
    z = ctx.z.loc["2011-01-01":]
    out, high = {}, 0
    for k in MEASURES:
        refs = ["vix", "spy_rv21"] if k in ES else ["ozb_iv", "ief_rv21"]
        d = z[[k, *refs]].dropna()
        cors = [float(d[k].corr(d[r])) for r in refs]
        fit = ols_hac(d[k].values, np.column_stack([np.ones(len(d)), d[refs].values]))
        top = max(abs(c) for c in cors)
        high += top >= 0.8
        out[k] = {
            "corr": {r: round(c, 3) for r, c in zip(refs, cors)},
            "max_abs": round(top, 3),
            "r2": round(float(fit["r2"]), 3),
        }
    status = "refuted" if high > len(MEASURES) / 2 else "holds"
    return Outcome(
        status,
        {"by_measure": out, "at_or_above_0.8": f"{high} of {len(MEASURES)}"},
        f"{high} of {len(MEASURES)} measures at or above |0.8| with a vol yardstick",
    )


# ------------------------------------------------------------------ returns


@eda_check(
    link="returns",
    implication="When a measure alarms, most of the fall is still ahead, so a conditioner could avoid it",
    refuted_if="the median share of the fall still ahead is below 0.5 for every ES measure",
)
def fall_ahead_at_alarm(ctx):
    med = {k: round(float(ctx.leads[k]["ahead"].median()), 3) for k in ES}
    med_vix = round(float(ctx.leads["vix_alarm"]["ahead"].median()), 3)
    best = max(med, key=med.get)
    status = "holds" if med[best] >= 0.5 else "refuted"
    return Outcome(
        status,
        {"median_share_ahead": med, "vix_alarm": med_vix},
        f"largest median share ahead {med[best]:.2f} ({best}); VIX alarm {med_vix:.2f}",
    )


@eda_check(
    link="returns",
    implication="The chain is quiet outside falls: no more alarm onsets a year than the VIX alarm",
    refuted_if="more than twice the VIX alarm's rate for most measures",
)
def false_alarms(ctx):
    sf, bf = ctx.spy_falls, ctx.ief_falls
    rate, ratio = {}, {}
    vix_rate = false_rate(
        ctx.vix_alarm, sf, ctx.z["vix"].notna() | ctx.z["es_atm30"].notna()
    )
    bond_rate = false_rate(
        ctx.bond_alarm, bf, ctx.z["ozb_iv"].notna() | ctx.z["ief_rv21"].notna()
    )
    for k in MEASURES:
        base, falls = (vix_rate, sf) if k in ES else (bond_rate, bf)
        rate[k] = round(false_rate(ctx.alarm[k], falls, ctx.z[k].notna()), 2)
        ratio[k] = round(rate[k] / base, 2) if base else float("nan")
    over2 = sum(r > 2 for r in ratio.values())
    under1 = sum(r <= 1 for r in ratio.values())
    n = len(MEASURES)
    status = (
        "refuted" if over2 > n / 2 else ("holds" if under1 > n / 2 else "undecided")
    )
    return Outcome(
        status,
        {
            "onsets_per_year": rate,
            "vix_alarm": round(vix_rate, 2),
            "bond_vol_alarm": round(bond_rate, 2),
            "ratio_to_yardstick": ratio,
        },
        f"{over2} of {n} measures above twice their yardstick's rate, {under1} at or below it",
    )


@eda_check(
    link="returns",
    implication="The sample holds enough independent falls and crisis months to test a conditioner",
    refuted_if="— (reported)",
)
def episode_count(ctx):
    m = ctx.m
    r = m[["spy_tr", "ief_tr"]].resample("ME").last().pct_change().loc["2010-07-01":]
    book = 0.6 * r["spy_tr"] + 0.4 * r["ief_tr"]
    k = int(round(0.10 * len(book)))
    worst = book.nsmallest(k)
    sf, bf = ctx.spy_falls, ctx.ief_falls
    return Outcome(
        "undecided",
        {
            "spy_falls": int(len(sf)),
            "spy_falls_with_data": int(sf["data"].sum()),
            "spy_clusters": int(sf["cluster"].nunique()),
            "spy_falls_to_2021": int((sf["peak"] <= "2021-12-31").sum()),
            "spy_falls_list": [
                f"{p.date()} to {t.date()} ({d:.1%})"
                for p, t, d in zip(sf["peak"], sf["trough"], sf["depth"])
            ],
            "ief_falls": int(len(bf)),
            "ief_clusters": int(bf["cluster"].nunique()),
            "ief_falls_list": [
                f"{p.date()} to {t.date()} ({d:.1%})"
                for p, t, d in zip(bf["peak"], bf["trough"], bf["depth"])
            ],
            "crisis_months_6040": int(k),
            "crisis_month_list": sorted(d.strftime("%Y-%m") for d in worst.index),
            "power_at_prior": POWER_AT_PRIOR,
        },
        f"reported: {len(sf)} SPY falls in {sf['cluster'].nunique()} clusters, {len(bf)} IEF falls, "
        f"{k} crisis months; power at the written prior {POWER_AT_PRIOR}",
    )


# ------------------------------------------------------------------ failure rows


@eda_check(
    link="failure:bear_rebound",
    implication="The alarm stays on into the rebound, so a conditioner misses the recovery",
    refuted_if="in alarm for most of the rebound in most falls (the failure holds)",
)
def fail_fear_premium(ctx):
    sf = _with_data(ctx.spy_falls)
    c = ctx.m["spy_tr"]
    out, stays, rets = {}, 0, []
    for _, f in sf.iterrows():
        hi = min(f["t"] + REBOUND, len(c) - 1)
        if hi > f["t"]:
            rets.append(float(c.iloc[hi] / c.iloc[f["t"]] - 1))
    for k in ES:
        a = ctx.alarm[k].values
        shares = []
        for _, f in sf.iterrows():
            lo, hi = f["t"] + 1, min(f["t"] + REBOUND, len(a) - 1)
            if hi > lo:
                shares.append(float(a[lo : hi + 1].mean()))
        on_most = sum(s > 0.5 for s in shares)
        stays += on_most > len(shares) / 2
        out[k] = {
            "falls_mostly_on": f"{on_most} of {len(shares)}",
            "median_share_on": round(float(np.median(shares)), 2),
        }
    n = len(ES)
    status = "refuted" if stays > n / 2 else ("holds" if stays == 0 else "undecided")
    return Outcome(
        status,
        {
            "by_measure": out,
            "median_spy_return_63_after_trough": round(float(np.median(rets)), 3)
            if rets
            else None,
        },
        f"{stays} of {n} ES measures stay in alarm for most of the rebound in most falls",
    )


@eda_check(
    link="failure:vol_spike",
    implication="In fast crashes from calm the chain is late too",
    refuted_if="every ES measure late or missing in at least 2 of 3 fast crashes (the failure holds)",
)
def fail_fast_crash(ctx):
    sf = _with_data(ctx.spy_falls)
    idx = ctx.m.index
    found = {}
    for name, (p, t) in FAST.items():
        ip = idx.get_indexer([pd.Timestamp(p)], method="nearest")[0]
        it = idx.get_indexer([pd.Timestamp(t)], method="nearest")[0]
        hit = sf[
            ((sf["p"] - ip).abs() <= FAST_TOL) & ((sf["t"] - it).abs() <= FAST_TOL)
        ]
        found[name] = int(hit.index[0]) if len(hit) else None
    table, early_any = {}, False
    for k in ES + ["vix_alarm"]:
        L = ctx.leads[k]
        row = {}
        for name, i in found.items():
            if i is None:
                row[name] = "not found by the zigzag"
            else:
                r = L.iloc[i]
                row[name] = (
                    "missed" if r["missed"] else f"spot {int(r['lead_spot']):+d}"
                )
        table[k] = row
        if k in ES:
            firsts = sum(
                1
                for i in found.values()
                if i is not None and bool(L.iloc[i]["first_spot"])
            )
            early_any |= firsts >= 2
    status = "holds" if early_any else "refuted"
    return Outcome(
        status,
        {
            "found": {k: v is not None for k, v in found.items()},
            "lead_over_spot": table,
        },
        "some ES measure first on spot in at least 2 of 3 fast crashes"
        if early_any
        else "every ES measure late or missing in at least 2 of 3 fast crashes",
    )


@eda_check(
    link="failure:low_vol",
    implication="Alarms in calm markets are noise",
    refuted_if="— (reported)",
)
def fail_calm_noise(ctx):
    calm = ctx.regimes["low_vol"].fillna(0).astype(bool)
    out = {}
    for k in MEASURES + ["vix_alarm"]:
        a = ctx.vix_alarm if k == "vix_alarm" else ctx.alarm[k]
        on = onsets(a)
        valid = ctx.z["vix"].notna() if k == "vix_alarm" else ctx.z[k].notna()
        yc, yo = (calm & valid).sum() / 252, (~calm & valid).sum() / 252
        out[k] = {
            "calm": round(float(on[calm & valid].sum() / yc), 2) if yc else None,
            "other": round(float(on[~calm & valid].sum() / yo), 2) if yo else None,
        }
    return Outcome(
        "holds",
        {"onsets_per_year": out},
        "reported: alarm onsets a year in low_vol sessions and in the other sessions",
    )


@eda_check(
    link="failure:post_2021",
    implication="After 2021 the volume measures mean something else (weekly and zero-day options took volume)",
    refuted_if="the lead turns from first to last after 2021 for most measures (the failure holds)",
)
def fail_option_mix(ctx):
    out, flips = {}, 0
    for k in MEASURES:
        falls = _with_data(ctx.spy_falls if k in ES else ctx.ief_falls)
        L = ctx.leads[k]
        early = (falls["peak"] <= "2021-12-31").values
        b, a = L[early], L[~early]
        fb = float(b["first_spot"].mean()) if len(b) else float("nan")
        fa = float(a["first_spot"].mean()) if len(a) else float("nan")
        flips += bool(len(b) and len(a) and fb > 0.5 and fa <= 0.5)
        out[k] = {
            "first_on_spot_to_2021": f"{int(b['first_spot'].sum())} of {len(b)}",
            "first_on_spot_after": f"{int(a['first_spot'].sum())} of {len(a)}",
        }
    left = pd.read_csv(DATA / "excluded_volume.csv", parse_dates=["s"])
    es = pd.read_csv(DATA / "chain_es.csv", parse_dates=["s"])
    tot_in = es.groupby(es["s"].dt.year)[["put_vol", "call_vol"]].sum().sum(axis=1)
    tot_out = left.groupby(left["s"].dt.year)["left_out_vol"].sum()
    share = (tot_out / (tot_out + tot_in.reindex(tot_out.index))).fillna(0)
    n = len(MEASURES)
    status = "refuted" if flips > n / 2 else ("holds" if flips == 0 else "undecided")
    return Outcome(
        status,
        {
            "by_measure": out,
            "left_out_volume_share_by_year": {
                int(y): round(float(v), 3) for y, v in share.items()
            },
        },
        f"{flips} of {n} measures turn from first to not first after 2021",
    )


@eda_check(
    link="failure:dealer_hedging",
    implication="Dealers hedge their short puts in the futures at once, so the chain cannot lead",
    refuted_if="— (not measurable)",
    post_hoc=True,
)
def fail_dealer_hedging(ctx):
    return Outcome(
        "undecided",
        {},
        "not measurable: the lake holds no dealer positions and no signed (buy or sell) option volume",
    )
