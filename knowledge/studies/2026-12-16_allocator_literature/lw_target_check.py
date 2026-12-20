"""Made-up sleeves, no market data (G140, 2026-12-16): does Ledoit-Wolf to a scaled identity bias ERC weights?

Seven sleeves with very different volatilities (the numbers below are invented, chosen to look like a book of
equity, bond, credit, commodity, trend and carry sleeves). 300 draws of 252 daily returns each. ERC weights from
the true covariance, the sample covariance, Ledoit-Wolf on the covariance (what alpha_research/portfolio/allocator.py
does) and Ledoit-Wolf on the correlation (standardise first, shrink, scale back).

Run: PYTHONPATH=. python knowledge/studies/2026-12-16_allocator_literature/lw_target_check.py
"""

import numpy as np
from sklearn.covariance import ledoit_wolf

from alpha_research.portfolio.allocator import erc_weights

VOL = np.array([0.16, 0.06, 0.05, 0.07, 0.15, 0.10, 0.03])  # invented annual vols
N_DRAWS, T = 300, 252


def main(seed: int = 0) -> dict:
    rng = np.random.default_rng(seed)
    n = len(VOL)
    corr = np.full((n, n), 0.2)
    np.fill_diagonal(corr, 1.0)
    corr[0, 4] = corr[4, 0] = 0.4
    corr[1, 2] = corr[2, 1] = 0.6
    cov_d = np.outer(VOL, VOL) * corr / 252
    chol = np.linalg.cholesky(cov_d)
    w_true = erc_weights(cov_d * 252)
    out = {"sample": [], "lw_cov": [], "lw_corr": []}
    deltas = []
    for _ in range(N_DRAWS):
        x = rng.standard_normal((T, n)) @ chol.T
        out["sample"].append(erc_weights(np.cov(x.T) * 252))
        lw, d = ledoit_wolf(x)
        deltas.append(d)
        out["lw_cov"].append(erc_weights(lw * 252))
        sd = x.std(0)
        lwz, _ = ledoit_wolf(x / sd)
        out["lw_corr"].append(erc_weights(lwz * np.outer(sd, sd) * 252))
    print("true ERC ", np.round(w_true, 3))
    res = {}
    for k, v in out.items():
        v = np.array(v)
        m = v.mean(0)
        err = float(np.abs(v - w_true).sum(1).mean())
        res[k] = {
            "mean_weights": m.round(3).tolist(),
            "mean_abs_error": round(err, 3),
            "lowest_vol_ratio": round(float(m[-1] / w_true[-1]), 2),
        }
        print(
            f"{k:8s}",
            np.round(m, 3),
            "abs err",
            round(err, 3),
            "lowest-vol sleeve vs true",
            res[k]["lowest_vol_ratio"],
        )
    print("mean LW shrinkage", round(float(np.mean(deltas)), 3))
    return res


if __name__ == "__main__":
    main()
