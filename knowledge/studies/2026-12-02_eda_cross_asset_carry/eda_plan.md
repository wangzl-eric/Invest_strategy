# EDA plan — IDEA-067 carry across futures classes

*Written 2026-12-02 for the 15 roots of `databento/futures_chain/cme/1d` (researcher futures-roots-xs; that
version is in git history, commit of 2026-12-02). That version was never run: only a coverage count of names
followed it.*

***Amended 2026-12-07 by researcher `ml-lit-basis`, goal G64, before any data run of this plan.*** The amendment
widens the universe to the 39 roots with full history in `cme`, `cme_ext` and `cme_fx`: the extension was signed
off by the owner on 2026-12-07 (DX88). It also adds the power levers the lead asked for (§2b). It is committed and
pushed before any score of this plan is computed. Anything added after the first data run goes into `eda.md`,
marked post hoc, never back into this plan.

*Data: lake only. Descriptive panels and checks read to the exploratory cutoff 2025-09-30. No P7 look (§4).*

*What was already seen before this amendment: G56's breadth study on the same roots
([report](../2026-12-07_cme_ext_breadth/report.md)).*

- Weekly cross-sectional effective bets to 2021-12: 10.37 for the 39 roots, 6.77 for the 12 signed-off roots.
- Monthly cross-sectional bets: 8.76.
- By class, raw weekly bets: equity 1.37, rates 1.76, energy 1.76.
- Median cross-sectional s.d. of month-end carry: 14.6% a year, between-class share 28%.
- Pass probability read: 0.175, against the 0.250 of the `theme104` table at 10.49 bets.

No score of this card (12-month mean carry over volatility) and no return after a score date has been read.

## 1. Economic chain

From the card's thesis, in four links:

- **Who:** hedgers, funding users and product books that must hold one side of a futures curve; the risk taker who holds the other side is paid.
- **Pressure:** their standing demand keeps each curve sloped, so roots differ in carry for long stretches.
- **Trace:** a root's carry keeps its sign for long stretches, and the ranking is spread over asset classes and is not a re-reading of past returns.
- **Returns:** high-carry roots against low-carry roots over the next 21 sessions, across enough separate bets to be measured.

## 2. Implications

**Definitions, fixed here.**

- *Roots (39):* G56's set (d), each from its first chain date. Currencies are read from the `cme_fx` chain (DX88).
  - energy: CL, NG, HO, RB, BZ;
  - metals: GC, SI, HG, PL, PA;
  - agriculture: ZC, ZS, ZW, ZM, ZL, ZO, ZR;
  - livestock: LE, HE, GF;
  - equity: ES, NQ, YM, EMD, NKD;
  - rates: ZN, ZQ, ZT, ZF, ZB, UB;
  - currencies: 6E, 6J, 6B, 6A, 6C, 6S, 6N, 6M.
- *Left out:* the late starters KE, SDA, TN, RTY and SR3 (first return after 2011-01-31; G56's rule). They are
  reported in P1, not scored.
- *Carry:* the `carry` field of `curve_features` (point-in-time chain). A month-end value is the last
  non-missing value of the month, in a month with at least 15 sessions that have one.
- *Score:* the mean of the last 12 month-end carry values (at least 10 present), divided by the standard deviation
  over 252 sessions (at least 230 present) of the root's daily held-contract returns.
- *Held-contract returns:* `continuous_returns(build_continuous(...))` on the chain, the way G56 reads them. Not
  the front leg of `curve_features`, and not `futures_returns`, which raises for roots with no EIA series.
- *Scored month:* a month-end with a score for at least 20 roots. A root scored in fewer than half of the scored
  months since its first score is reported and kept.
- *Ends:* the top fifth and the bottom fifth of the scored roots each month (rank percentile ≤ 0.2 or > 0.8).
- *Classes:* the seven above.
- *Within class:* a value less the same month's mean over the root's class.

| check | link | implication | data and method | expected | refuted if | tier |
|---|---|---|---|---|---|---|
| `carry_keeps_its_sign` | who | a standing holder on one side keeps each root's carry on one sign | per root, share of scored month-ends on which the 12-month mean carry has the root's more frequent sign | at least 0.7 in most roots | fewer than half of the scored roots reach 0.7 | descriptive |
| `ends_span_classes` | pressure | the high and low ends of the ranking are not one asset class against another | share of scored months in which the top fifth and the bottom fifth each hold at least three classes | more than half | the share is 0.5 or less | descriptive |
| `ranks_move_between_roots` | trace | the roots at the ends change over time | share of scored months each root spends in the top or bottom fifth; 12-month rank autocorrelation of the score (mean over months) | at least 20 roots reach 0.10; autocorrelation below 0.8 | fewer than 20 roots reach 0.10, or the autocorrelation is 0.8 or more | descriptive |
| `score_is_not_momentum` | trace | carry is its own input | median month-end rank correlation of the score with the 12-month compounded held-contract return | below 0.5 in absolute value | 0.5 or more in absolute value | descriptive |
| `roots_give_enough_bets` | returns | the roots are enough separate bets | G56's weekly cross-sectional effective bets of the 39 roots to 2021-12, reused from its `results.json`, not recomputed | 5 or more | under 5 | descriptive |
| `score_lasts_a_month` | returns | the ranking lasts over the holding period | mean 1-month rank autocorrelation of the score | at least 0.5 | under 0.5 | descriptive |
| `vol_spike_reshuffles_ranks` | failure:vol_spike | a volatility spike reshuffles the ranking | 1-month rank autocorrelation in months with a `vol_spike` day against months without | lower with a spike | the difference (with minus without) is 0 or above | descriptive |
| `equity_bear_joins_the_roots` | failure:equity_bear | in an equity bear market the roots move together | mean pairwise correlation of daily held-contract returns inside and outside `equity_bear` months, 2010-07 to 2025-09 | higher inside by 0.05 or more | the difference is under 0.05 | descriptive |
| `hiking_moves_rate_carry` | failure:hiking_cycle | in a hiking cycle the rate roots' carry moves more | mean absolute monthly change of month-end carry in ZQ, ZT, ZF, ZN, ZB, UB inside over outside `hiking_cycle` months, median of the six | above 1 | the ratio is 1.0 or less | descriptive |
| `dispersion_shrinks_after_2021` | failure:post_2021 | the carry differences are smaller from 2021 on | median cross-sectional interquartile range of the score in `post_2021` months over earlier months | below 1 | the ratio is 1.0 or more | descriptive |

**Reading rule, fixed here.**

- *Mechanism supported* if the who and pressure rows hold and both trace rows hold.
- *Too thin for a screen* if `roots_give_enough_bets` or `ranks_move_between_roots` is refuted.
- No row reads a return after the score date.

### 2b. Power levers (the lead's question; descriptive, no return after a score date)

G56 left the pass probability at 0.175 because 10.37 bets fall 0.12 short of the `theme104` table (10.49 bets,
0.250 at the card's prior). Each lever below is read once, by the rule written here. None reads a return after a
score date.

| lever | read | lifts the read if |
|---|---|---|
| `within_class_bets` (grouping) | weekly cross-sectional effective bets of the 39 roots' held-contract returns less the week's class mean, 2010-07-07 to 2022-01-05 (G56's weeks and code) | 10.49 or more (the score ranked within class, so the book holds what a within-class sort holds) |
| `score_within_class_share` (grouping) | share of the score's cross-sectional variance that is within class (median over scored months) | — reported; a low share means a within-class sort keeps little of the score |
| `horizon_persistence` (horizon) | mean rank autocorrelation of the score at 1, 3 and 6 months | — reported; with autocorrelation $\rho_h$, a longer holding period adds no independent rankings |
| `carry_definitions` (carry definition) | median month-end rank correlation of the score with (i) the raw month-end carry and (ii) the 12-month mean carry without the volatility scaling | — reported; a definition with rank correlation 0.9 or more is the same ranking and cannot add power |

Power is read only through `python -m alpha_research.lead power` tables. No new table is built here, and no lever
is chosen by its result after the fact. A lever that lifts the read goes to the lead as a proposal, not into a
spec.

## 3. Standard panels

- **P1 signal and input audit** — required: coverage by root and by class, carry month-ends per root, late
  starters, the known issues FUT-KI-2, FUT-KI-3, FUT-KI-8, VA-001, VA-003 and VA-009, and the score's
  distribution, ACF and start per root.
- **P4 events, regimes and change over time** — required.
- **P8 redundancy** — required: against 12-month momentum, 252-session volatility and beta to SPY, at month ends.
- **P2 linear relation (beta ± NW SE)** — not used: it would relate the score to later returns.
- **P3 tails (exceedance correlation, tail beta)** — not used: the card states no tail relation between two
  series.
- **P5 multi-asset rotation** — used (cross-sectional card), at short lags only, so that no past return is paired
  with a later one.
- **P6 futures curve** — used (futures card): carry by root and by class, and seasonality.

## 4. P7 predictive looks (counted; at most 3)

- none

Reason: futures specs get no trial slot while no free live source exists (theme file), and the read is 0.175,
under 0.20. A look would add a trial to family `carry` without a way to act on it.
