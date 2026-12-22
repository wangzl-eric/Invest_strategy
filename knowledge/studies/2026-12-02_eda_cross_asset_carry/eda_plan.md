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
| `zero_rates_shrink_the_gap` | failure:zero_rates | with every central bank near zero the gap between the high and the low currencies is small | added 2026-12-22 (G262), for the card's currency form: the mean carry of the three highest minus the three lowest of the eight currencies at each month-end, 2010-06 to 2025-09; its median over month-ends in the `zero_rates` state against its median over the others; a gap only, no return is read | smaller in the state | not smaller in the state | descriptive |

*Row `zero_rates_shrink_the_gap` (2026-12-22, G262).* The thesis lists a fifth failure condition, `zero_rates`, that this plan did not test. The row is not blind: G244's exploration of the same day had already drawn the monthly gap year by year. It records the condition; it is not a fresh prediction.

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

### 2c. Addendum G66: the within-class score (written 2026-12-07, before any data read of it)

*Researcher `ml-lit-basis`, goal G66, the lead's ruling of 2026-12-07 on G64 ("narrow"). Committed and pushed
before any value of the score below is computed. §1–§2b and their results stay as recorded; everything here is a
new read of a new score. What was seen before: the G64 results (`eda.md`, `levers.json`): within-class share 0.217
of the pooled score's spread, within-class weekly bets 15.96 on the 39 roots' returns.*

**Definitions, fixed here.**

- *Classes for this score:* the seven of §2, but a class enters a month only with at least two scored roots that
  month. Rates has only ZQ scored (G64), so it drops out; PL and PA are never scored. That leaves at most 31 roots:
  energy 5, metals 3 (GC, SI, HG), agriculture 7, livestock 3, equity 5, currencies 8.
- *Within-class score* $w$: the §2 score ranked inside its class at each month-end (average ranks for ties), centred
  and scaled to $(r - (n_c+1)/2)/(n_c-1)$, which runs from $-0.5$ to $+0.5$ in every class. A screen would rank $w$
  across all roots. A class therefore holds no net bet, and no class's carry level enters.
- *Within-class scored month:* a month-end with $w$ for at least 20 roots. Ends: rank percentile of $w$ across
  roots $\le 0.2$ or $> 0.8$.
- *Within-class momentum:* the 12-month compounded held-contract return ranked inside its class the same way.

| check | link | implication | data and method | expected | refuted if |
|---|---|---|---|---|---|
| `wc_ranks_move_between_roots` | trace | inside a class the leader changes over time | 12-month rank autocorrelation of $w$ (mean over months); share of within-class scored months each root spends at an end | autocorrelation below 0.8 and at least 20 roots at an end in 10% of months | autocorrelation 0.8 or more, or fewer than 20 roots reach 0.10 |
| `wc_score_lasts_a_month` | returns | the within-class ranking lasts over the holding period | mean 1-month rank autocorrelation of $w$ | at least 0.5 | under 0.5 |
| `wc_score_is_not_momentum` | trace | within-class carry is its own input | median month-end rank correlation of $w$ with within-class momentum | below 0.5 in absolute value | 0.5 or more |
| `wc_roots_give_enough_bets` | returns | the within-class book holds enough separate bets | weekly cross-sectional effective bets of the scorable roots' held-contract returns less the week's class mean (roots in a class with two scored roots in the week's month), G56's weeks 2010-07-07 to 2022-01-05 and code | 5 or more | under 5 |
| `wc_vol_spike_reshuffles` | failure:vol_spike | a volatility spike reshuffles the within-class ranking | 1-month rank autocorrelation of $w$ in months with a `vol_spike` day against months without | lower with a spike | the difference is 0 or above |
| `wc_equity_bear_reshuffles` | failure:equity_bear | a recession moves curves and reshuffles the ranking | the same, `equity_bear` months against others | lower in a bear market | the difference is 0 or above |
| `wc_hiking_turns_fx` | failure:hiking_cycle | a hiking cycle turns the currency ranking over | 1-month rank autocorrelation of $w$ among the eight currencies, `hiking_cycle` months against others | lower in a hiking cycle | the difference is 0 or above |
| `wc_dispersion_after_2021` | failure:post_2021 | the within-class carry differences are smaller from 2021 on | median over classes of the within-class interquartile range of the §2 score, `post_2021` months over earlier months | below 1 | the ratio is 1.0 or more |

Reported beside the checks, with no rule: the median month-end rank correlation of $w$ with the pooled §2 score;
the number of roots and classes in $w$ per month; the share of months each class has its full count.

**Reading rule, fixed here.** The within-class score shows the chain's trace if `wc_ranks_move_between_roots`,
`wc_score_lasts_a_month` and `wc_score_is_not_momentum` all hold. It is too thin for a screen if
`wc_roots_give_enough_bets` is refuted. No row reads a return after a score date. The failure rows describe; none
changes the recommendation on its own.

**Power read, fixed here (the lead's point 3).** A screen's power at a given IC is set by how noisy the mean rank
IC is, and that noise falls with the independent bets in each cross-section *and* with the number of independent
periods. The three planted-signal tables differ in both names and bets, and all three were simulated over the
same span, 2005-01 to the 2025-09-30 clock: 5,389 sessions, 257 non-overlapping 21-session periods (read from the
study's `results.jsonl`, `n_obs` and `n_nonoverlap`). A screen of $w$ would see far fewer periods. So the table is
matched on bets scaled to the table's history:

$$B_{\text{eq}} = B_{w} \times \frac{T_{w}}{257},$$

with $B_w$ the bets of `wc_roots_give_enough_bets` and $T_w$ the within-class scored months from the first one to
2025-09. The table read is the studied one with the largest bets at or below $B_{\text{eq}}$ (G56's convention:
nothing is rounded up): `theme104` (10.49) if $B_{\text{eq}} \ge 10.49$, else `equity12` (5.14) if
$B_{\text{eq}} \ge 5.14$, else `track_a` (4.96), outside the table below 4.96. IC 0.020 and `n_trials` 9 as on the
card. The 0.250 of G64 counts only if this rule gives `theme104`. Not adjusted, but stated: the score's rank
autocorrelation (0.98 at one month in G64, against 0.76 at 21 sessions for the planted score) makes the daily IC
series more persistent than in the tables, which lowers power further.

**P7:** none, for the reason in §4. P1, P4 and P8 are re-run on $w$ (P8 against within-class momentum, volatility,
beta to SPY and the pooled score, without class dummies, since $w$ has no class mean).

### 2d. Addendum G82: the power read again, with the ICE roots (written 2026-12-08, before any ICE score is read)

*Researcher `ml-lit-basis`, goal G82. The lead's assignment of 2026-12-08: the ICE daily bars
(`databento/futures_bars/ice/1d`) were signed off WARN by the owner (DX96, #249), and the close memo of G71 named
them as this card's first reopen path. Committed and pushed before any ICE carry, score or return is computed.
§1–§2c and their results stay as recorded; this addendum changes no definition of §2c, it adds roots.*

*What was seen before: the G66 read (`eda.md` §7b, `wc_report.json`): 13.44 weekly within-class bets on 31 CME
roots, 173 scored months, $B_{\text{eq}} = 9.05$, table `equity12`, read 0.175. From the data work on the ICE bars
(G77): which days each ICE root has two traded-cycle contracts with a close (carry-ready share C, G, I, CC, CT, KC,
SB 1.00, SO3 0.99, Z 0.72, R 0.48, MME 0.24, MFS 0.16). No ICE carry level, return or score has been read.*

**ICE roots and classes, fixed here.** G energy; C, CC, KC, SB, CT agriculture; Z, MFS, MME equity; R, I, SO3
rates. Read through `research.check_verified` on the ICE dataset (the sign-off is in the data ledger) from the clean
layer, exchange rows only, each contract and date once.

**ICE carry.** On each date, from the traded-cycle contracts with a close whose expiration is more than 30 calendar
days away (a stand-in for the CME chains' notice or last-trade deadline; it keeps delivery months out): *front* is
the nearest, *next* the following one. Carry $= (\ln F_{\text{front}} - \ln F_{\text{next}}) \cdot 365 / (T_{\text{next}}
- T_{\text{front}})$ in days, the CME definition. A date has carry only with both closes, so MFS, MME, R and Z
count only on their carry-ready days, as the sign-off allows. Both prices are ICE last trades of the same UTC day.

**ICE returns.** The daily return of the front contract: its close over its own previous close (any rank of either
pull, within five sessions), never spliced with another contract or with a settle. On a roll the new front's
return is read from its own previous close.

**Score and $w$.** The §2 score (12-month mean of month-end carry with at least 15 carry days in the month and 10
of 12 months, over the root's 252-session volatility with at least 230 sessions) and the §2c within-class rank,
over the 31 CME roots of §2c plus every ICE root that gets a score. A class enters a month with two or more scored
roots, so the rates class comes back if two of ZQ, R, I and SO3 are scored that month.

**Bets, counted over each root's own history.** The ICE roots exist only from 2018-12-26, so a single weekly
covariance over §2c's weeks cannot hold them. The rule:

- $k$ = (§2c bets of the CME and ICE roots in $w$) / (§2c bets of the 31 CME roots), both on the same weeks: G56's
  weekly window to 2022-01-05, rows where every root of the larger set has a return (the code of `wc_bets`).
- Bets per month: 13.44 (as recorded) in a scored month with no ICE root in $w$; $13.44\,k$ in a month with one.
- $B_{\text{eq}} = \sum_t B_t / 257$ over the scored months to 2025-09; with no ICE root this is the recorded
  13.44 × 173 / 257 = 9.05.
- Table and read as §2c: the studied table with the largest bets at or below $B_{\text{eq}}$; `python -m
  alpha_research.lead power --test screen --universe <table> --scope cross_sectional --ic 0.020 --n-trials 9`.
  The line is 0.20 (fixed before any value, the G66 rule).

Reported beside the read, with no rule: each ICE root's scored months and its first one, the share of those months
up to 2021-12, $k$ without each ICE root in turn, and $k$ on weeks to 2025-09-30 (the descriptive window). Not
adjusted, stated: about 150 common weeks for about 40 roots spread the sample eigenvalues and lower both bet counts;
the hours between an ICE last trade and a CME settle lower measured correlations and raise the larger count.

**Mixing CME settles with ICE last trades.** The book would rank each root's carry (ICE carry from two ICE closes of
one date, CME carry from settles) and hold each root's own contract. Kept honest by:

- each root's return from its own source and contract only, never a return from a settle to a last trade;
- a monthly (21-session) holding period in any screen, entering and leaving at each root's own close of the same
  date, so the timing gap is at most the hours between ICE's last trade and CME's settle on one day out of 21;
- no daily-horizon test on the mixed book.

The bets here use weekly returns under the same rules.

**Decision rule.** At or above 0.20: recommend the next step (an EDA amendment re-running §2c's checks on the wider
$w$, or a spec) and stop. Below 0.20: the card stays closed; say what would reopen it. No P7 look, screen, condition
test or review.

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
