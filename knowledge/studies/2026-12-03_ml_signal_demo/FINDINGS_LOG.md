# FINDINGS_LOG — G38 ML signal demo

<!-- 2026-12-03: created by researcher ml-signal-demo, plan G38 (owner decision DX60). -->

## 2026-12-03 — block 1: synthetic calibration (no real-data model run)

Twenty seeds per world, run through the exact pipeline (`mlsig.py`, `run_synthetic.py`). Results are in `data/synthetic_summary.json` and `data/synthetic_runs.csv`, figures in `figures/syn_*.png`. The test years are 2006 to 2021, with 16 yearly refits.

**On pure noise.**
- Out-of-sample mean rank IC is centred on zero. The noise p95 is 0.029 for logistic, 0.026 for LightGBM and 0.026 for XGBoost.
- In-sample IC on the same noise is 0.057 for logistic and **0.24** for both tree models.
- Meta-label uplift p95 on noise is 0.012 / 0.022 / 0.033. In-sample uplift on noise is 0.07 / 0.23 / 0.23.

**Detection** (share of seeds whose out-of-sample number is above the same model's noise p95):

| World (realised oracle) | logistic | LightGBM | XGBoost |
|---|---|---|---|
| Cross-section, target IC 0.03 (oracle 0.035) | 0.35 | 0.15 | 0.15 |
| Cross-section, target IC 0.06 (oracle 0.070) | **0.80** | 0.70 | 0.70 |
| Meta, uplift 4 pts (oracle 0.040) | 0.50 | 0.20 | 0.10 |
| Meta, uplift 8 pts (oracle 0.084) | 0.70 | **0.85** | 0.65 |

**Reading.**
- The pipeline can tell a planted signal from noise at the strongest strength (stop condition not met).
- At an IC of about 0.035 it misses most of the time.
- The trees' in-sample numbers on noise look like a strong signal and mean nothing.
- The planted cross-section signal is monotone in one feature, so the linear model has the edge there. The trees do best on the meta plant, which is a sign split.

**Plan change, dated in `plan.md`.** The planted $b$ is scaled so the oracle IC matches the target (scale 0.80, from calibration seeds 900–904). The realised oracle came out at 0.070 for the 0.06 target, so the scale is a little high; it is reported as realised.
