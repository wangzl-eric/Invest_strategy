# Inventory and plan: the gate before a trial becomes qualitative (DX165)

*2026-12-21, researcher session rf-team-g160-bond-state, goal G193. Committed before any change. Read at origin/main 45dddf59.*

DX165 (owner by voice, 2026-12-21, as passed on by the lead): the computed pass chance is abolished. Before a trial there is only an economic analysis. If it makes sense, go straight to the EDA and the backtest;
with no economic support, no work. It replaces DX161, DX130, DX126 and the powered-trials metric of DX44. The PR waits for the owner's word.

## 1. Every place that computes, requires, reads or refuses on a pass chance

| # | Place | What it does today | Change | Blast radius |
|---|---|---|---|---|
| 1 | `signals/precheck.py` item 4 `prior_power` | every pre-check answers "a written prior and a power estimate" | schema 3: item 4 is `economic_case` | `spec-check` skill, `tests/unit/test_signals_precheck.py`, the shared test fixture. The five saved files (schema 1 and 2) keep their own list and still load |
| 2 | `signals screen`, `signals condition` | refuse without a `clear` pre-check. They never read `prior.json` | none | through item 4 only |
| 3 | `lead prior` (CLI and `write_prior`) | writes `prior.json`, prints powered / not powered | a refusal that points to the pre-check; the writer goes | `lead/prior.py`, its tests. PR 368 (open) adds a universe check to `write_prior`; that hunk falls away in the merge, the screen makes the same check |
| 4 | `lead power` | prints a chance from the planted-signal tables | the same refusal | `test_research_lead.py` |
| 5 | `lead/prior.py`: `pass_probability`, `load_power_table`, `power_table_path` | read the tables | stay, for replays only | four files of three finished EDAs import them (IDEA-058, 083, 084), and two tests of the saved tables |
| 6 | `lead scoreboard` | trials, powered, with prior, expected passes, passes | trials and passes; the rest goes | nothing else reads its output (the lead's tools were searched) |
| 7 | `lead/plan.py` | a trial goal without `pass_probability` is an invalid plan; holds the 10% and 20% lines | the requirement and the lines go. The field stays readable, so saved plans still load | the lead's `current.json`; `handover.py` prints the field when it is there |
| 8 | `lead deliverable --level card` | asks for a written prior and a `lead power` number | both items go. The thesis check, live source, no repeat, EDA plan and card cap stay | `test_lead_deliverables.py` |
| 9 | `lead deliverable --level spec` | asks for `prior.json` | the item goes; the pre-check item stays | the same |
| 10 | EDA template `eda.md` section 6 "Prior and power" | free text; no code reads it | "Economic case": the four links and the one-sign check | new EDAs only. `eda_plan.md` already asks for the chain; P7 looks are unchanged |
| 11 | Skills `spec-check` (item 4, item 7), `quick-screen`, `failure-review` | send the writer to the tables, the line and a "rough prior" | item 4 rewritten; the pointers go | `idea-card` and `adversarial-review` name no chance: no change |
| 12 | `docs/guides/strategy_pool_workflow.md`, `strategy_thesis.md` | the same | the same | text |
| 13 | `RESEARCH_PHILOSOPHY.md` section 3a, step 3 | "its power on the untouched years is written down" before the one holdout run | that clause goes | DX136 stays: one frozen design, one run. The lead's message does not name DX136: flagged on the owner page |
| 14 | `METHODOLOGY.md` GL-13, SP-1; GL-10 | the pre-trial line; "its chance to pass written first" | rewritten in place | `check_methodology.py`, `test_check_methodology.py` if it counts lines |
| 15 | `docs/plans/2026-12-20_methodology_reading.md` O3, table 5 | O3 closed by DX161; `prior.min_pass_probability` 10% | O3 closed by DX165; the value goes | text |
| 16 | Designs of 2026-11-30 (lead), 2026-12-01 (team) | describe the prior, the line, the metric | marked superseded, with the date | text |
| 17 | `alpha_research/planted` | generates the tables | code stays (gate calibration is O4, not decided); two sentences that say new priors read them are corrected | generated files are not touched |
| 18 | `factory_config.yaml` | no key holds a pass chance | **none** | no config change in this PR |
| 19 | `audit` | reads pre-checks, not priors | none | runs on both schemas |
| 20 | `CLAUDE.md` | two commands and the `lead/` line | **not edited** (a session does not change its own instructions on another session's word). The new text is in the PR for the owner | the owner's word for the PR should name it |
| 21 | `~/.claude/research-lead/` (charter, RESEARCHER.md, reviewer prompt) | "a pass chance before every trial" | not in the repo: the lead's files | listed in the report |
| 22 | Recorded `prior.json` (9), cards, studies, calibration files, G127's and `base_book_v1`'s files | history | **none** | section 3 |

`prior.json` beside G127's design and `base_book_v1` is not read by any gate. Their "do not run" notes rest on DX154 and DX132, which are owner decisions of their own.

## 2. The replacement

Pre-check item 4, `economic_case`. The checker reads the thesis and the EDA plan and says:

1. the thesis is specific enough to be wrong: who pays, why it lasts, when it fails;
2. the chain who → pressure → trace → returns is written, on the card or in the EDA plan;
3. one line: `Economically supported: yes` or `Economically supported: no`, from the view of an informed sceptic, with the reason.

`no`, or a missing chain, is a `hold`. The code refuses a finding without that line, and a `no` that is not a `hold`. No number is asked for.

**Nothing else is loosened.** The thesis, the EDA before a screen, honest `n_trials`, the family bar, the weekly trial budget and the independent pre-check stay as they are. Tests pin each one:
a recorded screen without a pre-check, with a hold, with another `n_trials`, without a thesis or without its EDA item is still refused; the family bar and the plan's cap give the same answers as before.

## 3. Nothing recorded changes

`2026-12-21_g193_recorded_unchanged.py` saved, before the change, the hash and file of 32 specs, 4 pool manifests, 5 pre-checks (status, holds, "clears the spec now"), 7 priors under the research tree and all 78 rows of the signal ledger.
It is run again after the change; any difference fails.

Two specs hold a schema-2 `clear` and no recorded run (`auction_cycle_ts_idea074`, `macro_announcement_ts_idea075`). Both declare screen rule set 2, so the screen refuses them whatever the pre-check says. No old `clear` can be spent on a new trial.

## 4. The owner page

`docs/plans/2026-12-21_pretrial_gate_qualitative.md`, in Chinese: what goes, what comes, what stays, and every card that was stopped or held only on a pass chance, with one line on its economic case as the card states it.
*Only* is read from the card: a card whose close also rests on a real look, a broken chain link or missing data is listed separately, with that reason.

## 5. What differs from this plan (added after the build)

- The charter came into force on main (G190, DX164) while this was built. GL-13 and SP-1 are now rewritten in a charter in force.
- `lead prior` and `lead power` both refuse with exit code 2 (the lead had left refuse or remove open).
- `python -m alpha_research.lead plan-check` calls the live plan invalid, on goal kinds and statuses outside its schema. That was so before this change and has nothing to do with the pass chance.
- After the independent check (G195, PR 377): an economic case without a reason is refused; a check under schema 1 or 2 dated from 2026-12-21 on clears nothing; the owner page counts 8 cards, not 10 (IDEA-061 and IDEA-067 also have an open data question) and asks about the DX136 clause.
- PR 368 (tradable universe) will conflict in `lead/prior.py`, `test_research_lead.py` and the tracker. In `prior.py` this branch wins: `write_prior`, which PR 368 edits, no longer exists.
