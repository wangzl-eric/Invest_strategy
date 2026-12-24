# 2026-11-04: created by Claude (SCREEN-005) — screen result and pre-registered diagnostics, one run

# `issuance_mix_xs_idea005` (IDEA-005): FAIL

Spec `992ae1dec907`, pre-registered in commit d0be74c. Research clock 2025-03-25; scored 2004-04-02 to
2025-03-25 (5,214 dates with a 63-session label); cross-section of SHY / IEF / TLT.

## Gates (`python -m alpha_research.signals screen`)

| Check | Value | Threshold | Result |
|---|---|---|---|
| BH-adjusted p (rates_curve, family of 6) | 1.0 | ≤ 0.067 | fail |
| Beats baselines | loses to inverse_vol (IC −0.104), momentum_12_1 (−0.077) | all three | fail |
| IC half-life | not defined (IC not positive) | ≥ 21 | fail |

Primary rank IC −0.073 (NW t −1.51; non-overlapping t −0.46, n = 83). Joint spanning α −0.6%/yr
(t −0.67). Purged folds positive 1/5. Signal book net Sharpe −0.16; equal-weight long 0.28.

## Pre-registered diagnostics (`diagnostics.py`, non-gating)

| | rank IC | NW t | n |
|---|---|---|---|
| gating: raw excess returns | −0.073 | −1.51 | 5,214 |
| D1: per unit of duration | −0.010 | −0.19 | 5,214 |
| D2 QE (Fed holdings rising), raw | −0.115 | −1.82 | 3,311 |
| D2 QE, per unit of duration | −0.034 | −0.49 | 3,311 |
| D2 QT (Fed holdings falling), raw | −0.000 | −0.00 | 1,903 |
| D2 QT, per unit of duration | +0.032 | +0.52 | 1,903 |
| D3 first half (to 2014-08-11), per unit of duration | −0.016 | −0.21 | 2,607 |
| D3 second half, per unit of duration | −0.003 | −0.05 | 2,607 |

QE days are 64% of the sample. Mean score: SHY +0.05, IEF −0.02, TLT −0.18.

## Reading

Once the duration is taken out (D1), nothing is left: the card's claim is a sector effect independent of
the level, and per unit of duration the IC is −0.01 with t −0.19 in both halves. The raw negative IC is
the level move. It sits in QE periods, when the Fed bought the long end and long yields still rose over
the next quarter. FAIL stands, and there is no re-run.
