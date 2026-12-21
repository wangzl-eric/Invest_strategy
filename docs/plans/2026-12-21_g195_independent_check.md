# G195: independent check of PR #376 (the gate before a trial becomes qualitative, DX165)

<!-- 2026-12-21: written by the researcher session of G195. Checked head f18b0cb7, base 67456a84. Nothing in the author's branch was edited; no backtest, no trial, no new market data read. -->

## Current verdict, at 34ba39e3 (2026-12-21)

**Cleared. Both holds and the three text points are fixed; nothing is left for the author.** The commit changes three text files and no code. The owner's word is still needed, and green CI:
the run on 4f9da07d was cancelled by this push, and the one on 34ba39e3 had not finished when this was written.

| Point | Now |
|---|---|
| IDEA-061, table 4 | Names the history in hand, says its fit is not checked and that no live source exists, and no longer points to buying data. The count of 27 is credited to this check |
| The clause's origin | "The team also wrote", and the owner's quoted words do not contain it. Agrees with the DX136 record |
| Table 7 | The real advantage of "restore" and the real drawback of "middle" are there. The reason given for distrusting the number agrees with the DX165 record |

**The two limits the author added are right.** The sign-off of 2026-12-12 allows weekly and monthly returns only, and only before 2010-06 (data ledger). RES-001 reserves every commodity in these files
to 1992-12-31. Together they leave about 17 years for IDEA-061, 1993-01 to 2010-05.

## 0. Re-check of 4f9da07d (2026-12-21)

*Superseded by the verdict above; kept as the record.*

**H2 is cleared. H1 is cleared except for one sentence about IDEA-061's data. The new section 4 needs one false sentence and two one-sided cells fixed. Still on hold, for text only.**
Only these points and CI were re-read; sections 1 to 7 below describe f18b0cb7.

**H2, cleared.** Run on the new head:

| Case | Result |
|---|---|
| yes or no with nothing after it, a dot, `ok`, or a row of dashes | refused |
| `no` with a reason, marked hold / marked ok | hold / refused |
| yes with a reason after it | clear |
| schema 1 or 2 dated 2026-12-21 00:00 SGT or later, with no date, or with an unreadable one | refused |
| the same file dated one second earlier | still clears |
| the five recorded pre-checks | all five still clear |

Two limits, neither a hold. The rule counts ten letters, so a short Chinese reason is refused ("套保的人必须锁价" has eight) and must be written longer; empty
words pass ("see above for it"). And the date is the one written in the file. The independent checker still has to judge the reason.

**H1, the cards.** Eight cards, three strong marked as the author's own view, 075's half-life line and the end of 058's CME prices agree with the cards.
IDEA-067's two missing pieces do too. One sentence does not hold:

- **IDEA-061, table 4:** "only 20 CME commodities and a few shorter ICE ones", and then whether to buy data is the owner's choice. The lake also holds pysystemtrade, signed off
  WARN on 2026-12-12 (DX120). Counting names and first dates only, no price: **27 different commodity contracts start by the end of 1990**, micro and mini copies left out (17
  agricultural, 4 metals, 6 energy; cocoa and sugar each count twice, for New York and London), all ending 2024-03-29. IDEA-105's EDA already used 19 of them.
  The card's blocker was written before that source was read for research. My first check repeated it and was wrong on this point too.
- What clears it: say that a free, signed-off history to March 2024 is in hand, that its fit for this card (coverage, link to the COT reports) is not checked, and that a live source is missing. Not
  that data must be bought. Whether 061 then belongs in table 3 is for the lead.

**Section 4, is each choice stated fairly?** Nearly. The question is clear, it says what the PR does today, the recommendation is marked, and the fixed parts (one frozen design,
one run) stand outside the choice. Three things tilt it:

| Where | What is off | Suggested |
|---|---|---|
| "Restore", its advantage: agrees with the words of 13 December | The decision record states the clause as the **effect** the team wrote down; the owner's words quoted there do not contain it | "Agrees with the rule as written down on 13 December" |
| "Restore", the same cell | Its real advantage is missing: only a size-of-effect comparison says whether the years could show an effect of the expected size. DX161's formula needs no made-up market | Add it, beside the drawback that DX165 rejected such a number |
| "Middle", its drawback: one more line | The real one is missing: a count of months and cases says nothing about how many are enough, so someone still has to judge | Add it |

None of this changes my reading that the middle choice is reasonable.

**CI on 4f9da07d:** lint passes; both unit-test jobs (Python 3.10 and 3.12) were still running when this was written. The author reports 3,329 passed locally.
I ran the two test files nearest the change (39 passed) and the charter check (passes), not the full suite again.

## 1. Verdict on f18b0cb7

**Hold on two small points. The gate itself is sound: no other gate is loosened and nothing recorded moved.**

| | Point | What clears it |
|---|---|---|
| H1 | The owner page says ten cards stopped *only* on the number. For IDEA-061 and IDEA-067 the card also names data that a screen still needs, and for IDEA-075 and IDEA-058 a known obstacle is left out (section 5). The owner will pick what to reopen from this table | Correct table 3 and the count in its conclusion |
| H2 | A bare `Economically supported: yes` clears the pre-check, with no reason given. The refusal text, the skill and the charter all ask for the reason (section 3) | Refuse an answer with nothing after it, with a test |

The owner also has one clause to confirm (section 4). If PR #368 merges too, three more edits are needed (section 6).

## 2. Nothing else is loosened

The files that hold the other gates are byte for byte those of main: the screen, the condition test, the evaluation, the EDA gate, the review, the audit and every config file.

| Gate | Where it refuses | Test |
|---|---|---|
| Thesis (DX16) | `signals screen` / `condition`, `review run` | `test_a_recorded_screen_refuses_a_spec_without_a_thesis`, `test_review_refuses_a_manifest_without_a_thesis` |
| EDA before a screen (DX42) | pre-check item 7; the screen refuses on its hold | `test_gate_holds_without_eda_line`, `test_the_other_gates_before_a_trial_are_where_they_were` |
| Honest trial count | another `n_trials` voids the clear; the ledger pads to the declared count | `test_edits_outside_the_hash_still_need_a_new_check`, `test_bh_counts_distinct_specs_once_and_pads_declared_trials` |
| Family bar, 0.067 | config, read by the screen | `test_the_other_gates_before_a_trial_are_where_they_were` pins the value |
| Weekly trial budget | `lead next` skips trial goals; the screen itself does not count, before or after | `test_next_goal_skips_trials_once_the_cap_is_used`, `test_trial_cap_outside_one_to_five` |
| Independent pre-check (DX29) | screen and condition | `test_recorded_screen_without_a_precheck_is_refused`, `test_recorded_screen_on_hold_is_refused`, `test_clear_for_another_spec_hash_is_refused`, `test_recorded_condition_needs_a_clear_precheck` |
| Embargo | screen, condition, review | `test_clock_inside_embargo_is_refused`, `test_embargo_and_missing_inputs`, `test_non_final_run_is_blind_to_embargo_window` |
| Universe | review verdict and promotion | `test_non_tradable_universe`, `test_promote_blocked_for_non_tradable`. **A screen has no universe check on main**; PR #368 adds it |

Two things did go with the number, by design. The card check no longer asks for an expected effect *with its source*; nothing else asks for it. The clause "unless the owner names the goal" left SP-1, and with it the part of open question O10 that SP-1 carried. `docs/plans/2026-12-20_methodology_reading.md` still lists SP-1 under O10.

## 3. The new item and the old files

**Recorded state, recomputed with my own script on both trees:** 32 spec hashes with their trial counts, 4 manifests, 5 pre-checks (status, holds, file hash, "clears now") and 9 `prior.json` are identical. The author's own comparison, run against the live ledger, is identical too: 78 rows. The retired table reader gives the same 1,128 values on both trees.

**Old files.** `require_clear` reads status, spec hash, trial count and file hash. `load_precheck` holds a file to the list of its own schema. So the five recorded files (one schema 1, four schema 2) still clear their specs. Two of them belong to specs with no ledger row (`auction_cycle_ts_idea074`, `macro_announcement_ts_idea075`). Both declare screen rule set 2, and a new trial must declare set 3, so neither clear can be spent. The author's claim holds.

**New files.** `precheck write` always writes schema 3, which needs `economic_case` and refuses the old item.

| What the checker writes in `economic_case` | Result |
|---|---|
| nothing, or no answer line | refused |
| `no`, marked ok or note | refused |
| `no`, marked hold | hold |
| both yes and no | refused |
| `Economically supported: yes` and nothing else | **clear** |
| `yes, the market is inefficient` | **clear** |
| "The chain is not written and nobody is named as payer. Economically supported: yes" | **clear** |

How to read it: the last three rows are the question. No code can judge an economic argument, and the owner page says so. The bare `yes` is different: the code can see that the reason is missing (H2). The other two rest on the independent checker, whose instructions do make a missing chain or an unfalsifiable story a hold.

**Advice, not a hold.** A file edited by hand to say schema 2 still clears today without `economic_case` (schema 1, without the EDA item as well: that was so before). Refusing an older schema when `checked_at` is after the merge would close both.

## 4. The DX136 clause: what went

| File | Text on main | Text in PR #376 |
|---|---|---|
| `RESEARCH_PHILOSOPHY.md` 3a, step 3 | "one design is frozen and committed, its power on the untouched years (from 2022-01-01) is written down, and it is run there once" | "one design is frozen and committed, and it is run once on the untouched years (from 2022-01-01)" |
| `METHODOLOGY.md` GL-10 | "one frozen design, its chance to pass written first, one run" | "one frozen design, one run" |
| `METHODOLOGY.md` GL-10, example | IDEA-105's holdout stayed closed, its chance to pass put at 5.8%, itself from resampled months | the design is written and not run, so those years stay closed for that card |

**No check went.** No code ever read this clause; the first charter inventory lists it as "note only" (R083). One frozen design, one run, and once per family all stay.

**For the owner to confirm or restore.** The philosophy calls that run "the trial", so DX165 can be read to cover it. But the clause did a second job: the untouched years can be spent once, and it made the writer say whether they could answer at all. A version without a pass chance would keep that job: *write down how many months and how many separate cases the untouched years hold.* IDEA-099 shows the use: one easing cycle since 2022. The team manual outside the repo still carries the old clause.

## 5. The owner page

**Every number in table 3 agrees with its card.** The reading of strong, thin or none is labelled as the author's own, above the table and in the conclusion. It does not follow the card's own score everywhere: IDEA-068 scores 4 of 5 for its rationale, as 067 and 075 do, and is called thin.

| Card | Only the number? | What the card says |
|---|---|---|
| 057, 069, 070 | yes | closed at triage on the chance; nothing else named |
| 071 | yes | closed on simulated worlds; the cost argument comes from the same worlds. The page says so |
| 105 | yes | not run at 5.8%. The page names the missing step, a rule by formula |
| 068 | nearly | also waits on the baseline rule (PP-049). The page says so, but lists IDEA-072, which waits on the same kind of question, among the cards with another reason |
| 058 | nearly | held for more markets, whose only purpose is the number. **Left out:** its CME prices stop in October 2026 and have no live source |
| 075 | yes, by the record | **Left out:** the screen's half-life gate. The spec's own note says a one-day premium rarely passes it (11% to 36% of simulated paths), and that gate did not move. "实测每年约 1.25%" is measured cost times a turnover read from simulated paths |
| 061 | **no** | low breadth was the reason for the decision, but the card tests later *only if* a dataset of 25 or more commodities is bought, and that blocker still stands |
| 067 | closed on it, but **not only it now** | a screen needs, in this order, held-contract returns for some roots, a verified free live source, and then the chance. The first two still stand |

**The five with another reason are confirmed from the cards:** 076 (one link of three holds), 077 (none), 081 (10.2 bp a month against +5 bp gross at best), 083 (the chain holds in 8 credit funds and runs the other way in US equity), 084 (56% of the score is a fixed industry level).

So "ten cards, five of them strong" becomes eight where only the number stood in the way, with 061 and 067 listed as also waiting for data. Three strong ones are left: 105, 075 and 058. One line under table 3 (说明什么) states "5 strong cards" without saying it is the author's view; add it there too. I did not check the rest of table 4 or table 5.

## 6. Who else called the number, and the merge with PR #368

**In the repo:** no caller is left outside the retired reader and the finished studies that import it. `docs/plans/2026-11-19_eda_step_design.md` still describes section 6 of the EDA report as "prior and power"; it needs one dated line. The audit reads pre-checks, never priors.

**Outside the repo (the lead's files, read only):**

| File | What it still says |
|---|---|
| `team/RESEARCHER.md` lines 39, 47, 94, 96, 300, 364, 383, 426 | run `lead power` and `lead prior`, hand over `prior.json`, the 10% line, the DX136 clause |
| `CHARTER.md` lines 83, 477, 497; `reviewer/PROMPT.md` lines 34, 47, 48, 62 | powered tests, check `lead power` |
| `scheduled-tasks/research-lead` and `research-autopilot` (both off, by the team's notes) | call both commands, which now exit 2. They would stop there if switched on again |
| `tools/handover.py` line 97 | prints the field only when a plan has it: nothing breaks |

**PR #368 and PR #376 together.** I merged both heads in a scratch tree.

- Three files conflict. In `lead/prior.py` and `test_research_lead.py` the #376 side wins whole. The tracker keeps both entries.
- **One failure git does not show:** `tests/unit/test_g184_universe_rules.py::TestNewSpecs::test_the_prior_refuses_the_old_version` calls `write_prior`, which no longer exists. Remove that test. The screen and the condition test keep their own refusal, with their own tests.
- Three sentences then go stale, because they say `lead prior` refuses another universe version: the quick-screen skill (the `universe_rules` bullet), `strategy_pool_workflow.md` ("Universe versions") and the body of PR #368.
- With those conflicts resolved, eight related test files give 236 passed and that one failure.
- PR #375 conflicts with #376 in the tracker only. With all three merged, the charter has no conflict and passes its check.

**Charter:** `scripts/check_methodology.py` passes on the head. GL-13 and SP-1 are replaced, not added to: the same number of definitions and lines as before.

## 7. Tests

Full unit suite on f18b0cb7, Python 3.12: **3,329 passed, exit code 0**, the same count the author reports.

Not done: Python 3.10, integration tests, the full suite on the merged tree.
