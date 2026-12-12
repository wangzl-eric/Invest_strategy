# EDA — IDEA-084 insiders buying across an industry flag it cheap

*2026-12-12 · researcher event-flows, goal G90, theme alt-data · descriptive data to 2025-09-30, P7 looks to
2021-12-31 (none run) · plan: [eda_plan.md](eda_plan.md), committed before any data (953597f) · notebook:
[eda.ipynb](eda.ipynb) · code: [checks.py](checks.py) · saved numbers: [eda_results.json](eda_results.json),
[panels.json](panels.json)*

## Summary

### Conclusion

**Recommend closing the card.** Insiders behave as the idea says: officers and directors file 80% of the open-market
purchases, and they buy more broadly after their industry's fund has fallen. But two problems stop it.

- **The score is mostly a standing habit, not a change of view.** It ranks industries by how broadly their insiders
  buy, and that ranking changes slowly: it correlates 0.61 with itself a year later. Banks and the financial sector
  are in the top third in every month; chip makers are in the bottom third in 86% of months. In most months a book on
  this score would hold banks, insurers and real estate against tech.
- **The test would usually miss a real effect.** If the idea were true at the size the card assumed, our screen would
  pass it only 17.5% of the time, under the 20% we require, so a fail would say little. As the plan says, no
  predictive look was run and no return was compared with the score.

### When each number was made

| what | kind | made on | data to |
|---|---|---|---|
| EDA checks, [eda_results.json](eda_results.json): 15 planned, 2 post hoc | new run tonight | 2026-12-12: planned checks first run at 01:07 SGT (f23649e); the rerun with the two post-hoc checks gave the same 15 numbers | 2025-09-30 |
| Panels, figures and baseline books, [panels.json](panels.json) | new run tonight | 2026-12-12 | 2025-09-30 |
| Verification of the SEC insider data (G89) | recorded run | 2026-12-12 | filings to 2026 Q3 |
| Pass-probability table of gate rule set 3 (UP-29) | recorded run, on simulated signals | 2026-12-07 | simulated |

The pass probabilities rest on the last row. Every other number in this report rests on the first two.

### Key evidence

| number | compare with | what it means |
|---|---|---|
| Pass probability **17.5%** at the card's expected effect | the 20% line | A true effect of this size would pass our screen about one time in six. The expected effect is an IC of 0.03 a month: across the funds, the score's ranking would line up with next month's returns with a correlation of 0.03. |
| The 23 funds act like **2.4** separate bets | 18 needed for the wider power table | US industry funds move together, so 23 of them give little independent evidence. Taking out the common market move still leaves only 9.1. |
| **56%** of the score is each fund's own average rank | 0% if every fund averaged the same rank, 100% if no fund ever changed rank | More than half of the ranking is fixed: banks always near the top, tech mostly near the bottom. |
| Buying against the past three months' return: **−0.32** | 0 if unrelated; the plan expected −0.10 or lower | Within each industry, insiders buy more broadly than usual after their fund falls. This is a clear link, not a tight one (−1 would be perfect). |
| Officers or directors file **80%** of purchases | at least 60% expected, under 40% would refute | The buyers are the informed insiders the idea names, not outside holders. |

![Share of months each fund ranks in the top and bottom third](figures/industry_tilt.png)

*How to read it: a bar reaching 100% means the fund sat in that third in every month. KBE and XLF never left the top
third; SMH, XLK and IGV are in the bottom third about 80% of the time. A score that moved with insiders' views would
show shorter bars on both sides of every fund.*

### What we learned

1. **Ruled out:** ranking industries on raw insider-buying breadth. Do not use this score again: it mostly measures
   which industries' insiders buy habitually.
2. **Narrowed:** the information is in the change. Insiders buy more broadly than usual after their industry falls,
   so a fair test of the idea would score each industry's buying against its own usual level.
3. **On power:** insider filings exist only for US-listed firms, so the idea can only rank US equity funds, and every
   realistic set of those reads on the same power table. A larger universe cannot help; only evidence for a bigger effect can.
   The miss is thin: an expected IC of 0.031 instead of 0.030 would clear the line. But raising the assumption after
   seeing the answer would be fitting the gate.
4. **For the next plan:** our clustering check passed, because industries differ 2.6 times as much as chance would give.
   Most of that spread is permanent, though. Future breadth checks should take out each industry's own average first.

### Other patterns seen (observed, not tested)

- **Insiders buy into crises, sometimes early.** Average buying breadth rose from 0.25 in September 2008 to 0.34 in
  December 2008, three months before the March 2009 low. In 2020 it jumped from 0.17 in February to 0.30 in March, the
  month of the low. Breadth is also higher in bear markets: 0.26 against 0.19, over 14 months.
- **Most sales are set in advance.** Since 2023, 45% of insider sale events were filed under a 10b5-1 plan, a trading
  schedule fixed ahead of time, against 4% of purchase events.
- **Insider buying has thinned.** There were 952 purchase filings a month since 2022, against 1,354 before. The cause
  is not known.
- **Dollars sit in a few firms.** In a typical industry-month, the top tenth of buying firms make 84% of the purchase
  dollars, while the middle buying firm's insiders bought about $99,000 over the three months the score counts. The score
  counts every firm the same.

### What I would do next

1. **Close IDEA-084 as carded.** This is the lead's decision. It needs no data or trial slot.
2. **If the lead prefers a second attempt** (the theme's stop rule allows one): write a new EDA plan that scores each
   industry's buying against its own usual level. Take the expected effect from published evidence before reading any
   data. Without evidence for an IC of at least 0.031, the power read will miss the line again.
3. **A separate card, if wanted:** total insider buying across the market as a conditioner of the base book's equity
   weight. The crisis pattern above is the reason, and it is not evidence yet.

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
in the month of the low.*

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

Display only. These are the three baselines our screen requires, plus SPY, bought at each month-end close and held to
the next, before costs. Sharpe here is not adjusted for cash. The idea's own curve comes with its recorded test; none
was run.

![Baseline books: value and drawdown, training years and later years](figures/baseline_books.png)

| book | CAGR (2007–2021) | Sharpe | max drawdown | Calmar | worst month | CAGR (2022–2025-09) | Sharpe | max drawdown |
|---|---|---|---|---|---|---|---|---|
| equal weight | 9.6% | 0.53 | −56.1% | 0.17 | −19.9% (2020-03) | 9.3% | 0.57 | −20.4% |
| inverse volatility | 10.3% | 0.58 | −53.3% | 0.19 | −18.4% (2008-10) | 8.0% | 0.54 | −19.9% |
| 12-1 momentum, top 7 | 9.9% | 0.54 | −51.8% | 0.19 | −19.5% (2008-10) | 14.0% | 0.76 | −19.7% |
| SPY | 10.5% | 0.60 | −55.2% | 0.19 | −16.5% (2008-10) | 11.1% | 0.66 | −24.5% |

No baseline beat SPY's Sharpe over the training years. All of them fell more than half in 2007–2009.

## 4. Failure conditions

| condition (thesis) | proxy | what the data shows |
|---|---|---|
| Insiders buy into a falling market too early | `equity_bear` | Buying rises in bears (0.262 against 0.195) and the spread across industries does not shrink. After Lehman, buying peaked three months before the low. The condition is real. Whether it cost returns is not read, because the return side stays inside P7. |
| A crash makes every industry buy at once, so the rank loses its spread | `vol_spike` | Barely. The spread relative to its average is 0.395 in spike months against 0.407 in the rest, so the ranking keeps almost all of it. Only 16 months. |
| Trades scheduled in advance carry no view (10b5-1) | not measurable in training: the flag starts in 2023 | Small for purchases: 4.1% of the purchase events that report the flag (2023 to 2025-09). It is 45% for sales, one more reason to keep sales out. |
| Buying sits in small firms while the fund is weighted by size | not measurable: the lake has no fund holdings | Open. The top tenth of buying firms hold 84% of purchase dollars in a typical industry-month, but the score counts firms equally. |
| The effect is published and crowded, so it fades | `post_2021` | Purchase filings fell from 1,354 to 952 a month, and average breadth from 0.204 to 0.178. Returns after 2021 are not read (DX52). |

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
Reason: The who and trace links hold (officers and directors file 80% of purchases and buy after falls, rank correlation −0.32 within each industry), but 56% of the score is each industry's fixed buying level, and a true effect at the card's prior would pass the screen only 17.5% of the time, under the 20% line, with no wider universe available because insider filings exist only for US-listed firms.
Concluded: 2026-12-12
Lead decision: pending
