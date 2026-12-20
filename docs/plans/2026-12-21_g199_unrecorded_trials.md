# G199: trials that ran and are not in a ledger — findings and back-fill plan

<!-- 2026-12-21: created by researcher session spare-4 (research lead's goal G199). Findings and a plan only: no ledger
row was written, nothing was re-run, no gate or config changed. Every computed number is in the json of the same name,
made by the script of the same name from a read-only connection to the ledger. -->

**Seven runs that their own records call a counted look or a trial have no ledger row: one look (G41), one holdout run
(G138) and five allocator rungs (G144). Adding them flips no recorded verdict.** The two recorded passes stay passes. The
count that matters next is the base book's: its manifest says 29 trials, and with these runs it is 34 or 39.

Three things for you to decide are in section 6. No question for the owner comes out of this, because no verdict flips.

## 1. The cases

Searched: every study log, look file, plan, FINDINGS log and `study.yaml` since 2026-11-01, the tracker, the cards, the
306 pull requests opened since 2026-11-01, and the logs on the open branches. Saved screen runs were matched to the ledger
by spec hash: 29 run folders, 29 recorded screens, the same 29.

**Table 1. Counted by their own record, no ledger row.** *How to read it:* the fourth column is what the rule in force said
that day, the last is what I propose. *What it says:* two cases are clear, and the five rungs are a conflict between two
written rules.

| run | when (SGT) | what its record says | the rule in force that day | proposed |
|---|---|---|---|---|
| **G41**, IDEA-071: one predictive look, P7-3 (PR 197) | 2026-12-03 14:36 | "EDA predictive look, counted" (`real_curve/look.json`); t -2.28 | **A counted test.** DX42: a P7 look "is written to the signal ledger as one row ... so it enters that family's BH pass and `n_trials` like a screen" (`knowledge/shared/eda/predictive.py`) | one `signal_ledger` row, `EDA_LOOK`, family `ts_momentum` |
| **G138**, IDEA-095: the holdout run, 2022-01 to 2025-09 (PR 316) | 2026-12-15 21:08 | "It is a **trial**: it uses up the 2022 to 2025-09 holdout"; "5 looks at the holdout"; FAIL | **A counted trial.** DX136, step 3: "it is run there once. That run is the trial and the only verdict" (`RESEARCH_PHILOSOPHY.md` §3a) | one `experiment_ledger` row, and 5 in the base book's declared count |
| **G144**, IDEA-096: rungs R1 to R5 on the training years (PR 322) | 2026-12-16 11:21 to 11:28 | "One trial per rung, R1 to R5", fixed in the plan before any run; `"trial": true` on five log lines | **Two rules disagree.** DX136, steps 1 and 2, in force three days earlier: on data to 2021-12-31 "These runs are not trials"; in the book, "Still no trial". The plan, written after DX136, counts them | honour the plan: five `experiment_ledger` rows, and 5 in the base book's declared count |

On G144: the plan was committed before the runs and is the stricter of the two, and P2 says a rule is not moved after the
answer is seen. Its own deflated Sharpe already used five (0.73). This is the charter's open question O1 ("count, or only
log?"); the proposal settles these five rungs, not O1.

On G41: the reason given for no row, "the signal ledger cannot hold a non-trial look" (PP-077), does not hold for a card.
`EDA_LOOK` rows existed from 2026-11-30, and rows 28 to 31 were written on 2026-12-01 and 02, before this run. What was
missing: `run_look` could not compute this look's statistic, and no other command writes a row.

**Table 2. Counted by hand in a plan, a card or a manifest. No back-fill proposed.** These counts live in text. Nothing
reads them, so the next spec's author must remember them.

| run | what the record says | where the count is held |
|---|---|---|
| G120, 16 on/off variants of the base book (PR 282, before DX136) | "The book's formal n_trials rises by 16 (13 -> 29)" | `base_book_v1/manifest.yaml`, `n_trials: 29`: done |
| Crude curve replication, 8 variants (2026-11-17) | "The eight variants above count in its `n_trials`" | IDEA-060's card, for a later spec; none exists |
| IDEA-070, lag-1 autocorrelation of the momentum spread (2026-12-02) | lead's ruling: "it counts as one look in the `xs_momentum` family for any later spec that uses a factor-momentum gate" | the close memo of `etf-theme-xs` and the card; no t was saved |
| G38, ML demo on the 104 ETFs (PR 194) | "Any later card that uses these features on this panel counts this look" | its plan; G46's triage counted it by hand, with G41's |

**Read real returns, but no rule made them a trial.** The machine-learning studies G49, G50, G55 and G59 have no card and
keep a look log ("Each first view of a real result is a look and goes in the look log", `ml_research_process.md`). The same
goes for the drawdown-leader scan, 174 candidates and one confirmation.

**Sandbox under DX136: correctly uncounted.** On main, 24 run logs since 2026-12-13 hold 545 lines. Six are marked as
trials: G144's five and G138's one (its `kind` says "holdout trial"). The logs on open PRs 303, 309, 367 and 380 hold none.

**Before the window, not judged:** five reviews of June 2026 ran with no ledger (three saved files say
`ledger_available: false`). The specs of those three files were run again on 2026-11-07 under the same hash, and those
runs are recorded.

## 2. The other direction: rows with no line on a card

All 78 `signal_ledger` rows and the 5 `experiment_ledger` rows were matched.

| rows | what is missing |
|---|---|
| 55, 56 (looks on IDEA-092) | **The card is not on main.** It sits on the open PRs 286 and 303 |
| 5, 6 (IDEA-047, VIX and realised-vol gates, FAIL) | the card has no `*screen:*` line; a triage line mentions the FAIL without a row or hash |
| 4, 9 (IDEA-037's gate PASS, IDEA-001's bond gate FAIL) | no `*screen:*` line, but a `*role:*` line gives the result |
| 16, 19, 48 (IDEA-036, 048, 086) | the line reads PROVISIONAL where the ledger says FAIL. By design: a verdict on a gate must not move the card. A reader can take it for an unfinished run |
| `experiment_ledger` row 1 (`sector_rotation_v1`, run `a569ee6c`) | no saved run folder. The same spec was run again on 2026-11-07 (row 4) |

Every other row has its card line, and `eda check` finds ledger, look file and `eda.md` in agreement for the 17 cards it
read. It does not cover IDEA-058 (carded before EDAs were required) or IDEA-092 (not on main).

## 3. What each back-fill would change

**Method.** The script replays the ledger's own correction (Benjamini-Hochberg: the more tests a family has had, the smaller
a new p-value must be). It returns all 78 recorded adjusted p-values exactly, largest gap 0. Then it puts each missing run at
its real time and replays again. The line a screen must meet is an adjusted p of 0.067.

**Table 3. The bar of the next spec in the family.** *How to read it:* the t a new spec needs, before and after. *What it
says:* where a run is filed, and with which p, matters more than whether it is filed.

| missing run, family | specs in family | t needed, if entered at p = 1 | t needed, if entered at its own p | recorded values that cross 0.067 |
|---|---|---|---|---|
| G41, `ts_momentum` | 20 → 21 | 1.85 → 1.87 | 1.85 → 1.87 | none of 17 that move |
| G138, `defensive_vol` (the card's) | 9 → 10 | 2.21 → 2.25 | 2.21 → 2.25 | no later row |
| G138, `multi_asset_risk_parity` | 2 → 3 | 2.01 → 2.13 | 2.01 → 2.13 | no later row |
| G144, `rates_curve` (the card's) | 7 → 12 | 1.83 → 2.04 | 1.83 → **1.74** | none of 3 that move |
| G144, `multi_asset_risk_parity` | 2 → 7 | 2.01 → 2.39 | 2.01 → **1.64** | no later row |
| IDEA-070's look, `xs_momentum` | 4 → 5 | 1.93 → 2.01 | no p saved | no later row |

- **Never enter a book's own Sharpe as a p-value.** The five rungs earned a Sharpe of 0.47 to 0.56 over cash, so each looks
  "significant" (p 0.03 to 0.05). That is the return of holding bonds, stocks and gold, not skill. Entered that way, five
  more tries would make the next test *easier*.
- **The card's family is wrong for the ladder.** An allocator over five asset classes filed under `rates_curve` would raise
  the bar for curve ideas that have nothing to do with it.
- **The two recorded passes.** `duration_carry_ts_idea049` (recorded adjusted p 0.0209) reads 0.0098 on today's family and
  0.0167 with the five rungs at p = 1: a pass each way. `cond_trend_gate_equity_rp` (0.0270) sits in a family no missing run
  belongs to. The recorded values stay as they are (DX52).
- **The 27 recorded fails.** An extra row at p = 1 can only raise an adjusted p, so no fail can turn into a pass. The last
  recorded screen (row 48, 2026-12-11) also ran before the two book runs.

**Table 4. The books.** The deflated Sharpe asks for more the more versions were tried.

| what | at the count used | at 34 (adds G138) | at 39 (adds G138 and G144) | verdict |
|---|---|---|---|---|
| G138's holdout run, Sharpe 0.15: bar to pass | 1.91 (18 tests) | 2.06 | 2.09 | FAIL at every count; even one test asks for 0.85 |
| A new base book judged over 20 years: Sharpe to pass, `novel` | 0.87 (29) | 0.89 | 0.90 | no such run exists |
| R1's deflated Sharpe, 2010 to 2021 | 0.73 (5) | 0.35 | 0.33 | not a gate; no rung was promoted |
| `rp_trend_book_v1`, two recorded runs: deflated Sharpe | 0.71 and 0.64 (10), gate 0.95 | lower | lower | fails already |

G138 counted the family at 13 + 5 = 18. The manifest had stood at 29 since 2026-12-13, so the honest number that day was
34. The FAIL is the same.

## 4. How a late entry can be recorded without inventing anything

**Today no command can do it.** `signals ledger` only lists. `SignalLedger.record(...)` passes its fields straight to the
table, so it accepts a back-dated `created_at`, and it refuses any field that says the row is late (tried on a scratch copy:
`'recorded_late' is an invalid keyword argument`). `TrialLedger.record` cannot set a time. Both tables require a hash and a
time, and these runs never had a spec hash. A row written by hand today would look like an ordinary row.

**Needed first, one small PR (mine if you say so):**

1. Three nullable columns on both tables, through `core/models.py` and `core/db_migrations.py` (which already adds columns
   this way): `recorded_late` (default 0), `ran_at` (the time as the run's own log wrote it) and `source_ref` (PR, commit,
   path).
2. One command, `python -m alpha_research.signals ledger-late <entries.json>`, dry by default, `--write` to record. It
   refuses a row unless `source_ref` names a committed file that gives back the hash, `ran_at` equals the time in that file,
   and the key is not in the ledger yet.
3. Rules the command holds:
   - `created_at` is the moment of writing, never the run's time.
   - The key is `log:` plus the sha256 of the exact log line (or the look file). It cannot be taken for a spec hash, and
     anyone can recompute it.
   - What the run did not save stays empty: `bh_adjusted_p`, `n_family_specs`, the deflated Sharpe of R2 to R5.
   - A p-value is entered only if it is the statistic of a screen or a look. For anything else it stays empty, which the
     ledger reads as 1.

**The seven rows are written out in full** in the json, under `proposed_rows_not_written`. In short:

| table | key fields | from |
|---|---|---|
| `signal_ledger` | `eda:IDEA-071:P7-3`, `ts_momentum`, `EDA_LOOK`, clock 2021-12-31, IC -0.104, t -2.28, p 0.989 | PR 197, `c61a401e` |
| `experiment_ledger` | `best_book_g138_candidate`, FAIL, Sharpe 0.150, 18 declared | PR 316, `67ccbab5` |
| `experiment_ledger` × 5 | `modular_base_book_r1` to `_r5`, BASE or NOT_PROMOTED, Sharpe 0.562, 0.537, 0.536, 0.475, 0.545, 5 declared | PR 322, `89e70238` |

**Then**, once that PR is merged: it also cuts the proposed rows out of this json into the entries file named below. Run the
first command, read the dry run, then the second. Neither the command nor the entries file exists today.

```bash
python -m alpha_research.signals ledger-late docs/plans/2026-12-21_g199_late_entries.json
```
```bash
python -m alpha_research.signals ledger-late docs/plans/2026-12-21_g199_late_entries.json --write
```

## 5. What today's readers would do with these rows (tried on a scratch copy)

| reader | the seven rows as proposed | the five rungs put in `signal_ledger` instead |
|---|---|---|
| process audit, checks 1, 3 and 4a | pass | **all three fail**: no spec file, no pre-check, not in the index |
| scoreboard, week of 2026-12-14 (when they ran) | 0 trials | 0 trials |
| scoreboard, week of 2026-12-21 (when written) | 0 trials | 5 trials, in the wrong week |
| `eda check IDEA-071` | **holds** until `p7_looks.json` and the count line in `eda.md` say 1; same PR | ok |
| trial count of the next `base_book` review | **29, unchanged** | 29, unchanged |

Two gaps this shows:

- **A ledger row does not raise the base book's count.** The review takes the larger of the number declared in the manifest
  and the specs recorded under the *same* strategy name. Runs of the same book under other names are never added up. The only
  thing that counts them is the declared number, so `base_book_v1/manifest.yaml` must be raised by hand (29 → 39). The
  number is outside the spec hash.
- **The charter promises more than the code does.** GL-3 and the config (`rigor.n_trials_rule`) say the count adds "the
  screened specs of each signal family used". No code reads that key, and the review never opens the signal ledger. Both
  recorded books typed the sum in by hand.

The scoreboard also shows 0 trials for the week of 2026-12-14, when six runs called trials took place: it reads
`signal_ledger` only.

## 6. For you to decide

| | question | my recommendation |
|---|---|---|
| 1 | Record the seven late rows as in section 4? | **Yes**, after the small PR. The five rungs go in `experiment_ledger`, not in `rates_curve` |
| 2 | Raise the base book's declared count from 29 to 39? | **Yes.** It costs little (a Sharpe of 0.90 instead of 0.87 over 20 years) and settles it before a design exists. If you read DX136 strictly for G144, the number is 34 |
| 3 | Make the review add up related runs, so this is not done by hand? | **Yes, as its own goal**: a `trial_family` field in the manifest, and GL-3's rule either built or reworded. Changing the count changes what a gate asks, so its config part needs the owner's word |

**Not covered.** The Notion Experiments list was not compared. A run nobody logged or committed cannot be found this way.
The counts of table 2 were quoted, not recomputed.

**Check it again** (reads only; the last command must print the same checksum before and after):

```bash
PYTHONPATH=. python docs/plans/2026-12-21_g199_unrecorded_trials.py --db ibkr_analytics.db --runs data/backtest_runs
```
