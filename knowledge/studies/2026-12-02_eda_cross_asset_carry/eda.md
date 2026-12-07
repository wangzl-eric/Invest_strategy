# EDA — IDEA-067 carry across futures classes (39 CME roots)

*2026-12-07 · descriptive data to 2025-09-30, P7 looks to 2021-12-31 (none used) (lake only) · plan: [eda_plan.md](eda_plan.md) (written 2026-12-02, amended 2026-12-07 to the 39 roots, pushed in d939070 before any data run) · notebook: [eda.ipynb](eda.ipynb) · levers: [levers.json](levers.json)*

**In one paragraph.**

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

<!-- eda-checks:start -->
> **Failure conditions not found in the data:** equity_bear_joins_the_roots (equity_bear), dispersion_shrinks_after_2021 (post_2021).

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

## 7. Predictive looks

Predictive looks: 0

The plan used none: futures specs have no trial slot while no free live source exists, and the pooled read is
under 0.20.

## 8. Conclusion

Recommendation: narrow
Reason: the chain's descriptive links held on 32 scoreable roots (ends span classes, the ranking turns over, it is not momentum), but the pooled sort stays at 0.175 on G56's 10.37 bets while a within-class ranking, the construction of the source paper, gives 15.96 bets and reads 0.250; the narrower card is carry ranked within each asset class, a new score definition (only 22% of the current score is within class), and it still waits for a free live source before any spec.
Concluded: 2026-12-07
Lead decision: pending
