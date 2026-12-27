# EDA — IDEA-096 the base book as orthogonal modules: R0 and the chain (training years only)

*Researcher session spare-4, lead goal G142, 2026-12-16. Plan: `eda_plan.md`, commit 27980a9e, pushed 2026-12-16 09:07:28
SGT before any data run. Data: the G134 bench and G141's saved streams, 2006-08-01 to 2021-12-31 (3,883 sessions);
nothing after 2021-12-31 was read. Every run is in `sandbox_log.jsonl` (DX136): no look, no trial. Code: `r0.py`; numbers:
`results/r0.json`, `results/r0_daily.csv.gz`; page: `2026-12-16_IDEA-096_底仓拆独立模块_数据探索.html`.*

> Which day: `vol_spike` by the known day: a session carries the state of the VIX close before it. (Line added 2026-12-24.)

## 1. Conclusion

**R0 passes for both books.** Built from the modules with each book's own sleeve sizes, trend score, limits and tiers,
with no weight fitted, the rebuild explains 99.2% of the recorded base book's daily variance and 98.3% of the G137
candidate's. The pass line was 0.95. The residual is small: tracking error 0.22% a year for the recorded book and 0.87%
for the candidate; residual mean +0.08% and −0.17% a year, 5% and 4% of each book's mean excess.

The modules carry the book. Across training, the recorded book's 1.51% a year excess splits into:

- the five premia families at their average trend score: 1.30%;
- TREND timing: +0.14%;
- the 25% cap: −0.02%;
- the tiers: 0 (they never fired);
- residual: +0.08%.

The candidate's 4.38% splits into:

- families: 4.36%;
- TREND timing: +0.08%;
- the 25% per-ETF and 1.5x gross limits: −0.21%;
- STRESS: +0.52%;
- DD: −0.18%;
- residual: −0.17%.

The economic chain holds on training data, with two exceptions (F2 and F4, below; F4 since its correction on 2026-12-23). The ladder R1 to R5 ran on 2026-12-16 and promoted no rung; the lead narrowed the card on 2026-12-22. As first written, its start waited for that
decision.

## 2. Key evidence

| what | recorded base book | G137 candidate | line |
|---|---|---|---|
| R0 daily R² (rebuilt vs recorded) | **0.992** | **0.983** | ≥ 0.95 |
| correlation | 0.997 | 0.991 | |
| tracking error a year | 0.22% | 0.87% | |
| residual mean a year (share of book mean) | +0.08% (5%) | −0.17% (4%) | ≤ 25% |
| plumbing: book's own targets through this engine, R² | 0.987 | 1.000 | |
| R² after each step: A1 families at average score | 0.29 | −0.37 | |
| A2 + TREND timing | 0.994 | 0.59 | |
| A3 + limits | 0.992 | 0.88 | |
| A4 + STRESS | — | 0.975 | |
| A5 + DD = R0 | 0.992 | 0.983 | |
| P2: OLS on the nine module streams, R² | 0.891 | 0.779 | |

## 3. Method

As in the plan:

- **Modules.** Six premia modules in five families (EQ; DURATION = TERM + TIPS; CREDIT; COMMOD; GOLD). Each premium
  holds its ETFs at 63-day inverse volatility. The overlays are TREND (level at the average score plus timing), STRESS and
  DD. VOLT is at zero.
- **Sleeve sizes.** Each book's own sleeve notionals before the score: the recorded core allocation, and the candidate's
  K × allocator and stock leg.
- **Order of operations.** Each book's own order: the recorded book caps at 25% before the score; the candidate applies
  its limits after the score and inside the alarm action. Then each book's own daily loop, with the tiers.
- **Attribution.** A1 to A5 are successive engine runs; each increment is that module's contribution.
- **Chain and failure rows.** These read G141's saved streams against the regime proxies at clock 2021-12-31. They are
  same-day descriptions, not forecasts.

**A bug, found and fixed before any reading.** The first R0 run gave R² 0.009 and −0.001. The rebuilt books earned
about nothing, which said "no position", not "a bad fit". The cause was that summing per-premium frames with different
ticker columns gave NaN, which was then filled with zero, so every target was empty. I fixed it with a column concat and
a guard that stops on empty targets. Nothing else changed. Both runs and a note are in the sandbox log.

## 4. R0: what the residual is

- **Recorded book.** The residual (tracking error 0.22%) has two parts:
  - **plumbing:** the book's own core targets times the score, run through this engine, differ from the saved run by
    0.29% tracking error and −0.17% a year (G141's L0: cash held in BIL rather than at the cash rate, fills);
  - **module form:** the gap between R0 and that reference, R² 0.979. It comes from writing each sleeve as an
    inverse-volatility unit times its notional rather than the book's capped split inside the sleeve.

  R0 matches the book better than the reference does (0.992 against 0.987). R0 goes through the bench's daily loop
  (`daily_pass`); the reference goes straight to the engine. The tiers never fired in these years (A5 adds 0), so they
  are not the reason. The difference is in how the loop handles targets; I did not trace it further.
- **Candidate.** The plumbing is exact: its own targets through its own run reproduce the saved run, R² 1.000. So the
  whole residual (tracking error 0.87%, −0.17% a year) is module form. I read it as the within-sleeve split (the
  allocator's inside-sleeve weights after its 25% maximum weight, against a plain inverse-volatility unit), acting
  through the limits and the alarm. This reading is not tested.
- **What the steps say.**
  - Holding the premia at their average trend score (A1) is a different stream from the books: R² 0.29 and −0.37. The
    trend score's timing barely moves the mean (+0.14% and +0.08% a year), but it shapes the daily path: when an ETF's
    trend is down the book is in cash. That is why TREND must stay a module of its own.
  - The same comparison on drawdowns: without timing (A1, which also drops the limits and rules), the worst fall is
    −10.3% against −7.3% for the recorded book, and −34.7% against −13.3% for the candidate. The mean barely moves:
    +1.3% against +1.5% a year, and +4.0% against +4.2%. (These are the page's compounded figures, Figures 1 and 2.)
    So TREND's value is in the path, not the mean.
  - For the candidate, the limits and STRESS each add a lot of R² (0.59 to 0.88 to 0.975). The limits are constraints of
    the allocator, as G141 found. STRESS acts on the credit left after the score.

## 5. Chain and failure checks (plan section 2)

| row | read on training data | verdict |
|---|---|---|
| C1 who | 2008-09 to 2008-11: EQ −15.7%, CREDIT −23.2%, COMMOD −24.2%, TERM +18.8% (TIPS −17.6%, GOLD −3.9%) | supported (TIPS also lost: real-rate duration did not hedge in the 2008 deflation scare) |
| C2 pressure | on `equity_drawdown` days, a year: EQ −16.0% vs +7.2%; CREDIT −1.5% vs +7.8%; TERM +25.8% vs +3.8% | supported |
| C3 trace | mean trend score of the 18 ETFs: 0.26 on drawdown month-ends vs 0.38 on others (27 month-ends) | supported |
| C4 returns | the average of the six premia (one sixth each) +4.1% a year (Newey-West t 2.6); five of six premia positive, COMMOD −2.0% (t −0.8) | supported |
| F1 stocks and bonds together | on `stock_bond_corr_positive` days (403): average premia correlation 0.31 vs 0.17; Sharpe of the six averaged 0.38 vs 0.77 | supported: the failure is visible |
| F2 rates rise | on `rates_rising` days (346), a year: TERM +12.3%, TIPS +18.1%, CREDIT +14.2%, all above the other days | **refuted on train**: the proxy marks a rise already done (10-year yield up 0.5 point over 63 days), after which bonds rebounded in 2006-2021; the failure condition is real but not visible in these years |
| F3 bear rebound | TREND on `bear_rebound` days (129): −22.4% a year (t −2.6) vs −1.7% on other days | supported: the failure is visible |
| F4 fast crash | TREND on the days the VIX itself jumps (308): +23.6% a year (t 3.0). First written as +9.7% (t 1.2): that read the VIX a day late, so it measured the day after (`f4_own_date.py`, corrected 2026-12-23) | **not supported** (corrected 2026-12-23): on the day of a jump the trend module did help |
| F5 too few crises | 8 spells of `equity_drawdown` at least 63 sessions apart (2008-01, 2010-05, 2011-08, 2015-08, 2016-01, 2018-02, 2018-12, 2020-02) | as expected (≤ 10): timing rungs have about eight episodes to learn from |

## 6. What this means for the ladder

- **Families.** The allocator weighs five premia families; TREND, STRESS and DD stay fixed rules on top. R0 shows that
  the books are these families at their own sizes with those rules, so R1 to R5 change only the family sizes.
- **Correlations (F1).** The premia diversify half as well when stocks and bonds move together. That argues for R2
  (equal risk with correlations) over R1, and for reading every rung's maximum drawdown in those days.
- **Rates (F2).** Rising rates are the failure the training years cannot show. Any rung that leans on DURATION's
  training Sharpe (R3) is leaning on the 2006-2021 tailwind; R3's 90% shrink to equal is the guard.
- **Few episodes (F5).** About eight episodes in training: this is why R4 and R5 carry a placebo and the 2-standard-error
  rule.

## 7. Other patterns (observed, not tested)

- **TREND in slow drawdowns.** TREND as G141 wrote it (gated minus ungated) has a negative mean on slow drawdown days
  without a volatility spike (−9.6% a year, t −2.0; −6.5%, t −1.4 with the VIX read a day late), and a positive one on
  spike days (+23.6%, t 3.0). This is the opposite of the
  textbook picture; it may be the rebound days inside long drawdowns.
- **TIP in 2008.** TIP lost 17.6% in the 2008 crash months while nominal Treasuries gained 18.8%. Merging TERM and TIPS
  into one family keeps them at equal risk inside it, so this does not double the duration bet; it does make DURATION a
  poorer crash hedge than TERM alone.

Predictive looks: 0 (no P7 look was run; the chain and failure rows are same-day descriptions; the signal ledger has no
row for IDEA-096).

## 8. Conclusion

Recommendation: spec
Reason: R0 passes for both books (daily R² 0.992 and 0.983 against a pre-committed 0.95, residual mean 5% and 4% of the book's mean), so the modules with each book's own sizes and rules are the books. The chain holds on training data except F2, whose failure (rising rates) the training years do not show, and F4 (fast crash), where the trend module helped on the day of a VIX jump (F4 added 2026-12-27, from its correction of 2026-12-23). The next step is the ladder of plan section 5 as counted trials, one per rung, R1 first, with the promotion rule, placebos and walk-forward written there; the lead decides when it starts.
Concluded: 2026-12-16
Lead decision: narrow (lead, 2026-12-22). The modules are the way the base book is described, weighted by inverse volatility (R1). The ladder ran on 2026-12-16 and promoted no rung, so there is no spec and no further rung. Two definitions were left to the owner that day, whether the 10% target is measured after the trend score and whether the duration module's leverage is capped; the owner settled both on 2026-12-27 (next paragraph).

2026-12-27 (the owner; Notion DX203, DX206 and DX210): both definitions are settled. **The 10% target**, by voice: "整个底仓，反正波动我是想控制在10%，这样的我也可以和其他的策略进行一些啊、就同台比较". The lead reads the words so: the whole base book is held at 10% volatility, so positions are scaled back up after the trend score has cut them (about 2.5% volatility is left today, so about four times the positions), and every comparison with another book is made at 10% volatility. **The borrowing of the duration module**, in reply to the daily email at 11:21: asked "下一版底仓，要不要给借钱买的国债单独设一个上限？我建议不设，整本账 1.5 倍的上限已经够了。", the owner wrote "不设上限". So the borrowed Treasuries get no cap of their own; the limit of 1.5 times on the whole book stays. Both are rules for the design of the next base book. Together they do not reach 10% (`limit_check.py`, arithmetic on the saved series, no run): the recorded book holds 50% of its money after the trend score, four times that is 2.0 times the capital, and the 1.5 limit binds in 65% of the months, so volatility stops near 6%. What to do then is for that design to say. The recorded book, its numbers and every config value stay as they are, and so does the decision above: narrow, no spec and no further rung of this ladder. Nothing on this card waits for the owner.

2026-12-21 note (the lead's edit, made by spare-1, G203): the line above, "the ladder R1 to R5 can start once the lead decides", is overtaken. G144 ran R1 to R5 on 2026-12-16 in the training years (PR 322) and promoted none; the five runs are now in the experiment ledger as late rows (run ids `late:G144:R1` to `late:G144:R5`, G200, PR #383). The decision line above is left as written; nothing in this EDA's results changed.
