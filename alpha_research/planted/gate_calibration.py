"""Candidate gate rules, judged on saved planted-signal runs (UP-26, DX50).

SIMULATED DATA ONLY. A study run with ``--save-series`` keeps each simulated screen's
daily IC and net book returns (``series/<label>.npz``) and each review's net, benchmark
and reference returns (``series/review_<label>.npz``). This module re-judges those saved
runs under a grid of candidate rules without running a screen or a review again:

* **screen** — the Newey-West lag of the IC t-stat (lag h, a multiple of h, h plus the
  score's half-life, Andrews' plug-in), the BH-adjusted p limit, how the baselines are
  judged (rule set 1; spanning alpha only, against each baseline or against them
  together, with a minimum t), and a minimum t on the non-overlapping subsample;
* **review** — the reference and the excess-drawdown limit of ``relative_long_only``, and
  what the rule does to a levered copy of each book.

Two nulls are read. The harness's own null is a zero-mean score with no edge. A study
run with ``--score-bias B`` adds the second: the same score shifted up by ``B`` standard
deviations, long most of the time and without timing skill. It earns the market's drift,
so its IC is positive, and only its spanning alpha against the baselines can tell it from
an edge. ``--with`` reads such studies beside the main one; a candidate's false-pass rate
is then the worst over universes and nulls.

The grid is for choosing the values to propose to the owner. Nothing here changes a
config, records a trial or touches a ledger; the chosen set is then confirmed through the
real code path (``python -m alpha_research.planted run --rules <yaml>``).

    python -m alpha_research.planted.gate_calibration screen --name up26_cal [--with STUDY ...]
                                                             [--rules YAML] [--out FILE]
    python -m alpha_research.planted.gate_calibration drawdown --name up26_confirm [--out FILE]
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Optional, Sequence, Tuple

import numpy as np
import pandas as pd
from scipy import stats

from alpha_research.planted.marker import BANNER
from alpha_research.planted.plant import H_PRIMARY
from alpha_research.signals.evaluate import andrews_lag

# ---------------------------------------------------------------------------
# The grid
# ---------------------------------------------------------------------------

P_MAX_GRID = (0.067, 0.05, 0.04, 0.03, 0.025, 0.02, 0.01)
SPAN_T_GRID = (0.0, 0.5, 1.0, 1.282, 1.5, 1.645, 1.96)
NONOVERLAP_GRID = (None, 0.0, 0.5, 1.0, 1.282, 1.645)
EXCESS_DD_GRID = (-0.05, -0.10, -0.15, -0.20)
LEVERAGE_GRID = (1.0, 1.25, 1.5, 2.0)
MAX_LAG = 400  # autocovariances kept per series; no candidate lag goes beyond it


def _score_half_life(acf: Dict[str, Any]) -> Optional[float]:
    """The score's half-life in sessions from its lag-21 (else lag-5) autocorrelation."""
    for lag in (21, 5, 1):
        rho = (acf or {}).get(str(lag))
        if rho is not None and 0.0 < rho < 1.0:
            return float(lag * np.log(0.5) / np.log(rho))
    return None


def _lag_h_plus_score_half_life(x: np.ndarray, h: int, row: Dict[str, Any]) -> int:
    hl = _score_half_life(row.get("score_acf") or {})
    return h if hl is None else int(min(MAX_LAG, h + np.ceil(hl)))


# name -> lag(x, h, row). ``lag_h`` is rule set 1; ``andrews`` is the method the build
# implements (signals.evaluate.andrews_lag, floor h).
LAG_RULES: Dict[str, Callable[[np.ndarray, int, Dict[str, Any]], int]] = {
    "lag_h": lambda x, h, row: h,
    "lag_2h": lambda x, h, row: 2 * h,
    "lag_3h": lambda x, h, row: 3 * h,
    "lag_4h": lambda x, h, row: 4 * h,
    "lag_6h": lambda x, h, row: 6 * h,
    "h_plus_score_half_life": _lag_h_plus_score_half_life,
    "andrews": lambda x, h, row: min(MAX_LAG, andrews_lag(x, floor=h)),
}


# ---------------------------------------------------------------------------
# Statistics on a saved series (the same arithmetic as signals.evaluate)
# ---------------------------------------------------------------------------


def autocovariances(x: np.ndarray, max_lag: int) -> np.ndarray:
    """``gamma_k = sum(e_t * e_{t-k}) / n`` for k = 0..max_lag (``hac_mean_test``'s terms)."""
    n = len(x)
    e = x - x.mean()
    out = np.zeros(min(max_lag, n - 1) + 1)
    out[0] = e @ e / n
    for k in range(1, len(out)):
        out[k] = e[k:] @ e[:-k] / n
    return out


def bartlett_tstat(mean: float, gamma: np.ndarray, n: int, lag: int) -> Optional[float]:
    """The Newey-West t of a mean, exactly as ``signals.evaluate.hac_mean_test``."""
    if n < max(30, 3 * lag) or lag >= len(gamma):
        return None
    k = np.arange(1, lag + 1)
    var = gamma[0] + 2.0 * float(((1.0 - k / (lag + 1.0)) * gamma[1 : lag + 1]).sum())
    return float(mean / np.sqrt(max(var, 1e-300) / n))


def plain_t(x: np.ndarray) -> Optional[float]:
    """``signals.evaluate._plain_t``."""
    if len(x) < 10 or x.std() == 0:
        return None
    return float(x.mean() / (x.std(ddof=1) / np.sqrt(len(x))))


def screen_statistics(row: Dict[str, Any], series_dir: Path, h: int) -> Dict[str, Any]:
    """Per saved screen: the IC t-stat under every lag rule and the non-overlapping t."""
    with np.load(series_dir / row["series"]) as z:
        x = z["ic"].astype(float)
    x = x[np.isfinite(x)]
    n = len(x)
    gamma = autocovariances(x, MAX_LAG)
    out: Dict[str, Any] = {"n": n, "rho1": float(gamma[1] / gamma[0]) if n > 1 else 0.0}
    for name, rule in LAG_RULES.items():
        lag = int(rule(x, h, row))
        t = bartlett_tstat(float(x.mean()), gamma, n, lag)
        out[f"lag_{name}"] = lag
        out[f"t_{name}"] = t
        # one-sided p; a t-stat the test could not form never passes
        out[f"p_{name}"] = float(stats.norm.sf(t)) if t is not None else 1.0
    out["t_nonoverlap_series"] = plain_t(x[::h])
    # the t at the lag the run itself used (rule set 1 records none: lag h), to check
    # the saved series against the recorded t whatever rule set judged the run
    used = int(row.get("nw_lag") or h)
    out["t_recorded_lag"] = (
        bartlett_tstat(float(x.mean()), gamma, n, used) if n else None
    )
    return out


# ---------------------------------------------------------------------------
# Screen: load, re-judge, tabulate
# ---------------------------------------------------------------------------

KEYS = ["universe", "scope", "target_ic"]


def set1_baselines(row: Dict[str, Any]) -> bool:
    """Rule set 1's baseline verdict from a saved screen's numbers: against every
    baseline a higher mean IC (where the baseline has one) and a positive spanning alpha
    t (where the regression ran).

    Rebuilt here, not read from the row: a study judged under a later rule set records
    that set's verdict in ``baselines_pass``.
    """
    ic = row.get("ic")
    span = row.get("baseline_span_t") or {}
    for name, b_ic in (row.get("baseline_ic") or {}).items():
        ic_ok = b_ic is None or (ic is not None and ic > b_ic)
        t = span.get(name)
        if not (ic_ok and (t is None or t > 0.0)):
            return False
    return True


def load_screens(root: Path, h: int = H_PRIMARY) -> pd.DataFrame:
    """One row per saved screen with the candidate statistics joined on."""
    rows = [
        json.loads(line)
        for line in (root / "results.jsonl").read_text().splitlines()
        if line
    ]
    rows = [r for r in rows if r.get("stage") == "screen" and r.get("series")]
    series_dir = root / "series"
    for r in rows:
        r.update(screen_statistics(r, series_dir, h))
        # the weakest single-baseline spanning t (a baseline without one cannot fail)
        span = [v for v in (r.get("baseline_span_t") or {}).values() if v is not None]
        r["span_t_min"] = min(span) if span else np.inf
        r["baselines_set1"] = set1_baselines(r)
        r["score_bias"] = float(r.get("score_bias") or 0.0)
        r["study"] = root.name
    return pd.DataFrame(rows)


def load_studies(roots: Sequence[Path], h: int = H_PRIMARY) -> pd.DataFrame:
    """The saved screens of several studies in one frame (``study`` names each row's)."""
    return pd.concat([load_screens(root, h) for root in roots], ignore_index=True)


def bias_tag(bias: float) -> str:
    """Column tag of a null: empty for the zero-mean score, ``b1_`` for a shift of 1."""
    return "" if not bias else f"b{bias:g}_"


def self_check(df: pd.DataFrame) -> Dict[str, float]:
    """The IC t (at the lag each run used) and the non-overlapping t, recomputed from
    the saved series, against what each run recorded.

    The series are saved as float32, so the two agree to a rounding error, not exactly.
    ``missing_spanning`` counts the saved time-series screens without a spanning alpha t
    against a baseline or against them together: the screen fails such a run closed under
    the spanning rules, and the ``each`` rule here cannot see why a t is missing, so the
    grid is exact only when the count is 0. Cross-sectional screens are left out: they
    never read the spanning rules, and their equal-weight baseline holds nothing.
    ``set1_baseline_mismatch`` counts the screens judged under rule set 1 whose recorded
    baseline verdict differs from the one rebuilt here (:func:`set1_baselines`).
    """
    t = (df["t_recorded_lag"].astype(float) - df["tstat"].astype(float)).abs().max()
    no = (
        (df["t_nonoverlap_series"].astype(float) - df["tstat_nonoverlap"].astype(float))
        .abs()
        .max()
    )
    # rows without a scope (not from a study) are all read: the stricter count
    ts = df[df["scope"] == "time_series"] if "scope" in df else df
    single = ts["baseline_span_t"].map(
        lambda d: any(v is None for v in (d or {}).values()) or not d
    )
    missing = single | ts["joint_span_t"].isna()
    rule_set = (
        df["gate_rules"].fillna(1)
        if "gate_rules" in df
        else pd.Series(1, index=df.index)
    )
    set1 = df[rule_set.astype(int) == 1]
    mismatch = set1["baselines_set1"].astype(bool) != set1["baselines_pass"].astype(
        bool
    )
    return {
        "max_abs_diff_tstat": float(t),
        "max_abs_diff_nonoverlap": float(no),
        "missing_spanning": int(missing.sum()),
        "set1_baseline_mismatch": int(mismatch.sum()),
    }


def baselines_pass(df: pd.DataFrame, rule: str, min_t: float = 0.0) -> pd.Series:
    """``set1``: raw IC and spanning alpha against each baseline, rebuilt from the saved
    numbers (:func:`set1_baselines`). ``each``: every baseline's own spanning alpha t
    above ``min_t`` (what ``spanning_only`` reads). ``joint``: the alpha against all
    baselines together above ``min_t`` (what ``spanning_joint`` reads; a run without the
    joint regression fails, as in the screen)."""
    if rule == "set1":
        return df["baselines_set1"].astype(bool)
    if rule == "each":
        return df["span_t_min"].astype(float) > min_t
    if rule == "joint":
        joint = df["joint_span_t"].astype(float)
        return joint.notna() & (joint > min_t)
    raise ValueError(f"unknown baseline rule {rule!r}")


def nonoverlap_pass(df: pd.DataFrame, minimum: Optional[float]) -> pd.Series:
    if minimum is None:
        return pd.Series(True, index=df.index)
    t = df["tstat_nonoverlap"]
    return t.notna() & (t.astype(float) >= minimum)


def judge(
    df: pd.DataFrame,
    *,
    lag: str,
    p_max: float,
    baseline: str,
    span_t: float = 0.0,
    nonoverlap: Optional[float] = None,
) -> pd.Series:
    """Would-pass of every saved screen under one candidate (one test in its family, so
    the BH-adjusted p is the p itself; the half-life check is unchanged)."""
    return (
        (df[f"p_{lag}"] <= p_max)
        & baselines_pass(df, baseline, span_t)
        & df["half_life_pass"].astype(bool)
        & nonoverlap_pass(df, nonoverlap)
    )


def recorded_parity(df: pd.DataFrame, roots: Sequence[Path]) -> Dict[str, int]:
    """How many recorded screen verdicts the offline judge reproduces.

    Each screen is judged here under the rule set its run recorded (``gate_rules``), read
    from the study's own ``gate_rules.yaml`` (a study run with ``--rules``) or from the
    repo's config. A grid row equals what the real screen would have said only if this
    count is 0 for the rules in question.
    """
    from alpha_research.factory.config import load_factory_config
    from alpha_research.planted.harness import candidate_config

    compared = mismatches = 0
    for root in roots:
        own = df[df["study"] == root.name]
        path = root / "gate_rules.yaml"
        cfg = candidate_config(path) if path.exists() else load_factory_config()
        version = (
            own["gate_rules"].fillna(1).astype(int)
            if "gate_rules" in own
            else pd.Series(1, index=own.index)
        )
        for (scope, v), g in own.groupby([own["scope"], version]):
            cand = candidate_of(
                cfg.screen_rules(int(v)), str(scope), cfg.quick_screen_p_max()
            )
            differ = judge(g, **cand).astype(bool) != g["would_pass"].astype(bool)
            compared += len(g)
            mismatches += int(differ.sum())
    return {"compared": compared, "mismatches": mismatches}


def size_table(df: pd.DataFrame, p_grid: Sequence[float] = P_MAX_GRID) -> pd.DataFrame:
    """The IC t-test alone under the null: share of null runs with p at or below each
    limit, by lag rule. A well-sized test sits at the limit itself."""
    null = df[df.target_ic == 0]
    out = []
    for (bias, universe, scope), g in null.groupby(["score_bias", "universe", "scope"]):
        for name in LAG_RULES:
            row = {
                "score_bias": bias,
                "universe": universe,
                "scope": scope,
                "lag_rule": name,
                "n": len(g),
                "median_lag": float(g[f"lag_{name}"].median()),
            }
            for p in p_grid:
                row[f"p<={p:g}"] = float((g[f"p_{name}"] <= p).mean())
            out.append(row)
    return pd.DataFrame(out)


def candidate_grid(scope: str) -> List[Dict[str, Any]]:
    """Every candidate for a scope. Cross-sectional keeps rule set 1's baseline rule and
    p limit (settings 1's keys are time-series only); its lag and second gate may move.
    """
    out: List[Dict[str, Any]] = []
    for lag in LAG_RULES:
        for no in NONOVERLAP_GRID:
            if scope == "cross_sectional":
                out.append(
                    dict(
                        lag=lag, p_max=0.067, baseline="set1", span_t=0.0, nonoverlap=no
                    )
                )
                continue
            for p_max in P_MAX_GRID:
                out.append(
                    dict(
                        lag=lag, p_max=p_max, baseline="set1", span_t=0.0, nonoverlap=no
                    )
                )
                for rule in ("each", "joint"):
                    for span_t in SPAN_T_GRID:
                        out.append(
                            dict(
                                lag=lag,
                                p_max=p_max,
                                baseline=rule,
                                span_t=span_t,
                                nonoverlap=no,
                            )
                        )
    return out


def candidate_row(g: pd.DataFrame, cand: Dict[str, Any]) -> Dict[str, Any]:
    """One scope's saved screens under one candidate.

    Per null (the zero-mean score, then each long-biased one, tagged ``b<shift>_``): the
    false-pass rate per universe (``fp_``) and pooled over universes (``fp_..pooled``), and
    the power per planted IC averaged over universes (``pw_``) and per universe (``pwu_``).
    ``fp_max`` is the worst false-pass rate over universes and nulls; ``power_mean`` is the
    mean power of the zero-mean plants.
    """
    passed = judge(g, **cand).astype(bool)
    g = g.assign(passed=passed)
    r = g.groupby(["score_bias", "universe", "target_ic"])["passed"].mean()
    universes = sorted(g["universe"].unique())
    ics = sorted(x for x in g["target_ic"].unique() if x > 0)
    row: Dict[str, Any] = dict(cand)
    fps: List[float] = []
    power_mean = np.nan
    for bias in sorted(g["score_bias"].unique()):
        tag = bias_tag(bias)
        fp = [float(r.get((bias, u, 0.0), np.nan)) for u in universes]
        for u, v in zip(universes, fp):
            row[f"fp_{tag}{u}"] = v
        null = g[(g.score_bias == bias) & (g.target_ic == 0)]
        row[f"fp_{tag}pooled"] = float(null["passed"].mean()) if len(null) else np.nan
        fps.extend(fp)
        powers: List[float] = []
        for ic in ics:
            vals = [float(r.get((bias, u, ic), np.nan)) for u in universes]
            if all(np.isnan(vals)):
                continue
            for u, v in zip(universes, vals):
                row[f"pwu_{tag}{u}_{ic:g}"] = v
            row[f"pw_{tag}{ic:g}"] = float(np.nanmean(vals))
            powers.extend(vals)
        if not bias and powers:
            power_mean = float(np.nanmean(powers))
    row["fp_max"] = float(np.nanmax(fps))
    row["fp_mean"] = float(np.nanmean(fps))
    row["power_mean"] = power_mean
    return row


def evaluate_grid(df: pd.DataFrame) -> pd.DataFrame:
    """One row per (scope, candidate) over the whole grid."""
    out = []
    for scope, g in df.groupby("scope"):
        for cand in candidate_grid(str(scope)):
            out.append({"scope": scope, **candidate_row(g, cand)})
    return pd.DataFrame(out)


def named_table(
    df: pd.DataFrame, scope: str, named: Sequence[Tuple[str, Dict[str, Any]]]
) -> pd.DataFrame:
    """The same row for a short list of named candidates (a report's ladder)."""
    g = df[df.scope == scope]
    return pd.DataFrame(
        [{"candidate": label, **candidate_row(g, cand)} for label, cand in named]
    )


def describe_baseline(cand: Dict[str, Any]) -> str:
    return {
        "set1": "IC + spanning (set 1)",
        "each": f"each baseline's spanning t > {cand['span_t']:g}",
        "joint": f"joint spanning t > {cand['span_t']:g}",
    }[cand["baseline"]]


def describe(cand: Dict[str, Any]) -> str:
    no = "none" if pd.isna(cand["nonoverlap"]) else f">= {cand['nonoverlap']:g}"
    return (
        f"{cand['lag']} | p <= {cand['p_max']:g} | {describe_baseline(cand)} | "
        f"non-overlap t {no}"
    )


def shortlist(
    grid: pd.DataFrame, scope: str, fp_limit: float, top: int = 12
) -> pd.DataFrame:
    """Candidates whose false-pass rate is at or below ``fp_limit`` in every universe and
    under every null read, best mean power first."""
    g = grid[(grid.scope == scope) & (grid.fp_max <= fp_limit)]
    return g.sort_values(["power_mean", "fp_max"], ascending=[False, True]).head(top)


LAG_OF_METHOD = {"newey_west_lag_h": "lag_h", "newey_west_andrews": "andrews"}
BASELINE_OF_RULE = {
    "ic_and_spanning": "set1",
    "spanning_only": "each",
    "spanning_joint": "joint",
}

# what rule set 1 does to one settings step of the ladder, in the order they are added
LADDER_STEPS = (
    ("+ baselines judged on spanning alpha alone", ("baseline",)),
    ("+ the minimum t of that alpha", ("span_t",)),
    ("+ Newey-West lag from the IC's own persistence", ("lag",)),
    ("+ non-overlapping t as a second gate", ("nonoverlap",)),
    ("+ the p limit of the set", ("p_max",)),
)


# the baseline rules a time-series candidate is compared across, with their minimum t
BASELINE_ALTERNATIVES = (
    ("set1", (0.0,)),
    ("each", (0.0, 1.0, 1.282, 1.645, 1.96)),
    ("joint", (0.0, 1.282, 1.645, 1.96)),
)


def baseline_alternatives(cand: Dict[str, Any]) -> List[Tuple[str, Dict[str, Any]]]:
    """A candidate's other settings under every baseline rule and a ladder of minimum t:
    what the choice of baseline rule does on its own. The candidate's row is marked."""
    out = []
    for rule, grid in BASELINE_ALTERNATIVES:
        thresholds = set(grid) | (
            {cand["span_t"]} if rule == cand["baseline"] else set()
        )
        for x in sorted(thresholds):
            alt = {**cand, "baseline": rule, "span_t": x}
            mark = " (candidate)" if alt == cand else ""
            out.append((describe_baseline(alt) + mark, alt))
    return out


def candidate_of(rules: Any, scope: str, default_p: float) -> Dict[str, Any]:
    """A screen rule set (``factory.config.ScreenRules``) as a candidate of this grid."""
    return dict(
        lag=LAG_OF_METHOD[rules.ic_tstat_method],
        p_max=float(rules.p_max(scope, default_p)),
        baseline=BASELINE_OF_RULE[rules.baseline_rule(scope)],
        span_t=float(rules.spanning_min_tstat(scope)),
        nonoverlap=rules.nonoverlap_tstat_min,
    )


def ladder(
    start: Dict[str, Any], end: Dict[str, Any]
) -> List[Tuple[str, Dict[str, Any]]]:
    """From one candidate to another, one setting at a time; a step that changes nothing
    for the scope is left out."""
    steps = [("rule set 1", dict(start))]
    current = dict(start)
    for label, keys in LADDER_STEPS:
        nxt = {**current, **{k: end[k] for k in keys}}
        if nxt != current:
            steps.append((label, nxt))
            current = nxt
    return steps


# ---------------------------------------------------------------------------
# Review: the relative drawdown rule on saved net / reference returns
# ---------------------------------------------------------------------------


def load_reviews(root: Path) -> pd.DataFrame:
    rows = [
        json.loads(line)
        for line in (root / "results.jsonl").read_text().splitlines()
        if line
    ]
    rows = [r for r in rows if r.get("stage") == "review" and r.get("series")]
    return pd.DataFrame(rows)


def excess_drawdown(
    net: np.ndarray, reference: np.ndarray, limit: float
) -> Tuple[float, Optional[float]]:
    """``(max drawdown, worst excess on a day below the limit)`` — the two numbers the
    rule reads (``review.drawdown.drawdown_curves`` on plain arrays)."""
    from alpha_research.review.drawdown import drawdown_curves

    curves = drawdown_curves(pd.Series(net), pd.Series(reference))
    below = curves[curves["drawdown"] < limit]
    return (
        float(curves["drawdown"].min()),
        float(below["excess"].min()) if len(below) else None,
    )


def levered(net: np.ndarray, k: float, rf_daily: float = 0.0) -> np.ndarray:
    """Daily returns of the book held at ``k`` times its weights, financed at ``rf``."""
    return k * net - (k - 1.0) * rf_daily


def drawdown_table(
    df: pd.DataFrame,
    series_dir: Path,
    *,
    limit: float,
    excess_grid: Sequence[float] = EXCESS_DD_GRID,
    leverage_grid: Sequence[float] = LEVERAGE_GRID,
    rf_daily: float = 0.0,
) -> pd.DataFrame:
    """Per saved review, leverage and reference: is the book below the absolute limit, and
    is it killed under each excess-drawdown limit. Only books the run judged long-only
    (its kill row says ``relative_long_only``) are read; the others keep the absolute rule.
    """
    out = []
    for r in df.to_dict("records"):
        kill = r.get("drawdown_kill") or {}
        if kill.get("rule") != "relative_long_only":
            continue
        with np.load(series_dir / r["series"]) as z:
            net = z["net"].astype(float)
            refs = {"benchmark": z["bench"].astype(float)}
            if "ref" in z.files:
                refs[str(kill.get("reference") or "reference")] = z["ref"].astype(float)
            if "mix6040" in z.files:  # not a reference the review can use: shown only
                refs["sixty_forty (not built)"] = z["mix6040"].astype(float)
            rf = float(z["rf_daily"][0]) if "rf_daily" in z.files else rf_daily
        for k in leverage_grid:
            book = levered(net, k, rf)
            for name, ref in refs.items():
                mdd, excess = excess_drawdown(book, ref, limit)
                row = {
                    **{key: r[key] for key in KEYS + ["rep"]},
                    "leverage": k,
                    "reference": name,
                    "max_drawdown": mdd,
                    "absolute_kill": bool(mdd < limit),
                    "excess_drawdown": excess,
                }
                for x in excess_grid:
                    row[f"kill@{x:g}"] = bool(
                        mdd < limit and (excess is None or excess < x)
                    )
                # the run's own book, reference and limit: the kill it recorded, and
                # the same kill rebuilt from the saved series (the table's self-check)
                if k == 1.0 and name == kill.get("reference"):
                    own = kill.get("max_excess_drawdown")
                    row["recorded_kill"] = bool(kill.get("breached"))
                    row["rebuilt_kill"] = bool(
                        mdd < limit and (excess is None or excess < own)
                    )
                out.append(row)
    return pd.DataFrame(out)


def drawdown_self_check(table: pd.DataFrame) -> Dict[str, int]:
    """How many of the runs' own drawdown kills the saved series reproduce."""
    if "recorded_kill" not in table:
        return {"compared": 0, "mismatches": 0}
    own = table[table["recorded_kill"].notna()]
    differ = own["recorded_kill"].astype(bool) != own["rebuilt_kill"].astype(bool)
    return {"compared": int(len(own)), "mismatches": int(differ.sum())}


def drawdown_summary(table: pd.DataFrame) -> pd.DataFrame:
    """Kill rates by universe, leverage and reference (all strengths pooled: the rule
    reads the path, not the skill)."""
    kill_cols = [c for c in table.columns if c.startswith("kill@")]
    g = table.groupby(["universe", "reference", "leverage"])
    out = g[["absolute_kill"] + kill_cols].mean()
    out.insert(0, "n", g.size())
    out.insert(1, "median_max_dd", g["max_drawdown"].median())
    out.insert(2, "median_excess", g["excess_drawdown"].median())
    return out.reset_index()


def drawdown_by_strength(table: pd.DataFrame) -> pd.DataFrame:
    """The unlevered books by planted strength (``target_ic`` 0 = no edge).

    The rule reads the path, not the skill; this shows how far skill moves the kill rate
    anyway (a book that times its market badly lags the reference on the way back).
    """
    kill_cols = [c for c in table.columns if c.startswith("kill@")]
    t = table[table["leverage"] == 1.0]
    g = t.groupby(["scope", "reference", "target_ic"])
    out = g[["absolute_kill"] + kill_cols].mean()
    out.insert(0, "n", g.size())
    return out.reset_index()


def review_verdicts(df: pd.DataFrame, table: pd.DataFrame) -> pd.DataFrame:
    """PASS share of the saved reviews by planted strength under each drawdown setting.

    The gates and the other kills are the ones each run recorded; only the max-drawdown
    kill is replaced: the absolute rule (rule set 1), every excess limit of the grid
    against each reference (unlevered books), and no drawdown kill at all. A review the
    drawdown table does not read (a book with shorts) keeps its recorded kill throughout.
    """
    keys = KEYS + ["rep"]
    base = pd.DataFrame(
        [
            {
                **{k: r[k] for k in keys},
                "clean": all(bool(v) for v in (r.get("gates") or {}).values())
                and not any(
                    bool(v)
                    for k, v in (r.get("kills") or {}).items()
                    if k != "max_drawdown"
                ),
                "own_kill": bool((r.get("kills") or {}).get("max_drawdown")),
                "recorded": bool(r.get("would_pass")),
            }
            for r in df.to_dict("records")
        ]
    )
    kill_cols = [c for c in table.columns if c.startswith("kill@")]
    unlevered = table[table["leverage"] == 1.0]
    out = []
    for name, t in unlevered.groupby("reference"):
        m = base.merge(t[keys + ["absolute_kill"] + kill_cols], on=keys, how="left")
        if str(name).startswith("sixty_forty"):  # only where the universe has both legs
            m = m[m["absolute_kill"].notna()]
        for (scope, ic), g in m.groupby(["scope", "target_ic"]):
            row = {
                "scope": scope,
                "reference": name,
                "target_ic": ic,
                "n": len(g),
                "recorded": float(g["recorded"].mean()),
            }
            for col, label in [("absolute_kill", "absolute rule")] + [
                (c, c.replace("kill@", "pass@")) for c in kill_cols
            ]:
                kill = g[col].where(g[col].notna(), g["own_kill"]).astype(bool)
                row[label] = float((g["clean"] & ~kill).mean())
            row["no drawdown kill"] = float(g["clean"].mean())
            out.append(row)
    return pd.DataFrame(out)


def funnel(root: Path) -> pd.DataFrame:
    """Screen and review of the same simulated run, as recorded: the share that passes
    the screen, the review, and both, by planted strength."""
    keys = KEYS + ["rep"]
    rows = [
        json.loads(line)
        for line in (root / "results.jsonl").read_text().splitlines()
        if line
    ]

    def passes(stage: str) -> pd.DataFrame:
        return pd.DataFrame(
            [
                {**{k: r[k] for k in keys}, stage: bool(r.get("would_pass"))}
                for r in rows
                if r.get("stage") == stage
            ]
        )

    screen, review = passes("screen"), passes("review")
    if screen.empty or review.empty:
        return pd.DataFrame()
    m = review.merge(screen, on=keys, how="inner")
    m["both"] = m["screen"] & m["review"]
    g = m.groupby(["scope", "target_ic"])
    out = g[["screen", "review", "both"]].mean()
    out.insert(0, "n", g.size())
    return out.reset_index()


def error_rows(root: Path) -> int:
    """Rows of a study whose stage ended in an error (not judged anywhere here)."""
    return sum(
        1
        for line in (root / "results.jsonl").read_text().splitlines()
        if line and json.loads(line).get("stage") == "error"
    )


# ---------------------------------------------------------------------------
# Rendering
# ---------------------------------------------------------------------------


def _md(df: pd.DataFrame, floatfmt: str = ".3f") -> str:
    return df.to_markdown(index=False, floatfmt=floatfmt)


def _result_columns(frame: pd.DataFrame) -> List[str]:
    """The columns a results table shows; a null the scope has no runs of is left out."""
    filled = [c for c in frame.columns if frame[c].notna().any()]
    return (
        ["candidate"]
        + [c for c in filled if c.startswith("fp_")]
        + ["power_mean"]
        + [c for c in filled if c.startswith("pw_")]
    )


def ladder_tables(df: pd.DataFrame, rules_path: Path) -> List[str]:
    """Per scope: rule set 1, then each setting of the candidate set added in turn."""
    from alpha_research.factory.config import ScreenRules
    from alpha_research.planted.harness import candidate_config

    cfg = candidate_config(rules_path)
    version = cfg.screen_rules_version()
    default_p = cfg.quick_screen_p_max()
    lines: List[str] = []
    for scope in sorted(df["scope"].unique()):
        steps = ladder(
            candidate_of(ScreenRules(), scope, default_p),
            candidate_of(cfg.screen_rules(version), scope, default_p),
        )
        table = named_table(df, scope, steps)
        lines += [
            "",
            f"## {scope}: from rule set 1 to candidate set {version}, one setting at a time",
            f"The last row is the candidate set: {describe(steps[-1][1])}.",
            _md(table[_result_columns(table)]),
        ]
        if scope != "time_series":  # the baseline rule is a time-series setting
            continue
        cand = steps[-1][1]
        table = named_table(df, scope, baseline_alternatives(cand))
        lines += [
            "",
            f"## {scope}: the baseline rule on its own",
            "Every row keeps the candidate set's other settings "
            f"({describe({**cand, 'baseline': 'set1'}).replace(' | IC + spanning (set 1)', '')}) "
            "and changes only how the baselines are judged.",
            _md(table[_result_columns(table)]),
        ]
    return lines


def screen_report(
    root: Path,
    fp_limit: float,
    h: int = H_PRIMARY,
    rules_path: Optional[Path] = None,
    also: Sequence[Path] = (),
) -> str:
    df = load_studies([root, *also], h)
    grid = evaluate_grid(df)
    grid.to_json(root / "gate_calibration_grid.json", orient="records", indent=1)
    check = self_check(df)
    parity = recorded_parity(df, [root, *also])
    counts = (
        df.groupby(["study", "score_bias"] + KEYS)
        .size()
        .unstack("target_ic")
        .fillna(0)
        .astype(int)
    )
    studies = ", ".join(f"`{r.name}`" for r in [root, *also])
    lines = [
        f"# Screen rule candidates on {studies} (SIMULATED)",
        "",
        BANNER,
        "",
        "`fp_` = share of null runs that pass (per universe, and pooled); `fp_b1_` the same "
        "for the long-biased null of a study run with `--score-bias 1`; `fp_max` the worst "
        "of them all. `pw_` = share of planted runs that pass at each planted IC, averaged "
        "over universes; `power_mean` = their mean over the zero-mean plants.",
        "",
        f"Saved screens: {len(df)}. Self-check, recomputed against recorded: IC t "
        f"{check['max_abs_diff_tstat']:.2e}, non-overlapping t "
        f"{check['max_abs_diff_nonoverlap']:.2e} (largest absolute difference); "
        f"time-series screens without a spanning alpha t: {check['missing_spanning']}; "
        "rule-set-1 baseline verdicts that differ from the recorded one: "
        f"{check['set1_baseline_mismatch']}. Recorded verdicts, each study judged here "
        f"under the rules it ran with: {parity['mismatches']} of {parity['compared']} "
        "differ.",
        "",
        "## Runs per cell",
        counts.to_markdown(),
        "",
        "## The IC t-test alone under the null, by lag rule",
        "Share of null runs with p at or below each limit; a well-sized test sits at the limit.",
        _md(size_table(df)),
    ]
    for scope in sorted(df["scope"].unique()):
        base = grid[
            (grid.scope == scope)
            & (grid.lag == "lag_h")
            & (grid.p_max == 0.067)
            & (grid.baseline == "set1")
            & grid.nonoverlap.isna()
        ].copy()
        short = shortlist(grid, scope, fp_limit).copy()
        for frame in (base, short):
            frame.insert(
                0, "candidate", [describe(c) for c in frame.to_dict("records")]
            )
        lines += [
            "",
            f"## {scope}: rule set 1",
            _md(base[_result_columns(base)]),
            "",
            f"## {scope}: candidates with false pass <= {fp_limit:g} in every universe "
            "and under every null, best mean power first",
            _md(short[_result_columns(short)]),
        ]
    if rules_path is not None:
        lines += ladder_tables(df, rules_path)
    return "\n".join(lines) + "\n"


def drawdown_report(root: Path, limit: float) -> str:
    df = load_reviews(root)
    if df.empty:  # nothing to judge: say why, a study of failed reviews is not a result
        raise ValueError(
            f"{root.name}: no saved review to read ({error_rows(root)} rows of the study "
            "ended in an error; see `error` and `trace` in its results.jsonl)"
        )
    table = drawdown_table(df, root / "series", limit=limit)
    table.to_json(root / "drawdown_calibration.json", orient="records", indent=1)
    check = drawdown_self_check(table)
    lines = [
        f"# Drawdown rule candidates on `{root.name}` (SIMULATED)",
        "",
        BANNER,
        "",
        f"Saved reviews: {len(df)}; judged long-only by the run: "
        f"{table[['universe', 'scope', 'target_ic', 'rep']].drop_duplicates().shape[0]}. "
        f"Absolute limit {limit:g}. Self-check: the kill each run recorded, rebuilt from "
        f"its saved series under its own reference and limit, differs in "
        f"{check['mismatches']} of {check['compared']} reviews. Rows of the study that "
        f"ended in an error (judged nowhere): {error_rows(root)}.",
        "",
        "`absolute_kill` = share of books below the absolute limit (the kill of rule set "
        "1). `kill@x` = share killed when a kill also needs an excess drawdown beyond `x` "
        "against the reference. `leverage` = the same book held at that multiple of its "
        "weights.",
        "",
        "## Kill rate by universe, reference and leverage",
        _md(drawdown_summary(table)),
        "",
        "## Unlevered books by planted strength (`target_ic` 0 = no edge)",
        _md(drawdown_by_strength(table)),
        "",
        "## Review verdict (PASS share) under each drawdown setting",
        "Gates and other kills as each run recorded them; only the max-drawdown kill "
        "changes. `recorded` = the run's own verdict.",
        _md(review_verdicts(df, table)),
    ]
    both = funnel(root)
    if len(both):
        lines += [
            "",
            "## Screen and review of the same run, as recorded",
            _md(both),
        ]
    return "\n".join(lines) + "\n"


def main(argv: Optional[Iterable[str]] = None) -> int:
    from alpha_research.planted.harness import planted_runs_root

    ap = argparse.ArgumentParser(
        prog="python -m alpha_research.planted.gate_calibration", description=BANNER
    )
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("screen", "drawdown"):
        p = sub.add_parser(name)
        p.add_argument("--name", required=True, help="study under data/planted_runs/")
        p.add_argument("--out", default=None, help="also write the tables to this file")
    sub.choices["screen"].add_argument("--fp-limit", type=float, default=0.05)
    sub.choices["screen"].add_argument(
        "--with",
        dest="also",
        nargs="*",
        default=[],
        help="more studies read beside --name (long-biased nulls: run --score-bias)",
    )
    sub.choices["screen"].add_argument(
        "--rules",
        default=None,
        help="candidate gate_rules YAML: adds its settings one at a time to rule set 1",
    )
    sub.choices["drawdown"].add_argument("--limit", type=float, default=None)
    a = ap.parse_args(list(argv) if argv is not None else None)
    print(BANNER, file=sys.stderr)
    root = planted_runs_root() / a.name
    if a.cmd == "screen":
        text = screen_report(
            root,
            a.fp_limit,
            rules_path=Path(a.rules) if a.rules else None,
            also=[planted_runs_root() / name for name in a.also],
        )
    else:
        limit = a.limit
        if limit is None:
            from alpha_research.factory.config import load_factory_config

            limit = float(load_factory_config().kill_thresholds()["max_drawdown_limit"])
        text = drawdown_report(root, limit)
    if a.out:
        Path(a.out).write_text(text)
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
