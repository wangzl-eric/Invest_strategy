<!-- 2026-12-22: G241 design, written by researcher session rf-team-g162-credit-hedge for the research lead after the
lead's decision to narrow IDEA-111. A design only: no run, no spec.yaml, no data read for it. The owner sees it before
any counted run. Repaired 2026-12-24 (G291): the keep and close lines read all five wide stretches. Still not run. -->
# IDEA-111 narrowed: the spread level sizes the base book's credit (design, G241)

*2026-12-22 · written from the EDA's saved outputs only; nothing new was computed*

> **Correction, 2026-12-23 (G280), before any run.** Three things changed; the rule and its pace are untouched.
> 1. *Treasuries did shelter on spike days.* The EDA read the VIX a day late. On the day of the jump IEF rose on 59.8% of
>    386 days against 51.0% of other days (to 2021 61.8%, 2022-01 to 2025-09 50.7%; IEF still lost 3.8% in the cash rush of
>    9 to 18 March 2020). The exit to bills stays, for another reason: this test is about credit only, and a move into
>    longer Treasuries would be a second bet, on rates. They sheltered up to 2021, mostly on the first day of a jump,
>    and did not in 2022-25. On the day after a spike day IEF rose no more often than usual, so a move made after the
>    alarm gains nothing from it.
> 2. *Tight spreads are followed by widening, but not reliably:* t 1.67 with lags counted in calendar months, not 2.37.
>    Below 2, so undecided. The cutting half of the rule rests on the economic argument, not on this number.
> 3. *Benchmark A and criterion 3 now compare like with like.* The percentile's average differs by window, so the rule
>    holds more or less credit than "always 1" for a whole window, and that alone would win or lose. The comparison is now
>    made window by window with a constant holding of the rule's own average weight in that window, or at equal volatility.

> **Correction, 2026-12-24 (G291), before any run.** The first draft counted two wide stretches, 2009 and 2020, and let
> those two decide. LQD has seen **five** (section 3), and the two chosen were the two the EDA had already seen pay. The
> keep and close lines now read all five. The rule, its pace and the count of one trial are unchanged. The new lines are a
> proposal: nothing has been run, and the owner still has to read and agree to them before any counted run.

**What the EDA leaves.** The 10-year percentile of the Baa-Treasury spread points the right way for next-quarter
duration-hedged credit, but weakly: t 1.64 for LQD and 1.15 for HYG at the right Newey-West lag (training years). The
result comes mostly from the rebounds after 2008-09 and 2020-03; without the seven signal months 2009-01 to 06 and
2020-03, t is 1.21 and 0.35. It is credit's own return, because it survives holding the same quarter's SPY fixed. Tight
spreads are followed by widening on average, but undecided (t 1.67 with calendar lags). In 2008 the spread was already wide in every month of the year, and HYG
still lost 10-27% in the quarter after June to August. So the honest description of the rule is "hold more credit
after a crash while spreads are still wide, and less when they are tight". Most of the gain the EDA saw comes from two
rebounds, 2009 and 2020, but LQD has seen five wide stretches: 2002-03, 2008-09, 2010-12, 2015-16 and 2020.

## 1. The rule, fixed now

| Part | Fixed as | Why |
|---|---|---|
| State | $p_t$ = BAA10Y at month-end $t$, as a percentile among its previous 120 month-ends (at least 60), read from 1993 | the EDA's state, unchanged; not re-chosen |
| What is sized | the base book's US credit, LQD and HYG. EMB keeps its base-book weight | the EDA tested LQD and HYG only; a US spread says nothing about EM sovereigns |
| Weight | the credit sleeve's risk budget inside the book's equal-risk allocation is $m_t = 0.5 + p_t$, so 0.5 at the tightest month of the decade and 1.5 at the widest. The book's volatility target and per-ETF cap then apply as usual | linear in the percentile is the simplest monotone map, and its average is about 1 because a percentile is about uniform on its own past, so over the full history the book holds about what it holds today, though not in each window (section 2). The ±50% range is a round half of the sleeve, not tuned |
| Duration hedge | a change of $\Delta$ in credit weight comes with $-\beta\Delta$ in IEF, with $\beta$ the EDA's training fit (LQD 0.66; HYG -0.18, set to 0 because it is not different from zero, t -1.07). Long-only: if IEF would go below zero, the hedge stops at zero and the run reports how often | the rule bets on the spread, not on rates. ETFs are long only, so the hedge is a smaller Treasury holding, not a short |
| Exit | weight taken out of credit goes to bills (SGOV, BIL before it), apart from the IEF part above; never to longer Treasuries | the test is about credit only: a move into longer Treasuries would be a second bet, on rates. They sheltered on VIX-jump days up to 2021, mostly on the first day of a jump, and did not in 2022-25; the day after, they rose no more often than usual (EDA, corrected 2026-12-23) |
| Pace of cuts | at once, at the next rebalance | cutting too early costs only the carry of a month |
| Pace of adds | an increase of $m_t$ above its current level is made in **three equal monthly steps**, and a step is taken only in a month when BAA10Y is **not above its highest of the three previous month-ends** (the spread has stopped making new highs). Otherwise the step waits | see below |

**The economic reason for the pace.** The premium the card claims is paid to whoever buys after the forced sellers
have finished. While the spread is still making new highs, the selling is not done, and a wide spread is a forecast
as well as a price. Bond-fund outflows answer bad returns more strongly than inflows answer good ones, and more
so when markets are illiquid (Goldstein, Jiang and Ng 2017, checked in `citations.md`), so selling continues while
prices are still falling. That is the reason to wait until the spread stops making new highs. That paper gives no
horizon. The one documented horizon is about a quarter: insurer fire sales of downgraded bonds stabilise after about
16 weeks (Ellul, Jotikasthira and Lundblad 2011, from IDEA-110's checked citations). So adds are spread over three
months. Adding late costs part of the rebound. Adding early
in 2008 cost 10-27% on HYG in one quarter. That asymmetry is why adds are slow and cuts fast.

**What this choice is not.** The pace came from reading 2008, so 2008 cannot count as evidence for it (section 3 asks
for more than 2008-09 and 2020). Its numbers (3
steps, 3 month-ends) are the quarter of the literature, not values from a search. No other value was tried, and no
run of this rule exists.

## 2. What it is compared with

- **A. Constant credit at the same average weight, window by window** (corrected 2026-12-23): the same book with
  $m_t = \bar m_w$ every month, where $\bar m_w$ is the rule's own average $m_t$ in the window $w$ that is being read, the
  same hedge and funding rules. Each window of section 3 has its own $\bar m_w$: from the saved percentile, before the pace of
  adds, it is about 0.98 over 2002-08 to 2021-12 and 0.66 over 2022-01 to 2025-09; for the five wide stretches it stands in
  the table of section 3.
  Against a fixed $m_t = 1$ the comparison would partly measure how much credit was held, not when. $\bar m_w$ is known only afterwards: A is a yardstick,
  not a rule anybody could have followed.
- **B. Constant credit at the same volatility:** A scaled so that its book volatility over the window being read equals
  the rule book's in that window.
- Both are plain holdings: no rule-based gate on either benchmark (DX162). Both are reported beside the rule on Sharpe,
  max drawdown, Calmar, worst month and skew, not on Sharpe alone. The 60/40 is shown as the owner's usual reference.

## 3. The test

- **Window.** Monthly, from 2002-08 (LQD's first full month; HYG joins in 2007-05) to 2021-12 for the screen. 2022-01
  to 2025-09 is shown beside it as later data. The holdout after 2025-09-30 stays for the single final run (DX42).
- **What is counted.** One trial: this rule, with the pace above, in family `credit`, one spec. The pace sensitivity
  rows below are read, so the lead decides whether they enter `n_trials`. No row may replace the spec. A row that would
  is a new card and a new trial.
- **Pace sensitivity, shown and not chosen from.** Adds in 1 step (no pace), 3 steps (the spec) or 6 steps, each with
  and without the "stopped making new highs" wait. That is six rows, each in the training years and in 2022-25. The
  owner's rule on overfitting applies: the spec should not sit on a lone peak in training that falls away in the
  neighbouring rows.
- **The five wide stretches.** A wide month has a percentile of 0.8 or more at its end. LQD has a return in 47 of them, HYG
  in 36. Each stretch is read from its first wide month to 12 months after its last one, so that adds in three steps, which
  may wait, and the quarter after them fall inside. The edges come from the spread alone, not from returns.

  | stretch | wide months | window read | $\bar m_w$ | note |
  |---|---|---|---|---|
  | 2002-08 to 2003-06 | 11 | 2002-08 to 2004-06 | 1.24 | LQD only; spreads were wide from 2000-03, before LQD's first full month |
  | 2008-01 to 2009-06 | 18 | 2008-01 to 2010-06 | 1.31 | the cost of 2008 is inside; the pace was written after reading it |
  | 2010-10 to 2012-07 | 9, with breaks | 2010-10 to 2013-07 | 1.17 | four short spells, read as one stretch |
  | 2015-09 to 2016-02 | 6 | 2015-09 to 2017-02 | 1.03 | |
  | 2020-03 to 2020-05 | 3 | 2020-03 to 2021-05 | 0.96 | an official buyer stepped in |

  The gain in a stretch is the rule's return minus A's in the same window.
- **Keeps the card** (all three):
  1. against B, the rule's Sharpe is higher and its max drawdown no deeper;
  2. the gain is positive in at least four of the five wide stretches, and the summed gain of the three that are not
     2008-09 or 2020 (2002-03, 2010-12, 2015-16) is positive too. 2008-09 and 2020 were already seen to pay in the EDA, so
     those two alone decide nothing;
  3. in 2022-25 the rule does not lose by more than one standard error against A built with the rule's own average weight
     in 2022-25, or against B at equal volatility in that window (corrected 2026-12-23; first written against $m_t = 1$).
- **Closes it** (any one):
  1. Sharpe against B not higher, or max drawdown deeper;
  2. the gain is positive in three or fewer of the five wide stretches, or 2002-03, 2010-12 and 2015-16 together show no
     gain;
  3. the spec is the best of the six pace rows in training and the worst or second worst in 2022-25.

**What it can and cannot show.** Five wide stretches are the honest limit, four of them with HYG, and 2020 carries an
official buyer. Five is few: a rule with no skill, right half the time, would be right in four or more of five about one
time in five (6 of 32). None of the five is fresh either, because the EDA's two looks used all of them; its wide months
outside equity bear markets, which are most of the three other stretches plus January to August 2008, earned about nothing
over the next quarter. So the second line is a real hurdle, not a formality. A pass would say the rule was right in most
wide stretches and not only in the two big rebounds, and costs little in quiet years. It cannot estimate how often adding
after a crash pays, or separate a forced-selling premium from any rebound after a sell-off. The 2022-25 years have
**no wide month** (the percentile stayed between 0.11 and 0.58 in 2022, then went tight), so out of sample the test checks
only the cutting half, and the pace has no out-of-sample case at all. Before LQD's first full month the spread was also wide from 1998-08 to 1999-10 and from 2000-03; that second
stretch ran to 2003-06, and LQD has returns for its last 11 months only, HYG for none.

## 4. The fallen-angel fund

IDEA-110 was closed, and its question about a spread trigger was not answered from saved files. A2 leaves the ANGL
question open, but it should be **left out of this test**. As an instrument choice ("the high-yield part of the add
buys ANGL instead of HYG") it would be a second spec, so a second trial, on the same few events. ANGL starts in 2012-04,
so it would see the end of the 2010-12 stretch (2012-05 to 07), 2015-16 and 2020: 12 of the 47 wide months. If this rule
keeps the card, the instrument question can be a separate plan.

## 5. Before any run

The owner reads this design, with the keep and close lines as repaired on 2026-12-24, and agrees to it or changes it. No
run of this rule exists. Then the lead decides the spec (`condition.yaml` against the base book in force, today
R1 of IDEA-096's ladder) and its `n_trials`, and writes the qualitative pre-trial judgement (DX165). The data are
already signed off: BAA10Y, LQD, HYG, IEF, SGOV and BIL.
