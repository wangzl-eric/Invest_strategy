<!-- research-pack fingerprint: cb74a01f0ee8e8b4 spec: 992ae1dec907 clock: 2025-03-25 -->
# issuance_mix_xs_idea005 — quick screen: **FAIL**

Ideas IDEA-005 · family `rates_curve` · research clock 2025-03-25 · recorded by `backfill-replay` · fingerprint `cb74a01f0ee8e8b4`

Replay every number below with [`notebook.ipynb`](notebook.ipynb) (same stages, same charts); spec: [`signal.yaml`](signal.yaml).

## Hypothesis

Issuance share minus Fed purchase share by curve sector (both as a share of total nominal coupon issuance over 63 sessions), z-scored against each sector's own 3-year history and sign-flipped: the sector with the most abnormal private absorption need scores lowest. Cross-section of SHY / IEF / TLT.

## Thesis

<!-- thesis: 59a738a3fb47 -->

**Economic rationale.** Issuance and the central bank's purchase taper decide which curve sector loses its price-insensitive bid; a tenor whose supply outruns what its mandated buyers can absorb must cheapen until price-sensitive investors take it.

**What it earns — Mispricing.** The losing sector is overpriced while demand-side models ignore issuance mix and the price-insensitive holders (central bank, LDI) set its price; the correction needs balance sheet, negative carry and a multi-quarter horizon, which keeps it unarbitraged.

**When it fails.**

- The central bank resumes purchases and absorbs the supply — proxy `qe_expanding`
- A large level move in rates swamps relative-supply effects — proxy `rates_rising`
- Mandated buyers change how much duration they absorb (a liability or regulatory change) — not measured: no insurer or pension demand series in the lake

Checked against the data: [failtest.md](failtest.md).

## Spec

| | |
|---|---|
| signal_fn | `issuance_private_absorption` |
| scope / kind | cross_sectional / continuous |
| primary horizon / rebalance | 63d / 21d |
| universe | SHY, IEF, TLT |
| inputs | etf_bars: SHY, IEF, TLT; treasury_auctions: 2Y, 3Y, 4Y, 5Y, 7Y, 10Y, 15Y, 20Y, 30Y; fred: TREAS1T5, TREAS5T10, TREAS10Y, DTB3 |
| n_trials (declared) | 6 |
| sample | 2004-04-02 → 2025-03-25 (3 instruments) |
| spec hash | `992ae1dec907` |

## Verdict

| condition | value | threshold | passed |
|---|---|---|---|
| BH-adjusted p (family `rates_curve`) | 1.000 | ≤ 0.067 | no |
| beats every baseline | failed: inverse_vol, momentum_12_1 | equal_weight, inverse_vol, momentum_12_1 | no |
| IC half-life | not defined (IC not positive) | ≥ 21 days | no |

## Primary result

| rank_ic mean | NW t | one-sided p | non-overlapping t | % days positive | n days |
|---|---|---|---|---|---|
| -0.073 | -1.51 | 0.934 | -0.46 | 44.51% | 5214 |

Incremental rank_ic after removing the baselines: — (t —). Joint spanning α of the signal book vs the baselines: -0.56% per year, t -0.67.

![daily IC](report_assets/ic.png)

### By horizon

| horizon | rank_ic mean | NW t | non-overlapping t |
|---|---|---|---|
| 1d | -0.009 | -0.88 | -0.87 |
| 5d | -0.013 | -0.79 | 0.06 |
| 21d | -0.044 | -1.45 | -0.82 |
| 63d | -0.073 | -1.51 | -0.46 |

## Baselines

| baseline | rank_ic mean | spanning α t | beaten |
|---|---|---|---|
| equal_weight | — | — | yes |
| inverse_vol | -0.104 | -0.68 | no |
| momentum_12_1 | -0.077 | -0.84 | no |

![signal vs baselines](report_assets/baselines.png)

## Stability

![IC by fold](report_assets/folds.png)

![IC decay](report_assets/decay.png)

| regime | mean | NW t | n |
|---|---|---|---|
| first_half | -0.116 | -1.60 | 2607 |
| second_half | -0.030 | -0.48 | 2607 |
| high_vol | -0.054 | -0.90 | 2676 |
| low_vol | -0.094 | -1.28 | 2538 |

## Books

Traded at the next open, 5 bp per unit of turnover.

| book | ann. return | ann. vol | Sharpe |
|---|---|---|---|
| signal (net) | -0.69% | 4.26% | -0.16 |
| equal_weight_long | 1.94% | 6.83% | 0.28 |
| top_1 (net) | 0.97% | 7.65% | 0.13 |
| top_minus_ew_net | -0.97% | 5.56% | -0.17 |

![cumulative](report_assets/cumulative.png)

每条线都调到一年 10% 波动，好坏才比得了。倍数：signal ×2.35；equal_weight ×1.46；top_1 ×1.31。

<details><summary>原样：每条线冒的险不一样大，线高不等于更好</summary>

![cumulative, as run](report_assets/cumulative_raw.png)

</details>

## Signal construction

![scores](report_assets/scores.png)

![feature_supply](report_assets/feature_supply.png)

![feature_fed_change](report_assets/feature_fed_change.png)

![feature_private_share](report_assets/feature_private_share.png)

## Reproduce

```bash
jupyter lab alpha_research/research/signals/issuance_mix_xs_idea005/notebook.ipynb
python -m alpha_research.research_pack check alpha_research/research/signals/issuance_mix_xs_idea005/signal.yaml
```
