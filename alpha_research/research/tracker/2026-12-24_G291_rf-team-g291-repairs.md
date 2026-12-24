### 2026-12-24 — G291: Every place the review found wrong is corrected (researcher session 研究主管)
- Why: the owner asked to verify the claims on the home page and in the reports quickly and to correct every error.
  Four workflow agents repaired the cards, the studies, the owner pages and the program and strategy documents; a fifth
  repaired the reasons on the home page, what was left over, and the records.
- Card reasons (`card_reasons_zh.yaml`): 18 cards say their reason more exactly (IDEA-001, 005, 016, 047, 070, 072, 075, 076,
  077, 079, 085, 086, 088, 095, 100, 102, 103, 105), with new fingerprints where the English reason changed. IDEA-075 no longer
  says that cost alone decides: about 9.5 bp round trip holds for the median stock ETF at an order of 1,149 dollars, about
  4 bp for one large S&P fund at 10,000 dollars or more. IDEA-076 and 077 are read at the same 10% volatility.
- Studies: `eda.md` files, results and `study.yaml` / `findings.yaml` lines corrected with a dated note where the text is a record.
  IDEA-111's reason and its sizing design now read five wide stretches of the credit spread, not single months. IDEA-106's right-lag
  numbers (t −0.17 / 0.33 / 1.64) stand beside the recorded ones. The interval of the abolished pass chance left IDEA-058's figure.
- The generated heading "Failure conditions not found in the data" reads "Failure rows refuted by their own line (read each
  row for which way it was asked)" in 23 `eda.md` files.
- Pages: the notebooks and the pages made from a changed `eda.md` were made again. Pages with the lead's box were edited by
  hand. The folded original of a converted page (`mdhtml.py`) no longer says that no sentence changed when the file holds a
  dated correction made after its day; it names that day.
- The pass-chance line (DX165) and made-up worlds (DX155) are marked history wherever they still stood as a reason.
- No verdict, gate, recorded p-value or trial count changed. No trial, no look, no recorded run repeated, nothing after
  2025-09-30 read. Exchange data in words only.
- Left open: the training-bench page (`knowledge/studies/2026-12-13_train_bench/bench.html`) still gives the abolished chance
  as its reason not to open 2022 onward; the page check asks for its four growth charts to be redrawn first, and their models are
  not in the lineage registry. Its `study.yaml` states the decision in force. Ten places wait for the owner (IDEA-070's
  screen wording, how the cash interest is told, one sentence each in the research philosophy, VERDICTS and the workflow guide).
- Second check of the findings A01 to A05 by an agent that had repaired nothing (same day). Still wrong, now corrected:
  IDEA-071's page (its English part and fold line), `scripts/g234_add_curves.py`, the `real_curve/` files and `reread_g123.md`
  (the real-data look was called "not evidence"); IDEA-079's study files, page, card line, both event-flows theme files and the
  thinning-premia builder ("all of the gain before 2017", which is mostly the one month of March 2020); IDEA-081 in the same
  theme files, its study and the qualitative-gate plan (our own assumed 5 basis points were called the literature's best case);
  the simulation page's "no return seen" for IDEA-071; the look t's of IDEA-105 in `eda.md` and on its page (right lag 2.07 /
  1.61 / 2.36, recorded 2.48 / 2.14 / 3.15); IDEA-061's `baseline.py`; the date of the last correction on the pages of
  IDEA-061, 075, 081, 083, 087 and 088. IDEA-070's backtest page now also says that the whole-share replay trails SPY at the
  same beta by about 4 points a year. The G234 audit says where the reasons in force are.
- Left open by that check: the thinning-premia page itself is kept outside git and must be built again from its corrected builder.
- Second check of the findings A06 to A10 by another agent that had repaired nothing (same day). Still wrong, now corrected:
  IDEA-103's `findings.yaml` (finding A08-5 itself was wrong: t 3.1 / 2.7 / 2.3 is the right-lag reading, 3.2 / 2.7 / 2.1 the recorded
  one; both now stand, on the audit page too); IDEA-070's `study.yaml` ("works only when read at month-end" without IDEA-114);
  IDEA-109's `run_events.py` (half a tick, a full tick is charged); IDEA-105's page (the gain also rests on 1998) and drafted
  `holdout_spec.yaml` comment; two lines of the qualitative-gate plan on IDEA-105; IDEA-106's page (t 2.92 / 3.30 once activity's own
  reversion is taken out); the inverted failure heading in the saved outputs of six notebooks; comments in `review/pipeline.py` that
  called the later segments out-of-sample (no code changed). The abolished pass chance got its history note in IDEA-067 and IDEA-074's
  `eda.md` with their pages, IDEA-089's `study.yaml`, the allocator review, the 1970 to 1992 independent check and the theme files of
  futures-premia, futures-roots-xs, multi-asset-ts, etf-theme-xs, tail-hedge, stress-gate, afml-etf-meta and event-flows.
- Left open by that check: the training-bench page and its template still show the old reason (the page check asks for the growth
  charts to be redrawn first; only the conclusion in `build_page.py` is corrected); the same history
  note is missing in the theme files of trend-meta-ts, etf-pairs-rv and etf-macro-vol-ts, whose status waits for the lead.
- Docs updated: `docs/guides/portfolio_construction.md`, `docs/guides/research_home_page.md`.
- Files: 230 files under `alpha_research/research/`, `knowledge/studies/`, `knowledge/reports/IDEAS.md`,
  `knowledge/brain/VERDICTS.md`; `alpha_research/research_pack/home/{mdhtml,zh_front}.py`,
  `alpha_research/backtests/reporting/professional_report.py`, `tests/unit/test_home_zh_front.py`
- Status: COMPLETE

### 2026-12-24 — G291: the repairs and the checks joined on one branch (session of goal G291)
- Merged `origin/main` (PR #479) and `claude/rf-team-g291-guards` (the checks `knowledge/shared/guards` for E-01 to E-20).
- Done of what the builders left open: page line numbers stay right when a tag runs over several lines;
  `guards read` is wired into the command; four pages got a kind in `page_kinds.yaml`; M-163 got the short name 核心底仓;
  a fail test with a VIX state now says which day a regime day is (saved `failtest.md` files are not rebuilt).
  `not 个交易日` and IDEA-103's t of 2.3 were already corrected in the first round.
- 73 rows left the known lists (their words changed in the first round; 72 of them are older pages under E-10, to be listed
  again by `guards read --start` once all corrections are in). `headline_numbers.yaml` regenerated (IDEA-098, IDEA-115).
- The check is red at 318 places, so `tests/unit/test_guards_repo.py::test_no_old_mistake_is_back` fails until they are
  corrected. Not done: IDEA-067's counted look has no ledger row (the ledger is not written here); IDEA-092's two looks
  have no committed `p7_looks.json` on main (the study is on the open PR #303).
- No verdict, gate, p-value or trial count changed; no recorded result edited.
- Files: `knowledge/shared/guards/`, `tests/unit/test_guards_repo.py`, `tests/unit/test_strategy_thesis.py`,
  `alpha_research/signals/failtest.py`, `alpha_research/research/page_kinds.yaml`,
  `alpha_research/research/lineage/models.yaml`
- Status: IN PROGRESS

### 2026-12-24 — G291: the checks attacked, records in step, two pages read a second time (join agent, repaired none of the pages before)
- Recomputed the changed numbers of the combination study from its saved series: they agree. Looked at the redrawn training-bench page.
- Put at least one original mistake and one variation of each of the 20 kinds back into scratch copies. Fourteen let one through at
  first (E-03, 04, 06, 07, 08, 09, 10, 13, 14, 15, 17, 18, 19, 20); each check is repaired and has a test. What each check cannot
  see stands in `docs/guides/mistake_guards.md`.
- Tried harmless work: a new study, page, card, screen report and condition report. Two false alarms removed (a page whose box stands
  in section one; reports of new screens and conditions, which now print the sentences the checks ask for). Old reports are not rebuilt.
- `findings.yaml` needs a second reader too. IDEA-114's and IDEA-115's pages and findings and IDEA-098's findings were read; older pages were listed
  once with `guards read --start`.
- Second reading, left to the lead: the box of IDEA-114 says what "the money" looks at, but only prices were read, no fund flows; the page
  gives no figure for its main gap without its best year.
- Docs updated: `docs/guides/mistake_guards.md` (new), `alpha_research/research/lessons.yaml` and its page. CLAUDE.md and the
  pre-commit file are not touched here.
- No verdict, gate, p-value or trial count changed; no recorded result edited.
- Files: `knowledge/shared/guards/`, `tests/unit/test_guards_*.py`, `alpha_research/research_pack/{report,condition_pack}.py`,
  `alpha_research/research_pack/home/zh_front.py`, `alpha_research/signals/report.py`
- Status: COMPLETE

### 2026-12-24 — G291: the owner's page on how the mistakes are stopped (page agent)
- New owner page `2026-12-24_全部实验_防错方案.html` in the audit study, built by `build_prevention_page.py` from
  `lessons.yaml`, `audit.json`, `fixes.yaml` and the new `prevention.json` (counts and verdicts of the second check and of
  the attack on the checks). `lessons.yaml` now lists each kind's checks as they are and says what each cannot see (`zh_blind`).
- Second check of the first corrections: 35 complete, 35 only in part (finished the same day, marked in `fixes.yaml`), 6 wait
  for the owner. The audit page says so.
- The page asks nothing new: the five test rules already wait for the owner. "Three sentences" is read here as the three
  rule documents that quote the equal-weight number (research philosophy, VERDICTS, pool workflow guide).
- No verdict, gate, p-value or trial count changed; no recorded result edited.
- Docs updated: `docs/guides/mistake_guards.md`, `docs/guides/research_home_page.md`. CLAUDE.md, skills and pre-commit not touched.
- Status: COMPLETE

### 2026-12-24 — G291: joined with main, last corrections and second readings (landing agent)
- Merged main (PR 480, 482, 483, 484). Main's word table applied to the new Chinese sentences; built pages rebuilt from
  their merged sources, never merged by hand.
- Prevention page: the three charter sentences now stand under what waits for the owner (one question with the five test
  rules). IDEA-114 lead box: says what prices show, not who buys, and names the missing figure without the best year.
  IDEA-115 page: dropping 2021 is said to have been chosen after the result.
- Second readings recorded for the two audit pages, the page on which kind of strategy gets in, IDEA-114 and IDEA-115.
  The reader also made the last small edits named above, so those sentences have no separate reader.
- `guards/reading.py`: the latest reading of the words as they stand is the one checked (a page read again left the older
  reading failing on a findings file that had not changed); test added.
- Known lists: E-10 holds the same 187 older pages (28 keys follow main's word changes); E-07 gains the tracker entry of
  G296, which a later PR does not edit (its Sharpe is above cash).
- No verdict, gate, p-value or trial count changed; factory_config, gate rule files, CLAUDE.md, skills and pre-commit untouched.
- Status: COMPLETE

### 2026-12-24 — G291: check before going live (final check agent)
- `knowledge/shared/lessons.py`: on a phone the page host squeezed the first cell of a stacked table to a third of the screen; fixed
  in the shared style, and the three pages that use it were rebuilt (one style line each).
- Prevention page: one sentence says what "yes" means for the five test rules, so the owner's question can be answered; no rule changed.
  The page was read again, and the earlier small edits on it were read by a second person.
- Status: COMPLETE

### 2026-12-24 — G291: joined with main again (PR 485, G297) and its places brought under the checks (final check agent)
- PR 485 was merged while this branch was being checked. The files merged without a conflict, but the new checks found eight
  places in it, so main would have turned red on the day this branch goes in. Generated index and the what-gets-in page rebuilt.
- IDEA-116: its page, findings list and decision read by a second person, and the changed row on the what-gets-in page read
  again; `eda.md` now says which day its states use; its recorded look is on the list of recorded numbers.
- The study's code built the names of five short rates that only its second look would read. The names are written out (same
  list) and `study.yaml` declares the window that look would have read, as never opened. The known lists did not grow; its notebook was rebuilt by its own tool.
- No verdict, gate, p-value or trial count changed; the page of IDEA-116 itself was not edited.
- Status: COMPLETE
