<!-- 2026-11-03: created by Claude (SCREEN-008) before any IDEA-008 run. Committed before the screen; not edited afterwards. -->

# IDEA-008 quick screen: pre-registration

**Card:** [IDEA-008 · leverage-aversion-premium](../../../../knowledge/reports/IDEAS.md#idea-008) (family
`defensive_vol`, tier `novel`). **Spec:** `signal.yaml` beside this file (`bab_equity_xs_idea008`).
**Research clock:** `--clock 2025-03-25` (the exploratory data cutoff, earlier than the 18-month
embargo cutoff of 2025-05-03).

## What the card claims, and what the screen can test

The card claims that a low-volatility, high-Sharpe asset levered up to a target volatility beats
a high-volatility asset held at 1×, because leverage-constrained investors bid up high-beta
assets. That is a claim about **return per unit of risk**: under Frazzini & Pedersen (2014) the
security market line is flatter than CAPM (expected excess return `ψ + β(λ − ψ)`, with `ψ > 0`).

The quick screen scores a signal against **raw** forward excess returns (cross-sectional rank IC
at the primary horizon). Two consequences, fixed before any run:

1. **Cross-asset version: not screenable.** Ranking SPY / TLT / GLD by minus volatility and
   correlating with raw returns tests whether bonds earn more than equities in raw terms, which
   the card does not claim. The tradable expression of the cross-asset claim is inverse-vol
   (risk-parity) weighting, which is already a must-beat baseline (`inverse_vol`) and the Track A
   risk-parity book. A spec that is the baseline cannot beat it.
2. **Within-equity version: screenable in its strong form.** Across equity ETFs the screen's
   raw-return test asks whether low-beta ETFs earn **at least as much raw return** as high-beta
   ones (a flat-to-inverted SML). FP 2014 (US stock beta deciles) and Baker, Bradley & Wurgler
   (2011) document this raw-return form for stocks; for ETFs it is untested here. A FAIL rejects
   only the strong form; the weak form (positive alpha of a beta-neutral BAB portfolio) is the
   pre-registered diagnostic D2 below, which does not gate.

The SPDR sector ETFs (the usual within-equity BAB universe) are neither in the lake nor on the
exempt list, so the universe is the lake's 12 equity ETFs: SPY, IWM, IWD, IWN, IWO, QUAL, USMV,
EFA, VGK, EWJ, EEM, INDA (instruments enter at inception; at least 3 names per date).

## Hypothesis (spec 1, the only one run)

- **Score:** `−β_FP` to SPY: `β = ρ · σ_i / σ_SPY`, σ from 252 daily log returns (≥ 120), ρ from
  1,260 overlapping 3-day log returns (≥ 750), shrunk `0.6 β + 0.4`. FP 2014 §3.1 parameters.
- **H1:** the cross-sectional rank IC of the score with 21-day forward excess returns (t+1 open)
  is positive.
- **Pass rule (the CLI's, unchanged):** BH-adjusted one-sided p ≤ 0.067 over family
  `defensive_vol` with `n_trials = 7`, **and** beats `equal_weight`, `inverse_vol` and
  `momentum_12_1` (higher rank IC and positive spanning alpha of the dollar-neutral portfolio),
  **and** IC half-life ≥ 21 sessions.
- **The baseline that matters:** `inverse_vol`. Beta and volatility are highly correlated across
  equity ETFs, so beating the low-vol book is what separates a leverage-aversion (beta) effect
  from a re-labelled low-volatility tilt. The cross-sectional screen is dollar-neutral, so the
  equity drift is removed by construction.

## n_trials = 7: every IDEA-008 spec considered

| # | Spec | Status |
|---|---|---|
| 1 | Equity ETFs, cross-sectional `−β_FP` to SPY, 21d | **run** |
| 2 | Equity ETFs, cross-sectional `−σ` (low vol) | not run: identical to the `inverse_vol` baseline |
| 3 | Treasury ladder (SHY…ZROZ), cross-sectional minus duration beta | not run: raw labels reward duration, the strong form is not claimed; Track C covers the ladder |
| 4 | Cross-asset (SPY/TLT/IEF/GLD/TIP/commodity), cross-sectional `−σ` | not run: raw-return test of a Sharpe claim (above) |
| 5 | Cross-asset levered risk parity vs 60/40 at matched vol (book) | not run: that is the Track A risk-parity book and IDEA-025's diagnostic |
| 6 | Time-varying BAB: premium conditional on funding stress (TED / FRED spreads) | not run: a different hypothesis, would need its own card |
| 7 | Spec 1 variants (63d horizon; 1-year correlation window) | not run |

## Diagnostics (pre-registered, non-gating)

Computed once after the screen from the screen's own scores and the same lake data, reported in
the tracker; they never change the verdict and never trigger a re-run.

- **D1.** CAPM alpha (annualised, Newey-West t, lag 21) of the screen's dollar-neutral signal
  portfolio (net, as `signal_eval.json` books it) on SPY's open-to-open excess return. The
  dollar-neutral low-minus-high-beta book is short the market, so its raw return is not its alpha.
- **D2.** The FP beta-neutral BAB portfolio on the same scores: rank weights
  `w_H ∝ (z − z̄)⁺`, `w_L ∝ (z̄ − z)⁺` (each side sums to 1, `z` = rank of β),
  `r = (r_L − rf)/β_L − (r_H − rf)/β_H`, rebalanced every 21 sessions at the t+1 open, net of
  5 bp one-way on turnover: annualised mean, Sharpe, NW t, and CAPM alpha vs SPY. This is the
  weak (actual FP) form the screen cannot test.

## What each outcome means (decided now)

- **PASS:** stop and report the numbers; no adversarial review, formal review or backtest until
  the owner decides.
- **FAIL:** record it; no tweaked re-run. If D2 is positive (t ≥ 2), the weak form is alive and
  the owner may want it as a separate card (a beta-neutral BAB sleeve needs shorting via futures,
  Phase 6) or as a sizing input; if D2 is not, IDEA-008 is a construction rule (risk parity),
  not an alpha.
