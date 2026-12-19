# Holdout plan: trend plus carry against long-only commodities, 2022 onward, one run (IDEA-105, goal G171)

<!-- 2026-12-19: created by researcher session spare-4 (lead goal G171). Design only: nothing here has been run. Sections 1
to 5 were committed before the power was computed (section 6), and no price or return after 2021-12-31 has been read. -->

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

`n_trials` 21: the 20 specs in `ts_momentum` on 2026-12-19, this card's three looks among them, and this one. Reads of the same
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
