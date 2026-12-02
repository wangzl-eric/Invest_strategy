# 2026-12-03: RF-TEAM G31 (trend-meta-ts triage) — measurement script, written by researcher trend-meta-ts.
"""G31 triage measurements for theme trend-meta-ts.

Returns-only and scores-only. No score, feature or label is ever paired with a forward
return on either side of the split (the assignment's rule for G31). What it measures:

  (a) the data table of the 104 core ETFs and which names the scan can use;
  (b) the market-group split (rule 3): correlation clusters of 21-session total returns to
      2021-12-31, each cluster wholly on one side, each side's pairwise equal-date breadth and
      the highest cross-side correlation;
  (e) the inputs of the hand power read (rule 5): the drift-only IC of Y's 1/0 form from scores
      and unconditional returns, and the SE of delta_ic checked on synthetic returns with the
      confirm side's measured correlations (never real forward returns);
  plus the VIX burst counts (rule 4) and two score-only shares of the IDEA-071 feature.

Run from the repo root, with DATA_LAKE_ROOT pointing at the lake:
    PYTHONPATH=. python alpha_research/research/themes/trend-meta-ts/triage_g31.py \
        alpha_research/research/themes/trend-meta-ts/triage_g31.json [--sims 200]
"""
from __future__ import annotations

import argparse
import json
from typing import Dict, List

import numpy as np
import pandas as pd
import yaml
from scipy import stats
from scipy.cluster.hierarchy import fcluster, linkage
from scipy.spatial.distance import squareform

from alpha_research.backtests.stats.multiple_testing import fdr_correction
from alpha_research.signals.bundle import load_bundle
from alpha_research.signals.evaluate import daily_ic, hac_mean_test
from alpha_research.signals.spec import SignalInput

CLOCK = "2025-09-30"
DISC_END = pd.Timestamp("2021-12-31")
CONF_START = pd.Timestamp("2022-01-01")
USABLE_START = pd.Timestamp(
    "2015-12-31"
)  # 1y warm-up + >= 5 label years before DISC_END
CLUSTER_CORR = 0.80  # single-linkage cut: any two names whose 21-session returns correlate > 0.80 share a side
LOOK, SKIP = 252, 21  # Y: 12-1 excess total return > 0 -> long (1), else cash (0)
KEEP_P = 0.70  # planned keep share of the gate
SKIP_SPELL = 21  # mean skip-spell length of the synthetic gate (sessions)
FAMILY_P = [0.005870, 0.016378, 0.060376]  # ts_momentum ledger p-values (2026-12-03)
HONEST_N = 9  # 3 recorded + up to 3 G32 P7 looks + up to 3 candidate screens
BH_MAX = 0.067
LEDGER_IC_H21 = [
    0.0373,
    0.0535,
    0.0595,
]  # ts_momentum ledger ICs, continuous scores, h 21, track_a

CLASS_OF = {
    **{
        b: "us_equity"
        for b in [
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
        ]
    },
    **{
        b: "intl_equity"
        for b in [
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
        ]
    },
    **{
        b: "rates"
        for b in [
            "ust_short",
            "ust_belly",
            "ust_intermediate",
            "ust_long",
            "ust_strips",
            "tips",
            "mbs",
            "munis",
            "us_aggregate",
        ]
    },
    **{
        b: "credit"
        for b in [
            "ig_credit",
            "hy_credit",
            "em_debt_usd",
            "em_local_debt",
            "floating_rate",
            "bank_loans",
            "convertibles",
            "preferreds",
        ]
    },
    **{
        b: "commodity"
        for b in [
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
        ]
    },
}


def asset_class(bucket: str) -> str:
    return CLASS_OF.get(bucket, "sector_theme")


def trend_scores(tr: pd.DataFrame, rf_cum: pd.Series) -> pd.DataFrame:
    """Y: 1 when the 12-1 total return in excess of cash is positive, else 0 (NaN before history)."""
    past = tr.shift(SKIP) / tr.shift(SKIP + LOOK) - 1.0
    cash = (rf_cum.shift(SKIP) / rf_cum.shift(SKIP + LOOK) - 1.0).reindex(tr.index)
    ex = past.sub(cash, axis=0)
    return (ex > 0).astype(float).where(ex.notna())


def fwd_excess(tr: pd.DataFrame, rf_cum: pd.Series, h: int) -> pd.DataFrame:
    f = tr.shift(-h) / tr - 1.0
    c = (rf_cum.shift(-h) / rf_cum - 1.0).reindex(tr.index)
    return f.sub(c, axis=0)


def uncentred_moments(x: pd.DataFrame, min_obs: int = 60) -> pd.DataFrame:
    """M[i,j] = mean(x_i x_j) / (rms_i rms_j) on common dates (each series scaled by its own RMS)."""
    v = x.to_numpy()
    n = v.shape[1]
    out = np.full((n, n), np.nan)
    for i in range(n):
        for j in range(i, n):
            m = ~np.isnan(v[:, i]) & ~np.isnan(v[:, j])
            if m.sum() < min_obs:
                continue
            a, b = v[m, i], v[m, j]
            out[i, j] = out[j, i] = (a @ b / m.sum()) / np.sqrt(
                (a @ a / m.sum()) * (b @ b / m.sum())
            )
    return pd.DataFrame(out, index=x.columns, columns=x.columns)


def equal_date_breadth(alive: pd.DataFrame, rho_pair: pd.DataFrame) -> Dict[str, float]:
    """B = T^2 / (252 * sum_t 1/N_eff,t), N_eff,t = N/(1+(N-1) rho_t), rho_t the mean pair product."""
    alive = alive[alive.sum(axis=1) > 0]
    neffs = []
    cache: Dict[tuple, float] = {}
    for _, row in alive.iterrows():
        names = tuple(row.index[row.to_numpy()])
        if names not in cache:
            n = len(names)
            if n == 1:
                cache[names] = 1.0
            else:
                sub = rho_pair.loc[list(names), list(names)].to_numpy()
                rho = np.nanmean(sub[~np.eye(n, dtype=bool)])
                cache[names] = n / (1.0 + (n - 1) * rho)
        neffs.append(cache[names])
    neffs = np.array(neffs)
    T = len(neffs)
    return {
        "T_dates": int(T),
        "years": round(T / 252, 2),
        "N_eff_mean": round(float(neffs.mean()), 2),
        "N_eff_last": round(float(neffs[-1]), 2),
        "B_asset_years": round(float(T**2 / (252 * np.sum(1.0 / neffs))), 1),
    }


def nearest_psd_corr(c: np.ndarray) -> np.ndarray:
    c = np.nan_to_num(c, nan=0.0)
    np.fill_diagonal(c, 1.0)
    w, v = np.linalg.eigh((c + c.T) / 2)
    c2 = v @ np.diag(np.clip(w, 1e-4, None)) @ v.T
    d = np.sqrt(np.diag(c2))
    return c2 / np.outer(d, d)


def markov_gate(rng, T: int, n: int, p_keep: float, spell: int) -> np.ndarray:
    """Persistent 1/0 gate independent of returns: keep share p_keep, mean skip spell `spell`."""
    q_exit_skip = 1.0 / spell
    q_enter_skip = q_exit_skip * (1 - p_keep) / p_keep
    g = np.ones((T, n))
    state = rng.random(n) < p_keep
    u = rng.random((T, n))
    for t in range(T):
        state = np.where(state, u[t] >= q_enter_skip, u[t] < q_exit_skip)
        g[t] = state
    return g


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--sims", type=int, default=200)
    ap.add_argument("--seed", type=int, default=20261203)
    args = ap.parse_args()

    u = yaml.safe_load(open("config/universe/core_etfs.yaml"))
    core = [e for e in u["etfs"] if e["role"] == "core"]
    tick = [e["ticker"] for e in core]
    bucket = {e["ticker"]: e["bucket"] for e in core}
    b = load_bundle(
        [
            SignalInput(kind="etf_bars", ids=tick),
            SignalInput(kind="fred", ids=["DTB3", "VIXCLS"]),
        ],
        research_clock=CLOCK,
    )
    tr = b.etf("tr_index")[tick]
    close, rtot = b.etf("close")[tick], b.etf("ret_total")[tick]
    macro = b.macro()
    idx = tr.index
    rf_d = (
        macro["DTB3"].reindex(idx.union(macro.index)).ffill().reindex(idx) / 100 / 360
    ).fillna(0.0)
    rf_cum = (1 + rf_d).cumprod()

    # ---------------- (a) data table ----------------
    ratio = (close / close.shift(1)) / (1 + rtot)
    split_days = ((ratio < 0.70) | (ratio > 1.40)).sum()
    first = tr.apply(lambda s: s.first_valid_index())
    table = []
    for t in tick:
        issues = []
        if t == "CPER":
            issues.append("ETF-KI-2 (bad print 2014-12-04)")
        if split_days[t] > 0:
            issues.append(
                f"ETF-KI-3 ({int(split_days[t])} close-split day(s); TR index unaffected)"
            )
        table.append(
            {
                "ticker": t,
                "bucket": bucket[t],
                "class": asset_class(bucket[t]),
                "first_tr": str(first[t].date()),
                "years_to_2021": round(
                    float(tr.loc[:DISC_END, t].notna().sum() / 252), 1
                ),
                "usable": bool(first[t] <= USABLE_START),
                "issues": "; ".join(issues),
            }
        )
    tab = pd.DataFrame(table)
    usable = tab.loc[tab.usable, "ticker"].tolist()

    # ---------------- (b) split ----------------
    tr_d = tr.loc[:DISC_END, usable]
    r21 = tr_d.iloc[::21].pct_change().iloc[1:]  # non-overlapping 21-session returns
    corr21 = r21.corr(min_periods=36)
    dist = squareform((1 - corr21.fillna(0).clip(-1, 1)).to_numpy(), checks=False)
    lab = fcluster(linkage(dist, "single"), t=1 - CLUSTER_CORR, criterion="distance")
    clusters: Dict[int, List[str]] = {}
    for t, c in zip(usable, lab):
        clusters.setdefault(int(c), []).append(t)
    cl_list = sorted(clusters.values(), key=lambda m: (-len(m), m[0]))
    side = {}
    counts = {"discovery": {}, "confirm": {}}
    totals = {"discovery": 0, "confirm": 0}
    for m in cl_list:
        cls = pd.Series([asset_class(bucket[t]) for t in m]).value_counts().idxmax()
        key = min(
            ("discovery", "confirm"),
            key=lambda s: (counts[s].get(cls, 0), totals[s], s != "discovery"),
        )
        for t in m:
            side[t] = key
            c2 = asset_class(bucket[t])
            counts[key][c2] = counts[key].get(c2, 0) + 1
        totals[key] += len(m)
    disc = [t for t in usable if side[t] == "discovery"]
    conf = [t for t in usable if side[t] == "confirm"]
    cross = corr21.loc[disc, conf].stack()
    top_cross = cross.sort_values(ascending=False).head(5)

    # breadth per side (pairwise rule), at h 63 (the screen horizon) and h 21 (shown for scale)
    y = trend_scores(tr, rf_cum)
    breadth = {}
    for h in (63, 21):
        f = fwd_excess(tr, rf_cum, h)
        for name, names, lo, hi in [
            ("discovery_to_2021", disc, None, DISC_END),
            ("confirm_to_2025_09", conf, None, pd.Timestamp(CLOCK)),
            ("confirm_time_row_2022_2025_09", conf, CONF_START, pd.Timestamp(CLOCK)),
        ]:
            yy, ff = y.loc[lo:hi, names], f.loc[lo:hi, names]
            ff = ff.where(yy.notna())
            alive = yy.notna() & ff.notna()
            rho = uncentred_moments(yy.where(alive)) * uncentred_moments(
                ff.where(alive)
            )
            breadth[f"{name}_h{h}"] = equal_date_breadth(alive, rho)
            breadth[f"{name}_h{h}"]["rho_mean_pairs"] = round(
                float(np.nanmean(rho.to_numpy()[~np.eye(len(names), dtype=bool)])), 3
            )

    # ---------------- (e) drift-only IC of Y's 1/0 form, from scores and unconditional returns -------
    drift_ic = {}
    for h in (63, 21):
        f = fwd_excess(tr, rf_cum, h)
        for name, names, lo, hi in [
            ("discovery_to_2021", disc, None, DISC_END),
            ("confirm_to_2025_09", conf, None, pd.Timestamp(CLOCK)),
            ("confirm_time_row_2022_2025_09", conf, CONF_START, pd.Timestamp(CLOCK)),
        ]:
            yy, ff = y.loc[lo:hi, names], f.loc[lo:hi, names]
            alive = yy.notna() & ff.notna()
            q = yy.where(alive).mean()  # long share, scores only
            mu = ff.where(alive).mean()
            rms = np.sqrt((ff.where(alive) ** 2).mean())
            a = (
                np.sqrt(q) * mu / rms
            )  # E[s/rms(s)] * E[f/rms(f)]: scores and returns never paired
            per_date = alive.mul(a, axis=1).sum(axis=1) / alive.sum(axis=1)
            drift_ic[f"{name}_h{h}"] = {
                "ic_u_drift_only": round(
                    float(per_date[alive.sum(axis=1) > 0].mean()), 4
                ),
                "long_share_mean": round(float(q.mean()), 3),
            }

    # ---------------- (e) synthetic check of c and of the SE factor, confirm side ----------------
    rng = np.random.default_rng(args.seed)
    rconf = tr[conf].pct_change().sub(rf_d, axis=0).loc[:CLOCK]
    mu_d, sd_d = rconf.mean().to_numpy(), rconf.std().to_numpy()
    C = nearest_psd_corr(rconf.corr(min_periods=252).to_numpy())
    Lc = np.linalg.cholesky(C)
    mask_alive = tr[conf].loc[:CLOCK].notna().to_numpy()
    sim_idx = tr.loc[:CLOCK].index
    T, n = len(sim_idx), len(conf)
    sims: Dict[str, List[float]] = {}
    for s in range(args.sims):
        z = rng.standard_normal((T, n)) @ Lc.T
        r = mu_d + sd_d * z
        r[~mask_alive] = np.nan
        p_syn = pd.DataFrame(
            np.nancumsum(np.log1p(np.nan_to_num(r)), axis=0),
            index=sim_idx,
            columns=conf,
        )
        p_syn = np.exp(p_syn).where(mask_alive)
        rf0 = pd.Series(1.0, index=sim_idx)  # excess returns already: cash = 1
        ys = trend_scores(p_syn, rf0)
        g_asset = markov_gate(rng, T, n, KEEP_P, SKIP_SPELL)
        g_date = np.repeat(markov_gate(rng, T, 1, KEEP_P, SKIP_SPELL), n, axis=1)
        for h in (63, 21):
            fs = fwd_excess(p_syn, rf0, h)
            for row_name, lo in [("full", None), ("time_row", CONF_START)]:
                yy, ff = ys.loc[lo:], fs.loc[lo:]
                ic_u = daily_ic(yy, ff, "time_series")["ic"]
                sims.setdefault(f"ic_u_h{h}_{row_name}", []).append(float(ic_u.mean()))
                for gname, g in [("asset", g_asset), ("date", g_date)]:
                    gg = pd.DataFrame(g, index=sim_idx, columns=conf).loc[lo:]
                    same = yy.notna() & gg.notna()
                    ic_g = (
                        daily_ic((yy * gg).where(same), ff, "time_series")["ic"]
                        .reindex(ic_u.index)
                        .fillna(0.0)
                    )
                    d = hac_mean_test(ic_g - ic_u, h)
                    sims.setdefault(f"delta_h{h}_{row_name}_{gname}", []).append(
                        d["mean"]
                    )
                    sims.setdefault(f"nw_se_h{h}_{row_name}_{gname}", []).append(
                        abs(d["mean"] / d["tstat"]) if d["tstat"] else np.nan
                    )
    sim_out = {}
    for h in (63, 21):
        for row_name, bkey in [
            ("full", "confirm_to_2025_09"),
            ("time_row", "confirm_time_row_2022_2025_09"),
        ]:
            B = breadth[f"{bkey}_h{h}"]["B_asset_years"]
            if args.sims < 2:  # split-only run, committed before the scan design
                continue
            ic = np.array(sims[f"ic_u_h{h}_{row_name}"])
            res = {
                "B": B,
                "ic_u_mean": round(float(ic.mean()), 4),
                "se_ic_u": round(float(ic.std(ddof=1)), 4),
                "c_implied": round(float(ic.std(ddof=1) * np.sqrt(B)), 3),
            }
            for gname in ("asset", "date"):
                dd = np.array(sims[f"delta_h{h}_{row_name}_{gname}"])
                nw = np.nanmean(sims[f"nw_se_h{h}_{row_name}_{gname}"])
                res[f"gate_{gname}"] = {
                    "delta_mean_no_info": round(float(dd.mean()), 4),
                    "se_true": round(float(dd.std(ddof=1)), 4),
                    "se_nw_mean": round(float(nw), 4),
                    "factor_true": round(float(dd.std(ddof=1) / ic.std(ddof=1)), 3),
                }
            res["factor_formula"] = round(float(np.sqrt(2 * (1 - np.sqrt(KEEP_P)))), 3)
            sim_out[f"h{h}_{row_name}"] = res

    # ---------------- BH bar in Y's family ----------------
    def passes(p: float) -> bool:
        vals = np.array(FAMILY_P + [p] + [1.0] * (HONEST_N - len(FAMILY_P) - 1))
        return bool(fdr_correction(vals)[1][len(FAMILY_P)] <= BH_MAX)

    grid = np.linspace(1e-5, 0.07, 7001)
    p_max = float(grid[[passes(p) for p in grid]].max())
    bh = {
        "family": "ts_momentum",
        "recorded_p": FAMILY_P,
        "honest_n": HONEST_N,
        "p_one_sided_max": round(p_max, 5),
        "z_ledger_bh": round(float(stats.norm.isf(p_max)), 3),
        "z_rank1": round(float(stats.norm.isf(BH_MAX / HONEST_N)), 3),
    }

    # ---------------- rule 4: VIX bursts (VIXCLS > 30, PIT) ----------------
    vix = macro["VIXCLS"].dropna().loc["2003-01-01":CLOCK]
    hi = vix[vix > 30].index
    bursts = {}
    for gap in (5, 21, 63):
        pos = [vix.index.get_loc(d) for d in hi]
        spells, start, last = [], pos[0], pos[0]
        for p_ in pos[1:]:
            if p_ - last > gap:
                spells.append((start, last))
                start = p_
            last = p_
        spells.append((start, last))
        sp = [(vix.index[a], vix.index[b_]) for a, b_ in spells]
        bursts[f"gap_{gap}"] = {
            "n": len(sp),
            "discovery_side_wholly_before_2022": sum(e <= DISC_END for s_, e in sp),
            "confirm_side_wholly_2022_on": sum(s_ >= CONF_START for s_, e in sp),
            "crossing_cut_dropped": sum(s_ <= DISC_END < e for s_, e in sp),
            "confirm_starts": [str(s_.date()) for s_, e in sp if s_ >= CONF_START],
        }

    # ---------------- IDEA-071 feature: score-only shares on the discovery side ----------------
    fast = (tr / tr.shift(SKIP) - 1).sub(
        (rf_cum / rf_cum.shift(SKIP) - 1).reindex(idx), axis=0
    )
    yd = y.loc[:DISC_END, disc]
    fd = fast.loc[:DISC_END, disc]
    longc = yd == 1
    disagree = (fd <= 0) & longc
    keep_share = float((~disagree)[longc].stack().mean())
    flag = disagree.astype(float).where(longc)
    dm = flag.sub(flag.mean(axis=1), axis=0)
    var_tot = float(
        np.nanvar(flag.sub(np.nanmean(flag.to_numpy()), axis=None).to_numpy())
    )
    date_share_var = 1.0 - float(np.nanvar(dm.to_numpy())) / var_tot

    out = {
        "clock": CLOCK,
        "discovery_end": str(DISC_END.date()),
        "a_data": {
            "n_core": len(tick),
            "n_usable": len(usable),
            "usable_rule": f"first TR <= {USABLE_START.date()}",
            "not_usable": tab.loc[~tab.usable, ["ticker", "first_tr"]].values.tolist(),
            "with_issues": tab.loc[
                tab.issues != "", ["ticker", "issues"]
            ].values.tolist(),
        },
        "b_split": {
            "cluster_corr_cut": CLUSTER_CORR,
            "n_clusters": len(cl_list),
            "clusters": cl_list,
            "discovery": disc,
            "confirm": conf,
            "class_counts": counts,
            "max_cross_side_corr21": round(float(cross.max()), 3),
            "top_cross_pairs": [
                [a, b_, round(float(v), 3)] for (a, b_), v in top_cross.items()
            ],
            "mean_cross_side_corr21": round(float(cross.mean()), 3),
            "breadth": breadth,
        },
        "e_power_inputs": {
            "drift_only_ic": drift_ic,
            "ledger_ic_h21_continuous": LEDGER_IC_H21,
            "synthetic": sim_out,
            "sims": args.sims,
            "keep_p": KEEP_P,
            "skip_spell": SKIP_SPELL,
            "bh": bh,
        },
        "rule4_vix_bursts_over_30": bursts,
        "idea071_score_only": {
            "keep_share_discovery": round(keep_share, 3),
            "date_mean_share_of_flag_variance": round(date_share_var, 3),
        },
    }
    tab.to_csv(args.out.replace(".json", "_data_table.csv"), index=False)
    with open(args.out, "w") as fh:
        json.dump(out, fh, indent=1, default=str)
    print(
        json.dumps(
            {k: v for k, v in out.items() if k != "b_split"}, indent=1, default=str
        )[:6000]
    )
    print(
        "split", len(disc), len(conf), out["b_split"]["max_cross_side_corr21"], counts
    )


if __name__ == "__main__":
    main()
