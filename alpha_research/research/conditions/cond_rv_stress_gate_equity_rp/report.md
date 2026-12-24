<!-- research-pack fingerprint: 02ddcf19cf00028d spec: c761ce2f5f43 clock: 2025-04-25 -->
# cond_rv_stress_gate_equity_rp — conditional screen: **FAIL**

Ideas (X) IDEA-047 · family `equity_risk_parity` · research clock 2025-04-25 · recorded by `backfill-replay` · fingerprint `02ddcf19cf00028d`

Replay every number below with [`notebook.ipynb`](notebook.ipynb) (same stages, same charts); spec: [`condition.yaml`](condition.yaml).

## Question

Comparator: does switching the equity risk-parity book to cash when SPY's 21-day realised vol exceeds its expanding 97.5th percentile improve its worst 10% of 60/40 months at matched vol?

## Thesis

<!-- thesis: f2cb2ee88c8a -->

**Economic rationale.** Extreme realised volatility marks the state in which vol-targeting and risk-parity books are still selling; stepping out of equities then avoids the part of the crash that forced deleveraging produces. This is the comparator the VIX-term gate must beat.

**What it earns — Risk premium.** The equity risk premium is paid for bearing crash risk; the gate earns by stepping aside while forced deleveraging is still under way and the premium is being realised as losses.

**When it fails.**

- A V-shaped rebound right after the volatility peak — proxy `bear_rebound`
- A policy backstop ends the stress early — proxy `qe_expanding`
- An inflation-driven sell-off in which volatility never reaches the trigger — proxy `rates_rising`

Checked against the data: [failtest.md](failtest.md).

## Spec

| | |
|---|---|
| base Y | `risk_parity` book on SPY, EFA, EEM, EWJ, IWM; cash SGOV, BIL; monthly |
| conditioner X | `rv_stress` · combine `raw` |
| gate rule | threshold: gate = 0 where x > 1, else 1 · one gate from `RV_STRESS` for every instrument |
| primary metric | `crisis_month_mean` (crisis months = worst 10% of SPY 0.6, IEF 0.4 months) |
| costs | ibkr_tiered + 5 bps slippage |
| n_trials (declared) | 3 |
| window | 2008-03-03 → 2025-04-25 (books start 2008-02-29) |
| spec hash | `c761ce2f5f43` |

## Verdict

| condition | value | threshold | passed |
|---|---|---|---|
| BH-adjusted p (family `equity_risk_parity`) | 0.348 | ≤ 0.067 | no |
| gated improves Y (primary delta > 0) | 0.0011 | > 0 | yes |

## Primary result

| metric | gated − ungated | t | one-sided p | n |
|---|---|---|---|---|
| `crisis_month_mean` (vol-matched, per crisis month) | 0.11% | 0.40 | 0.348 | 21 |

Vol matching de-levered the **ungated** book (k = 0.961); mean gate 0.976.

The gate is read at month-end rebalances only. Of the 96 days on which the gate was off, the book was still invested in the risky funds on 43, with 29% of its money in them on average over the 96 days (50% without the gate). (Counted on 2026-12-24 from the saved gate and weights of the recorded run.)

## Books

| | ungated (raw) | gated (raw) | ungated (vol-matched) | gated (vol-matched) |
|---|---|---|---|---|
| Sharpe | 0.217 | 0.235 | 0.217 | 0.235 |
| CAGR | 3.07% | 3.23% | 3.02% | 3.23% |
| volatility | 11.45% | 11.00% | 11.00% | 11.00% |
| max drawdown | -27.58% | -27.58% | -26.60% | -27.58% |

Annual turnover: ungated 0.95, gated 1.19.

![feature_x.rv_stress.rv_and_threshold](report_assets/feature_x.rv_stress.rv_and_threshold.png)

![feature_conditioner_forecast](report_assets/feature_conditioner_forecast.png)

![gate](report_assets/gate.png)

![books](report_assets/books.png)

![drawdown](report_assets/drawdown.png)

每条线都调到一年 10% 波动，好坏才比得了。倍数：ungated ×0.87；gated ×0.91。

<details><summary>原样：每条线冒的险不一样大，线高不等于更好</summary>

![books, as run](report_assets/books_raw.png)

![drawdown, as run](report_assets/drawdown_raw.png)

</details>

## Crisis months

21 months in 14 episodes. Mean return in them: ungated -4.39% vs gated -4.10% raw; -4.21% vs -4.10% at matched vol (paired t 0.40).

| month | benchmark | ungated (vol-matched) | gated (vol-matched) |
|---|---|---|---|
| 2008-10-31 | -9.77% | -6.86% | -1.00% |
| 2022-09-30 | -7.42% | -4.99% | -5.20% |
| 2022-04-30 | -6.93% | -5.01% | -5.21% |
| 2009-02-28 | -6.72% | -2.20% | -2.29% |
| 2009-01-31 | -6.35% | -2.08% | -2.16% |

![crisis months](report_assets/crisis.png)

## Native replay (diagnostic, not part of the verdict)

Both books on the native event-driven engine: whole shares, IBKR per-order fees and minimums, next-open fills, a cash leg, the no-trade band.

| | ungated | gated |
|---|---|---|
| capital | $50,000 | $50,000 |
| Sharpe, review engine (excess) | 0.217 | 0.235 |
| Sharpe, native (excess) | 0.210 | 0.222 |
| tracking error vs review engine (monthly, ann.) | 0.25% | 0.23% |
| orders per year | 49.6 | 48.1 |
| commission, bps of NAV per year | 3.4 | 3.4 |
| mean cash weight | 0.54% | 0.49% |
| max drawdown (native) | -27.20% | -27.21% |

![native](report_assets/native.png)

## Reproduce

```bash
jupyter lab alpha_research/research/conditions/cond_rv_stress_gate_equity_rp/notebook.ipynb
python -m alpha_research.research_pack check alpha_research/research/conditions/cond_rv_stress_gate_equity_rp/condition.yaml
```
