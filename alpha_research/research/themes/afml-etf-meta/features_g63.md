# G63: features, not models (DX92), on G49's meta-label (plan and run log)

<!-- 2026-12-07: written by researcher afml-etf-meta, goal G63 (diagnostic study, not a trial; owner direction DX92
"ML 换特征不换模型", assigned by the lead 10:08 SGT). This plan is committed and pushed before any feature build or
fit on real data; results go below the line "Run log", and the plan above it is not edited after the run. -->

Diagnostic, not a trial: no spec, precheck or ledger row; nothing under gates, factory_config, signals or audit.
Training data only, to 2021-12-31. Each family x primary x model is one diagnostic look (s.7); none changes a
recorded verdict and no card may cite one.

## 1. Question

G59 found the bottleneck is persistent signal, not capacity: reversion logistic scores 0.571 in and out of sample;
trend's out-of-sample AUC (0.498-0.515) sits inside the shuffled-label and random-price references. G63 asks: with the
models, settings, label and walk-forward held fixed, does adding one feature family raise the out-of-sample
within-side AUC on the meta-label above G49's baseline features, by more than max(2 SE, 0.01), and above both
references?

## 2. Fixed (nothing here is tuned)

- Events and labels: G59's saved event tables (`data/ml_deliverables/g59/events_{trend,reversion}.parquet`, G49's
  events built on the G48 package to the clock 2021-12-31; trend 45,139 labelled, reversion 16,418). Same rows, same
  order; the family columns are joined on the event date `t0` (and the ETF's asset class).
- Models: G49's, through the G48 package: HGB depth 3 (min leaf 200, 200 iterations, lr 0.03, no early stopping,
  random_state 0) and logistic C 1 (standardised). G59's `Model` class at points d3 and C1.
- Walk-forward: yearly refits 2006-2021, training labels ending before the year start minus 21 sessions,
  uniqueness weights over their mean (G59's `arrays`).
- Reads: G59's within-side AUC (mean of long and short AUC), in sample and out of sample, per year and pooled; log
  loss against the constant training base rate (G59's `reads`).
- Baseline: G49's 7 features per primary. Re-fit in this run as a check: per-year AUCs must equal G59's rows file
  to its precision (5e-11); if not, stop before any family is read.

## 3. Feature families (fixed here, before any data is built)

Every input comes from the research lake through `alpha_research.signals.bundle.load_bundle` (lake only,
PIT, verification-gated; no network). FRED values are dated by availability (`quant_data/pit.py` lags: daily market
series 1 day, UNRATE and PAYEMS 38, CPI and INDPRO 45, ICSA 5). A value enters an event at `t0` only if its
availability date is on or before `t0` (as-of join on the trading calendar). ETF prices are total-return closes at
`t0`, the same information G49's own features use (entry at the event close).

### Family A: cross-asset state (7 features)

Economic reason. The meta-label asks whether this trend or fade trade pays. Trend trades pay when the whole asset
class trends and volatility is calm; they lose in volatility spikes and reversals (time-series momentum crashes).
Fades pay when liquidity providers are paid for risk: after volatility spikes and when the VIX is high (reversal
returns rise with the VIX). The dollar, rates and credit carry risk appetite and funding conditions that move many
ETFs at once, which the 7 per-ETF features cannot see.

| Feature | Definition (at `t0`) | Source and lag |
|---|---|---|
| `class_mom63` | mean over the ETF's asset class of each member's 63-session log total return | ETF prices, close `t0` |
| `class_vol_ratio` | log(class mean of 21-session realised vol / class mean of 252-session realised vol, min 126 sessions) | ETF prices |
| `usdjpy_chg63` | 63-session log change of DEXJPUS (yen per dollar; the only dollar cross covering 1990-2021) | FRED, 1 day |
| `dgs10_chg63` | 63-session change of DGS10 (percentage points) | FRED, 1 day |
| `slope_2s10s` | T10Y2Y level | FRED, 1 day |
| `credit_chg63` | 63-session change of BAA10Y (Baa minus 10y Treasury) | FRED, 1 day |
| `vix_log` | log VIXCLS | FRED, 1 day |

Asset class, from the `bucket` field of `config/universe/core_etfs.yaml` (counts only):
rates = ust_short, ust_belly, ust_intermediate, ust_long, ust_strips, tips, mbs, munis, us_aggregate;
credit = ig_credit, hy_credit, em_debt_usd, em_local_debt, floating_rate, bank_loans, convertibles, preferreds;
commodity = gold, silver, crude_oil, copper, agriculture, broad_commodity, natural_gas, wheat, platinum, palladium;
equity = every other bucket (104 core ETFs: 77 equity, 10 commodity, 9 rates, 8 credit). Members with too little history are skipped; if no member of the class has a value at
`t0`, the all-ETF value is used; if none, 0 (no trend; volatility at its long-run level). The run counts the events
at each step.

### Family B: macro state and surprise (6 features)

Economic reason. Turning points of the cycle (labour market, inflation, policy) change which trades persist:
prices adjust slowly to macro news, so surprises start trends (macro momentum), and tightening or a weakening labour
market raises volatility and breaks existing trends. There is no consensus data in the lake, so "surprise" is the
release against the series' own recent path.

| Feature | Definition (on the availability-dated release series, then carried to `t0`) | Lag |
|---|---|---|
| `unrate_chg3` | UNRATE latest release minus the release 3 months earlier | 38 days |
| `payems_surprise` | latest monthly change of PAYEMS minus the mean of the 12 prior monthly changes, over their SD; clipped to [-5, 5] (a fixed constant, no data used) | 38 days |
| `claims_ratio` | log(mean of the last 4 ICSA releases / mean of the last 52) | 5 days |
| `core_cpi_impulse` | 12-month log change of CPILFESL minus the same 3 releases earlier | 45 days |
| `indpro_yoy` | 12-month log change of INDPRO | 45 days |
| `dff_chg126` | 126-session change of DFF (percentage points) | 1 day |

All six exist from 1990 in the lake, so every event (first `t0` after 1993) has a value; the run asserts this and
stops if not.

### Family C: futures positioning (COT): left out

The brief allows it only once G61 (theme futures-premia) has verified the COT data. At 10:15 SGT it has not, so it
is not built and not counted.

## 4. Runs

Per family F in {A, B}, per primary, per model: the real labels and 20 rotation draws (G59's rotation within ETF x
side, u in [0.1, 0.9], seeds `[20261207, primary, scheme, draw]`, the same draws as G59's floor), with the
features = G49's 7 + F's. The baseline (G49's 7) is re-fitted on real labels only; its floor is G59's, recorded.
Tasks: 4 baseline + 2 families x 2 primaries x 2 models x 21 = 172. Expected wall time 5-10 minutes on 4 workers
(G59's label pass: 84 such tasks in 127 s).

## 5. Reading rule (fixed before any run), per family x primary x model

A family **adds persistent signal** in a cell only if all three hold:
1. Gain over the baseline: mean over the 16 years of (OOS AUC with F - OOS AUC baseline) > max(2 SE, 0.01), SE the
   paired standard error over the 16 years (G59 s.8).
2. Above the shuffled floor: pooled OOS AUC with F above the largest pooled OOS AUC of F's 20 rotation draws.
3. Above the random-price reference: pooled OOS AUC with F above the 95% quantile of G46's strength-0 worlds for
   that primary x model (60 worlds, window to 2021; G59 s.12). Limit: those worlds carry G49's 7 features only.

Otherwise: **does not add**. Per family: "adds" for a primary if it adds for either model. Beside the rule, always
shown: in-sample AUC, the in-sample minus out-of-sample gap, log loss against the constant base rate in and out of
sample, and the family's shuffled in-sample floor.

Chance of a false "adds": under no effect, condition 1 alone fires with about 2.3% per cell (one-sided 2 SE), so
about 17% for at least one of 8 cells; conditions 2 and 3 lower it. A single isolated pass is therefore read as weak,
and the report says so.

## 6. Checks

- Baseline re-fit equals G59's rows (per-year in-sample and out-of-sample AUC, real labels, to 5e-11), else stop.
- Every family value finite at every event after the fallbacks of s.3; counts of fallback use reported.
- No input dated after 2021-12-31 (asserted on the bundle and the event dates).

## 7. Looks

8 diagnostic looks (families A and B x 2 primaries x 2 models), written to `looks.json` by the run before its first
fit, plus one row "re-read, not a look" for the baseline re-fit. They change no verdict; no card may cite them.

## 8. Outputs and limits

- `features_g63.json` (summary, reads, rule outcome per cell), `features_g63_rows.csv.gz` (per-year rows,
  gzip mtime 0), `features_g63.html` (one Plotly figure), `report_g63.md` (Chinese, source tag on every line, an
  intuition line with a real number for each statistic).
- Event tables with the family columns under `data/ml_deliverables/g63/` (git-ignored, rebuilt by the script).
- Limits stated in the report: FRED values are today's vintages shifted by publication lag, not first releases
  (revisions); date-level features are shared by every event on a date, so the effective sample is closer to the
  number of dates than of events; G46's random-price worlds carry no family features.

## Run log

| Time (SGT) | Step | Outcome |
|---|---|---|
| 10:17 | plan and code committed and pushed (978c6ef) | before any build or fit |
| 10:17 | `build` | 45,139 trend and 16,418 reversion events; class values for every event (no fallback); all finite; last event 2021-12-23 |
| 10:17-10:26 | `run` (536 s, 4 workers) | looks.json rows 14-22 written before the first fit; baseline check 64 rows, max gap 5.0e-11, pass; 168 family tasks |
| 10:26 | `page` | `features_g63.html`, checked in a browser |

Results (`features_g63.json`; report `report_g63.md`): by s.5, **neither family adds** for either primary (0 of 8 cells
meet c1; reversion cells meet c2 and c3 only because the baseline already does). Mean out-of-sample gain over the
baseline (paired SE): trend HGB A -0.002 (0.010), B -0.019 (0.013); trend logistic A +0.000 (0.006), B +0.010 (0.010);
reversion HGB A -0.013 (0.008), B +0.000 (0.007); reversion logistic A -0.005 (0.006), B -0.019 (0.009).

Operational note: before this plan was written, a coverage check called `quant_data.api.get_data` and wrote two FRED
series and a coverage file into the main checkout's shared market-data cache (10:10 SGT). G63 reads only the lake.
Reported to the lead; nothing deleted.
