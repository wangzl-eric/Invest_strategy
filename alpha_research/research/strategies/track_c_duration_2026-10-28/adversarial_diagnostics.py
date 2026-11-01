# 2026-11-01: created by Claude (Track C session) — diagnostics behind proposal.md; reads only, records no trial.
"""Attack the IDEA-049 quick-screen PASS: every number in proposal.md comes from here.

    PYTHONPATH=. python alpha_research/research/strategies/track_c_duration_2026-10-28/adversarial_diagnostics.py

The clock is pinned at the spec's own research clock, so nothing inside the embargo is
loaded. These are diagnostics of the one screened spec: they write no ledger row and
change no verdict.
"""

import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy import stats

from alpha_research.signals import evaluate as E
from alpha_research.signals.bundle import bundle_for
from alpha_research.signals.library.rates import duration_carry_rolldown
from alpha_research.signals.registry import compute_scores
from alpha_research.signals.spec import load_signal_manifest

CLOCK = "2025-04-28"
SPEC = "alpha_research/research/signals/duration_carry_ts_idea049/signal.yaml"
H, REBALANCE, COST = 63, 21, 5e-4
ERAS = [
    ("2003", "2005"),
    ("2006", "2008"),
    ("2009", "2012"),
    ("2013", "2016"),
    ("2017", "2020"),
    ("2021", "2025"),
]
BOOK_ERAS = [("2003", "2012"), ("2013", "2020"), ("2021", "2025")]


def nw(x: pd.Series, label: str) -> None:
    r = E.hac_mean_test(x, H)
    print(f"{label:28s} mean {r['mean']:+.3f}  NW t {r['tstat']:+.2f}  n {r['n_obs']}")


def net_book(weights: pd.DataFrame, excess: pd.DataFrame) -> pd.Series:
    """Net excess returns of ``weights``, refreshed every REBALANCE sessions."""
    w = E.held(weights.reindex(excess.index).fillna(0.0), REBALANCE)
    return (w.shift(1) * excess).sum(axis=1) - w.diff().abs().sum(axis=1) * COST


def sharpe(r: pd.Series) -> float:
    return float(r.mean() / r.std() * np.sqrt(252))


def alpha(y: pd.Series, x: pd.Series) -> tuple[float, float, float]:
    frame = pd.concat([y, x], axis=1).dropna()
    fit = sm.OLS(frame.iloc[:, 0], sm.add_constant(frame.iloc[:, 1])).fit(
        cov_type="HAC", cov_kwds={"maxlags": REBALANCE}
    )
    return fit.params.iloc[0] * 252, fit.tvalues.iloc[0], fit.params.iloc[1]


def main() -> None:
    manifest = load_signal_manifest(SPEC)
    bundle = bundle_for(manifest, research_clock=CLOCK)
    universe = manifest.target_universe
    scores = compute_scores(manifest, bundle)

    adj = E.adjusted_open(bundle, universe)
    rf = E.risk_free_daily(bundle, adj.index)
    fwd = E.forward_excess_returns(adj, rf, H)
    always_long = scores.notna().astype(float).where(scores.notna())
    ic = E.daily_ic(scores, fwd, "time_series")
    ew = E.daily_ic(always_long, fwd, "time_series").reindex(ic.index)
    gap = (ic["ic"] - ew["ic"]).dropna()

    print("== timing or drift (63d)")
    nw(ic["ic"], "IC")
    nw(ew["ic"], "EW (always long) IC")
    nw(ic["rank_ic"], "rank IC (drift removed)")
    nw(gap, "IC minus EW IC")
    print("\n== the 2021 break")
    for label, a, b in (
        ("pre-2021", None, "2020-12-31"),
        ("2021 on", "2021-01-01", None),
    ):
        nw(ic["ic"].loc[a:b], f"IC {label}")
        nw(ic["rank_ic"].loc[a:b], f"rank IC {label}")
        nw(gap.loc[a:b], f"gap over EW {label}")
    print("\n== eras (IC / EW IC / rank IC)")
    for a, b in ERAS:
        i = ic.loc[a:b]
        print(
            f"{a}-{b}: {i['ic'].mean():+.3f} {ew.loc[a:b, 'ic'].mean():+.3f} {i['rank_ic'].mean():+.3f}"
        )
    print("\n== gap over EW, dropping the year that helps most")
    full = gap.mean()
    loo = pd.Series(
        {y: gap[gap.index.year != y].mean() for y in sorted(set(gap.index.year))}
    )
    print(f"all {full:.3f}; worst {loo.nsmallest(3).round(3).to_dict()}")
    print("\n== per ETF: timing correlation (demeaned), share of days score > 0")
    for c in universe:
        pair = pd.concat([scores[c], fwd[c]], axis=1, keys=["s", "f"]).dropna()
        share = (scores[c].dropna() > 0).mean()
        print(
            f"{c:5s} corr {pair['s'].corr(pair['f']):+.3f}  score>0 {share:.0%}  from {pair.index[0].date()}"
        )
    monthly = scores["IEF"].dropna().resample("M").last()
    rho = monthly.autocorr(1)
    print(
        f"\nIEF score: {len(monthly)} months, {(np.sign(monthly).diff().fillna(0) != 0).sum()} sign changes, "
    )
    print(
        f"monthly autocorrelation {rho:.3f}, half-life {np.log(0.5) / np.log(rho):.0f} months"
    )

    print("\n== books, net of 5bp, excess of the bill rate, Sharpe (ann. return)")
    excess = (
        E.open_to_open_returns(adj)
        .reindex(columns=universe)
        .sub(rf.reindex(adj.index).fillna(0.0), axis=0)
    )
    ief = pd.DataFrame(0.0, index=excess.index, columns=universe)
    ief["IEF"] = 1.0
    long_flat_w = E.positions(
        (scores > 0).astype(float).where(scores.notna()), "time_series"
    )
    signal_w = E.positions(scores, "time_series")
    books = {
        "signal (shorts ETFs)": net_book(signal_w, excess),
        "long_flat (tradable)": net_book(long_flat_w, excess),
        "equal weight": net_book(E.positions(always_long, "time_series"), excess),
        "IEF buy and hold": net_book(ief, excess),
    }
    books = {k: v.loc["2003-02-01":] for k, v in books.items()}
    for k, r in books.items():
        parts = "  ".join(
            f"{a[2:]}-{b[2:]} {sharpe(r.loc[a:b]):+.2f}" for a, b in BOOK_ERAS
        )
        print(f"{k:22s} {sharpe(r):.3f} ({r.mean() * 252:+.1%})  {parts}")
    print(
        f"signal book net short a bucket on {(signal_w < 0).any(axis=1).mean():.0%} of days"
    )
    print(
        f"long_flat fully flat on {(long_flat_w.abs().sum(axis=1) == 0).mean():.0%} of days"
    )
    lf = books["long_flat (tradable)"]
    for name in ("IEF buy and hold", "equal weight"):
        a, t, beta = alpha(lf, books[name])
        print(f"long_flat vs {name}: alpha {a:+.2%}/yr, t {t:.2f}, beta {beta:.2f}")
    sr, n = lf.mean() / lf.std(), len(lf)
    skew, kurt = stats.skew(lf), stats.kurtosis(lf, fisher=False)
    psr = stats.norm.cdf(
        sr * np.sqrt(n - 1) / np.sqrt(1 - skew * sr + (kurt - 1) / 4 * sr**2)
    )
    print(f"long_flat PSR(0) {psr:.3f} (skew {skew:.2f}, kurtosis {kurt:.1f})")

    print("\n== sensitivity (IC, EW IC, rank IC)")

    def again(label: str, start=None, scale=1.0) -> None:
        etfs = {k: [v[0], v[1] * scale] for k, v in manifest.params["etfs"].items()}
        s = duration_carry_rolldown(bundle, {**manifest.params, "etfs": etfs}).loc[
            start:
        ]
        j = E.daily_ic(s, fwd, "time_series")
        k = E.daily_ic(always_long.reindex(s.index), fwd, "time_series")
        print(
            f"{label:24s} {j['ic'].mean():.3f} {k['ic'].mean():.3f} {j['rank_ic'].mean():.3f}"
        )

    again("start 2006-03 (DGS30)", start="2006-03-01")
    again("start 2010-06 (ZQ window)", start="2010-06-01")
    again("durations -20%", scale=0.8)
    again("durations +20%", scale=1.2)


if __name__ == "__main__":
    main()
