# EDA — IDEA-084 insiders buying across an industry flag it cheap

*2026-12-12 · researcher event-flows, goal G90, theme alt-data · descriptive data to 2025-09-30, P7 looks to
2021-12-31 (none run) · plan: [eda_plan.md](eda_plan.md), committed before any data (953597f) · notebook:
[eda.ipynb](eda.ipynb), which rebuilds the saved numbers from the lake and checks them against the files · code:
[checks.py](checks.py) · saved numbers: [eda_results.json](eda_results.json), [panels.json](panels.json)*

> **Note 2026-12-24:** the pass chance and power numbers here were abolished on 2026-12-21 (DX165) and are history, not a reason. IDEA-084, reason in force: 56% of the ranking is each industry's fixed buying habit (lead, 2026-12-23).

## Summary

### Conclusion

**The card is closed.** I recommended it, and the lead decided it on 2026-12-12 ([close
memo](../../../alpha_research/research/themes/alt-data/close_memo_IDEA-084.md)). Insiders behave as the idea says:
officers and directors are on 80% of the open-market purchase filings, and they buy more broadly after their industry's
fund has fallen. But two problems stop it.

- **The score is mostly a standing habit, not a change of view.** It ranks industries by how broadly their insiders
  buy, and that ranking changes slowly: it correlates 0.61 with itself a year later. Banks and the financial sector
  are in the top third in every month; chip makers are in the bottom third in 86% of months. In most months a book on
  this score would hold banks, insurers and real estate rather than chip makers and tech.
- **The test would usually miss a real effect.** If the idea were true at the size the card assumed, our screen would
  pass it only 17.5% of the time, under the 20% we require, so a fail would say little (history since 2026-12-21, DX165: no such line decides a test now;
  the return link was never measured). As the plan says, no
  predictive look was run and no return was compared with the score.

### When each number was made

| what | kind | made on | data to |
|---|---|---|---|
| EDA checks, 15 planned and 3 post hoc: [eda_results.json](eda_results.json), plan 953597f | new run tonight | 2026-12-12; the planned checks first ran at 01:07 SGT (f23649e), and every rerun since gave the same 15 numbers | 2025-09-30 |
| Panels, figures and baseline books: [panels.json](panels.json) | new run tonight | 2026-12-12 | 2025-09-30 |
| Verification of the SEC insider data (G89) | recorded run | 2026-12-12 | filings to 2026 Q3 |
| Pass-probability table of gate rule set 3 (UP-29, simulated signals) | recorded run | 2026-12-07 | none, simulated |

The pass probabilities read the last row's table at the breadth measured in the first row. Every other number here
rests on the first two rows.

**Assumptions.** The idea has no return curve: none was run, and its own curve comes with its recorded test. The only
return curves are the three baselines it would be judged against, beside SPY and the 60/40. All five are gross of
costs (no commission, no slippage), with dividends reinvested. They are bought at the month-end close, on weights that
use prices up to that close, and reset monthly (SPY is bought once). Cash earns the 3-month T-bill yield.

### What the score is

For industry fund $g$ at month-end $t$, with $L$ the session before $t$:

$$b_{g,t} = \frac{\text{firms in } g \text{ with an officer or director purchase filed in the 3 months to } L}{\text{firms in } g \text{ with any officer or director Form 4 filed in the 12 months to } L}$$

- **Score:** the rank of $b_{g,t}$ among the 23 funds, scaled from −0.5 (narrowest buying) to +0.5 (broadest).
- **What it would hold:** our screen's book owns the top third, 7 funds at $w_g = 1/7$ each, and ranks again after a
  month.
- **In numbers:** in December 2008 $b$ averaged 0.34 across the 23 industries. In the average industry, one active
  firm in three had an insider purchase filed in the past three months.
- **Intuition:** an officer who buys with their own money casts a costly vote that their stock is too cheap. One vote
  speaks for one firm. Many votes in one industry say the market sold the whole industry too far.
- **In a crash:** insiders buy almost everywhere at once. Breadth rose in 22 of 23 industries from September to
  December 2008 and in all 23 in March 2020. The book stays fully invested, so it would fall with the market: it
  picks industries, it does not time.

### Key evidence

| number | compare with | what it means |
|---|---|---|
| Pass probability **17.5%** at the card's expected effect | the 20% line | A true effect of this size would pass our screen about one time in six. The expected effect is an IC of 0.03 a month: across the funds, the score's ranking would line up with next month's returns with a correlation of 0.03. |
| The 23 funds act like **2.4** separate bets | 18 needed for the wider power table | US industry funds move together, so 23 of them give little independent evidence. Taking out the common market move still leaves only 9.1. |
| **56%** of the score is each fund's own average rank | 0% if every fund averaged the same rank, 100% if no fund ever changed rank | More than half of the ranking is fixed: banks always near the top, tech mostly near the bottom. |
| Buying against the past three months' return: **−0.32** | 0 if unrelated; the plan expected −0.10 or lower | Within each industry, insiders buy more broadly than usual after their fund falls. This is a clear link, not a tight one (−1 would be perfect). |
| Officers or directors are on **80%** of purchase filings | at least 60% expected, under 40% would refute | The buyers are the informed insiders the idea names, not outside holders. |

![Share of months each fund ranks in the top and bottom third](figures/industry_tilt.png)

*How to read it: a bar reaching 100% means the fund sat in that third in every month. KBE and XLF never left the top
third; SMH, XLK and IGV are in the bottom third in 79% to 86% of months. A score that moved with insiders' views would
show shorter bars on both sides of every fund.*

### What we learned

1. **Ruled out as a test of this idea:** ranking industries on the raw breadth of insider buying. Do not reuse this
   score: it mostly measures which industries' insiders buy habitually.
2. **Narrowed:** the part that responds to prices is the change. Insiders buy more broadly than usual after their
   industry falls, so a fair test would score each industry's buying against its own usual level.
3. **On power:** insider filings exist only for US-listed firms, so the idea can only rank US equity funds. A larger
   set of those would very likely read on the same power table, because they share the market's move (only these 23
   were measured). What could change the read is evidence for a bigger effect. The miss is thin: an expected IC just
   over 0.031, instead of 0.030, would clear the line. The table is also coarse, since 17.5% is 7 passes in 40
   simulated histories. But the line and the expected effect were both fixed before the data, and raising the
   assumption after seeing the answer would be fitting the gate.
4. **For the next plan:** our clustering check passed, because industries differ 2.6 times as much as chance would give.
   But 73% of that spread is each sector's permanent level. Without it the ratio is 1.27, which the plan's own lines call
   undecided. Future breadth checks should take out each industry's own average first.

### Other patterns seen (observed, not tested)

- **Insiders buy into crises, sometimes early.** Average buying breadth rose from 0.25 in September 2008 to 0.34 in
  December 2008, three months before the March 2009 low. In 2020 it jumped from 0.16 in February to 0.30 in March, the
  month of the low, and peaked at 0.34 in May. The score counts three months of filings, so its peaks come late by
  construction. Breadth is also higher in bear markets: 0.26 against 0.19, over 14 months.
- **Nearly half of the sales are scheduled in advance.** Since the form gained the question in 2023, 45% of the officer
  and director sale filings that answer it name a 10b5-1 plan, a trading schedule fixed ahead of time, against 4% of
  purchase filings.
- **Insider buying has thinned.** Officers and directors made 952 purchase filings a month from 2022 to 2025-09,
  against 1,354 from 2006 to 2021. The cause is not known.
- **Dollars sit in a few firms.** In a typical industry-month, the top tenth of buying firms make 84% of the purchase
  dollars, while the middle buying firm's insiders bought about $99,000 over the three months the score counts. The
  score counts every firm the same.
- **At a 10% drawdown limit, the baselines earn little.** Scaled so that their worst fall is 10%, all five books earn
  only 1.6% to 2.1% a year more than T-bills (table in section 3). An industry score would have to improve on that to
  matter.

### What happens next

1. **Nothing more on this card.** The theme's stop rule allowed a second attempt, and the lead decided against it.
2. **What would reopen the idea,** as a new card: published evidence, read before any data, for an IC of at least 0.032,
   which reads 22%; and a score that compares each industry's buying with its own usual level.
3. **A separate card, if the lead wants it:** total insider buying across the market as a conditioner of the base book's
   equity weight. The crisis pattern above is the reason, and it is not evidence yet.

The SEC insider data stays in the lake for either path.

## 1. Economic logic

Officers and directors know their firms best. They buy with their own money under disclosure rules, so an open-market
purchase is a costly vote that the price is too low. The card's claim was that when many firms in one industry see
such votes at once, the market has priced the whole industry too low, and the fund should beat the others over the
next month. The payer would be the investor who sold the industry down.

The data supports the behaviour but not the score:

- **Who buys:** 80% of purchase filings name an officer or director; the lowest year is 71% (2018).
- **When they buy:** after falls. Within each fund, breadth and the past three months' return have a rank correlation
  of −0.32. Insiders are contrarian, as the thesis says.
- **What the score ranks:** mostly habit. Bank and real-estate insiders buy more broadly than others in almost every
  month, and tech insiders rarely do. The thesis needs *unusual* buying, and a ranking of raw levels does not show it.
- **What it is not:** momentum or short-term reversal under another name. Its rank correlation is −0.22 with 12-1
  momentum and +0.08 with one-month reversal, and 80% of it is explained by neither.

## 2. Implications: results

> Which day: `high_vol`, `vol_spike` by the known day: a session carries the state of the VIX close before it. (Line added 2026-12-24.)

<!-- eda-checks:start -->
> **Chain links refuted:** effective_breadth_and_power (returns).

| check | link | implication | refuted if | result | key numbers |
|---|---|---|---|---|---|
| `buyers_are_officers_directors` | who | If the buying is insiders' informed bet, officers and directors file most open-market purchases | under 40% of purchase accessions (code P, Form 4) have an officer or director among the owners | holds — 80.1% of purchase filings name an officer or director | share 0.801, min_year_share 0.711, min_year 2018, purchase_accessions 377777 |
| `purchases_are_deliberate` | who | Open-market purchases are rare next to grants, exercises and sales | P over 25% of Form 4 non-derivative rows | undecided — P 11.8% of rows; purchases 302,736 vs sales 749,338 | p_share_of_rows 0.118, purchase_events 302736, sale_events 749338, purchase_to_sale 0.404, years_purchases_outnumber_sales 0 |
| `breadth_beyond_chance` | pressure | Insider buying clusters by industry rather than falling on firms at random | median ratio of the sectors' sd of b to the binomial sd under 1.1 | holds — sector breadth is 2.60x as dispersed as independent firms give | median_ratio 2.6, share_months_over_1_5 0.982, months 225 |
| `buying_follows_falls` | trace | Insiders buy after the industry falls (contrarian) | pooled within-ETF Spearman of b with the trailing 63-session return at or above 0 | holds — rho -0.325: more buying after falls | rho -0.325, n 5175, median_per_etf -0.335, etfs 23 |
| `selling_is_routine` | trace | Sales are frequent and less tied to prices | — (description) | holds — q vs past return +0.255; month-to-month rank correlation q 0.94 vs b 0.87 | rho_q_trailing_63 0.255, rank_autocorr_b 0.869, rank_autocorr_q 0.936 |
| `not_reversal_not_momentum` | returns | The score is not one-month reversal or 12-1 momentum renamed (redundancy) | either correlation over 0.7 in size (then the card is the baseline renamed: recommend close or narrow) | holds — both correlations within 0.5 in size (largest 0.22) | rho_reversal_1m 0.08, rho_momentum_12_1 -0.22 |
| `effective_breadth_and_power` | returns | The test can tell the prior from noise (power at the effective breadth) | power under 0.20 at IC 0.03, n_trials 6, rule set 3 (no look is run; second attempt or close) | **refuted** — N_eff 2.36 -> equity12 table, power 0.175 | n_eff 2.36, months 186, first_month 2006-07, last_month 2021-12, table equity12, pass_probability 0.175 |
| `p7_1_buying_ranks_returns` (P7) | returns | Broad insider buying ranks next-month ETF returns (P7-1) | mean rank IC <= 0 | undecided — not run: power 0.175 under 0.2 (plan §4); no look spent | run False, pass_probability 0.175, table equity12 |
| `p7_2_selling_carries_little` (P7) | returns | Selling breadth carries little (P7-2): IC about 0, smaller than P7-1's | — (description) | undecided — not run: power 0.175 under 0.2 (plan §4); no look spent | run False, pass_probability 0.175, table equity12 |
| `p7_3_aggregate_buying_market` (P7) | returns | Aggregate insider buying predicts the broad market (P7-3, secondary, market level) | slope of SPY's next 63-session return on aggregate breadth <= 0 | undecided — not run: power 0.175 under 0.2 (plan §4); no look spent | run False, pass_probability 0.175, table equity12 |
| `bear_buying` | failure:equity_bear | In bear markets insiders buy everywhere, early | — (description; the return side is not read outside P7) | undecided — breadth 0.262 in bears vs 0.195; spread across industries 0.091 vs 0.079 | mean_b_bear 0.262, mean_b_rest 0.195, sd_b_bear 0.0906, sd_b_rest 0.0793, bear_months 14 |
| `spike_collapses_spread` | failure:vol_spike | A crash makes every industry buy, so the rank loses its spread | — (description) | holds — spread relative to its mean 0.395 in spikes vs 0.407 | cv_spike 0.395, cv_rest 0.407, spike_months 16 |
| `planned_trades_share` | failure:10b5-1 | Scheduled trades are not views (10b5-1, not measurable in training) | — (description; no flag before 2023) | holds — 4.1% of purchase events flagged 10b5-1 | purchase_share_flagged 0.0414, purchase_share_of_all_events 0.038, purchase_events_reported 26514, sale_share_flagged 0.452 |
| `small_firm_concentration` | failure:small_firms | Industry buying sits in small firms (small firms vs cap-weighted ETF, not measurable as a regime) | — (description) | undecided — described (the plan sets no expected value) | median_top10_share 0.842, median_top10_share_ex_absurd 0.831, median_issuer_purchase_value 9.92e+04, group_months 4586 |
| `published_fade` | failure:post_2021 | The effect fades once crowded (P1 counts only) | — (return side outside training is not read) | undecided — described (P1 counts; no return read) | events_per_month_to_2021 1.35e+03, events_per_month_2022_on 952, mean_b_to_2021 0.204, mean_b_2022_on 0.178 |

*Post hoc (added after the plan; not primary evidence):*

| check | link | implication | refuted if | result | key numbers |
|---|---|---|---|---|---|
| `score_is_not_a_fixed_tilt` | pressure | The score ranks industries by their changing insider buying, not by a fixed level per industry | over half of the score's variation is each ETF's own average rank | **refuted** — 56% of the score's variation is each ETF's own average rank | fixed_share 0.555, etfs_top_third_90pct 2, etfs_bottom_third_75pct 3 |
| `clustering_beyond_usual_level` | pressure | Insider buying still clusters by industry once each sector's usual level is taken out | median ratio under 1.1 after taking out each sector's own average (breadth_beyond_chance's line) | undecided — 1.27x chance without each sector's usual level; that level is 73% of the spread | median_ratio_less_own_level 1.27, median_ratio_raw 2.6, permanent_share_of_spread 0.735, months 225 |
| `power_table_holds_market_relative` | returns | Removing the common market move leaves under 18 independent bets, so the power table is the same | N_eff of returns less the 23-ETF mean at or above 18 (the plan's table would change) | holds — N_eff 9.1 after removing the market move: the same table | n_eff_market_relative 9.09, n_eff_raw 2.36, months 186 |
<!-- eda-checks:end -->

## 3. Standard panels

**P1 signal and input audit.**

- *Filings read:* 3,794,915 original Forms 4 to 2025-09-30. Amendments (4/A, 97,385) and Forms 3 and 5 are counted and
  left out of the score.
- *Speed:* the median filing arrives one or two business days after the trade, and 6% to 12% of rows a year arrive later
  than the two-day deadline. The score uses only filings dated on or before the session before the
  ranking day, so late filings cost freshness, not look-ahead.
- *Mapping:* 16,753 issuers map to a group. 2,068 have no SIC code, 1,727 are excluded by rule (SPACs, asset-backed
  issuers) and 351 have a code the map does not cover. The mapped issuers carry 277,416 of 302,736 purchase events
  (92%).
- *Coverage:* all 23 funds have a score in all 225 months from 2007-01 to 2025-09. The smallest group, XHB, never has
  fewer than 21 active firms, against the plan's minimum of 10.
- *Speed of the score:* its ranking correlates 0.87 with the ranking one month earlier and 0.61 with the one a year
  earlier. That persistence is the fixed tilt seen from another side.

**P4 events, regimes and change over time.** Event anchors were checked first against the same-day moves of SPY, TLT
and USO: 19 of 20 verified. The one that did not (2015-08-11, the yuan devaluation, whose large US move came later in
August) is not used.

![Average buying and selling breadth per year](figures/breadth_by_year.png)

*Insiders sell more often than they buy in every year. Buying peaked in 2008 and has been lower since 2021 than in most earlier years.*

![Average buying breadth around Lehman and the 2020 low](figures/breadth_around_crises.png)

*Month 0 is the event's month-end. After Lehman, buying peaked three months later, before the low. In 2020 it jumped
in the month of the low and stayed high to May, because the score counts three months of filings.*

| regime | average breadth in / out | spread across funds in / out | months in |
|---|---|---|---|
| bear market (`equity_bear`) | 0.262 / 0.195 | 0.091 / 0.079 | 14 |
| volatility spike (`vol_spike`) | 0.207 / 0.198 | 0.081 / 0.080 | 16 |
| high volatility (`high_vol`) | 0.236 / 0.191 | 0.089 / 0.078 | 41 |
| from January 2021 (`post_2021`) | 0.176 / 0.206 | 0.073 / 0.082 | 57 |

*Effective breadth:* the 23 funds' monthly returns over 2006-07 to 2021-12 behave like 2.4 independent bets. One common
move, the market, explains 64% of their variance. With it removed, 9.1 remain (post hoc), still under the 18 the plan
asks for, so the power read would not change.

**P5 multi-asset rotation.** The chart in the summary shows how often each fund sits in each third. Top third: XLF and
KBE 100% of months, KIE 82%, IYR 80%. Bottom third: SMH 86%, XLK 83%, IGV 79%, XHB 71%. A spell in the top third lasts
5.2 months on average (median 2).

**P8 redundancy.** Average monthly rank correlation of the score: 12-1 momentum −0.22, one-month reversal +0.08.
IDEA-072's within-class momentum gives the same order as 12-1 momentum here, because all 23 funds fall in one of its
classes. Selling breadth tends to rank industries the other way round (−0.36).

### Baseline books: what a screen would judge the idea against

Display only. These are the three baselines our screen requires, beside SPY and the 60/40. The idea's own curve comes
with its recorded test; none was run, so there is no episode review of its losses either.

**How each book is built.** Weights are set at month-end $t$. $P$ is the price with dividends reinvested.

| book | weights | why it might earn, and what it does in a crash |
|---|---|---|
| equal weight | $1/23$ in each fund | No view. It earns the average industry's return and falls with the market. |
| inverse volatility | $w_i \propto 1/\sigma_i$, with $\sigma_i$ the volatility of the past 63 sessions | It owns more of the calm industries (7.0% in staples against 2.6% in oil producers on average), so no wild one dominates. It stays fully invested, so it still falls. |
| 12-1 momentum, top 7 | $1/7$ in each of the 7 funds with the highest $P_{t-21}/P_{t-252} - 1$ | Past winners tend to keep winning for some months, because news is absorbed slowly. In 2022 it held oil and energy funds and lost 2%. In 2008 and 2020 it fell with the rest. |
| SPY buy and hold | all in SPY | The market itself. |
| 60/40 | 0.6 in SPY, 0.4 in IEF (7-10 year Treasuries) | Treasuries often rise when stocks crash. In 2022 both fell. |

![Baseline books beside SPY and the 60/40: growth of 1 and fall from the peak](figures/baseline_books.png)

*Growth of 1 on a log scale above, the fall from the last peak on a linear scale below. The dashed line marks the end
of the training years.*

**As held.** Sharpe is against T-bills. The three crash legs run from 2007-10-09 to 2009-03-09, from 2020-02-19 to
2020-03-23, and from 2022-01-03 to 2022-10-12.

| book | Sharpe 2007–2021 | max drawdown 2007–2021 | Calmar 2007–2021 | 2008 leg | 2020 leg | 2022 leg | Sharpe 2022–2025-09 | max drawdown 2022–2025-09 |
|---|---|---|---|---|---|---|---|---|
| equal weight | 0.49 | −56.1% | 0.17 | −56.1% | −40.3% | −18.6% | 0.35 | −20.4% |
| inverse volatility | 0.54 | −53.3% | 0.19 | −53.3% | −38.6% | −18.8% | 0.30 | −19.9% |
| 12-1 momentum, top 7 | 0.51 | −51.8% | 0.19 | −48.6% | −33.3% | −2.4% | 0.56 | −19.7% |
| SPY buy and hold | 0.56 | −55.2% | 0.19 | −55.2% | −33.7% | −24.5% | 0.44 | −24.5% |
| 60/40 | 0.74 | −32.6% | 0.26 | −32.6% | −18.9% | −20.8% | 0.21 | −21.0% |

**On two common scales, 2007 to 2025-09.** Each row holds $k$ times the book and the rest in T-bills. Every $k$ is
under 1, so none needs borrowing. The multiples are set after the fact to compare the books, not to size one.

| book | $k$ for 10% volatility | excess return a year | max drawdown | Calmar | $k$ for a 10% max drawdown | excess return a year |
|---|---|---|---|---|---|---|
| equal weight | 0.47 | 4.7% | −29.1% | 0.20 | 0.16 | 1.6% |
| inverse volatility | 0.50 | 5.0% | −29.5% | 0.21 | 0.17 | 1.7% |
| 12-1 momentum, top 7 | 0.47 | 5.2% | −27.2% | 0.23 | 0.17 | 1.8% |
| SPY buy and hold | 0.50 | 5.4% | −30.8% | 0.21 | 0.17 | 1.8% |
| 60/40 | 0.90 | 6.3% | −29.6% | 0.25 | 0.30 | 2.1% |

- **No baseline beat SPY over the training years** (Sharpe 0.49 to 0.54 against 0.56), and the 60/40 beat them all
  (0.74). All three baselines fell more than half in 2007–2009.
- **At the same 10% volatility the five books fall about the same,** 27% to 31%. The 60/40's smaller losses come from
  holding less risk, not from a different shape of loss.

## 4. Failure conditions

| condition (thesis) | proxy | what the data shows |
|---|---|---|
| Insiders buy into a falling market too early | `equity_bear` | Buying rises in bears (0.262 against 0.195) and the spread across industries does not shrink. After Lehman, buying peaked three months before the low. The condition is real. Whether it cost returns is not read, because the return side stays inside P7. |
| A crash makes every industry buy at once, so the rank loses its spread | `vol_spike` | Not seen. The spread relative to its average is 0.412 in spike months against 0.406 in the rest (20 months, a spike dated on its own day; corrected 2026-12-24). The table in section 2 keeps the first run, which dated each spike one session late: 0.395 against 0.407 on 16 months. |
| Trades scheduled in advance carry no view (10b5-1) | not measurable in training: the flag starts in 2023 | Small for purchases: 4.1% of the purchase events that report the flag (2023 to 2025-09). It is 45% for sales, one more reason to keep sales out. |
| Buying sits in small firms while the fund is weighted by size | not measurable: the lake has no fund holdings | Open. The top tenth of buying firms hold 84% of purchase dollars in a typical industry-month, but the score counts firms equally. |
| The effect is published and crowded, so it fades | `post_2021` | Officer and director purchase filings fell from 1,354 to 952 a month, and average breadth from 0.204 to 0.178. Returns after 2021 are not read (DX52). |

## 5. Spec choices

None proposed, because the recommendation is to close. Had the power passed, the plan fixed a cross-sectional rank of
the 23 funds at month-ends with a 21-session horizon. The fixed tilt means that rank should not be used as it stands.

## 6. Prior and power

- **Prior:** a cross-sectional rank IC of 0.03 a month, written on the card on 2026-12-09 before any data was read.
- **Power:** 0.175 at that prior, read on the 12-fund (`equity12`) table of gate rule set 3 with 6 trials, because the
  23 funds give 2.4 independent bets, under the 18 needed for the wider table. The line is 0.20. An IC of 0.031 would
  read 0.199, and 0.032 would read 0.223.
- **Sign:** the thesis expects a positive IC (broad buying, higher next-month return). It was not measured.

## 7. Predictive looks

Predictive looks: 0

P7-1 (buying breadth against next-month returns), P7-2 (selling breadth) and P7-3 (total buying against SPY over 63
sessions) were not run. The plan runs them only at a pass probability of at least 0.20, and the read was 0.175. The
signal ledger has no row for this card.

## 8. Conclusion

Recommendation: close
Reason: The who and trace links hold (officers and directors are on 80% of purchase filings and buy after falls, rank correlation −0.32 within each industry), but 56% of the score is each industry's fixed buying level, and a true effect at the card's prior would pass the screen only 17.5% of the time, under the 20% line, with no wider set of asset classes to rank, because insider filings exist only for US-listed firms.
Concluded: 2026-12-12
Lead decision: close (lead, 2026-12-23). Stays closed. 56% of the ranking is each industry's fixed buying habit, so the book would hold banks and insurers, not changed views. The market-wide version of the same filings (IDEA-112) earned only in early 2020. Whether unusual buying in an industry precedes its returns was never measured; that needs a new score and a new card.

Earlier decision: close (lead, 2026-12-12). No second attempt. 56% of the score is each industry's fixed buying level, and the pass probability, 17.5%, is under the 20% line.

*Note, 2026-12-23: the link from insider buying to later returns was never measured; the three planned looks were skipped
because of the 17.5%, a rule abolished on 2026-12-21 (DX165), so that ground is history. The 56% fixed level is a flaw of
this score, not evidence that insider buying fails. A score of each industry against its own usual level has not been
built or tested; whether it deserves the planned look is the lead's decision.*
