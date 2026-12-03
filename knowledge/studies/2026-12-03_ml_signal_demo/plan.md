# G38 plan: what an ML-made signal looks like (written before any real-data model run)

<!-- 2026-12-03: written by researcher ml-signal-demo, plan G38 (owner decision DX60). Committed and pushed before any real-data model run; nothing below changes after block 2 starts. -->

## What this is

This is a learning study in the knowledge space. There is no card, screen, condition test, review run, trial slot or pool entry.

The owner asked: "我想试一下机器学习做出来的信号是什么样". The answers to the four questions were:
- "两个都做": both a cross-sectional ranking and a trend meta-label, with one feature set and one CV;
- "合成数据+训练段": synthetic data first, then real data only up to 2021-12-31;
- "再加一个交互网页": a Chinese report and notebooks, plus a private interactive page;
- "现在开始": start now.

The study shows three things:
- what the scores are;
- what drives them;
- how the real out-of-sample numbers compare with what this exact pipeline produces on noise of the same shape.

## Why it could pay (one line per target)

- **Cross-section.** Slow allocators and flows leave momentum, reversal and volatility effects across ETFs. It fails at momentum crashes and turning points. Proxies: the bear state (SPY below its 200-day average), and VIX spikes (VIX at least 1.5 times its 21-day low).
- **Meta-label.** The trend follower loses at turning points (the trend-meta-ts thesis), so a model that sees the turn in the fast signals first can skip those long months. It fails when turns are not visible in the fast signals first. In that case the model gives up drift on the skipped cells (VERDICT-017: break-even $L = 1/\sqrt{p} - 1$).

## Data and the cutoff

- **Universe:** the 104 core ETFs (`config/universe/core_etfs.yaml`, role `core`). The cash names are cash. The panel is unbalanced: an ETF enters at month end $t$ once it has 253 sessions of total-return history, which the 12-1 momentum and the 52-week high need.
- **Prices:** the lake's yfinance daily bars, field `tr_index` only (closes are not split-adjusted, ETF-KI-3). CPER's 2014-12-04 print and the session after it are masked (ETF-KI-2).
- **Macro:** FRED VIXCLS, BAA10Y, T10Y2Y and DTB3, through the research facade (`load_bundle` → `quant_data.research`, PIT with 1-day lags). HY OAS is not used (FRED-KI-1).
- **Cutoff:** every read uses `research_clock = 2021-12-31`, so the loader drops anything later. The last feature month is 2021-11 (its label is December 2021's return). 2022-01 to 2025-09 (confirmation) and 2025-10 on (holdout) stay untouched. Scaling, imputation and calibration use only data at or before the training cutoff of each fit.
- **Sampling:** monthly, at the last trading day of each month.

## Features (22, all from data dated at or before month end $t$)

| # | Name | Definition |
|---|---|---|
| 1 | `mom_1m` | TR return over the last 21 sessions. Last-month reversal is the same number with the opposite sign, so it is not a separate column |
| 2 | `mom_3m` | TR return over 63 sessions |
| 3 | `mom_6m` | TR return over 126 sessions |
| 4 | `mom_12_1` | TR return from session $t-252$ to $t-21$ |
| 5 | `vol_1m` | standard deviation of daily TR returns over 21 sessions, annualised |
| 6 | `vol_6m` | the same over 126 sessions |
| 7 | `mdd_12m` | maximum drawdown of the TR index over 252 sessions |
| 8 | `dist_52wh` | TR index / its 252-session high − 1 |
| 9 | `kf_slope` | Kalman local-linear-trend slope of log TR from the **forward filter only** (never the smoother), divided by the 126-session daily vol |
| 10–18 | `*_rank` | the cross-sectional percentile rank (0 to 1) of 1–9 among the ETFs eligible at $t$ |
| 19 | `vix` | VIXCLS at $t$ |
| 20 | `vix_chg_1m` | VIXCLS at $t$ minus VIXCLS 21 sessions earlier |
| 21 | `baa10y` | BAA10Y at $t$ |
| 22 | `t10y2y` | T10Y2Y at $t$ |

- **Kalman model (fixed, not fitted).** State (level, slope); the observation is log TR.
  - Level noise variance $q_\ell = 0$, slope noise variance $q_s = 10^{-3}\,\sigma_i^2$, observation noise $r = \sigma_i^2$, where $\sigma_i$ is the ETF's 126-session daily vol known at each date (expanding before 126 sessions).
  - The filter starts at each ETF's first total-return day with a diffuse prior (variance $10^{2}$) and runs forward only. Only the filtered slope at $t$ is used.
  - Because nothing is fitted, the "expanding window, filtered values only" rule is met by construction.
- **No regime or EGARCH model is fitted.** VIX level and change carry the market state. If one is added later, it is refit on an expanding window and only its filtered values are used, and that would be a change to this plan, dated.

## Labels

- **Cross-section.**
  - Each month's ETFs are ranked by the next month's TR return (percentile, 0 to 1). The rank is used for the IC.
  - The training label is that rank above the median: 1, else 0.
- **Meta.**
  - Cells are those where the 12-1 excess return is positive, i.e. the trend rule says hold. The excess is the TR return from $t-252$ to $t-21$ minus cash compounded over the same window (DTB3).
  - Label: 1 if next month's TR return minus next month's cash is positive, else 0.
- Every label spans one month, $(t, t+1]$.

## Models (fixed settings; no tuning on real data)

All three are classifiers on the 0/1 label, and the score is the predicted probability.

- **Logistic (linear baseline).** `sklearn LogisticRegression(penalty="l2", C=1.0, max_iter=2000)`. Features are standardised with the training window's mean and sd. Missing values get the training median.
- **LightGBM.** `n_estimators=200, learning_rate=0.03, num_leaves=7, max_depth=3, min_child_samples=200, subsample=0.7, subsample_freq=1, colsample_bytree=0.7, reg_lambda=1.0, random_state=0, verbose=-1`.
- **XGBoost.** `n_estimators=200, learning_rate=0.03, max_depth=3, min_child_weight=50, subsample=0.7, colsample_bytree=0.7, reg_lambda=1.0, tree_method="hist", random_state=0`.

The settings are written here once. Block 1 does not tune them: the synthetic runs only measure what they do. If block 1 showed a setting cannot detect the strongest planted signal, the change would be made on synthetic data only, dated here, before block 2.

## Validation

- **Expanding walk-forward with yearly refits.** Test years are 2006 to 2021: 16 blocks of 12 feature months. The 2021 block's months are 2021-01 to 2021-11.
- **Training data for each test year** with first feature month $t_0$: all feature months $t \le t_0 - 2$.
  - The label of $t_0 - 1$ ends at $t_0$, the test block's first feature date. That row is purged (AFML ch. 7) because its label window meets the test block.
  - One more month is dropped as the embargo.
  - With an expanding window no training data lie after the test block, so the embargo is applied before it. This is the conservative side.
- **In-sample numbers** (the same metrics on the training rows of each fit, from the fit's own predictions) are reported next to the out-of-sample ones.

## Metrics

- **Cross-section.**
  - Monthly rank IC: Spearman correlation between the score and next month's TR return across the eligible ETFs, in months with at least 10 names. Reported as the mean, its $t$ (mean / sd × $\sqrt{n}$), and by year.
  - Quintile spread: top-quintile minus bottom-quintile mean next-month TR return, monthly.
  - Turnover: the share of the top quintile replaced each month.
- **Meta.**
  - Base rate: the share of trend-on cells with label 1.
  - "Kept" cells: predicted probability at or above the training base rate.
  - Precision: the hit rate of kept cells. Uplift: precision minus the base rate.
  - Hit rate (accuracy): kept and label 1, or not kept and label 0.
  - Monthly rank IC of the probability against next-month excess return, in months with at least 5 trend-on cells.
  - Trend P&L: the unsized rule is the equal-weight mean excess return over trend-on cells each month. The sized version weights each cell by $2p$.

## Block 1: synthetic calibration (before any real-data model run)

**Shape.** The synthetic panel copies the real one up to 2021-12-31:
- the same trading days, ETFs and first dates (the availability mask);
- each ETF's daily vol;
- the daily return correlation matrix (pairwise, made positive semi-definite);
- a common volatility-clustering scale, from the cross-sectional median 21-session vol relative to its median.

All of these are measured on real data at or before 2021-12-31. Each synthetic TR earns the real cash rate plus noise, so the excess drift is zero. The macro features are the real series. Features, labels, CV, models and metrics then run through the exact code used in block 2.

**Planted signals** (each in its own world; 20 seeds per world):
- **Cross-section, true IC 0, 0.03, 0.06.** Next month's return gets $b\,z_{i,t}\,\sigma_{i,m}$, where $z$ is the normal score of the cross-sectional rank of `mom_12_1` at $t$ (computed on the synthetic path) and $\sigma_{i,m}$ the monthly vol. The realised oracle IC of $z$ is reported for each seed.
  - *Changed 2026-12-03, block 1, before block 2, synthetic only:* $b$ = target IC × a scale. With $b$ equal to the target, the oracle rank IC came out about 1.7 times the target (0.103 at $b$ 0.06), because the correlated common part of the noise does not move cross-sectional ranks. The scale is set so the mean oracle IC on calibration seeds 900–904 (not evaluation seeds) equals the target. The model settings are unchanged.
- **Meta, hit-rate uplift 0, 4, 8 points.** On trend-on cells, next month's return gets $\pm d\,\sigma_{i,m}$: $+d$ when `mom_1m` > 0, $-d$ otherwise, with $d = \Phi^{-1}(0.5 + u)$. A rule that keeps exactly the `mom_1m` > 0 cells then has a hit rate about $u$ above 0.5. The realised oracle uplift is reported for each seed.
- The IC-0 and uplift-0 worlds are the same pure-noise world. Both targets are run on it.

**Outputs** (`data/synthetic_summary.json`, `data/synthetic_runs.csv`, figures under `figures/`):
- the null distribution (pure-noise world) of out-of-sample IC, hit rate, uplift and long-short spread, per model;
- the detection rate at each planted strength: the share of seeds whose out-of-sample IC (cross-section) or uplift (meta) is above the null's 95th percentile for the same model;
- in-sample against out-of-sample on pure noise: how good a fit looks in-sample when there is nothing to find.

**Stop condition.** If no model detects the strongest planted signal (IC 0.06, uplift 8 points) in at least half the seeds, the pipeline cannot tell signal from noise. That is the result, and block 2 waits for the lead.

## Block 2: the real-data look (outputs fixed now)

There is one run per target (cross-section, meta) and per model (logistic, LightGBM, XGBoost), with the settings above.

- Out-of-sample IC by year.
  - Cross-section: quintile spread and turnover.
  - Meta: hit rate, precision, uplift, and the sized trend P&L next to the unsized rule.
- Feature importance on out-of-sample data: MDA (AFML ch. 8). Each feature is permuted within the test block's months, and the drop in the block's mean IC is measured, averaged over test years. SHAP is optional.
  - *Detail fixed 2026-12-03, before the real-data run, from a dry run on a synthetic noise panel:* an ETF feature is shuffled across ETFs within each month. A macro feature has one value per month, so a within-month shuffle would do nothing; its monthly values are shuffled across the block's months and stay constant within a month. Shuffling across all of the block's rows was tried on noise and rejected: it makes a macro value differ across ETFs in the same month, which never happens in the data, and it made the macro features look most important on pure noise. Five shuffles per feature and block. The same MDA on ten pure-noise panels (block-1 seeds 0–9, `data/mda_noise.json`) gives each feature's noise band; a real importance is read against it.
- The score heatmap (ETF by month).
- Every headline number placed against the block-1 null: its percentile among the pure-noise seeds for the same model and metric.
- *Added 2026-12-03 10:00 SGT at the lead's request, **after** the block-2 look (09:49); cross-section only:*
  - **Two no-model baselines**, scored like the models on the same test rows (2006-01 to 2021-11, eligible ETFs), with IC, $t$, quintile spread, turnover and the null percentiles:
    - (a) the plain 12-1 momentum rank (`mom_12_1`);
    - (b) a static tilt: each ETF's expanding-window mean monthly excess return over cash (month-end TR over compounded DTB3), from its first full month up to $t$ (data at or before $t$ only), same eligibility rule.
    - These were not in the plan when the models' numbers were first seen. They have no free parameter, so they leave no room for choice, but the report labels them as added after the look.
  - **A drift-only null world** (synthetic only, no planted signal). Each ETF earns its real mean daily excess return over cash, measured on data at or before 2021-12-31, on top of the block-1 noise. 20 seeds (the block-1 noise seeds' numbers, with the drift added), all three models and both baselines. The real headline numbers are placed against it as well as against the pure-noise null.
  - The meta target is unchanged: uplift over the base rate already nets out drift. The sized vs unsized P&L does too once leverage is matched (block-2 post-hoc note).
- **The look is recorded once.** It goes in `study.yaml`, in the report, and in the signal ledger if the ledger can log a look that is not a trial (otherwise the lead is told). Any later card that uses these features on this panel counts this look.

## Not done here

- Data after 2021-12-31.
- Hyperparameter search on real data.
- `signals screen`, `signals condition`, `review run`.
- An IDEAS card.
- Pool, `factory_config`, gates.
- Paid data.
- Notion.
