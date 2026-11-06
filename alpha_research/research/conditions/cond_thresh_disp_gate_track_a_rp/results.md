<!-- 2026-11-05: created by Claude (SCREEN-036) — results of the pre-registered run (preregistration.md, commit 5b0132b). -->

# Conditional screen — IDEA-036 threshold-dispersion gate on the Track A risk-parity core: results

**Pre-registered verdict: FAIL.** At matched volatility, gating the book on the synchronised-trigger
state leaves its Sharpe unchanged: Δ Sharpe −0.003 (Newey-West t −0.04, one-sided p 0.52, n = 3,286
days). BH-adjusted p is 1.0 over a family of 10 in `multi_asset_risk_parity` (1 ledger row plus 9
declared trials). PASS needs BH p ≤ 0.067 and a positive delta, so both checks fail. The numbers are
in [`results.json`](results.json).

Run: `python -m alpha_research.signals condition alpha_research/research/conditions/cond_thresh_disp_gate_track_a_rp/condition.yaml --clock 2025-03-25 --writeback`.
Spec hash `2e0d50340751`, window 2012-03-01 → 2025-03-25, IBKR Tiered + 5 bp slippage, t+1 open fills,
cash at DTB3. The run happened once and will not be repeated.

| | Sharpe | CAGR | Vol | Max DD | mean in worst 10% of 60/40 months |
|---|---|---|---|---|---|
| ungated (raw) | 0.14 | 1.9% | 4.0% | −14.2% | −1.77% |
| gated (raw) | 0.13 | 1.9% | 3.5% | −12.0% | −1.33% |
| ungated, de-levered to the gated vol (k = 0.89) | 0.14 | 1.9% | 3.5% | −12.5% | −1.55% |
| gated | 0.13 | 1.9% | 3.5% | −12.0% | −1.33% |

The mean gate is 0.87: the state is on about 25% of rebalance months, and the book then holds half
its risky weights. Turnover is 3.4×/yr vs 0.85×.

| 60/40's worst months | 60/40 | ungated, vol-matched | gated |
|---|---|---|---|
| 2022-09 | −7.4% | −4.2% | −4.5% |
| 2022-04 | −6.9% | −2.9% | −3.2% |
| 2020-03 | −5.3% | −3.4% | −3.9% |
| 2022-06 | −5.3% | −2.8% | −1.5% |
| 2018-10 | −4.3% | −1.2% | −1.4% |

## Reading

- **No effect on risk-adjusted return.** The gate changes Sharpe by nothing measurable. The raw
  drawdown cut (−14.2% → −12.0%) is mostly holding less risk: at matched vol it shrinks to −12.5% vs
  −12.0%.
- **No crisis insurance either.** The vol-matched mean in the worst 16 months (10 episodes) is
  −1.33% vs −1.55% (paired t 1.51, non-gating). The gated book is worse in four of the five worst
  months, including 2020-03 and all of 2022 except June. The state did not flag the episodes the
  mechanism is about.
- **Shorter window than the Track A study.** The conditional engine starts when all 18 ETFs are held
  (CPER from late 2011), so the sample is 2012–2025 rather than the overlay study's 2005–2025. The
  core's Sharpe here (0.14) is lower than the study's (0.37), and 2008 is not in the sample. Both
  points were noted as caveats before the run.

## Diagnostic (non-gating, run after the verdict, does not change it)

This asks whether the state predicts the second moment the card is actually about. 18-ETF
equal-weight panel, 2008-07 → 2025-02, monthly non-overlapping samples (n = 199). Script outside the
repo; inputs as in the spec.

| | low-dispersion state (x < 0.2) | rest |
|---|---|---|
| forward 21d EW panel vol | 8.8% | 9.6% |
| trailing 63d EW panel vol | 9.5% | 9.7% |
| forward 21d mean pairwise correlation | 0.278 | 0.225 |

- In a regression of log forward vol on log trailing vol, the low-state dummy is −0.07 (HAC t −1.37).
  The continuous percentile has a **positive** coefficient (+0.17, t 2.05). Higher dispersion comes
  before *higher* vol, which is the opposite of the card's sign.
- Forward co-movement is somewhat higher in the low state, as the card says. But it does not show
  up as higher vol, and it does not hurt a diversified long book.

**Conclusion:** as built from published breakout triggers on liquid ETFs, the synchronised-trigger
state is not a useful de-risking gate, and it does not forecast vol in the direction the card
claims. It stays an untested claim about trend-follower *futures* flow, since the card's own panel
(global bond futures) is not in the lake. Variants 2–10 of the pre-registration stay unrun.
