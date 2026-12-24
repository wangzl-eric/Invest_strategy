# EDA — IDEA-072 12-1 momentum inside each asset class

*2026-12-22, researcher session rf-team-g160-bond-state (G267). Plan committed 2026-12-03, amended 2026-12-22 before any
data run. Lake only. Descriptive work reads to 2025-09-30, the two looks to 2021-12-31. Page:
`2026-12-22_IDEA-072_类别内的动量_数据探索.html`. No screen, no backtest, no spec.*

**In one paragraph.** Inside one asset class, the rank of last year's return has the sign the card says and a size that
cannot be told from zero: rank IC +0.009 (t 0.50), half of what the plan wrote down (0.0185). What the card adds to the
plain rank of all funds in one list is negative: -0.030 (t -2.37). What "winner" means inside a class goes a long way
with how much market a fund carries, and it turns over with the market: after bonds rose, the rates winners are the long
bonds; after they fell, the short ones. Recommendation: close, by the plan's own rule.

Deviations from the plan: none.

## 1. Economic logic

Who pays: investors who move money into the winning fund of a class months after the news (and, for the crash part, a
leveraged holder forced to sell). Pressure: that money keeps arriving. Trace: the rank lasts from month to month and
winners trade more. Return: a class's winners beat its losers over the next month, beyond what one list of all funds
already says. It fails after a bear market, in a funding shock, in high volatility, and once crowded.

## 2. Implications: results

> Which day: `high_vol`, `low_vol`, `vol_spike` by the known day: a session carries the state of the VIX close before it. (Line added 2026-12-24.)

<!-- eda-checks:start -->
> **Chain links refuted:** who_flow_after_rank (who), p7_beyond_one_list (returns).
> **Failure rows refuted by their own line (read each row for which way it was asked):** fail_funding (vol_spike).

| check | link | implication | refuted if | result | key numbers |
|---|---|---|---|---|---|
| `who_flow_after_rank` | who | Investors keep buying a class's past winners after the rank is set: the change in log dollar volume (63 sessions after against 63 before) is higher for the top third than the bottom third of each class | difference <= 0, or t < 1 | **refuted** — top less bottom +0.001 in log dollar volume (t 0.1, 294 month-ends) | diff 0.000986, t 0.0801, month_ends 294, diff_equity_us_sector_theme 0.0349, diff_equity_international -0.0229, diff_equity_us_broad_style 0.0251, diff_commodities 0.000381, diff_rates -0.00449, diff_credit -0.0243 |
| `pressure_rank_persistence` | pressure | The pressure is slow, so the within-class rank at one month-end correlates 0.8 or more with the rank at the next | correlation < 0.6 | holds — month-to-month rank correlation 0.85 | pooled 0.852, month_ends 296, corr_equity_us_sector_theme 0.881, corr_equity_international 0.844, corr_equity_us_broad_style 0.829, corr_commodities 0.85, corr_rates 0.778, corr_credit 0.831 |
| `trace_turnover_skew` | trace | Winners draw more trading than losers inside the class: the share-turnover ratio of the top third over the bottom third is above 1 in most years | ratio <= 1 in more than half the years | holds — above 1 in 72% of 25 years, median year 1.047 | median_year_ratio 1.05, share_of_years_above_1 0.72, years 25, share_years_above_1_equity_us_sector_theme 0.68, share_years_above_1_equity_international 0.52, share_years_above_1_equity_us_broad_style 0.8, share_years_above_1_commodities 0.474, share_years_above_1_rates 0.522, share_years_above_1_credit 0.556 |
| `p7_within_class_rank_ic` (P7) | returns | Within-class 12-1 ranks the next 21 sessions against class-relative returns, mean rank IC positive, near 0.0185 | mean rank IC <= 0 | undecided — rank IC +0.0090 (t 0.50, n 251) | ic_mean 0.00901, t 0.498, n 251, nw_lag 1, p_value 0.309, bh_adjusted_p 0.433, n_family_specs 7, research_clock 2021-12-31, ledger_id 101 |
| `p7_beyond_one_list` (P7) | returns | The within-class rank adds to the one-list rank: rank IC of what is left of it, against raw returns, positive | mean rank IC <= 0 | **refuted** — rank IC -0.0303 (t -2.37, n 251) | ic_mean -0.0303, t -2.37, n 251, nw_lag 1, p_value 0.991, bh_adjusted_p 0.991, n_family_specs 8, research_clock 2021-12-31, ledger_id 102 |
| `fail_bear_rebound_beta` | failure:bear_rebound | After a bear market a class's winners are its low-beta funds: the rank correlation of the within-class rank with beta to SPY is more negative in bear_rebound month-ends | no difference | holds — correlation -0.47 in bear_rebound against -0.02 outside (t -6.2) | inside -0.471, outside -0.0174, diff -0.454, t -6.15, n_inside 16, n_outside 281 |
| `fail_high_vol_dispersion` | failure:high_vol | In a volatility shock the names inside a class move together: the 12-1 scores spread out less and pairwise correlation is higher in high_vol than in low_vol month-ends | no difference | undecided — spread 0.118 against 0.085 (t 3.3), correlation 0.62 against 0.57 (t 1.7) | spread_inside 0.118, spread_outside 0.0848, spread_diff 0.0333, spread_t 3.33, spread_n_inside 57, spread_n_outside 99, corr_inside 0.624, corr_outside 0.575, corr_diff 0.049, corr_t 1.68, corr_n_inside 57, corr_n_outside 99 |
| `fail_post_2021_count` | failure:post_2021 | Crowding after publication: only the count of month-ends and names is read here | not applicable (count only) | undecided — 57 month-ends after 2021, 104 to 104 funds ranked | month_ends 57, all_month_ends 297, names_min 104, names_max 104 |
| `fail_funding` | failure:vol_spike | A funding shock unwinds momentum: the trailing volatility of the within-class winners-less-losers spread (past returns) is higher in vol_spike month-ends | no difference | **refuted** — spread volatility 14.7% in vol_spike against 14.2% (t 0.5); 6% of month-ends | inside 0.147, outside 0.142, diff 0.00482, t 0.493, n_inside 18, n_outside 279, share_in_vol_spike 0.0606 |
<!-- eda-checks:end -->

**Read by the rule fixed in the plan:** P7-1 is above 0, so P7-2 is read; P7-2 is at or below 0, so the EDA recommends
close. Of the four links: **who** is refuted (the winners' dollar volume grows no more than the losers'; fund flows themselves are not in the lake), **pressure** holds
(rank correlation 0.85 from month to month, though two 12-1 windows share 10 of 11 months), **trace** holds weakly (the
winners' share turnover is about 5% higher than the losers' in the median year, in rates and commodities close to a
coin flip), **returns** fail at the second look.

## 3. Standard panels

- **P1 inputs.** 104 funds, 6,475 sessions from 2000-01 to 2025-09, no missing return after a fund's first price.
  42 splits in 35 funds, plus one large distribution (EWC, 2000-08-24, close 21.63 to 16.63, total return +0.3%) that the same rule took for a
  split; it moves only EWC's own share-turnover ratio before 2002, and the trace row is the same without it. Volume is as traded, like the close (USO, 2020-04-29, 1 for 8: close 2.13 to 18.00, volume
  156 million to 23 million), so the share-turnover ratio is put on one share basis and the dollar volume needs no
  change. A class counts from the month its third fund has a 12-1 score: US sectors and international 2001-01, US broad
  and style 2001-05, rates 2003-07, commodities 2007-05, credit 2008-04.
- **P2 linear relation.** Daily equal-weight class returns, slope on SPY and on IEF: US sectors 1.01 and -0.85,
  international 0.97 and -0.89, US broad 1.02 and -0.90, commodities 0.36 and -0.24, rates -0.08 and 0.91, credit 0.27
  and 0.13.
- **P3 tails.** On the worst 5% of days the correlation with SPY is 0.87 to 0.94 in the three equity classes, 0.65 in
  credit, 0.52 in commodities, 0.41 in rates. Worst month: -20% to -24% for equities and commodities (all 2008-10), -13%
  for credit (2008-09), -5% for rates (2003-07). Credit has the fattest tails (excess kurtosis 8.6 on months).
- **P4 change over time.** Funds ranked: 32 in 2001 (all equity), 77 in 2009, 104 from 2021 on. Month-ends in each
  state: recession 28, CPI above 3% 90, ten-year yield up 147, SPY volatility above 20% 73 (of 297).
- **P5 one list against six.** The one list's top third takes 43% of its places from US sectors (37% of funds), 31%
  from international (31%), 12% from US broad (11%), 6% from commodities (7%), 5% from rates (8%), 3% from credit (5%).
  30% of its members are not in the top third of their own class.
- **P8 overlap.** Month-end rank correlation of the within-class rank with the one-list 12-1 rank 0.79, with nearness to
  the 252-day high (equity classes) 0.44, with inverse volatility 0.08 on average.
- **What "winner" means** (the card's own question). Mean size of the month-end rank correlation of the 12-1 rank with
  one trailing 252-day trait, and in brackets what two unrelated ranks of that many funds would show on average: rates
  0.70 with beta to IEF (0.31), credit 0.53 with volatility (0.32), US broad 0.54 with beta to IEF or volatility (0.29),
  commodities 0.44 with beta to IEF (0.29), sectors 0.39 with beta to SPY (0.16), international 0.35 with beta to IEF
  (0.17). The sign turns with the market over the 12-1 window:

| class | yardstick | correlation when it had risen | when it had fallen |
|---|---|--:|--:|
| US sectors and themes | beta to SPY | +0.03 | -0.52 |
| international | beta to SPY | -0.00 | -0.17 |
| US broad and style | beta to SPY | +0.05 | -0.47 |
| commodities | beta to SPY | +0.02 | -0.30 |
| rates | beta to IEF | +0.45 | -0.68 |
| credit | beta to SPY | +0.24 | -0.59 |

- **How long a winner stays one.** Still in the top third after 1 month: 77% to 82%; after 3: 63% to 68%; after 6: 48% to
  55%; after 12: 26% to 38% (a third by chance).
- **How far apart funds are** (median standard deviation of 12-1 returns inside the class): commodities 19%, sectors 17%,
  international 12%, credit 4.9%, US broad 4.8%, rates 3.7%.
- **Recessions.** The winners' beta less the losers' is -0.57 in sectors and in credit (outside them -0.05 and +0.12) and
  +0.70 in rates (+0.10): the winners are then the funds that held up. With CPI above 3% the rates gap is -0.30 (+0.35
  otherwise): the winners are the short bonds.
- **Trading and cost** of a top-third book per class (weights and costs only): 19% to 24% of the book replaced a month,
  24 to 40 basis points a year at the measured costs.

**P7-1 taken apart** (parts of the one recorded number, amendment item 5; each class's own rank IC):

| part | rank IC | t | months |
|---|--:|--:|--:|
| US sectors and themes | +0.029 | 1.1 | 251 |
| international | -0.005 | -0.2 | 251 |
| US broad and style | -0.027 | -0.8 | 247 |
| commodities | +0.017 | 0.5 | 175 |
| rates | -0.051 | -1.2 | 221 |
| credit | +0.018 | 0.4 | 164 |
| 2001–2007, all | +0.016 | 0.6 | 84 |
| 2008–2012, all | -0.001 | -0.0 | 60 |
| 2013–2021, all | +0.009 | 0.3 | 107 |

No class and no period stands out from zero.

## 4. Failure conditions

| condition | reading | what was seen |
|---|---|---|
| `bear_rebound` | holds | rank against beta -0.47 in those months, -0.02 outside (t -6.2), but 16 month-ends only |
| `vol_spike` | refuted | spread volatility 14.7% against 14.2% (t 0.5); 6% of month-ends |
| `high_vol` | undecided | correlation inside a class higher, 0.62 against 0.57 (t 1.7); the scores spread **wider**, 11.8% against 8.5% (t 3.3), the opposite of the card's words |
| `post_2021` | count only | 57 month-ends from 2021-01, 104 funds in each |

The `bear_rebound` row is the one that matters to a user: the rank is then a bet on quiet funds, at the moment a rebound
pays the loud ones. No return was read to say so.

## 5. Spec choices

Had there been a screen, the looks leave nothing to specify: the within-class rank is not taken to a spec. The one choice
the data would have forced is the yardstick (the screen's baseline is the one list), and the second look says the card
does not add to it.

## 6. Economic case

The flow story asks for money arriving in a class's winners after the rank. Dollar volume does not show it: the change is
the same for winners and losers (+0.001 in logs, t 0.1). Winners trade somewhat more at the time of the rank, which is
what attention looks like, not lasting inflow. Trading volume is not money flowing in or out; the lake has no share
counts, so creations and redemptions are not seen. The list is today's funds: funds that closed are missing, which
flatters momentum if anything. 45 of the 297 month-ends are after 2021.

## 7. Predictive looks

Predictive looks: 2

- P7-1: within-class rank-z against class-relative returns, 21 sessions: rank IC +0.0090, t 0.50, 251 month-ends, one-sided
  p 0.31, BH 0.43. Signal ledger row 101.
- P7-2: what is left after the one-list rank, against raw returns: -0.0303, t -2.37, p 0.99. Ledger row 102.

Read as written before it was seen (amendment item 4): inside the classes the sign is right, too small to tell from
zero, and the one list, which also picks the class, does at least as well. The negative value says more. Where the two
ranks disagree, the within-class rank prefers the best fund of a weak class to a middling fund of a strong one, and over
2001–2021 that preference lost. The made-up-price test shows the same sign when only classes carry
momentum (`code_test.py`), and shows that this residual is a demanding test: a strong effect inside the classes leaves
only a small value in it.

## 8. Conclusion

Recommendation: close
Reason: the plan closes the card if the second look is at or below zero, and it is -0.030 (t -2.37) on a first look of only +0.009 (t 0.50): the one list of all funds does at least as well as ranking inside the classes.
Concluded: 2026-12-22

Lead decision: close (lead, 2026-12-22). Recomputed from the raw ETF files with separate code: both looks, the nine rows and the page's
tables agree. The second look decides: where the rank inside a class and the rank in one list disagree, the one list was right on average
(-0.030, t -2.37), so the card's own choice, ranking inside the classes, does worse than the baseline the screen already has. The first look
alone would not decide: with an error of about 0.018 it fits zero and the planned 0.0185. The second look does not show that picking classes
pays; that needs a look of its own. Not tested: money flowing in or out, because the lake has no fund share counts. No screen, and so no
curve: the plan's rule stops here, and a winners-less-losers line would be one more read of later returns.

The case for going on: momentum inside classes is published for single stocks and futures, and these 104 funds are a
short, noisy sample; the first look has the expected sign. Against it: half the written size at t 0.50, no class and no
period that carries it, and no sign of the money flow the card says pays for it.

## 9. Failure review

### Where it failed

The return link, at the second look: -0.030 against a line of 0 (t -2.37). The first link fails too: the change in dollar
volume after the rank is +0.001 in logs for winners less losers (t 0.1), where new money should show.

### Why, in the data

- **Inside a class the rank leans heavily on market exposure.** After a fall the winners are the low-beta funds (sectors -0.52,
  credit -0.59, rates -0.68 against IEF), after a rise in rates and credit the high-beta ones (+0.45, +0.24). So to a
  large degree the within-class rank is "did the class's market go up", applied fund by fund, and it flips when the
  market does.
- **The spread to sort is small where the classes are tight:** the 12-1 returns differ by 3.7% to 4.9% between funds in
  rates, US broad and credit, against 17% to 19% in sectors and commodities. A top third in rates holds two or three funds.
- **No class and no period carries the first look** (table in section 3): the largest own IC is +0.029 (t 1.1) in US
  sectors, the smallest -0.051 (t -1.2) in rates. The failure is not one bad episode.
- **The money does not follow.** Winners' dollar volume does not rise against losers' after the rank, in any class by
  more than 3.5%.

Cases: six classes and three periods, none with a clear positive value of its own.

### Scope comparison

The choice the card fixed by assumption is to rank inside each class. The same funds and months under the other choice,
one list, with the yardsticks that need no new look:

| scope | rank IC of the looks | top third's members | what it bets on |
|---|---|---|---|
| inside each class (the card) | +0.009 own; -0.030 beyond the one list | 6 lists, every class always held | a fund against its class, mostly its beta to the class's market |
| one list of all 104 funds (the screen's baseline) | not read on its own: that would be a new look | 30% differ from the card's; about three quarters from US sectors and international | also which class, so shares against bonds |

The second look is the comparison of the two: what the card's scope holds that the one list does not is worth less than
nothing over 2001–2021.

### What to add

One hypothesis, derived after results and not to be run as part of this card: **rank inside a class on what is left of
the 12-1 return after taking out the fund's beta to the class's market** (residual momentum, Blitz, Huij and Martens
2011, on single stocks). Mechanism: the slow-money story is about news on the fund, not about the market's direction; the
data above show the plain rank is to a large degree the latter. It needs only the lake. Who pays: the same slow allocator. I would
rank it low: the who link failed here, and nothing above says a cleaner rank would draw the money that did not come. It
would be a new card in the same family, with its own look.
