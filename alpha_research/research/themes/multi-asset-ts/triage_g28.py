# 2026-12-02: created by Claude (researcher multi-asset-ts, plan goal G28, theme triage).
# 2026-12-03: G30 (final, review theme_stop-4 F2/F3): B on the equal-date basis (the sum basis
# kept beside it), the defensive_vol reading of C2, the uncentred-IC drift term, the figures.
"""G28 triage measurements for the multi-asset-ts theme: scores only, never a score paired
with a forward return (not a P7 look, DX42).

For each candidate chain it measures, from the chain's spec start to the exploratory cutoff
2025-09-30:

* the score's share of days above zero, per asset, and its sign run length (the 30-day hold);
* the pairwise score moments (uncentred, each series scaled by its own RMS);
* the pairwise breadth N_eff per date = N / (1 + (N - 1) rho), rho = mean over the pairs live
  that date of (score moment x return moment); the equal-date breadth
  B = T^2 / (252 x sum over dates of 1 / N_eff,t), and beside it the sum basis sum N_eff / 252;
* the drift term of the screen's uncentred time-series IC, mean over assets of E[a] E[b]
  (a = score / RMS, b = 21-session forward excess return / RMS, each averaged on its own:
  no score is paired with a return);
* the spanning pre-checks: correlation of the score with each asset's 12-1 return and inverse
  63-day volatility (the screen's baselines), and for duration the IDEA-049 carry score;
* the BH-leg pass probability Phi(IC / SE - z), SE = c / sqrt(B), at the family's honest n.

Return moments are return-with-return only (21-session forward total returns; no score), as the
lead measured them for the theme file. Data: the research lake through the PIT facade; set
DATA_LAKE_ROOT to the lake when running from a worktree.

Run: PYTHONPATH=. python alpha_research/research/themes/multi-asset-ts/triage_g28.py
"""

from __future__ import annotations

import json
import sys
from itertools import combinations
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import norm

from alpha_research.signals.bundle import load_bundle
from alpha_research.signals.library.rates import duration_carry_rolldown
from alpha_research.signals.spec import SignalInput

CLOCK = "2025-09-30"
TRAIN_END = "2021-12-31"
ASSETS = ["SPY", "TLT", "IEF", "GLD", "COPX", "CPER"]
FRED = ["VIXCLS", "DGS10", "DGS5", "DGS2", "DGS30", "DTB3", "DFII10", "BAA10Y"]
H = 21  # forward horizon of the return moments (sessions)
C_PLANTED = (0.28, 0.30)  # the planted SE constant (theme file, power reading)
OUT = Path(__file__).with_name("triage_g28_output.json")
FIG = Path(__file__).with_name("figures")

# Honest n_trials per family: the signal ledger's largest n_family_specs on 2026-12-02 plus
# this spec (macro_regime 24, flow_positioning 14, rates_curve 6; ledger read in the run).
FAMILY_N = {"macro_regime": 25, "flow_positioning": 15, "rates_curve": 7}

# Written prior IC per chain (low, central, high), published figures halved; sources in
# triage_g28.md. Written before this script was first run with the joint estimate.
PRIOR_IC = {
    "C1_business_cycle_spreads": (0.02, 0.03, 0.04),
    "C2_equity_vrp": (0.035, 0.05, 0.07),
    "C3_real_yield_value": (0.01, 0.02, 0.03),
    "C4_copper_gold_growth": (0.01, 0.015, 0.02),
}


def z_bh(n: int) -> float:
    """Rank-1 BH bar: one-sided p <= 0.067 / n."""
    return float(norm.ppf(1.0 - 0.067 / n))


def rolling_z(x: pd.Series, window: int, min_periods: int) -> pd.Series:
    """(x - trailing mean) / trailing std, rows <= t only."""
    mu = x.rolling(window, min_periods=min_periods).mean()
    sd = x.rolling(window, min_periods=min_periods).std()
    return (x - mu) / sd


def load():
    bundle = load_bundle(
        [
            SignalInput(kind="etf_bars", ids=ASSETS),
            SignalInput(kind="fred", ids=FRED),
        ],
        research_clock=CLOCK,
        start="1990-01-01",
    )
    tr = bundle.etf("tr_index").reindex(columns=ASSETS)
    cal = tr.index
    macro = bundle.macro()
    macro = macro.reindex(cal.union(macro.index)).ffill(limit=5).reindex(cal)
    return bundle, tr, macro


def chain_scores(bundle, tr: pd.DataFrame, macro: pd.DataFrame) -> dict:
    """Each chain: (score frame date x asset, family, spec start)."""
    ret = tr.pct_change(fill_method=None)
    live = tr.notna()

    def broadcast(s: pd.Series, names, signs=None) -> pd.DataFrame:
        signs = signs or {n: 1.0 for n in names}
        out = pd.DataFrame({n: s * signs[n] for n in names}, index=tr.index)
        return out.where(live[names])

    # C1 business-cycle premium (Fama & French 1989): default and term spread, each as a
    # z-score against its own trailing five years, averaged; one score on all six.
    term = macro["DGS10"] - macro["DTB3"]
    c1 = 0.5 * (rolling_z(macro["BAA10Y"], 1260, 756) + rolling_z(term, 1260, 756))

    # C2 equity variance risk premium (Bollerslev, Tauchen & Zhou 2009): VIX^2 minus SPY's
    # realised variance over the last 21 sessions (annualised, in vol points squared), as a
    # z-score against its trailing five years; on SPY and, as risk assets, COPX and CPER.
    rv = ret["SPY"].rolling(21, min_periods=21).std() * np.sqrt(252) * 100.0
    vrp = macro["VIXCLS"] ** 2 - rv**2
    c2 = rolling_z(vrp, 1260, 756)

    # C3 real-yield valuation of duration and gold (Erb & Harvey 2013 for gold; the real
    # rate as duration's value): 10y TIPS yield minus its trailing three-year mean.
    c3 = macro["DFII10"] - macro["DFII10"].rolling(756, min_periods=504).mean()

    # C4 growth read off copper against gold: 63-session log change of CPER / GLD (total
    # return indices), long the growth assets when it rises, long duration and gold when
    # it falls.
    c4 = np.log(tr["CPER"] / tr["GLD"]).diff(63)
    sign4 = {
        "SPY": 1.0,
        "COPX": 1.0,
        "CPER": 1.0,
        "TLT": -1.0,
        "IEF": -1.0,
        "GLD": -1.0,
    }

    return {
        "C1_business_cycle_spreads": dict(
            score=broadcast(c1, ASSETS),
            family="macro_regime",
            start="2003-01-02",
            state={"raw_default_spread_share_pos": float((macro["BAA10Y"] > 0).mean())},
        ),
        "C2_equity_vrp": dict(
            score=broadcast(c2, ["SPY", "COPX", "CPER"]),
            family="flow_positioning",
            start="1995-01-03",
            state={
                "raw_vrp_share_pos_1995_2025": float(
                    (vrp.loc["1995":CLOCK].dropna() > 0).mean()
                )
            },
        ),
        "C3_real_yield_value": dict(
            score=broadcast(c3, ["TLT", "IEF", "GLD"]),
            family="rates_curve",
            start="2006-01-03",
            state={},
        ),
        "C4_copper_gold_growth": dict(
            score=broadcast(c4, ASSETS, sign4),
            family="macro_regime",
            start="2012-03-01",
            state={},
        ),
    }


def uncentred_moment(a: pd.Series, b: pd.Series) -> float:
    ab = pd.concat([a, b], axis=1).dropna()
    if len(ab) < 252:
        return float("nan")
    x, y = ab.iloc[:, 0], ab.iloc[:, 1]
    return float((x * y).mean() / np.sqrt((x**2).mean() * (y**2).mean()))


def return_moments(tr: pd.DataFrame, end: str) -> dict:
    fwd = tr.shift(-H) / tr - 1.0
    fwd = fwd.loc[: pd.Timestamp(end) - pd.tseries.offsets.BDay(H)]
    return {
        (a, b): uncentred_moment(fwd[a], fwd[b]) for a, b in combinations(ASSETS, 2)
    }


def breadth(
    score: pd.DataFrame, rmom: dict, start: str
) -> tuple[float, float, dict, pd.Series]:
    """Equal-date B, sum-basis B, the score moments and N_eff per date."""
    s = score.loc[start:CLOCK]
    names = list(s.columns)
    smom = {(a, b): uncentred_moment(s[a], s[b]) for a, b in combinations(names, 2)}
    neff = []
    for _, row in s.iterrows():
        on = [n for n in names if np.isfinite(row[n])]
        n = len(on)
        if n == 0:
            neff.append(0.0)
            continue
        if n == 1:
            neff.append(1.0)
            continue
        prs = [
            smom[(a, b)] * rmom.get((a, b), rmom.get((b, a)))
            for a, b in combinations([x for x in names if x in on], 2)
        ]
        rho = float(np.nanmean(prs))
        neff.append(n / (1.0 + (n - 1) * rho))
    neff = pd.Series(neff, index=s.index)
    on = neff[neff > 0]
    b_equal = float(len(on) ** 2 / (252.0 * (1.0 / on).sum()))
    return b_equal, float(neff.sum() / 252.0), smom, neff


def drift_term(
    score: pd.DataFrame, tr: pd.DataFrame, dtb3: pd.Series, start: str
) -> dict:
    """E[a] E[b] per asset, each mean taken on its own (no score paired with a return).

    The screen's time-series IC is uncentred (each series over its own RMS), so its
    expectation carries Cov(a, b) + E[a] E[b]; this is the second term. b is the 21-session
    close-to-close total return minus the 3m bill over the same span (the screen uses
    open-to-open: an approximation).
    """
    fwd = tr.shift(-H) / tr - 1.0
    rf = (dtb3 / 100.0) * H / 252.0
    ex = fwd.sub(rf, axis=0).loc[
        start : pd.Timestamp(CLOCK) - pd.tseries.offsets.BDay(H)
    ]
    out = {}
    for a in score.columns:
        sa = score[a].loc[start:CLOCK].dropna()
        ea = float(sa.mean() / np.sqrt((sa**2).mean()))
        b = ex[a].dropna()
        eb = float(b.mean() / np.sqrt((b**2).mean()))
        out[a] = round(ea * eb, 4)
    out["mean"] = round(float(np.mean([v for v in out.values()])), 4)
    return out


def spanning(score: pd.DataFrame, tr: pd.DataFrame, start: str) -> dict:
    ret = tr.pct_change(fill_method=None)
    mom = tr.shift(21) / tr.shift(252) - 1.0
    inv_vol = 1.0 / (ret.rolling(63, min_periods=63).std() * np.sqrt(252))
    out = {}
    for a in score.columns:
        s = score[a].loc[start:CLOCK].dropna()
        sign = np.sign(s)
        runs = (sign != sign.shift()).cumsum()
        out[a] = {
            "share_pos": round(float((s > 0).mean()), 3),
            "uncentred_ew_load": round(float(s.mean() / np.sqrt((s**2).mean())), 3),
            "corr_mom_12_1": round(float(s.corr(mom[a].reindex(s.index))), 3),
            "corr_inv_vol": round(float(s.corr(inv_vol[a].reindex(s.index))), 3),
            "median_sign_run_sessions": int(sign.groupby(runs).size().median()),
            # sign change between 21-session-spaced samples: what a monthly rebalance under
            # the 30-day hold would see
            "monthly_flip_rate": round(
                float((sign.iloc[::21].diff().abs() > 0).iloc[1:].mean()), 3
            ),
            "n_days": int(len(s)),
        }
    return out


def joint_estimate(B: float, n: int, span: dict, ics) -> dict:
    """Rough legs at each prior IC (by hand, unverified; the lead's planted run decides).

    BH leg: Phi(IC / SE - z_BH). Spanning leg: the IC left after the score's overlap with the
    three baselines, IC x sqrt(1 - R2), R2 = 1 - (1 - ew^2)(1 - mom^2)(1 - iv^2) averaged over
    assets, against t >= 1.645. Non-overlap leg: Phi(IC / SE - 1.282) (same SE: a note only).
    Joint is at most the smallest leg.
    """
    r2 = float(
        np.mean(
            [
                1
                - (1 - v["uncentred_ew_load"] ** 2)
                * (1 - v["corr_mom_12_1"] ** 2)
                * (1 - v["corr_inv_vol"] ** 2)
                for v in span.values()
            ]
        )
    )
    out = {"baseline_r2": round(r2, 3)}
    for ic in ics:
        se = C_PLANTED[0] / np.sqrt(B)
        legs = {
            "bh": float(norm.cdf(ic / se - z_bh(n))),
            "spanning": float(norm.cdf(ic * np.sqrt(1 - r2) / se - 1.645)),
            "non_overlap": float(norm.cdf(ic / se - 1.282)),
        }
        legs["joint_upper"] = min(legs.values())
        out[f"ic_{ic:.3f}"] = {k: round(v, 3) for k, v in legs.items()}
    return out


def idea049_corr(bundle, score: pd.DataFrame, start: str) -> dict:
    params = {
        "knots": {"DTB3": 0.25, "DGS2": 2.0, "DGS5": 5.0, "DGS10": 10.0, "DGS30": 30.0},
        "etfs": {"IEF": [8.3, 7.3], "TLT": [25.5, 16.8]},
        "per_duration": True,
        "ffill_limit": 5,
    }
    carry = duration_carry_rolldown(bundle, params)
    out = {}
    for a in ("TLT", "IEF"):
        if a in score.columns:
            s = score[a].loc[start:CLOCK]
            out[a] = round(float(s.corr(carry[a].reindex(s.index))), 3)
    return out


def power(B: float, n: int, ics=(0.01, 0.02, 0.03, 0.04, 0.05, 0.06, 0.07)) -> dict:
    z = z_bh(n)
    out = {"z": round(z, 3), "se": [round(c / np.sqrt(B), 4) for c in C_PLANTED]}
    for ic in ics:
        out[f"ic_{ic:.2f}"] = [
            round(float(norm.cdf(ic / (c / np.sqrt(B)) - z)), 3) for c in C_PLANTED
        ]
    out["ic_for_0.20"] = [
        round(float((norm.ppf(0.20) + z) * c / np.sqrt(B)), 4) for c in C_PLANTED
    ]
    return out


def make_figures(result: dict, chains: dict, neffs: dict) -> None:
    """Three figures from scores, moments and breadth only (no forward return, DX52)."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    FIG.mkdir(exist_ok=True)
    labels = {
        "C1_business_cycle_spreads": "C1 credit + term spread (all six)",
        "C2_equity_vrp": "C2 equity VRP (SPY, COPX, CPER)",
        "C3_real_yield_value": "C3 real-yield value (TLT, IEF, GLD)",
        "C4_copper_gold_growth": "C4 copper/gold growth (signed)",
    }
    cols = {"C1": "C0", "C2": "C1", "C3": "C2", "C4": "C3"}

    # 1. the four scores over the screen window
    fig, axes = plt.subplots(4, 1, figsize=(10, 9), sharex=True)
    for ax, (name, ch) in zip(axes, chains.items()):
        first = ch["score"].columns[0]
        s = ch["score"][first].loc[ch["start"] : CLOCK]
        ax.plot(s.index, s.values, lw=0.7, color=cols.get(name[:2], "C0"))
        ax.axhline(0, color="grey", lw=0.6)
        share = result["chains"][name]["spanning"][first]["share_pos"]
        ax.set_title(
            f"{labels[name]}: score on {first}, above zero {share:.0%} of days",
            fontsize=9,
        )
    fig.suptitle(
        "Four timing scores, spec start to 2025-09-30 (scores only)", fontsize=11
    )
    fig.tight_layout()
    fig.savefig(FIG / "scores.png", dpi=110)
    plt.close(fig)

    # 2. return moments (return with return only), to 2021 and to 2025-09
    fig, axes = plt.subplots(1, 2, figsize=(10, 4.4))
    for ax, key, title in zip(
        axes,
        ("return_moments_to_2021", "return_moments_to_2025_09"),
        ("to 2021-12-31", "to 2025-09-30"),
    ):
        m = np.eye(len(ASSETS))
        for pair, v in result[key].items():
            a, b = pair.split("-")
            i, j = ASSETS.index(a), ASSETS.index(b)
            m[i, j] = m[j, i] = v
        im = ax.imshow(m, cmap="RdBu_r", vmin=-1, vmax=1)
        ax.set_xticks(range(len(ASSETS)), ASSETS)
        ax.set_yticks(range(len(ASSETS)), ASSETS)
        for i in range(len(ASSETS)):
            for j in range(len(ASSETS)):
                ax.text(j, i, f"{m[i, j]:.2f}", ha="center", va="center", fontsize=7)
        ax.set_title(f"21-session return moments, {title}", fontsize=9)
    fig.colorbar(im, ax=axes, shrink=0.8)
    fig.savefig(FIG / "return_moments.png", dpi=110)
    plt.close(fig)

    # 3. BH-leg pass probability against the prior IC, with each chain's written prior
    fig, ax = plt.subplots(figsize=(9, 5))
    ics = np.linspace(0.0, 0.12, 121)
    for k, (name, rec) in enumerate(result["chains"].items()):
        B, z = rec["B_equal_date_to_2025_09"], rec["power_bh_leg"]["z"]
        p = norm.cdf(ics / (C_PLANTED[0] / np.sqrt(B)) - z)
        ax.plot(
            ics, p, color=f"C{k}", label=f"{labels[name]}: B {B}, n {rec['honest_n']}"
        )
        lo, _, hi = PRIOR_IC[name]
        ax.axvspan(
            lo, hi, ymin=0.02 + 0.03 * k, ymax=0.05 + 0.03 * k, color=f"C{k}", alpha=0.8
        )
    ax.axhline(0.20, color="black", ls="--", lw=0.8)
    ax.text(0.001, 0.21, "0.20 line", fontsize=8)
    ax.set_xlabel("prior IC (daily, 21-session horizon)")
    ax.set_ylabel("BH-leg pass probability (c 0.28)")
    ax.set_title(
        "Each chain's written prior (bars) sits left of where its curve crosses 0.20",
        fontsize=10,
    )
    ax.legend(fontsize=8, loc="upper left")
    fig.tight_layout()
    fig.savefig(FIG / "pass_probability.png", dpi=110)
    plt.close(fig)

    # 4. breadth per date
    fig, ax = plt.subplots(figsize=(10, 3.8))
    for k, (name, neff) in enumerate(neffs.items()):
        ax.plot(neff.index, neff.values, lw=0.9, color=f"C{k}", label=labels[name])
    ax.set_ylabel("N_eff per date")
    ax.set_title(
        "Independent bets per date: one shared score on six ETFs gives about three",
        fontsize=10,
    )
    ax.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(FIG / "breadth.png", dpi=110)
    plt.close(fig)


def main() -> int:
    bundle, tr, macro = load()
    rm_train = return_moments(tr, TRAIN_END)
    rm_full = return_moments(tr, CLOCK)
    result = {
        "clock": CLOCK,
        "return_moments_to_2021": {
            f"{a}-{b}": round(v, 3) for (a, b), v in rm_train.items()
        },
        "return_moments_to_2025_09": {
            f"{a}-{b}": round(v, 3) for (a, b), v in rm_full.items()
        },
        "chains": {},
    }
    chains = chain_scores(bundle, tr, macro)
    neffs = {}
    for name, ch in chains.items():
        score, start = ch["score"], ch["start"]
        B, B_sum, smom, neff = breadth(score, rm_full, start)
        B_train, _, _, _ = breadth(score.loc[:TRAIN_END], rm_train, start)
        neffs[name] = neff
        n = FAMILY_N[ch["family"]]
        per_asset_years = {
            a: round(float(score[a].loc[start:CLOCK].notna().sum() / 252.0), 1)
            for a in score.columns
        }
        rec = {
            "family": ch["family"],
            "honest_n": n,
            "spec_start": start,
            "assets": list(score.columns),
            "asset_years": per_asset_years,
            "B_equal_date_to_2025_09": round(B, 1),
            "B_sum_basis_to_2025_09": round(B_sum, 1),
            "B_equal_date_train_to_2021": round(B_train, 1),
            "mean_neff_last_year": round(float(neff.iloc[-252:].mean()), 2),
            "score_moments": {f"{a}-{b}": round(v, 3) for (a, b), v in smom.items()},
            "spanning": spanning(score, tr, start),
            "power_bh_leg": power(B, n),
            "drift_term": drift_term(score, tr, macro["DTB3"], start),
            "state": ch["state"],
        }
        if name == "C2_equity_vrp":
            rec["power_bh_leg_defensive_vol_n8"] = power(B, 8)
        rec["joint_at_prior"] = joint_estimate(B, n, rec["spanning"], PRIOR_IC[name])
        if {"TLT", "IEF"} & set(score.columns):
            rec["corr_idea049_carry"] = idea049_corr(bundle, score, start)
        # copper legs alone (theme: report COPX and CPER separately)
        for leg in ("COPX", "CPER"):
            if leg in score.columns:
                b_leg = per_asset_years[leg]
                rec[f"power_{leg}_alone"] = power(b_leg, n, ics=(0.03, 0.05))
        result["chains"][name] = rec
    OUT.write_text(json.dumps(result, indent=1) + "\n")
    make_figures(result, chains, neffs)
    print(json.dumps(result, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
