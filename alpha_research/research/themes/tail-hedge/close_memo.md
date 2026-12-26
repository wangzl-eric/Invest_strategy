# Close memo (结题书) — theme tail-hedge

*Researcher `ml-lit-basis`, goal G107, 2026-12-13. The theme was opened on 2026-12-11 under DX104 and DX105, on the
owner's words of 2026-12-04 ("尾部风险更严重"). Cards: IDEA-085, IDEA-086, IDEA-087. Check: `python -m
alpha_research.lead deliverable --theme tail-hedge --level final`. For the owner, in Chinese:
[share_report.md](share_report.md), with an interactive page, [share_report.html](share_report.html).*

**In one paragraph.** We looked for a cheap rule that makes the 60/40 lose less in its worst months than simply holding
less of it. Three rules were tried and none did. Index puts pay in fast crashes but returned 0.34 of what they cost, and the
60/40's worst months are mostly not fast crashes. A trend gate on the stock leg got the theme's one recorded test and
failed it: 0.49% a month less loss than a 60/40 of the same volatility over the 27 worst months, t 1.47 where 2.25 was asked.
Scaling the stock leg by volatility was late in the same crashes as the gate. Read after the test, the gate's whole
advantage comes from the five months of 2008-09; over the other 22 it is +0.02% a month. All three cards are closed, one
trial was spent, and nothing is waiting to run.

| what | kind | made on | data to |
|---|---|---|---|
| the trend gate, IDEA-086 (spec `b536673e126e`, ledger row 48) | recorded condition test, run once | 2026-12-12 (the ledger, in UTC, says 2026-12-11) | 2025-09-30 |
| its month-by-month split and the return curves | re-read of that run's saved daily returns, no new backtest | 2026-12-12 and 2026-12-13 | 2025-09-30 |
| the puts, IDEA-085, and the volatility scale, IDEA-087 | EDA, descriptive only; no look at returns was spent, no trial | 2026-12-11 | 2025-09-30 |
| the bond gate, part of IDEA-086's EDA | one counted look at returns (P7-1, ledger id 47) | 2026-12-11 | 2021-12-31 |

**Ruled out for this book:** a standing monthly 5%-out-of-the-money index put; a trend gate on the bond leg; a trend gate
on the stock leg as crash insurance; a 21-day volatility scale as cover for what the gate misses.

**Not ruled out, because not tested:** other option structures (spreads, longer maturities, buying only when cheap), VIX
futures, and any of the three rules on a longer history.

**Left for the base book:** no overlay. Size the book from the owner's 10% drawdown line, spread the risk, and keep trend as
one sleeve that is paid for itself, not as insurance for the others.

## Question and thesis

The owner weighs losses in bad times above the average return. The benchmark is the 60/40 (DX21), so the question was which
rule covers which kind of 60/40 loss, and what it costs in normal times.

- **Thesis at the start (IDEA-085).** Fast crashes and slow bears need different cover. Puts react at once and cost a premium
  that nervous holders pay to sellers. Trend needs weeks to turn and is paid by investors who sell late. A blend sized to the
  mix of crashes should cover both.
- **How a hedge is judged here.** Against the same 60/40 held smaller, at the hedged book's volatility, and then at its
  stock exposure. Holding less is free and any hedge has to beat it. On its own the gate looks strong: 3.01% a month less
  loss than the plain 60/40 (t 6.31). Five sixths of that is only the smaller position.
- **Worst months:** the worst tenth of the 60/40's months, 27 from 2003-05 to 2025-09.

## Cards

| card | goals | data | recommendation | lead | why |
|---|---|---|---|---|---|
| IDEA-085, puts for fast crashes, trend for slow ones | G92 card, G93 EDA | CME ES options and futures, yfinance, FRED | close | close (2026-12-11) | payoff 0.34 of premium; 14% of the 60/40's worst months fall in fast crashes (18% with the fall of 2010, corrected 2026-12-23); worse than holding less (−0.24% a month, t −2.32); pass probability 0.194 |
| IDEA-086, a trend gate on both legs | G94 card, G95 EDA, G98 spec, G105 test (DX112) | yfinance, FRED | narrow to the stock leg | narrow (2026-12-11), then closed on the FAIL (2026-12-12), not kept as a conditioner | +0.49% a month, t 1.47, corrected p 0.154 against 0.067; at the same stock exposure −0.68% a month, t −2.34 |
| IDEA-087, a volatility scale on the stock leg | G96 card, G97 EDA | yfinance, FRED | close | close (2026-12-11) | late in the three fast crashes the gate missed; rank correlation −0.88 with the recorded `rv_stress` input; pass probability 0.104 |

## What the data said

**The 60/40's worst months are stock months.**

- 23 of the 27 are led by stocks and 4 by bonds (2004-04, 2022-08, 2023-02, 2024-04).
- 43% of the worst months sit inside slow bears, 14% inside fast crashes (18% with the fall of 2010,
  which the list of falls misses; corrected 2026-12-23), 7% in falls of middling speed, and 36% outside any
  SPY fall of 10% or more. IDEA-085's EDA first called that last group bond-led; IDEA-086's EDA corrected it. (These shares
  are over the 28 worst months of 2002-08 to 2025-09.)

**Puts: real insurance, wrong event, too dear.**

- 182 monthly rolls from 2010-07: a mean premium of 0.64% of the index, a mean payoff of 0.22%, a net cost of 5.0% a year.
  One roll in eleven paid anything.
- Per unit of premium they returned 2.19 in fast crashes and 0.81 in slow bears. Only six SPY falls have option data.
- The premium follows VIX (rank correlation 0.95), so cover costs most when it is most wanted. The costliest stretch was the
  41 rolls from January 2020, and calm spells were the cheap ones: 0.19% lost a roll in them, 0.56% outside.
- Settlement prices, no bid-ask spread: a live version would cost more.

**The trend gate: it sees slow bears, and one of them made the result.**

- It was fully out before the trough in all 4 slow and both middling SPY falls since 1993, and in 3 of 6 fast ones.
- The recorded test: FAIL, numbers above. To 2021 the gap was +0.80% a month (t 1.70, 17 months), from 2022 −0.03% (10 months).
- Month by month (read after the test, observed, not tested): 13 wins, 14 losses. The five months of 2008-06 to 2009-02
  average +2.58%. The other 22 average +0.02%, t 0.06.
- Against stocks held at a fixed 30%, with no timing, the gate gains 0.68% a month (t 2.04, observed). So it does time
  something, mostly in 2008. The plain 60/40 at the gate's stock exposure still lost less.
- Where its thesis said it would fail, it did: in sharp rebounds after a bear market the gated book fell far behind the plain
  60/40 (t −3.94, 215 days), because the gate comes back in late.
- The bond gate: no timing on training data (P7-1, rank correlation −0.07, t −0.82, 232 month-ends). It was off at the SPY
  peaks of 2015 and 2018, when bonds then rose and would have helped.

**The volatility scale: good forecasts, late arrival.**

- Volatility does persist: this month's ranks next month's at 0.65.
- In the fast crashes the gate missed (1997-02, 1997-10, 2018-01) the scale reached half size 37, 18 and 24 sessions after the
  peak, with troughs at 37, 14 and 9. At the 2018 trough it had not cut at all. What the three share is that they were
  short and shallow (9 to 37 sessions, 10 to 11%). They did not all start from calm: in 1997 the scale stood at 0.65 and 0.67
  at the peak, and the falls of 1998, 2020 and 2025 started from a scale near 1 and were still caught before the trough
  (corrected 2026-12-23).

**Why more testing on these years will not settle it.** At the effect the test measured (0.28 standard deviations a month) it
takes about 63 worst months for an even chance of reaching the bar. At one month in ten that is some 50 years. We have 27.

## What is kept

- **Facts for later cards.** The list of SPY falls by speed; the split of the 60/40's worst months by leg; the put's cost by
  kind of fall.
- **Code.**
  - `knowledge/studies/2026-12-11_eda_tail-hedge/checks.py`: the catalogue of falls (`catalogue`) and the monthly put roll
    (`put_leg`).
  - `knowledge/studies/2026-12-11_eda_trend_gate_6040/checks.py`: the worst months by leg (`crisis_frame`).
  - `alpha_research/research/conditions/cond_trend_gate_6040_equity_leg/reads/reads_g105.py`: the two yardsticks, same
    volatility and same stock exposure.
- **The yardstick itself.** A hedge is compared with holding less, at the same volatility and at the same exposure, before
  anything else is read.
- **For the base book** ([proposal](../../strategies/base_book_v1/proposal.md)):
  - No gate, put or scale is added on top of it. Its trend sleeve stays, judged as a source of return.
  - Its size comes from the 10% drawdown line, which needs no forecast of when a fall comes.
  - Over the 25 worst months it shares with this test, and at the gated book's volatility, the recorded old book lost
    0.64% a month, the gated 60/40 1.45% and the 60/40 2.00% (observed, not tested). Spreading risk did more than stepping
    out.
- **Cards.** IDEA-085 and IDEA-087 in the graveyard. IDEA-086 stays `screened-fail`, not kept as a conditioner (the lead,
  2026-12-12).

## Next

Nothing from this theme is in hand. Two things could reopen it, each as a new card with its own plan:

1. **More bad months.** The years 1970 to 2002 would add about 40, with the slow bear of 1973-74 among them. About 28 fall in
   1970 to 1992, which no study here has used; the gate's state on SPY was read from 1993 on (IDEA-086's EDA). The trend
   gate needs only stocks, a Treasury and bills. US stock returns before 1982 are not in the lake; French's free daily file
   has them (allowed by DX114).
2. **A price that looks forward.** In a short, shallow fall a rule that reads past prices is late. VIX futures and
   cheaper option structures are the candidates, and the owner has confirmed they can be traded (2026-12-12). ES option
   settles in the lake end on 2026-10-23; live cover would need SPY option prices from IBKR.

Work that follows from this theme goes on in base-book: IDEA-090, sizing the slow bonds on their stress volatility, and
IDEA-091, leaving a fall that has been won back out of the risk window
([PR #294](https://github.com/wangzl-eric/Invest_strategy/pull/294), not merged at the time of writing).

**Two notes on the record.**

- *The line.* All three cards were judged at a pass probability of 20%. (History: the line became 10% on 2026-12-13, DX130, and was
  abolished on 2026-12-21, DX165.)
  That does not reopen IDEA-085 (0.194) or IDEA-087 (0.104). Both were closed on what the data showed, the wrong kind of
  month and the same lateness, and not on the line alone.
- *Missing interest.* Two studies read several FRED series at once, and days on which the bill rate was missing were counted
  as zero interest (found by session etf-pairs-rv). In IDEA-085 that is 105 days from 2002-08 on, about 5 basis points a
  year, alike for every book compared: at most 0.005 of Sharpe. In IDEA-087 (69 days) only the look that never ran would have
  used the rate, so no number is touched. IDEA-086 reads the rate alone and has no gap. Nothing was recomputed.
