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

## 2026-12-03 — Block 2: the one real-data look (to 2021-12-31)

Run once at 09:49 SGT from code committed in 5e0aa05 (`run_real.py`, which refuses a second run). Six runs: two targets × three models, fixed settings, 191 test months (2006-01 to 2021-11). Outputs: `data/real_summary.json`, `data/real_oos_scores.csv.gz`, `data/real_posthoc.json`, figures `real_*.png`.

**Cross-section.**
- Out-of-sample mean monthly rank IC: logistic 0.033 ($t$ 1.6), LightGBM 0.045 ($t$ 2.4), XGBoost 0.049 ($t$ 2.6). Against 20 noise seeds of the same model, these are above 95%, 100% and 100% of them (noise p95 0.029 / 0.026 / 0.026).
- In-sample IC: 0.073 / 0.248 / 0.252. The trees lose about four fifths of it out of sample, as they did on noise.
- Quintile spread: 0.27–0.34% a month, $t$ 0.9–1.3, at the 80th–90th percentile of noise. Top-quintile turnover: 0.41 / 0.54 / 0.52 a month, below the noise median of about 0.63, so the scores are stickier than noise.
- IC by year swings from −0.14 (2009) to +0.24 (2017). The negative years are 2009, 2011, 2016 and 2018, which are momentum-crash and turning-point years, the failure condition named in the plan.
- MDA: 12-1 momentum rank and distance to the 52-week high lead in all three models, well above their noise p95. The trees also use raw 12-1 momentum and VIX. The Kalman slope and the macro spreads add nothing.
- **Post hoc (not in the plan; `real_posthoc.json`).** A fixed baseline with no model, each ETF's mean past realised rank, has IC 0.073 ($t$ 4.1), more than any model. Split each model's score into a fixed part (the ETF's mean past score rank) and a timing part (the rest). The fixed part has IC 0.065–0.067; the timing part 0.015 / 0.025 / 0.030 ($t$ 0.8 / 1.6 / 1.9). The models always put FLOT, SHY, MBB, BKLN and AGG at the bottom. So most of the "signal" is the equity-over-short-bond risk premium seen as a rank, not month-to-month skill. The block-1 noise has zero excess drift, so it cannot produce that tilt, and the percentiles against it overstate timing skill. A fair null for a cross-sectional ETF ranking keeps each ETF's drift.

**Meta-label.**
- Uplift (precision minus base rate 0.587): −0.001 / +0.004 / +0.008, at the 55th–70th percentile of noise. The models keep 53% / 41% / 39% of trend-on cells and the kept cells win no more often than all trend-on cells.
- Monthly IC against next-month excess: 0.022 / 0.014 / 0.017, 80th–90th percentile of noise. Hit rate 0.50 / 0.49 / 0.49.
- Sized P&L ($2p$ weights) beats the unsized rule by $t$ 2.1 / 0.9 / 1.0. **Post hoc:** the mean weight $2p$ is 1.17 / 1.13 / 1.12, so the sized book is 12–17% more invested in cells that drift up. With weights scaled to the month's sum (leverage-neutral), the difference is $t$ −0.5 / −0.2 / +0.2. No timing skill.
- This matches trend-meta-ts (VERDICT-017): skipping trend-on cells gives up drift, and these features do not find the cells that lose.

**Precision and hit-rate percentiles are not comparable.** The synthetic base rate is about 0.51 against the real 0.59, so precision sits at the 100th percentile of noise for a trivial reason. Uplift and IC are comparable.

**Lessons for the method.**
- MDA on noise is not zero: a fit leans on some feature by chance, and shuffling it costs a little IC. Read importance against a noise band (`data/mda_noise.json`, 10 seeds).
- Shuffling a macro feature across all rows makes it differ across ETFs in one month. That was caught on a synthetic dry run and fixed before the real run (plan.md, dated).
- A null must keep the premia you know about. Zero drift was right for the detection question in block 1, but too weak as the comparison for a cross-sectional ranking.
- The sizing rule in the plan carried hidden leverage. Fixed-weight comparisons should be scaled to the same exposure.

The signal ledger was not written. `signal_diagnostics` needs a screened spec (signal_id, family, spec_hash), and a knowledge study has none. The look is in `study.yaml` (notes) and here.

## 2026-12-03 — Block 3: report, notebooks, interactive page

- `report.md` (Chinese, insight first): IC, walk-forward, purge, embargo, meta-label, MDA and noise percentile explained in plain words with the study's numbers.
- Executed notebooks: `notebooks/01_synthetic.ipynb` (reruns one noise and one planted seed live, then the 20-seed tables), `02_cross_section.ipynb` and `03_meta_label.ipynb` (replay the saved block-2 outputs; IC recomputed from the saved scores matches the json to four decimals).
- A private interactive page (not in the repo, not shared): pick an ETF, step through months, see each model's score, the realised next-month rank, the month's cross-section, MDA against the noise band and the headline table. It uses only derived monthly numbers from `data/`.
- Study closed: `status: complete`, verdict in `study.yaml`.

## 2026-12-03 — Drift baselines and a drift-only null (lead request, after the block-2 look)

The lead's note arrived after the block-2 look (09:49). The change is in `plan.md`, dated 10:00 SGT and labelled post-look. Real-data models were not refitted. `run_drift.py` ran once at 10:03 (68.6 s); it refuses a second run. Outputs: `data/drift_summary.json`, `data/drift_null_runs.csv`, `figures/real_vs_drift_null.png`.

- Two no-model baselines, scored like the models on the test rows. The 12-1 momentum rank: IC 0.040 ($t$ 1.7), turnover 0.23. The static tilt (expanding mean monthly excess over cash): IC 0.043 ($t$ 2.8), turnover 0.06. The models (0.033 / 0.045 / 0.049) are at most 0.009 above momentum and about level with the static tilt.
- Drift-only null: the block-1 noise seeds plus each ETF's real mean daily excess over cash (mean 3.1 bp, sd 2.4 bp, data to 2021-12-31). No timing signal. Model OOS IC median 0.011 / 0.013 / 0.016; in-sample 0.06 / 0.24 / 0.24.
- Real models against it: IC above 80 / 95 / 100% of seeds, IC $t$ above 80 / 85 / 90%, spread above 70 / 75 / 75%. Momentum baseline 80% (IC), static tilt 30%.
- The drift null is harder than reality for the static tilt: its drift is constant and measured on the full sample, so its static tilt has median IC 0.047 against the real 0.043.
- Reading: the cross-section IC is mostly drift and momentum. Skill beyond them is at most small; 20 seeds cannot place the tree models firmly above the drift null.
