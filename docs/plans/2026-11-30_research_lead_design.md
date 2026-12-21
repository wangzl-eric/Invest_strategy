# Research lead (UP-24, owner decision DX44): design

2026-11-30. Decision: DX44 in the Notion Decisions database. Work item: UP-24.

## 1. Why

On 2026-11-30 the owner said the research factory still needed them at every step and was not
scaling its output. A review of the last three weeks found three causes. None of them is too few
agents:

- **Silent outages.** From 2026-11-20 to 11-29 about 28 scheduled research runs failed (usage limit,
  then network errors), and so did the daily owner report. Nobody was told. Week 48 had 2 commits on
  `main`.
- **Capacity built but unused.** UP-6 built the futures screen path on 2026-11-17, and no screen has
  used it.
- **Owner-gated decisions with no default.** UP-8 named five gate settings the owner might
  reconsider (2026-11-17). Nothing was decided, and nothing followed up.

DX44 adds one manager layer. It has decision rights, a default when the owner does not answer, and
one output metric.

## 2. What DX44 decided

| Topic | Rule |
|---|---|
| Who plans | A research lead agent plans each week (Saturday 09:00 SGT, with a Monday 09:00 follow-up). It replaces the PM daily email, the Saturday project sync, the Saturday research review, and the autopilot's own goal choice. |
| The lead decides alone | Weekly goals, the research/build mix, triage closes, new cards, merging its own PRs, build work on accepted RF items (amends DX23's no-build rule), sign-off of free-source data at WARN with no FAIL, task frequencies and usage budget, and the weekly trial cap within 1–5. It keeps a log of pain points across the research process and fixes them when it plans. |
| Owner only, never defaulted | Gates and kill thresholds, n_trials rules and the embargo, any spending, promotion to paper or live, quarterly direction. |
| Questions | At most 3 a week. If one is unanswered after 48 hours, the lead acts on its recommendation, logged and reversible. Owner-only topics never default. |
| Metric (**superseded 2026-12-21, DX165**: the scoreboard counts trials and passes) | Powered trials a week: a trial counts if its pass probability from the UP-8 power curves is at least 20% (**10% for a prior written from 2026-12-13 01:30 SGT, owner decision DX130**; an older prior keeps 20%). Also tracked: gate passes and the book-vs-60/40 gap (DX26). Predicted and actual pass rates are reconciled every quarter. |
| Week 1 | The lead picks the focus. It must deliver a decision pack on the five UP-8 gate settings; each stays the owner's call. |
| Self-improvement | The lead may change its own rules (goal rules, executor prompts, mix) after a 4-week baseline. Never gates, n_trials or the embargo. |

## 3. Roles

- **Research lead** (scheduled task `research-lead`).
  - It reads:
    - git: the signal ledger, cards, tracker and research index;
    - its private pain-point log;
    - Notion through saved views (the SQL query quota is small).
  - It writes:
    - the weekly plan (private);
    - the scoreboard page and up to 3 questions (Notion);
    - its own decisions (Notion Decisions, "Made by" = Lead);
    - a weekly batch sync of Notion Experiments from the ledger;
    - the pain-point log.
- **Executors** (`research-autopilot`, 01:00 and 13:00 SGT).
  - Each run calls `python -m alpha_research.lead next`, works the goal it returns, then records the
    result with `goal <id> --status ... --note ...`.
  - Exit 2 means no plan is in force. The run then chooses its own goal under the DX23 rules, as
    before.
  - Executors stop writing to Notion. Run notes stay in git (`STRATEGY_TRACKER.md`) and the private
    run log.
  - An owner Goal row in the Research Inbox that the plan does not carry yet is taken by the next
    run (DX18 stands), so a goal the owner sets mid-week does not wait for Saturday. The lead folds
    what is left of it into the next plan.
- **Owner.**
  - Answers at most 3 questions a week.
  - Owns the red lines in section 2.
  - Can override any lead decision in Notion.

## 4. The weekly plan

The plan lives outside the repo, because it holds owner questions and the run budget:
`~/.claude/research-lead/plan/current.json` (`RESEARCH_LEAD_PLAN` overrides the path). Its schema
and checks are in `alpha_research/lead/plan.py`, so the lead that writes it and the runs that read
it agree.

| Field | Rule |
|---|---|
| `issued_at` | With a timezone. A plan issued more than 9 days ago is stale, and the runs fall back. A plan dated more than an hour ahead is invalid (a typo), and the runs fall back too. |
| `week_start` | A Monday (SGT): the DX23 week the plan was issued in, or the next one. |
| `trial_cap` | 1–5 (DX44). It applies to the DX23 week's count of new spec hashes in the ledger. |
| `mix` | `research` and `build` shares of executor runs, adding up to 1. |
| `goals` | Worked in order. Kinds: screen, condition, review, replication, eda, data, triage, card, build, fix, study. A screen or condition goal states its `pass_probability`. Status: open, done, blocked or dropped, plus the latest run's note. |
| `questions` | At most 3. Topics gates, n_trials, embargo, spending, promotion and direction are owner-only and have no default. Every other question names `default_after`, at least 48 hours after `asked_at`. A defaulted question records `defaulted_at`, no earlier than `default_after` and not in the future. |

`next` skips screen and condition goals once the week's trial cap is used, and holds them until the
plan's `week_start`: a plan written on Saturday for the next week leaves the weekend runs to
non-trial goals. If the ledger cannot be read, it holds trial goals. A catch-up run from Monday to
Friday, when no plan is in force, writes the plan for the current week, so that week's trial budget
is not held until the next Monday.

## 5. Pass probability before every trial (`prior.json`) — superseded

> **Superseded on 2026-12-21 (owner decision DX165).** No pass chance is computed before a trial. The gate is the
> pre-check's `economic_case` (`.claude/skills/spec-check/SKILL.md`); `lead prior` and `lead power` refuse. The text
> below is kept to read the recorded `prior.json` files.

Before a recorded quick screen or conditional screen, the executor runs:

    python -m alpha_research.lead prior <spec> --ic <expected IC> --ic-source "<where it comes from>"

This writes `prior.json` beside the spec. The executor commits and pushes it with the spec, before
the pre-check. How the file is built:

- The writer gives the expected IC and its source. The pass probability is read off the generated
  UP-8 tables (`docs/calibration/UP-8_planted_signal_results.md`):
  - the quick-screen table for a `signal.yaml`;
  - the conditional-gate table for a `condition.yaml` on a signal judged on delta IC, using the
    in-regime IC.
  - Since UP-26 (2026-12-01) a quick screen is read on the table of the gate rule set the spec
    declares: rule set 1 on the UP-8 tables, rule set 2 on
    `docs/calibration/UP-26_rule_set_2_screen_power.md`. The file records `gate_rules` and names
    the table in `method` and `source`. The conditional test has no rule sets. A spec that does
    not declare the config's current screen rule set gets no prior.
- The spec gives the scope (cross-sectional or time-series), the number of names and `n_trials`.
- The studied universe nearest in breadth (12, 18 or 104 names, on a log scale) stands in for the
  spec's own. The note says when breadth differs by more than 2× or the asset class is not ETFs.
- The IC is interpolated linearly between the studied ICs. Above the largest studied IC, that IC's
  power is used.
- `n_trials` picks the column: `power`, `power_n3` or `power_n7`. Past the largest studied count,
  `method` notes that power is overstated.
- A test the tables do not cover (a book-based condition judged on Sharpe or crisis months) takes a
  manual probability with written reasoning, marked `manual`. A test the tables cover never takes a
  typed probability: the command refuses it, and the scoreboard does not count a manual prior on a
  quick screen.
- The command refuses once the ledger already has a trial at that spec hash.

Known limits:
- Other specs already in a BH family can raise the bar beyond the declared `n_trials`.
- The UP-8 markets are simulated ETF-like returns.

The quarterly comparison of predicted and actual pass rates shows whether these limits matter.

## 6. The scoreboard

    python -m alpha_research.lead scoreboard [--weeks 6] [--json]

Each row is a DX23 week, Monday 00:00 SGT (Sunday 16:00 UTC) to the next Monday:

- **Trials**: spec hashes whose first ledger row falls in the week. A re-run is not a new trial,
  and neither is a research-pack re-run (`<hash>:rerunN`, verdict `HELD:...`), whose held verdict
  waits for the owner.
- **Powered** (superseded 2026-12-21, DX165; no longer counted): trials with a prior for that spec hash, committed before the trial ran, at a pass
  probability at or above the pre-trial line.
  - The line is 10% for a prior written from 2026-12-13 01:30 SGT (owner decision DX130) and 20%
    for an older one (DX44). `powered_min(written_at)` in `alpha_research/lead/plan.py` reads it off
    the prior's own `written_at`, so no past week changes. The scoreboard prints each trial's line.
  - It is one line for signals, conditioners and the base book (DX126). `lead prior` writes the file
    for a signal or a condition only. The prior of a formal review is written by hand against the
    same line.
  - The line decides which idea gets a trial. It changes no gate, no trial cap and no recorded
    verdict.
  - Every committed version of every `prior.json` is read and matched on the spec hash alone. A
    prior rewritten for a later spec still counts for the earlier trial, and moving a spec folder
    or renaming its id after the trial changes nothing.
  - A prior committed only after the trial does not count, and neither does a prior never
    committed.
- **Passes**: trials whose latest verdict is PASS. (Expected passes, the sum of registered probabilities, and the
  quarterly calibration check went with DX165.)

Not counted here:
- Formal reviews and gate passes. The lead reads these from the pool.
- The book-vs-60/40 gap. UP-12 is not built, so the lead reports it as "n/a" until it assigns that
  work.

The DX21 freeze on new reporting features does not block this table: DX44, approved by the owner,
requires the metric.

## 7. Notion's role

Notion becomes the control plane only:
- a charter page (goals, budget, delegation, red lines; the owner edits it);
- a weekly scoreboard page with up to 3 questions;
- the Decisions database, where "Made by" is Owner or Lead (empty means the owner).

Run logs and experiment detail stay in git. At go-live:
- Executors stop writing to Notion.
- The process audit's check 4b, which compares the ledger count with the Notion Experiments count,
  moves to the lead's run after its weekly Experiments sync. Executors run the audit without a count,
  so check 4b reports "not run" there by design.
- The RF-AUTO run log was archived and trimmed on 2026-11-30 (ARCH-RFAUTO).

## 8. Failure modes

| Failure | What happens |
|---|---|
| The lead's run fails or the Mac sleeps through it | The local ops watchdog retries a failed run the next morning (08:20 SGT), and the Monday run does the full Saturday run when no plan is in force. Past 9 days the plan goes stale and the executors fall back to DX23 behaviour. The next lead run reports the gap first. |
| Plan file invalid | `plan-check` exit 1. The executors fall back and log a pain point. |
| Signal ledger unreadable | `next` holds trial goals and still offers the rest. The scoreboard reports "not run". |
| Owner silent | Non-owner-only questions default after 48 hours, logged in Decisions as Lead and reversible. Owner-only questions wait and are asked again. |
| Usage limits | The lead sets the run budget. Fan-outs stay at 1–2 agents and keep away from the executor slots. |

## 9. Not built here

- Self-improvement of the lead's rules. It starts after a 4-week baseline (DX44).
- The spec-check skill reading `prior.json` (a later, small change to item 4, `prior_power`).
- Code for the pain-point log. It is a private JSONL file managed by the lead's prompt.
- The lead's and executors' prompts. They are scheduled-task files outside the repo, each backed up
  before it changes.
