"""Evidence for the one-standard proposal (G121, owner decision DX126).

Reads saved files only: the two ledgers (read-only), the saved runs, and the returns of the
simulated studies UP-8, UP-26 and UP-29. It runs no screen, condition test or review, writes
nothing into a run folder or a ledger, and changes no gate.

    PYTHONPATH=. python scripts/g121_one_standard.py evidence   # docs/calibration/G121_one_standard.{json,md}
    PYTHONPATH=. python scripts/g121_one_standard.py render     # the tables again, from the saved numbers

The charts come from ``scripts/g121_one_standard_page.py``.

Every statistic that a saved run already holds is rebuilt first and must match it (``_must``);
a mismatch stops the script.

The proposed standard, judged here on simulated and recorded returns:

    luck    p of the declared claim, against the simple alternative, times the trials counted <= 6.7%
    adds    net alpha over the simple alternative, HAC t >= 1.645
    costs   still ahead of the alternative at twice the cost
    losses  max drawdown at the alternative's volatility no deeper than 1.25 times the alternative's
"""

from __future__ import annotations

import argparse
import glob
import json
import sqlite3
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

import numpy as np
import pandas as pd
import yaml
from scipy import stats
from scipy.integrate import quad

from alpha_research.backtests.stats.multiple_testing import fdr_correction
from alpha_research.backtests.stats.sharpe_tests import (
    expected_max_z,
    probabilistic_sharpe_ratio,
)
from alpha_research.backtests.stats.spanning import newey_west_lags, spanning_alpha
from core.paths import repo_root, shared_path

OUT = repo_root() / "docs" / "calibration" / "G121_one_standard"
TD = 252
P_MAX = 0.067  # quick_screen.bh_adjusted_p_max
P_DOC = (
    0.20  # 1 - DSR 0.80: the documented tier (kept by the owner, DX131) as a luck limit
)
ADD_T = 1.645  # gate_rules.screen set 3, time_series_spanning_min_tstat
DD_TOL = 1.25  # proposed: the drawdown tolerance (section "losses" of the evidence)
COUNTS = (1, 4, 13, 30)  # trials counted
LINES = (0.20, 0.10)  # the pre-trial line before and since DX130 (2026-12-13)
OLD_BOOK = "d8cba4eb"
# the old book's own; the new book's draft; the config's written rule (own specs plus every test of
# the parts' families); the draft plus the 16 component variants looked at in G120
BOOK_TRIALS = (10, 13, 21, 29)
REAL = 0.5  # the true Sharpe the noise section asks about
LONG = 10732  # sessions the length check asks of the old base book (43 years)
SEED = 20261213


# ---------------------------------------------------------------------------
# Small tools
# ---------------------------------------------------------------------------


def _must(ok: bool, what: str) -> None:
    if not ok:
        raise SystemExit(f"does not match the saved run: {what}")


def alpha_fit(
    y: np.ndarray, X: np.ndarray, lags: Optional[int] = None
) -> Dict[str, Any]:
    """OLS with a constant and Newey-West errors: ``spanning_alpha`` without pandas."""
    lags = newey_west_lags(len(y)) if lags is None else lags
    X = np.column_stack([np.ones(len(y)), X])
    inv = np.linalg.inv(X.T @ X)
    b = inv @ (X.T @ y)
    e = y - X @ b
    Z = X * e[:, None]
    S = Z.T @ Z
    for lag in range(1, lags + 1):
        G = Z[lag:].T @ Z[:-lag]
        S += (1 - lag / (lags + 1)) * (G + G.T)
    se = float(np.sqrt((inv @ S @ inv)[0, 0]))
    return {"alpha": float(b[0]), "se": se, "t": b[0] / se, "beta": b[1:], "resid": e}


def max_drawdown(r: np.ndarray) -> float:
    level = np.cumprod(1.0 + r)
    peak = np.maximum.accumulate(np.r_[1.0, level])[1:]
    return float((level / peak - 1.0).min())


def at_vol(excess: np.ndarray, rf: np.ndarray | float, vol: float = 0.10) -> np.ndarray:
    return rf + excess * (vol / (excess.std(ddof=1) * np.sqrt(TD)))


def luck_bar(n: float, p_max: float = P_MAX) -> float:
    """The t a claim needs when ``n`` trials are counted."""
    return float(stats.norm.isf(p_max / n))


def claim_bar(n: float, p_max: float = P_MAX) -> float:
    """The alpha t that clears luck and adds together."""
    return max(luck_bar(n, p_max), ADD_T)


def pass_probability(
    own_sharpe: float, years: float, n: float, p_max: float = P_MAX
) -> float:
    """One formula for every object: the chance that luck and adds are both cleared."""
    return float(stats.norm.sf(claim_bar(n, p_max) - own_sharpe * np.sqrt(years)))


# ---------------------------------------------------------------------------
# 1. What each recorded verdict was judged under
# ---------------------------------------------------------------------------


def _ledgers() -> Tuple[pd.DataFrame, pd.DataFrame]:
    con = sqlite3.connect(f"file:{shared_path('ibkr_analytics.db')}?mode=ro", uri=True)
    signals = pd.read_sql("select * from signal_ledger order by id", con)
    reviews = pd.read_sql("select * from experiment_ledger order by id", con)
    con.close()
    return signals, reviews


def _eval(row: pd.Series) -> Dict[str, Any]:
    name = (
        "condition_eval.json"
        if row.signal_id.startswith("cond_")
        else "signal_eval.json"
    )
    return json.loads(
        (
            shared_path("data", "signal_runs", row.signal_id, row.spec_hash) / name
        ).read_text()
    )


def _written_prior(signal_id: str) -> Optional[float]:
    root = repo_root() / "alpha_research" / "research"
    for path in root.glob(f"*/{signal_id}/prior.json"):
        return float(json.loads(path.read_text())["pass_probability"])
    return None


def recorded_verdicts() -> Dict[str, Any]:
    signals, reviews = _ledgers()
    trials, looks = [], {}
    for _, r in signals.iterrows():
        if r.verdict == "EDA_LOOK":
            looks.setdefault((r.created_at[:10], r.idea_ids), []).append(int(r.id))
            continue
        e = _eval(r)
        gate = r.signal_id.startswith("cond_")
        trials.append(
            {
                "row": int(r.id),
                "date": r.created_at[:10],
                "object": r.signal_id,
                "idea": r.idea_ids,
                "kind": "gate" if gate else "signal, " + e["scope"].replace("_", "-"),
                "rules": "the condition test (no rule sets)"
                if gate
                else f"screen set {e.get('gate_rules', 1)}",
                "claim": e["primary"]["metric"] if gate else "ic",
                "written": _written_prior(r.signal_id),
                "failed": [k for k, v in e["checks"].items() if not v["passed"]],
                "verdict": r.verdict,
            }
        )
    books = []
    runs = shared_path("data", "backtest_runs")
    for path in sorted(runs.glob("*/gates.json")):
        g = json.loads(path.read_text())
        spec = yaml.safe_load((path.parent / "manifest_snapshot.yaml").read_text())
        led = reviews[reviews.run_id == path.parent.name]
        saved_on = pd.Timestamp(path.stat().st_mtime, unit="s", tz="UTC")
        books.append(
            {
                "run": path.parent.name,
                "date": str(
                    led.created_at.iloc[0]
                    if len(led)
                    else saved_on.tz_convert("Asia/Singapore")
                )[:10],
                "object": spec["strategy_id"],
                "kind": "book",
                "rules": f"review set {g.get('gate_rules', 1)}",
                "in_ledger": bool(len(led)),
                "failed": [k for k, v in g["gates"].items() if not v["passed"]]
                + [k for k, v in g.get("kills", {}).items() if v["breached"]],
                "gate_verdict": g.get("gate_verdict"),
                "verdict": g["verdict"],
            }
        )
    for _, r in reviews.iterrows():
        if not any(b["run"] == r.run_id for b in books):
            books.append(
                {
                    "run": r.run_id,
                    "date": r.created_at[:10],
                    "object": r.strategy_id,
                    "kind": "book",
                    "rules": "review set 1",
                    "in_ledger": True,
                    "failed": None,
                    "gate_verdict": None,
                    "verdict": r.verdict,
                }
            )
    books.sort(key=lambda b: (b["date"], b["run"]))
    eda = [
        {"date": d, "idea": i, "rows": rows} for (d, i), rows in sorted(looks.items())
    ]
    return {"trials": trials, "books": books, "eda_looks": eda}


# ---------------------------------------------------------------------------
# 2. One luck number, three sizes
# ---------------------------------------------------------------------------


def luck_table(sessions: int = 4921) -> List[Dict[str, float]]:
    """The chance that at least one of N worthless ideas clears each luck check."""
    rows = []
    for n in (1, 3, 4, 10, 13, 30):
        bars = {
            "signal_or_gate": luck_bar(n),
            "book_documented": expected_max_z(n) + stats.norm.ppf(0.80),
            "book_novel": expected_max_z(n) + stats.norm.ppf(0.95),
        }
        rows.append(
            {"trials": n}
            | {f"t_{k}": v for k, v in bars.items()}
            | {f"any_{k}": float(1 - stats.norm.cdf(v) ** n) for k, v in bars.items()}
            | {
                f"sharpe_{k}": float(v * np.sqrt(TD / sessions))
                for k, v in bars.items()
            }
        )
    return rows


def expected_best_of_n(sessions: int = 4921) -> List[Dict[str, float]]:
    """The best of N worthless ideas, in standard errors: the code's formula, the published one
    (Bailey and Lopez de Prado 2014) and the exact value."""
    gamma = 0.5772156649
    rows = []
    for n in (3, 10, 13, 21, 30):
        exact = quad(
            lambda x: x * n * stats.norm.pdf(x) * stats.norm.cdf(x) ** (n - 1), -10, 12
        )[0]
        published = (1 - gamma) * stats.norm.ppf(1 - 1 / n) + gamma * stats.norm.ppf(
            1 - 1 / (n * np.e)
        )
        code = expected_max_z(n)
        rows.append(
            {
                "trials": n,
                "code": code,
                "published": float(published),
                "exact": float(exact),
                "extra_sharpe": float((code - exact) * np.sqrt(TD / sessions)),
            }
        )
    return rows


def looks_lower_the_bar() -> Dict[str, Any]:
    """Every recorded adjusted p rebuilt; then with the family's EDA looks counted as plain trials."""
    signals, _ = _ledgers()
    out = []
    for _, r in signals[signals.verdict != "EDA_LOOK"].iterrows():
        fam = signals[(signals.family == r.family) & (signals.id <= r.id)]

        def adjusted(frame: pd.DataFrame) -> float:
            p = frame.p_value.fillna(1.0).to_numpy()
            pad = np.ones(max(0, int(r.n_family_specs) - len(p)))
            return float(fdr_correction(np.r_[p, pad])[1][list(frame.id).index(r.id)])

        _must(abs(adjusted(fam) - r.bh_adjusted_p) < 1e-9, f"adjusted p of row {r.id}")
        out.append(
            {
                "row": int(r.id),
                "object": r.signal_id,
                "p": float(r.p_value),
                "count": int(r.n_family_specs),
                "count_never_falls": int(fam.n_family_specs.max()),
                "looks": int((fam.verdict == "EDA_LOOK").sum()),
                "recorded": float(r.bh_adjusted_p),
                "looks_as_trials": adjusted(fam[fam.verdict != "EDA_LOOK"]),
                "p_times_count": float(min(1.0, r.p_value * r.n_family_specs)),
            }
        )
    return {
        "rows": out,
        "changed_by_looks": [
            o for o in out if abs(o["recorded"] - o["looks_as_trials"]) > 1e-9
        ],
    }


# ---------------------------------------------------------------------------
# 3. The simulated studies: how often worthless and real ideas pass
# ---------------------------------------------------------------------------


def _study(name: str, stage: str) -> Iterable[Tuple[Dict[str, Any], Any]]:
    root = shared_path("data", "planted_runs", name)
    for line in (root / "results.jsonl").read_text().splitlines():
        r = json.loads(line)
        if r["stage"] == stage:
            f = root / "series" / r["series"] if r.get("series") else None
            yield r, (np.load(f) if f else None)


def simulated_signals() -> pd.DataFrame:
    """UP-29: 2,520 simulated screens under screen set 3."""
    rows = []
    for study in ("up29_set3_ts", "up29_set3_xs"):
        for r, _ in _study(study, "screen"):
            rows.append(
                {
                    "cell": f"{r['universe']}|{r['scope']}|{r['target_ic']}",
                    "ic": r["target_ic"],
                    "scope": r["scope"],
                    "universe": r["universe"],
                    "p": r["p"],
                    "t": r["joint_span_t"],
                    "other": r["baselines_pass"]
                    and r["half_life_pass"]
                    and r["nonoverlap_pass"],
                    "saved": r["would_pass"],
                    "own": r["joint_span_t"] / np.sqrt(r["n_obs"] / TD),
                    "years": r["n_obs"] / TD,
                }
            )
    d = pd.DataFrame(rows)
    _must(bool((signal_today(d, 1) == d.saved).all()), "simulated screens at one trial")
    return d


def signal_today(d: pd.DataFrame, n: int) -> pd.Series:
    return (d.p * n <= P_MAX) & d.other


def signal_one(d: pd.DataFrame, n: int, p_max: float = P_MAX) -> pd.Series:
    return (d.p * n <= p_max) & (d.t >= ADD_T)


def simulated_books() -> pd.DataFrame:
    """UP-26: 2,337 simulated reviews of long-only books, rebuilt from their returns."""
    rows = []
    for study in ("up26_confirm_ts", "up26_confirm_xs", "up26_confirm_ts_b10"):
        for r, z in _study(study, "review"):
            rf = float(z["rf_daily"][0])
            y, spy, ew = (z[k].astype(float) - rf for k in ("net", "bench", "ref"))
            X = [ew, spy]
            recorded = alpha_fit(y, np.column_stack(X))
            if "mix6040" in z.files:  # the 60/40's other leg
                X.append((z["mix6040"].astype(float) - rf - 0.6 * spy) / 0.4)
            fit = alpha_fit(y, np.column_stack(X))
            psr = probabilistic_sharpe_ratio(y)
            _must(abs(recorded["t"] - r["spanning_t"]) < 1e-5, f"alpha t {r['series']}")
            _must(abs(psr - r["psr"]) < 1e-6, f"PSR {r['series']}")
            rows.append(
                {
                    "cell": f"{study}|{r['universe']}|{r['target_ic']}",
                    "ic": r["target_ic"],
                    "z": float(stats.norm.ppf(np.clip(psr, 1e-16, 1 - 1e-16))),
                    "t_today": recorded["t"],
                    "t": fit["t"],
                    "own": fit["alpha"] / fit["resid"].std(ddof=1) * np.sqrt(TD),
                    "years": len(y) / TD,
                    "dd": max_drawdown(at_vol(y, rf)) / max_drawdown(at_vol(ew, rf)),
                    "cost2": r["gates"]["cost_survival"],
                    "kill": any(r["kills"].values()),
                    "kill_but_ratio": any(
                        v for k, v in r["kills"].items() if k != "is_oos_ratio"
                    ),
                    "ratio_kill": r["kills"].get("is_oos_ratio", False),
                    "gates": r["gates"],
                    "kills": r["kills"],
                    "saved": r["would_pass"],
                }
            )
    d = pd.DataFrame(rows)
    _must(bool((book_today(d, 1) == d.saved).all()), "simulated reviews at one trial")
    return d


def book_today(
    d: pd.DataFrame, n: int, dsr: float = 0.95, length: float = 0.95
) -> pd.Series:
    """Review set 2. ``length`` is the confidence of the minimum-backtest-length check (0.95 in code)."""
    luck = d.z - expected_max_z(n) >= stats.norm.ppf(max(dsr, length))
    return (
        luck & (d.z >= stats.norm.ppf(0.90)) & (d.t_today >= 1.96) & d.cost2 & ~d.kill
    )


def book_one(d: pd.DataFrame, n: int, p_max: float = P_MAX) -> pd.Series:
    return (d.t >= claim_bar(n, p_max)) & d.cost2 & (d.dd <= DD_TOL)


def _spells(n: int, on: float, off_days: float, rng: np.random.Generator) -> np.ndarray:
    """An on/off path that knows nothing about returns: off spells of ``off_days`` on average."""
    out, i, state = np.empty(n), 0, rng.random() < on
    while i < n:
        mean = off_days * on / (1 - on) if state else off_days
        length = rng.geometric(1 / mean)
        out[i : i + length] = state
        i, state = i + length, not state
    return out


GATES: Tuple[Tuple[str, float, float, int], ...] = (
    ("coin", 0.75, 0.0, 5),
    ("coin", 0.50, 0.0, 5),
    ("timer", 0.75, 0.10, 1),
    ("timer", 0.75, 0.20, 1),
    ("timer", 0.75, 0.30, 1),
    ("timer", 0.75, 0.45, 1),
    ("shield", 0.75, 0.15, 1),
    ("shield", 0.75, 0.30, 1),
    ("shield", 0.75, 0.50, 1),
)


def simulated_gates() -> pd.DataFrame:
    """On/off gates on simulated markets, judged the way ``signals.condition.book_metrics`` judges them.

    coin: on or off by chance. timer: also off in some of the book's worst months and on in some of
    its best. shield: off in some of its worst months, and in half as many of its best.
    """
    rng = np.random.default_rng(SEED)
    root = shared_path("data", "planted_runs", "up26_confirm_ts", "series")
    files = [
        f
        for u in ("track_a", "theme104")
        for f in sorted(glob.glob(str(root / f"review_{u}_ti_000_*.npz")))
    ]
    rows = []
    for f in files:
        z = np.load(f)
        rf, n = float(z["rf_daily"][0]), len(z["net"])
        cut = np.arange(0, n, 21)

        def monthly(r: np.ndarray) -> np.ndarray:
            return np.exp(np.add.reduceat(np.log1p(r), cut)) - 1

        mix = monthly(z["mix6040"].astype(float))
        worst = mix <= np.quantile(mix, 0.10)
        for base_name, key in (("equal weight", "ref"), ("SPY", "bench")):
            xu = z[key].astype(float) - rf
            bm = monthly(rf + xu)
            bad = np.flatnonzero(bm <= np.quantile(bm, 0.2))
            good = np.flatnonzero(bm >= np.quantile(bm, 0.8))
            for kind, on, skill, reps in GATES:
                for _ in range(reps):
                    g = _spells(n, on, 60, rng)
                    for k in bad[rng.random(len(bad)) < skill]:
                        g[k * 21 : (k + 1) * 21] = 0.0
                    share = skill if kind == "timer" else skill / 2
                    for k in good[rng.random(len(good)) < share]:
                        g[k * 21 : (k + 1) * 21] = 1.0 if kind == "timer" else 0.0
                    cost = np.abs(np.diff(np.r_[g[0], g])) * 6e-4
                    xg = g * xu - cost
                    k_vol = min(1.0, xg.std() / xu.std())
                    fit = alpha_fit(xg, xu[:, None])
                    gated = monthly(rf + xg)[worst]

                    def crisis_p(level: float) -> float:
                        d = gated - monthly(rf + level * xu)[worst]
                        t = d.mean() / (d.std(ddof=1) / np.sqrt(len(d)))
                        return float(stats.t.sf(t, len(d) - 1))

                    rows.append(
                        {
                            "cell": f"{kind}|{on}|{skill}",
                            "kind": kind,
                            "on": on,
                            "skill": skill,
                            "own": fit["alpha"]
                            / fit["resid"].std(ddof=1)
                            * np.sqrt(TD),
                            "years": n / TD,
                            "t": fit["t"],
                            "ahead2": alpha_fit(xg - cost, xu[:, None])["alpha"] > 0,
                            "p_vol": crisis_p(k_vol),
                            "p_exposure": crisis_p(float(g.mean())),
                            "dd": max_drawdown(rf + xg) / max_drawdown(rf + k_vol * xu),
                        }
                    )
    return pd.DataFrame(rows)


def gate_today(d: pd.DataFrame, n: int) -> pd.Series:
    """Five of the seven recorded tests: worst months, both books at the same volatility."""
    return d.p_vol * n <= P_MAX


def gate_one(d: pd.DataFrame, n: int, p_max: float = P_MAX) -> pd.Series:
    """A gate that claims a return."""
    return (d.t >= claim_bar(n, p_max)) & d.ahead2 & (d.dd <= DD_TOL)


def gate_one_shield(d: pd.DataFrame, n: int, p_max: float = P_MAX) -> pd.Series:
    """A gate that claims smaller losses: worst months at the same average exposure, return not paid away."""
    return (d.p_exposure * n <= p_max) & (d.t >= -1.0) & (d.dd <= DD_TOL)


def condition_ic_null() -> Dict[str, Any]:
    """UP-8: 600 worthless gates on a signal, judged on the gain in IC."""
    d = pd.DataFrame([r for r, _ in _study("up8_v2", "condition")])
    d = d[d.target_ic == 0]
    ok = d.delta_ic > 0
    return {"n": int(len(d))} | {
        str(n): float((ok & (d.p * n <= P_MAX)).mean()) for n in COUNTS
    }


def operating_points() -> Dict[str, Any]:
    """False passes and passes of real ideas, today and under the one standard."""
    s, b, g = simulated_signals(), simulated_books(), simulated_gates()
    out: Dict[str, Any] = {
        "n": {"signal": len(s), "book": len(b), "gate": len(g)},
        "condition_ic_null": condition_ic_null(),
    }

    def add(name: str, d: pd.DataFrame, rule, by: str) -> None:
        out[name] = {
            str(n): {
                str(k): [float(rule(x, n).mean()), int(len(x))]
                for k, x in d.groupby(by)
            }
            for n in COUNTS
        }

    add("signal_today", s, signal_today, "ic")
    add("signal_one", s, signal_one, "ic")
    add("book_today", b, book_today, "ic")
    add("book_tier", b, lambda d, n: book_today(d, n, 0.80), "ic")
    add("book_tier_length", b, lambda d, n: book_today(d, n, 0.80, 0.80), "ic")
    add("book_one", b, book_one, "ic")
    add("signal_one_doc", s, lambda d, n: signal_one(d, n, P_DOC), "ic")
    add("book_one_doc", b, lambda d, n: book_one(d, n, P_DOC), "ic")
    add("gate_today", g, gate_today, "cell")
    add("gate_one", g, gate_one, "cell")
    add("gate_one_shield", g, gate_one_shield, "cell")
    add("gate_one_doc", g, lambda d, n: gate_one(d, n, P_DOC), "cell")
    add("gate_one_shield_doc", g, lambda d, n: gate_one_shield(d, n, P_DOC), "cell")
    out["gate_own"] = {k: float(x.own.mean()) for k, x in g.groupby("cell")}

    # One point per cell: the true own-part Sharpe (the cell's mean) and the share that passes
    def cells(d: pd.DataFrame, today, one) -> List[Dict[str, Any]]:
        return [
            {
                "cell": c,
                "own": float(x.own.mean()),
                "n": int(len(x)),
                "today": {str(n): float(today(x, n).mean()) for n in COUNTS},
                "one": {str(n): float(one(x, n).mean()) for n in COUNTS},
            }
            for c, x in d.groupby("cell")
        ]

    out["cells"] = {
        "signal": cells(s, signal_today, signal_one),
        "gate": cells(g[g.kind != "shield"], gate_today, gate_one),
        "book": cells(b, book_today, book_one),
    }
    out["years"] = {
        k: float(d.years.mean()) for k, d in (("signal", s), ("gate", g), ("book", b))
    }
    out["formula_gap"] = {
        k: {
            str(n): float(
                np.mean(
                    [
                        pass_probability(c["own"], out["years"][k], n)
                        - c["one"][str(n)]
                        for c in v
                        if c["own"] >= 0.1
                    ]
                )
            )
            for n in COUNTS
        }
        for k, v in out["cells"].items()
    }

    # Which check decides alone, one trial
    kills = pd.DataFrame(list(b.kills)).fillna(False).astype(bool)
    gates = pd.DataFrame(list(b.gates)).astype(bool)
    fails = pd.concat([~gates, kills], axis=1)
    alone = fails.sum(axis=1) == 1
    out["book_decides_alone"] = {
        c: int((alone & fails[c]).sum()) for c in fails.columns
    }
    out["ratio_kill_rate"] = {
        str(k): float(x.ratio_kill.mean()) for k, x in b.groupby("ic")
    }
    out["dd_within_tolerance"] = {
        str(k): float((x.dd <= DD_TOL).mean()) for k, x in b.groupby("ic")
    }
    out["dd_within_one"] = {
        str(k): float((x.dd <= 1.0).mean()) for k, x in b.groupby("ic")
    }
    sig = pd.DataFrame({"luck": s.p <= P_MAX, "adds_or_other": s.other})
    out["signal_one_trial"] = {c: float(sig[c].mean()) for c in sig}
    return out


# ---------------------------------------------------------------------------
# 4. The recorded trials read under the one standard (a re-read: no verdict changes)
# ---------------------------------------------------------------------------

LAST_TEN = {
    20: "a falling dollar, then buy non-US stocks and EM debt",
    21: "buy stocks after a jump in VIX",
    22: "hold the commodities with the best futures carry",
    23: "a falling oil price, then buy stocks",
    24: "credit against stocks when one looks cheap",
    25: "stock markets react late to oil",
    26: "the same calendar month tends to repeat",
    27: "buy the country markets that lost for five years",
    46: "Treasury ETFs around government bond auctions",
    48: "trend switch on the stock part of the 60/40",
}
ON_THE_CARD = {27: 0.25}  # IDEA-062's card: a written prior before `lead prior` existed


def counts_that_never_fall(signals: pd.DataFrame) -> Dict[int, int]:
    """Trials counted at each ledger row: never below the family's last count plus one."""
    last: Dict[str, int] = {}
    out = {}
    for _, r in signals.sort_values("id").iterrows():
        last[r.family] = max(int(r.n_family_specs), last.get(r.family, 0) + 1)
        out[int(r.id)] = last[r.family]
    return out


def _signal_reread(row: pd.Series, e: Dict[str, Any]) -> Dict[str, Any]:
    """The saved book against its saved baseline books, at one and two times the cost."""
    root = shared_path("data", "signal_runs", row.signal_id, row.spec_hash, "stages")
    s = {p.stem: pd.read_parquet(p) for p in (root / "05_portfolio").glob("*.parquet")}
    book = s["portfolio_signal"]
    drag = book["gross"] - book["net"]
    base = {
        k.replace("baseline_portfolio_", ""): v
        for k, v in s.items()
        if k.startswith("baseline_portfolio_") and v["net"].std() > 0
    }
    one = spanning_alpha(book["net"], {k: v["net"] for k, v in base.items()})
    two = spanning_alpha(
        book["net"] - drag,
        {k: 2 * v["net"] - v["gross"] for k, v in base.items()},
    )
    saved = (e.get("spanning_vs_baselines") or {}).get("alpha_tstat")
    if saved is not None:
        _must(abs(saved - one["alpha_tstat"]) < 1e-6, f"joint alpha t {row.signal_id}")
    return {
        "claim": "earns more",
        "claim_p": float(row.p_value),
        "alpha": one["alpha_annual"],
        "t": one["alpha_tstat"],
        "ahead2": two["alpha_annual"],
        "dd_ratio": None,
    }


def _gate_reread(row: pd.Series, e: Dict[str, Any], draws: int = 0) -> Dict[str, Any]:
    """A recorded gate test read on its saved returns.

    Return claim: alpha over the ungated book, split into the part the gate touches and the part
    it leaves alone. Loss claim: the benchmark's worst tenth of months, gated minus the ungated
    book with each ETF held at the gate's own average. ``draws`` moves the recorded gate path in
    time by at least a year: the same switch without its timing.
    """
    root = shared_path("data", "signal_runs", row.signal_id, row.spec_hash, "stages")

    def load(*parts: str) -> pd.DataFrame:
        return pd.read_parquet(root.joinpath(*parts))

    tr = load("01_data", "etf_bars.tr_index.parquet")
    ret = tr.ffill().pct_change(fill_method=None).fillna(0.0)
    bills = load("01_data", "fred.value.parquet")["DTB3"].reindex(tr.index).ffill()
    rf = bills.shift(1).fillna(0.0) / 100 / TD
    legs = list(load("02_features", "gate.parquet").columns)
    wu = load("03_scores", "weights_ungated.parquet").ffill()[legs]
    wg = load("03_scores", "weights_gated.parquet").ffill()[legs]
    ru = load("05_portfolio", "returns_ungated.parquet").iloc[:, 0]
    rg = load("05_portfolio", "returns_gated.parquet").iloc[:, 0]
    bench = load("04_eval", "crisis_benchmark.parquet").iloc[:, 0]
    idx = ru.index
    gate = (wg / wu.replace(0.0, np.nan)).ffill().fillna(1.0)

    def simple(g: pd.DataFrame, cost: float = 6e-4) -> pd.Series:
        w = (wu * g).shift(1).fillna(0.0)
        day = (w * ret[legs]).sum(axis=1) + (1 - w.sum(axis=1)) * rf
        return (day - w.diff().abs().sum(axis=1) * cost).loc[idx]

    always = gate * 0 + 1
    _must(simple(always).corr(ru) > 0.99, f"{row.signal_id}: the ungated book")
    _must(simple(gate).corr(rg) > 0.99, f"{row.signal_id}: the gated book")

    def monthly(r: pd.Series) -> pd.Series:
        return (1 + r).resample(pd.offsets.MonthEnd()).prod() - 1

    market = monthly(bench.reindex(idx).fillna(0.0))
    worst = market[market <= market.quantile(0.10)].index
    held = wu.shift(1).fillna(0.0).loc[idx]

    def same_exposure(g: pd.DataFrame) -> pd.Series:
        """The ungated book with each ETF held at the gate's own average: no timing left."""
        return simple(always * g.loc[idx].mean())

    def paired(a: pd.Series, b: pd.Series) -> Tuple[float, float, float]:
        d = (monthly(a) - monthly(b)).reindex(worst).dropna()
        t = d.mean() / (d.std(ddof=1) / np.sqrt(len(d)))
        return float(d.mean()), float(t), float(stats.t.sf(t, len(d) - 1))

    touched = [c for c in legs if (gate[c].loc[idx] < 1.0).any()]
    same = same_exposure(gate)
    delta, t_loss, p_loss = paired(rg, same)
    excess = held * ret[legs].loc[idx].sub(rf.loc[idx], axis=0)
    parts = [excess[touched].sum(axis=1)]
    if len(touched) < len(legs):
        parts.append(excess.drop(columns=touched).sum(axis=1))
    X = np.column_stack(parts)
    y = (rg - rf.loc[idx]).to_numpy()
    extra = simple(gate) - simple(gate, 12e-4)  # the same trades once more
    fit, fit2 = alpha_fit(y, X), alpha_fit(y - extra.to_numpy(), X)
    claims_return = e["primary"]["metric"] == "sharpe"
    vm = e["vol_matched"]
    out = {
        "claim": "earns more" if claims_return else "loses less",
        "claim_p": float(stats.norm.sf(fit["t"])) if claims_return else p_loss,
        "recorded_t": e["primary"]["tstat"],
        "loss_gain": delta,
        "t_loss": t_loss,
        "p_loss": p_loss,
        "alpha": fit["alpha"] * TD,
        "t": fit["t"],
        "ahead2": fit2["alpha"] * TD if claims_return else paired(rg - extra, same)[0],
        "dd_ratio": vm["gated"]["max_drawdown"] / vm["ungated"]["max_drawdown"],
        "average_exposure": float(
            (held * gate.shift(1).loc[idx]).sum(axis=1).mean() / held.sum(axis=1).mean()
        ),
    }
    if draws:
        rng = np.random.default_rng(SEED)
        path, u = gate.to_numpy(), simple(always)

        def both(g: pd.DataFrame) -> Tuple[float, float]:
            r = simple(g)
            k = min(1.0, r.std() / u.std())
            return (
                paired(r, k * u + (1 - k) * rf.loc[idx])[1],
                paired(r, same_exposure(g))[1],
            )

        moved = np.array(
            [
                both(
                    pd.DataFrame(
                        np.roll(path, int(rng.integers(TD, len(path) - TD)), axis=0),
                        index=gate.index,
                        columns=legs,
                    )
                )
                for _ in range(draws)
            ]
        )
        own = both(gate)
        bar = stats.t.isf(P_MAX, len(worst) - 1)
        out |= {
            "moved_pass_today": float((moved[:, 0] > bar).mean()),
            "moved_pass_same_exposure": float((moved[:, 1] > bar).mean()),
            "rank_today": float((moved[:, 0] < own[0]).mean()),
            "rank_same_exposure": float((moved[:, 1] < own[1]).mean()),
        }
    return out


def _judge(x: Dict[str, Any], n: int, tier: str) -> Dict[str, Any]:
    """The four questions on one re-read trial with ``n`` trials counted, at its declared tier."""
    out = {
        "count": n,
        "luck_documented": x["claim_p"] * n <= P_DOC,
        "p_times_trials": min(1.0, x["claim_p"] * n),
        "luck": x["claim_p"] * n <= (P_DOC if tier == "documented" else P_MAX),
        "adds": x["t"] >= (-1.0 if x["claim"] == "loses less" else ADD_T),
        "costs": x["ahead2"] > 0,
        "losses": None if x["dd_ratio"] is None else x["dd_ratio"] <= DD_TOL,
    }
    ok = out["luck"] and out["adds"] and out["costs"] and out["losses"] is not False
    return out | {"reading": "PASS" if ok else "FAIL"}


def recorded_trials_reread() -> List[Dict[str, Any]]:
    from alpha_research.lead.prior import nearest_universe
    from alpha_research.lead.prior import pass_probability as table_probability
    from alpha_research.lead.prior import spec_info

    signals, _ = _ledgers()
    never_falls = counts_that_never_fall(signals)
    specs = repo_root() / "alpha_research" / "research" / "signals"
    rows = []
    for _, r in signals[signals.verdict != "EDA_LOOK"].iterrows():
        e, i = _eval(r), int(r.id)
        gate = r.signal_id.startswith("cond_")
        row: Dict[str, Any] = {
            "row": i,
            "date": r.created_at[:10],
            "object": r.signal_id,
            "what": LAST_TEN.get(i),
            "kind": "gate" if gate else "signal",
            "verdict": r.verdict,
            "tier": r.evidence_tier,
            "declared": int(r.n_family_specs),
            "written": _written_prior(r.signal_id) or ON_THE_CARD.get(i),
            "computed": None,
        }
        if not gate:
            info = spec_info(specs / r.signal_id / "signal.yaml")
            near = nearest_universe(info.n_names)
            row["computed"] = {
                f"{ic:.2f}": table_probability(
                    "screen", near, info.scope, ic, info.n_trials, gate_rules=3
                )[0]
                for ic in (0.02, 0.03, 0.05)
            }
        x = (
            _gate_reread(r, e, draws=400 if "trend_gate" in r.signal_id else 0)
            if gate
            else _signal_reread(r, e)
        )
        row |= x | _judge(x, never_falls[i], row["tier"])
        row["reading_declared_count"] = _judge(x, row["declared"], row["tier"])[
            "reading"
        ]
        rows.append(row)
    return rows


def recorded_books_reread() -> List[Dict[str, Any]]:
    """The ledger's reviews that saved an alpha test; the old base book also against IEF."""
    _, reviews = _ledgers()
    rows = []
    for _, r in reviews.iterrows():
        path = shared_path("data", "backtest_runs", r.run_id)
        if not (path / "spanning.json").exists():
            continue
        saved = json.loads((path / "spanning.json").read_text())
        spec = yaml.safe_load((path / "manifest_snapshot.yaml").read_text())
        row = {
            "run": r.run_id,
            "date": r.created_at[:10],
            "object": r.strategy_id,
            "verdict": r.verdict,
            "gates": json.loads((path / "gates.json").read_text())["gate_verdict"],
            "declared": int(spec["n_trials"]),
            "t_saved": saved["alpha_tstat"],
            "t_with_ief": None,
        }
        if r.strategy_id == "rp_trend_book_v1":
            f = _book_frame(r.run_id)
            row["t_with_ief"] = alpha_fit(
                f["book"].to_numpy(), f[["ew", "spy", "ief"]].to_numpy()
            )["t"]
        t = row["t_saved"] if row["t_with_ief"] is None else row["t_with_ief"]
        row["p_times_declared"] = float(min(1.0, stats.norm.sf(t) * row["declared"]))
        row["luck"] = row["p_times_declared"] <= P_MAX
        rows.append(row)
    return rows


# ---------------------------------------------------------------------------
# 5. The base book
# ---------------------------------------------------------------------------


def _book_frame(run_id: str) -> pd.DataFrame:
    """Daily returns over cash of a recorded book, the equal weight of its own ETFs, SPY and IEF."""
    run = shared_path("data", "backtest_runs", run_id)
    r = pd.read_parquet(run / "daily_returns.parquet").iloc[:, 0]
    cash = pd.read_parquet(run / "stages" / "01_data" / "rf_daily.parquet").iloc[:, 0]
    cash = cash.reindex(r.index).fillna(0.0)
    px = pd.read_parquet(run / "stages" / "01_data" / "prices.parquet")
    ret = px.ffill().pct_change(fill_method=None)
    own = [c for c in px.columns if c not in ("BIL", "SGOV")]
    frame = pd.DataFrame(
        {
            "book": r,
            "ew": ret[own].mean(axis=1),
            "spy": ret["SPY"],
            "ief": ret["IEF"],
        }
    ).reindex(r.index)
    out = frame.sub(cash, axis=0)
    out["cash"] = cash
    saved = json.loads((run / "stats_battery.json").read_text())["psr"]
    mine = probabilistic_sharpe_ratio(out["book"].to_numpy())
    _must(abs(mine - saved) < 1e-9, f"PSR of {run_id}")
    return out


def mix_monthly_reset(f: pd.DataFrame) -> pd.Series:
    """The 60/40 over cash: SPY and IEF total returns, reset at each month's end, no costs."""
    parts = []
    for _, m in f.groupby(f.index.to_period("M")):
        value = (
            0.6 * (1 + m["spy"] + m["cash"]).cumprod()
            + 0.4 * (1 + m["ief"] + m["cash"]).cumprod()
        )
        parts.append(value / value.shift(1).fillna(1.0) - 1.0)
    return pd.concat(parts) - f["cash"]


def rule_a(
    x: np.ndarray, m: np.ndarray, spy: np.ndarray, cash: Any, months: np.ndarray
) -> Dict[str, float]:
    """What rule A reads (DX117), with the two readings G108 recommends: line 3 over cash, line 4
    at the 60/40's volatility. ``months`` holds the first position of each month."""
    sx, sm = x.std(ddof=1), m.std(ddof=1)
    a, b, rho = x.mean() / sx, m.mean() / sm, np.corrcoef(x, m)[0, 1]
    var = 2 - 2 * rho + 0.5 * (a**2 + b**2 - 2 * a * b * rho**2)
    k = sm / sx
    cash = np.broadcast_to(cash, x.shape)

    def monthly(r: np.ndarray) -> np.ndarray:
        return np.exp(np.add.reduceat(np.log1p(r), months)) - 1

    mix = monthly(m + cash)
    worst = np.argsort(mix)[: int(round(len(mix) * 0.10))]
    return {
        "shortfall": (b - a) * np.sqrt(TD),
        "allowed": np.sqrt(max(var, 0.0) / len(x) * TD),
        "drawdown": max_drawdown(cash + k * x),
        "mix_drawdown": max_drawdown(cash + m),
        "worst_months": float((monthly(x + cash) - monthly(cash))[worst].mean()),
        "spy_beta": float(k * np.cov(x, spy)[0, 1] / spy.var(ddof=1)),
    }


def loss_claim(
    x: np.ndarray, m: np.ndarray, cash: Any, months: np.ndarray
) -> Dict[str, float]:
    """A book that claims smaller losses: the 60/40's worst tenth of months, the book minus the
    60/40 held at the book's own beta to it."""
    cash = np.broadcast_to(cash, x.shape)
    beta = float(np.cov(x, m)[0, 1] / m.var(ddof=1))

    def monthly(r: np.ndarray) -> np.ndarray:
        return np.exp(np.add.reduceat(np.log1p(r), months)) - 1

    mix = monthly(m + cash)
    worst = np.argsort(mix)[: int(round(len(mix) * 0.10))]
    d = (monthly(x + cash) - monthly(beta * m + cash))[worst]
    t = float(d.mean() / (d.std(ddof=1) / np.sqrt(len(d))))
    return {
        "beta": beta,
        "gain": float(d.mean()),
        "t": t,
        "p": float(stats.t.sf(t, len(d) - 1)),
    }


def rule_a_holds(v: Dict[str, float]) -> bool:
    return bool(
        v["shortfall"] < v["allowed"]
        and v["drawdown"] >= v["mix_drawdown"]
        and v["worst_months"] >= 0
        and v["spy_beta"] <= 0.30
    )


RULE_KEYS = (
    "today",
    "tier",
    "rule_a",
    "one",
    "one_doc",
    "one_losses",
    "luck_today",
    "luck_tier",
)


# today and the one standard, each for a novel and for a documented book
BOTH_TIERS = ("today", "tier", "one", "one_doc")


def book_paths(
    f: pd.DataFrame,
    drag: float,
    sessions: int,
    after: int,
    grid: Sequence[float],
    counts: Sequence[int],
    paths: int,
    block: int,
    with_rule_a: bool = True,
) -> Tuple[Dict[Any, float], Dict[str, Any]]:
    """Pass rates of the book on paths of ``sessions`` days, the last ``after`` of them after 2021.

    Also what the measured Sharpe looks like at the true Sharpe REAL: on every path, and on the
    paths that pass.
    """
    data, n = f[["book", "ew", "spy", "ief"]].to_numpy(), len(f)
    mean, sd = data[:, 0].mean(), data[:, 0].std(ddof=1)
    cash = float(f["cash"].mean())
    rng = np.random.default_rng(SEED)
    blocks = int(np.ceil(sessions / block))
    months = np.arange(0, sessions, block)
    split = sessions - after
    hits = {(s, t, k): 0 for s in grid for t in counts for k in RULE_KEYS}
    measured: List[float] = []
    passed: Dict[str, List[float]] = {k: [] for k in BOTH_TIERS}
    for _ in range(paths):
        pick = (rng.integers(0, n, blocks)[:, None] + np.arange(block)).ravel()
        d = data[pick[:sessions] % n]
        yb, spy = d[:, 0], d[:, 2]
        a3, a2 = alpha_fit(yb, d[:, 1:]), alpha_fit(yb, d[:, 1:3])
        s_d = yb.std(ddof=1)
        sk, ku = stats.skew(yb), stats.kurtosis(yb)
        m = 0.6 * d[:, 2] + 0.4 * d[:, 3]
        ref_dd = max_drawdown(at_vol(m, cash))
        base = loss_claim(yb, m, cash, months)
        sd_gain = (
            base["gain"] / base["t"]
        )  # its standard error: a shift of the mean moves the gain
        for s in grid:
            shift = s * sd / np.sqrt(TD) - mean
            x = yb + shift
            sr = x.mean() / s_d
            z = sr / np.sqrt((1 - sk * sr + (ku + 2) / 4 * sr**2) / (sessions - 1))
            head, tail = x[:split], x[split:]
            first = head.mean() / head.std() * np.sqrt(TD)
            last = tail.mean() / tail.std() * np.sqrt(TD)
            year, extra = sr * np.sqrt(TD), drag / s_d * np.sqrt(TD)
            basic = (
                z >= stats.norm.ppf(0.90)
                and year - extra > 0
                and year >= 0.3
                and year - 2 * extra >= 0
            )
            rest = (
                basic
                and (a2["alpha"] + shift) / a2["se"] >= 1.96
                and not (first > 0 and last / first < 0.5)
            )
            by_a = (
                with_rule_a
                and basic
                and max_drawdown(x + cash) >= -0.10
                and rule_a_holds(rule_a(x, m, spy, cash, months))
            )
            t3 = (a3["alpha"] + shift) / a3["se"]
            t_loss = (base["gain"] + shift * block) / sd_gain
            p_loss = float(stats.t.sf(t_loss, round(len(months) * 0.10) - 1))
            fine = (
                a3["alpha"] + shift - drag > 0
                and max_drawdown(at_vol(x, cash)) / ref_dd <= DD_TOL
            )
            if s == REAL:
                measured.append(year)
            for t in counts:
                e_max = expected_max_z(t)
                novel = z - e_max >= stats.norm.ppf(0.95)
                tier = z - e_max >= stats.norm.ppf(0.80)
                now = {
                    "today": novel and rest,
                    "tier": tier and rest,
                    "rule_a": by_a,
                    "one": t3 >= claim_bar(t) and fine,
                    "one_doc": t3 >= claim_bar(t, P_DOC) and fine,
                    "one_losses": p_loss * t <= P_MAX and t3 >= -1.0 and fine,
                    "luck_today": novel,
                    "luck_tier": tier,
                }
                for k, ok in now.items():
                    hits[(s, t, k)] += bool(ok)
                if s == REAL and t == 13:
                    for k, seen in passed.items():
                        if now[k]:
                            seen.append(year)
    shown = {
        "low": float(np.quantile(measured, 0.025)),
        "high": float(np.quantile(measured, 0.975)),
        "when_passed": {k: float(np.mean(v)) if v else None for k, v in passed.items()},
    }
    return {k: v / paths for k, v in hits.items()}, shown


def noise(
    f: pd.DataFrame,
    drag: float,
    n: int,
    after: int,
    nothing: float,
    shown: Dict[str, Any],
    table: List[Dict[str, Any]],
    paths: int,
    block: int,
) -> Dict[str, Any]:
    """What noise does to a real book (true Sharpe REAL), and what moves its chance to pass.

    Each lever is also read on a book that adds nothing: a lever that brings information lifts the
    real book only; a lever that loosens the test lifts both.
    """
    own = next(r["own_sharpe"] for r in table if r["true_sharpe"] == REAL)
    grid, counts = (nothing, REAL), (1, 4, 13, 29)
    lengths = {
        "now": (n, after),
        "history_2x": (2 * n, after),
        "history_43y": (LONG, after),
        "forward_1y": (n + TD, after + TD),
        "forward_5y": (n + 5 * TD, after + 5 * TD),
    }
    run = {
        k: book_paths(f, drag, size, late, grid, counts, paths, block, False)[0]
        for k, (size, late) in lengths.items()
    }

    def row(key: str, length: str, t: int) -> Dict[str, Any]:
        r = run[length]
        out: Dict[str, Any] = {
            "lever": key,
            "sessions": lengths[length][0],
            "trials": t,
        }
        for k in BOTH_TIERS:
            out[k], out[f"{k}_worthless"] = r[(REAL, t, k)], r[(nothing, t, k)]
        return out

    better = next(r for r in table if r["true_sharpe"] == 0.6 and r["trials"] == 13)
    levers = [
        row("now", "now", 13),
        row("trials_29", "now", 29),
        row("trials_4", "now", 4),
        row("trials_1", "now", 1),
        row("history_2x", "history_2x", 13),
        row("history_43y", "history_43y", 13),
        row("history_43y_29", "history_43y", 29),
        row("forward_1y", "forward_1y", 13),
        row("forward_5y", "forward_5y", 13),
        row("better", "now", 13) | {k: better[k] for k in BOTH_TIERS},
    ]
    years = n / TD
    return {
        "true_sharpe": REAL,
        "own_sharpe": own,
        "measured": shown,
        "look": float(stats.norm.sf(ADD_T - own * np.sqrt((n - after) / TD))),
        "look_years": (n - after) / TD,
        "years_for_even_chance": {
            tier: {str(t): float((claim_bar(t, p) / own) ** 2) for t in counts}
            for tier, p in (("novel", P_MAX), ("documented", P_DOC))
        },
        "levers": levers,
        "forward_alone": [
            {
                "years": k,
                "real_passes": float(stats.norm.sf(ADD_T - own * np.sqrt(k))),
                "real_loses": float(stats.norm.cdf(-REAL * np.sqrt(k))),
                "worthless_gains": 0.5,
            }
            for k in (1, 3, 5, 10, 20)
        ],
        "years": years,
    }


def base_book(paths: int = 4000, block: int = 21) -> Dict[str, Any]:
    """Pass probability of a book that behaves like the recorded one, at a chosen true Sharpe.

    21-day blocks of the recorded days are drawn jointly for the book, SPY, IEF and the equal
    weight of its own ETFs; the book's mean is then moved to the chosen Sharpe. No review is run.
    """
    run = shared_path("data", "backtest_runs", OLD_BOOK)
    f = _book_frame(OLD_BOOK)
    y, n = f["book"].to_numpy(), len(f)
    f3 = alpha_fit(y, f[["ew", "spy", "ief"]].to_numpy())
    f2 = alpha_fit(y, f[["ew", "spy"]].to_numpy())
    gates = json.loads((run / "gates.json").read_text())["gates"]
    costs = {
        c["cost_multiplier"]: c["sharpe_ratio"]
        for c in json.loads((run / "sensitivity.json").read_text())["cost"]
    }
    sd = y.std(ddof=1)
    drag = (costs[1.0] - costs[2.0]) * sd / np.sqrt(TD)  # a day, one more time the cost
    mix = mix_monthly_reset(f)
    starts = np.flatnonzero(~f.index.to_period("M").duplicated())
    a = rule_a(y, mix.to_numpy(), f["spy"].to_numpy(), f["cash"].to_numpy(), starts)
    # G108's page (its branch): 0.08 of 0.28; -27.6% against -32.6%; -0.41% a month; beta 0.07
    for key, page in {
        "shortfall": 0.08,
        "allowed": 0.28,
        "drawdown": -0.276,
        "mix_drawdown": -0.326,
        "worst_months": -0.0041,
        "spy_beta": 0.07,
    }.items():
        _must(
            abs(a[key] - page) < (0.0051 if abs(page) > 0.01 else 0.00006),
            f"rule A {key}",
        )
    resid_sd = f3["resid"].std(ddof=1)
    sharpe = float(y.mean() / sd * np.sqrt(TD))
    p3 = float(stats.norm.sf(f3["t"]))
    p_saved = float(stats.norm.sf(gates["spanning_alpha"]["value"]))
    recorded = {
        "run": OLD_BOOK,
        "sessions": n,
        "years": n / TD,
        "from": str(f.index[0].date()),
        "to": str(f.index[-1].date()),
        "sharpe": sharpe,
        "volatility": float(sd * np.sqrt(TD)),
        "dsr": gates["dsr"]["value"],
        "alpha_t_saved": gates["spanning_alpha"]["value"],
        "alpha_t_ew_spy": f2["t"],
        "alpha_t": f3["t"],
        "alpha": f3["alpha"] * TD,
        "own_sharpe": float(f3["alpha"] / resid_sd * np.sqrt(TD)),
        "p_times": {str(t): float(min(1, p3 * t)) for t in BOOK_TRIALS},
        "p_saved_times": {str(t): float(min(1, p_saved * t)) for t in BOOK_TRIALS},
        "ahead2": float((f3["alpha"] - drag) * TD),
        "sharpe2": costs[2.0],
        "dd_ratio": max_drawdown(at_vol(y, f["cash"].to_numpy()))
        / max_drawdown(at_vol(mix.to_numpy(), f["cash"].to_numpy())),
        "rule_a": a,
        "loss_claim": loss_claim(y, mix.to_numpy(), f["cash"].to_numpy(), starts),
    }

    # the true Sharpe at which the book adds nothing to SPY, IEF and the equal weight
    nothing = float((y.mean() - f3["alpha"]) / sd * np.sqrt(TD))
    grid = (nothing, 0.3, 0.4, REAL, 0.6, 0.7, 0.8, 1.0)
    after = int((f.index > "2021-12-31").sum())
    rates, shown = book_paths(f, drag, n, after, grid, BOOK_TRIALS, paths, block)
    table = [
        {
            "true_sharpe": s,
            "own_sharpe": float((s - nothing) * sd / resid_sd),
            "adds_nothing": s == nothing,
            "trials": t,
        }
        | {k: rates[(s, t, k)] for k in RULE_KEYS}
        for s in grid
        for t in BOOK_TRIALS
    ]
    # the true Sharpe that reaches each pre-trial line, straight lines between the grid's points
    needed = {}
    for t in BOOK_TRIALS:
        rows = [r for r in table if r["trials"] == t]
        for k in ("today", "tier", "rule_a", "one", "one_doc"):
            y_ = np.maximum.accumulate([r[k] for r in rows])
            for line in LINES:
                needed[f"{k}|{t}|{line:.2f}"] = (
                    float(np.interp(line, y_, grid)) if y_[0] < line <= y_[-1] else None
                )
    return {
        "recorded": recorded,
        "paths": paths,
        "block": block,
        "table": table,
        "needed": needed,
        "noise": noise(f, drag, n, after, nothing, shown, table, paths, block),
    }


# ---------------------------------------------------------------------------
# The tables
# ---------------------------------------------------------------------------


def _pct(x: Optional[float], digits: int = 0) -> str:
    return "-" if x is None else f"{100 * x:.{digits}f}%"


def _table(head: Sequence[str], rows: Iterable[Sequence[Any]]) -> List[str]:
    return (
        ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
        + ["| " + " | ".join(str(c) for c in r) + " |" for r in rows]
        + [""]
    )


def _trials(n: int) -> str:
    return f"{n} trial" + ("s" if n > 1 else "")


CHECK_WORDS = {
    "fdr": "luck",
    "baselines": "baselines",
    "half_life": "half-life",
    "nonoverlap": "non-overlapping t",
    "improves": "no gain",
    "psr": "PSR",
    "dsr": "DSR",
    "minbtl": "length",
    "cost_survival": "2x cost",
    "correlation": "correlation",
    "spanning_alpha": "alpha",
    "standalone_sharpe": "Sharpe 0.3",
    "max_drawdown": "drawdown",
    "cost_3x_sharpe": "3x cost",
    "is_oos_ratio": "after/before 2022",
}
LEVER_WORDS = {
    "now": "as it is",
    "trials_29": "29 trials counted, not 13",
    "trials_4": "4 trials counted, not 13",
    "trials_1": "1 trial counted, not 13",
    "history_2x": "twice the history, or a second independent market",
    "history_43y": "43 years of history",
    "history_43y_29": "43 years of history and 29 trials counted",
    "forward_1y": "1 more year, traded on paper",
    "forward_5y": "5 more years, traded on paper",
    "better": "a better book: true Sharpe 0.6",
}
BOOK_RULES = (
    ("today", "today, novel"),
    ("tier", "today, documented (review set 4, DX131)"),
    ("rule_a", "rule A, as G108 recommends it"),
    ("one", "one standard, novel"),
    ("one_doc", "one standard, documented"),
    ("one_losses", "one standard, novel, claims smaller losses"),
)


def _words(checks: Iterable[str]) -> str:
    return ", ".join(CHECK_WORDS.get(k, k) for k in checks) or "-"


def render(ev: Dict[str, Any]) -> str:
    o, v, b = ev["operating"], ev["verdicts"], ev["base_book"]
    r0 = b["recorded"]
    L: List[str] = [
        "<!-- generated by scripts/g121_one_standard.py; edit the script, not this file -->",
        "# One standard (G121): the evidence tables",
        "",
        f"Made {ev['made']}. No screen, condition test or review was run and nothing was added to a ledger. The "
        "decision page is [2026-12-12_one_standard_proposal.md](../plans/2026-12-12_one_standard_proposal.md).",
        "",
    ]
    L += _table(
        ["sections", "kind", "made on", "data to"],
        [
            [
                "1",
                "recorded verdicts read from the ledgers and the saved runs",
                "runs 2026-06-12 to 2026-12-11",
                "as recorded",
            ],
            [
                "2",
                "arithmetic with the repo's formulas; recorded p-values adjusted again",
                ev["made"],
                "-",
            ],
            [
                "3 and 4",
                "SIMULATED markets: saved studies UP-8, UP-26, UP-29 read again; the switches are new",
                f"studies 2026-11-17 to 2026-12-07, switches {ev['made']}",
                "not real data",
            ],
            [
                "5",
                "re-read of the saved returns of the recorded trials and reviews",
                ev["made"],
                "2025-03 to 2025-09",
            ],
            [
                "6 and 7",
                f"re-read of run `{r0['run']}` and block-bootstrap paths of its days; the new base book is not run",
                f"run 2026-11-04, read {ev['made']}",
                r0["to"],
            ],
        ],
    )
    L += [
        "## 1. What each recorded verdict was judged under",
        "",
        f"{len(v['trials'])} trials of signals and switches (signal ledger) and {len(v['books'])} reviews of books. A "
        "switch is a conditioner: it turns part of a book on or off. The repo's files call it a condition or a gate.",
        "",
    ]
    L += _table(
        [
            "date",
            "ledger row",
            "object",
            "kind",
            "judged under",
            "written pass probability",
            "verdict",
            "failed on",
        ],
        [
            [
                t["date"],
                t["row"],
                f"`{t['object']}`",
                "switch" if t["kind"] == "gate" else t["kind"],
                t["rules"],
                _pct(t["written"], 1) if t["written"] is not None else "none",
                f"**{t['verdict']}**" if t["verdict"] == "PASS" else t["verdict"],
                _words(t["failed"]),
            ]
            for t in v["trials"]
        ],
    )
    L += _table(
        [
            "date",
            "run",
            "book",
            "judged under",
            "in the ledger",
            "verdict",
            "the checks alone",
            "failed on",
        ],
        [
            [
                x["date"],
                f"`{x['run']}`",
                f"`{x['object']}`",
                x["rules"],
                "yes" if x["in_ledger"] else "no, before it",
                x["verdict"],
                x["gate_verdict"] or "not saved",
                _words(x["failed"])
                if x["failed"] is not None
                else "run folder not saved",
            ]
            for x in v["books"]
        ],
    )
    n_looks = sum(len(e["rows"]) for e in v["eda_looks"])
    L += [
        f"EDA looks: {n_looks} counted looks on {len(v['eda_looks'])} cards, without a verdict: "
        + "; ".join(
            f"{e['idea']} ({e['date']}, "
            + (
                f"rows {e['rows'][0]} to {e['rows'][-1]})"
                if len(e["rows"]) > 1
                else f"row {e['rows'][0]})"
            )
            for e in v["eda_looks"]
        )
        + ".",
        "",
        "## 2. The luck check: one aim, three sizes",
        "",
        "The chance that at least one of N worthless ideas clears the luck check alone, and the Sharpe over cash that a "
        "book needs for it on 4,921 sessions.",
        "",
    ]
    L += _table(
        [
            "trials counted",
            "signal or switch (adjusted p 6.7%)",
            "book, documented (DSR 0.80)",
            "book, novel (DSR 0.95); before review set 4 the length check held every book here",
            "Sharpe needed: adjusted p",
            "DSR 0.80",
            "DSR 0.95",
        ],
        [
            [x["trials"]]
            + [
                _pct(x[f"any_{k}"], 1)
                for k in ("signal_or_gate", "book_documented", "book_novel")
            ]
            + [
                f"{x[f'sharpe_{k}']:.2f}"
                for k in ("signal_or_gate", "book_documented", "book_novel")
            ]
            for x in ev["luck"]
        ],
    )
    L += [
        "The book's luck check subtracts the best result that N worthless ideas would show. The formula in "
        "`sharpe_tests.expected_max_z` is higher than the published one and than the exact value:",
        "",
    ]
    L += _table(
        [
            "trials",
            "in the code",
            "published formula",
            "exact",
            "extra Sharpe asked on 4,921 sessions",
        ],
        [
            [
                x["trials"],
                f"{x['code']:.2f}",
                f"{x['published']:.2f}",
                f"{x['exact']:.2f}",
                f"{x['extra_sharpe']:+.2f}",
            ]
            for x in ev["best_of_n"]
        ],
    )
    changed = ev["looks"]["changed_by_looks"]
    L += [
        "Counted looks can lower the bar. The adjustment divides by the rank of the p-value in its family, so a look "
        "that came out well moves a later screen of the same idea up the ranking. All "
        f"{len(ev['looks']['rows'])} recorded adjusted p-values were rebuilt exactly; "
        + "; ".join(
            f"row {c['row']} (`{c['object']}`) was recorded at {c['recorded']:.3f} with {c['looks']} looks in the "
            f"family and would be {c['looks_as_trials']:.3f} if each look counted as a plain trial"
            for c in changed
        )
        + ".",
        "",
        "## 3. How often worthless and real ideas pass (simulated)",
        "",
        f"{o['n']['signal']:,} simulated screens (UP-29, screen set 3), {o['n']['book']:,} simulated reviews of long-only "
        f"books (UP-26, review set 2) and {o['n']['gate']:,} on/off switches on the same simulated markets. IC 0 is a "
        "worthless idea. The studies saved no second cost level for signals, so twice the cost is tested for books and "
        "switches only.",
        "",
    ]
    rows = []
    for label, key in (
        ("signal, today", "signal_today"),
        ("signal, one standard, novel", "signal_one"),
        ("book, today, novel", "book_today"),
        ("book, today, documented (review set 4, DX131)", "book_tier_length"),
        ("book, one standard, novel", "book_one"),
        ("signal, one standard, documented", "signal_one_doc"),
        ("book, one standard, documented", "book_one_doc"),
    ):
        for n in COUNTS:
            rows.append(
                [label, n]
                + [
                    _pct(o[key][str(n)][c][0], 1)
                    for c in ("0.0", "0.02", "0.03", "0.05")
                ]
            )
    L += _table(
        ["judged by", "trials", "worthless (IC 0)", "IC 0.02", "IC 0.03", "IC 0.05"],
        rows,
    )
    same = all(
        o["book_today"][str(n)][c][0] == o["book_tier"][str(n)][c][0]
        for n in COUNTS
        for c in o["book_today"][str(n)]
    )
    L += [
        "Before review set 4 a documented book faced DSR 0.80 and a length check still at 95%. That gives "
        + (
            "the same pass rates as the novel tier in every cell: the tier had no effect."
            if same
            else "other pass rates than the novel tier."
        ),
        "",
        "Switches. A coin is on or off by chance, in spells of about three months. A timer also steps out of some of the "
        "book's worst months and into some of its best. A shield steps out of some of its worst months and, by mistake, "
        "out of half as many of its best.",
        "",
    ]
    rows = []
    for cell, own in sorted(o["gate_own"].items()):
        kind, on, skill = cell.split("|")
        name = {
            "coin": f"coin, on {float(on):.0%} of the time",
            "timer": f"timer, skill {float(skill):.2f}",
            "shield": f"shield, skill {float(skill):.2f}",
        }[kind]
        for n in (1, 4, 13):
            rows.append(
                [name, f"{own:.2f}", n]
                + [
                    _pct(o[k][str(n)][cell][0], 1)
                    for k in (
                        "gate_today",
                        "gate_one",
                        "gate_one_doc",
                        "gate_one_shield",
                        "gate_one_shield_doc",
                    )
                ]
            )
    L += _table(
        [
            "switch",
            "own-part Sharpe",
            "trials",
            "today: worst months at the same volatility",
            "one standard, claims a return, novel",
            "the same, documented",
            "one standard, claims smaller losses, novel",
            "the same, documented",
        ],
        rows,
    )
    c = o["condition_ic_null"]
    L += [
        f"Switches on a signal, judged on the gain in IC (UP-8, {c['n']} worthless ones): "
        + ", ".join(f"{_pct(c[str(n)], 1)} pass at {_trials(n)}" for n in COUNTS)
        + ".",
        "",
        "Which check fails alone in the simulated reviews, one trial: "
        + ", ".join(
            f"{CHECK_WORDS.get(k, k)} {x}"
            for k, x in sorted(o["book_decides_alone"].items(), key=lambda kv: -kv[1])
        )
        + ".",
        "",
        "The after/before-2022 kill fires on "
        + ", ".join(f"{_pct(x)} at IC {k}" for k, x in o["ratio_kill_rate"].items())
        + ".",
        "",
        "The drawdown tolerance. Books whose max drawdown at equal volatility is within 1.25 times the equal weight's: "
        + ", ".join(f"{_pct(x)} at IC {k}" for k, x in o["dd_within_tolerance"].items())
        + "; within 1.0 times: "
        + ", ".join(f"{_pct(x)} at IC {k}" for k, x in o["dd_within_one"].items())
        + ".",
        "",
        "## 4. One formula for the written pass probability",
        "",
        "Own-part Sharpe: yearly return per unit of risk in the part the simple alternative does not explain. With Y "
        "years and N counted trials, the chance to pass is the normal tail above max(z(6.7%/N), 1.645) minus own-part "
        f"Sharpe times the square root of Y. At {r0['years']:.1f} years, the length of the recorded base book:",
        "",
    ]
    L += _table(
        ["own-part Sharpe"] + [_trials(n) for n in COUNTS],
        [
            [f"{s:.1f}"] + [_pct(pass_probability(s, r0["years"], n)) for n in COUNTS]
            for s in (0.0, 0.2, 0.3, 0.4, 0.5, 0.6, 0.8)
        ],
    )
    L += [
        "The formula minus the simulated pass rate of the one standard, averaged over the real ideas, in points:",
        "",
    ]
    L += _table(
        ["object"] + [_trials(n) for n in COUNTS],
        [
            [word] + [f"{100 * o['formula_gap'][k][str(n)]:+.0f}" for n in COUNTS]
            for k, word in (("gate", "switch"), ("book", "book"), ("signal", "signal"))
        ],
    )
    L += [
        "It fits switches and books. It reads too low for signals with many trials, because a signal's luck check is on "
        "its IC, which is measured more precisely than its return. Signals keep their simulated tables.",
        "",
        "## 5. The recorded trials under the one standard",
        "",
        "A re-read of saved returns. No recorded verdict changes: a recorded trial is never judged again.",
        "",
        "### The last ten, with both pre-trial lines",
        "",
        "Where no pass probability was written, it is computed now from the screen table at an assumed IC of 0.03 (in "
        "brackets: at 0.02 and at 0.05).",
        "",
    ]
    rows = []
    for t in ev["trials_reread"]:
        if t["what"] is None:
            continue
        prob = t["written"] if t["written"] is not None else t["computed"]["0.03"]
        how = (
            "written"
            if t["written"] is not None
            else f"computed; {_pct(t['computed']['0.02'])} to {_pct(t['computed']['0.05'])}"
        )
        rows.append(
            [t["date"], t["what"], f"{_pct(prob)} ({how})"]
            + ["runs" if prob >= line else "**stopped**" for line in LINES]
            + [t["verdict"], t["reading"]]
        )
    L += _table(
        [
            "date",
            "idea",
            "pass probability",
            "line at 20%",
            "line at 10%",
            "recorded verdict",
            "one standard reads",
        ],
        rows,
    )
    L += ["### All recorded trials, question by question", ""]
    L += _table(
        [
            "row",
            "object",
            "claim",
            "1. luck: p x trials (at most 0.067)",
            "2. adds: alpha t",
            "3. ahead at twice the cost",
            "4. drawdown against the alternative",
            "recorded",
            "one standard reads",
        ],
        [
            [
                t["row"],
                f"`{t['object']}`",
                t["claim"],
                f"{t['claim_p']:.3f} x {t['count']} = {t['p_times_trials']:.2f}",
                f"{t['t']:.2f}",
                f"{100 * t['ahead2']:+.1f}% "
                + ("a bad month" if t["claim"] == "loses less" else "a year"),
                "shown only" if t["dd_ratio"] is None else f"{t['dd_ratio']:.2f} times",
                f"**{t['verdict']}**" if t["verdict"] == "PASS" else t["verdict"],
                f"**{t['reading']}**" if t["reading"] == "PASS" else t["reading"],
            ]
            for t in ev["trials_reread"]
        ],
    )
    differ = [t for t in ev["trials_reread"] if t["verdict"] != t["reading"]]
    by_count = [
        t for t in ev["trials_reread"] if t["reading"] != t["reading_declared_count"]
    ]
    L += [
        f"The reading equals the recorded verdict in {len(ev['trials_reread']) - len(differ)} of "
        f"{len(ev['trials_reread'])} trials. It differs for "
        + ", ".join(
            f"row {t['row']} (`{t['object']}`, {t['verdict']}, alpha t {t['t']:.2f})"
            for t in differ
        )
        + ". With the trial count each spec declared, in place of a count that never falls, it would also differ for "
        + ", ".join(
            f"row {t['row']} (`{t['object']}`: p {t['claim_p']:.3f} x {t['declared']} = "
            f"{t['claim_p'] * t['declared']:.3f})"
            for t in by_count
        )
        + ".",
        "",
        "Two recorded trend switches with the switch's path moved in time by at least a year, 400 times each, so that it "
        "trades as much and its timing is gone:",
        "",
    ]
    L += _table(
        [
            "switch",
            "recorded",
            "moved copies that clear the line today",
            "under the one standard",
            "the recorded one beats (today)",
            "the recorded one beats (one standard)",
        ],
        [
            [f"`{t['object']}`", t["verdict"]]
            + [_pct(t[k]) for k in ("moved_pass_today", "moved_pass_same_exposure")]
            + [f"{_pct(t[k])} of them" for k in ("rank_today", "rank_same_exposure")]
            for t in ev["trials_reread"]
            if "moved_pass_today" in t
        ],
    )
    L += ["### The reviews", ""]
    L += _table(
        [
            "run",
            "book",
            "recorded",
            "alpha t, saved (SPY and equal weight)",
            "alpha t with IEF",
            "luck: p x trials (at most 0.067)",
            "one standard reads",
        ],
        [
            [
                f"`{x['run']}`",
                f"`{x['object']}`",
                x["verdict"],
                f"{x['t_saved']:.2f}",
                "-" if x["t_with_ief"] is None else f"{x['t_with_ief']:.2f}",
                f"{x['p_times_declared']:.2f} ({x['declared']} trials)",
                "FAIL" if not x["luck"] else "luck holds",
            ]
            for x in ev["books_reread"]
        ],
    )
    a, lc = r0["rule_a"], r0["loss_claim"]
    L += [
        "## 6. The base book",
        "",
        f"The recorded old book `{r0['run']}` ({r0['from']} to {r0['to']}, {r0['sessions']:,} sessions): Sharpe over cash "
        f"{r0['sharpe']:.2f}, own-part Sharpe {r0['own_sharpe']:.2f}. It fails under every rule on the table:",
        "",
    ]
    L += _table(
        ["rule", "what stops it"],
        [
            [
                "today, novel",
                f"DSR {r0['dsr']:.2f} against 0.95; length; Sharpe after 2021 over before",
            ],
            [
                "today, documented (review set 4, DX131)",
                f"DSR {r0['dsr']:.2f} against 0.80; length; Sharpe after 2021 over before",
            ],
            [
                "rule A (DX117, not in force)",
                f"{100 * a['worst_months']:+.2f}% a month over cash in the 60/40's worst months, at least 0 asked",
            ],
            [
                "one standard, claims a return",
                f"alpha t {r0['alpha_t']:.2f} over SPY, IEF and equal weight; p x 10 trials = {r0['p_times']['10']:.2f}, at most 0.067",
            ],
            [
                "one standard, claims smaller losses",
                f"{100 * lc['gain']:+.2f}% a month against the 60/40 held at the book's beta ({lc['beta']:.2f}), t {lc['t']:.2f}",
            ],
        ],
    )
    L += [
        f"The alternative decides this reading. Against SPY and equal weight only, as the review recorded it, alpha t is "
        f"{r0['alpha_t_saved']:.2f} and p x 10 trials = {r0['p_saved_times']['10']:.3f}, which clears the luck question "
        f"({r0['p_saved_times']['13']:.3f} with 13 trials). With IEF added it does not.",
        "",
        f"Pass probability of a book that behaves like it, by true Sharpe over cash: {b['paths']:,} paths of "
        f"{b['block']}-day blocks of its recorded days, all checks included.",
        "",
    ]
    L += _table(
        ["true Sharpe", "own-part Sharpe", "trials"]
        + [w for _, w in BOOK_RULES]
        + ["luck check alone, novel", "luck check alone, documented"],
        [
            [
                f"{x['true_sharpe']:.2f}"
                + (" (adds nothing)" if x["adds_nothing"] else ""),
                f"{x['own_sharpe']:.2f}",
                x["trials"],
            ]
            + [_pct(x[k], 1) for k, _ in BOOK_RULES]
            + [_pct(x[k], 1) for k in ("luck_today", "luck_tier")]
            for x in b["table"]
        ],
    )
    L += [
        "The true Sharpe over cash such a book needs to reach each pre-trial line:",
        "",
    ]
    L += _table(
        ["rule", "trials"] + [f"line at {line:.0%}" for line in LINES],
        [
            [w, t]
            + [
                "not reached"
                if b["needed"][f"{k}|{t}|{line:.2f}"] is None
                else f"{b['needed'][f'{k}|{t}|{line:.2f}']:.2f}"
                for line in LINES
            ]
            for k, w in BOOK_RULES[:5]
            for t in BOOK_TRIALS[1:]
        ],
    )
    z = b["noise"]
    seen, won = z["measured"], z["measured"]["when_passed"]
    half = z["years_for_even_chance"]
    now = z["levers"][0]
    L += [
        "## 7. Noise: what it does at each step, and what helps",
        "",
        f"The case: a base book whose true Sharpe over cash is {z['true_sharpe']}, own-part Sharpe {z['own_sharpe']:.2f}, "
        "13 trials counted. Same method as section 6.",
        "",
    ]
    L += _table(
        ["step", "what noise does there", "number"],
        [
            [
                "a look in the EDA",
                f"a real effect often does not show in the {z['look_years']:.1f} training years",
                f"{_pct(z['look'])} chance of t 1.645 or more",
            ],
            [
                "the pre-trial line",
                "it reads the chance to pass, and noise keeps that chance low for a real book",
                f"today {_pct(now['tier'])} documented, {_pct(now['today'])} novel; one standard "
                f"{_pct(now['one_doc'])} and {_pct(now['one'])}",
            ],
            [
                "the one run",
                "the measured Sharpe is the true one plus or minus luck",
                f"{seen['low']:.2f} to {seen['high']:.2f} on 19 of 20 paths",
            ],
            [
                "the checks",
                "a high bar keeps real books out, a low bar lets luck in",
                f"one standard, documented: real {_pct(now['one_doc'], 1)}, worthless "
                f"{_pct(now['one_doc_worthless'], 1)}; novel: {_pct(now['one'], 1)} and {_pct(now['one_worthless'], 1)}",
            ],
            [
                "after a pass",
                "the books that pass are the lucky draws",
                f"they measured {won['one_doc']:.2f} on average (one standard, documented), {won['one']:.2f} (novel), "
                f"and {won['tier']:.2f} and {won['today']:.2f} under today's rules; the truth is {z['true_sharpe']}",
            ],
        ],
    )
    L += [
        "What moves the chance to pass. Under the one standard more information lifts the real book and leaves the "
        "worthless one where it was. Under today's documented tier the worthless one rises too, because DSR counts plain "
        "market return as skill. A lower bar lifts both. The pre-trial line moves neither: it decides which ideas get a "
        "run.",
        "",
    ]
    names = dict(BOOK_RULES)
    L += _table(
        ["change", "sessions", "trials"]
        + [f"{names[k]}: {w}" for k in BOTH_TIERS for w in ("real", "worthless")],
        [
            [LEVER_WORDS[r["lever"]], f"{r['sessions']:,}", r["trials"]]
            + [_pct(r[k + w], 1) for k in BOTH_TIERS for w in ("", "_worthless")]
            for r in z["levers"]
        ],
    )
    L += [
        "Years of data for an even chance under the one standard: "
        + "; ".join(
            f"{tier} {half[tier]['29']:.0f} at 29 trials, {half[tier]['13']:.0f} at 13, "
            f"{half[tier]['4']:.0f} at 4, {half[tier]['1']:.0f} at one"
            for tier in ("novel", "documented")
        )
        + ".",
        "",
        "Paper trading judged alone, one trial (a worthless book passes 5% of the time at any length):",
        "",
    ]
    L += _table(
        [
            "years on paper",
            "the real book passes",
            "the real book is down at the end",
            "a book with no return is up at the end",
        ],
        [
            [
                r["years"],
                _pct(r["real_passes"]),
                _pct(r["real_loses"]),
                _pct(r["worthless_gains"]),
            ]
            for r in z["forward_alone"]
        ],
    )
    return "\n".join(L).rstrip() + "\n"


def plain(x: Any) -> Any:
    """JSON-ready: plain numbers, six decimals."""
    if isinstance(x, (bool, np.bool_)):
        return bool(x)
    if isinstance(x, (np.floating, float)):
        return round(float(x), 6)
    if isinstance(x, (np.integer, int)):
        return int(x)
    if isinstance(x, dict):
        return {k: plain(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [plain(v) for v in x]
    return x


def evidence(paths: int) -> None:
    ev = plain(
        {
            "made": pd.Timestamp.now(tz="Asia/Singapore").strftime("%Y-%m-%d"),
            "verdicts": recorded_verdicts(),
            "luck": luck_table(),
            "best_of_n": expected_best_of_n(),
            "looks": looks_lower_the_bar(),
            "operating": operating_points(),
            "trials_reread": recorded_trials_reread(),
            "books_reread": recorded_books_reread(),
            "base_book": base_book(paths),
        }
    )
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.with_suffix(".json").write_text(json.dumps(ev, indent=1) + "\n")
    write_tables(ev)


def write_tables(ev: Dict[str, Any]) -> None:
    OUT.with_suffix(".md").write_text(render(ev))
    print(f"wrote {OUT.relative_to(repo_root())}.md")


def main(argv: Optional[Sequence[str]] = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    e = sub.add_parser("evidence", help="rebuild the numbers and the tables")
    e.add_argument("--paths", type=int, default=4000)
    sub.add_parser("render", help="the tables again from the saved numbers")
    args = ap.parse_args(argv)
    if args.cmd == "evidence":
        evidence(args.paths)
    else:
        write_tables(json.loads(OUT.with_suffix(".json").read_text()))


if __name__ == "__main__":
    main()
