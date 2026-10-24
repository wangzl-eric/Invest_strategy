"""State-dependent mean reversion of log VIX (exploratory, knowledge space).

Created 2026-10-19 (Claude, at the owner's request). Follows FIRV ch.2 (Huggins & Schaller,
*Fixed Income Relative Value Analysis*, 2e — notes in
knowledge/books/2026-03-26_fixed_income_relative_value_analysis_2e/notes/ch02_notes.md):
a constant-parameter OU baseline, then a test of whether drift and diffusion vary with the state.

  1. OU baseline: AR(1) on x = ln VIX mapped to (kappa, mu, sigma) exactly as ``fit_ou`` in the
     book's 01_mean_reversion notebook (dt = 1 session).
  2. Nonparametric drift  m(x) = E[dx | x]   (local-linear kernel regression)
     and diffusion        s2(x) = E[dx^2 | x] (Nadaraya-Watson), Stanton (1997) first-order form.
  3. Chapman-Pearson (2000) check: kernel drift estimates show spurious tail nonlinearity even
     when the truth is linear. Re-run the same estimator on OU paths simulated from the fitted
     baseline (same length, same start) to get a 5-95% envelope under the linear null.
  4. Half-life by starting level: (a) Monte Carlo of the fitted nonparametric diffusion,
     (b) empirical: average realised path of ln VIX after days in each level bucket,
     (c) the OU constant ln2 / kappa.
  5. Half-life by forecast horizon (FIRV ch.2 conditional mean E[x_{t+h}|x_t] = mu + (x_t - mu) e^{-kappa h}):
     regress x_{t+h} on x_t; under OU the implied half-life h ln2 / -ln b_h is the same at every h.
     Same simulated OU paths give the null envelope; a two-speed fit of the autocorrelation
     rho(h) = w b1^h + (1 - w) b2^h describes what the data do instead.

Reads data/inputs.parquet (written by vix_study.py; data stop at 2025-03-25).
Writes data/drift.json (OU fit, half-life tables, drift curve); export_report.py turns it into the
dashboard's CSVs.

Run: PYTHONPATH=. python knowledge/studies/2026-10-18_vix_cross_asset/vix_drift.py
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import curve_fit

OUT = Path(__file__).resolve().parent / "data"
RNG = np.random.default_rng(20261019)
N_NULL = 200  # simulated OU paths for the Chapman-Pearson envelope
N_MC = 4000  # Monte Carlo paths per starting level for the nonparametric half-life
H_MAX = 250  # sessions
HORIZONS = [1, 2, 5, 10, 21, 42, 63, 126, 252]  # sessions


def fit_ou(x: np.ndarray) -> dict:
    """AR(1) -> OU mapping, as in the FIRV ch.2 notebook (dt = 1 session)."""
    x_t, x_tp1 = x[:-1], x[1:]
    a, b = np.linalg.lstsq(
        np.column_stack([np.ones_like(x_t), x_t]), x_tp1, rcond=None
    )[0]
    kappa = -np.log(b)
    mu = a / (1 - b)
    sigma_e = (x_tp1 - a - b * x_t).std(ddof=1)
    sigma = sigma_e * np.sqrt(2 * kappa / (1 - b**2))
    return {
        "a": a,
        "b": b,
        "kappa": kappa,
        "mu": mu,
        "sigma_e": sigma_e,
        "sigma": sigma,
        "half_life": np.log(2) / kappa,
    }


def horizon_half_life(x: np.ndarray) -> np.ndarray:
    """Implied half-life at each horizon: OLS slope b_h of x_{t+h} on x_t, then h ln2 / -ln b_h."""
    out = []
    for k in HORIZONS:
        b = np.polyfit(x[:-k], x[k:], 1)[0]
        out.append(k * np.log(2) / -np.log(b) if 0 < b < 1 else np.nan)
    return np.array(out)


def two_speed(x: np.ndarray) -> dict:
    """Fit rho(h) = w b1^h + (1 - w) b2^h to the autocorrelation of x, lags 1..252."""
    lags = np.arange(1, 253)
    acf = np.array([np.corrcoef(x[:-k], x[k:])[0, 1] for k in lags])
    f = lambda k, w, b1, b2: w * b1**k + (1 - w) * b2**k  # noqa: E731
    (w, b1, b2), _ = curve_fit(
        f, lags, acf, p0=[0.3, 0.8, 0.995], bounds=([0, 0, 0], [1, 1, 1])
    )
    rho = f(np.array(HORIZONS), w, b1, b2)
    return {
        "w_fast": w,
        "hl_fast": np.log(2) / -np.log(b1),
        "hl_slow": np.log(2) / -np.log(b2),
        "max_abs_err": float(np.abs(f(lags, w, b1, b2) - acf).max()),
        "hl_by_horizon": np.array(HORIZONS) * np.log(2) / -np.log(rho),
    }


def kernel_drift(
    x: np.ndarray, grid: np.ndarray, h: float
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Local-linear drift, Nadaraya-Watson second moment, and effective local sample size."""
    xt, dx = x[:-1], np.diff(x)
    u = (xt[None, :] - grid[:, None]) / h
    w = np.exp(-0.5 * u**2)
    d = xt[None, :] - grid[:, None]
    s0, s1, s2 = w.sum(1), (w * d).sum(1), (w * d**2).sum(1)
    t0, t1 = (w * dx).sum(1), (w * d * dx).sum(1)
    drift = (s2 * t0 - s1 * t1) / (s0 * s2 - s1**2)
    m2 = (w * dx**2).sum(1) / s0
    n_eff = s0**2 / (w**2).sum(1)
    return drift, m2, n_eff


def mc_half_life(
    x0: float, eq: float, grid: np.ndarray, drift: np.ndarray, sd: np.ndarray
) -> float:
    """Sessions until E[x_h] - eq first falls to half of x0 - eq, simulating the fitted
    nonparametric diffusion x' = x + m(x) + s(x) z (m, s interpolated; flat beyond the grid).
    """
    x = np.full(N_MC, x0)
    gap0 = x0 - eq
    for h in range(1, H_MAX + 1):
        x = (
            x
            + np.interp(x, grid, drift)
            + np.interp(x, grid, sd) * RNG.standard_normal(N_MC)
        )
        if (x.mean() - eq) / gap0 <= 0.5:
            return float(h)
    return np.nan


def empirical_half_life(
    x: pd.Series, lo: float, hi: float, eq: float
) -> tuple[float, int]:
    """Average realised path of ln VIX after days that start in [lo, hi): first k with
    mean(x_{t+k} - eq) <= mean(x_t - eq) / 2. Overlapping paths; descriptive only."""
    v = x.to_numpy()
    idx = np.where((v[:-H_MAX] >= lo) & (v[:-H_MAX] < hi))[0]
    if len(idx) < 20:
        return np.nan, int(len(idx))
    paths = np.stack([v[i : i + H_MAX + 1] for i in idx]) - eq
    mean_path = paths.mean(0)
    hit = np.where(mean_path / mean_path[0] <= 0.5)[0]
    return (float(hit[0]) if len(hit) else np.nan), int(len(idx))


def main() -> None:
    df = pd.read_parquet(OUT / "inputs.parquet")
    lx = np.log(df["VIX"].dropna())
    x = lx.to_numpy()
    ou = fit_ou(x)

    h = 1.06 * x.std() * len(x) ** -0.2  # Silverman rule of thumb
    grid = np.log(
        np.geomspace(np.exp(np.quantile(x, 0.005)), np.exp(np.quantile(x, 0.998)), 60)
    )
    drift, m2, n_eff = kernel_drift(x, grid, h)
    sd = np.sqrt(np.maximum(m2 - drift**2, 1e-12))
    # equilibrium of the nonparametric drift: the zero crossing nearest the OU mean
    cross = np.where(np.diff(np.sign(drift)) != 0)[0]
    i = cross[np.argmin(np.abs(grid[cross] - ou["mu"]))]
    eq_np = float(
        grid[i] - drift[i] * (grid[i + 1] - grid[i]) / (drift[i + 1] - drift[i])
    )

    # Chapman-Pearson null envelope: same estimator on simulated OU paths
    sims = np.empty((N_NULL, len(grid)))
    sims_h = np.empty((N_NULL, len(HORIZONS)))
    e = RNG.standard_normal((N_NULL, len(x) - 1)) * ou["sigma_e"]
    for k in range(N_NULL):
        p = np.empty(len(x))
        p[0] = x[0]
        for t in range(1, len(x)):
            p[t] = ou["a"] + ou["b"] * p[t - 1] + e[k, t - 1]
        sims[k] = kernel_drift(p, grid, h)[0]
        sims_h[k] = horizon_half_life(p)
    null_lo, null_hi = np.nanquantile(sims, [0.05, 0.95], axis=0)
    drift_ou = ou["a"] + (ou["b"] - 1) * grid
    outside = (drift < null_lo) | (drift > null_hi)
    hl_h = horizon_half_life(x)
    hl_h_lo, hl_h_hi = np.nanquantile(sims_h, [0.05, 0.95], axis=0)
    ts = two_speed(x)

    # half-life by starting level (skip starts too close to equilibrium to define a half-life)
    hl_np = np.array(
        [
            mc_half_life(g, eq_np, grid, drift, sd)
            if abs(g - eq_np) >= 0.15
            else np.nan
            for g in grid
        ]
    )

    edges = [9, 12, 14, 16, 20, 25, 30, 40, 50, 90]
    buckets = []
    for lo, hi in zip(edges[:-1], edges[1:]):
        hl, n = empirical_half_life(lx, np.log(lo), np.log(hi), eq_np)
        mid = float(np.exp(lx[(lx >= np.log(lo)) & (lx < np.log(hi))].median()))
        far = abs(np.log(mid) - eq_np) >= 0.15
        hl_mid = mc_half_life(np.log(mid), eq_np, grid, drift, sd) if far else np.nan
        buckets.append(
            {
                "bucket": f"{lo}–{hi}",
                "vix_median": round(mid, 2),
                "days": n,
                "hl_empirical": hl if far else np.nan,
                "hl_np_model": hl_mid,
                "hl_ou": round(float(ou["half_life"]), 1),
            }
        )

    curve = pd.DataFrame(
        {
            "vix": np.exp(grid).round(2),
            "drift_np_pct": (100 * drift).round(3),
            "drift_ou_pct": (100 * drift_ou).round(3),
            "null_lo_pct": (100 * null_lo).round(3),
            "null_hi_pct": (100 * null_hi).round(3),
            "sd_np_pct": (100 * sd).round(3),
            "sd_ou_pct": round(100 * ou["sigma_e"], 3),
            "local_obs": n_eff.round(0),
            "hl_np": hl_np,
            "hl_ou": round(float(ou["half_life"]), 1),
        }
    )
    fit = {
        "a": ou["a"],
        "b": ou["b"],
        "kappa_per_session": ou["kappa"],
        "mu_log": ou["mu"],
        "mu_vix": float(np.exp(ou["mu"])),
        "sigma_annual": ou["sigma"] * np.sqrt(252),
        "sigma_e": ou["sigma_e"],
        "half_life_ou": ou["half_life"],
        "eq_np_vix": float(np.exp(eq_np)),
        "bandwidth_log": h,
        "n_sessions": len(x),
        "n_null_paths": N_NULL,
        "share_grid_outside_null": float(outside.mean()),
        "start": str(lx.index[0].date()),
        "end": str(lx.index[-1].date()),
        "w_fast": ts["w_fast"],
        "hl_fast": ts["hl_fast"],
        "hl_slow": ts["hl_slow"],
        "two_speed_max_acf_err": ts["max_abs_err"],
        "hl_h1": hl_h[0],
        "hl_h21": hl_h[HORIZONS.index(21)],
        "hl_h252": hl_h[-1],
        "null_hl_h252_hi": hl_h_hi[-1],
    }
    horizon = pd.DataFrame(
        {
            "horizon": HORIZONS,
            "hl_data": hl_h.round(1),
            "null_lo": hl_h_lo.round(1),
            "null_hi": hl_h_hi.round(1),
            "hl_ou": round(float(ou["half_life"]), 1),
            "hl_two_speed": ts["hl_by_horizon"].round(1),
        }
    )

    def records(frame: pd.DataFrame) -> list:
        return frame.astype(object).where(frame.notna(), None).to_dict("records")

    out = {
        "ou": fit,
        "buckets": records(pd.DataFrame(buckets)),
        "horizon": records(horizon),
        "curve": records(curve),
    }
    (OUT / "drift.json").write_text(json.dumps(out, default=float, indent=1) + "\n")
    print(json.dumps(fit, default=float, indent=1))
    print(pd.DataFrame(buckets).to_string(index=False))
    print(horizon.to_string(index=False))
    print(curve.iloc[::4].to_string(index=False))


if __name__ == "__main__":
    main()
