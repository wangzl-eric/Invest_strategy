<!-- research-pack fingerprint: 7cb57f21b7d2ab1a spec: 1615ca1adcc4 clock: 2025-03-25 -->
# cond_vol_blend_track_a_rp — conditional screen: **FAIL**

Ideas (X) IDEA-048 · family `multi_asset_risk_parity` · research clock 2025-03-25 · recorded by `condition` · fingerprint `7cb57f21b7d2ab1a`

Replay every number below with [`notebook.ipynb`](notebook.ipynb) (same stages, same charts); spec: [`condition.yaml`](condition.yaml); pre-registration: [`preregistration.md`](preregistration.md).

## Question

IDEA-048 as a sizing input: re-size each of the 18 Track A ETFs in the risk-parity core by its 63-day realised vol over Carver's two-speed blended vol (70% EWMA span 35, 30% its 10-year mean), i.e. size on the blended estimate instead of a single 63-day window. Primary: Newey-West t of the daily difference of vol-matched excess returns (re-sized minus plain), BH in the multi_asset_risk_parity family; PASS at BH p <= 0.067 and a positive delta.

## Thesis

<!-- thesis: 11d1591a3626 -->

**Economic rationale.** Volatility has a fast and a slow component; sizing each Track A ETF on a two-speed blend instead of one 63-day window should keep the risk-parity core from re-levering into a stressed regime or de-levering late into a calm one, improving its Sharpe at matched volatility.

**What it earns — Risk premium.** No premium of its own: it harvests the book's existing premia at steadier risk, by not re-levering into a stressed regime or de-levering late into a calm one.

**When it fails.**

- A structural break moves the regime faster than the slow component — proxy `post_2021`
- Repeated short spikes in a calm regime that the fast leg chases — proxy `vol_spike`
- Long calm spells in which both components agree — proxy `low_vol`

Checked against the data: [failtest.md](failtest.md).

## Spec

| | |
|---|---|
| base Y | `risk_parity` book on SPY, IWM, EFA, EEM, EWJ, SHY, IEF, TLT, TIP, LQD, HYG, EMB, GLD, SLV, USO, CPER, DBA, GSG; cash SGOV, BIL; monthly |
| conditioner X | `vol_blend_ratio` · combine `raw` |
| gate rule | scale: gate = (clip(x, 0, 2) − 0) / 2 |
| primary metric | `sharpe` (crisis months = worst 10% of SPY 0.6, IEF 0.4 months) |
| costs | ibkr_tiered + 5 bps slippage |
| n_trials (declared) | 4 |
| window | 2013-02-01 → 2025-03-25 (books start 2013-01-31) |
| spec hash | `1615ca1adcc4` |

## Verdict

| condition | value | threshold | passed |
|---|---|---|---|
| BH-adjusted p (family `multi_asset_risk_parity`) | 1.000 | ≤ 0.067 | no |
| gated improves Y (primary delta > 0) | -0.0817 | > 0 | no |

## Primary result

| metric | gated − ungated | t | one-sided p | n |
|---|---|---|---|---|
| `sharpe` (vol-matched, Sharpe) | -0.082 | -1.64 | 0.950 | 3055 |

Vol matching de-levered the **ungated** book (k = 0.516); mean gate 0.483.

Note, 2026-12-23: about a third of the loss is the comparison, not the gate. The gated book parks its money in cash funds, which paid a little less than the bill rate the plain book gets on its cash. The sign does not change.

## Books

| | ungated (raw) | gated (raw) | ungated (vol-matched) | gated (vol-matched) |
|---|---|---|---|---|
| Sharpe | 0.105 | 0.024 | 0.105 | 0.024 |
| CAGR | 1.91% | 1.58% | 1.76% | 1.58% |
| volatility | 4.08% | 2.10% | 2.11% | 2.10% |
| max drawdown | -14.18% | -8.06% | -7.01% | -8.06% |

Annual turnover: ungated 0.85, gated 1.05.

![feature_conditioner_forecast](report_assets/feature_conditioner_forecast.png)

![gate](report_assets/gate.png)

![books](report_assets/books.png)

![drawdown](report_assets/drawdown.png)

每条线都调到一年 10% 波动，好坏才比得了。倍数：ungated ×2.45；gated ×4.76。

<details><summary>原样：每条线冒的险不一样大，线高不等于更好</summary>

![books, as run](report_assets/books_raw.png)

![drawdown, as run](report_assets/drawdown_raw.png)

</details>

## Crisis months

15 months in 9 episodes. Mean return in them: ungated -1.91% vs gated -0.95% raw; -0.89% vs -0.95% at matched vol (paired t -0.78).

| month | benchmark | ungated (vol-matched) | gated (vol-matched) |
|---|---|---|---|
| 2022-09-30 | -7.42% | -2.35% | -2.99% |
| 2022-04-30 | -6.93% | -1.65% | -1.67% |
| 2020-03-31 | -5.31% | -1.95% | -1.41% |
| 2022-06-30 | -5.28% | -1.55% | -1.82% |
| 2018-10-31 | -4.26% | -0.64% | -0.45% |

![crisis months](report_assets/crisis.png)

## Native replay (diagnostic, not part of the verdict)

Both books on the native event-driven engine: whole shares, IBKR per-order fees and minimums, next-open fills, a cash leg, the no-trade band.

| | ungated | gated |
|---|---|---|
| capital | $50,000 | $50,000 |
| Sharpe, review engine (excess) | 0.105 | 0.024 |
| Sharpe, native (excess) | 0.128 | 0.042 |
| tracking error vs review engine (monthly, ann.) | 0.42% | 0.51% |
| orders per year | 31.8 | 27.5 |
| commission, bps of NAV per year | 2.3 | 2.2 |
| mean cash weight | 2.26% | 4.26% |
| max drawdown (native) | -13.44% | -6.80% |

![native](report_assets/native.png)

## Reproduce

```bash
jupyter lab alpha_research/research/conditions/cond_vol_blend_track_a_rp/notebook.ipynb
python -m alpha_research.research_pack check alpha_research/research/conditions/cond_vol_blend_track_a_rp/condition.yaml
```
