# Independent check of PR #357 (G178) and PR #356 (G176)

> **Note, 2026-12-21 ([G197](../../knowledge/studies/2026-12-19_eda_commodity-trend-carry/signoff_reread.md)).** The 1994-2011 numbers confirmed here use pysystemtrade data outside its sign-off.
> "Reproduces" means that the arithmetic and the code are right, not that the data were inside the sign-off; this check did not test that.
> The checks of the plan's date and of the text do not rest on that data. No number below was changed.

<!-- 2026-12-20: created by researcher session rf-team-g160-bond-state (lead goal G182). Nothing in either PR was changed.
Numbers and the item-by-item results are in the json of the same name; the formula tests are in 2026-12-20_g182_closed_form.py. -->

| PR | verdict | in one line |
|---|---|---|
| **#357, G178** (IDEA-105 against holding less) | **hold** at 0e8c2849; its later text (3b28d40e) was not re-checked here | Every number reproduces, and the verdict survives on real data with formula errors. The text must change in five places; no number must. |
| **#356, G176** (a rule to confirm a hedge) | **hold**, re-checked at f7ab2b7b | Every item of section 7 is cleared and every number reproduces. The rewrite brings four new text points (section 10); no number must change. |

Checked at 0e8c2849 (#357) and 0677e0fa (#356; again at f7ab2b7b, section 10), under DX155 and DX156: nothing made up or resampled may carry a conclusion.

**What clears #357**

1. Put the formula result beside every p-value that decides something (section 3 has them). Mark the resampled p-values, the "share of draws"
   column and the 1,000 shifted signals "not a basis for a decision". Say that **condition (b) of the plan has no real-data support yet**.
2. Change the headline "结论：不是对冲" to "没有看到对冲的形状". The data cannot tell a small protective effect from none.
3. Label 2011–2021 "事后，不参加判定" inside the conclusion box too, and take the "0.00%" sentence out of "这意味着".
4. Correct "G176's result holds for a large short, not for holding less LO". That is true for 1994–2011 only. In 2011–2021, bills in place
   of LO pass the old rule easily (+2.38% a month, t 4.3).
5. Report the post hoc row that was computed and left out: in the base book's own losing months of 2011–2021, TC lost 0.52% a month.

**What clears #356 now:** the four text points in section 10. The labels and cuts of section 7 are done.

**The numbers here**

| what | kind | made on | data |
|---|---|---|---|
| rerun of G178's three scripts, and of the version before the fix | rerun, in separate checkouts | 2026-12-20 19:31–19:33 | pysystemtrade 1993-01..2011-05; CME 2010-06..2021-12 |
| t-statistics by formula | new computation on G178's saved series | 2026-12-20 | 1994-03..2011-05; 2011-08..2021-12 apart, post hoc |
| G176's tables | read, not rerun | 2026-12-20 16:16 | simulated |
| section 10: curvature of IDEA-103 and IDEA-100, book table by half | recomputed with my own code (2026-12-20_g182_recheck_356.py), post hoc | 2026-12-20 20:20 | saved training returns, 1993-01..2021-12 |

Nothing from a reserved window, nothing after 2021-12-31, no trial and no look.

# PR #357, G178

## 1. Plan before data: ok

| time | commit | what |
|---|---|---|
| 16:51:42 | d36b702f | plan: conditions (a) to (d), the four verdicts and their lines |
| 16:53:14 | 830d6210 | script |
| 16:55:22 | none | first run ends (its own log) |
| 17:10:19 | 0e8c2849 | first commit with results |

All four verdicts and every line were fixed in the plan, and the plan file has not changed since. The first run's own output was never
committed; I reproduced it from 830d6210 (item 5).

## 2. Rerun: every cell matches

- `less_exposure.json`: 792 values, one differs, the run time. `less_exposure_posthoc.json`: 139 values, none differs.
- The daily series and the 1,000 shifted books are identical byte for byte.
- `less_exposure.md`: all 111 numbers in its tables agree with the json at the digits shown.
- `less_exposure.html`: rebuilt by its own script, identical except the run time printed in two places.

## 3. What is real, what is resampled, and does the verdict stand?

| read directly from real data: may carry a conclusion | resampled or shifted: may not |
|---|---|
| means by window and by kind of month | every p-value in tables 1, 3 and 8, and their 90% intervals |
| betas and their t-statistics (already by formula) | "重抽里 TC 版两样都更好" in table 9 (88%, 94%, 100%) |
| the two baselines, as values | table 7 and chart 3: 1,000 shifted signals |
| quintiles and their standard errors | condition (b) as a whole |
| Sharpe, drawdown, Calmar, alone and in the book | |

**The same tests by formula.** The standard error allows for months that move together (Newey-West, 5 lags) and for the size of the
beta match being an estimate. *In plain words:* the gain divided by how much it would wobble by chance; above about 1.3 is 10% one-sided.

| TC minus the baseline, % a month | value | t | p by formula | p on the page |
|---|---|---|---|---|
| down months, beta-matched, full | +1.66 | 2.58 | 0.005 | 0.005 |
| the same without 2008 | +1.42 | 2.37 | 0.009 | 0.0075 |
| the same, 1994–2005 | +2.70 | 1.81 | 0.035 | 0.073 |
| down months, bills, full | +1.42 | 3.82 | <0.001 | <0.001 |
| the same without 2008 | +1.26 | 3.32 | <0.001 | <0.001 |
| **extra in down months, beta-matched** | +0.28 | 0.98 | 0.16 | 0.14 |
| extra in down months, bills | +0.55 | 1.76 | 0.039 | 0.043 |
| curvature, beta-matched | 0.14 | 0.38 | 0.35 | 0.38 |

With 3 or 11 lags no condition changes. On 1994–2005 the match itself is weak (LO's beta has t 1.4), so I would not lean on that row.

| condition | real numbers alone | with the formula |
|---|---|---|
| (a) beats both baselines | all positive, in both halves of the window too | **met** |
| (b) not luck of the recipe | **cannot be read without shifted signals** | no replacement yet |
| (c) better base book | drawdown −9.1% against −14.6% (bills) and −33.9% (short LO); Calmar 1.49 against 0.62 and 0.10 | no test: one history |
| (d) protective shape | signs positive, but the worst fifth (+1.40%) is below the second (+1.89%) | **not met** |

**So the verdict stands, in a weaker form:** on 1994–2011 TC beat holding less, mostly by earning more in every month (+1.38 of the 1.66
points, t 3.07), and no protective shape was seen.

Three limits belong next to it:

- **"Not seen" is not "absent".** The 90% interval of the extra is −0.19% to +0.75% a month. A true extra of 0.37% would be found only half
  the time.
- **What is lost with the shifted signals:** "the trend timing is real", "a third of the gain needs no trend", "the protective part is
  ordinary". A real-data replacement exists and was not run: hold each market at TC's own average position and see what timing adds.
- **The size −0.61 is loose** (standard error 0.43). With the 60/40 scaled to 10% volatility it is −0.42; the gain stays at +1.61%.

Year by year, TC beat the beta-matched baseline in the down months of 12 of 16 years, and bills in 14. Both of the last two years, 2009 and
2010, were losses.

## 4. The post hoc window: outside the sums, not outside the conclusion

- **Not in the verdict's computation.** It sits in a separate script, run after the first result. Table 1, the notes and table 10 say so.
- **Not labelled** in the conclusion box (bullets 2 and 3, and "这意味着"), in section 6 ("同一个 TC 在 2011–2021 年平均收益是零"), in the bullets
  under the verdict in `less_exposure.md`, in the "What it corrects" line of card IDEA-105, and in the note added to G174's page.
- **It reads nothing reserved.** Pysystemtrade is cut at 2011-05-31 inside the query and starts in 1993, so RES-001 and RES-004 are not
  touched. The later window is CME and ends 2021-12-31.
- **One computed row is missing from both texts:** down months of R1, the base book, 56 of 125. TC −0.52% a month against bills, p 0.90 (resampled).
  For a card that may enter that book, this is the more relevant row.

## 5. The first-run error: the fix is what it says

I ran the version before the fix. Against the committed output 54 of 792 values differ: 52 in the base-book table, the new month count and the
run time. Shares of draws rose from about 25% to 85–100%; Calmar rose by at most 0.035. No condition and no other number moved.

## 6. The page: ok in form

Chinese, conclusion first, numbers dated and typed in table 10. With a network the 21 formulas draw without error, all four charts draw, and the
符号说明 table has a real example for every symbol that needs one. The chart, notation, registry and lineage checks pass.

Two small things, not conditions: table 1 prints "−0.00%", and `less_exposure.md` says 0.74 points where the page says 0.73 (the value is 0.735).

# PR #356, G176

## 7. The recommendation stands without the simulations

**By argument.** The old rule picks the months in which the 60/40 mix lost money (wording corrected 2026-12-28), then asks whether the position gained. Anything short stocks gains in
those months by construction. Only a comparison with the same beta removes that.

**By real data** (1994–2011, G178 and section 9):

- A plain short of the 60/40 gains 2.30% in the down months, t 8.1, and loses 0.45% a month overall. So the old rule's flaw needs no simulation.
- The comparison works on training data. It changed how IDEA-105 is read.

**Three things the page should add:**

- **"比不过" has no definition.** Proposal: on real training data, higher mean, shallower drawdown and higher Calmar, each shown with its formula
  error, as information and not as a gate.
- **Passing is not confirmation.** TC passes on 1994–2011 and only ties with bills on 2011–2021. Show each data vendor's window separately.
- **The exact comparison has not been run in the book.** G178 ran bills and a short of LO. Against a short of 0.16 of the 60/40 it compared the
  sleeve only (+1.07% a month in down months, t 3.7).

**Sentences to label "模拟，不作依据" or to drop** (line numbers of the page):

| line | what it says | do |
|---|---|---|
| 9 | IDEA-105 falls from 6% to 1.2%; the fake short passes 3.9% | drop from the conclusion |
| 11 | "三张卡都没有这种形状" | reword: "没有看到" |
| 13 | short stocks pass 99.9% | replace by the real t 8.1 above |
| 15, 17 | the chart and how to read it | label, also inside the picture |
| 25 to 27 | 2% false passes; 70% of 300 resampled paths | step 3 cannot be used as written under DX155 |
| 34 | "统计在我们有的年数里给不出答案" | keep, and point to the formula table (line 88) |
| 38 to 49 | section 2, all numbers | label the section |
| 53 to 77 | section 3, all numbers | label the section |
| 94, from "把上限换成 5% 以后" | 1.5 / 2.4 / 3.4% | label |
| 96, last sentence; 98 | drawdown 2 to 4% deeper; 1.4 / 4.2 / 7.8% | label |
| 102 to 113 | 96% against 6 to 7%; the alternative rule | label |
| 122, 124 | "约 24%", "49.7%" | drop |
| 152, last part | how 70% was chosen | label |
| 178, 179 | 6 to 8% false passes; hardest fake | label |
| 194 | 21.3% against 17.3% | label |

**These can stay:** the question to the owner, the three definitions, the 2% arithmetic (lines 142 to 146), the literature, and the cost table in
section 4. That table is a formula with an assumed 10% volatility, not a simulation, and it alone supports "费用看不清": 41 years for an even chance.

The tracker entry and the PR text repeat the pass rates and need the same label.

## 8. Order of work: as claimed

f53907d6 at 16:06:22 (rule and script), output made 16:16:21, 5067f7cd at 16:17:09 (the json only), 0677e0fa at 16:19:56 (page, chart, tracker).
The script and the json have not changed since. I did not rerun the simulation, because it decides nothing now.

## 9. The two statements on short stocks agree

They use different yardsticks. **G176 compares the fake hedge with cash, G178 compares it with LO.** Against cash, size does not matter: a short of 0.16
and one of 1.07 both have t 8.1 in the down months, because those months were picked for falling. That is G176's "almost every time", and real data
confirm it. In G178 the fake replaces LO, so it must also make up for LO, which *earned* 0.27% a month in those months, and cover LO's noise. A short of 0.16
gains too little (+0.08%, t 0.2); a short of 1.07 gains enough (+2.03%, t 3.0). By the formula the line is crossed at about half the 60/40. Bills and half
of LO fail there for the same reason: in 1994–2011 LO made money in the down months. **That is luck of the window, not a strength of the rule.** In
2011–2021 LO lost 2.38% a month in them, and bills pass (t 4.3, post hoc). So the rule stops neither shorts nor, in some years, simply holding less.

## 10. Re-check of #356 at f7ab2b7b (2026-12-20 evening): hold, four text points

**Section 7, item by item: all cleared.**

| item | now | result |
|---|---|---|
| simulated sentences, every place listed | gone from the body; what is left sits in the appendix headed "模拟，不作依据", each column labelled too | clear |
| the picture | redrawn from real returns, says so inside the picture | clear |
| conclusion argues from the real short (t 8.1, −0.45% a month) | yes, lines 11 and 28 | clear |
| "比不过" defined on real data | yes, section 2 of the page | clear, but see points 1 and 2 |
| passing is not confirmation | yes, lines 20, 65 to 86, 106 | clear |
| step 3's 70% unusable | said in the appendix; the rule is withdrawn | clear |
| tracker entry and PR text | no simulated number in either | clear |
| the exact comparison not run | said in line 20, section 4, the json and the tracker; no file of the PR holds a result for it | clear |

**The numbers hold.** The page's script rerun gives the same json, byte for byte. 200 values shared with section 3 and the post hoc window here agree. The
book table by half agrees in all 18 cells with my own code.

**The new read on IDEA-103 and IDEA-100.** Both t-values reproduce: −1.42 and −0.48.

| | IDEA-103 | IDEA-100 |
|---|---|---|
| returns | overlay A minus the plain 60/40, G157's saved series | V0, the unscaled hedged pair, G169's saved series |
| months | 348, 1993-01..2021-12 | 221, 2003-08..2021-12 |
| curvature, t | −0.053, **−1.42** | −0.061, **−0.48** |
| t with 3 and 11 lags | −1.36, −1.63 | −0.41, −0.52 |
| other cuts | 1993–2006 −1.41; 2007–2021 −0.58 | 2008-05..2021 (its own sample) −0.67 |
| plan before data | **none: script and result came in one commit** | **the same** |

Nothing after 2021-12-31 is in either file. The IDEA-103 file starts in 1963, so it holds RES-001 and RES-002 years; the script drops those rows as text
before a number is parsed, and the first month used is 1993-01. No other reservation covers these series.

**What still holds it, text only:**

1. **The definition's after-the-fact origin is stated once, at line 63, and not where it is used.** Missing at the owner's question (36 to 38), at the
   plan's "一字不改" (100), in the tracker entry and in the PR text. The question should also say that a yes adopts this definition as the line for
   entering the base book: max drawdown and Calmar, no margin, no error bar, every vendor window. It stays a proposal until the owner says so.
2. **The page contradicts itself on 2011–2021.** The picture and line 172 say those years join no judgement. The definition (51) and the plan (104, 106) let them decide:
   one failed window keeps the card out. Pick one. My advice: let them count and say why. The years gave the idea, so a pass
   there is weak, while a failure there is telling.
3. **"比得过" is used for a comparison that was not the defined one.** Line 76 says the first window "比得过", but that is against bills and scaled LO, on
   means. Say "比现金和缩放的 LO 好". In the same way the label should always carry its second half, "不是少拿股票，仍未确认" (line 106 has it,
   line 86 does not).
4. **Post hoc labels.** Mark the IDEA-103 and IDEA-100 rows (138, 139) and the R1 sentence (76) "事后"; section 8 of the page should say that these had no plan.
   In section 9 the 1991 paper's abstract says it uses simulated market timers, so line 181 cannot support section 6 without that remark.

**"Confirmed" elsewhere: not found.** In #356's checkout, neither the tracker nor cards IDEA-100, 103 and 105 call a hedge confirmed; IDEA-105 says "unconfirmed".

Worth knowing, not a condition:

- **The comparison is nearly empty for a hedge with a small beta.** IDEA-105's beta is −0.16 and IDEA-103's −0.03, so "the same book with less stock" is
  almost the book with bills. Passing then says the sleeve earned something in years already seen, not that it protected. The page expects this (line 104).
- Line 15's "大约要 41 年" is for an even chance; 80% needs 113 years.

# Follow-ups, not part of either verdict

- Both PRs conflict with `main` in `STRATEGY_TRACKER.md` only; both sides are new entries, so keep both.
- CI is green on both.
