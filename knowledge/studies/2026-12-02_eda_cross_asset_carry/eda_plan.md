# EDA plan — IDEA-067 carry across futures classes

*Written 2026-12-02. Commit this file **before** running any data (DX42, design §3a step 3). Anything
added after the first data run goes into `eda.md` marked post hoc, never back into this plan.*
*Data: lake only. Descriptive panels and checks read to the exploratory cutoff 2025-09-30. A P7
predictive look reads the training period only, to 2021-12-31 (DX52).*

## 1. Economic chain

From the card's thesis, in four links:

- **Who:** hedgers, funding users and product books that must hold one side of a futures curve; the risk taker who holds the other side is paid.
- **Pressure:** their standing demand keeps each curve sloped, so roots differ in carry for long stretches.
- **Trace:** a root's carry keeps its sign for long stretches, and the ranking is spread over asset classes and is not a re-reading of past returns.
- **Returns:** high-carry roots against low-carry roots over the next 21 sessions, across enough separate bets to be measured.

## 2. Implications

**Definitions, fixed here.**
- *Roots:* CL, NG, GC, SI, HG, ZC, ZS, ZW, ES, NQ, RTY, SDA, ZN, ZQ, SR3. RTY from 2017-07-10 (FUT-KI-2). Every root from its first chain date otherwise.
- *Carry:* the `carry` field of `curve_features` (point-in-time chain). A month-end value is the last non-missing value of the month, in a month with at least 15 sessions that have one.
- *Score:* mean of the last 12 month-end carry values (at least 10 present), divided by the standard deviation over 252 sessions (at least 230 present) of the root's daily held-contract returns. *Held-contract returns*, here and in every row below, are `continuous_returns` of the platform's rolled series on the chain, not the front leg of `curve_features` and not `futures_returns`, which raises for roots with no EIA series.
- *Scored month:* a month-end with a score for at least 8 roots. A root that is scored in fewer than half of the scored months since its first score is reported and kept.
- *Classes:* energy (CL, NG), metals (GC, SI, HG), grains (ZC, ZS, ZW), equity (ES, NQ, RTY, SDA), rates (ZN, ZQ, SR3).

| check | link | implication | data and method | expected | refuted if | tier |
|---|---|---|---|---|---|---|
| `carry_keeps_its_sign` | who | a standing holder on one side keeps each root's carry on one sign | per root, share of scored month-ends on which the 12-month mean carry has the root's more frequent sign | at least 0.7 in most roots | fewer than half of the scored roots reach 0.7 | descriptive |
| `ends_span_classes` | pressure | the high and low ends of the ranking are not one asset class against another | share of scored months in which the top three and the bottom three each hold at least two classes | more than half | the share is 0.5 or less | descriptive |
| `ranks_move_between_roots` | trace | the roots at the ends change over time | share of scored months each root spends in the top three or bottom three; 12-month rank autocorrelation of the score | at least 8 roots reach 0.10; autocorrelation below 0.8 | fewer than 8 roots reach 0.10, or the autocorrelation is 0.8 or more | descriptive |
| `score_is_not_momentum` | trace | carry is its own input | median month-end rank correlation of the score with the 12-month compounded held-contract return | below 0.5 in absolute value | 0.5 or more in absolute value | descriptive |
| `roots_give_enough_bets` | returns | the roots are enough separate bets | effective number of bets of the correlation matrix of monthly held-contract returns of the roots with at least 90 common months | 5 or more | under 5 | descriptive |
| `score_lasts_a_month` | returns | the ranking lasts over the holding period | mean 1-month rank autocorrelation of the score | at least 0.5 | under 0.5 | descriptive |
| `vol_spike_reshuffles_ranks` | failure:vol_spike | a volatility spike reshuffles the ranking | 1-month rank autocorrelation in months with a `vol_spike` day against months without | lower with a spike | the difference (with minus without) is 0 or above | descriptive |
| `equity_bear_joins_the_roots` | failure:equity_bear | in an equity bear market the roots move together | mean pairwise correlation of daily held-contract returns inside and outside `equity_bear` | higher inside by 0.05 or more | the difference is under 0.05 | descriptive |
| `hiking_moves_rate_carry` | failure:hiking_cycle | in a hiking cycle the rate roots' carry moves more | mean absolute monthly change of carry in ZQ, SR3 and ZN inside over outside `hiking_cycle`, median of the three | above 1 | the ratio is 1.0 or less | descriptive |
| `dispersion_shrinks_after_2021` | failure:post_2021 | the carry differences are smaller from 2021 on | median cross-sectional interquartile range of the score from 2021-01-01 over before | below 1 | the ratio is 1.0 or more | descriptive |

**Reading rule, fixed here.** Mechanism supported if the who and pressure rows hold and both trace rows hold. Too thin for a screen if `roots_give_enough_bets` or `ranks_move_between_roots` is refuted. No row reads a return after the score date.

## 3. Standard panels

- **P1 signal and input audit** — required (including coverage by root and by class, expiry gaps, and the known issues FUT-KI-2, FUT-KI-3, VA-001, VA-003)
- **P4 events, regimes and change over time** — required
- **P8 redundancy** — required (against 12-month momentum, volatility and the one-year leg-return difference of IDEA-065)
- **P2 linear relation (beta ± NW SE)** — not used: it would relate the score to later returns
- **P3 tails (exceedance correlation, tail beta)** — not used: the card states no tail relation between two series
- **P5 multi-asset rotation** — used (cross-sectional card), at short lags only so that no past return is paired with a later one
- **P6 futures curve** — used (futures card): slopes and seasonality by root

## 4. P7 predictive looks (counted; at most 3)

Each look is one signal-ledger row in the card's family (BH and n_trials). A look reads the
training period only: the tool cuts the score and the returns at 2021-12-31 and refuses a later
clock (DX52). A card whose data start after that date has no look to run. Write each as
`- P7-<n>: <question>, horizon <h> sessions, <cross_sectional | time_series>`, or write `none`.

- none
