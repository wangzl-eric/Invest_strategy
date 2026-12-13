# 2026-12-12: created by researcher base-book-components (lead goal G120). Plan: plan.md (committed first).
"""Tables from the saved daily returns of the 16 variants: the comparison table, what each switch earns, the stress
gate episode by episode, and the pass probability under the statistical gates.

    PYTHONPATH=. python <this folder>/analyze.py --runs-dir <data/backtest_runs>
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats as sps

from alpha_research.backtests.stats.minimum_backtest import minimum_backtest_length
from alpha_research.backtests.stats.sharpe_tests import (
    deflated_sharpe_ratio,
    expected_max_z,
    probabilistic_sharpe_ratio,
)

HERE = Path(__file__).resolve().parent
OUT = HERE / "results"
TD = 252
SWITCHES = "TVDS"
N_BEFORE, N_LOOKS = 13, 16  # the draft manifest's count; the variants of this study
PRIOR_SHARPE = 0.50  # base_book_v1 proposal, section 5
PATHS, BLOCK, SEED = 4000, 21, 20261212
MIN_PSR, MIN_DSR, Z95 = 0.90, 0.95, sps.norm.ppf(0.95)
GROSS_MAX = 1.5  # factory risk_limits.max_gross_leverage, read only
COVID = ("2020-02-19", "2020-03-31")
LEAD = {  # the lead's simulation, 2026-12-12 20:31 (themes/base-book.md): P(pass) by true Sharpe
    13: {0.30: 0.009, 0.50: 0.079, 0.60: 0.185, 0.70: 0.325, 0.85: 0.589, 1.00: 0.821},
    1: {0.30: 0.368, 0.50: 0.719, 0.60: 0.873, 0.70: 0.942, 0.85: 0.985, 1.00: 0.998},
}


def dd_path(r: pd.Series) -> pd.Series:
    eq = (1 + r).cumprod()
    return eq / np.maximum(eq.cummax(), 1.0) - 1


def worst_dd(r: pd.Series) -> tuple[float, str, str, str | None]:
    """Depth, peak date, trough date, recovery date (None = not recovered)."""
    dd = dd_path(r)
    trough = dd.idxmin()
    before = dd.loc[:trough]
    at_peak = before[before >= 0]
    peak = at_peak.index[-1] if len(at_peak) else r.index[0]
    after = dd.loc[trough:]
    back = after[after >= 0]
    return (
        float(dd.min()),
        str(peak.date()),
        str(trough.date()),
        str(back.index[0].date()) if len(back) else None,
    )


def scaled(r: pd.Series, rf: pd.Series, k: float) -> pd.Series:
    return rf + k * (r - rf)


def k_for_drawdown(r: pd.Series, rf: pd.Series, target: float = 0.10) -> float:
    lo, hi = 0.01, 30.0
    for _ in range(60):
        mid = (lo + hi) / 2
        lo, hi = (lo, mid) if -dd_path(scaled(r, rf, mid)).min() > target else (mid, hi)
    return lo


def spy_legs(
    spy: pd.Series, depth: float = -0.10
) -> list[tuple[pd.Timestamp, pd.Timestamp, float]]:
    """Peak-to-trough windows of SPY's drawdowns of 10% or more (total return, high to new high)."""
    dd = dd_path(spy)
    under = dd < 0
    legs = []
    for _, g in dd[under].groupby((~under).cumsum()[under]):
        if g.min() <= depth:
            legs.append((g.index[0], g.idxmin(), float(g.min())))
    return legs


def boot_index(n: int, seed: int = SEED) -> np.ndarray:
    rng = np.random.default_rng(seed)
    starts = rng.integers(0, n, (PATHS, int(np.ceil(n / BLOCK))))
    idx = (starts[:, :, None] + np.arange(BLOCK)) % n
    return idx.reshape(PATHS, -1)[:, :n]


LINE = 0.10  # pre-trial pass-probability line, DX130 (owner, 2026-12-13; 0.20 before)


def path_moments(ex: np.ndarray, idx: np.ndarray) -> dict:
    """Mean, sd, skew and excess kurtosis of every bootstrap path of centred excess returns."""
    c = ex - ex.mean()
    out = {k: [] for k in ("mu", "sd", "g", "k")}
    for part in np.array_split(idx, 16):
        x = c[part]
        mu = x.mean(axis=1)
        y = x - mu[:, None]
        m2 = (y**2).mean(axis=1)
        out["mu"].append(mu)
        out["sd"].append(x.std(axis=1, ddof=1))
        out["g"].append((y**3).mean(axis=1) / m2**1.5)
        out["k"].append((y**4).mean(axis=1) / m2**2 - 3)
    return {k: np.concatenate(v) for k, v in out.items()} | {
        "sd0": float(ex.std(ddof=1)),
        "n": len(ex),
    }


def pass_probability(m: dict, true_sharpe: float, n_trials: int) -> float:
    """Share of paths with PSR >= 0.90, DSR >= 0.95 and enough sessions (repo formulas, on arrays)."""
    n = m["n"]
    sr = (m["mu"] + true_sharpe * m["sd0"] / np.sqrt(TD)) / m["sd"]
    se = np.sqrt((1 - m["g"] * sr + (m["k"] + 2) / 4 * sr**2) / (n - 1))
    star = expected_max_z(n_trials) * np.sqrt(1 / (n - 1))
    psr, dsr = sps.norm.cdf(sr / se), sps.norm.cdf((sr - star) / se)
    need = (
        (expected_max_z(n_trials) + Z95 * np.sqrt(1 + 0.5 * sr**2))
        / np.where(sr > 0, sr, np.nan)
    ) ** 2
    return float(
        (
            (psr >= MIN_PSR) & (dsr >= MIN_DSR) & (np.nan_to_num(need, nan=1e9) <= n)
        ).mean()
    )


def sharpe_for(m: dict, p: float, n_trials: int) -> float:
    """The true Sharpe at which the pass probability reaches ``p``."""
    lo, hi = 0.0, 3.0
    for _ in range(25):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if pass_probability(m, mid, n_trials) < p else (lo, mid)
    return hi


def statistics(r: pd.Series, rf: pd.Series, spy: pd.Series, legs: list) -> dict:
    ex = r - rf
    m = (1 + r).groupby(r.index.to_period("M")).prod() - 1
    depth, peak, trough, back = worst_dd(r)
    k10, kv = k_for_drawdown(r, rf), 0.10 / (ex.std() * np.sqrt(TD))
    sx = spy - rf
    no_covid = r.drop(r.loc[COVID[0] : COVID[1]].index)
    rf_nc = rf.reindex(no_covid.index)
    ann = float(ex.mean() * TD)
    in_legs = [float((1 + r.loc[a:b]).prod() - 1) for a, b, _ in legs]
    return {
        "sharpe": float(ex.mean() / ex.std() * np.sqrt(TD)),
        "excess": ann,
        "vol": float(ex.std() * np.sqrt(TD)),
        "max_dd": depth,
        "dd_peak": peak,
        "dd_trough": trough,
        "dd_recovered": back,
        "calmar": ann / abs(depth),
        "es5": float(r.nsmallest(int(round(len(r) * 0.05))).mean()),
        "skew_d": float(ex.skew()),
        "skew_m": float(m.skew()),
        "beta": float(np.cov(ex, sx)[0, 1] / np.var(sx, ddof=1)),
        "spy_dd_mean": float(np.mean(in_legs)),
        "spy_dd_worst": float(np.min(in_legs)),
        "k_dd10": k10,
        "excess_dd10": ann * k10,
        "k_vol10": float(kv),
        "excess_vol10": float(ann * kv),
        "max_dd_vol10": float(dd_path(scaled(r, rf, kv)).min()),
        "max_dd_ex_covid": float(dd_path(no_covid).min()),
        "excess_dd10_ex_covid": float(
            (no_covid - rf_nc).mean() * TD * k_for_drawdown(no_covid, rf_nc)
        ),
    }


def pairs(switch: str, codes: list[str]) -> list[tuple[str, str]]:
    """(off, on) codes that differ only in ``switch``."""
    out = []
    for c in codes:
        s = "" if c == "none" else c
        if switch not in s:
            out.append((c, "".join(x for x in SWITCHES if x in s + switch)))
    return out


def main(runs_dir: Path) -> None:
    f = pd.read_csv(OUT / "daily.csv.gz", index_col="date", parse_dates=True)
    run = json.loads((OUT / "run.json").read_text())
    codes = [c for c in run["variants"] if c not in ("60/40", "SPY")]
    codes.sort(
        key=lambda c: (
            0 if c == "none" else len(c),
            [SWITCHES.index(x) for x in c if x in SWITCHES],
        )
    )
    rf, spy = f["cash"], f["SPY"]
    legs = spy_legs(spy)
    n_after = N_BEFORE + N_LOOKS

    # the lead's simulation, reproduced on the recorded run before it is used here
    rec = pd.read_parquet(runs_dir / "d8cba4eb/daily_returns.parquet")["returns"]
    rec_ex = (rec - rf.reindex(rec.index)).dropna().to_numpy()
    m = path_moments(rec_ex, boot_index(len(rec_ex)))
    repro = {
        str(t): {str(s): [v, pass_probability(m, s, t)] for s, v in row.items()}
        for t, row in LEAD.items()
    }

    idx = boot_index(len(f))
    table, need = {}, {}
    for c in codes + ["60/40", "SPY"]:
        r = f[c]
        s = statistics(r, rf, spy, legs)
        info = run["variants"][c]
        s |= {"turnover": info["turnover"], "cost_drag": info["cost_drag"]}
        s["gross_mean"], s["gross_at_dd10"] = (
            info["gross_mean"],
            info["gross_max"] * s["k_dd10"],
        )
        # the same scale, stopped at the factory gross limit (no variant may hold more than 1.5)
        k_cap = min(s["k_dd10"], GROSS_MAX / info["gross_max"])
        s["excess_capped"] = s["excess"] * k_cap
        s["max_dd_capped"] = float(dd_path(scaled(r, rf, k_cap)).min())
        if c + "|3x" in f:
            x = statistics(f[c + "|3x"], rf, spy, legs)
            s |= {
                f"{k}_3x": x[k] for k in ("sharpe", "excess", "max_dd", "excess_dd10")
            }
        ex = (r - rf).to_numpy()
        mom = path_moments(ex, idx)
        s["psr"] = probabilistic_sharpe_ratio(ex)
        s["dsr"] = deflated_sharpe_ratio(ex, n_after)
        s["min_sessions"] = minimum_backtest_length(s["sharpe"], n_after)
        s["passes_as_observed"] = bool(
            s["psr"] >= MIN_PSR and s["dsr"] >= MIN_DSR and s["min_sessions"] <= len(f)
        )
        s["p_pass_observed"] = pass_probability(mom, s["sharpe"], n_after)
        s["p_pass_observed_13"] = pass_probability(mom, s["sharpe"], N_BEFORE)
        s["p_pass_prior"] = pass_probability(mom, PRIOR_SHARPE, n_after)
        if c in ("T", "TS"):
            need[c] = {str(k): sharpe_for(mom, LINE, k) for k in (N_BEFORE, n_after)}
        table[c] = s
    t = pd.DataFrame(table).T
    same = {}
    for i, a in enumerate(codes):
        for b in codes[:i]:
            if float((f[a] - f[b]).abs().max()) < 1e-12 and b not in same:
                same[a] = b
                break
    t["same_curve_as"] = pd.Series(same)
    t.index.name = "variant"
    t.to_csv(OUT / "table.csv")

    # what each switch earns: 8 matched pairs; standard error from one set of resampled dates for all variants
    ex = f[codes].sub(rf, axis=0)
    boot = {}
    for c in codes:
        x = ex[c].to_numpy()
        parts = [x[p] for p in np.array_split(idx, 16)]
        boot[c] = np.concatenate(
            [p.mean(axis=1) / p.std(axis=1, ddof=1) for p in parts]
        ) * np.sqrt(TD)
    boot = pd.DataFrame(boot)
    bench = f["60/40"].to_numpy() - rf.to_numpy()
    bench = np.concatenate(
        [
            bench[p].mean(axis=1) / bench[p].std(axis=1, ddof=1)
            for p in np.array_split(idx, 16)
        ]
    )
    boot["60/40"] = bench * np.sqrt(TD)
    years = f[codes].groupby(f.index.year).apply(lambda g: (1 + g).prod() - 1)
    effects, by_year = {}, {}
    for s in SWITCHES:
        ps = pairs(s, codes)
        d = pd.DataFrame(
            [t.loc[b, :].drop("same_curve_as") for _, b in ps], index=[a for a, _ in ps]
        )
        o = t.loc[[a for a, _ in ps]]
        row = {"pairs": [f"{a} -> {b}" for a, b in ps]}
        for k in (
            "sharpe",
            "excess",
            "vol",
            "max_dd",
            "excess_dd10",
            "max_dd_vol10",
            "es5",
            "spy_dd_mean",
            "cost_drag",
        ):
            diff = (
                d[k].astype(float).to_numpy() - o[k].astype(float).to_numpy()
            ).tolist()
            row[k] = {
                "mean": float(np.mean(diff)),
                "min": min(diff),
                "max": max(diff),
                "each": diff,
            }
        b = sum(boot[y] - boot[x] for x, y in ps) / len(ps)
        row["sharpe_se"] = float(b.std(ddof=1))
        row["t"] = row["sharpe"]["mean"] / row["sharpe_se"]
        effects[s] = row
        by_year[s] = sum(years[y] - years[x] for x, y in ps) / len(ps)
    pd.DataFrame(by_year).rename_axis("year").to_csv(OUT / "switch_by_year.csv")
    years.assign(
        **{b: (1 + f[b]).groupby(f.index.year).prod() - 1 for b in ("60/40", "SPY")}
    ).rename_axis("year").to_csv(OUT / "by_year.csv")

    # the stress gate, episode by episode: on minus off over the sessions its trades can touch
    eps = []
    for e in run["stress_episodes"]:
        a, b = e["cash_from_open_of"], e["back_from_open_of"] or str(f.index[-1].date())
        row = dict(e)
        for off, on in pairs("S", codes):
            if (
                "D" not in on
            ):  # without tiers nothing else differs between the two books
                row[on] = float((f[on] - f[off]).loc[a:b].sum())
                row[on + "|3x"] = float((f[on + "|3x"] - f[off]).loc[a:b].sum())
        row["SPY"] = float((1 + f["SPY"].loc[a:b]).prod() - 1)
        eps.append(row)
    g = pd.DataFrame(eps)
    g.to_csv(OUT / "gate_episodes.csv", index=False)
    covid = (g["cash_from_open_of"] <= COVID[1]) & (
        g["back_from_open_of"].fillna("9") >= COVID[0]
    )
    credit = {}
    for c in [x for x in g.columns if x in codes or x.endswith("|3x")]:
        credit[c] = {
            "feb_mar_2020": float(g.loc[covid, c].sum()),
            "all_others": float(g.loc[~covid, c].sum()),
            "others_positive": int((g.loc[~covid, c] > 0).sum()),
            "others_n": int((~covid).sum()),
        }
    plain = "none"
    contr = pd.read_csv(
        OUT / "sleeve_contributions.csv.gz", index_col="date", parse_dates=True
    )
    stretches = {}
    for c in (
        "none",
        "T",
        "TS",
    ):  # the three worst drawdown stretches, peak to trough, loss by sleeve
        r, rows = f[c].copy(), []
        for _ in range(3):
            depth, peak, trough, back = worst_dd(r)
            part = (
                contr.loc[peak:trough, [x for x in contr if x.startswith(c + "|")]]
                .iloc[1:]
                .sum()
            )
            rows.append(
                [
                    peak,
                    trough,
                    back,
                    depth,
                    {k.split("|")[1]: float(v) for k, v in part.items()},
                ]
            )
            r.loc[peak : back or str(r.index[-1].date())] = 0.0
        stretches[c] = rows
    rank = t.loc[codes].assign(n=[0 if c == "none" else len(c) for c in codes])
    rank["key"] = rank["excess_dd10"].astype(float).round(8)
    best = rank.sort_values(["key", "n"], ascending=[False, True]).index[0]
    out = {
        "n_trials_before": N_BEFORE,
        "looks": N_LOOKS,
        "n_trials_after": n_after,
        "distinct_curves": len(codes) - len(same),
        "same_curve_as": same,
        "best": best,
        "plain": plain,
        "lead_simulation_reproduced": repro,
        "observed_sharpe_needed": {
            str(k): float(np.sqrt(TD) * _needed(len(f), k))
            for k in (1, N_BEFORE, n_after)
        },
        "pre_trial_line": LINE,
        "true_sharpe_for_line": need,
        "spy_legs": [[str(a.date()), str(b.date()), d] for a, b, d in legs],
        "pair_tests": {
            f"{b} - {a}": {
                "sharpe_diff": float(t.loc[b, "sharpe"] - t.loc[a, "sharpe"]),
                "se": float((boot[b] - boot[a]).std(ddof=1)),
            }
            for a, b in (
                ("T", "TS"),
                ("none", "TS"),
                ("none", "T"),
                ("60/40", "TS"),
                ("60/40", "T"),
                ("60/40", "none"),
            )
        },
        "worst_stretches": stretches,
        "sleeve_return_a_year": {k: float(v) for k, v in (contr.mean() * TD).items()},
        "effects": effects,
        "stress_gate_credit": credit,
    }
    (OUT / "analysis.json").write_text(json.dumps(out, indent=1) + "\n")
    pd.set_option("display.width", 250, "display.max_columns", 60)
    print(json.dumps(repro), best, same)


def _needed(n: int, k: int) -> float:
    """Smallest daily Sharpe whose minimum backtest length is n sessions (normal returns)."""
    z, lo, hi = expected_max_z(k), 0.0, 1.0
    for _ in range(80):
        mid = (lo + hi) / 2
        lo, hi = (
            (lo, mid)
            if mid * np.sqrt(n) >= z + Z95 * np.sqrt(1 + 0.5 * mid**2)
            else (mid, hi)
        )
    return hi


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs-dir", type=Path, required=True)
    main(ap.parse_args().runs_dir)
