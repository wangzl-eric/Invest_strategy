<!-- research-pack fingerprint: 8f84ed076764e4d1 spec: 2e0d50340751 clock: 2025-03-25 -->
# cond_thresh_disp_gate_track_a_rp — conditional screen: **FAIL**

Ideas (X) IDEA-036 · family `multi_asset_risk_parity` · research clock 2025-03-25 · recorded by `backfill-replay` · fingerprint `8f84ed076764e4d1`

Replay every number below with [`notebook.ipynb`](notebook.ipynb) (same stages, same charts); spec: [`condition.yaml`](condition.yaml); pre-registration: [`preregistration.md`](preregistration.md); results write-up: [`results.md`](results.md).

## Question

IDEA-036 as a gate: when the cross-sectional dispersion of the 18 Track A ETFs' distance to their breakout triggers (vol units) is in the bottom quintile of its own history (expanding, no future data), the panel's trend triggers are aligned and a common shock should fire synchronised flow, so the Track A risk-parity core holds half its risky weights (rest in SGOV/BIL) until the next monthly rebalance. Primary: Newey-West t of the daily difference of vol-matched excess returns (gated minus ungated), BH in the multi_asset_risk_parity family; PASS at BH p <= 0.067 and a positive delta.

## Thesis

<!-- thesis: 4f93b764bac0 -->

**Economic rationale.** When the Track A markets all sit near their trend triggers at once, a common shock fires synchronised flow through shared dealer balance sheets; halving the risk-parity core then avoids the amplified moves.

**What it earns — Risk premium.** A premium for warehousing the risk of a synchronised trigger cascade through thin dealer books — earned by those who supply liquidity into it, and avoided by stepping back when triggers align.

**When it fails.**

- Calm markets with abundant dealer capacity absorb aligned triggers — proxy `low_vol`
- A shock big enough to move every market whatever its distance to trigger — proxy `vol_spike`
- Trend-follower assets are too small to move prices — not measured: no trend-follower AUM series in the lake

Checked against the data: [failtest.md](failtest.md).

## Spec

| | |
|---|---|
| base Y | `risk_parity` book on SPY, IWM, EFA, EEM, EWJ, SHY, IEF, TLT, TIP, LQD, HYG, EMB, GLD, SLV, USO, CPER, DBA, GSG; cash SGOV, BIL; monthly |
| conditioner X | `threshold_dispersion` · combine `raw` |
| gate rule | threshold: gate = 0.5 where x < 0.2, else 1 · one gate from `THRESH_DISP_PCT` for every instrument |
| primary metric | `sharpe` (crisis months = worst 10% of SPY 0.6, IEF 0.4 months) |
| costs | ibkr_tiered + 5 bps slippage |
| n_trials (declared) | 10 |
| window | 2012-03-01 → 2025-03-25 (books start 2012-02-29) |
| spec hash | `2e0d50340751` |

## Verdict

| condition | value | threshold | passed |
|---|---|---|---|
| BH-adjusted p (family `multi_asset_risk_parity`) | 1.000 | ≤ 0.067 | no |
| gated improves Y (primary delta > 0) | -0.0032 | > 0 | no |

## Primary result

| metric | gated − ungated | t | one-sided p | n |
|---|---|---|---|---|
| `sharpe` (vol-matched, Sharpe) | -0.003 | -0.04 | 0.517 | 3286 |

Vol matching de-levered the **ungated** book (k = 0.887); mean gate 0.873.

## Books

| | ungated (raw) | gated (raw) | ungated (vol-matched) | gated (vol-matched) |
|---|---|---|---|---|
| Sharpe | 0.135 | 0.132 | 0.135 | 0.132 |
| CAGR | 1.92% | 1.86% | 1.87% | 1.86% |
| volatility | 3.96% | 3.51% | 3.51% | 3.51% |
| max drawdown | -14.18% | -12.04% | -12.53% | -12.04% |

Annual turnover: ungated 0.85, gated 3.38.

![feature_x.threshold_dispersion.trigger_distance](report_assets/feature_x.threshold_dispersion.trigger_distance.png)

![feature_x.threshold_dispersion.dispersion](report_assets/feature_x.threshold_dispersion.dispersion.png)

![feature_conditioner_forecast](report_assets/feature_conditioner_forecast.png)

![gate](report_assets/gate.png)

![books](report_assets/books.png)

![drawdown](report_assets/drawdown.png)

每条线都调到一年 10% 波动，好坏才比得了。倍数：ungated ×2.53；gated ×2.85。

<details><summary>原样：每条线冒的险不一样大，线高不等于更好</summary>

![books, as run](report_assets/books_raw.png)

![drawdown, as run](report_assets/drawdown_raw.png)

</details>

## Crisis months

16 months in 10 episodes. Mean return in them: ungated -1.77% vs gated -1.33% raw; -1.55% vs -1.33% at matched vol (paired t 1.51).

| month | benchmark | ungated (vol-matched) | gated (vol-matched) |
|---|---|---|---|
| 2022-09-30 | -7.42% | -4.21% | -4.55% |
| 2022-04-30 | -6.93% | -2.86% | -3.23% |
| 2020-03-31 | -5.31% | -3.40% | -3.85% |
| 2022-06-30 | -5.28% | -2.75% | -1.47% |
| 2018-10-31 | -4.26% | -1.24% | -1.43% |

![crisis months](report_assets/crisis.png)

## Native replay (diagnostic, not part of the verdict)

Both books on the native event-driven engine: whole shares, IBKR per-order fees and minimums, next-open fills, a cash leg, the no-trade band.

| | ungated | gated |
|---|---|---|
| capital | $50,000 | $50,000 |
| Sharpe, review engine (excess) | 0.135 | 0.132 |
| Sharpe, native (excess) | 0.189 | 0.168 |
| tracking error vs review engine (monthly, ann.) | 0.46% | 0.50% |
| orders per year | 31.4 | 50.2 |
| commission, bps of NAV per year | 2.2 | 4.9 |
| mean cash weight | 2.05% | 2.51% |
| max drawdown (native) | -13.36% | -11.84% |

![native](report_assets/native.png)

## Reproduce

```bash
jupyter lab alpha_research/research/conditions/cond_thresh_disp_gate_track_a_rp/notebook.ipynb
python -m alpha_research.research_pack check alpha_research/research/conditions/cond_thresh_disp_gate_track_a_rp/condition.yaml
```
