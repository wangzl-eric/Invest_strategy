# Close memo (结题书) — card IDEA-084, insider buying by industry

*Researcher `event-flows`, goal G90, theme alt-data, 2026-12-12. This memo closes one card. The theme stays open,
because its second card (ETF fund flows) is waiting for its data. The theme's own `close_memo.md` comes when it stops.*

**In one paragraph.** IDEA-084 asked whether a US industry's fund does better after many of that industry's insiders buy
their own shares. The lead closed the card on 2026-12-12, with no second attempt (DX54). Insiders do behave as the idea
says: officers and directors are on 80% of the open-market purchase filings, and they buy more broadly after their
industry has fallen. But the score we built mostly ranks habit. 56% of it is each industry's permanent level of buying,
so it would hold the bank fund and the financial-sector fund in every month. And if the effect were real at the size we
assumed, our screen would catch it only 17.5% of the time, under the 20% we require (history since 2026-12-21, DX165). **So the test was never run. We do
not know whether insider buying predicts industry returns, only that a test of this score would probably have missed
it.** No predictive look and no trial were spent.

| what | kind | made on | data to |
|---|---|---|---|
| EDA checks and panels: [eda_results.json](../../../../knowledge/studies/2026-12-09_eda_idea084_insider_buying_by_industry/eda_results.json), [panels.json](../../../../knowledge/studies/2026-12-09_eda_idea084_insider_buying_by_industry/panels.json) | new run tonight, no backtest | 2026-12-12 | 2025-09-30 |
| Pass-probability table of gate rule set 3 (UP-29, simulated signals) | recorded run | 2026-12-07 | none, simulated |

## Question and thesis

When officers and directors across many firms of one industry buy their own shares, has the market priced the whole
industry too low?

- **Thesis.** Buying with your own money, in public, is a costly vote that the price is too low. One vote speaks for one
  firm. Many votes in one industry say investors sold the whole industry too far.
- **What it would earn.** A mispricing. The payer is the investor who sold the industry on fear or flows.
- **When it would fail.** Five conditions on the card: insiders buy too early in a bear market (`equity_bear`), a crash
  makes every industry buy at once (`vol_spike`), trades are scheduled in advance, the buying sits in small firms, or
  the effect is crowded (`post_2021`).
- **The score.** For industry fund $g$ at month-end $t$, with $L$ the session before $t$:

$$b_{g,t} = \frac{\text{firms in } g \text{ with an officer or director purchase filed in the 3 months to } L}{\text{firms in } g \text{ with any officer or director Form 4 filed in the 12 months to } L}$$

Each month it ranks 23 US sector and industry funds on $b$. A screen would hold the top 7, one seventh each.

## Cards

| card | goal | data | recommendation | lead | why |
|---|---|---|---|---|---|
| IDEA-084 | G89 (card, data), G90 (EDA) | SEC Forms 3, 4 and 5 (lake, signed off), yfinance ETF bars | close | close (lead, 2026-12-12), no second attempt | 56% of the score is each industry's fixed buying level; pass probability 17.5%, under the 20% line (history since 2026-12-21, DX165; the return link was never measured) |

## What the data said

- **The behaviour is real.** Officers and directors are on 80% of purchase filings, and on 71% in the lowest year
  (2018). Within an industry, buying and the past three months' return have a rank correlation of −0.32: more buying
  after falls.
- **The score ranks habit.** The bank fund (KBE) and the financial-sector fund (XLF) are in the top third in all 225
  months. The chip-maker fund (SMH) is in the bottom third in 86% of them.
- **The test is too weak.** The 23 funds move together so much that they count as 2.4 independent bets. Even with the
  market's common move taken out, 9.1 remain, and the stronger power table needs 18.
- **It is not an old signal renamed.** Its rank correlation is −0.22 with 12-1 momentum and +0.08 with one-month
  reversal.
- **There is no return curve,** because no test ran. The baselines it would have faced are drawn beside SPY and the 60/40
  in [eda.md](../../../../knowledge/studies/2026-12-09_eda_idea084_insider_buying_by_industry/eda.md), section 3.

![Share of months each fund ranks in the top and bottom third](../../../../knowledge/studies/2026-12-09_eda_idea084_insider_buying_by_industry/figures/industry_tilt.png)

*How to read it: a bar reaching 100% means the fund sat in that third in every month. A score that followed insiders'
changing views would show short bars on both sides of every fund.*

## What this failure taught

1. **Rank the change, not the level.** Bank insiders always buy more broadly than tech insiders. A ranking of raw counts
   finds that habit and calls it a signal. Any score built on filings, flows or positions should first take out each
   fund's own usual level.
2. **A check can pass for the wrong reason.** The plan asked whether insider buying clusters by industry, and the answer
   looked strong: industries differ 2.6 times as much as chance would give. But 73% of that spread is each sector's
   permanent level. Without it the ratio is 1.27, which the plan's own lines call undecided. We only saw this because we
   added checks after the plan. The fixed-level check belongs in the plan.
3. **Count the independent bets before building the data.** The card already read 17.5% (history since DX165) on 2026-12-09, before the SEC
   download. At that effect size, only a pool with about 18 independent bets could have raised it. Measuring that needs
   only fund prices, which we already had, but we measured it after building the SEC pipeline. Next time it comes first.
4. **Give the effect size a source.** The 17.5% rests on an assumed effect: an IC of 0.03, meaning next month's returns
   would line up with the ranking with a correlation of 0.03. That was our judgement. The card names four papers and
   says they were not read. An IC just over 0.031 would have cleared the line, so the power read turned on a number with
   no source. This does not rescue the card, because the habit problem stands on its own.

- **Ruled out:** ranking industries on the raw share of firms with insider buying. Do not build it again.
- **Narrowed:** only *unusual* buying, against an industry's own normal, can carry the idea.
- **Still open:** whether insider buying predicts industry returns.

## Other patterns seen (observed, not tested)

Each is a question for a future plan. None is a finding, and none changes this verdict.

- **Insiders buy into crises, sometimes early.** The average share of firms with insider buying rose from 0.25 in
  September 2008 to 0.34 in December, three months before the market low. In 2020 it went from 0.16 in February to 0.30 in
  March, the month of the low, and peaked at 0.34 in May. The count covers three months of filings, so its peaks come
  late by construction.
- **They buy more in bad markets.** The share averages 0.26 in bear markets against 0.19 otherwise, over only 14 months,
  and 0.24 against 0.19 when volatility is high (41 months).
- **Selling is close to the mirror image.** It rises after gains (rank correlation +0.26 with the past three months'
  return), and industries with broad selling tend to rank low on buying (−0.36).
- **Nearly half of the sales are scheduled in advance.** Since 2023 the form asks about trading plans fixed ahead of time
  (10b5-1). 45% of the officer and director sale filings that answer name one, against 4% of purchase filings.
- **Insider buying has thinned.** There were 952 officer and director purchase filings a month from 2022 to 2025-09,
  against 1,354 from 2006 to 2021. We do not know why.
- **The money sits in a few firms.** In a typical industry-month the top tenth of buying firms make 84% of the purchase
  dollars. The score counts every firm the same.
- **At a 10% drawdown limit, simple books earn little.** The three baselines, SPY and the 60/40 all earn only 1.6% to
  2.1% a year more than T-bills, before costs, once their worst fall is scaled to 10%.

## What is kept

- **Data.** The SEC insider filings stay in the lake (`official/positions/sec_insider/native`): 4,496,561 filings and
  7,353,719 transaction rows, 2006 Q1 to 2026 Q3, signed off by the owner on 2026-12-12 (WARN, DX116). The ingest
  (`alpha_research/quant_data/pipelines/ingest_sec_insider.py`) adds new quarters and the verifier
  (`alpha_research/quant_data/verify_sec_insider.py`) checks them.
- **Code.** The [EDA folder](../../../../knowledge/studies/2026-12-09_eda_idea084_insider_buying_by_industry/) holds the
  issuer-to-industry map (`sic_map.yaml`), the count dated by filing day, and the two habit checks
  (`score_is_not_a_fixed_tilt`, `clustering_beyond_usual_level`) for the next score of this kind.
- **A clean slate.** The three planned predictive looks were not run and the signal ledger has no row for this card. No
  later return was compared with the score, so a future test of it starts clean.
- **Card.** IDEA-084 is in the graveyard with its EDA line and the lead's decision.

## Next

- **No second attempt.** The theme's stop rule allowed one. The lead decided against it.
- **What would reopen the idea,** as a new card with its own plan. Both are needed:
  1. published evidence, read before any data, for an effect of at least IC 0.032 a month across industries (it would
     read 22%);
  2. a score that compares each industry's buying with its own past level, using only what was known at the time.
- **One pattern could be a card of its own:** total insider buying across the market, as a guide to how much equity the
  base book holds. The 2008 and 2020 patterns above suggested it, so those two episodes could not count as evidence for
  it. It is not opened; that is the lead's call.
- **The theme waits for card 2,** ETF fund flows (G91). Flows are raw amounts too, so lessons 1 to 4 belong in its plan.
- **2026-12-23 (lead):** IDEA-084 stays closed. The pass chance quoted in this memo is history (DX165); the reason in force
  is the score: 56% of its ranking is each industry's fixed buying level. The market-wide form was tried on IDEA-112 and
  closed. The link between industry buying and later returns was never read; a score without the fixed level would be a
  new card.
