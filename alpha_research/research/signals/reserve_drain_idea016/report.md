<!-- research-pack fingerprint: a7a1794d5ba8ea60 spec: 260533001efe clock: 2025-03-25 -->
# reserve_drain_idea016 — quick screen: **FAIL**

Ideas IDEA-016 · family `macro_regime` · research clock 2025-03-25 · recorded by `backfill-replay` · fingerprint `a7a1794d5ba8ea60`

Replay every number below with [`notebook.ipynb`](notebook.ipynb) (same stages, same charts); spec: [`signal.yaml`](signal.yaml).

## Hypothesis

One-year change of Fed reserve balances over total assets of all commercial banks, in percentage points (the card's drain unit). The same score on every equity and duration ETF: positive = reserves growing faster than bank balance sheets. Quarterly horizon, monthly rebalance.

## Thesis

<!-- thesis: dce8aa7204b7 -->

**Economic rationale.** Currency and the Treasury's cash balance grow with the economy and are senior claims on the Fed's assets, so a flat balance sheet drains reserves by identity, and banks' reserve needs grow with their assets; 'no change' is a tightening of liquidity.

**What it earns — Mispricing.** Liquidity conditions are mispriced by a market that reads policy in balance-sheet-size units, where a flat print looks neutral although reserves per unit of bank assets are falling.

**When it fails.**

- The Fed grows its balance sheet again — proxy `qe_expanding`
- Policy-rate moves dominate liquidity effects — proxy `hiking_cycle`
- Treasury cash-balance swings add or drain reserves faster than the identity's trend — not measured: no Treasury-cash-balance regime proxy; its effect is inside the identity

Checked against the data: [failtest.md](failtest.md).

## Spec

| | |
|---|---|
| signal_fn | `reserve_drain` |
| scope / kind | time_series / continuous |
| primary horizon / rebalance | 63d / 21d |
| universe | SPY, IWM, EFA, EEM, IEF, TLT |
| inputs | etf_bars: SPY, IWM, EFA, EEM, IEF, TLT; fred: WRESBAL, TLAACBW027SBOG, DTB3 |
| n_trials (declared) | 16 |
| sample | 2006-01-18 → 2025-03-25 (6 instruments) |
| spec hash | `260533001efe` |

## Verdict

| condition | value | threshold | passed |
|---|---|---|---|
| BH-adjusted p (family `macro_regime`) | 0.173 | ≤ 0.067 | no |
| beats every baseline | failed: equal_weight, inverse_vol | equal_weight, inverse_vol, momentum_12_1 | no |
| IC half-life | 113.4 days | ≥ 21 days | yes |

## Primary result

| ic mean | NW t | one-sided p | non-overlapping t | % days positive | n days |
|---|---|---|---|---|---|
| 0.148 | 2.30 | 0.011 | 1.75 | 52.28% | 4763 |

Incremental ic after removing the baselines: 0.182 (t 2.78). Joint spanning α of the signal book vs the baselines: 0.74% per year, t 0.28.

![daily IC](report_assets/ic.png)

### By horizon

| horizon | ic mean | NW t | non-overlapping t |
|---|---|---|---|
| 1d | 0.024 | 2.45 | 2.45 |
| 5d | 0.056 | 2.97 | 2.52 |
| 21d | 0.103 | 2.54 | 2.05 |
| 63d | 0.148 | 2.30 | 1.75 |

## Baselines

| baseline | ic mean | spanning α t | beaten |
|---|---|---|---|
| equal_weight | 0.182 | -0.25 | no |
| inverse_vol | 0.145 | -0.05 | no |
| momentum_12_1 | 0.002 | 0.50 | yes |

![signal vs baselines](report_assets/baselines.png)

## Stability

![IC by fold](report_assets/folds.png)

![IC decay](report_assets/decay.png)

| regime | mean | NW t | n |
|---|---|---|---|
| first_half | 0.255 | 2.77 | 2382 |
| second_half | 0.042 | 0.48 | 2381 |
| high_vol | 0.311 | 2.72 | 2373 |
| low_vol | -0.014 | -0.33 | 2390 |

## Books

Traded at the next open, 5 bp per unit of turnover.

| book | ann. return | ann. vol | Sharpe |
|---|---|---|---|
| signal (net) | 1.01% | 12.82% | 0.08 |
| equal_weight_long | 5.72% | 12.81% | 0.45 |
| long_flat (net) | 3.37% | 10.24% | 0.33 |

![cumulative](report_assets/cumulative.png)

每条线都调到一年 10% 波动，好坏才比得了。倍数：signal ×0.78；equal_weight ×0.78；long_flat ×0.98。

<details><summary>原样：每条线冒的险不一样大，线高不等于更好</summary>

![cumulative, as run](report_assets/cumulative_raw.png)

</details>

## Signal construction

![scores](report_assets/scores.png)

![feature_reserve_ratio](report_assets/feature_reserve_ratio.png)

## Reproduce

```bash
jupyter lab alpha_research/research/signals/reserve_drain_idea016/notebook.ipynb
python -m alpha_research.research_pack check alpha_research/research/signals/reserve_drain_idea016/signal.yaml
```
