# Holdout plan: trend plus carry against long-only commodities, 2022 onward, one run (IDEA-105, goal G171)

> **Note, 2026-12-21 ([G197](signoff_reread.md)).** The prior (half of the EDA's +1.15%) and half of the volatility behind the 5.8% use pysystemtrade data outside its sign-off.
> Read inside it, half of the gap is +0.55%, not +0.57%, so the assumed effect gets no larger.
> The test design on CME from 2022 does not rest on that data, and the decision not to run stands. No number below was changed.
>
> **Note, 2026-12-23 (G280).** The 10% line used below was abolished on 2026-12-21 (DX165), so the 5.8% is no longer a reason. The test is still not run. The lead restated the reason on economic grounds the same day: trend plus carry averaged about zero in 2011-2021, in a simplified book it hardly changed the Sharpe (1.16 to 1.17), and the joint commodity question with IDEA-058, 060 and 061 comes first ([eda.md](eda.md) section 8). The window from 2022 stays closed.

<!-- 2026-12-19: created by researcher session spare-4 (lead goal G171). Design only: nothing here has been run. Sections 1
to 5 were committed before the power was computed (e0778d3c; the one later change, a count, is marked in section 4), and no
price or return after 2021-12-31 has been read for this design. -->

**Result of the design: do not run it.** The chance to pass is **5.8%** on 2022-01 to 2026-09 (4.5% to 2025-09), under the 10%
line (DX130). Section 6 has the numbers, section 7 the recommendation.

**What is tested.** In the months a stock-bond book loses, does a commodity sleeve held by trend plus carry (TC) beat the
same sleeve held long-only (LO), on years neither the idea nor its EDA used? The EDA says yes on 1994-2011: +1.15% a month,
p 0.006 ([eda.md](eda.md)).

| symbol | reading | meaning | unit | example (EDA, 1994-2011) |
|---|---|---|---|---|
| $TC_m$, $LO_m$ | T C, L O in month m | the month's return of each sleeve, both scaled to 10% volatility, after costs | % a month | |
| $D_m$ | D in month m | $TC_m - LO_m$: what changing the holding rule earns | % a month | +1.15 on average in down months |
| down month | | a month in which 0.6 ES + 0.4 ZN futures lost money | | 82 of 207 |
| $p$ | p | how often resampled histories give a mean $D$ of zero or less in down months | share | 0.006 |

## 1. Data: CME settles from Databento, 2022-01 to 2026-09

Read for this section: session dates, contract codes and counts of settles. No price after 2021-12-31.

- **Roots.** All 23 of G161's commodity roots are there: 8 in `futures_chain/cme/1d`, 15 in `futures_chain/cme_ext/1d`. ES and
  ZN, the label, are in `cme/1d`.
- **Dates.** The chains end on 2026-10-23 (`cme`) and 2026-10-26 (`cme_ext`). October is incomplete, so the window ends in
  **2026-09: 57 months**, 45 without 2022. Every commodity root has the same 1,192 sessions, none with a missing settle; the
  longest gap is four calendar days.
- **Carry.** Every root lists at least three contracts with a settle on every session (PL, PA and the grains four or so), so
  there is always a second one. Two *active* months are listed on every session except in copper (810 of 1,192), silver (1,020),
  platinum and palladium (1,154). There `futures_curve` uses the next listed month, as it did in the years already seen.
- **Sign-off.** Both chains are signed off WARN. Known issue that touches this test: FUT-KI-9 (PL and PA, the held contract has
  no row on the front contract's last trading day).
- **pysystemtrade does not reach.** It ends on 2024-03-28: 27 months of the 57. It is not used here (DX146).

**How unread are these years?** TC and $D$ have never been computed after 2021. The long-only side has: G99's EDA printed an
equal-weight book of 20 of these roots for 2022-01 to 2025-09 (Sharpe ratio 0.30, deepest fall -17.8%), and G138 ran books of
commodity ETFs on the same months. I have seen those numbers. And it is common knowledge that trend followers earned a lot in
2022. Rule 2 of section 3 is there for that reason.

## 2. Which standard path: none of the three as they stand

| path | what it would judge | why it does not fit |
|---|---|---|
| `signal.yaml`, `gate_rules: 3` | whether the forecast ranks next month's returns, and adds to equal weight, inverse volatility and 12-1 momentum | a different claim: nothing about down months, nothing about long-only at equal risk. It stops at 2025-09-30. From 2010 it includes the training years, which DX136 does not allow for this card |
| `condition.yaml`, `crisis_month_mean` | gated minus ungated in the worst months of 60/40, at equal volatility | **the closest**: the same question and the same kind of statistic. But the gate lies between 0 and 1, so it can cut a long position and never go short, and it also stops at 2025-09-30 and starts in the training years |
| pool `manifest.yaml`, research-only futures book | TC as a book of its own: Sharpe ratio, deflated Sharpe ratio, spanning alpha | the only one that holds shorts and that can read past 2025-09-30 (`--final`). But it asks whether TC earns a premium alone. The EDA says it does not: it is a hedge |

RESEARCH_PHILOSOPHY §3a also says that an idea confirmed on the holdout is not screened until the rule set for such tests (G133)
is merged. It is not merged.

**Proposal.** One frozen run in the study folder, as G138 did: [`holdout_spec.yaml`](holdout_spec.yaml) and
[`holdout.py`](holdout.py), with the standing gate and costs taken from screen rule set 3 wherever they apply:

| setting | value | from |
|---|---|---|
| level | Benjamini-Hochberg adjusted p at most 0.067 in family `ts_momentum` | `quick_screen.bh_adjusted_p_max`, set 3 |
| cost | the larger of one tick plus the IBKR fee and 5 bp one way; each roll traded twice | set 3 keeps futures at 5 bp |
| stress line | twice the cost, shown and not gated | set 3 |
| not applied | spanning alpha, IC half-life, the non-overlapping t | they need an IC; this test has none |

**What needs a decision before it can run.** The lead's, unless noted:
1. A counted test outside the three paths. G138 had the owner's word.
2. Reading 2025-10 to 2026-09. `factory_config` keeps the days after 2025-09-30 for the final run of a review (owner's rule).
   Ending at 2025-09 leaves 45 months.
3. How the trial enters the signal ledger, so that the family counts it.

## 3. The rule

1. **Pass** needs the mean of $D$ in down months to have an adjusted p of at most 0.067 on **both** legs: 2022-01 to 2026-09, and
   the same without 2022. One-sided circular block bootstrap, blocks of 6 months, 2,000 draws, seed 20261219: the EDA's test.
2. **A pass carried by 2022 alone is no pass** (the lead, 2026-12-19). The result without 2022 is printed beside the full one,
   whatever it says.
3. **Cannot tell** if both legs clear but fewer than 8 down months remain without 2022.
4. Anything else is a **fail**. The family's level is stricter than the EDA's (p at most 0.10 on both legs).
5. Shown, never part of the verdict: twice the cost; $D$ in up months; each sleeve's Sharpe ratio, deepest fall, Calmar ratio and
   worst month; the result by class.

**One run.** `holdout.py --go` refuses without a clear pre-check of this exact spec, and refuses a second time.

## 4. Count

`n_trials` 19: the 18 specs in `ts_momentum` on 2026-12-19 (corrected after the commit from a hand count of 20; the
level was always computed from the ledger), this card's three looks among them, and this one. Reads of the same
rule so far, none of them new evidence: G161's observation on CME 2011-2021, the EDA's rule (read twice, because of the label
fix), and the CME years seen beside it.

## 5. Prior

**Half of the EDA's number: +0.57% a month in down months, give or take 0.46%.**

- **Why not all of it.** The EDA was asked because G161 had already shown the pattern, so it is partly selected. Published
  premia lose about half after publication. And TC's lead is the equity beta it drops: it needs months in which commodities fall
  with stocks, as in 2008, and 2022 was the other kind, with commodities up and stocks down.
- **Why not zero.** It held on two vendors and two periods that do not overlap, and without 2008.
- **Error.** 0.46% is the EDA's own, read from its p.

The recorded pass probability is the **smaller** of two numbers: the power if the prior is exactly right, and the power averaged
over its error. Fixed before either was computed.

## 6. Power: 5.8%, under the line

Computed after sections 1 to 5 were committed ([`holdout_power.py`](holdout_power.py), [results](holdout_power.json)): 3,000
simulated histories, drawn in blocks from the EDA's months with the mean reset. In the family of 19, the adjusted 0.067 means a
raw p of at most 0.035.

| true mean of $D$ in down months | 57 months, both legs | full leg only | 45 months, both legs | both legs at the EDA's 0.10 (57 months) |
|---|---|---|---|---|
| 0 (a false pass) | 2.2% | 3.4% | 1.8% | 6.1% |
| **+0.57% (the prior)** | **5.8%** | 9.4% | **4.5%** | 14.9% |
| averaged over the prior's error | 8.5% | 12.4% | 5.8% | 17.2% |
| +1.15% (the EDA's number, not shrunk) | 15.5% | 22.1% | 12.5% | 29.7% |

- **Recorded: 5.8%** ([prior.json](prior.json)), the smaller of 5.8% and 8.5%. Both are under 10%, so the choice between them does
  not matter. A second run with another seed gave 5.2% and 7.3%.
- **What does matter: the level and the shrinkage.** At the EDA's own level, 0.10 unadjusted, the chance would be 14.9%. With the
  EDA's number taken whole it would be 15.5%. I do not propose either: the first loosens the standing gate, the second
  ignores that the idea was chosen after G161 had shown the pattern.
- **Why so low.** In a down month $D$ swings by 4 to 5.5% either way, and about 19 such months are expected (15 without 2022).
  The mean of 19 is known to about ±1.1%: an effect of +0.57% is half of one standard error.
- **A fail would say little.** With the effect real at the prior's size, the test fails 94 times in 100.

**How long a sample would do** (added after the first result, [`holdout_length.py`](holdout_length.py)):

| months | 57 | 83 | 120 | 180 | 240 | 360 |
|---|---|---|---|---|---|---|
| years | 4.8 | 6.9 | 10 | 15 | 20 | 30 |
| chance to pass at the prior | 5.2% | 8.0% | 9.6% | 14.2% | 18.4% | 25.8% |

A little over ten years from 2022 are needed to reach 10%, that is until 2032 or later.

**The screen path does not rescue it.** A `signal.yaml` on 2022-01 to 2025-09 with half of look P7-3's strength would clear the
adjusted p about 14% of the time (normal approximation: t 3.15, halved, times $\sqrt{45/207}$; history: at the right lag that t is 2.36, G238, and the pass chance was abolished on 2026-12-21, DX165). The spanning alpha (t 1.645) and the
non-overlapping t must clear too, so 14% is an upper bound, and it would be a test of another claim.

## 7. Recommendation

1. **Do not run it, and leave 2022 onward closed for this idea.** A run at 5.8% would use up the only unread years and
   most likely return a fail that proves nothing.
2. **Keep TC as a candidate form of the commodity sleeve on the EDA's evidence, marked unconfirmed**, for when a base book on one
   vendor is next designed (DX146).
3. TC alone on 1986-1992 was checked and is not useful: about 83 months have two roots in every class, 8.0%.
4. If the test is ever run, the design is ready. `holdout.py --check` gives back G163's saved CME curves to within 5e-8 a day, on
   data to 2021. `--go` has never been started, its refusal included: that is read from the code, not tried. With the 5 bp cost
   floor the seen years read +2.33% a month in down months instead of +2.36%, and +2.27% at twice the cost, so costs do not
   decide this question.

### Lead's decision (2026-12-19)

- **Accepted: the test is not run, and 2022 onward stays closed for IDEA-105.** The prior (half of the EDA's number) and the 0.067
  level stay as fixed before the power was known.
- **The card is not closed.** TC is kept as a candidate form of the base book's commodity sleeve, **unconfirmed**.
- **For the next base-book design (v2):** TC goes on the list of candidate commodity sleeves, on the EDA's evidence, marked
  unconfirmed.
- **G127 stays frozen and TC does not go into it.** Its design was frozen on 2026-12-13 (86e0398e), with its prior and rehearsal
  built on it. It already holds a six-market trend sleeve, so TC would double the trend and void the prior. This answers the
  option I had raised in the first version of this section, to test TC inside that book.
