<!-- 2026-12-20: RF-TEAM G181, researcher session spare-4 (lead goal). An independent check of G177 (PR 359, first head 44868262, re-check 1c18397f; PR 363 at 06c69b05). It changes nothing in G177's files. -->
# Independent check of G177: hold, on two new text points

**Verdict on PR 359 at `1c18397f`: hold.** All six items of the first check are cleared. Reading the new choices closely gave two more points, both text only:

- **N1. Choice 1 understates what it loosens.** The page says "a bit looser than today", from one card (5.8% to 9.7%). On IDEA-075 the same rule can read up to 38% where the old number was 0.00.
- **N2. The red-flag choice does not say which lines it approves,** nor when the second decision comes.

**Verdict on PR 363 (the overfitting example): hold, on one conclusion.** Every number reproduces and the method is clean. "The drop is the years, not the tuning" says more than the table can.

*Re-check 2026-12-20, same session as the first check, so not a fresh pair of eyes. Nothing in G177's files changed. No trial, no look, no return after 2021 read.*

## A. The six items

| # | now | evidence |
|---|---|---|
| C1 | **clear** | Table 6 and `inventory.md` C list 13 cards: my seven, plus 071, 076, 077, 081 (named in G180) and 058, 061 (named in G177's first version). Themes etf-macro-vol-ts, trend-meta-ts and etf-pairs-rv are named. Every number in the table was found on its card |
| C2 | **clear** | 2 of 23 is shown with 2% to 25%, as background and not a line; nine streams; five US stock factors. `recount.py` rerun: 2 weekly, 3 daily, 2 monthly, the same as my own recount |
| C3 | **clear** | What DX156 decided is no longer asked, on the page, in both notes and in the PR body |
| C4 | **clear** | Page header, table 11, PR body and `study.yaml` give 2025-03-25 |
| C5 | **clear as asked** | The flag is choice 4 of its own. Whether the choice is clear: N2 |
| C6 | **clear** | Page table 1 row 2 and table 4, `inventory.md` A2 and A3: low end 0.02 to 0.05 lower, so slightly easier |

**The two cards with positive real looks, read from the cards, the EDA report and the ledger:**
- **IDEA-075:** looks on 2026-12-07, t 2.36, 2.86 and 1.87 (rows 35 to 37). Lead decision "spec" the same day, then "close" on 2026-12-08 on a simulated 0.00. The page is right.
- **IDEA-058:** looks on 2026-12-11, t 2.97 (corrected to 1.91 on 2026-12-22, not significant), 1.32 and 1.71 (rows 49 to 51), all positive. Held for breadth on 2026-12-12, at 0.059. The page shows only the 2.97; the 1.32 is the look *beyond carry and momentum*.
- The other eleven have no row in the ledger.

*Small, not a condition:* table 6 gives IDEA-069 as 0.151, which is above the 10% line. The card closed it at about 0.04, under the screen's actual rule.

## B. N1: choice 1, what feeds the 10% line

**Is it put as a choice?** Yes. It has options, a cost, and nothing in the files treats A as in force. But the page also says one "按建议" answers all five, so that one word would loosen the pre-trial line.

**Is the cost right?** No. "Slightly looser" comes from one card. How much looser depends on which checks the writer says have no formula:

| card | old number, all checks | formula, significance check only |
|---|---|---|
| IDEA-105 | 5.8% | 9.7% at most |
| IDEA-075 | 0.00 | **38% at most** |

*Where 38% comes from (my arithmetic, real looks only):* the prior effect is 0.04 daily standard deviations. The real look read 0.07 with t 2.36, so one standard error is 0.030. The prior is 1.35 standard errors, and $\Phi(1.35-1.645) = 0.38$.
At a threshold of t = 2 it is 26%.
*In plain words:* the effect is easy enough to see, but trading costs eat it. A rule that looks only at "can we see it" says go.

Costs do have a formula here. The EDA's break-even cost is 2.4 bp a side for the median equity ETF; the measured median cost of the spec's ETFs is 4.83 bp. So the rule can be kept tight if it names what must be counted.

**To clear N1:**
1. Replace "a bit looser" with both cards, and say the size depends on which checks are left out.
2. Say which checks must always be in the number. I suggest significance and the return after costs. A check may be left out only by name.
3. Say what happens at "not stopped": may the trial then run, and on whose word?
4. Say what holds until the owner answers. The old tables may not feed a new decision (DX155), so no new prior can be given.
5. Take choice 1 out of the one-word answer, or say beside "按建议" that it loosens the line.

## C. N2: choice 4, the red flag

| answer | what is clear | what is not |
|---|---|---|
| show first (recommended) | the review writes lit or not lit, the lead answers in writing, nothing is blocked | "after enough cases" has no number, and nobody is named to bring it back |
| block now | lit means no final run | how a strategy gets out: `overfitting.md` first said "until it is simpler", the page says nothing |
| both | it is a new gate | **which lines.** Table 9 has two. PR 363 changes the page to advise dropping the second and adding half and double to the first, but leaves table 9 as it was |

Nor does it say that no tool can do this today: the review does not move the nested lookbacks, and the trend code refuses other speeds. Until that is built, either answer changes nothing in a review.

**To clear N2:** one sentence each for the lines approved, the number of cases (or a date), the way out under "block", and "starts when the tool exists".

## D. PR 363: the overfitting example on `rp_trend_book_v1`

Head `06c69b05`. Plan, script, page and numbers read; the script rerun with its outputs restored afterwards.

| question | answer |
|---|---|
| Plan before the first number? | **Yes, by commit times.** Plan 19:56:28, amendment and script 19:57:45, first run 19:58:03. The amendment says an earlier start failed before any return; git cannot show that. The script as committed before the run gives the same numbers as the final one, which only adds a correlation and the holdings file |
| Train period only? | **Yes.** Returns 2005-10-03 to 2021-12-31, asserted in the script. The recorded weights file runs to 2025-03 and is cut at 2021 after loading; it holds weights, not returns |
| Real splits only? | **Yes.** No random draw in the script. CSCV takes all 70 halves in order |
| Reserved data? | **None.** ETFs of 2004 to 2021 are in none of the four reservations |
| The 17 settings? | **Reproduced exactly:** 0.521 (lookbacks halved) to 0.659 (doubled), chosen 0.608. Three of them recomputed from the saved daily returns with my own code: same. Recorded weights: largest difference 7e-14 |
| Trial? | No. Train sandbox (DX136), logged. The recorded verdict stands |

**Does "all 17 fall in the second half, so the drop is the years, not the tuning" follow? Only half of it.**
- *Follows:* these numbers were not tuned to the first half in a way that explains the drop. All 17 fall, by 0.19 to 0.46.
- *Does not follow: "it is the years".* The 17 are almost one book: daily correlation with the chosen one is 0.971 or more. One book falls once, 17 near-copies fall together whatever the cause. If the 18 ETFs,
  the five sleeves or the gate had been fitted to the early years, the table would look the same. The page says this itself in section 5, but the conclusion drops it.
- *The drop may be nothing.* 0.76 to 0.44 is 0.32. With eight years in each half one standard error is 0.50, so the drop is 0.6 standard errors.
- *Some of it does move with the setting.* Doubled lookbacks led halved ones by 0.27 in the first half and by 0.00 in the second. The lead of the best early setting did not last.

**Say instead:** "All 17 fall together, so these numbers do not explain the drop. Years, luck or the book's design: this table cannot tell them apart." It stands on the page (section 1), in `overfitting.md` section 6, `study.yaml` and the tracker entry.

**Post hoc.** All four changes to the proposed check came after the result, and the files say so: add half and double, drop the 2 SE flag, show the later ranking only, keep our DSR. They are proposals. Three things to add:
- The revised check has not been run in full even on this book: half and double were tried on the trend lookbacks only, not on `vol_window` and `cov_window`.
- By the plan's own rule the surface is **not** flat ("EWMAC only" is 2.2 SE away). The page says so; the PR body still calls it flat.
- No event study of the three worst stretches, which the repo asks of every re-read of a book. Whether a sandbox example needs one is the lead's call.

## Not checked in this round

The unit suite (no shared code changed), the 300 simulated worlds, inventory row B13, the publication years, whether the plan commits were pushed before the run.

---

# First check, on `44868262` (kept as written; its six items are now cleared)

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
| IDEA-058 | 0.059, planted table; waits for breadth | **yes, positive: IC +0.037, t 2.97** (corrected to 1.91 on 2026-12-22) | yes, but the positive look is not mentioned |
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
