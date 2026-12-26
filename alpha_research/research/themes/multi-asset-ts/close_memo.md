# 结题书 — theme multi-asset-ts (timing equity, Treasuries, gold and copper; VIX auxiliary)

<!-- 2026-12-03: written by researcher multi-asset-ts, plan G30 (RF-TEAM). The theme met its stop condition 2 after G28 (wangzl-eric/Invest_strategy#186); the reviewer cleared it (theme_stop-4, findings F1-F3 carried here). -->

**2026-12-24.** This theme was closed on 2026-12-03 on a computed detection chance: every chain had a joint pass
probability under 0.20. That rule was abolished on 2026-12-21 (DX165). So nothing was refuted by this theme: no score was
paired with a later return, and the four chains are simply not tested. The research lead (24 December 2026) does not
reopen it now, because other directions come first. Reopening means a new card with its own look. The probabilities, the
information coefficients a pass "needs" and "the theme closes on power" below are history. One thing does not change: C2
repeats the score of VERDICT-002 and the premium of IDEA-052, which were tested on real data and keep their results.

Outcome: **closed**. No card, no spec, no screen, no counted predictive look and no recorded trial was
spent in this theme. One triage (G28) measured four timing chains on scores, score moments and return
moments only, never a score against a forward return. The reserved card number IDEA-072 was not used.

## Question and thesis

Can one state variable time six long-only ETFs (SPY, TLT, IEF, GLD, COPX, CPER) well enough to pass the
screen's time-series rule (rule set 2: BH inside the family, spanning alpha $t > 0$ against the
equal-weight, inverse-volatility and 12-1 baselines, and a non-overlap check), with the VIX allowed as
an auxiliary input? Every route had to earn a premium that moves with a state the lake measures:

- **C1 business-cycle premium** (`macro_regime`): when credit and term spreads are wide, holders whose
  risk capacity has fallen ask more of every risky asset, so stocks and long bonds earn more next
  (Fama & French 1989). A risk premium. One score on all six ETFs.
- **C2 equity variance risk premium** (`flow_positioning`): crash-averse buyers pay dealers for index
  options, so implied variance sits above the variance that follows; when the gap is wide, the equity
  premium is wide too (Bollerslev, Tauchen & Zhou 2009). A risk premium. SPY, COPX, CPER.
- **C3 real-yield value** (`rates_curve`): the carrying cost of gold and the yield on duration are the
  real rate; when it sits above its three-year mean, TLT, IEF and GLD are cheap and the real rate
  reverts. A mispricing of a slow-moving rate.
- **C4 growth read off copper against gold** (`macro_regime`): copper beating gold says growth
  expectations are rising, so stocks and copper earn more and bonds and gold less (signed by asset).
  Practitioner lore; no published predictive test was found.

## Cards

| Card | Final state | What stopped it |
|---|---|---|
| (none written) | — | G28's triage put every chain under a joint pass probability of 0.20, so the card G29 would have written (IDEA-072, only for a chain at 0.20) was skipped and the number released |

The theme record (`theme.yaml`) lists no cards. That is the one item of the final deliverable check
that reads red; the lead accepted it before the run (PP-067).

Related closed work this theme leaned on, not re-tested: VERDICT-002 (VIX regime and the VRP as an
equity exposure scalar, rejected), IDEA-047 (VIX level), IDEA-052 (the VRP spike, FAIL), IDEA-057
(volatility scaling, closed), IDEA-049 (duration carry and roll-down), VERDICT-014 (time-series
timing of long-only ETFs, rejected as a pattern: the assets' own drift dominates the IC; this theme
measures that drift term before a trial and adds a breadth reason).

## What the data said

All numbers are from [`triage_g28.py`](triage_g28.py), output in
[`triage_g28_output.json`](triage_g28_output.json), corrected in G30 (review theme_stop-4 F2). Breadth
is the equal-date $B = T^2 / (252 \sum_t 1/N_{eff,t})$ with $N_{eff,t} = N / (1 + (N-1)\bar\rho_t)$ and
$\bar\rho_t$ the mean over live pairs of (score moment × return moment), to 2025-09-30. The BH leg is
$\Phi(\mathrm{IC}/\mathrm{SE} - z)$ with $\mathrm{SE} = c/\sqrt{B}$, $c = 0.28$ to $0.30$; the joint
probability is at most the smallest leg.

| Chain | Family, n | $B$ (sum basis) | Prior IC | IC for BH 0.20 | Joint at the prior |
|---|---|---|---|---|---|
| C1 spreads, all six | `macro_regime`, 25 | 62.8 (63.8) | 0.02–0.04 | 0.069–0.074 | ≤ 0.013 / 0.026 / 0.049 |
| C2 VRP, SPY COPX CPER | `flow_positioning`, 15 | 34.5 (35.4) | 0.035–0.07 | 0.085–0.091 | ≤ 0.030 / 0.059 / 0.126 |
| C3 real yield, TLT IEF GLD | `rates_curve`, 7 | 30.3 (30.3) | 0.01–0.03 | 0.076–0.082 | ≤ 0.016 / 0.026 / 0.040 |
| C4 copper/gold, signed | `macro_regime`, 25 | 38.2 (38.2) | 0.01–0.02 | 0.088–0.094 | ≤ 0.01 |

- **C2 is not new evidence and is closed with no conditioner role** (review theme_stop-4 F1). Its SPY
  leg is VERDICT-002's score: implied minus realised variance as an equity exposure scalar, rejected
  with a regression $t$ of 1.33 and a spanning alpha $t$ of −0.18, dominated by trailing volatility.
  IDEA-052 tested the same premium (citing Bollerslev, Tauchen & Zhou 2009) and failed (IC 0.076,
  NW $t$ 1.22, BH p 0.447). The two copper legs are all C2 adds. The G28 report's two VRP proposals
  (a per-asset VRP from GVZCLS and similar series; the VRP as a gate on a book of the six) are dropped.
  Had C2 been placed in `defensive_vol` (n 8, z 2.392) its BH leg would be 0.089 at IC 0.05 and 0.178
  at 0.07 (0.092 and 0.183 on the sum basis): still under 0.20, and choosing a family for its lower
  bar would not be honest.
- **C1 is the widest score and the one that overlaps most.** Its correlation with inverse volatility
  is −0.40 to −0.62 and with IDEA-049's carry score 0.64 (TLT) and 0.66 (IEF); baseline $R^2$ 0.48.
  Its drift term (below) is as large as its prior.
- **C3 is reversed duration momentum**: correlation with the 12-1 return −0.58 and −0.60, with
  IDEA-049's carry −0.58 (TLT) and −0.53 (IEF).
- **C4 is copper momentum in part** (correlation 0.36 to 0.44) on only 13.6 years. One extreme score
  day, 2014-12-04, is the known CPER bad print (ETF-KI-2) carried into the 63-day change; the larger
  values in February and May 2015 fall in the copper sell-off.

## What is kept

1. **The drift term of the screen's uncentred time-series IC** (review theme_stop-4 F3). The screen
   averages $\mathrm{IC} = E[ab]$ over assets with $a$ the score and $b$ the forward return, each over
   its RMS and not demeaned, so $E[\mathrm{IC}] = \text{mean over assets of } \mathrm{Cov}(a,b) + E[a]E[b]$.
   The second term needs no pairing of score and return. For C1 it is −0.041 (SPY −0.066, GLD −0.065):
   the spreads were below their five-year mean on 68% of days while the assets earned a positive
   premium. That is the size of C1's whole prior, so its expected screen IC is near zero or below.
   It is VERDICT-014's lesson (the assets' drift dominates the IC), measured before a trial. Any
   later time-series spec on a score with a non-zero mean should measure this term before the prior.
2. **A shared score on these six ETFs has about 63 independent asset-years** to 2025-09-30
   (equal-date; 59.5 to 2021-12-31). TLT and IEF move as one (return moment 0.92), COPX and CPER nearly
   so (0.77), SPY and COPX at 0.64. A pass at 0.20 then needs IC of about 0.07 to 0.085 in a family at
   n 15 to 25. The published timing evidence for these state variables, halved, is 0.02 to 0.05. The
   gap is a test that cannot tell, not a mechanism shown absent.
3. **2022 to 2025 weakens the stock–bond return moment** from −0.24 (SPY–TLT, to 2021) to −0.13 (to
   2025-09), which lowers breadth for any score shared by equity and duration.
4. **Each copper leg alone needs IC 0.13 to 0.15** for a BH leg of 0.20 (CPER 13.8, COPX 15.4
   asset-years). Copper timing on these two ETFs is not testable at the theme's priors.
5. **Overlaps to check first on any return of this theme**: C1 overlaps IDEA-049's carry score and
   inverse volatility; C3 is reversed duration momentum; C2 is VERDICT-002 and IDEA-052.
6. The measurement script ([`triage_g28.py`](triage_g28.py)) computes pairwise breadth, the drift term
   and the spanning overlaps from scores and moments alone; `lead power` does not yet cover a
   time-series panel, so this is the hand version.

## Next

- No card is open and none is proposed. A later return to timing these assets would need either a
  prior IC near 0.07 from a mechanism not already tested (VERDICT-002, IDEA-047, IDEA-052, IDEA-057,
  IDEA-049 cover the obvious ones), or more independent assets that share the score (breadth), with
  the drift term measured first.
- Tooling: `lead power` should take pairwise breadth and the drift term for a time-series panel
  (pain point carried from G28), so the next triage does not need a hand script.
- Re-open condition: none set. The theme closes on power, not on a measured failure; no trial, look or
  ledger row was spent.
