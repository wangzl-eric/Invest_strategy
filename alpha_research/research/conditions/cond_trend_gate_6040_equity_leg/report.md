<!-- research-pack fingerprint: 17b0db639d72d11f spec: b536673e126e clock: 2025-09-30 -->
# cond_trend_gate_6040_equity_leg — conditional screen: **FAIL**

| Raw, against cash (DX93) | Sharpe | Return / yr | Max drawdown |
|---|---|---|---|
| Strategy: gated book, next-open fills, net of costs | 0.69 | 5.0% | -11.8% |
| Same-beta hold: 0.11 × SPY + 0.89 × cash | 0.58 | 2.9% | -6.3% |

_Cash = DTB3 as a simple rate per trading session (/252). 2003-05-01 → 2025-09-30, 5,641 sessions. Display only: no gate reads these numbers (DX93)._

Ideas (X) IDEA-086 · family `balanced_6040` · research clock 2025-09-30 · recorded by `condition` · fingerprint `17b0db639d72d11f`

Replay every number below with [`notebook.ipynb`](notebook.ipynb) (same stages, same charts); spec: [`condition.yaml`](condition.yaml).

## Question

Does gating the SPY leg of a 60/40 SPY/IEF book by the recorded Track A trend gate (equal-weight z of ewmac_multi and breakout_multi on SPY, gate = clip(z, 0, 2)/2, the rest of the SPY weight in cash; IEF static) improve the book in the worst 10% of 60/40 months at matched volatility? Primary: gated minus vol-matched ungated mean return over those months, one-sided paired t, BH in the balanced_6040 family. Prior d 0.35 (0.20 to 0.50), manual pass probability 0.350 (27 crisis months in 19 episodes, n_trials 4; 0.243 at the episode count).

## Thesis

<!-- thesis: 70a766a62bf3 -->

**Economic rationale.** The 60/40's worst months are mostly equity-led: 23 of its 27 worst months from 2003-08 to 2025-09 were led by the SPY leg, and the slow and middle equity bears among them ran for months. Investors sell late into persistent declines and hedgers trade on mandate, so a slow bear keeps going, and a trend gate on the equity leg steps out once the decline has persisted, while the bond leg stays in as the flight-to-quality cushion.

**What it earns — Risk premium.** The trend premium: the gate bears whipsaw risk, giving up return in choppy markets and sharp rebounds, and is paid in persistent equity declines, which are this book's crisis months; the static bond leg keeps the cushion that paid in 2007-09 and 2020.

**When it fails.**

- A crash shorter than the gate's lookbacks, starting from calm, finds the gate still on at the trough — proxy `vol_spike`
- A sharp rebound after a bear market whipsaws the gate back in late — proxy `bear_rebound`
- Bond-led crisis months, when stocks and bonds fall together, which the equity gate cannot reach — proxy `stock_bond_corr_positive`
- Choppy, trendless equity markets switch the gate in and out — not measured: no trend-strength proxy that does not reuse the signal itself; the IDEA-086 EDA counted a median of four gate switches a year

Checked against the data: [failtest.md](failtest.md).

## Spec

| | |
|---|---|
| base Y | `fixed_weights` book on SPY, IEF; cash SGOV, BIL; monthly |
| conditioner X | `ewmac_multi`, `breakout_multi` · combine `ew_z` |
| gate rule | scale: gate = (clip(x, 0, 2) − 0) / 2 · gates only SPY |
| primary metric | `crisis_month_mean` (crisis months = worst 10% of SPY 0.6, IEF 0.4 months) |
| costs | ibkr_tiered + 5 bps slippage |
| n_trials (declared) | 4 |
| window | 2003-05-01 → 2025-09-30 (books start 2003-04-30) |
| spec hash | `b536673e126e` |

## Verdict

| condition | value | threshold | passed |
|---|---|---|---|
| BH-adjusted p (family `balanced_6040`) | 0.154 | ≤ 0.067 | no |
| gated improves Y (primary delta > 0) | 0.0049 | > 0 | yes |

## Primary result

| metric | gated − ungated | t | one-sided p | n |
|---|---|---|---|---|
| `crisis_month_mean` (vol-matched, per crisis month) | 0.49% | 1.47 | 0.077 | 27 |

Vol matching de-levered the **ungated** book (k = 0.456); mean gate 0.753.

The gate is read at month-end rebalances only. Of the 961 days on which the SPY gate was off, the book still held SPY (over 1% of its money) on 275, with 4% of its money in it on average over the 961 days (60% without the gate). (Counted on 2026-12-24 from the saved gate and weights of the recorded run.)

## Books

| | ungated (raw) | gated (raw) | ungated (vol-matched) | gated (vol-matched) |
|---|---|---|---|---|
| Sharpe | 0.672 | 0.690 | 0.672 | 0.690 |
| CAGR | 8.64% | 5.03% | 4.94% | 5.03% |
| volatility | 10.74% | 4.90% | 4.90% | 4.90% |
| max drawdown | -31.55% | -11.75% | -14.68% | -11.75% |

Annual turnover: ungated 0.00, gated 2.93.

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

每条线都调到一年 10% 波动，好坏才比得了。倍数：ungated ×0.93；gated ×2.04。

<details><summary>原样：每条线冒的险不一样大，线高不等于更好</summary>

![books, as run](report_assets/books_raw.png)

![drawdown, as run](report_assets/drawdown_raw.png)

</details>

## Crisis months

27 months in 19 episodes. Mean return in them: ungated -4.46% vs gated -1.45% raw; -1.95% vs -1.45% at matched vol (paired t 1.47).

| month | benchmark | ungated (vol-matched) | gated (vol-matched) |
|---|---|---|---|
| 2008-10-31 | -9.77% | -4.35% | -0.46% |
| 2022-09-30 | -7.42% | -3.29% | -1.77% |
| 2022-04-30 | -6.93% | -3.17% | -3.46% |
| 2009-02-28 | -6.72% | -3.05% | -0.29% |
| 2009-01-31 | -6.35% | -2.91% | -1.44% |

![crisis months](report_assets/crisis.png)

## Native replay (diagnostic, not part of the verdict)

Both books on the native event-driven engine: whole shares, IBKR per-order fees and minimums, next-open fills, a cash leg, the no-trade band.

| | ungated | gated |
|---|---|---|
| capital | $50,000 | $50,000 |
| Sharpe, review engine (excess) | 0.672 | 0.690 |
| Sharpe, native (excess) | 0.666 | 0.681 |
| tracking error vs review engine (monthly, ann.) | 0.16% | 0.06% |
| orders per year | 29.0 | 28.6 |
| commission, bps of NAV per year | 0.8 | 2.7 |
| mean cash weight | 0.09% | 5.48% |
| max drawdown (native) | -31.71% | -11.76% |

![native](report_assets/native.png)

## Reproduce

```bash
jupyter lab alpha_research/research/conditions/cond_trend_gate_6040_equity_leg/notebook.ipynb
python -m alpha_research.research_pack check alpha_research/research/conditions/cond_trend_gate_6040_equity_leg/condition.yaml
```
