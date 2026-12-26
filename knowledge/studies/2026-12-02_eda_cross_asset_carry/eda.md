# EDA — IDEA-067 carry across futures classes (39 CME roots)

*2026-12-07 · descriptive data to 2025-09-30, P7 looks to 2021-12-31 (none used) (lake only) · plan: [eda_plan.md](eda_plan.md) (written 2026-12-02, amended 2026-12-07 to the 39 roots, pushed in d939070 before any data run) · notebook: [eda.ipynb](eda.ipynb) · levers: [levers.json](levers.json) · G66 addendum: plan §2c pushed in 44c46f3, results in [wc_report.json](wc_report.json) and section 7b*

*Note, 2026-12-24: the pass-chance reads below (0.175, the 0.20 line) are history: that line was abolished on 2026-12-21
(DX165) and is no reason in force. The card was reopened on 2026-12-22, narrowed to currencies, and closed on 2026-12-23
after its one recorded run (ledger row 105): the condition written before the run did not hold.*

**G82 in one paragraph (the power read again, with the ICE roots; section 7c).**

- **What changed.** The owner signed off the ICE daily bars on 2026-12-08 (DX96). The plan addendum §2d fixed the
  rule before any ICE value was read (pushed in 7240be8): same score, same within-class rank, same prior and the
  same table as the 0.175 read, with the ICE roots added.
- **Seven ICE roots score**: gasoil, London and New York cocoa, coffee and the two short-rate futures (Euribor,
  SONIA) from 2019-11, cotton from 2024-04. With ZQ, the two short rates bring the rates class back. Sugar, the
  FTSE, the gilt and the two MSCI minis never get 10 of 12 months of carry.
- **More bets, too few months.** In the 71 months with ICE roots, the within-class bets rise by a factor of 1.24
  (13.89 against 11.16 on the same 158 weeks), to 16.73. Scaled to the tables' 257 periods:
  $(13.44 \times 102 + 16.73 \times 71)/257 = \mathbf{9.95}$, still under `theme104`'s 10.49. The table stays
  `equity12` and the read stays **0.175**, under the 0.20 line.
- **Robust to the root list.** Counting all 12 ICE roots in every month from 2019-11 would give 10.44, still
  under 10.49.
- **Recommendation: the card stays closed** (section 8). It reopens after about nine more scored months at this
  breadth, which needs the exploratory cutoff moved past 2025-09 (the owner's call), and a free live source.

**G66 in one paragraph (the within-class score; section 7b).**

- **The score.** The lead ruled G64 "narrow". The card now ranks carry over volatility **inside each asset class**
  (centred rank from −0.5 to +0.5, so no class bet). 31 roots in six classes score in all 173 months from 2011-05
  to 2025-09. Rates drop out: only ZQ scores in that class.
- **The trace holds** by the addendum's rule. 26 of 31 roots reach an end of the ranking in 10% of months; the
  12-month rank autocorrelation is 0.63; the overlap with within-class momentum is 0.25.
- **Breadth.** The within-class book of these 31 roots holds **13.44** weekly bets (G64's 15.96 counted all 39
  roots, including eight that never score).
- **Power: 0.175, not 0.250.** The power tables were simulated over 257 non-overlapping months; this score has 173.
  Scaled to the tables' history the bets are $13.44 \times 173/257 = 9.05$, under `theme104`'s 10.49. So the
  table is `equity12` and the read is **0.175**, under the 0.20 line. G64's 0.250 does not count.
- **Recommendation: close** (section 8). The idea is sound and the data show its trace. But the data in hand cannot
  test it with power: they hold too few independent bets and too few months.

**G64 in one paragraph (the pooled score, as recorded).**

- **Coverage.** Of G56's 39 roots, **32** can be scored. The four Treasury notes and bonds beyond ZN and ZQ, ZN
  itself, and PL and PA have a month-end carry too rarely for a 12-month mean.
- **The chain.** It holds by the plan's rule:
  - the ends of the ranking span three or four asset classes in 98% of months;
  - the ranking turns over (12-month rank autocorrelation 0.61);
  - it is not momentum (median rank correlation 0.42).
- **Breadth, reused from G56.** The cards' power table still reads **0.175**: the pooled sort sees 10.37 weekly
  cross-sectional bets against the 10.49 line.
- **The lever the lead asked for.** Ranking **within asset class** raises the weekly bets to **15.96**, which reads
  **0.250** on the `theme104` table. But only **22%** of the current score's cross-sectional spread lies within a
  class, so a within-class sort is a different score, not this one with more breadth.
- **The other levers.** A longer horizon adds nothing (rank autocorrelation 0.98, 0.93, 0.82 at 1, 3, 6 months).
  Dropping the volatility scaling gives the same ranking (0.94).
- No row pairs the score with later returns.

## 1. Economic logic

The card's thesis: whoever must hold the unattractive side of a curve (a hedger, a funding user, a product book)
pays the taker of the high-carry side, who bears crash exposure.

What the data add:

- **The sign is set by class more than by root.**
  - Gold, silver, copper, wheat and three currencies (6J, 6S, 6M) keep one carry sign in 95% to 100% of months:
    metals in contango, 6M (peso) at positive carry, yen and franc at negative.
  - Crude, heating oil, soybeans, 6A and the equity indices flip often (51% to 64%).
  - 17 of 32 roots keep one sign 70% of the time. That just clears the plan's "most".
- **The pooled ranking is mostly a class ranking.** 78% of the score's cross-sectional spread lies between classes.
  Momentum, volatility and beta with class dummies explain 65% of its ranks; without the class dummies, 36%. A
  pooled sort is long fed funds, the peso, gasoline and Brent, and short natural gas, hogs, feeder cattle and the
  funding currencies. That is close
  to "currency carry plus commodity curve shape".
- **That matches what the source paper does not do.** Koijen, Moskowitz, Pedersen and Vrugt sort **within** each
  asset class. The card's prior (class Sharpe ratios 0.5 to 0.9) comes from within-class sorts, not from a pooled
  one. That is the case for the within-class lever below.
- **Weakest link.** None of our data identifies the payer, as in IDEA-065. The COT ingest of G61 (IDEA-073) now
  could, for the commodity roots.

## 2. Implications: results

> Which day: `vol_spike` by the known day: a session carries the state of the VIX close before it. (Line added 2026-12-24.)

<!-- eda-checks:start -->
> **Failure rows refuted by their own line (read each row for which way it was asked):** equity_bear_joins_the_roots (equity_bear), dispersion_shrinks_after_2021 (post_2021).

| check | link | implication | refuted if | result | key numbers |
|---|---|---|---|---|---|
| `carry_keeps_its_sign` | who | a standing holder on one side keeps each root's carry on one sign | fewer than half of the scored roots keep their 12-month mean carry on its more frequent sign on 70% of scored month-ends | holds — 17 of 32 roots keep one sign on 70% of month-ends | share_on_main_sign {'CL': 0.561, 'NG': 0.867, 'HO': 0.566, 'RB': 0.728, 'GC': 1.0, 'SI': 1.0, 'HG': 0.948, 'ZC': 0.595, 'ZS': 0.538, 'ZW': 1.0, 'ES': 0.636, 'NQ': 0.532, 'ZN': None, 'ZQ': 0.705, 'BZ': 0.671, 'PL': None, 'PA': None, 'ZM': 0.647, 'ZL': 0.746, 'ZO': 0.514, 'ZR': 0.751, 'LE': 0.613, 'HE': 0.936, 'GF': 0.757, '6E': 0.925, '6J': 1.0, '6B': 0.613, '6A': 0.503, '6C': 0.584, '6S': 1.0, '6N': 0.775, '6M': 1.0, 'ZT': None, 'ZF': None, 'ZB': None, 'UB': None, 'YM': 0.688, 'EMD': 0.514, 'NKD': 0.728}, roots_at_0_7 17, scored_roots 32 |
| `ends_span_classes` | pressure | the high and low ends of the ranking are not one asset class against another | the share of scored months whose top fifth and bottom fifth each hold at least three classes is 0.5 or less | holds — share 0.98 | share 0.977, median_classes_top 3, median_classes_bottom 4, months 173 |
| `ranks_move_between_roots` | trace | the roots at the ends change over time | fewer than 20 roots spend 10% of scored months in the top or bottom fifth, or the 12-month rank autocorrelation is 0.8 or more | holds — 25 roots reach 10%; 12-month rank autocorrelation 0.61 | roots_at_10pct 25, rank_autocorr_12m 0.607, share_at_an_end {'CL': 0.393, 'NG': 0.74, 'HO': 0.416, 'RB': 0.595, 'GC': 0.064, 'SI': 0.0, 'HG': 0.006, 'ZC': 0.676, 'ZS': 0.41, 'ZW': 0.491, 'ES': 0.139, 'NQ': 0.046, 'ZN': None, 'ZQ': 0.931, 'BZ': 0.636, 'PL': None, 'PA': None, 'ZM': 0.532, 'ZL': 0.208, 'ZO': 0.416, 'ZR': 0.827, 'LE': 0.705, 'HE': 0.861, 'GF': 0.728, '6E': 0.168, '6J': 0.225, '6B': 0.0, '6A': 0.324, '6C': 0.023, '6S': 0.491, '6N': 0.422, '6M': 0.988, 'ZT': None, 'ZF': None, 'ZB': None, 'UB': None, 'YM': 0.289, 'EMD': 0.017, 'NKD': 0.231}, months 173, first 2011-05, last 2025-09 |
| `score_is_not_momentum` | trace | carry is its own input, not 12-month momentum read again | the median month-end rank correlation of the score with the 12-month held-contract return is 0.5 or more in absolute value | holds — median rank correlation with momentum 0.42 | median_rank_corr 0.416, mean_rank_corr 0.36, months 173 |
| `roots_give_enough_bets` | returns | the 39 roots are enough separate bets (G56's weekly cross-sectional count, reused) | G56's weekly cross-sectional effective bets of the 39 roots are under 5 | holds — 10.37 weekly cross-sectional bets (G56) | bets_xs_weekly 10.4, bets_raw_weekly 8.66, weeks 601, source G56 results.json |
| `score_lasts_a_month` | returns | the ranking lasts over the holding period | the mean 1-month rank autocorrelation of the score is under 0.5 | holds — 0.98 | rank_autocorr_1m 0.981, pairs 172 |
| `vol_spike_reshuffles_ranks` | failure:vol_spike | a volatility spike reshuffles the ranking | the 1-month rank autocorrelation in months with a vol_spike day minus months without is 0 or above | holds — difference -0.009 | with_spike 0.976, without 0.985, difference -0.009, months_with 61, months_without 111 |
| `equity_bear_joins_the_roots` | failure:equity_bear | in an equity bear market the roots move together | mean pairwise daily correlation inside equity_bear months exceeds outside by under 0.05 | **refuted** — correlation 0.14 outside, 0.19 inside | inside 0.188, outside 0.14, difference 0.048, days_inside 49, days_outside 4211 |
| `hiking_moves_rate_carry` | failure:hiking_cycle | in a hiking cycle the rate roots' carry moves more | the median over ZQ, ZT, ZF, ZN, ZB, UB of mean |monthly change of carry| inside over outside hiking_cycle is 1.0 or less | holds — median ratio 1.30 | median_ratio 1.3, ratio_by_root {'ZQ': 5.466, 'ZT': 1.974, 'ZF': 0.927, 'ZN': 0.443, 'ZB': 1.566, 'UB': 1.026}, months_inside {'ZQ': 12, 'ZT': 4, 'ZF': 4, 'ZN': 4, 'ZB': 4, 'UB': 4} |
| `dispersion_shrinks_after_2021` | failure:post_2021 | the carry differences are smaller from 2021 on | median cross-sectional interquartile range of the score in post_2021 months over earlier months is 1.0 or more | **refuted** — ratio 1.20 | ratio 1.2, median_post 0.407, median_before 0.338, months_post 57, months_before 116 |
| `wc_ranks_move_between_roots` | trace | (2c) inside a class the leader changes over time | the 12-month rank autocorrelation of w is 0.8 or more, or fewer than 20 roots spend 10% of months at an end | holds — 26 of 31 roots reach 10%; 12-month rank autocorrelation 0.63 | roots_at_10pct 26, roots_in_w 31, rank_autocorr_12m 0.631, share_at_an_end {'CL': 0.145, 'NG': 0.861, 'HO': 0.173, 'RB': 0.601, 'GC': 0.792, 'SI': 0.486, 'HG': 0.723, 'ZC': 0.324, 'ZS': 0.023, 'ZW': 0.289, 'ES': 0.139, 'NQ': 0.283, 'BZ': 0.22, 'ZM': 0.52, 'ZL': 0.087, 'ZO': 0.202, 'ZR': 0.555, 'LE': 0.532, 'HE': 0.775, 'GF': 0.694, '6E': 0.006, '6J': 0.225, '6B': 0.058, '6A': 0.191, '6C': 0.04, '6S': 0.769, '6N': 0.711, '6M': 1.0, 'YM': 0.613, 'EMD': 0.162, 'NKD': 0.803}, months 173, first 2011-05, last 2025-09 |
| `wc_score_lasts_a_month` | returns | (2c) the within-class ranking lasts over the holding period | the mean 1-month rank autocorrelation of w is under 0.5 | holds — 0.96 | rank_autocorr_1m 0.957, pairs 172 |
| `wc_score_is_not_momentum` | trace | (2c) within-class carry is its own input | the median month-end rank correlation of w with within-class momentum is 0.5 or more in absolute value | holds — median rank correlation with within-class momentum 0.25 | median_rank_corr 0.246, mean_rank_corr 0.246, months 173 |
| `wc_roots_give_enough_bets` | returns | (2c) the within-class book holds enough separate bets | weekly cross-sectional bets of the w roots' returns less the class mean are under 5 | holds — 13.44 weekly within-class bets on 31 roots | bets_within_class 13.4, roots 31, weeks 601, first 2010-07-07, last 2022-01-05 |
| `wc_vol_spike_reshuffles` | failure:vol_spike | (2c) a volatility spike reshuffles the within-class ranking | the 1-month rank autocorrelation of w with a vol_spike day minus without is 0 or above | holds — difference -0.014 | inside 0.948, outside 0.962, difference -0.014, months_inside 61, months_outside 111 |
| `wc_equity_bear_reshuffles` | failure:equity_bear | (2c) a recession moves curves and reshuffles the within-class ranking | the 1-month rank autocorrelation of w in equity_bear months minus other months is 0 or above | holds — difference -0.028 | inside 0.929, outside 0.957, difference -0.028, months_inside 2, months_outside 170 |
| `wc_hiking_turns_fx` | failure:hiking_cycle | (2c) a hiking cycle turns the currency ranking over | the 1-month rank autocorrelation of w among the eight currencies in hiking_cycle months minus others is 0 or above | holds — difference -0.002 | inside 0.994, outside 0.996, difference -0.002, months_inside 12, months_outside 160 |
| `wc_dispersion_after_2021` | failure:post_2021 | (2c) the within-class carry differences are smaller from 2021 on | the median over classes of the within-class IQR of the score, post_2021 over earlier months, is 1.0 or more | holds — median ratio over classes 0.98 | median_ratio 0.979, by_class {'energy': 0.786, 'metals': 4.055, 'agriculture': 1.068, 'equity': 1.049, 'livestock': 0.688, 'fx': 0.909}, months_post 57 |
| `zero_rates_shrink_the_gap` | failure:zero_rates | with every central bank near zero the gap between the high and the low currencies is small | median month-end gap (three highest less three lowest currencies) in the zero_rates state is not below the median outside it | holds — numbers kept on the owner's computer (exchange terms) |  |
<!-- eda-checks:end -->

**How to read the failure rows.** `holds` means the sentence in the row was seen.

- *Seen:* the ranking reshuffles slightly after a volatility spike (−0.009, small). Rate carry moves more in hiking
  cycles (median ratio 1.30), but on only 4 inside months for five of the six rate roots, and ZN's ratio is 0.44.
- *Not seen:* the roots joining in a bear market (+0.048, just under 0.05, on 49 sessions). Dispersion shrinking
  after 2021: it is 1.20 times its earlier level.

**By the plan's reading rule.** The who and pressure rows hold and both trace rows hold: the mechanism is
**supported**. Neither breadth row is refuted, so it is not "too thin" by the rule. The power read is separate: it
stays 0.175 pooled.

**Run record.**

- The first run computed 252-session volatility and 12-month momentum on the union calendar of the 39 roots, about
  300 rows a year to 2016, because some roots trade on other roots' holidays. No root reached 230 of its own sessions
  in 252 rows before 2016, so scored months started in 2016-08 (110 months).
- That is a code error against the plan, which says "over 252 sessions of the root's daily held-contract returns".
  It was fixed to each root's own sessions; nothing else changed. All rows were re-run on 173 scored months from
  2011-05. The first run's numbers are not used.
- What moved between the runs: the 12-month rank autocorrelation, 0.56 to 0.61; the within-class share, 0.12 to
  0.22; the post-2021 ratio, 1.12 to 1.20. Every status stayed the same.

## 3. Standard panels

**P1 signal and input audit.**

*Coverage.*

- Every one of the 39 roots returns from 2010-06-08, with 3,867 to 3,938 return days.
- The late starters KE, SDA, TN, RTY and SR3 are reported, not scored (G56's rule).
- 32 roots are scored in 2011-2025 (median 32 a month); 173 of 174 month-ends have 20 or more.

*The seven unscored roots.* ZN, ZT, ZF, ZB, UB, PL and PA reach 15 carry sessions in only 122 or 123 of 184
months: their second contract has a settle only part of the quarter. A 12-month mean then rarely finds 10 of 12
months. This is the same gap G61 found in ZT and ZF. A spec would need a carry read off the quarterly cycle.

*Distribution of the score.*

- Bounded for most roots.
- ZQ (fed funds) is the outlier: mean 4.5, s.d. 7.6. Its tiny volatility makes carry over volatility large, so ZQ
  sits at an end in 93% of months.
- A ranking limits the damage; a size-based weight would not.

![score by class](eda_assets/p1_score_by_class.png)

**P4 events, regimes and change over time.**

- *Event anchors.* 13 of the 17 anchors inside the series verify on the equal-weight basket of the 39. The first
  three date before the series and are not read.
- *Interquartile range of the score.*
  - Higher in `hiking_cycle` months (0.53 against 0.35, 12 months) and in `post_2021` (0.42 against 0.34).
  - Mean breaks at 2020-09, 2022-06 and 2024-09. Segments: 0.35, 0.25, 0.56 (the 2022-24 hiking years), then 0.34.

![dispersion](eda_assets/p4_dispersion.png)

**P8 redundancy** (month ends, ranks across the scored roots):

| trait | mean rank corr | t (NW) |
|---|---|---|
| 12-month momentum | **0.36** | 7.9 |
| beta to SPY | 0.23 | 3.8 |
| 252-session volatility | −0.08 | −0.8 |

The residual share of the score's ranks is 0.35 with class dummies and 0.64 without.

**P5 rotation** (past 21-session return, short lags only):

- Rank correlation 0.92 at 1 session and 0.69 at 5.
- The first principal component of the 39 daily returns carries 19% to 30% over rolling 3-year windows.

**P6 curves.**

- *By class.* Median carry is negative in all five metals, six of seven grains (soymeal at +1%), all three
  livestock roots and natural gas. It is positive in the rate roots, the equity indices, 6M and 6N.
- *Seasonality.* Gas, gasoline and hogs are strongly seasonal: hogs' median runs from −1.20 in March to +1.00 in
  July; gas falls to −0.80 in September. The 12-month mean in the score takes this out by design.

![seasonality](eda_assets/p6_seasonality.png)

## 4. Failure conditions

| condition | proxy | seen? | numbers |
|---|---|---|---|
| a volatility spike forces risk takers to cut | `vol_spike` | slightly | 1-month rank autocorrelation 0.976 in months with a spike day against 0.985 (61 against 111 months) |
| a long equity bear market | `equity_bear` | no (just under the line) | mean pairwise daily correlation 0.19 inside against 0.14 outside, 49 sessions |
| fast hikes misprice the rate curves | `hiking_cycle` | yes, thinly | median ratio 1.30 over six rate roots; ZQ 5.5, ZT 2.0, ZB 1.6, UB 1.0, ZF 0.9, ZN 0.4, mostly on 4 inside months |
| publication crowds the ranking | `post_2021` | no | interquartile range 1.20 times its earlier level |
| every central bank near zero shrinks the gap (added 2026-12-22, G262; currencies only) | `zero_rates` | yes: the gap between the three highest and the three lowest currencies is smaller in the state. Not blind: G244 had already shown the gap year by year | numbers kept on the owner's computer (exchange terms) |

## 5. Spec choices

No spec is written. The levers of plan §2b, each read once by the plan's rule:

| lever | read | what it means |
|---|---|---|
| grouping: rank within class | weekly cross-sectional bets of class-demeaned returns **15.96** (pooled 10.37, recomputed; line 10.49) → `theme104` read **0.250** | lifts the read past 0.20, **if** the card's prior of IC 0.020 still holds for a within-class score |
| grouping: what is left of the score | within-class share of the score's variance, median **0.22** | a within-class sort keeps a fifth of today's score: it is a new score |
| horizon | rank autocorrelation 0.981 / 0.925 / 0.819 at 1 / 3 / 6 months | the ranking barely changes month to month, so a longer hold adds no independent rankings; it lowers turnover only |
| carry definition | rank correlation with the raw month-end carry 0.64, with the unscaled 12-month mean 0.94 | dropping the volatility scaling is the same ranking; the raw month-end carry is a different, seasonal one |

The data also force these choices: the rate roots and PL and PA need a carry read off their quarterly cycle; ZQ's
score needs a cap or a rank; and no free live source for the futures exists (theme file, IDEA-067 card).

## 6. Prior and power

- *Expected effect.* Monthly cross-sectional rank IC 0.020 (card, written 2026-12-02 before any data). It is not
  revised here: nothing looked at returns after the score.
- *Pooled read.* `lead power --test screen --universe theme104|equity12 --scope cross_sectional --ic 0.020
  --n-trials 9`:
  - G56's 10.37 bets sit below `theme104`'s 10.49, so the read stays the `equity12` value, **0.175**;
  - the command notes that n_trials 9 is past its table, which overstates.
- *Within-class read.* 15.96 bets would read **0.250** (`theme104`), still overstated the same way.
- *A caution on that read.* The prior was set from KMPV's class-level results, which are within-class sorts. So
  0.020 is, if anything, a better fit for a within-class score than for the pooled one. That is judgement, not a
  measurement.
- No one-sign check: it needs a predictive look.
- *G66, the within-class score (section 7b):* bets scaled to the tables' history give 9.05, so the read is
  `equity12`'s **0.175**; the 0.250 above does not count.

## 7. Predictive looks

Predictive looks: 0

The plan used none: futures specs have no trial slot while no free live source exists, and the pooled read is
under 0.20.

## 7b. Addendum G66: carry ranked within asset class

*Plan: [eda_plan.md §2c](eda_plan.md), committed and pushed (44c46f3) before any value of $w$ was computed.
Notebook: the cells after "Addendum G66" in [eda.ipynb](eda.ipynb). The check rows are the `wc_` rows of section 2.*

**What $w$ is.** For each class with two or more scored roots, the month-end score (12-month mean carry over
volatility) is ranked inside the class and centred: $w = (r - (n_c+1)/2)/(n_c-1)$. The top root of every class
gets $+0.5$ and the bottom gets $-0.5$. A screen would rank $w$ across all roots, so each class is long its own
high-carry roots and short its low-carry roots.

*Intuition:* the pooled score asked "is the peso's carry higher than natural gas's?". $w$ asks only "is the
peso's carry high for a currency?". Of the pooled ranking, 78% was the first question (G64). $w$ keeps only the
second.

**Coverage (P1).**

- 31 roots in every one of the 173 months, six classes, each class full in every month: energy 5, metals 3 (GC,
  SI, HG), agriculture 7, livestock 3, equity 5, currencies 8.
- Left out: the rate roots (ZN, ZT, ZF, ZB, UB never score; ZQ is alone in its class) and PL, PA.

**Who sits where (P1).** The share of months each root spends in the upper or lower part of its class
($w \ge 0.25$ or $\le -0.25$):

| class | mostly high carry | mostly low carry | moves around |
|---|---|---|---|
| currencies | 6M (peso) 100%, 6N 71% | 6S (franc) 100%, 6J 57%, 6E 43% | 6B, 6C, 6A sit in the middle |
| energy | RB 79%, BZ 63% | NG 95%, CL 67% | HO |
| agriculture | ZM 67% | ZW 75%, ZR 58% | ZS, ZO, ZL, ZC |
| equity index | YM 80% | NQ 76% | ES, NKD, EMD |
| metals | — | GC 57% | SI, HG |
| livestock | LE 50% | HE 56% | GF |

- Some classes are close to a fixed tilt. In currencies the peso is always top and the franc always bottom. The
  12-month autocorrelation of $w$ is 0.90 for 6B, 0.83 for 6A, 0.82 for ES and 0.80 for NKD. That is the funding
  currency against the high-rate currency, and the dividend gap between equity indices.
- Others turn over within a year: CL, NG, HO, BZ, ZO, ZR and 6S have 12-month autocorrelations near zero or below,
  as the commodity curves move between contango and backwardation.

![w by class](eda_assets/g66_w_by_class.png)

**The checks (section 2, `wc_` rows).**

| check | result | numbers |
|---|---|---|
| `wc_ranks_move_between_roots` | holds | 26 of 31 roots at an end in 10% of months; 12-month rank autocorrelation 0.63 |
| `wc_score_lasts_a_month` | holds | 1-month rank autocorrelation 0.96 |
| `wc_score_is_not_momentum` | holds | median rank correlation with within-class momentum 0.25 |
| `wc_roots_give_enough_bets` | holds | 13.44 weekly within-class bets on 31 roots, 601 weeks 2010-07 to 2022-01 |
| `wc_vol_spike_reshuffles` | holds, small | 1-month rank autocorrelation 0.948 with a spike day against 0.962 (61 against 111 months) |
| `wc_equity_bear_reshuffles` | holds, 2 months | 0.929 against 0.957; only 2 bear months in the sample |
| `wc_hiking_turns_fx` | holds, negligible | currencies 0.994 against 0.996, 12 hiking months |
| `wc_dispersion_after_2021` | holds, mixed | median ratio over classes 0.98: energy 0.79, livestock 0.69, currencies 0.91 shrink; metals 4.06, agriculture 1.07, equity 1.05 do not |

**By the addendum's reading rule:** the three trace rows hold, so $w$ shows the chain's trace. The breadth row
holds, so it is not too thin by the rule's floor of 5. The failure rows all lean the expected way, but each
difference is small or rests on a handful of months; read together they say little.

**Regimes and change over time (P4).**

- The 1-month rank autocorrelation by regime state (more than half the month in the state): vol_spike 0.926 in 7
  months against 0.958; equity_bear 0.929 in 2 against 0.957; post_2021 0.961 against 0.955. In hiking months the
  whole $w$ ranking is *more* stable (0.976 against 0.956), the opposite of the currency-only row.
- One mean break, in 2015-11: 0.940 before, 0.964 after. The ranking has become steadier, not noisier.
- The mean absolute monthly change of $w$ is 0.02 to 0.04 a year throughout, so turnover is low and even.

![persistence](eda_assets/g66_p4_persistence.png)

**Redundancy (P8)**, month-end rank correlations with $w$, mean over 173 months (NW t):

| trait | rank correlation | t | months with \|corr\| > 0.5 |
|---|---|---|---|
| within-class 12-month momentum | 0.25 | 5.9 | 15% |
| within-class 252-session volatility | −0.02 | −0.3 | 0% |
| within-class beta to SPY | 0.15 | 4.4 | 1% |
| the pooled §2 score | 0.66 | 35.9 | 98% |

- Ranks of the four traits together leave **49%** of $w$'s ranks unexplained; almost all of the explained part
  is the pooled score.
- *Intuition:* this does not contradict G64's 22%. That figure was a share of the score's variance; this is a
  correlation of ranks. Inside a class, the order of the roots on the pooled score and on $w$ is the same by
  construction. So the rank correlation is high even though the class level, most of the pooled score's spread,
  is gone.

**Power: which table, and why (the lead's point 3).**

- *Why breadth alone is not the match.* A screen's t-statistic is the mean rank IC over its standard error. That
  error falls with the independent bets in each month's cross-section and with the number of months. The three
  planted-signal tables were all simulated over the same history: 5,389 sessions, 257 non-overlapping 21-session
  periods (`n_obs` and `n_nonoverlap` in `data/planted_runs/up26_confirm_xs/results.jsonl`). A screen of $w$
  would see 173 months.
- *The rule, fixed in §2c before the data:* $B_{\text{eq}} = B_w \times T_w / 257 = 13.44 \times 173 / 257 =
  \mathbf{9.05}$. That is under `theme104`'s 10.49 and above `equity12`'s 5.14, so the table is `equity12`.
- *Read:* `python -m alpha_research.lead power --test screen --universe equity12 --scope cross_sectional --ic 0.020
  --n-trials 9` gives **0.175**. It is under 0.20 and still overstated: n_trials 9 is past the table's last column.
- *Why 0.250 does not count.* G64 read it from `theme104` on 15.96 bets. Those bets counted eight roots that never
  score, and they ignored that this history is a third shorter than the table's. Neither correction alone moves
  the read off `theme104`: the 31 roots unscaled give 13.44, the 39 roots scaled give $15.96 \times 173/257 =
  10.74$. Only both together, the breadth the test would actually have, fall under the line (9.05). The case is
  the same as IDEA-065's 0.212: the table is set by the breadth of the test itself. The decision is close: 9.05
  against 10.49.
- *Also against power, not adjusted:* $w$'s rank autocorrelation is 0.96 at one month, against 0.76 at 21 sessions
  for the planted score. A persistent score makes the daily IC series persistent, which widens its Newey-West
  error. The true power is lower still.
- *Cross-check by names* (prior.py's default rule): 31 names on a log scale sit nearer `track_a` (18) than
  `theme104` (104); `track_a` reads 0.175 too.

**What would lift it.** Breadth that is independent: the same within-class sort on index, bond and currency futures
outside the United States (KMPV's cross-sections), which the lake does not hold. Or a longer history: at 13.44
bets, $B_{\text{eq}} \ge 10.49$ needs 201 months, about 2.3 more years of scored history. Neither is in hand. A higher
prior would need new evidence, not this data.

**Post hoc, beyond the addendum:** none. Every number above is a §2c row, a §2c reported item, or a P1/P4/P8
panel the addendum named.

## 7c. Addendum G82: the power read with the ICE roots

*2026-12-08, researcher `ml-lit-basis`, goal G82. Rule: plan §2d, pushed in 7240be8 before any ICE carry, return or
score was computed. Code: `g82`, `g82_report` in [checks.py](checks.py); results in
[g82_report.json](g82_report.json), rebuilt by `PYTHONPATH=. python <this folder>/checks.py`. Data: the ICE clean layer, read after `research.check_verified` returned the
owner's WARN sign-off (2026-12-08). Power only: no P7 look, no row pairs a score with a later return.*

**Which ICE roots score (each over its own history, from 2018-12-26).**

| root | class | carry days | carry months | scored months | first scored | share to 2021-12 |
|---|---|---|---|---|---|---|
| G gasoil | energy | 1,706 | 81 | 71 | 2019-11 | 0.37 |
| C London cocoa | agriculture | 1,707 | 81 | 71 | 2019-11 | 0.37 |
| CC cocoa | agriculture | 1,658 | 81 | 71 | 2019-11 | 0.37 |
| KC coffee | agriculture | 1,653 | 81 | 71 | 2019-11 | 0.37 |
| CT cotton | agriculture | 1,496 | 62 | 12 | 2024-04 | 0.00 |
| I Euribor | rates | 1,718 | 81 | 70 | 2019-12 | 0.36 |
| SO3 SONIA | rates | 1,683 | 80 | 70 | 2019-12 | 0.36 |
| SB sugar | agriculture | 1,151 | 53 | 0 | — | — |
| Z FTSE 100 | equity | 831 | 14 | 0 | — | — |
| R Long Gilt | rates | 361 | 3 | 0 | — | — |
| MME MSCI EM | equity | 39 | 0 | 0 | — | — |
| MFS MSCI EAFE | equity | 9 | 0 | 0 | — | — |

- *Why five never score.* The score needs a month-end carry (15 carry days in the month) in 10 of 12 months.
  - Sugar loses four months a year and cotton three: in the months before each contract's expiry the front is
    inside the 30-day deadline, and the next two contracts do not both have a close on enough days.
  - The FTSE, the gilt and the MSCI minis have a second traded contract only in roll weeks (the data's ICE-KI-3).
- *Most of the new weight is out of training.* Only about 36% of an ICE root's scored months fall up to
  2021-12. The ICE history starts in 2019, so most of it lies in 2022-2025.
- *Rates come back.* With I, SO3 and ZQ, the rates class has two or more scored roots in 70 months. The book holds
  a median of 37 roots in a month with ICE roots.

**Bets, by the rule.** On the 158 weeks from 2019-01-02 to 2022-01-05 where all 38 roots (31 CME, 7 ICE) have a
return, the within-class bets are 13.89. The 31 CME roots alone on the same weeks give 11.16. So
$k = 13.89/11.16 = 1.24$.
- *Why 11.16 and not 13.44.* Three years of weeks against 31 to 38 roots spread the sample eigenvalues and lower
  both counts, which is why the rule uses the ratio.
- *The bets per month.* 13.44 in the 102 months before 2019-11. In the 71 months from 2019-11 to 2025-09 they are
  $13.44 \times 1.24 = 16.73$.

$$B_{\text{eq}} = \frac{13.44 \times 102 + 16.73 \times 71}{257} = \frac{2{,}558}{257} = 9.95 < 10.49.$$

**Read.** The table is `equity12`. `python -m alpha_research.lead power --test screen --universe equity12 --scope
cross_sectional --ic 0.020 --n-trials 9 --gate-rules 2` gives **0.175**. This is the table of the G66 read (UP-26
rule set 2), and it is under the 0.20 line. Two caveats push the same way:
- *A new spec would read lower still.* It would have to declare rule set 3, current since UP-29, where `equity12`
  reads 0.075; `theme104` would read 0.325.
- *The read is overstated, as in G66.* `n_trials` 9 is past the tables' last column, and the score is more
  persistent than the planted one.

**Beside the read (no rule).**

| what | $k$ | $B_{\text{eq}}$ |
|---|---|---|
| the rule (7 ICE roots that score, weeks to 2022-01) | 1.24 | 9.95 |
| without each ICE root in turn | 1.17 to 1.28 | — |
| weeks to 2025-09-30 (353 weeks) | 1.17 | — |
| the 8 roots carry-ready every day, every month from 2019-11 | 1.30 | 10.16 |
| all 12 ICE roots, every month from 2019-11 (134 weeks) | 1.38 | 10.44 |

The line needs $k \ge 1.39$ over 71 months. No version of the root list reaches it.

**How far the line is.** The gap is $10.49 \times 257 - 2{,}558 = 138$ bet-months. At 16.73 bets a month that is
about **nine more scored months**, against about 28 at 13.44 without ICE. Months after 2025-09 are the holdout, so
using them needs the exploratory cutoff moved, which is the owner's call. A screen of this card would also still
need a free live source for the futures (G9).

**The CME-ICE mix.** Each root's return comes from its own source and contract, never from a settle to a last trade.
- *Here.* The bets use weekly returns.
- *In a screen.* The holding period would be monthly (21 sessions), entering and leaving at each root's own close
  of the same date, with no daily test. The timing gap is then the hours between ICE's last trade and CME's settle
  on one day out of 21.
- *The one bias it leaves.* Those hours lower measured cross-correlations and raise the bet count. Here that bias
  works toward a pass, and the read still does not reach the line.

## 8. Conclusion

*G64 (the pooled score): the researcher recommended narrowing to a within-class score and the lead accepted
"narrow" on 2026-12-07. G66 (the within-class score) recommended close, and the lead closed the card on
2026-12-07; its reason, as recorded: carry ranked within asset class shows the chain's trace on 31 roots (the leader inside a class changes, 12-month rank autocorrelation 0.63; it lasts a month, 0.96; it is not within-class momentum, 0.25) and holds 13.44 weekly bets, but by the power rule fixed before the data those bets scaled to the tables' 257 periods are 9.05 on 173 months, under theme104's 10.49, so the pass probability read is equity12's 0.175, under the 0.20 line (and overstated, by n_trials 9 and by the score's persistence); G64's 0.250 does not count; with no powered trial possible on the data in hand and no free live source (G9), the card closes until independent breadth (non-US futures) or about 28 more months of history are in hand.*

*The lines below are G82's conclusion, after the ICE breadth (section 7c).*

Recommendation: close
Reason: with the seven ICE roots that score (gasoil, both cocoas, coffee, Euribor, SONIA from 2019-11; cotton from 2024-04) the within-class bets rise by k = 1.24 to 16.73 in the 71 months from 2019-11, but scaled to the tables' 257 periods the bets are 9.95, under theme104's 10.49 (10.44 even with all 12 ICE roots in every month), so the read stays equity12's 0.175 under the rule set of the G66 read (0.075 under rule set 3, current for a new spec), under the 0.20 line; the card stays closed and reopens after about nine more scored months at this breadth (the exploratory cutoff moved past 2025-09, the owner's call) and a free live source (G9).
Concluded: 2026-12-08
Lead decision: close (lead, 2026-12-08)
