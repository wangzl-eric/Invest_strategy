# 2026-12-13: created by researcher ml-lit-basis (owner decisions DX126, DX130, DX131; theme base-book).
"""The written pass probability of base_book_v1, worked out before any run of it.

    PYTHONPATH=. python alpha_research/research/strategies/base_book_v1/prior/prior.py collect \
        --data-dir <data of the main checkout> --g120 <results/daily.csv.gz of the G120 study>
    PYTHONPATH=. python alpha_research/research/strategies/base_book_v1/prior/prior.py read
    PYTHONPATH=. python alpha_research/research/strategies/base_book_v1/prior/prior.py write

`collect` copies the daily returns over cash of recorded runs into inputs.csv.gz. `read` needs nothing but that file
and writes prior_read.json. `write` puts the answer in prior.json beside the pool manifest. The book itself is not run:
nothing here computes a weight of it.

Two readings of one question, "would the review pass?":
  new years    every path reshuffles recorded days and moves their mean to a chosen true Sharpe, as if the years of the
               review had not been seen. This is how the lead, G121 and G124 read it.
  these years  the review would run on the years our recorded tests already cover. The book's parts have recorded
               returns there, so its result is mostly known: the parts' Sharpes, added at the book's risk shares.
"""

from __future__ import annotations

import argparse
import glob
import gzip
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Sequence, Tuple

import numpy as np
import pandas as pd
from scipy import stats

from alpha_research.backtests.stats.minimum_backtest import minimum_backtest_length
from alpha_research.backtests.stats.sharpe_tests import (
    deflated_sharpe_ratio,
    expected_max_z,
    probabilistic_sharpe_ratio,
)
from alpha_research.backtests.stats.spanning import newey_west_lags, spanning_alpha

HERE = Path(__file__).resolve().parent
INPUTS, OUT = HERE / "inputs.csv.gz", HERE / "prior_read.json"
POOL = HERE.parents[2] / "pool" / "base_book_v1"
OLD_BOOK = "d8cba4eb"  # rp_trend_book_v1, recorded 2026-11-04
SCREENS = {
    "trend_12m": "tsmom_12_1_track_a",
    "trend_averages": "ewmac_multi_track_a",
    "trend_breakout": "breakout_multi_track_a",
    "carry": "duration_carry_ts_idea049",
}
END = "2025-03-25"  # the recorded book's last day; every number of the lead, G121 and G124 stops there
TRAIN_END = "2021-12-31"  # the review's fixed split (DX43)
TD, WEEK, BLOCK, SEED = 252, 5, 21, 20261213
PARTS = ("core", "trend", "carry")
SHARES = (
    np.array([5, 1, 1]) / 7
)  # seven sleeves at equal risk: five of them are the core
TIERS = {
    "novel": (0.95, 0.95),
    "documented": (0.80, 0.80),
}  # DSR line, length level (DX131)
COUNTS = (13, 29)  # the draft's count; with the 16 variants of G120 (lead, 2026-12-13)
GRID = (0.3, 0.4, 0.45, 0.5, 0.6, 0.7)
LINE = 0.10  # DX130
PAPERS = {
    "mean": 0.50,
    "sd": 0.10,
}  # the Sharpe the proposal's sizing rule assumed (section 5), before any run
ALPHA_T = 1.96  # the review's spanning check


def sharpe(x: Any) -> float:
    return float(np.mean(x) / np.std(x, ddof=1) * np.sqrt(TD))


# ---------------------------------------------------------------------------------------------------------------------
# collect
# ---------------------------------------------------------------------------------------------------------------------


def mix_monthly_reset(spy: pd.Series, ief: pd.Series) -> pd.Series:
    """SPY 60, IEF 40, set back to those shares at each month's end."""
    parts = []
    for _, m in pd.DataFrame({"spy": spy, "ief": ief}).groupby(
        spy.index.to_period("M")
    ):
        value = 0.6 * (1 + m["spy"]).cumprod() + 0.4 * (1 + m["ief"]).cumprod()
        parts.append(value / value.shift(1).fillna(1.0) - 1.0)
    return pd.concat(parts)


def collect(data: Path, g120: Path) -> None:
    run = data / "backtest_runs" / OLD_BOOK
    book = pd.read_parquet(run / "daily_returns.parquet").iloc[:, 0]
    study = pd.read_csv(g120, index_col=0, parse_dates=True)
    cash = study["cash"]
    prices = pd.read_parquet(run / "stages" / "01_data" / "prices.parquet")
    ret = prices.ffill().pct_change(fill_method=None)
    own = [c for c in prices.columns if c not in ("BIL", "SGOV")]
    f = pd.DataFrame(
        {
            "old_book": book - cash,
            "old_book_vectorized": study["T"] - cash,  # G120's rebuild of the old book
            "core": study["V"] - cash,  # the five sleeves at a 2.1% target, no gate
            "no_gate_old_sizing": study["none"] - cash,
            "gate_new_sizing": study["TV"] - cash,
            "best_of_16": study["TS"] - cash,
            # the benchmarks of reread/reread.md and of rule A (withdrawn, DX135): total returns, no costs (2.2 bp a year on the 60/40)
            "sixty_forty": mix_monthly_reset(ret["SPY"], ret["IEF"]) - cash,
            "spy": ret["SPY"] - cash,
            "ief": ret["IEF"] - cash,
            "equal_weight": ret[own].mean(axis=1) - cash,
            "cash": cash,
        }
    )
    for name, signal in SCREENS.items():
        hits = glob.glob(
            str(
                data
                / "signal_runs"
                / signal
                / "*/stages/05_portfolio/portfolio_signal.parquet"
            )
        )
        if len(hits) != 1:
            raise SystemExit(f"{signal}: {len(hits)} saved runs, expected one")
        f[name] = pd.read_parquet(hits[0])["net"]
    f = f.loc[study.index[0] : END]
    if f.isna().any().any():
        raise SystemExit(f"missing days: {f.isna().sum().to_dict()}")
    f.index.name = "date"
    body = f.to_csv(float_format="%.9f").encode()
    INPUTS.write_bytes(gzip.compress(body, mtime=0))
    print(f"{INPUTS.name}: {len(f)} days, {INPUTS.stat().st_size / 1024:.0f} KB")


def load() -> pd.DataFrame:
    f = pd.read_csv(INPUTS, index_col=0, parse_dates=True)
    trends = f[["trend_12m", "trend_averages", "trend_breakout"]]
    f["trend"] = (trends / trends.std()).mean(axis=1)
    return f


# ---------------------------------------------------------------------------------------------------------------------
# these years: what the recorded parts add up to
# ---------------------------------------------------------------------------------------------------------------------


def risk_weights(corr: np.ndarray, shares: np.ndarray) -> np.ndarray:
    """Volatility weights that give each part its share of the risk, for a total volatility of 1."""
    x = np.ones(len(shares))
    for _ in range(5000):
        x = np.sqrt(x * shares / (corr @ x))
    return x / np.sqrt(x @ corr @ x)


def stand_in(
    f: pd.DataFrame, parts: Sequence[str], shares: np.ndarray
) -> Dict[str, Any]:
    weekly = f.groupby(np.arange(len(f)) // WEEK).sum()
    corr = weekly[list(parts)].corr().to_numpy()
    x = risk_weights(corr, shares)
    spans = {
        "all": f,
        "to_2021": f.loc[:TRAIN_END],
        "from_2022": f.loc[pd.Timestamp(TRAIN_END) + pd.Timedelta(days=1) :],
    }
    own = {k: {p: sharpe(d[p]) for p in parts} for k, d in spans.items()}
    total = {k: float(x @ np.array([v[p] for p in parts])) for k, v in own.items()}
    return {
        "parts": list(parts),
        "risk_shares": dict(zip(parts, shares.tolist())),
        "volatility_weights": dict(zip(parts, x.tolist())),
        "weekly_correlation": corr.tolist(),
        "part_sharpe": own,
        "sharpe": total,
    }


def fixed_mix(f: pd.DataFrame, s: Dict[str, Any]) -> pd.Series:
    """Daily sum of the recorded parts at fixed weights: only for t-statistics and for the shape of the days."""
    return sum(f[p] / f[p].std() * w for p, w in s["volatility_weights"].items())


def bar(years: float, n: float, dsr: float, psr: float = 0.90) -> float:
    """The measured Sharpe that clears PSR, DSR and the length check (which asks the same as DSR at its level)."""
    need = max(stats.norm.ppf(psr), expected_max_z(n) + stats.norm.ppf(dsr))
    return float(need / np.sqrt(years))


def tested_gap(a: pd.Series, b: pd.Series) -> Dict[str, float]:
    """Two builds of one design: how far apart their Sharpes are, and how much of their moves they share."""
    week = np.arange(len(a)) // WEEK
    return {
        "sharpe_gap": sharpe(a) - sharpe(b),
        "weekly_correlation": float(a.groupby(week).sum().corr(b.groupby(week).sum())),
    }


def error_of(shared: float, years: float) -> float:
    """Standard error of the gap between the Sharpes of two streams that share `shared` of their moves."""
    return float(np.sqrt(2 * (1 - shared) / years))


def these_years(f: pd.DataFrame) -> Dict[str, Any]:
    years = len(f) / TD
    late = float((f.index > TRAIN_END).sum()) / TD
    s = stand_in(f, PARTS, SHARES)
    gap = tested_gap(f["old_book"], f["old_book_vectorized"])
    # the recorded review measures the integer-share book; G120 and the screens are vectorized
    expected = s["sharpe"]["all"] + max(gap["sharpe_gap"], 0.0)
    shared = 0.90  # assumed between the sum and the real book; the one pair of builds on record shares 0.99
    error, error_late = error_of(shared, years), error_of(shared, late)
    mix = fixed_mix(f, s)
    weekly = f.groupby(np.arange(len(f)) // WEEK).sum()
    mix_w = mix.groupby(np.arange(len(f)) // WEEK).sum()
    alpha = {
        "daily": spanning_alpha(mix, {"ew": f["equal_weight"], "spy": f["spy"]})[
            "alpha_tstat"
        ],
        "weekly": spanning_alpha(
            mix_w, {"ew": weekly["equal_weight"], "spy": weekly["spy"]}
        )["alpha_tstat"],
        "daily_with_ief": spanning_alpha(
            mix, {"ew": f["equal_weight"], "spy": f["spy"], "ief": f["ief"]}
        )["alpha_tstat"],
        "core_alone_daily": spanning_alpha(
            f["core"], {"ew": f["equal_weight"], "spy": f["spy"]}
        )["alpha_tstat"],
        "old_book_daily": spanning_alpha(
            f["old_book"], {"ew": f["equal_weight"], "spy": f["spy"]}
        )["alpha_tstat"],
    }
    # the fixed-split check: Sharpe from 2022 on at least half of the Sharpe to 2021
    best_trend = max(
        ("trend_12m", "trend_averages", "trend_breakout"),
        key=lambda c: sharpe(f.loc["2022":, c]),
    )
    generous = stand_in(f, ("core", best_trend, "carry"), SHARES)

    def holds_up(v: Dict[str, float], k: float = shared) -> float:
        lead = v["from_2022"] - 0.5 * v["to_2021"]
        return float(
            stats.norm.cdf(lead / np.hypot(error_of(k, late), 0.5 * error_of(k, years)))
        )

    rows = []
    for tier, (dsr, _) in TIERS.items():
        for n in COUNTS:
            need = bar(years, n, dsr)
            luck = float(stats.norm.sf((need - expected) / error))
            trend_weight = s["volatility_weights"]["trend"]
            rest = sum(
                s["volatility_weights"][p] * s["part_sharpe"]["all"][p]
                for p in PARTS
                if p != "trend"
            )
            rows.append(
                {
                    "tier": tier,
                    "trials": n,
                    "sharpe_needed": need,
                    "p_luck_checks": luck,
                    # no higher than its hardest check; the trend sleeve gets the best rule since 2022
                    "p_at_most": min(luck, holds_up(generous["sharpe"])),
                    "p_at_most_if_shared_75": min(
                        float(stats.norm.sf((need - expected) / error_of(0.75, years))),
                        holds_up(generous["sharpe"], 0.75),
                    ),
                    "trend_sleeve_sharpe_needed": (
                        need - (expected - s["sharpe"]["all"]) - rest
                    )
                    / trend_weight,
                }
            )
    w, late_sharpe = s["volatility_weights"], s["part_sharpe"]["from_2022"]
    trend_late = 0.5 * s["sharpe"]["to_2021"] - sum(
        w[p] * late_sharpe[p] for p in ("core", "carry")
    )
    # the one standard (G121): alpha over the equal weight, SPY and IEF, against luck at 20% / trials for a documented book
    fit = spanning_alpha(
        mix, {"ew": f["equal_weight"], "spy": f["spy"], "ief": f["ief"]}
    )
    t_error = error * np.sqrt(years) / np.sqrt(1 - fit["r2"])
    t_expected = fit["alpha_tstat"] + (expected - s["sharpe"]["all"]) / error * t_error
    one = [
        {
            "tier": tier,
            "trials": n,
            "alpha_t_needed": float(stats.norm.isf(limit / n)),
            "p": float(
                stats.norm.sf((stats.norm.isf(limit / n) - t_expected) / t_error)
            ),
        }
        for tier, limit in (("novel", 0.067), ("documented", 0.20))
        for n in COUNTS
    ]
    # the changes G125 recommends on evidence grounds: carry out, TIP into the rates sleeve (five sleeves, four in the core)
    changed = stand_in(f, ("core", "trend"), np.array([4, 1]) / 5)
    return {
        "years": years,
        "years_from_2022": late,
        "stand_in": s,
        "replay_gap": gap,
        "expected_sharpe": expected,
        "error": error,
        "error_from_2022": error_late,
        "alpha_t": alpha,
        "p_2022_check": holds_up(s["sharpe"]),
        "p_2022_check_best_trend": holds_up(generous["sharpe"]),
        "best_trend_from_2022": {"rule": best_trend, "book": generous["sharpe"]},
        "chance": rows,
        "trend_sleeve_needed_from_2022": trend_late / w["trend"],
        "one_standard": {"alpha_t_expected": t_expected, "rows": one},
        "after_g125_changes": changed["sharpe"],
        "recorded": {
            k: {
                "all": sharpe(f[k]),
                "to_2021": sharpe(f.loc[:TRAIN_END, k]),
                "from_2022": sharpe(f.loc["2022":, k]),
            }
            for k in (
                "old_book",
                "best_of_16",
                "core",
                "trend",
                *SCREENS,
                "sixty_forty",
                "spy",
                "equal_weight",
                "ief",
            )
        },
        "two_changes": two_changes(f),
        "worst_months": worst_months(f, s),
    }


def two_changes(f: pd.DataFrame, paths: int = 4000) -> Dict[str, Any]:
    """The new core differs from the old book twice, no trend gate and a 2.1% volatility target: each change by itself."""
    cells = {
        "gate_old_sizing": "old_book_vectorized",
        "no_gate_old_sizing": "no_gate_old_sizing",
        "gate_new_sizing": "gate_new_sizing",
        "no_gate_new_sizing": "core",
    }
    d = f[list(cells.values())].to_numpy()
    n, rng = len(d), np.random.default_rng(SEED)
    own = dict(zip(cells, d.mean(axis=0) / d.std(axis=0, ddof=1) * np.sqrt(TD)))
    draws = []
    for _ in range(paths):
        start = rng.integers(0, n, size=n // BLOCK + 1)
        x = d[((start[:, None] + np.arange(BLOCK)) % n).ravel()[:n]]
        draws.append(x.mean(axis=0) / x.std(axis=0, ddof=1) * np.sqrt(TD))
    drawn = dict(zip(cells, np.array(draws).T))
    pairs = {
        "gate_out": ("no_gate_old_sizing", "gate_old_sizing"),
        "new_sizing": ("gate_new_sizing", "gate_old_sizing"),
        "both": ("no_gate_new_sizing", "gate_old_sizing"),
    }
    return {
        "sharpe": {k: float(v) for k, v in own.items()},
        "change": {
            k: {
                "sharpe": float(own[a] - own[b]),
                "error": float((drawn[a] - drawn[b]).std(ddof=1)),
            }
            for k, (a, b) in pairs.items()
        },
    }


def worst_months(
    f: pd.DataFrame, s: Dict[str, Any], vol: float = 0.021
) -> Dict[str, Any]:
    """Third line of rule A (withdrawn, DX135): the book's mean month over cash in the 60/40's worst tenth of months."""
    month = f.index.to_period("M")

    def monthly(x: pd.Series) -> pd.Series:
        return np.log1p(x).groupby(month).sum().pipe(np.expm1)

    mix = monthly(f["sixty_forty"] + f["cash"])
    worst = mix.nsmallest(int(round(len(mix) * 0.10))).index
    scaled = {
        p: monthly(f[p] / f[p].std() / np.sqrt(TD) * vol * w).loc[worst].mean()
        for p, w in s["volatility_weights"].items()
    }
    return {
        "months": len(worst),
        "by_part": {k: float(v) for k, v in scaled.items()},
        "book_over_cash": float(sum(scaled.values())),
        "cash": float(monthly(f["cash"]).loc[worst].mean()),
    }


# ---------------------------------------------------------------------------------------------------------------------
# new years: reshuffled days at a chosen true Sharpe
# ---------------------------------------------------------------------------------------------------------------------


def alpha_fit(y: np.ndarray, X: np.ndarray) -> Tuple[float, float]:
    """`spanning_alpha` without pandas: the daily alpha and its Newey-West standard error."""
    X = np.column_stack([np.ones(len(y)), X])
    inv = np.linalg.inv(X.T @ X)
    b = inv @ (X.T @ y)
    z = X * (y - X @ b)[:, None]
    cov = z.T @ z
    lags = newey_west_lags(len(y))
    for lag in range(1, lags + 1):
        g = z[lag:].T @ z[:-lag]
        cov += (1 - lag / (lags + 1)) * (g + g.T)
    return float(b[0]), float(np.sqrt((inv @ cov @ inv)[0, 0]))


def new_years(f: pd.DataFrame, days: pd.Series, paths: int) -> List[Dict[str, Any]]:
    """Pass rates on reshuffled 21-day blocks, drawn jointly for the book, the equal weight of its ETFs and SPY.

    `luck` is PSR, DSR and length with the repo's own functions, the lead's and G124's reading. `all` adds the alpha over
    the equal weight and SPY and the 2022 check. The cost checks are left out: they cannot bind above a Sharpe of 0.3
    (two more rounds of costs took 0.26 from the old book).
    """
    data = np.column_stack([days, f["equal_weight"], f["spy"]])
    n, sd, mean = len(data), data[:, 0].std(ddof=1), data[:, 0].mean()
    late = int((f.index > TRAIN_END).sum())
    check = spanning_alpha(days, {"ew": f["equal_weight"], "spy": f["spy"]})
    a, se = alpha_fit(data[:, 0], data[:, 1:])
    if abs(a / se - check["alpha_tstat"]) > 1e-6:
        raise SystemExit("alpha_fit does not match spanning_alpha")
    rng = np.random.default_rng(SEED)
    hits = {
        (s, t, k, c): 0
        for s in GRID
        for t in TIERS
        for k in COUNTS
        for c in ("luck", "all")
    }
    for _ in range(paths):
        start = rng.integers(0, n, size=n // BLOCK + 1)
        d = data[((start[:, None] + np.arange(BLOCK)) % n).ravel()[:n]]
        y = d[:, 0] - mean
        skew, kurt = float(stats.skew(y)), float(stats.kurtosis(y, fisher=False))
        a, se = alpha_fit(y, d[:, 1:])
        for s in GRID:
            shift = s * sd / np.sqrt(TD)
            x = y + shift
            if probabilistic_sharpe_ratio(x) < 0.90:
                continue
            first, last = sharpe(x[:-late]), sharpe(x[-late:])
            rest = (a + shift) / se >= ALPHA_T and not (
                first > 0 and last / first < 0.5
            )
            for k in COUNTS:
                dsr = deflated_sharpe_ratio(x, n_trials=k)
                for tier, (level, length) in TIERS.items():
                    if dsr >= level and n >= minimum_backtest_length(
                        sharpe(x), k, skew, kurt, length
                    ):
                        hits[(s, tier, k, "luck")] += 1
                        hits[(s, tier, k, "all")] += bool(rest)
    return [
        {
            "true_sharpe": s,
            "tier": t,
            "trials": k,
            "luck": hits[(s, t, k, "luck")] / paths,
            "all": hits[(s, t, k, "all")] / paths,
        }
        for s in GRID
        for t in TIERS
        for k in COUNTS
    ]


def averaged(
    rows: List[Dict[str, Any]], mean: float, sd: float
) -> List[Dict[str, Any]]:
    """The pass rate averaged over a prior for the true Sharpe, straight lines between the grid's points."""
    draws = np.random.default_rng(SEED).normal(mean, sd, 20000)
    out = []
    for tier in TIERS:
        for k in COUNTS:
            mine = [r for r in rows if (r["tier"], r["trials"]) == (tier, k)]
            out.append(
                {"tier": tier, "trials": k}
                | {
                    c: float(np.interp(draws, GRID, [r[c] for r in mine]).mean())
                    for c in ("luck", "all")
                }
            )
    return out


# ---------------------------------------------------------------------------------------------------------------------
# what could change the answer: years no variant of this book has been tried on. Nobody here has read a stock or a
# Treasury return before 1993 (23 years, 1970 to 1992). 1993 to 2005 is partly used: three screens and the tail-hedge
# studies read SPY from 1993, country ETFs were read from 1996 and Treasury ETFs from 2002. Crude was read from 1985.
# ---------------------------------------------------------------------------------------------------------------------


def older_years(expected: float, seen: float, extra: float) -> Dict[str, Any]:
    """PSR, DSR and length on `extra` older years, alone and pooled with the years already seen."""
    rows = []
    for true in (0.3, 0.4, 0.5):
        row: Dict[str, Any] = {"true_sharpe": true}
        for n in (1, 29):
            row[f"alone_{n}"] = float(
                stats.norm.sf((bar(extra, n, 0.80) - true) * np.sqrt(extra))
            )
        total = seen + extra
        need = (bar(total, 29, 0.80) * total - expected * seen) / extra
        row["pooled_29"] = float(stats.norm.sf((need - true) * np.sqrt(extra)))
        rows.append(row)
    return {
        "extra_years": extra,
        "bars": {
            "alone_1": bar(extra, 1, 0.80),
            "alone_29": bar(extra, 29, 0.80),
            "pooled_29": bar(seen + extra, 29, 0.80),
        },
        "rows": rows,
    }


def read(paths: int) -> None:
    f = load()
    now = these_years(f)
    old_days = new_years(f, f["old_book"], paths)
    book_days = new_years(f, fixed_mix(f, now["stand_in"]), paths)
    result = {
        "strategy_id": "base_book_v1",
        "kind": "re-read of saved returns; base_book_v1 itself has not been run",
        "made_on": "2026-12-13",
        "window": {
            "from": str(f.index[0].date()),
            "to": str(f.index[-1].date()),
            "sessions": len(f),
        },
        "line": LINE,
        "these_years": now,
        "new_years": {
            "paths": paths,
            "block": BLOCK,
            "old_book_days": old_days,
            "stand_in_days": book_days,
            "papers_true_sharpe": PAPERS,
            "averaged_stand_in_days": averaged(book_days, **PAPERS),
        },
        "older_years": older_years(now["expected_sharpe"], now["years"], 35.0),
        "untouched_years": older_years(now["expected_sharpe"], now["years"], 23.0),
    }
    OUT.write_text(json.dumps(result, indent=1) + "\n")
    print(f"{OUT.name} written")


def write() -> None:
    """prior.json beside the pool manifest (`lead prior` writes one for a signal or a condition, not yet for a book)."""
    from alpha_research.backtests.strategies.manifest import load_manifest
    from alpha_research.review.ledger import manifest_spec_hash

    manifest = load_manifest(POOL / "manifest.yaml")
    d = json.loads(OUT.read_text())
    now, new = d["these_years"], d["new_years"]
    ask = {(r["tier"], r["trials"]): r for r in now["chance"]}
    mine = ask[manifest.evidence_tier, manifest.n_trials]
    root = HERE.parents[4]
    prior = {
        "schema_version": 1,
        "spec_path": str((POOL / "manifest.yaml").relative_to(root)),
        "spec_kind": "pool_manifest",
        "spec_id": manifest.strategy_id,
        "spec_hash": manifest_spec_hash(manifest),
        "test": "formal review",
        "gate_rules": manifest.gate_rules,
        "evidence_tier": manifest.evidence_tier,
        "n_trials": manifest.n_trials,
        "expected_sharpe": round(now["expected_sharpe"], 3),
        "expected_sharpe_error": round(now["error"], 3),
        "sharpe_needed": round(mine["sharpe_needed"], 3),
        "pass_probability": round(mine["p_at_most"], 4),
        "line": LINE,
        "run": mine["p_at_most"] >= LINE,
        "source": "manual",
        "method": (
            "The review reads years our recorded tests already cover. The recorded Sharpes of the book's parts (five "
            "asset-class sleeves without the gate, the mean of three trend screens, the duration-carry screen), added at "
            "risk shares 5:1:1, give the Sharpe the review should measure; the chance is how often that clears the "
            "hardest check, given the error of standing in for the book. An upper bound: the alpha and cost checks are "
            "not multiplied in. Calculation: proposal section 8 and prior_read.json."
        ),
        "other_readings": {
            "documented_tier_at_most": {
                f"n_trials_{n}": round(ask["documented", n]["p_at_most"], 4)
                for n in COUNTS
            },
            "one_standard_g121": {
                f"{r['tier']}_{r['trials']}": round(r["p"], 4)
                for r in now["one_standard"]["rows"]
            },
            "if_the_years_were_new": {
                "true_sharpe": f"{PAPERS['mean']:.2f} give or take {PAPERS['sd']:.2f}",
                **{
                    f"{r['tier']}_{r['trials']}": round(r["all"], 3)
                    for r in new["averaged_stand_in_days"]
                },
            },
        },
        "calculation": str(OUT.relative_to(root)),
        "written_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "written_by": "researcher ml-lit-basis",
    }
    path = POOL / "prior.json"
    path.write_text(json.dumps(prior, indent=2) + "\n")
    print(
        f"{path.relative_to(root)}: {prior['pass_probability']:.2%} against {LINE:.0%}"
    )


def main(argv: Sequence[str] | None = None) -> None:
    p = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    sub = p.add_subparsers(dest="step", required=True)
    c = sub.add_parser("collect")
    c.add_argument("--data-dir", type=Path, required=True)
    c.add_argument("--g120", type=Path, required=True)
    r = sub.add_parser("read")
    r.add_argument("--paths", type=int, default=10000)
    sub.add_parser("write")
    a = p.parse_args(argv)
    if a.step == "collect":
        collect(a.data_dir, a.g120)
    elif a.step == "read":
        read(a.paths)
    else:
        write()


if __name__ == "__main__":
    main()
