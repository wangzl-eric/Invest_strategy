<!-- research-pack fingerprint: 56495691f08b8f45 spec: 75f68e9a2edb clock: 2025-04-25 -->
# cond_vix_term_gate_equity_rp — conditional screen: **FAIL**

Ideas (X) IDEA-047 · family `equity_risk_parity` · research clock 2025-04-25 · recorded by `backfill-replay` · fingerprint `56495691f08b8f45`

Replay every number below with [`notebook.ipynb`](notebook.ipynb) (same stages, same charts); spec: [`condition.yaml`](condition.yaml); results write-up: [`results.md`](results.md).

## Question

Does switching the equity risk-parity book to cash when VIX/VIX3M > 1.10 improve its worst 10% of 60/40 months at matched volatility? Primary: gated minus vol-matched ungated mean over those months, one-sided paired t, BH in the equity_risk_parity family. Read beside the realised-vol comparator: if the comparator does as well, the term structure adds nothing (VERDICT-002).

## Thesis

<!-- thesis: d8c249d7be30 -->

**Economic rationale.** Front-month index protection is bought by forced hedgers — vol targeters, risk-parity books, short-gamma dealers — who must hedge now; a deep VIX/VIX3M inversion means forced demand is still arriving faster than it is absorbed, so deleveraging has not finished.

**What it earns — Risk premium.** The equity risk premium is paid for bearing crash risk; the gate earns by stepping aside while forced deleveraging is still under way and the premium is being realised as losses.

**When it fails.**

- A V-shaped rebound right after the deepest inversion — proxy `bear_rebound`
- A policy backstop cuts the stress short — proxy `qe_expanding`
- Short, sharp spikes that reverse before the gate re-enters — proxy `vol_spike`

Checked against the data: [failtest.md](failtest.md).

## Spec

| | |
|---|---|
| base Y | `risk_parity` book on SPY, EFA, EEM, EWJ, IWM; cash SGOV, BIL; monthly |
| conditioner X | `vix_term_ratio` · combine `raw` |
| gate rule | threshold: gate = 0 where x > 1.1, else 1 · one gate from `VIX_TERM` for every instrument |
| primary metric | `crisis_month_mean` (crisis months = worst 10% of SPY 0.6, IEF 0.4 months) |
| costs | ibkr_tiered + 5 bps slippage |
| n_trials (declared) | 3 |
| window | 2008-01-02 → 2025-04-25 (books start 2007-12-31) |
| spec hash | `75f68e9a2edb` |

## Verdict

| condition | value | threshold | passed |
|---|---|---|---|
| BH-adjusted p (family `equity_risk_parity`) | 0.475 | ≤ 0.067 | no |
| gated improves Y (primary delta > 0) | 0.0027 | > 0 | yes |

## Primary result

| metric | gated − ungated | t | one-sided p | n |
|---|---|---|---|---|
| `crisis_month_mean` (vol-matched, per crisis month) | 0.27% | 0.48 | 0.317 | 21 |

Vol matching de-levered the **ungated** book (k = 0.877); mean gate 0.976.

## Books

| | ungated (raw) | gated (raw) | ungated (vol-matched) | gated (vol-matched) |
|---|---|---|---|---|
| Sharpe | 0.192 | 0.283 | 0.192 | 0.283 |
| CAGR | 2.79% | 3.61% | 2.66% | 3.61% |
| volatility | 11.46% | 10.05% | 10.05% | 10.05% |
| max drawdown | -27.58% | -18.46% | -24.49% | -18.46% |

Annual turnover: ungated 0.94, gated 1.22.

![feature_x.vix_term_ratio.vix_levels](report_assets/feature_x.vix_term_ratio.vix_levels.png)

![feature_conditioner_forecast](report_assets/feature_conditioner_forecast.png)

![gate](report_assets/gate.png)

![books](report_assets/books.png)

![drawdown](report_assets/drawdown.png)

每条线都调到一年 10% 波动，好坏才比得了。倍数：ungated ×0.87；gated ×1.00。

<details><summary>原样：每条线冒的险不一样大，线高不等于更好</summary>

![books, as run](report_assets/books_raw.png)

![drawdown, as run](report_assets/drawdown_raw.png)

</details>

## Crisis months

21 months in 14 episodes. Mean return in them: ungated -4.39% vs gated -3.56% raw; -3.83% vs -3.56% at matched vol (paired t 0.48).

| month | benchmark | ungated (vol-matched) | gated (vol-matched) |
|---|---|---|---|
| 2008-10-31 | -9.77% | -6.23% | -1.00% |
| 2022-09-30 | -7.42% | -4.54% | -5.20% |
| 2022-04-30 | -6.93% | -4.57% | -5.21% |
| 2009-02-28 | -6.72% | -2.01% | -2.29% |
| 2009-01-31 | -6.35% | -1.89% | -2.16% |

![crisis months](report_assets/crisis.png)

## Native replay (diagnostic, not part of the verdict)

Both books on the native event-driven engine: whole shares, IBKR per-order fees and minimums, next-open fills, a cash leg, the no-trade band.

| | ungated | gated |
|---|---|---|
| capital | $50,000 | $50,000 |
| Sharpe, review engine (excess) | 0.192 | 0.283 |
| Sharpe, native (excess) | 0.183 | 0.271 |
| tracking error vs review engine (monthly, ann.) | 0.25% | 0.24% |
| orders per year | 50.7 | 47.9 |
| commission, bps of NAV per year | 3.6 | 3.5 |
| mean cash weight | 0.55% | 0.46% |
| max drawdown (native) | -27.19% | -18.10% |

![native](report_assets/native.png)

## Reproduce

```bash
jupyter lab alpha_research/research/conditions/cond_vix_term_gate_equity_rp/notebook.ipynb
python -m alpha_research.research_pack check alpha_research/research/conditions/cond_vix_term_gate_equity_rp/condition.yaml
```
