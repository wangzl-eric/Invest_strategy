<!-- 2026-10-26: created by Claude (TRACK-C) after the IDEA-001 quick screens; diagnostic only. -->
# IDEA-001 quick screens — results and HMM diagnostic

Two specs, both committed before running (4b76dbb), family `macro_regime`, n_trials 12, sample to
the research clock 2025-04-26. Verdicts: `data/signal_runs/<signal_id>/<spec_hash>/verdict.md`.

| Spec | Primary IC (21d) | NW t | BH p | Beats baselines | Half-life | Verdict |
|---|---|---|---|---|---|---|
| `stock_bond_corr_regime_idea001` (rolling 126d $\rho$), spec `def9b1063282` | 0.0023 | 0.08 | 1.0 | no (EW IC 0.093) | > 126d | **FAIL** |
| `stock_bond_hmm_regime_idea001` (2-state HMM), spec `db0b9ffbc9de` | −0.0007 | −0.02 | 1.0 | no (EW IC 0.093) | not defined (IC not positive) | **FAIL** |

- **Not timing, not drift:** rank IC is also ~0 (rolling 0.003, HMM 0.018, t 0.78); spanning
  $\alpha$ is negative against all three baselines (joint −2.1%/yr rolling, −1.5%/yr HMM). The long
  books lose to equal weight (Sharpe −0.21 / −0.22 net vs 0.37 / 0.32). *Correction, 2026-12-24:* the HMM pair counts
  the days before the first trade (2006-05-08) as zero return; from the first trade it is −0.24 against 0.35.
- **Stability:** rolling — folds −0.05, −0.00, +0.14, −0.01, −0.06; halves −0.001 / +0.005.
  HMM — first half +0.073 (t 1.9), second half −0.075 (t −2.0): the sign flips, no edge.

## What the HMM learned (descriptive, post-hoc — not a test)

The model refit every 252 sessions on an expanding window. State correlations $\rho_k$ and expected
durations $1/(1-p_{kk})$ in sessions, per refit:

| Refits | State $\rho$ | Durations | Reading |
|---|---|---|---|
| 2006–2015 | about −0.5 and about 0 | 15–40 / 25–40 | states separate co-movement, as intended |
| 2016–2025 | −0.33 and −0.30 | ~6 / ~16 | both states negative; they split by vol (a short high-vol state), not by $\rho$ |

- The filtered $E[\rho_t]$ sat near −0.3 from 2016 on and **never turned positive** after 2020; the
  rolling 126-day $\rho$ turned positive in May 2021 and stayed there through 2024 (annual means
  +0.13, +0.16). The two scores correlate 0.01.
- Why: with an expanding window, 2021–2025 is about 4 of 22 years, and a 2-state Gaussian HMM gains
  more likelihood spending its states on fat tails (vol clusters survive the 63-day
  standardisation) than on the correlation regime. The estimator missed the one switch it was
  built to find.
- This does not change the verdict: the rolling estimate **did** read the 2021 switch and still has
  zero IC. The regime read was not the binding constraint for return prediction.

## Lessons

1. For regime HMMs on returns, constrain what the states may differ in (e.g. a common vol process
   with state-specific correlation, or a DCC/Kalman correlation with a switching mean), or fit on a
   rolling window — otherwise EM finds volatility states.
2. The card's return-prediction reading is rejected on this sample. Its **hedging** reading (the
   bond leg of a balanced book stops cushioning equity drawdowns when $\rho > 0$) is untested: that
   is the conditional gate already counted in n_trials, not run.
