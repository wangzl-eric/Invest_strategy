<!-- research-pack fingerprint: 51f6f51358917a58 spec: a03fd002a0e9 clock: 2025-04-27 -->
# cond_sbcorr_gate_6040_bond_leg — conditional screen: **FAIL**

Ideas (X) IDEA-001 · family `balanced_6040` · research clock 2025-04-27 · recorded by `backfill-replay` · fingerprint `51f6f51358917a58`

Replay every number below with [`notebook.ipynb`](notebook.ipynb) (same stages, same charts); spec: [`condition.yaml`](condition.yaml); pre-registration: [`preregistration.md`](preregistration.md); results write-up: [`results.md`](results.md).

## Question

Does dropping the bond leg of a 60/40 SPY/IEF book to cash whenever the trailing 126-day SPY-TLT daily-return correlation is positive (gate on IEF = 0 when -rho < 0, else 1) improve the book in the worst 10% of 60/40 months at matched volatility? Primary: gated minus vol-matched ungated mean return over those months, one-sided paired t, BH in the balanced_6040 family.

## Thesis

<!-- thesis: 48e59cf8dd9b -->

**Economic rationale.** When the stock-bond correlation is positive, bonds no longer cushion equity losses, so a 60/40 book holding its bond leg pays for insurance that does not pay out; parking it in cash then should lift the worst months.

**What it earns — Risk premium.** The diversification premium bonds earn as an equity hedge; the gate times it, holding duration only while it insures and avoiding the inflation-shock state in which both legs fall.

**When it fails.**

- Bonds rally while the correlation is still positive — proxy `rates_falling`
- A crash flips the correlation negative faster than the 126-day window sees — proxy `equity_bear`
- Central-bank buying lifts both legs together — proxy `qe_expanding`

Checked against the data: [failtest.md](failtest.md).

## Spec

| | |
|---|---|
| base Y | `fixed_weights` book on SPY, IEF; cash SGOV, BIL; monthly |
| conditioner X | `stock_bond_corr_regime` · combine `raw` |
| gate rule | threshold: gate = 0 where x < 0, else 1 · gates only IEF |
| primary metric | `crisis_month_mean` (crisis months = worst 10% of SPY 0.6, IEF 0.4 months) |
| costs | ibkr_tiered + 5 bps slippage |
| n_trials (declared) | 12 |
| window | 2003-08-01 → 2025-04-25 (books start 2003-07-31) |
| spec hash | `a03fd002a0e9` |

## Verdict

| condition | value | threshold | passed |
|---|---|---|---|
| BH-adjusted p (family `balanced_6040`) | 0.799 | ≤ 0.067 | no |
| gated improves Y (primary delta > 0) | 0.0015 | > 0 | yes |

## Primary result

| metric | gated − ungated | t | one-sided p | n |
|---|---|---|---|---|
| `crisis_month_mean` (vol-matched, per crisis month) | 0.15% | 1.55 | 0.067 | 27 |

Vol matching de-levered the **ungated** book (k = 0.992); mean gate 0.908.

The gate is read at month-end rebalances only. Of the 1,026 days on which the bond gate was off, the book still held IEF (over 1% of its money) on 107, with 4% of its money in it on average over the 1,026 days (40% without the gate). (Counted on 2026-12-24 from the saved gate and weights of the recorded run.)

## Books

| | ungated (raw) | gated (raw) | ungated (vol-matched) | gated (vol-matched) |
|---|---|---|---|---|
| Sharpe | 0.624 | 0.607 | 0.624 | 0.607 |
| CAGR | 8.08% | 7.84% | 8.03% | 7.84% |
| volatility | 10.82% | 10.73% | 10.73% | 10.73% |
| max drawdown | -31.55% | -31.55% | -31.31% | -31.55% |

Annual turnover: ungated 0.00, gated 0.48.

![feature_x.stock_bond_corr_regime.rho](report_assets/feature_x.stock_bond_corr_regime.rho.png)

![feature_conditioner_forecast](report_assets/feature_conditioner_forecast.png)

![gate](report_assets/gate.png)

![books](report_assets/books.png)

![drawdown](report_assets/drawdown.png)

每条线都调到一年 10% 波动，好坏才比得了。倍数：ungated ×0.92；gated ×0.93。

<details><summary>原样：每条线冒的险不一样大，线高不等于更好</summary>

![books, as run](report_assets/books_raw.png)

![drawdown, as run](report_assets/drawdown_raw.png)

</details>

## Crisis months

27 months in 19 episodes. Mean return in them: ungated -4.46% vs gated -4.28% raw; -4.42% vs -4.28% at matched vol (paired t 1.55).

| month | benchmark | ungated (vol-matched) | gated (vol-matched) |
|---|---|---|---|
| 2008-10-31 | -9.77% | -9.85% | -9.93% |
| 2022-09-30 | -7.42% | -7.37% | -5.82% |
| 2022-04-30 | -6.93% | -6.89% | -6.94% |
| 2009-02-28 | -6.72% | -6.62% | -6.67% |
| 2009-01-31 | -6.35% | -6.34% | -6.39% |

![crisis months](report_assets/crisis.png)

## Native replay (diagnostic, not part of the verdict)

Both books on the native event-driven engine: whole shares, IBKR per-order fees and minimums, next-open fills, a cash leg, the no-trade band.

| | ungated | gated |
|---|---|---|
| capital | $50,000 | $50,000 |
| Sharpe, review engine (excess) | 0.624 | 0.607 |
| Sharpe, native (excess) | 0.618 | 0.601 |
| tracking error vs review engine (monthly, ann.) | 0.15% | 0.16% |
| orders per year | 29.4 | 30.5 |
| commission, bps of NAV per year | 0.9 | 1.3 |
| mean cash weight | 0.07% | 3.14% |
| max drawdown (native) | -31.75% | -31.74% |

![native](report_assets/native.png)

## Reproduce

```bash
jupyter lab alpha_research/research/conditions/cond_sbcorr_gate_6040_bond_leg/notebook.ipynb
python -m alpha_research.research_pack check alpha_research/research/conditions/cond_sbcorr_gate_6040_bond_leg/condition.yaml
```
