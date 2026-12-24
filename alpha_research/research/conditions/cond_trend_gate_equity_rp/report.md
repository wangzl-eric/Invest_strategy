<!-- research-pack fingerprint: b79089dc67b51f18 spec: 1466c375f901 clock: 2025-04-24 -->
# cond_trend_gate_equity_rp — conditional screen: **PASS**

Ideas (X) IDEA-037 · family `equity_risk_parity` · research clock 2025-04-24 · recorded by `backfill-replay` · fingerprint `b79089dc67b51f18`

Replay every number below with [`notebook.ipynb`](notebook.ipynb) (same stages, same charts); spec: [`condition.yaml`](condition.yaml); pre-registration: [`preregistration.md`](preregistration.md); results write-up: [`results.md`](results.md).

## Question

Does the Track A trend gate (gate = clip(ew_z(ewmac_multi, breakout_multi), 0, 2) / 2 per ETF, the gated-out weight parked in SGOV/BIL) improve an equity risk-parity book in the worst 10% of 60/40 months at matched volatility? Primary: gated minus vol-matched ungated mean return over those months, one-sided paired t, BH in the equity_risk_parity family.

## Thesis

<!-- thesis: a5c39c980c49 -->

**Economic rationale.** Equity losses in slow bear markets persist because investors and hedgers react late; a trend gate steps out of an equity sleeve once its trend turns, cutting the long declines in which most crisis-month losses occur.

**What it earns — Risk premium.** The equity risk premium, timed: trend's crisis payoff comes from stepping aside while the crash risk the premium pays for is being realised, at the cost of whipsaws in choppy markets.

**When it fails.**

- A sharp rebound after a bear market (a momentum crash) — proxy `bear_rebound`
- A crash shorter than the lookback — proxy `vol_spike`
- Choppy, trendless markets — not measured: no trend-strength proxy that does not reuse the signal itself

Checked against the data: [failtest.md](failtest.md).

## Spec

| | |
|---|---|
| base Y | `risk_parity` book on SPY, EFA, EEM, EWJ, IWM; cash SGOV, BIL; monthly |
| conditioner X | `ewmac_multi`, `breakout_multi` · combine `ew_z` |
| gate rule | scale: gate = (clip(x, 0, 2) − 0) / 2 |
| primary metric | `crisis_month_mean` (crisis months = worst 10% of SPY 0.6, IEF 0.4 months) |
| costs | ibkr_tiered + 5 bps slippage |
| n_trials (declared) | 3 |
| window | 2004-05-03 → 2025-04-24 (books start 2004-04-30) |
| spec hash | `1466c375f901` |

## Verdict

| condition | value | threshold | passed |
|---|---|---|---|
| BH-adjusted p (family `equity_risk_parity`) | 0.027 | ≤ 0.067 | yes |
| gated improves Y (primary delta > 0) | 0.0070 | > 0 | yes |

## Primary result

| metric | gated − ungated | t | one-sided p | n |
|---|---|---|---|---|
| `crisis_month_mean` (vol-matched, per crisis month) | 0.70% | 2.53 | 0.009 | 26 |

Vol matching de-levered the **ungated** book (k = 0.410); mean gate 0.390.

Note, 2026-12-23: matching volatility does not match stock exposure (beta 0.19 against 0.32). At equal beta the crisis-month gain is about zero (−0.04% a month, t −0.2), so read the gate as cutting stock exposure in downtrends.

The gate is read at month-end rebalances only. Of the 7,695 fund-days on which a fund's gate was off, the book still held that fund (over 1% of its money) on 1,366, with 0.7% of its money in it on average over those fund-days (11% without the gate). (Counted on 2026-12-24 from the saved gate and weights of the recorded run.)

## Books

| | ungated (raw) | gated (raw) | ungated (vol-matched) | gated (vol-matched) |
|---|---|---|---|---|
| Sharpe | 0.282 | 0.275 | 0.282 | 0.275 |
| CAGR | 4.27% | 2.84% | 2.87% | 2.84% |
| volatility | 11.34% | 4.64% | 4.65% | 4.64% |
| max drawdown | -27.58% | -10.54% | -11.94% | -10.54% |

Annual turnover: ungated 0.91, gated 3.00.

![feature_x0.ewmac_multi.ewmac_8](report_assets/feature_x0.ewmac_multi.ewmac_8.png)

![feature_x0.ewmac_multi.ewmac_16](report_assets/feature_x0.ewmac_multi.ewmac_16.png)

![feature_x0.ewmac_multi.ewmac_32](report_assets/feature_x0.ewmac_multi.ewmac_32.png)

![feature_x0.ewmac_multi.ewmac_64](report_assets/feature_x0.ewmac_multi.ewmac_64.png)

![feature_x1.breakout_multi.breakout_20](report_assets/feature_x1.breakout_multi.breakout_20.png)

![feature_x1.breakout_multi.breakout_40](report_assets/feature_x1.breakout_multi.breakout_40.png)

![feature_x1.breakout_multi.breakout_80](report_assets/feature_x1.breakout_multi.breakout_80.png)

![feature_x1.breakout_multi.breakout_160](report_assets/feature_x1.breakout_multi.breakout_160.png)

![feature_x1.breakout_multi.breakout_320](report_assets/feature_x1.breakout_multi.breakout_320.png)

![feature_conditioner_forecast](report_assets/feature_conditioner_forecast.png)

![gate](report_assets/gate.png)

![books](report_assets/books.png)

![drawdown](report_assets/drawdown.png)

每条线都调到一年 10% 波动，好坏才比得了。倍数：ungated ×0.88；gated ×2.15。

<details><summary>原样：每条线冒的险不一样大，线高不等于更好</summary>

![books, as run](report_assets/books_raw.png)

![drawdown, as run](report_assets/drawdown_raw.png)

</details>

## Crisis months

26 months in 18 episodes. Mean return in them: ungated -4.12% vs gated -0.89% raw; -1.59% vs -0.89% at matched vol (paired t 2.53).

| month | benchmark | ungated (vol-matched) | gated (vol-matched) |
|---|---|---|---|
| 2008-10-31 | -9.77% | -2.82% | -0.26% |
| 2022-09-30 | -7.42% | -2.00% | 0.24% |
| 2022-04-30 | -6.93% | -2.12% | -0.43% |
| 2009-02-28 | -6.72% | -0.93% | -0.00% |
| 2009-01-31 | -6.35% | -0.88% | 0.20% |

![crisis months](report_assets/crisis.png)

## Native replay (diagnostic, not part of the verdict)

Both books on the native event-driven engine: whole shares, IBKR per-order fees and minimums, next-open fills, a cash leg, the no-trade band.

| | ungated | gated |
|---|---|---|
| capital | $50,000 | $50,000 |
| Sharpe, review engine (excess) | 0.282 | 0.276 |
| Sharpe, native (excess) | 0.278 | 0.262 |
| tracking error vs review engine (monthly, ann.) | 0.25% | 0.13% |
| orders per year | 47.1 | 50.8 |
| commission, bps of NAV per year | 2.6 | 4.5 |
| mean cash weight | 4.49% | 9.37% |
| max drawdown (native) | -27.15% | -10.10% |

![native](report_assets/native.png)

## Reproduce

```bash
jupyter lab alpha_research/research/conditions/cond_trend_gate_equity_rp/notebook.ipynb
python -m alpha_research.research_pack check alpha_research/research/conditions/cond_trend_gate_equity_rp/condition.yaml
```
