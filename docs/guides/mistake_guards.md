# The checks against old mistakes (E-01 to E-20)

2026-12-24, goal G291. The owner asked that the mistakes found by the check of every experiment cannot come back. The
mistakes and what was learned from each are in `alpha_research/research/lessons.yaml`; the checks are in
`knowledge/shared/guards/`.

```bash
python -m knowledge.shared.guards list                      # the twenty checks, one line each
python -m knowledge.shared.guards check [--kind E-07] [files]   # exit 1 = a new hit, with the line and the repair
python -m knowledge.shared.guards ties [--write]            # equal scores at the last place of every saved best-k book (E-17)
python -m knowledge.shared.guards read <page> --author NAME --with <folder>/findings.yaml   # prepare a second reader's record
python -m knowledge.shared.guards read <page> --same --by NAME --why "..."    # only words changed, no number
```

`tests/unit/test_guards_repo.py` runs all of them over the repo, so a pull request with an old mistake is red.

**The order (charter P10 as reworded on 2026-12-27, G303).** Scripts and tests come first: a script can rebuild every number,
programs check the calculations and rules that matter, and every past miscalculation leaves an automatic test. A second
reader, person or AI, comes after them and never instead of them. What a program can check gets a program, not a question
to the reader; the reader's record below covers only what no program can see yet.

## Equal scores at the last place of a book (part of E-17, 2026-12-27, G302)

A ranking screen saves a long-only book of the best k names. Its code gives tied names their average rank, so two names
tied for one place are both left out. IDEA-017's book stood empty on 155 of 258 rebalance dates that way; none of the
other nine saved books met such a tie. Only exactly equal scores are counted: IDEA-055 has one date (2010-08-11, of 216)
on which all scores are zero up to a rounding error, so the last place was given by chance, and the record says none.
`ties` counts it from the saved runs (set `IBKR_SHARED_ROOT`) and `--write` brings the committed record
`knowledge/shared/guards/tied_books.yaml` up to date. `check` then refuses a recorded ranking screen that is not in the
record, and a book with such ties that has no corrected series in `home/basket_faults.yaml`. **After a recorded ranking
screen, run `ties --write` and commit the record.** `tied_books.share_equally` books the ties again with the places
shared. How future screens book equal scores (`signals/evaluate.py`) is unchanged: the owner decides.

## The owner's page

`knowledge/studies/2026-12-23_audit_all_experiments/2026-12-24_全部实验_防错方案.html` says in Chinese, per kind of
mistake, what happened, who stops it, at which step, whether it was tried and what is still not seen. It is built, never
edited:

```bash
python knowledge/studies/2026-12-23_audit_all_experiments/build_prevention_page.py
```

Its inputs are `lessons.yaml` (`guard`, `zh_guard`, `zh_blind`), `audit.json`, `fixes.yaml` and `prevention.json` (the
counts and verdicts of the second check and of the attack; `--refresh <folder>` rewrites it from the research lead's
scratch files). `tests/unit/test_lessons.py` fails when the committed page is out of date, and the build stops when a
guard has no step or two files disagree.

## A new kind of mistake

1. Add it to `lessons.yaml` (at most 20 kinds, now full: merge it into the nearest kind, or raise `COUNTS` in
   `knowledge/shared/lessons.py` in the same change).
2. Write the check in `knowledge/shared/guards/` with a test in `tests/unit/test_guards_<module>.py`.
3. Put the original mistake and one variation of it back into a scratch copy and see both stopped.
4. Correct the older places, then rebuild the two pages of the audit study.

## What a new page must carry (dated 2026-12-24 or later)

- Which Sharpe it is: `夏普都先扣掉现金利息`.
- The same volatility for books that are compared, in a table, a chart or a sentence.
- The rival, with the sentence of `fair_book.rival_line` (who, days, costs, cash, volatility, why this one), or
  `不比高低，因为……` when nothing is being beaten. The reports of `signals screen` and `signals condition` print these lines
  themselves for runs saved from 2026-12-24 on.
- For new study code: which day a published series is used on (the day it was published or the day it happened).
- A second reader's record, `second_reader.yaml` beside the page: the five questions E-09 to E-13, each answered with a
  sentence quoted from the page, by somebody who did not write it. `findings.yaml` needs one too.
- A decision written on a card from that day on needs a record in `alpha_research/research/second_reader/`.

A page that changes after its reading is read again with the same command: the new record is added below the old one, and
the latest reading of the words as they stand is the one checked.

## Places that were wrong before their check existed

They stand in `knowledge/shared/guards/known/`, each with a reason, keyed by the words themselves: change the words and
the place is checked again. The lists may only get shorter; the tests hold their length.

## What each check cannot see

On 2026-12-24 at least one original mistake and one variation of each kind was put back into a scratch copy. All were
stopped at the end; the checks that first let one through were repaired and have a test. What stays open:

| kind | who stops it | what it cannot see |
|---|---|---|
| E-01 | machine | A page that states the wrong day on purpose or by mistake; a series whose real publication rule differs from the lag table. |
| E-02 | machine | Scores written ad hoc inside a study: only negative shifts, fills from later and leads are seen, not a look ahead through positions (iloc). |
| E-03 | machine | Rows lost by another route, for example a vendor file that is itself short. |
| E-04 | machine | A series read through a helper the check does not know, or a start computed at run time. |
| E-05 | machine | A t computed right but on the wrong series. |
| E-06 | machine | A look nobody saved: no file, no sentence, no ledger row. |
| E-07 | machine | A wrong basis stated in good words: "above cash" written over a total-return Sharpe. |
| E-08 | machine | A comparison in words outside the list; a page that says "same volatility" and did not do it. |
| E-09 | machine + second reader | Whether the declared rival is truly the best simple one: the sentence is forced, its truth is the reader's. |
| E-10 | second reader | A reader who answers without thinking. The machine sees only that the record is missing, empty, copied, or quotes a sentence that is not on the page. |
| E-11 | second reader | As E-10; the answer must hold a number, which may be wrong. |
| E-12 | second reader | As E-10; a choice nobody admits. |
| E-13 | second reader | As E-10; an explanation that sounds like a result. |
| E-14 | machine | A new name for the same reason. |
| E-15 | machine | A new name for made-up prices. |
| E-16 | machine | A report that says what was held and gets the number wrong; recorded screens keep their text. |
| E-17 | machine | A rule described in words outside the list; a count of actions that was saved wrong; equal scores in a book that is computed inside a study. |
| E-18 | machine | The number of fees on one trade (IDEA-077 charged four instead of two): only a recomputation shows it. |
| E-19 | machine | A number that is not on the list of headline numbers, and a figure read off a chart. |
| E-20 | machine | One word for two things when neither is registered (IDEA-056: high volatility under two definitions). |
