<!-- 2026-12-20: RF-TEAM G181, researcher session spare-4 (lead goal). An independent check of G177 (PR 359, head 44868262). It changes nothing in G177's files. -->
# Independent check of G177: hold

**Verdict: hold.** The main claim is true: no recorded test, look or review was decided by made-up or resampled data. The page should not go to the owner yet, for five reasons:

1. **The list of cards stopped by such numbers is too short.** It misses seven cards. One of them, IDEA-075, was closed by a simulation *after* its three real looks came out positive.
2. **Choice 2 rests on a number that cannot carry it.** "9% after publication" is 2 of 23 windows. One more pass makes it 13%, the other side of the 10% line. The same windows read on daily returns give 3 of 23.
3. **DX156 (18:40 the same day) already decided parts of choices 1 and 4,** and the page still asks them.
4. **One statement on the page is wrong.** Real returns do not all stop at 2021-12-31.
5. **A new stop rule is on the page but not among the five choices,** so "按建议" would not say whether it was approved.

None of this needs a new run. All five are changes of text and tables.

*Checked 2026-12-20 on commit 44868262 by a session that wrote none of G177. Not fully blind: I wrote G174, G175 and G180, and my own G180 inventory (PR 360) repeats the same short card list, so finding 1 corrects me too.
Kinds of number below: "recorded" is read from saved files; "recomputed" is new arithmetic of mine on saved or training data; "simulated" is made-up data.*

## What would clear it

| # | change | file |
|---|---|---|
| C1 | Add IDEA-067, 068, 069, 070, 075, 083 and 084 and the themes etf-macro-vol-ts and trend-meta-ts (section 2). Say that IDEA-075 and IDEA-058 had positive real looks. Change "几张" | page table 3 and section 1; `inventory.md` B; `study.yaml` verdict |
| C2 | Show 2 of 23 with its range (90%: 2% to 25%), say it cannot be told from 10%, and stop using it as a pass line. Correct "十种" to nine, and say the 23 windows are five US stock factors | page section 1 row 2, section 4; `replacements.md` sections 1, 2 |
| C3 | Bring the sentences in section 6 up to DX156 | page, `replacements.md`, `overfitting.md`, PR body |
| C4 | Say that four saved reviews were re-read to 2025-03-25, and declare them as an input | page header; PR body; `study.yaml` |
| C5 | Make the red-flag rule a sixth choice, or say that "按建议" does not cover it | page sections 1 and 6 |
| C6 | Say that the formula interval makes the final-run check slightly easier on its low side | page table 2; `inventory.md` A2, A3 |

## 1. "No recorded verdict was decided by made-up or resampled data": true

**Counts, recorded.** The signal ledger holds 78 rows: 29 tests (2 PASS, 27 FAIL) and 49 looks. The trial ledger holds 5 reviews, none a final run.

**Where such data decides something, read from the code.**

| file and line | what | role | in G177? |
|---|---|---|---|
| `review/pipeline.py:960-997`, called at `:1759` | embargo check of a final run reads the bootstrap interval (`stats/sharpe_tests.py:126-170`); a miss turns PASS into REVISE | **decides**, never used | yes, A3 |
| `lead/prior.py` (tables at `:59-66`) | pass chance read from planted tables, against the 10% line | **decides** by the lead's hand | yes, A8 |
| `.claude/skills/spec-check/SKILL.md:92-103`, `signals/precheck.py` | a spec without a prior and power gets a hold, and a hold refuses the screen. A low number is only a note | needs the number, does not judge it | no |
| `lead/deliverables.py:346-364` | a card fails its check when "lead power" is missing, or is under 10% with no "could raise" line | **refuses a deliverable** | **no** |
| `lead/plan.py:58`, `lead/scoreboard.py:41-42` | "powered trials" are counted with that chance | team metric | **no** |
| `ml_deliverable/schema.py:529-570` | an ML control is marked pass or fail against a line; the value may come from shuffled or random data | marks a control | in part, A14 |
| `ml_deliverable/schema.py:477-515` | if shuffled draws are given, the noise band must be their median and 95% point | checks arithmetic only | in part, A14 |

**Where it is only shown:** the Sharpe interval in `review_pack.py:733` and `native/analyzers.py:117`; `review/diagnostics.py:45-91`; `signals/diagnostics/placebo.py:53,84`; `signals/diagnostics/family.py:58-85`, which `signals/screen.py:380` runs after the verdict.

**Where there is none:** `signals/screen.py:93-137`, `signals/condition.py`, `knowledge/shared/eda/predictive.py` and `gate.py`, and the review's PSR, DSR and minimum length. Both ledgers and the pool refuse simulated rows (`review/ledger.py:208`, `signals/ledger.py:156,177`, `pool/registry.py:134`).

G177's two claims on tuning also hold in the code: the sensitivity run scales top-level numbers only, and our DSR reads the trial count and length only. CPCV has no caller outside tests.

**Five recorded verdicts, from their saved files.**

| recorded verdict | what decided it | my recomputation |
|---|---|---|
| `duration_carry_ts_idea049`, time-series screen, **PASS** (2026-10-28) | BH p 0.0209 against 0.067; three baselines beaten; half-life | t 2.637 gives p 0.00418, as recorded |
| `cond_trend_gate_equity_rp`, conditional test, **PASS** (2026-10-24) | BH p 0.0270; improvement above zero | t 2.532 on 26 months gives p 0.00899, as recorded |
| `lt_reversal_country_idea062`, cross-sectional screen, **FAIL** (2026-11-18) | BH p 1.0; two baselines not beaten; half-life 0 | t −3.132 gives p 0.99913, as recorded |
| look IDEA-104 P7-1, ledger row 77 (2026-12-19) | t 1.031 | p 0.1512, as recorded |
| review `d8cba4eb`, **FORCED**, gates KILL (2026-11-04) | DSR 0.7073 under 0.95; minimum length 10,732 days against 4,921; out-of-sample ratio 0.48 under 0.5 | PSR 0.9885 and DSR 0.7073 from the formulas |

A sixth, `auction_cycle_ts_idea074_rs3` (FAIL, 2026-12-08), failed on baselines and half-life. Its placebo ran five seconds after the verdict. It is the one verdict read against gate values that were chosen with simulated markets, as the page says.

**Limit.** I opened four of the five reviews. The fifth (`a569ee6c`) has a ledger row but no run folder here.

## 2. Cards stopped by such numbers: the list is too short

G177 lists IDEA-071, 076, 077, 081, 058 and 061. My G180 text listed only 071, 076, 077 and 081. Both are short. From the cards, the EDA reports and the theme close memos:

| card | number that stopped it, and its source | real return read first? | in G177? |
|---|---|---|---|
| IDEA-071 | 0 of 20 made-up worlds | no | yes |
| IDEA-076, 077, 081 | 13%, 18.5%, 0% (resampled, effect planted) | no | yes |
| IDEA-061 | 0.059 and 0.125, planted tables; kept as a conditioner | no | yes |
| IDEA-058 | 0.059, planted table; waits for breadth | **yes, positive: IC +0.037, t 2.97** | yes, but the positive look is not mentioned |
| **IDEA-075** | **0.00, simulated markets; closed 2026-12-08** | **yes, positive: t 2.36, 2.86, 1.87** | **no** (only its priors, in A8) |
| **IDEA-083** | 0.099, adjusted by hand from the planted table's 0.245 | no; the line held the looks | **no** |
| **IDEA-084** | 0.175, planted table (7 of 40 histories) | no; the line held the look | **no** |
| **IDEA-069, 070** | 0.151 and 0.074, planted tables; EDA never run | no | **no** |
| **IDEA-067** | 0.175, planted table | no | **no** |
| **IDEA-068** | 0.189, planted table; parked | no | **no** |

**IDEA-075 is the one that matters most.** Its screen was never run, because a simulation said it could not pass. Part of that is a fact about our gates (a one-day premium fails the half-life gate), but it was measured on made-up returns.

**Partly, with other grounds beside it:** IDEA-064 (the part beyond momentum was read on real data, t 0.24), 065 (8 markets, 6 usable), 066 (two bear spells), 072, 073 and 084 (56% of its score is each industry's fixed level).
**Themes closed at triage on simulated chances:** etf-macro-vol-ts (Monte Carlo) and trend-meta-ts (synthetic paths). G177 has etf-pairs-rv (G36). multi-asset-ts also closed on a pass chance; I did not trace how it was computed.
**Not made-up, so rightly absent:** IDEA-085, 086 and 087. Their chances (0.194, 0.350, 0.104) come from the noncentral t formula.
**Also missing:** `2026-12-04_drawdown_leaders` (G53). Its one surviving candidate was "not confirmed" by shifted alarms (p 0.148). That is the open case of choice 3, used as a decision.

This reopens nothing (DX155). It changes the sentence "几张没看真实结果就停掉的卡片": eleven cards had no real return read, and two more were stopped after a positive one.

## 3. Inventory rows against my G180 rows

| G180 row | G177 | difference |
|---|---|---|
| R044 pass chance from planted tables | A8 | same; G177 lacks the card check, plan and scoreboard that read it |
| R081 four shown diagnostics | A9, A10, A11 | same |
| R084 real data only | page section 5 | DX156 not yet in it |
| R100 pipeline on noise and on a planted signal | A14, B8 | G177 names one study; the rule in `ml_research_process.md` covers every ML study |
| R101 shuffled labels | A14, B9 | same remark |
| R107 AUC on random prices | A14 | in its list of kinds, not named as a rule |
| R108 importance interval from resampled months | **missing** | a required field of the ML page format (DX79) |
| R121 final-run check | A3 | same |
| R127 Sharpe interval | A2 | same |
| R139 gate values tried on simulated markets | A6, A7 | same. Review set 2's drawdown rule also came from simulated books (`review/drawdown.py`) and is not named |
| R141 what follows the programme's stop is read from planted tests | **missing** | DX25 |
| R063 random gate with the same long and short share (DX98) | **missing** | I had not linked it to DX155 either |

**G177 has and G180 lacks:** White's reality check and the stationary bootstrap (A13), the sequential bootstrap (A14), the dashboard pages (A16), the study list B1 to B13, the nested parameters that were never moved, and the DSR variance point.

## 4. G127's 12.3%: reproduced; ranges fixed first

- **One run, 2026-12-20, simulated, decides nothing:** frozen seed 20261213, 2,000 histories, through G177's fast copy: **0.1230** documented and **0.1175** novel, 0.0475 and 0.0210 at 29 trials. Equal to the record. No market data was read. This run shows the fast copy agrees with the record; it did not go through the frozen `chances.py` itself.
- **What the 300 sets draw.** Fifteen assumptions, each uniform over its range, 400 histories per set: the share that holds, three premia, trend drift, half-life and own drift, tails, clustering, three correlations, crisis, crash, and regimes on or off.
- **Fixed before the run? Yes.** The ranges were committed 16:46 SGT. Three were widened at 16:51 by a rule already written in the plan, from 1993-2021 second moments. The run started 16:52:27 and was committed 17:21. The `follow` option came after and is labelled post hoc everywhere.

## 5. "2 of 23 windows after publication": the count is right, its use is not

- **Data.** Ken French daily SMB, HML, Mom, RMW and CMA to 2021-12-31, US stocks only. Nothing reserved is read: RES-001 and RES-002 hold the market return and the bill rate, not these factors. Stocks, the Treasury and commodities start in 1993. Nothing after 2021 enters.
- **Plan first? Yes.** Plan 16:58, code 17:03, run 17:25:30, results 17:25:59. Two remarks: the plan says none of part B's data had been read, but `measure.py` had read the 1993-2021 rows of stocks, Treasury and commodities eight minutes earlier, for second moments; and the publication years are "from memory" in the plan, which the page does not say.
- **My own recount, separate code:** 23 windows after publication, 2 at t of 2 or more on weekly returns. Both are value, in 1992-1996 and 2002-2006.

| returns used | passes of 23 | share |
|---|---|---|
| weekly, as planned | 2 | 9% |
| daily | 3 | 13% |
| monthly | 2 | 9% |

- **What it cannot carry.** If the true rate were 10%, 2 or fewer passes of 23 would happen 59% of the time. The 90% range is 2% to 25%, and wider still because the factors share years. The plan called this split "descriptive only". Option A turns it into a line at 10%, where it decides by one window.
- **"十种公开的溢价" is nine.** The Treasury is the tenth stream and is left out of the 81 (`POOLED_OUT`). Stocks and an equal-weight commodity basket are also not "published premia" in the usual sense.

## 6. The five choices and the two plans, against DX155, DX156 and the review on main

| choice | state |
|---|---|
| 1 the rule, code checks allowed | **code checks already decided** by DX156. What is left is signing the written rule |
| 2 what feeds the 10% line | **open**. Option A as written has the problem of section 5. B and C are consistent with DX155 |
| 3 shifted-signal placebos | **open**, consistent. The literature review found no paper for or against |
| 4 block splits of real history (CPCV, PBO) | **"counts as real data" already decided** by DX156. Only "shown, never a gate" is left |
| 5 neighbours on the holdout | **open**, consistent |

**Sentences now out of date**

- Page, section 1 row 1: "代码自检可以用假数据" as a proposal, with "一律禁止" as an option.
- Page, section 1 row 4: "把真实历史切块…算真实数据" as a question, with "不许用" as an option. Table 2, CPCV row: "第 4 件要定的事".
- Page, section 5: "要您在上面第 3 到 5 件点头", for block splits. "签之前，按 DX155 已经停用" should name DX156, which keeps code checks.
- Page, section 2: "G179，未合并". It is on main since c2e82c47.
- `replacements.md` section 1, last row: "allowed as a code check if the owner agrees".
- `overfitting.md` section 2: "**The owner rules**" and "*My reading*: it is a real split".
- PR 359 body: "a draft rule for the owner to sign (DX155)", and five choices that include the two above.

**One gap with DX156.** It calls CSCV and walk-forward the standard form of "parameter sensitivity in and out of sample". Page section 6 proposes walk-forward and leaves CSCV out.

**The red-flag rule is a sixth decision.** Section 6 says a flagged strategy "不许进最后一跑". That is a new gate, and gates are the owner's. It is not among the five, and the page says "全部同意，回“按建议”就行".

**The formula interval is not neutral.** On all four reviews its lower end is below the bootstrap's (by 0.02 to 0.05), so the final-run check would pass slightly weaker results. Small, but this is the only such number inside a gate, so the owner should see the direction.

**Plan 1, G127's prior by formula: not ready for a go.** It fits DX155. Two things are unsettled:
- It takes correlations from 1993-2021. There, stocks and Treasuries moved against each other (−0.23). The frozen prior assumed +0.3 for 1970-1992. The modern number makes the book look better diversified, so the chance comes out too high. The frozen assumption should be used, or both shown.
- Choice 2A then needs a "reference class" for a four-part book over 23 years. None is defined. Five-year windows of single factors are not one.

**Plan 2, the overfitting example on `rp_trend_book_v1`: consistent.** Real data to 2021-12-31, read before, 17 settings counted correctly, 70 splits counted correctly, sandbox and not a trial. It can go once the DX156 wording is fixed. Its flag should be shown as a trial of the rule, not as a rule in force.

**Agreement with the literature review.** The quoted 0.77 and 0.08 are right. The page leaves out the review's caution that the fake-market range was −0.46 to 0.83. The review's own point, that resampling a strategy's *realised* returns keeps cause and effect, matches the last row of table 1.

## 7. The page

| asked | result |
|---|---|
| Chinese, conclusion first | yes |
| simulated numbers labelled | yes, in every table and the appendix |
| when and how each number was made | yes, a table at the end |
| 符号说明 under each formula | yes, both formulas; the examples recompute (9.7%, 0.09, 44 years) |
| renders | yes; chart, tables and formulas correct at 1,024 px, no console error; chart and notation check passes |
| header "真实收益到 2021-12-31" | **wrong.** `closed_form.py` reads the daily returns of four saved reviews, to 2025-03-25, for skew and kurtosis. They are recorded runs, so no holdout is spent, but the sentence and `study.yaml` should say so |
| tables numbered in order | no: table 4 comes before tables 2 and 3; four tables have no number |

Numbers I compared with the result files and found equal: figure 1 and table 1, tables 3 and 6, the 0.05 of the intervals, and the 38% and 2.5% of section 2.

## Not checked

- The 300 worlds were not rerun, as asked. Their code and times were read.
- Inventory row B13, which G177 also left unread one by one.
- The papers behind `literature.md`.
