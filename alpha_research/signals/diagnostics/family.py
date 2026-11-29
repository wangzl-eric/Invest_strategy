"""How many tests did a signal family really run? (UP-23, DX43 §3.2)

Two numbers shown next to the ledger's ``n_trials``. Neither enters a gate: BH and
DSR keep using the ledger's spec count (owner decision, DX43).

* **Effective number of tests** — the entropy effective rank of the correlation
  matrix of the family's daily gate-IC series:
  $N_{eff}=\\exp(-\\sum_k p_k\\log p_k)$, $p_k=\\lambda_k/\\sum_j\\lambda_j$. Ten
  near-copies of one idea count as about one test; ten unrelated ideas as ten.
* **Rademacher Anti-Serum** (Daniel & Paleologo, backtesting lecture, 2026) on the
  ``T x N`` matrix of gate ICs sampled every ``h_max`` days (non-overlapping, so the
  rows are closer to the iid rows the theorem assumes):

  - complexity $\\hat R = E_\\epsilon \\max_n \\frac1T\\sum_t \\epsilon_t x_{t,n}$,
    one shared sign vector per draw (B draws, seed recorded);
  - search-adjusted IC $\\hat\\theta_n - 2\\hat R$;
  - sub-Gaussian simultaneous lower bound $\\hat\\theta_n - \\sigma\\sqrt{2\\log(N/\\delta)/T}$
    (the lecture's comparator for ICs; $\\sigma$ = the largest column standard
    deviation, a proxy, not a proven bound; $N$ = the larger of the matrix width and
    the declared ``n_trials`` floor);
  - bounded lower bound $\\hat\\theta_n - 2\\hat R - 3\\kappa\\sqrt{2\\log(2/\\delta)/T}$,
    reported only where the score has a true bound (cross-sectional rank IC,
    $\\kappa = 1$). It is loose for daily ICs: the lecture itself says so.

  A non-positive lower bound is inconclusive, not proof of zero.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

MIN_SPECS = 3
MIN_OVERLAP_DAYS = 252
MIN_RAS_ROWS = 60
RAS_DRAWS = 10_000
DELTA = 0.05


def effective_rank(ic: pd.DataFrame, min_periods: int = MIN_OVERLAP_DAYS) -> float:
    """Entropy effective rank of the columns' correlation matrix."""
    corr = ic.corr(min_periods=min_periods).to_numpy(float)
    n = corr.shape[0]
    corr = np.where(np.isnan(corr), 0.0, corr)
    np.fill_diagonal(corr, 1.0)
    lam = np.clip(np.linalg.eigvalsh(corr), 0.0, None)
    if lam.sum() <= 0:
        return float(n)
    p = lam / lam.sum()
    p = p[p > 0]
    return float(np.exp(-(p * np.log(p)).sum()))


def rademacher_complexity(
    X: np.ndarray, *, draws: int = RAS_DRAWS, seed: int = 0, batch: int = 2_000
) -> Tuple[float, float]:
    """Monte Carlo $\\hat R$ and its standard error (one sign vector per draw)."""
    T = X.shape[0]
    rng = np.random.default_rng(seed)
    maxima: List[np.ndarray] = []
    for start in range(0, draws, batch):
        b = min(batch, draws - start)
        eps = rng.choice([-1.0, 1.0], size=(b, T))
        maxima.append((eps @ X / T).max(axis=1))
    m = np.concatenate(maxima)
    return float(m.mean()), float(m.std(ddof=1) / np.sqrt(len(m)))


def ras_bounds(
    X: np.ndarray,
    *,
    n_union: Optional[int] = None,
    kappa: Optional[float] = None,
    delta: float = DELTA,
    draws: int = RAS_DRAWS,
    seed: int = 0,
) -> Dict[str, Any]:
    """Search-adjusted estimates and lower bounds per column of ``X`` (T x N)."""
    T, N = X.shape
    theta = X.mean(axis=0)
    R, R_se = rademacher_complexity(X, draws=draws, seed=seed)
    n_union = max(int(n_union or N), N)
    sigma = float(X.std(axis=0, ddof=1).max())
    subg = sigma * np.sqrt(2.0 * np.log(n_union / delta) / T)
    out: Dict[str, Any] = {
        "T": int(T),
        "N": int(N),
        "N_union": n_union,
        "delta": delta,
        "draws": int(draws),
        "seed": int(seed),
        "R_hat": R,
        "R_hat_mc_se": R_se,
        "sigma_proxy": sigma,
        "theta_hat": theta.tolist(),
        "search_adjusted": (theta - 2.0 * R).tolist(),
        "subgaussian_lower": (theta - subg).tolist(),
        "subgaussian_haircut": float(subg),
    }
    if kappa is not None:
        est = 3.0 * kappa * np.sqrt(2.0 * np.log(2.0 / delta) / T)
        out["kappa"] = float(kappa)
        out["bounded_lower"] = (theta - 2.0 * R - est).tolist()
        out["bounded_haircut"] = float(2.0 * R + est)
    return out


def _gate_col(scope: str) -> str:
    return "rank_ic" if scope == "cross_sectional" else "ic"


def load_family_ics(
    specs: List[Tuple[str, str]], root: Path
) -> Tuple[pd.DataFrame, Dict[str, Dict[str, Any]], List[Dict[str, str]]]:
    """Gate-IC columns (one per spec_hash) from each run's saved stages."""
    cols: Dict[str, pd.Series] = {}
    meta: Dict[str, Dict[str, Any]] = {}
    skipped: List[Dict[str, str]] = []
    for signal_id, spec_hash in specs:
        d = Path(root) / signal_id / spec_hash
        ic_path = d / "stages" / "04_eval" / "ic_daily_primary.parquet"
        spec_path = d / "spec.json"
        if not ic_path.exists() or not spec_path.exists():
            skipped.append(
                {
                    "signal_id": signal_id,
                    "spec_hash": spec_hash,
                    "reason": "no saved IC stage",
                }
            )
            continue
        m = json.loads(spec_path.read_text()).get("manifest", {})
        scope, h = m.get("scope"), int(m.get("primary_horizon", 1))
        ic = pd.read_parquet(ic_path)
        col = _gate_col(scope)
        if col not in ic.columns:
            skipped.append(
                {
                    "signal_id": signal_id,
                    "spec_hash": spec_hash,
                    "reason": f"no {col} column",
                }
            )
            continue
        cols[spec_hash] = ic[col]
        meta[spec_hash] = {"signal_id": signal_id, "scope": scope, "horizon": h}
    return pd.DataFrame(cols), meta, skipped


def family_stats(
    family: str,
    spec_hash: str,
    specs: List[Tuple[str, str]],
    *,
    root: Path,
    n_trials_floor: int = 1,
    draws: int = RAS_DRAWS,
    seed: int = 0,
) -> Dict[str, Any]:
    """n_eff and RAS for ``family``; ``specs`` = distinct (signal_id, spec_hash)."""
    ic, meta, skipped = load_family_ics(specs, root)
    base: Dict[str, Any] = {
        "family": family,
        "spec_hash": spec_hash,
        "n_specs_listed": len(specs),
        "n_specs_with_ic": int(ic.shape[1]),
        "skipped": skipped,
        "n_trials_floor": int(n_trials_floor),
    }
    if ic.shape[1] < MIN_SPECS:
        return {
            **base,
            "available": False,
            "reason": f"family has {ic.shape[1]} spec(s) with a saved IC; need {MIN_SPECS}",
        }
    n_eff = effective_rank(ic)
    h_max = max(v["horizon"] for v in meta.values())
    common = ic.dropna()
    X = common.iloc[::h_max]
    ras: Dict[str, Any] = {
        "available": False,
        "reason": f"{len(X)} common non-overlapping dates; need {MIN_RAS_ROWS}",
    }
    if len(X) >= MIN_RAS_ROWS:
        all_xs_rank = all(v["scope"] == "cross_sectional" for v in meta.values())
        b = ras_bounds(
            X.to_numpy(float),
            n_union=max(int(n_trials_floor), ic.shape[1]),
            kappa=1.0 if all_xs_rank else None,
            draws=draws,
            seed=seed,
        )
        cols = list(X.columns)
        per_spec = {
            c: {
                "signal_id": meta[c]["signal_id"],
                "theta_hat": b["theta_hat"][i],
                "search_adjusted": b["search_adjusted"][i],
                "subgaussian_lower": b["subgaussian_lower"][i],
                **(
                    {"bounded_lower": b["bounded_lower"][i]}
                    if "bounded_lower" in b
                    else {}
                ),
            }
            for i, c in enumerate(cols)
        }
        best = max(per_spec, key=lambda c: per_spec[c]["theta_hat"])
        ras = {
            "available": True,
            "sampling": f"every {h_max} days on the {len(common)} dates all specs share",
            "start": str(X.index.min().date()),
            "end": str(X.index.max().date()),
            **{
                k: v
                for k, v in b.items()
                if k
                not in (
                    "theta_hat",
                    "search_adjusted",
                    "subgaussian_lower",
                    "bounded_lower",
                )
            },
            "per_spec": per_spec,
            "best_spec": best,
            "this_spec": per_spec.get(spec_hash),
        }
    return {
        **base,
        "available": True,
        "n_eff": n_eff,
        "ras": ras,
    }


__all__ = [
    "effective_rank",
    "family_stats",
    "load_family_ics",
    "rademacher_complexity",
    "ras_bounds",
]
