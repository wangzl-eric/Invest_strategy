# G196: independent check of PR 378 (the research home page, G191)

2026-12-21, researcher session spare-4. Checked head: `a6bc2615`. A check may hold, never rewrite; nothing in PR 378 was changed.

## IDEA-095's Chinese reason, at `f3e70f01`, 2026-12-21: **clear**

A correction to the entry below: IDEA-095 has a Chinese reason entry. At `f4b978af` it was hidden because its fingerprint matched the old EDA reason. Now the reason is the holdout line. At `f3e70f01` (yaml only), on a copy of the real ledger, the page shows the refreshed line. Every number in it matches the card's holdout line: Sharpe 0.15 (in sample 0.63, 0.58 without each year), 60/40 0.23, the recorded book 0.19, bar 1.91, alpha t −0.08, standard error 0.52. No other card moved; `home check` OK.

## The line fixed, at `f4b978af`, 2026-12-21: **clear**

On a copy of the real ledger, IDEA-095's reason is now the card's holdout line (goal G138, one run, a trial: FAIL), not the run id. Nothing else on the page moved: table 1 still 9 trials and 50 looks in six weeks, 35 all time; `home check` OK. The change is 14 lines in `pipeline.py` and one test assertion. 095 has no Chinese reason, as before.

## Last look, at `d240c1bc`, 2026-12-21: **one line to fix**

Built on a copy of the real ledger. Table 1 is unchanged: 9 trials and 50 looks in six weeks, 35 trials all time. `home check` OK. IDEA-047 now reads its two screens (ledger rows 5 and 6) in Chinese. The other cards whose text or reason changed since `0510e69c` (061, 073, 103, 105) show Chinese too.

**One line to fix.** IDEA-095's reason now reads only `late:G138`. Its one ledger trial is a FAIL and the card has no `*screen:*` line, so the page takes the "failed screens" branch in `pipeline.py` and prints the run id. Before G200 the run came from the card's `*holdout:*` line, which carries the reason. Fix: in that branch, use the card's `*holdout:*` or `*ledger:*` line for a late book row (for example `t.note`).

## Final re-check, of `0510e69c`, 2026-12-21: **clear**

The head contains main, including the late ledger rows of goal G200. I built the page from the live shared database, read only.

**What the trial count holds now.** A trial is the first recorded run of a signal spec, or a run of a whole book entered late in `experiment_ledger`, counted on the day it ran. A look is a counted predictive look in an EDA.

| Monday of the week | 12-21 | 12-14 | 12-07 | 11-30 | 11-23 | 11-16 |
|---|---|---|---|---|---|---|
| trials | 0 | 6 | 2 | 0 | 0 | 1 |
| looks | 0 | 20 | 25 | 5 | 0 | 0 |

- **How to read it:** the page's table 1 and my own count from the two ledgers give the same numbers in every cell.
- **What it means:** the six weeks hold 9 trials, none passed, and 50 looks. All time, there are 35 trials: 29 screens and 6 book runs. Before G200, the six weeks showed 4 trials and 49 looks, and all time 30 trials. Week 12-14 has gained G144's five rungs. Week 11-30 has gained IDEA-071's look of 12-03. G138's run is now read from the ledger, not the card, and counted once.

| Point | Result |
|---|---|
| The line held at `eafeb5a8` | fixed. The six book runs cite 策略试验账本第 6 到 11 行, with 失败, 基准（留用） and 未提升 for the verdict. IDEA-071's look still cites 信号账本第 79 行 |
| Wording of the old pass-chance line (R1) | six cards say they were stopped by it (061, 067, 069, 070, 075, 083); seven only mention it (065, 066, 068, 076, 084, 087, 088) |
| IDEA-096 (R2) | says the ladder ran on 2026-12-16 (G144, PR 322) and promoted nothing |
| IDEA-105 | its reason follows the card as G197 left it: not on the base book's second list, not used for G127. `home check` OK |
| Full unit suite at `0510e69c` | 3,483 passed, pytest exit code 0 in all three parts |

Left as it is, no hold: a run only a card records is matched to a ledger trial of the same card by date and verdict.

## Third re-check, of `eafeb5a8`, 2026-12-21: **hold on one line**

This head reads the late rows that goal G200 wrote. I built the page from a copy of the real ledger: `signal_ledger`, `experiment_ledger` and `strategy_pool`, as on 2026-12-21. The counts are right, but the record lines of the six book runs name the wrong ledger.

| Point | Result |
|---|---|
| Weekly counts, page against my own count from the database | equal in all six weeks. Trials 0, 6, 2, 0, 0, 1 (this week first); looks 0, 20, 25, 5, 0, 0. In all: 9 trials, 0 passes, 50 looks |
| IDEA-071's look | in the week of 11-30 (it ran on 12-03), no longer in 12-21. It counts as a look, not as a trial |
| IDEA-095's holdout | counted once: the ledger's `late:G138`. The card's own `holdout:` line is matched to it and dropped |
| IDEA-096's rungs | five trials in the week of 12-14, dated 2026-12-16 |
| The "recorded nowhere" note and its list | gone; neither sentence is on the page |
| `test_research_home.py`, `home check` | 85 passed; `home check` OK. I did not run the full suite |

**Hold.** In `threads.py` every ledger row is written as "信号账本第 N 行" (row N of the signal ledger). The six book rows are rows 6 to 11 of `experiment_ledger`. Rows 6 to 11 of the signal ledger are other screens, so the owner would look up the wrong record. Fix: for a row with `book`, write 策略试验账本第 N 行 (or similar).

**Smaller, no hold**

- The same entries show the verdict word in English: 试验：NOT_PROMOTED, 试验：BASE. Add the two to the Chinese map, e.g. 未提升 and 基准（留用）.
- `records.py`'s first lines say the module names two tables. It now reads `experiment_ledger` too, its late rows only.
- A card-only run is dropped when any ledger trial of the card has the same date and verdict. That fits IDEA-095. A run name, where the card gives one, would be a closer match.

## Second re-check, of `4596432b`, 2026-12-21: **clear**

Both lines below are fixed, and nothing else in the change needs a hold.

| Point | Result |
|---|---|
| R1 | A page built at this head puts "曾因事前通过率被停" on six cards (061, 067, 069, 070, 075, 083) and the weaker wording on seven (065, 066, 068, 076, 084, 087, 088). The seven are a written list, each with its reason; a mark falls away when the card's record changes |
| R2 | IDEA-096's line says the ladder ran on 2026-12-16 and promoted nothing. The note under table 1 names the five runs and says they are not counted |
| Tests | `test_research_home.py` 85 passed; `home check` exit 0. I did not run the full suite at this head |

**When goal G200 merges, the note on the five runs goes out of date.** G200 enters them in the ledgers as late rows, together with G138's run and one look on IDEA-071, and gives each card a line. Then, in this page:

- `known_runs_not_recorded.yaml` must lose its entry: "账本和卡片都没有记" will be false.
- The page reads `signal_ledger` only. The six book runs are in `experiment_ledger`, so they must be read from there, or the page shows them nowhere. G138's is now counted from its card; count it once.
- IDEA-071's look is dated by the day it was written (12-21). Its own day, 12-03, is in the new column `ran_at`.

## Re-check of `20a900aa`, 2026-12-21: still hold, on two lines

H1, H2 and H5 are closed, and so are N1 to N7. H3 and H4 are half closed: each leaves one kind of wrong line the owner would read. Both fixes are small.

**R1. "Stopped by the old pass-chance line" is said of cards that failed on the evidence.** The page now puts "曾因事前通过率被停，该规则已取消" (once stopped for its
pass chance, a rule now abolished) before the reason of 12 cards. It does so whenever a done or held card's reason quotes a chance. The owner would read all 12 as worth reopening.

| Cards | What the record says | The line |
|---|---|---|
| 061, 067, 069, 070, 075, 083 | the chance was the reason, or the main one | right |
| **076, 087, 088** | 076: both trace links fail and costs exceed the gain. 087: the scale cuts only at or after the bottom. 088: none of eight measures leads most falls | **wrong** |
| 065, 066, 084 | another reason stands beside the chance (two bear spells; 56% of the score is a fixed level) | half right |

Fix: use the page's other wording ("下面提到的事前通过率线已取消") for these six. `old_rule` in `pipeline.py` cannot tell them apart from the text, so the card list has to be written down.

**R2. IDEA-096 still names a next step that is done (H3, second half).** The page now takes the right EDA, but says the next step is to run the ladder as counted trials.
The ladder R1 to R5 ran on 2026-12-16 (G144, PR 322) and promoted nothing. Its log marks five runs `"trial": true`, and the tracker calls them five trials. They are not in the signal
ledger or on the card, so the page misses them, as it missed G138's: the week of 12-14 says 1 trial and the total 30. Counting them makes 6 and 35. They read training years only, so either
count them or say in the note under table 1 that they are left out. No other study log holds a run marked as a trial.

**Smaller, no hold**

- IDEA-068 still waits on "the detection chance" (检出概率) with no history mark; the Chinese pattern needs a digit.
- **IDEA-105 and PR 380:** that PR takes the card off the base-book v2 list, on the lead's word. The page quotes the card's `*spec:*` line, which still has it on the list, so the page stays wrong until that line changes.
- The strict share leaves out PR 316 and PR 322, the two PRs that ran the trials above, because they touch no listed file. The total hardly moves.

**What I re-checked**

| Point | Result |
|---|---|
| H1 | 069 and 070 closed, 073 conditioner, 105 not run. Four cards wait: 093, 095, 096, 102 |
| H2 | 095 shows the failed run; tables 1 and 3 count it |
| H4 | 090, 091 and 093 no longer hold a chance as a condition |
| H5 | 225 merged PRs, as on GitHub. Broad 138 of 221 (62%), strict 83 (38%). My own count was 77 of 214 (36%); the two lists differ on 16 PRs |
| N1 to N7 | done. A reversed card statement makes `home check` exit 1, and `home stamp` clears it |
| Without GitHub's list | the page counts 217 and says what it leaves out |
| Server | 18 requests at once in 2.7 s, each page the same three times; another host name 403; four private paths 404; ledger checksum unchanged |
| Unit suite | 3,424 passed, exit code 0 (17:17) |

The CLAUDE.md line on `home check` is now true. The three added lines still need the owner's word.

# The first check, of `a6bc2615`

## Verdict: hold

The machinery is sound: the trial ledger, dates, read-only server and old browser output all check out. Several lines the owner
would steer by are wrong. Five points to fix (H1 to H5), then a few smaller ones (N1 to N7). One edit needs the owner's word.

| | Point | Where |
|---|---|---|
| H1 | Cards shown as waiting for the lead were already decided | 069, 070, 073, 105 |
| H2 | A recorded trial that failed is missing, and two sentences are false because of it | 095, tables 1 and 3 |
| H3 | Two EDAs on one day: the page takes the alphabetically last | 096 |
| H4 | Pass chances stand as live reasons on cards not yet closed | 067 to 070, 090, 091, 093 (DX165) |
| H5 | The effort chart misses 8 of 225 merged PRs, and "research output" is a wide label | 63% on the page, 36% in the strict sense |

## H1. Who is waiting for whom

- **IDEA-069, IDEA-070:** the page says they wait for the lead to run or close them. Both cards say "2026-12-02 (lead): closed at triage, no trial".
- **IDEA-073:** the page says "recommended as a conditioner, waits for the lead". The tracker's close entry of the theme futures-premia (G71) says
  "conditioner (lead accepted, G61)", and the page's own theme table lists that theme as closed.
- **IDEA-105:** the page says "recommended as a spec, waits for the lead". The lead decided on 2026-12-19 (G171 entry): not run, 2022 onward stays
  closed, the card an unconfirmed candidate sleeve. That decision sits folded, in English, inside the card's own thread. The reason shown still
  quotes the resampled p-values 0.006 and 0.019 and "better than long-only in the book's losing months"; G178 and its check G182 (PR 362) found no hedge
  shape beyond holding less.
- Cause: the page reads `Lead decision:` in `eda.md`, which was never updated on 073 and 105, and does not read a decision on the card's triage line or in the tracker.
  The records are behind, so part of the fix is in the records. For 093, 095, 096 and 102 I found no decision in the repo: "waits" is right there.
- So the top line "6 cards wait for the lead" is 4.

## H2. The failed run of G138

IDEA-095's card has a `holdout:` line: one run on 2022-01 to 2025-09, "a trial: FAIL" (PR 316, 2026-12-15; Sharpe 0.15). It was a study-folder run, so it
has no row in the signal ledger, and the page reads only that ledger. Results:

- Card 095 shows "recommended close" from the EDA and never mentions the failed run.
- Table 1 says 0 trials in the week of 12-14 and 3 in six weeks.
- Table 3 says of the five open themes that all five "have not used one trial so far". IDEA-095's theme has.

Read the `holdout:` line, or state beside both tables which runs the ledger does not hold.

## H3. Two EDAs on the same day

`pipeline.py:305` sorts a card's EDAs by folder name and `:353` takes the last. IDEA-096 has two dated 2026-12-16: `eda_modular-book` (G142, recommends
`spec`) and `eda_signal-decomposition` (G141, recommends `narrow`). The page shows the earlier one, with "the next step is the independent form". That step was
done the same day: R0 rebuilt the book (daily R² 0.992), and the ladder R1 to R5 (G144) promoted nothing.

## H4. Pass chances as reasons (DX165)

18 cards show a pass or detection chance in their reason: 061, 065 to 071, 073, 075, 076, 083, 084, 087, 088, 090, 091, 093.

- **On cards not closed on the page, as a live condition:** 090 and 091 ("a spec needs a pass chance of at least 0.10"), 069 and 070 ("under the 0.10 line, waits for the lead"),
  068 (waits on the detection chance), 093 ("0.08, under the 0.10 line"), 073 ("detection chance not enough").
- **On closed cards:** 067 says "under the present rules only 0.075". The others are history, but nothing says the line no longer exists.
  071 already does it right: it says its basis no longer counts as evidence.
- Suggested: drop the number where another reason exists (093: outside two episodes, 24 exits lost 1.49% each on average), and mark the rest "closed under the old
  numeric line, abolished by DX165".

## H5. Effort

**Blind labels.** I labelled the week of 12-14 from titles and files before reading the rule. My sample of 30 came from GitHub's list; one of them (PR 285) is not on the
page, so 29 compare: **26 agree**. Over all 59 on the page, **53 agree (90%)**.

| PR | Page | Mine | Why |
|---|---|---|---|
| 334 | research | tooling | Sharpe and t columns in the shared chart |
| 337 | research | tooling | a notation-table check |
| 363 | research | process | the example for a draft rule |
| 364 | research (title names IDEA-075) | process | a source note, and builders that keep the lead's box |
| 354 | process ("independent check") | research | the check of a frozen test |
| 355 | unclassified | process | |

| Week of 12-14 | Research | Process | Data | Tooling | Unclassified |
|---|---|---|---|---|---|
| Page | 41 | 9 | 5 | 3 | 1 |
| Mine | 38 | 11 | 5 | 5 | 0 |

The rule is only mildly generous. Independent checks, the charter and rule PRs already count as process. The label itself is what is wide.

**The 134 "research" PRs of six weeks, by title and files (my sorting):**

| What | PRs |
|---|---|
| **Card, EDA, trial or review, including work on one card's question** | **77** |
| Theme close memo and share report | 14 |
| Study without a card: sandbox, attribution, book re-read | 13 |
| Not a research result: tool, data fix or ingest, rebuild, cost memo, rule example | 12 |
| ML or feature study, scoping | 9 |
| Triage or power scout | 7 |
| Literature | 2 |

**Strict share: 77 of 214 classified, 36%** (page: 134 of 214, 63%). Week of 12-14: 27 of 58, 47% (page: 71%). Without only the 12 clear misfits it is 122, or 57%.
Some of the 57 are real research work, so 36% is a floor. It does not show that process work dominated: the page has 44 process PRs. The owner's impression
fits the strict count, where cards, EDAs and trials are about a third of what was merged. Show both numbers.

**Missing PRs.** GitHub has 225 merged PRs since 2026-11-16; the page has 217 and says "217 merged". Missing: 141, 201, 211, 219, 221, 280, 285, 297. They came into main through
another PR's merge, so main's first-parent history has no merge commit of their own. Among them are the IDEA-089 EDA (285) and a data delivery (280).
The week of 12-14 is 62, not 59. The count should be right or say what it leaves out.

## Smaller points

- **N1.** "Cards that passed a trial are not here" (the done list) is false: IDEA-049 passed and is in that list.
- **N2.** Figure 2 says 43 cards are still ideas. 19 of them are method cards, which never move on; say 24 and 19.
- **N3.** IDEA-058 sits under "in progress" but waits for more non-US futures markets; the reason does not say so. IDEA-067 leaves out its missing free live source.
- **N4.** `home check` does not notice a changed card. I reversed the statement of IDEA-069 in a copy, and the check still passed. The guide says so
  correctly (for cards only unknown ids are checked); the CLAUDE.md line says card lines "match their English". A hash per card would close it.
- **N5.** The Chinese charter leaves out which rules have no program check ("**no check**", 14 times in the English). P10 is about exactly that.
- **N6.** In the combined thread of IDEA-067 and IDEA-083, PR 261 and PR 263 appear as records of IDEA-083. They are PRs for 084 and 085 that edited a line on 083. Real and rightly dated, but they read as work on 083.
- **N7.** Merge order: with PR 376's charter `home check` fails on GL-10, GL-13 and SP-1, with PR 368's on GL-18. Whichever merges second needs those lines translated again, or main's unit suite goes red.

## What holds

- **Trials and looks:** my recount of the signal ledger matches every week on the page: 29 trials, 2 passes (IDEA-037, IDEA-049), 49 looks in six weeks. G138 aside (H2).
- **Pipeline:** 28 cards against IDEAS.md, the ledger and the pool. Stage, verdict and date follow the records, apart from H1 to H3. Both pool entries are right.
- **Chinese sources:** all 10 principles, the glossary and the rules read against the English, and 20 card titles. No meaning changed, nothing added (N5 is the one omission).
- **The charter check works:** changed copies of P4 (title), P5 (case), SP-2 (text) and GA-2 (only its check note) each made `home check` exit 1. An unknown card id too.
- **Threads:** IDEA-058, IDEA-105 and the family of IDEA-067. All 19 PR entries match GitHub on title and merge time to the minute; looks match the ledger rows. Records (记录) and written summaries (摘要) are marked apart.
- **Server:** listens on 127.0.0.1 only; another host name gets 403, POST 501, and 15 addresses it should not serve 404. The ledger is opened read-only and its checksum was the same before and after.
  A file-access trace of five requests showed no write to a file. Left on, it runs `git fetch` every 10 minutes, which moves only the remote-tracking refs.
- **Cost:** no model call. Home page 0.13 s once warm, 121 KB; a thread 1.3 s the first time. Measured while the unit suite was running.
- **Private data:** nothing personal and no account data on the home page or the threads read.
- **Blast radius:** `research_pack index` on main and on the PR, same database copy: 1,319 browser files and RESEARCH_INDEX.md are byte-identical. `make research` now starts the new server; the old address still answers.
- **launchd and pre-commit** stay proposals.

## For the owner

The PR edits **CLAUDE.md**: three lines under Commands (`home serve`, `home check`, and a note on new cards and the lead's files). This needs the owner's word. The second line should match N4.

## Unit suite

Full unit suite on `a6bc2615`: 3,394 passed, exit code 0 (13:44). The author's count is the same.

## How

Own scripts on detached copies of `a6bc2615` and of main (`67456a84`); the live database was only read. No returns were read, no trial, no look.
