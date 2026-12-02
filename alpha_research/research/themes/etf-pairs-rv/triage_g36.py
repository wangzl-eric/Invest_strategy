# 2026-12-03: created by Claude (researcher etf-pairs-rv, plan goal G36): the triage's measurement script.
"""G36 triage of theme etf-pairs-rv: discovery moments and the hand power read on synthetic paths.

Part (b), discovery moments: annual volatility, the volatility ratio and the daily return correlation of
each discovery pair, from ``tr_index`` (total return, never ``close``) to 2025-09-30, plus a count of
split days in those inputs (a session where the close-to-close return and the ``tr_index`` return differ
by more than 20%; zero expected on ``tr_index``, review F14). No drift, half-life, variance ratio, ADF,
Hurst or autocorrelation is read, and no held-back leg (HYG, BKLN, GDX, GDXJ) is loaded.

Part (c), power read: the held-back pairs HYG-BKLN and GDX-GDXJ are simulated from named priors only
(volatility, correlation, excess drift, launch dates), the cheap-leg switch is scored, and the screen's
own battery (``alpha_research.signals.evaluate.evaluate``) and pass conditions
(``alpha_research.signals.screen.screen_checks``, rule set 2) judge each path. Each bar is in its own unit
(review F9): the joint spanning alpha t against 1.645, the BH p of the undemeaned IC at the honest n
against 0.067, the non-overlap t against 1.282 and the IC half-life against 22 sessions. The headline is
the joint pass rate of all four. The IC bars carry the legs' drift (review F10), which comes from the
named prior. Path model per pair, daily: r_X = beta_X m + e_X + mu_X with m a shared factor; the spread's
idiosyncratic part holds an Ornstein-Uhlenbeck component of half-life H whose share omega of the
idiosyncratic variance is set so that the cheap-leg score's one-month IC on the legs' relative return
equals the prior (calibrated on one long path). The score holds the leg below its 126-session trailing
mean of log(tr_A / tr_B).

    PYTHONPATH=. DATA_LAKE_ROOT=<lake> python alpha_research/research/themes/etf-pairs-rv/triage_g36.py
        [--part moments|power|all] [--sims 100]
"""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import numpy as np
import pandas as pd

CLOCK = "2025-09-30"
OUT = Path(__file__).with_name("triage_g36_output.json")
FIG = Path(__file__).with_name("figures")
ANN = 252
LOOKBACK = 126
H_SPREAD = 21
REBALANCE = 22

DISCOVERY_PAIRS = [
    ("IEI", "IEF"),
    ("TLT", "ZROZ"),
    ("AGG", "IEF"),
    ("IWN", "IWO"),
    ("IWD", "IWN"),
    ("SPY", "RSP"),
    ("SPY", "IJH"),
    ("IJH", "IWM"),
    ("SPY", "QUAL"),
    ("SPY", "USMV"),
    ("SPY", "MTUM"),
    ("SPY", "SCHD"),
    ("EWG", "EWQ"),
    ("EWI", "EWP"),
    ("EWU", "EWL"),
    ("EWC", "EWA"),
    ("GLD", "SLV"),
    ("PPLT", "PALL"),
]
HELD_BACK = {"HYG", "BKLN", "GDX", "GDXJ"}

# Named priors for the held-back legs (annual, excess of cash). Never read from the lake.
#   volatility and correlation: long-run figures from issuer fact sheets and index histories, from memory,
#   unverified; excess drift: HY credit premium net of defaults about 2-3% a year (Ilmanen 2011, Expected
#   Returns, ch. 10, from memory, unverified), loans about 1-2% after the 0.65% fee; gold miners have
#   lagged gold over 2006-2025 with near-zero excess return, juniors below the majors (unverified).
PAIRS = (
    "credit",
    "miner",
)  # G37 (review theme_stop-6 F1): credit alone is the clean held-back pair
PRIORS = {
    "credit": {
        "legs": ("HYG", "BKLN"),
        "start": ("2007-04-11", "2011-03-03"),  # issuer launch dates, unverified
        "vol": (0.085, 0.060),
        "corr": 0.60,
        "mu": (0.025, 0.015),
    },
    "miner": {
        "legs": ("GDX", "GDXJ"),
        "start": ("2006-05-22", "2009-11-10"),
        "vol": (0.38, 0.46),
        "corr": 0.92,
        "mu": (0.0, -0.02),
    },
}
SIM_START, RF = "2009-11-10", 0.015


def discovery_moments() -> dict:
    from alpha_research.signals.bundle import load_bundle
    from alpha_research.signals.spec import SignalInput

    legs = sorted({x for p in DISCOVERY_PAIRS for x in p})
    assert not HELD_BACK & set(legs)
    b = load_bundle(
        [SignalInput(kind="etf_bars", ids=legs)],
        research_clock=CLOCK,
        start="1990-01-01",
    )
    tr, close = b.etf("tr_index")[legs], b.etf("close")[legs]
    r = np.log(tr).diff()
    split_days = int(((close.pct_change() - tr.pct_change()).abs() > 0.20).sum().sum())
    split_tr = int((r.abs() > np.log(1.5)).sum().sum())
    rows = {}
    for a, c in DISCOVERY_PAIRS:
        both = r[[a, c]].dropna()
        va, vc = both.std() * np.sqrt(ANN)
        rows[f"{a}-{c}"] = {
            "first_date": str(both.index[0].date()),
            "years": round(len(both) / ANN, 1),
            "vol": [round(float(va), 3), round(float(vc), 3)],
            "vol_ratio": round(float(max(va, vc) / min(va, vc)), 2),
            "corr": round(float(both.corr().iloc[0, 1]), 3),
            "spread_vol": round(float((both[a] - both[c]).std() * np.sqrt(ANN)), 3),
        }
    return {
        "source": "yfinance etf_bars tr_index, to " + CLOCK,
        "split_days_close_vs_tr_over_20pct": split_days,
        "tr_index_log_moves_over_50pct": split_tr,
        "pairs": rows,
    }


# ----------------------------------------------------------------------------------------------- paths
def pair_returns(rng, n: int, p: dict, h: float, omega: float):
    """Daily excess log returns of one pair (n x 2) from the named prior."""
    sa, sb = np.array(p["vol"]) / np.sqrt(ANN)
    c = p["corr"]
    m = rng.standard_normal(n)
    va, vb = sa**2 * (1 - c), sb**2 * (1 - c)  # idiosyncratic variances
    phi = 0.5 ** (1.0 / h)
    v_ou = omega * (va + vb)  # variance of the OU part's daily change (approx.)
    # OU level with stationary variance s2 has daily-change variance 2 s2 (1 - phi)
    s2 = v_ou / (2 * (1 - phi))
    eps = rng.standard_normal(n) * np.sqrt(s2 * (1 - phi**2))
    o = np.zeros(n)
    o[0] = rng.standard_normal() * np.sqrt(s2)
    for t in range(1, n):
        o[t] = phi * o[t - 1] + eps[t]
    do = np.diff(o, prepend=o[0])
    wa, wb = sa / (sa + sb), sb / (sa + sb)
    ra_id = (
        np.sqrt(max(va - (wa**2) * v_ou, 1e-12)) * rng.standard_normal(n) + wa * do
    )
    rb_id = (
        np.sqrt(max(vb - (wb**2) * v_ou, 1e-12)) * rng.standard_normal(n) - wb * do
    )
    mu = np.array(p["mu"]) / ANN
    ra = sa * np.sqrt(c) * m + ra_id + mu[0] - 0.5 * sa**2
    rb = sb * np.sqrt(c) * m + rb_id + mu[1] - 0.5 * sb**2
    return np.column_stack([ra, rb])


def switch_scores(tr: pd.DataFrame, a: str, b: str) -> pd.DataFrame:
    s = np.log(tr[a] / tr[b])
    dev = s - s.rolling(LOOKBACK, min_periods=LOOKBACK).mean()
    hold_a = (dev < 0).astype(float).where(dev.notna())
    return pd.DataFrame({a: hold_a, b: 1.0 - hold_a})


def spread_ic(rng, p: dict, h: float, omega: float, n: int = 252 * 200) -> float:
    """One-month IC of the cheap-leg score (+1 hold A, -1 hold B) on the relative return A - B."""
    r = pair_returns(rng, n, p, h, omega)
    s = pd.Series(np.cumsum(r[:, 0] - r[:, 1]))
    dev = s - s.rolling(LOOKBACK).mean()
    x = -np.sign(dev)
    fwd = s.shift(-H_SPREAD) - s
    ok = x.notna() & fwd.notna()
    return float(np.corrcoef(x[ok], fwd[ok])[0, 1])


def mean_spread_ic(p: dict, h: float, omega: float, seeds=(7, 8, 9)) -> float:
    """The one-month spread IC averaged over three 600-year paths (common random numbers)."""
    return float(
        np.mean(
            [
                spread_ic(np.random.default_rng(s), p, h, omega, n=252 * 600)
                for s in seeds
            ]
        )
    )


def calibrate(p: dict, h: float, target: float) -> float:
    lo, hi = 0.0, 0.95
    if target <= 0:
        return 0.0
    for _ in range(10):
        mid = 0.5 * (lo + hi)
        if mean_spread_ic(p, h, mid) < target:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


def make_manifest():
    from alpha_research.signals.spec import SignalManifest

    legs = [x for k in PAIRS for x in PRIORS[k]["legs"]]
    return SignalManifest(
        signal_id="g36_synthetic_switch",
        family="mean_reversion",
        scope="time_series",
        kind="direction",
        primary_horizon=21,
        rebalance_days=REBALANCE,
        signal_fn="synthetic",
        inputs=[{"kind": "etf_bars", "ids": legs}],
        target_universe=legs,
        gate_rules=2,
    )


def one_path(seed: int, h: float, omegas: dict, manifest, n_honest=(1, 3)) -> dict:
    from alpha_research.signals.bundle import SignalBundle
    from alpha_research.signals.evaluate import evaluate
    from alpha_research.signals.screen import screen_checks

    rng = np.random.default_rng(seed)
    idx = pd.bdate_range(SIM_START, CLOCK)
    n = len(idx)
    rf_d = RF / ANN
    cols, scores = {}, []
    shared = (
        rng.standard_normal(n) * 0.2
    )  # weak link between the two pairs (prior corr about 0.2)
    for k in PAIRS:
        p = PRIORS[k]
        r = pair_returns(rng, n, p, h, omegas[k])
        r = r + shared[:, None] * np.array(p["vol"]) / np.sqrt(ANN) * 0.5
        tr = pd.DataFrame(
            np.exp(np.cumsum(r + rf_d, axis=0)), index=idx, columns=p["legs"]
        )
        for leg, start in zip(p["legs"], p["start"]):
            tr.loc[tr.index < pd.Timestamp(start), leg] = np.nan
        later = max(pd.Timestamp(s) for s in p["start"])
        tr.loc[tr.index < later] = np.nan  # each pair counted from its later leg
        cols.update(tr.to_dict("series"))
        scores.append(switch_scores(tr, *p["legs"]))
    tr = pd.DataFrame(cols)
    fred = pd.DataFrame({"DTB3": pd.Series(RF * 100, index=idx[::5])})
    bundle = SignalBundle(
        research_clock=pd.Timestamp(CLOCK),
        data={
            "etf_bars": {"open": tr, "close": tr, "tr_index": tr},
            "fred": {"value": fred},
        },
    )
    sc = pd.concat(scores, axis=1)
    res = evaluate(manifest, bundle, sc)
    prim = res["primary"]
    pv = prim.get("p_one_sided")
    out = {
        "ic": prim.get("mean"),
        "p": pv,
        "t_nonoverlap": prim.get("tstat_nonoverlap"),
        "half_life": res["decay"]["half_life_days"],
        "span_t": (res.get("spanning_vs_baselines") or {}).get("alpha_tstat"),
    }
    for nh in n_honest:
        fdr = {"available": pv is not None, "bh_adjusted_p": min(1.0, (pv or 1.0) * nh)}
        ch = screen_checks(manifest, res, fdr)
        out[f"n{nh}"] = {k: bool(v["passed"]) for k, v in ch.items()}
        out[f"n{nh}"]["all"] = all(v["passed"] for v in ch.values())
    # time share of the higher-drift leg, per pair
    q = {}
    for k in PAIRS:
        a, b = PRIORS[k]["legs"]
        hi = a if PRIORS[k]["mu"][0] >= PRIORS[k]["mu"][1] else b
        q[k] = float(sc[hi].dropna().mean())
    out["q_high_drift"] = q
    return out


def power(sims: int, ics=(0.0, 0.03, 0.06)) -> dict:
    manifest = make_manifest()
    settings = []
    for h in (22, 63, 126):
        for ic in ics:
            settings.append((h, ic))
    result = {"settings": {}}
    for h, ic in settings:
        om = {k: calibrate(PRIORS[k], h, ic) for k in PAIRS}
        rows, t0 = [], time.time()
        for s in range(sims):
            rows.append(one_path(1000 + s, h, om, manifest))
        agg = {
            "omega": {k: round(v, 4) for k, v in om.items()},
            "spread_ic_achieved": {
                k: round(mean_spread_ic(PRIORS[k], h, v), 4) for k, v in om.items()
            },
            "sims": sims,
        }
        for key in ("n1", "n3"):
            for bar in ("fdr", "baselines", "half_life", "nonoverlap", "all"):
                agg[f"{key}_{bar}"] = round(
                    float(np.mean([r[key][bar] for r in rows])), 3
                )
        agg["span_only"] = agg.pop("n1_baselines")
        agg.pop("n3_baselines")
        agg["nonoverlap"] = agg.pop("n1_nonoverlap")
        agg.pop("n3_nonoverlap")
        agg["half_life"] = agg.pop("n1_half_life")
        agg.pop("n3_half_life")
        for f in ("ic", "span_t", "t_nonoverlap"):
            v = np.array([r[f] for r in rows if r[f] is not None], float)
            agg[f"{f}_mean_sd"] = [round(float(v.mean()), 4), round(float(v.std()), 4)]
        hl = [r["half_life"] for r in rows]
        agg["half_life_none_share"] = round(float(np.mean([x is None for x in hl])), 3)
        agg["q_high_drift"] = {
            k: round(float(np.mean([r["q_high_drift"][k] for r in rows])), 3)
            for k in PAIRS
        }
        agg["seconds"] = round(time.time() - t0, 1)
        result["settings"][f"H{h}_ic{ic:.2f}"] = agg
        print(f"H{h} ic{ic:.2f}", agg, flush=True)
    return result


def figures() -> None:
    """G37: three figures from synthetic results and discovery moments only (no score paired with returns)."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    out = json.loads(OUT.read_text())
    FIG.mkdir(exist_ok=True)
    # 1. joint pass rate against the spread IC, both pair sets
    fig, ax = plt.subplots(figsize=(7, 4.2))
    for key, style, lab in (
        ("power", "--o", "two pairs (G36)"),
        ("power_credit_only", "-s", "HYG-BKLN only (G37)"),
    ):
        st = out.get(key, {}).get("settings", {})
        for h, c in ((22, "C0"), (63, "C1"), (126, "C2")):
            pts = sorted(
                (np.mean(list(v["spread_ic_achieved"].values())), v["n1_all"])
                for k, v in st.items()
                if k.startswith(f"H{h}_")
            )
            if pts:
                ax.plot(*zip(*pts), style, color=c, label=f"{lab}, half-life {h}")
    ax.axhline(0.20, color="k", lw=0.8)
    ax.axhline(0.05, color="grey", lw=0.8, ls=":")
    ax.axvspan(0.0, 0.06, color="grey", alpha=0.12, label="prior IC range")
    ax.set_xlabel("spread IC on the synthetic paths")
    ax.set_ylabel("joint pass rate, n 1")
    ax.set_title("Screen-form power on the held-back side")
    ax.legend(fontsize=7)
    fig.tight_layout()
    fig.savefig(FIG / "power_curve.png", dpi=120)
    plt.close(fig)
    # 2. bar pass rates on null paths (drift reaches the IC bars, not the spanning bar)
    fig, ax = plt.subplots(figsize=(7, 3.6))
    bars = ("n1_fdr", "span_only", "nonoverlap", "half_life", "n1_all")
    names = ("BH", "spanning", "non-overlap", "half-life", "all four")
    w = 0.13
    i = 0
    for key, lab in (("power", "two pairs"), ("power_credit_only", "HYG-BKLN")):
        st = out.get(key, {}).get("settings", {})
        for h in (22, 63, 126):
            v = st.get(f"H{h}_ic0.00")
            if v:
                ax.bar(
                    np.arange(len(bars)) + (i - 2.5) * w,
                    [v[b] for b in bars],
                    w,
                    label=f"{lab}, H{h}",
                )
                i += 1
    ax.axhline(0.05, color="k", lw=0.8, ls=":")
    ax.set_xticks(range(len(bars)), names)
    ax.set_ylabel("pass rate with no effect")
    ax.set_title("Null paths: the drift in the priors lifts the IC bars")
    ax.legend(fontsize=7, ncol=2)
    fig.tight_layout()
    fig.savefig(FIG / "null_bars.png", dpi=120)
    plt.close(fig)
    # 3. discovery moments: vol ratio and correlation of the discovery pairs
    dm = out["discovery_moments"]
    rows = dm["pairs"] if isinstance(dm, dict) and "pairs" in dm else dm
    fig, ax = plt.subplots(figsize=(7, 4.2))
    for name, r in (
        rows.items() if isinstance(rows, dict) else ((r["pair"], r) for r in rows)
    ):
        ax.scatter(r["corr"], r["vol_ratio"], s=18)
        ax.annotate(name, (r["corr"], r["vol_ratio"]), fontsize=6)
    ax.axhline(2.0, color="k", lw=0.8)
    ax.set_xlabel("daily return correlation (tr_index, to 2025-09-30)")
    ax.set_ylabel("volatility ratio")
    ax.set_title("Discovery pairs: all inside the vol-ratio bound of 2")
    fig.tight_layout()
    fig.savefig(FIG / "discovery_pairs.png", dpi=120)
    plt.close(fig)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "--part", default="all", choices=["moments", "power", "all", "figures"]
    )
    ap.add_argument("--sims", type=int, default=100)
    ap.add_argument(
        "--pairs",
        default="credit,miner",
        help="G37: credit alone is the clean held-back side",
    )
    ap.add_argument("--ics", default="0,0.03,0.06")
    args = ap.parse_args()
    global PAIRS
    PAIRS = tuple(args.pairs.split(","))
    if args.part == "figures":
        figures()
        return
    out = json.loads(OUT.read_text()) if OUT.exists() else {}
    out["clock"] = CLOCK
    if args.part in ("moments", "all"):
        out["discovery_moments"] = discovery_moments()
    if args.part in ("power", "all"):
        out["priors_held_back"] = PRIORS
        key = (
            "power"
            if PAIRS == ("credit", "miner")
            else "power_" + "_".join(PAIRS) + "_only"
        )
        out[key] = power(args.sims, tuple(float(x) for x in args.ics.split(",")))
    OUT.write_text(json.dumps(out, indent=1, default=str) + "\n")


if __name__ == "__main__":
    main()
