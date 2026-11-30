# UP-22 blast radius: the IS/OOS kill input on recorded reviews

Old input: walk-forward OOS mean ÷ full Sharpe. New input (DX43): validation ÷ train Sharpe on the fixed split, threshold unchanged (0.5). Report only: no recorded verdict is changed. *Gate verdict* re-derives KILL / PASS / REVISE from the recorded gates and kills; the *recorded* label also carries overrides (FORCED, NON_TRADABLE).

| run | strategy | recorded | full Sharpe | old ratio | train Sh | valid Sh | new ratio | gate verdict old → new |
|---|---|---|---|---|---|---|---|---|
| `0f63c0e1` | sector_rotation_v1 | REVISE | 0.84 | — | 0.88 | 0.39 | 0.44 | **REVISE → KILL** |
| `20d2ae78` | vol_conditioned_reversal_v1 | NON_TRADABLE | -0.30 | — | -0.22 | -0.90 | — | KILL → KILL |
| `611aceeb` | vol_conditioned_reversal_v1 | REVISE | -0.97 | — | -0.94 | -2.32 | — | REVISE → REVISE |
| `869aeb07` | sector_rotation_v1 | REVISE | 0.85 | — | 0.89 | 0.38 | 0.43 | **REVISE → KILL** |
| `995752b0` | vol_conditioned_reversal_v1 | REVISE | -0.97 | — | -0.94 | -2.32 | — | REVISE → REVISE |
| `cc1feaca` | rp_trend_book_v1 | FORCED | 0.48 | 0.32 | 0.61 | -0.27 | -0.44 | KILL → KILL |
| `d8cba4eb` | rp_trend_book_v1 | FORCED | 0.52 | 0.48 | 0.64 | -0.12 | -0.19 | KILL → KILL |
| `dbc75d7c` | sector_rotation_v1 | NON_TRADABLE | 0.75 | 0.79 | 0.88 | 0.33 | 0.38 | KILL → KILL |
| `ee3a7b06` | sector_rotation_v1 | REVISE | 0.84 | — | 0.88 | 0.39 | 0.44 | **REVISE → KILL** |

## Main tables (rebuilt, display only)

### `0f63c0e1` — sector_rotation_v1

## Main Table (DX43)

Fixed split `fixed_calendar`: train 2012-08-01 → 2021-12-31 (2371 days), validation 2022-01-03 → 2026-06-11 (1114 days, report only); test = the final run only. Strategy: integer-share replay (Sharpe 0×: vectorized, no cost). Display baselines: vectorized, flat 5 bps one-way, shift 1, cash at rf; no gate reads them.

**Train**

| | ann. return | vol | Sharpe 0× | MDD | Calmar | target turnover /yr | **Sharpe 1×** |
|---|---|---|---|---|---|---|---|
| **strategy** | 14.4% | 16.1% | 0.85 | -35.1% | 0.41 | — | **0.88** |
| equal-weight baseline (gate baseline) | 13.3% | 15.4% | — | -36.3% | 0.36 | 0.00 | **0.85** |
| benchmark SPY (buy & hold) (benchmark) | 16.3% | 16.3% | — | -33.7% | 0.48 | — | **0.97** |
| SPY buy & hold (display baseline) | 16.3% | 16.3% | 0.97 | -33.7% | 0.48 | 0.00 | **0.97** |
| 60/40 SPY/IEF monthly (display baseline) | 11.0% | 9.2% | 1.11 | -19.1% | 0.57 | 0.00 | **1.11** |
| risk parity (inv 63d vol) (display baseline) | 14.6% | 15.8% | 0.90 | -35.2% | 0.41 | 0.72 | **0.90** |
| simple trend (10m SMA, else BIL) (display baseline) | 9.5% | 9.1% | 0.98 | -14.3% | 0.67 | 2.47 | **0.97** |

**Validation**

| | ann. return | vol | Sharpe 0× | MDD | Calmar | target turnover /yr | **Sharpe 1×** |
|---|---|---|---|---|---|---|---|
| **strategy** | 9.1% | 15.0% | 0.40 | -17.0% | 0.54 | — | **0.39** |
| equal-weight baseline (gate baseline) | 9.8% | 15.2% | — | -19.2% | 0.51 | 0.00 | **0.43** |
| benchmark SPY (buy & hold) (benchmark) | 11.9% | 17.6% | — | -24.5% | 0.49 | — | **0.50** |
| SPY buy & hold (display baseline) | 11.9% | 17.6% | 0.50 | -24.5% | 0.49 | 0.00 | **0.50** |
| 60/40 SPY/IEF monthly (display baseline) | 6.9% | 11.4% | 0.29 | -20.7% | 0.33 | 0.00 | **0.29** |
| risk parity (inv 63d vol) (display baseline) | 8.5% | 14.6% | 0.36 | -18.6% | 0.46 | 0.71 | **0.36** |
| simple trend (10m SMA, else BIL) (display baseline) | 5.1% | 9.3% | 0.18 | -11.6% | 0.44 | 4.81 | **0.15** |

IS/OOS kill input: validation Sharpe 0.39 ÷ train Sharpe 0.88 = **0.44**.

- <span style="color:red">**loses to SPY buy & hold on train: Sharpe 0.88 vs 0.97**</span>
- <span style="color:red">**loses to SPY buy & hold on validation: Sharpe 0.39 vs 0.50**</span>
- <span style="color:red">**loses to 60/40 SPY/IEF monthly on train: Sharpe 0.88 vs 1.11**</span>
- <span style="color:red">**loses to risk parity (inv 63d vol) on train: Sharpe 0.88 vs 0.90**</span>
- <span style="color:red">**loses to simple trend (10m SMA, else BIL) on train: Sharpe 0.88 vs 0.97**</span>

### `20d2ae78` — vol_conditioned_reversal_v1

## Main Table (DX43)

Fixed split `fixed_calendar`: train 1999-05-03 → 2021-12-31 (5706 days), validation 2022-01-03 → 2025-03-25 (809 days, report only); test = the final run only. Strategy: integer-share replay (Sharpe 0×: vectorized, no cost). Display baselines: vectorized, flat 8 bps one-way, shift 1, cash at rf; no gate reads them.

**Train**

| | ann. return | vol | Sharpe 0× | MDD | Calmar | target turnover /yr | **Sharpe 1×** |
|---|---|---|---|---|---|---|---|
| **strategy** | 0.4% | 4.8% | 0.09 | -22.1% | 0.02 | 31.01 | **-0.22** |
| equal-weight baseline (gate baseline) | 7.9% | 16.1% | — | -44.1% | 0.18 | 0.00 | **0.46** |
| benchmark SPY (buy & hold) (benchmark) | 7.7% | 19.6% | — | -55.2% | 0.14 | — | **0.40** |
| SPY buy & hold (display baseline) | 7.7% | 19.6% | 0.40 | -55.2% | 0.14 | 0.00 | **0.40** |
| 60/40 SPY/IEF monthly (display baseline) | 9.1% | 10.7% | 0.76 | -31.4% | 0.29 | 0.00 | **0.76** |
| risk parity (inv 63d vol) (display baseline) | 8.6% | 17.5% | 0.47 | -49.2% | 0.17 | 0.72 | **0.47** |
| simple trend (10m SMA, else BIL) (display baseline) | 6.6% | 8.7% | 0.62 | -14.3% | 0.46 | 2.72 | **0.60** |

**Validation**

| | ann. return | vol | Sharpe 0× | MDD | Calmar | target turnover /yr | **Sharpe 1×** |
|---|---|---|---|---|---|---|---|
| **strategy** | 0.1% | 4.2% | -0.01 | -5.5% | 0.03 | 34.83 | **-0.90** |
| equal-weight baseline (gate baseline) | 7.1% | 15.4% | — | -19.4% | 0.37 | 0.00 | **0.26** |
| benchmark SPY (buy & hold) (benchmark) | 7.7% | 17.4% | — | -24.5% | 0.32 | — | **0.28** |
| SPY buy & hold (display baseline) | 7.7% | 17.4% | 0.28 | -24.5% | 0.32 | 0.00 | **0.28** |
| 60/40 SPY/IEF monthly (display baseline) | 3.6% | 11.4% | 0.02 | -20.7% | 0.18 | 0.00 | **0.02** |
| risk parity (inv 63d vol) (display baseline) | 6.2% | 14.7% | 0.21 | -18.6% | 0.33 | 0.68 | **0.21** |
| simple trend (10m SMA, else BIL) (display baseline) | 3.2% | 9.3% | -0.00 | -11.7% | 0.28 | 4.87 | **-0.04** |

IS/OOS kill input: validation Sharpe -0.90 ÷ train Sharpe -0.22 = **—**.

- <span style="color:red">**loses to SPY buy & hold on train: Sharpe -0.22 vs 0.40**</span>
- <span style="color:red">**loses to SPY buy & hold on validation: Sharpe -0.90 vs 0.28**</span>
- <span style="color:red">**loses to 60/40 SPY/IEF monthly on train: Sharpe -0.22 vs 0.76**</span>
- <span style="color:red">**loses to 60/40 SPY/IEF monthly on validation: Sharpe -0.90 vs 0.02**</span>
- <span style="color:red">**loses to risk parity (inv 63d vol) on train: Sharpe -0.22 vs 0.47**</span>
- <span style="color:red">**loses to risk parity (inv 63d vol) on validation: Sharpe -0.90 vs 0.21**</span>
- <span style="color:red">**loses to simple trend (10m SMA, else BIL) on train: Sharpe -0.22 vs 0.60**</span>
- <span style="color:red">**loses to simple trend (10m SMA, else BIL) on validation: Sharpe -0.90 vs -0.04**</span>

### `611aceeb` — vol_conditioned_reversal_v1

## Main Table (DX43)

Fixed split `fixed_calendar`: train 2012-04-03 → 2021-12-31 (2454 days), validation 2022-01-03 → 2026-06-11 (1114 days, report only); test = the final run only. Strategy: integer-share replay (Sharpe 0×: vectorized, no cost). Display baselines: vectorized, flat 8 bps one-way, shift 1, cash at rf; no gate reads them.

**Train**

| | ann. return | vol | Sharpe 0× | MDD | Calmar | target turnover /yr | **Sharpe 1×** |
|---|---|---|---|---|---|---|---|
| **strategy** | -3.0% | 3.8% | -0.02 | -30.8% | -0.10 | 33.43 | **-0.94** |
| equal-weight baseline (gate baseline) | 12.7% | 15.3% | — | -36.6% | 0.35 | 0.00 | **0.82** |
| benchmark SPY (buy & hold) (benchmark) | 15.5% | 16.2% | — | -33.7% | 0.46 | — | **0.93** |
| SPY buy & hold (display baseline) | 15.5% | 16.2% | 0.93 | -33.7% | 0.46 | 0.00 | **0.93** |
| 60/40 SPY/IEF monthly (display baseline) | 10.8% | 9.2% | 1.10 | -19.1% | 0.56 | 0.00 | **1.10** |
| risk parity (inv 63d vol) (display baseline) | 14.3% | 15.7% | 0.90 | -35.2% | 0.41 | 0.71 | **0.90** |
| simple trend (10m SMA, else BIL) (display baseline) | 10.2% | 9.1% | 1.07 | -14.3% | 0.72 | 2.43 | **1.05** |

**Validation**

| | ann. return | vol | Sharpe 0× | MDD | Calmar | target turnover /yr | **Sharpe 1×** |
|---|---|---|---|---|---|---|---|
| **strategy** | -5.6% | 4.2% | -0.33 | -23.7% | -0.24 | 31.62 | **-2.32** |
| equal-weight baseline (gate baseline) | 9.9% | 15.2% | — | -19.4% | 0.51 | 0.00 | **0.43** |
| benchmark SPY (buy & hold) (benchmark) | 11.9% | 17.6% | — | -24.5% | 0.49 | — | **0.50** |
| SPY buy & hold (display baseline) | 11.9% | 17.6% | 0.50 | -24.5% | 0.49 | 0.00 | **0.50** |
| 60/40 SPY/IEF monthly (display baseline) | 6.9% | 11.4% | 0.29 | -20.7% | 0.33 | 0.00 | **0.29** |
| risk parity (inv 63d vol) (display baseline) | 8.5% | 14.6% | 0.36 | -18.6% | 0.45 | 0.71 | **0.36** |
| simple trend (10m SMA, else BIL) (display baseline) | 4.9% | 9.3% | 0.18 | -11.7% | 0.42 | 4.81 | **0.13** |

IS/OOS kill input: validation Sharpe -2.32 ÷ train Sharpe -0.94 = **—**.

- <span style="color:red">**loses to SPY buy & hold on train: Sharpe -0.94 vs 0.93**</span>
- <span style="color:red">**loses to SPY buy & hold on validation: Sharpe -2.32 vs 0.50**</span>
- <span style="color:red">**loses to 60/40 SPY/IEF monthly on train: Sharpe -0.94 vs 1.10**</span>
- <span style="color:red">**loses to 60/40 SPY/IEF monthly on validation: Sharpe -2.32 vs 0.29**</span>
- <span style="color:red">**loses to risk parity (inv 63d vol) on train: Sharpe -0.94 vs 0.90**</span>
- <span style="color:red">**loses to risk parity (inv 63d vol) on validation: Sharpe -2.32 vs 0.36**</span>
- <span style="color:red">**loses to simple trend (10m SMA, else BIL) on train: Sharpe -0.94 vs 1.05**</span>
- <span style="color:red">**loses to simple trend (10m SMA, else BIL) on validation: Sharpe -2.32 vs 0.13**</span>

### `869aeb07` — sector_rotation_v1

## Main Table (DX43)

Fixed split `fixed_calendar`: train 2012-08-01 → 2021-12-31 (2371 days), validation 2022-01-03 → 2026-06-11 (1114 days, report only); test = the final run only. Strategy: integer-share replay (Sharpe 0×: vectorized, no cost). Display baselines: vectorized, flat 5 bps one-way, shift 1, cash at rf; no gate reads them.

**Train**

| | ann. return | vol | Sharpe 0× | MDD | Calmar | target turnover /yr | **Sharpe 1×** |
|---|---|---|---|---|---|---|---|
| **strategy** | 14.6% | 16.0% | 0.85 | -34.6% | 0.42 | — | **0.89** |
| equal-weight baseline (gate baseline) | 13.3% | 15.4% | — | -36.3% | 0.36 | 0.00 | **0.85** |
| benchmark SPY (buy & hold) (benchmark) | 16.3% | 16.3% | — | -33.7% | 0.48 | — | **0.97** |
| SPY buy & hold (display baseline) | 16.3% | 16.3% | 0.97 | -33.7% | 0.48 | 0.00 | **0.97** |
| 60/40 SPY/IEF monthly (display baseline) | 11.0% | 9.2% | 1.11 | -19.1% | 0.57 | 0.00 | **1.11** |
| risk parity (inv 63d vol) (display baseline) | 14.6% | 15.8% | 0.90 | -35.2% | 0.41 | 0.72 | **0.90** |
| simple trend (10m SMA, else BIL) (display baseline) | 9.5% | 9.1% | 0.98 | -14.3% | 0.67 | 2.47 | **0.97** |

**Validation**

| | ann. return | vol | Sharpe 0× | MDD | Calmar | target turnover /yr | **Sharpe 1×** |
|---|---|---|---|---|---|---|---|
| **strategy** | 9.0% | 15.0% | 0.40 | -17.2% | 0.52 | — | **0.38** |
| equal-weight baseline (gate baseline) | 9.8% | 15.2% | — | -19.2% | 0.51 | 0.00 | **0.43** |
| benchmark SPY (buy & hold) (benchmark) | 11.9% | 17.6% | — | -24.5% | 0.49 | — | **0.50** |
| SPY buy & hold (display baseline) | 11.9% | 17.6% | 0.50 | -24.5% | 0.49 | 0.00 | **0.50** |
| 60/40 SPY/IEF monthly (display baseline) | 6.9% | 11.4% | 0.29 | -20.7% | 0.33 | 0.00 | **0.29** |
| risk parity (inv 63d vol) (display baseline) | 8.5% | 14.6% | 0.36 | -18.6% | 0.46 | 0.71 | **0.36** |
| simple trend (10m SMA, else BIL) (display baseline) | 5.1% | 9.3% | 0.18 | -11.6% | 0.44 | 4.81 | **0.15** |

IS/OOS kill input: validation Sharpe 0.38 ÷ train Sharpe 0.89 = **0.43**.

- <span style="color:red">**loses to SPY buy & hold on train: Sharpe 0.89 vs 0.97**</span>
- <span style="color:red">**loses to SPY buy & hold on validation: Sharpe 0.38 vs 0.50**</span>
- <span style="color:red">**loses to 60/40 SPY/IEF monthly on train: Sharpe 0.89 vs 1.11**</span>
- <span style="color:red">**loses to risk parity (inv 63d vol) on train: Sharpe 0.89 vs 0.90**</span>
- <span style="color:red">**loses to simple trend (10m SMA, else BIL) on train: Sharpe 0.89 vs 0.97**</span>

### `995752b0` — vol_conditioned_reversal_v1

## Main Table (DX43)

Fixed split `fixed_calendar`: train 2012-04-03 → 2021-12-31 (2454 days), validation 2022-01-03 → 2026-06-11 (1114 days, report only); test = the final run only. Strategy: integer-share replay (Sharpe 0×: vectorized, no cost). Display baselines: vectorized, flat 8 bps one-way, shift 1, cash at rf; no gate reads them.

**Train**

| | ann. return | vol | Sharpe 0× | MDD | Calmar | target turnover /yr | **Sharpe 1×** |
|---|---|---|---|---|---|---|---|
| **strategy** | -3.0% | 3.8% | -0.02 | -30.8% | -0.10 | 33.43 | **-0.94** |
| equal-weight baseline (gate baseline) | 12.7% | 15.3% | — | -36.6% | 0.35 | 0.00 | **0.82** |
| benchmark SPY (buy & hold) (benchmark) | 15.5% | 16.2% | — | -33.7% | 0.46 | — | **0.93** |
| SPY buy & hold (display baseline) | 15.5% | 16.2% | 0.93 | -33.7% | 0.46 | 0.00 | **0.93** |
| 60/40 SPY/IEF monthly (display baseline) | 10.8% | 9.2% | 1.10 | -19.1% | 0.56 | 0.00 | **1.10** |
| risk parity (inv 63d vol) (display baseline) | 14.3% | 15.7% | 0.90 | -35.2% | 0.41 | 0.71 | **0.90** |
| simple trend (10m SMA, else BIL) (display baseline) | 10.2% | 9.1% | 1.07 | -14.3% | 0.72 | 2.43 | **1.05** |

**Validation**

| | ann. return | vol | Sharpe 0× | MDD | Calmar | target turnover /yr | **Sharpe 1×** |
|---|---|---|---|---|---|---|---|
| **strategy** | -5.6% | 4.2% | -0.33 | -23.7% | -0.24 | 31.62 | **-2.32** |
| equal-weight baseline (gate baseline) | 9.9% | 15.2% | — | -19.4% | 0.51 | 0.00 | **0.43** |
| benchmark SPY (buy & hold) (benchmark) | 11.9% | 17.6% | — | -24.5% | 0.49 | — | **0.50** |
| SPY buy & hold (display baseline) | 11.9% | 17.6% | 0.50 | -24.5% | 0.49 | 0.00 | **0.50** |
| 60/40 SPY/IEF monthly (display baseline) | 6.9% | 11.4% | 0.29 | -20.7% | 0.33 | 0.00 | **0.29** |
| risk parity (inv 63d vol) (display baseline) | 8.5% | 14.6% | 0.36 | -18.6% | 0.45 | 0.71 | **0.36** |
| simple trend (10m SMA, else BIL) (display baseline) | 4.9% | 9.3% | 0.18 | -11.7% | 0.42 | 4.81 | **0.13** |

IS/OOS kill input: validation Sharpe -2.32 ÷ train Sharpe -0.94 = **—**.

- <span style="color:red">**loses to SPY buy & hold on train: Sharpe -0.94 vs 0.93**</span>
- <span style="color:red">**loses to SPY buy & hold on validation: Sharpe -2.32 vs 0.50**</span>
- <span style="color:red">**loses to 60/40 SPY/IEF monthly on train: Sharpe -0.94 vs 1.10**</span>
- <span style="color:red">**loses to 60/40 SPY/IEF monthly on validation: Sharpe -2.32 vs 0.29**</span>
- <span style="color:red">**loses to risk parity (inv 63d vol) on train: Sharpe -0.94 vs 0.90**</span>
- <span style="color:red">**loses to risk parity (inv 63d vol) on validation: Sharpe -2.32 vs 0.36**</span>
- <span style="color:red">**loses to simple trend (10m SMA, else BIL) on train: Sharpe -0.94 vs 1.05**</span>
- <span style="color:red">**loses to simple trend (10m SMA, else BIL) on validation: Sharpe -2.32 vs 0.13**</span>

### `cc1feaca` — rp_trend_book_v1

## Main Table (DX43)

Fixed split `fixed_calendar`: train 2005-09-01 → 2021-12-31 (4112 days), validation 2022-01-03 → 2025-03-25 (809 days, report only); test = the final run only. Strategy: integer-share replay (Sharpe 0×: vectorized, no cost). Display baselines: vectorized, flat 5 bps one-way, shift 1, cash at rf; no gate reads them.

**Train**

| | ann. return | vol | Sharpe 0× | MDD | Calmar | target turnover /yr | **Sharpe 1×** |
|---|---|---|---|---|---|---|---|
| **strategy** | 2.2% | 1.8% | 0.70 | -5.0% | 0.44 | 3.47 | **0.61** |
| equal-weight baseline (gate baseline) | 4.3% | 9.3% | — | -29.0% | 0.15 | 0.00 | **0.38** |
| benchmark SPY (buy & hold) (benchmark) | 10.8% | 19.6% | — | -55.2% | 0.20 | — | **0.57** |
| SPY buy & hold (display baseline) | 10.8% | 19.6% | 0.57 | -55.2% | 0.20 | 0.00 | **0.57** |
| 60/40 SPY/IEF monthly (display baseline) | 8.9% | 10.9% | 0.74 | -31.4% | 0.28 | 0.00 | **0.74** |
| risk parity (inv 63d vol) (display baseline) | 2.0% | 2.4% | 0.40 | -10.8% | 0.18 | 1.00 | **0.37** |
| simple trend (10m SMA, else BIL) (display baseline) | 4.2% | 5.2% | 0.63 | -8.3% | 0.51 | 1.61 | **0.62** |

**Validation**

| | ann. return | vol | Sharpe 0× | MDD | Calmar | target turnover /yr | **Sharpe 1×** |
|---|---|---|---|---|---|---|---|
| **strategy** | 3.6% | 1.6% | -0.02 | -1.3% | 2.80 | 3.55 | **-0.27** |
| equal-weight baseline (gate baseline) | 4.7% | 8.9% | — | -15.4% | 0.30 | 0.00 | **0.10** |
| benchmark SPY (buy & hold) (benchmark) | 7.7% | 17.4% | — | -24.5% | 0.32 | — | **0.28** |
| SPY buy & hold (display baseline) | 7.7% | 17.4% | 0.28 | -24.5% | 0.32 | 0.00 | **0.28** |
| 60/40 SPY/IEF monthly (display baseline) | 3.6% | 11.4% | 0.02 | -20.7% | 0.18 | 0.00 | **0.02** |
| risk parity (inv 63d vol) (display baseline) | 4.1% | 1.1% | 0.03 | -1.1% | 3.85 | 0.60 | **-0.00** |
| simple trend (10m SMA, else BIL) (display baseline) | 3.7% | 5.6% | -0.03 | -5.8% | 0.64 | 2.10 | **-0.05** |

IS/OOS kill input: validation Sharpe -0.27 ÷ train Sharpe 0.61 = **-0.44**.

- <span style="color:red">**loses to SPY buy & hold on validation: Sharpe -0.27 vs 0.28**</span>
- <span style="color:red">**loses to 60/40 SPY/IEF monthly on train: Sharpe 0.61 vs 0.74**</span>
- <span style="color:red">**loses to 60/40 SPY/IEF monthly on validation: Sharpe -0.27 vs 0.02**</span>
- <span style="color:red">**loses to risk parity (inv 63d vol) on validation: Sharpe -0.27 vs -0.00**</span>
- <span style="color:red">**loses to simple trend (10m SMA, else BIL) on train: Sharpe 0.61 vs 0.62**</span>
- <span style="color:red">**loses to simple trend (10m SMA, else BIL) on validation: Sharpe -0.27 vs -0.05**</span>

### `d8cba4eb` — rp_trend_book_v1

## Main Table (DX43)

Fixed split `fixed_calendar`: train 2005-09-01 → 2021-12-31 (4112 days), validation 2022-01-03 → 2025-03-25 (809 days, report only); test = the final run only. Strategy: integer-share replay (Sharpe 0×: vectorized, no cost). Display baselines: vectorized, flat 5 bps one-way, shift 1, cash at rf; no gate reads them.

**Train**

| | ann. return | vol | Sharpe 0× | MDD | Calmar | target turnover /yr | **Sharpe 1×** |
|---|---|---|---|---|---|---|---|
| **strategy** | 2.7% | 2.5% | 0.71 | -7.0% | 0.38 | 4.32 | **0.64** |
| equal-weight baseline (gate baseline) | 4.3% | 9.3% | — | -29.0% | 0.15 | 0.00 | **0.38** |
| benchmark SPY (buy & hold) (benchmark) | 10.8% | 19.6% | — | -55.2% | 0.20 | — | **0.57** |
| SPY buy & hold (display baseline) | 10.8% | 19.6% | 0.57 | -55.2% | 0.20 | 0.00 | **0.57** |
| 60/40 SPY/IEF monthly (display baseline) | 8.9% | 10.9% | 0.74 | -31.4% | 0.28 | 0.00 | **0.74** |
| risk parity (inv 63d vol) (display baseline) | 2.0% | 2.4% | 0.40 | -10.8% | 0.18 | 1.00 | **0.37** |
| simple trend (10m SMA, else BIL) (display baseline) | 4.2% | 5.2% | 0.63 | -8.3% | 0.51 | 1.61 | **0.62** |

**Validation**

| | ann. return | vol | Sharpe 0× | MDD | Calmar | target turnover /yr | **Sharpe 1×** |
|---|---|---|---|---|---|---|---|
| **strategy** | 3.8% | 2.3% | 0.05 | -2.0% | 1.86 | 4.48 | **-0.12** |
| equal-weight baseline (gate baseline) | 4.7% | 8.9% | — | -15.4% | 0.30 | 0.00 | **0.10** |
| benchmark SPY (buy & hold) (benchmark) | 7.7% | 17.4% | — | -24.5% | 0.32 | — | **0.28** |
| SPY buy & hold (display baseline) | 7.7% | 17.4% | 0.28 | -24.5% | 0.32 | 0.00 | **0.28** |
| 60/40 SPY/IEF monthly (display baseline) | 3.6% | 11.4% | 0.02 | -20.7% | 0.18 | 0.00 | **0.02** |
| risk parity (inv 63d vol) (display baseline) | 4.1% | 1.1% | 0.03 | -1.1% | 3.85 | 0.60 | **-0.00** |
| simple trend (10m SMA, else BIL) (display baseline) | 3.7% | 5.6% | -0.03 | -5.8% | 0.64 | 2.10 | **-0.05** |

IS/OOS kill input: validation Sharpe -0.12 ÷ train Sharpe 0.64 = **-0.19**.

- <span style="color:red">**loses to SPY buy & hold on validation: Sharpe -0.12 vs 0.28**</span>
- <span style="color:red">**loses to 60/40 SPY/IEF monthly on train: Sharpe 0.64 vs 0.74**</span>
- <span style="color:red">**loses to 60/40 SPY/IEF monthly on validation: Sharpe -0.12 vs 0.02**</span>
- <span style="color:red">**loses to risk parity (inv 63d vol) on validation: Sharpe -0.12 vs -0.00**</span>
- <span style="color:red">**loses to simple trend (10m SMA, else BIL) on validation: Sharpe -0.12 vs -0.05**</span>

### `dbc75d7c` — sector_rotation_v1

## Main Table (DX43)

Fixed split `fixed_calendar`: train 2012-08-01 → 2021-12-31 (2371 days), validation 2022-01-03 → 2025-03-25 (809 days, report only); test = the final run only. Strategy: integer-share replay (Sharpe 0×: vectorized, no cost). Display baselines: vectorized, flat 5 bps one-way, shift 1, cash at rf; no gate reads them.

**Train**

| | ann. return | vol | Sharpe 0× | MDD | Calmar | target turnover /yr | **Sharpe 1×** |
|---|---|---|---|---|---|---|---|
| **strategy** | 14.4% | 16.1% | 0.89 | -34.8% | 0.41 | 2.08 | **0.88** |
| equal-weight baseline (gate baseline) | 13.2% | 15.4% | — | -36.3% | 0.36 | 0.00 | **0.85** |
| benchmark SPY (buy & hold) (benchmark) | 16.3% | 16.3% | — | -33.7% | 0.48 | — | **0.97** |
| SPY buy & hold (display baseline) | 16.3% | 16.3% | 0.97 | -33.7% | 0.48 | 0.00 | **0.97** |
| 60/40 SPY/IEF monthly (display baseline) | 11.0% | 9.2% | 1.11 | -19.1% | 0.57 | 0.00 | **1.11** |
| risk parity (inv 63d vol) (display baseline) | 14.4% | 15.7% | 0.90 | -35.2% | 0.41 | 0.72 | **0.90** |
| simple trend (10m SMA, else BIL) (display baseline) | 10.0% | 9.1% | 1.04 | -14.3% | 0.70 | 2.40 | **1.03** |

**Validation**

| | ann. return | vol | Sharpe 0× | MDD | Calmar | target turnover /yr | **Sharpe 1×** |
|---|---|---|---|---|---|---|---|
| **strategy** | 8.3% | 15.2% | 0.33 | -16.8% | 0.49 | 2.04 | **0.33** |
| equal-weight baseline (gate baseline) | 7.0% | 15.4% | — | -19.2% | 0.37 | 0.00 | **0.26** |
| benchmark SPY (buy & hold) (benchmark) | 7.7% | 17.4% | — | -24.5% | 0.32 | — | **0.28** |
| SPY buy & hold (display baseline) | 7.7% | 17.4% | 0.28 | -24.5% | 0.32 | 0.00 | **0.28** |
| 60/40 SPY/IEF monthly (display baseline) | 3.6% | 11.4% | 0.02 | -20.7% | 0.18 | 0.00 | **0.02** |
| risk parity (inv 63d vol) (display baseline) | 6.2% | 14.7% | 0.21 | -18.6% | 0.33 | 0.68 | **0.21** |
| simple trend (10m SMA, else BIL) (display baseline) | 3.4% | 9.3% | -0.00 | -11.5% | 0.30 | 4.87 | **-0.03** |

IS/OOS kill input: validation Sharpe 0.33 ÷ train Sharpe 0.88 = **0.38**.

- <span style="color:red">**loses to SPY buy & hold on train: Sharpe 0.88 vs 0.97**</span>
- <span style="color:red">**loses to 60/40 SPY/IEF monthly on train: Sharpe 0.88 vs 1.11**</span>
- <span style="color:red">**loses to risk parity (inv 63d vol) on train: Sharpe 0.88 vs 0.90**</span>
- <span style="color:red">**loses to simple trend (10m SMA, else BIL) on train: Sharpe 0.88 vs 1.03**</span>

### `ee3a7b06` — sector_rotation_v1

## Main Table (DX43)

Fixed split `fixed_calendar`: train 2012-08-01 → 2021-12-31 (2371 days), validation 2022-01-03 → 2026-06-11 (1114 days, report only); test = the final run only. Strategy: integer-share replay (Sharpe 0×: vectorized, no cost). Display baselines: vectorized, flat 5 bps one-way, shift 1, cash at rf; no gate reads them.

**Train**

| | ann. return | vol | Sharpe 0× | MDD | Calmar | target turnover /yr | **Sharpe 1×** |
|---|---|---|---|---|---|---|---|
| **strategy** | 14.4% | 16.1% | 0.85 | -35.1% | 0.41 | — | **0.88** |
| equal-weight baseline (gate baseline) | 13.3% | 15.4% | — | -36.3% | 0.36 | 0.00 | **0.85** |
| benchmark SPY (buy & hold) (benchmark) | 16.3% | 16.3% | — | -33.7% | 0.48 | — | **0.97** |
| SPY buy & hold (display baseline) | 16.3% | 16.3% | 0.97 | -33.7% | 0.48 | 0.00 | **0.97** |
| 60/40 SPY/IEF monthly (display baseline) | 11.0% | 9.2% | 1.11 | -19.1% | 0.57 | 0.00 | **1.11** |
| risk parity (inv 63d vol) (display baseline) | 14.6% | 15.8% | 0.90 | -35.2% | 0.41 | 0.72 | **0.90** |
| simple trend (10m SMA, else BIL) (display baseline) | 9.5% | 9.1% | 0.98 | -14.3% | 0.67 | 2.47 | **0.97** |

**Validation**

| | ann. return | vol | Sharpe 0× | MDD | Calmar | target turnover /yr | **Sharpe 1×** |
|---|---|---|---|---|---|---|---|
| **strategy** | 9.1% | 15.0% | 0.40 | -17.0% | 0.54 | — | **0.39** |
| equal-weight baseline (gate baseline) | 9.8% | 15.2% | — | -19.2% | 0.51 | 0.00 | **0.43** |
| benchmark SPY (buy & hold) (benchmark) | 11.9% | 17.6% | — | -24.5% | 0.49 | — | **0.50** |
| SPY buy & hold (display baseline) | 11.9% | 17.6% | 0.50 | -24.5% | 0.49 | 0.00 | **0.50** |
| 60/40 SPY/IEF monthly (display baseline) | 6.9% | 11.4% | 0.29 | -20.7% | 0.33 | 0.00 | **0.29** |
| risk parity (inv 63d vol) (display baseline) | 8.5% | 14.6% | 0.36 | -18.6% | 0.46 | 0.71 | **0.36** |
| simple trend (10m SMA, else BIL) (display baseline) | 5.1% | 9.3% | 0.18 | -11.6% | 0.44 | 4.81 | **0.15** |

IS/OOS kill input: validation Sharpe 0.39 ÷ train Sharpe 0.88 = **0.44**.

- <span style="color:red">**loses to SPY buy & hold on train: Sharpe 0.88 vs 0.97**</span>
- <span style="color:red">**loses to SPY buy & hold on validation: Sharpe 0.39 vs 0.50**</span>
- <span style="color:red">**loses to 60/40 SPY/IEF monthly on train: Sharpe 0.88 vs 1.11**</span>
- <span style="color:red">**loses to risk parity (inv 63d vol) on train: Sharpe 0.88 vs 0.90**</span>
- <span style="color:red">**loses to simple trend (10m SMA, else BIL) on train: Sharpe 0.88 vs 0.97**</span>

