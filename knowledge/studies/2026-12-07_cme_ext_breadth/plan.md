# Plan: does the CME extension give cross-sectional futures research enough breadth? (G56)

Written 2026-12-07 01:35 SGT by the research lead, before any of the new data was read. The
backfill (29 roots, Databento free credits, owner's go of 2026-12-07) was still downloading. This
plan is committed and pushed before the first read; anything added after the first read is marked
"added after the data" in the report.

## Why

The futures theme (`futures-roots-xs`) stopped on power on 2026-12-02. IDEA-067, cross-asset carry
on the 15 signed-off CME roots, read a pass probability of 0.175 at its prior IC of 0.020 with 9
trials (`lead power`, `equity12` column `power_n7`), under the 0.20 line. IDEA-065, basis momentum
on 8 commodity roots, had 4.81 effective independent bets. The extension adds 29 roots in five
asset classes. The question is whether that breadth moves the power read above 0.20, or whether
the new roots mostly repeat bets we already have (two-year and ten-year notes, ES and YM).

## Data

- `databento/futures_chain/cme/1d`: 15 roots, signed off 2026-10-28.
- `databento/futures_chain/cme_ext/1d`: 29 roots (HO, RB, BZ, PL, PA, KE, ZM, ZL, ZO, ZR, LE, HE,
  GF, 6E, 6J, 6B, 6A, 6C, 6S, 6N, 6M, ZT, ZF, ZB, UB, TN, YM, EMD, NKD), sessions 2010-06-07 to
  2026-10-27. **Not signed off.** Every number from it carries "数据未签收" (data not signed off)
  until the owner signs the validation report.
- Returns come from the platform path: `futures_returns(root)` (held contract, point in time, roll
  rule from `contracts.yaml`). Back-adjusted levels are never read.

## Windows

- Effective bets and the power read use the training period only, sessions to 2021-12-31 (DX52).
- Coverage tables use data to 2025-09-30, the exploratory cutoff (DX42).
- Nothing after 2025-09-30 is read. No signal is set against later returns: this study makes
  **0 predictive looks** (P7).

## Reads

**R1. Coverage, per root.** First session, sessions to 2025-09-30, the share of sessions with both
the held contract's and the next contract's settle (carry can be computed), median open interest of
the held contract, rolls per year.

**R2. Effective independent bets.** Monthly held-contract returns (daily returns compounded within
each calendar month), standardised per root. Effective bets = $(\sum \lambda)^2 / \sum \lambda^2$
over the eigenvalues $\lambda$ of their correlation matrix (the IDEA-065 method), read two ways:

- raw correlation, and
- after removing the cross-sectional mean each month. A cross-sectional rank IC does not see the
  part all roots share, so this is the number that drives a cross-sectional test.

Sets: (a) IDEA-065's 8 commodity roots, a method check against 4.67 (its read to 2021-12;
tolerance 0.3); (b) the 15 signed-off roots; (c) the 21 commodity roots; (d) all 44 roots; (e) each
asset class alone. Months: those where every root of the set has a return.

*Amended 01:44 SGT, still before any new data was read:*

- **Main read on weekly returns** (Wednesday to Wednesday, compounded daily returns), 2010-07 to
  2021-12, about 600 weeks. With 44 roots and about 138 months, sample noise alone spreads the
  eigenvalues and pulls the monthly count down (independent roots would read about 44 / (1 + 44/138)
  = 33). Weekly returns cut that noise; they are close enough in time that different settlement
  hours matter little. The monthly read stays: it is the method check for (a) and a second read.
- **Yardstick**: for each set and frequency, the count the same panel gives when each root's periods
  are shuffled independently (200 shuffles, mean). It is what fully independent roots would read
  with this much data.
- **Late starters**: a root whose first return comes after 2011-01-31 (TN, RTY, others R1 finds) is
  left out of the R2 sets and listed, so one late root does not shorten every set's window.

**R3. Carry dispersion.** Each month-end, annualised carry per root as the platform computes it
(`futures_curve`, Koijen et al. 2018 in log form, front and next active months):
$\text{carry} = (\ln F_{\text{front}} - \ln F_{\text{next}}) \times 365 / (T_{\text{next}} - T_{\text{front}})$,
$T$ in calendar days to expiry. *(Amended 01:45 SGT, before the data: the first draft wrote the
simple-return form; the platform's log form is used so the read matches what a screen would see.)*
Read the cross-sectional standard deviation for sets (b) and (d), and the share of its variance
that lies between asset classes rather than within them. This is a description of the score; it
is never set against returns.

**R4. Power read.** The pass probability of a cross-sectional quick screen at the IDEA-067 prior,
IC 0.020, 9 trials, gate rule set 2:

1. as the rule reads it today, at the studied universe nearest in raw names (`lead power`);
2. at the studied universe nearest in effective cross-sectional bets. The studied universes'
   bets are computed from the planted-signal harness's own correlation model (simulated, no
   returns read), on the same definition as R2. Nearest is on a log scale; when the set sits
   between two studied universes, the smaller probability is read.

*Clarified 01:46 SGT, before the data, with the harness side only:* the studied universes'
cross-sectional bets, from the harness's correlation model (no returns read), are equity12 5.14,
track_a 4.96 and theme104 10.49 (106 names in the harness). "Between two studied universes" means
between these numbers, and the smaller probability is read. So a set needs at least 10.49
cross-sectional bets for the theme104 read (0.250 at IC 0.020, 7+ trials); below 4.96 or between
4.96 and 10.49 it reads 0.175. The raw-names read R4.1 is reported beside it.

## Decision rule (fixed now)

- **Improvement**: set (d)'s read under R4.2 is at least 0.20 while set (b)'s is under 0.20.
- **No improvement**: otherwise. The effective-bet ratio (d)/(b) is reported either way.
- For basis momentum (commodities only), the same read compares set (c) with set (a).

The read is a planning number. It opens no trial and changes no card. Reopening the futures theme
is a lead decision; any card on the new roots still needs its own EDA (DX42), and promotion still
needs a live source for the settles (DX27).

## What could make this misleading

- The harness models the studied universes with proxies, so their bets are approximate.
- The power tables were simulated over a different number of months from the futures history
  (2010-06 to 2021-12); the report states both.
- Equity-index and Treasury roots may each act as one bet; R2(e) shows this directly.
