# Research Hub Uplift Plan — from a research factory to an AI-scalable research hub

*Created 2026-11-10 by Claude from a read-only review of the repo (`alpha_research/`, the gate
config, the signal and experiment ledgers, the open PRs) and the Notion Project Hub, followed by an
owner Q&A of 12 choices in the same session. Work item `UP-0`; decisions `DX21`–`DX24` in Notion.
Extended 2026-11-11 with five gaps the owner named and 12 more choices (§8; `DX25`–`DX29`,
`UP-11`…`UP-15`), plus the owner's confirmation of the book route's pass test the same day.
Amended later on 2026-11-11 by `DX31`: no paper trading until a strategy is effective (§9).*

**Status: direction decided by the owner on 2026-11-10 and 2026-11-11; the work packages (`UP-1`…`UP-15`) are
*Proposed* in Notion and start only when the owner accepts each one.** This plan amends
`EXECUTION_PLAN.md` v2 where it says so (§4); everything else in v2 stands. Gates, kill thresholds
and risk limits are unchanged and stay owner-only.

This is a plan for research design and engineering. It is not advice on what to trade.

## 1. What the review found

| Fact (2026-11-10) | Why it matters |
|---|---|
| 26 quick and conditional screens in the signal ledger, 2 PASS (7.7%); the screen passes at a BH-adjusted p ≤ 0.067 | The pass rate is about what the threshold lets through by chance. Neither PASS became a stream: duration carry got an adversarial no-go (DX8); the trend gate sits in a book the gates killed (DX12). |
| Pool: `rp_trend_book_v1` candidate (native Sharpe ≈ 0.5, verdict FORCED), `sector_rotation_v1` retired | No strategy has passed the gates unforced. |
| `EXECUTION_PLAN.md` §3.4: a novel strategy with 10 trials needs Sharpe 0.88 over 15 years for DSR ≥ 0.95; `RESEARCH_PHILOSOPHY.md` §1 expects 0.4–0.8 per strategy | A strategy whose true Sharpe is 0.5 would show 0.88 about 7% of the time (standard error ≈ 0.26 over 15 years). Each extra trial raises the bar, so more screens on the same universe lower the chance that a real edge passes. |
| Core pool: 28 long-only ETFs; 7 of the 12 equity names are US styles | VERDICT-014 to 016 (written by the autopilot) already conclude that this universe leaves little room for timing or cross-sectional signals. |
| 95 PRs merged since 2026-10-01; `alpha_research` ≈ 42k lines, of which `research_pack` 5.8k and `execution` 0.5k | Build speed is not the constraint. The paper loop is the largest unbuilt piece. |
| The trial ledgers (`signal_ledger`, `experiment_ledger`) live in a gitignored SQLite file inside an iCloud-synced folder | Every DSR and BH number depends on them; they have no history or backup in git. The data layer already solved this with `docs/data/ledger.jsonl`. |
| No GitHub Actions; 8 open research PRs, #112 carrying five others; 20 worktrees, about 300 branches | Main is stale: its idea queue still offers IDEA-051, 052 and 036, already screened on unmerged branches. The owner is the merge step. |
| Each test writes about ten records (spec, report, notebook, fail test, tracker entry, card status, verdict, Notion experiment, Notion work item, index) | Record-keeping grows linearly with trials and is written by hand by the agent. |

## 2. What "AI-scalable" means here

Running more backtests is the wrong thing to scale: on a fixed opportunity set it spends the
statistical budget and lowers the pass probability of a real edge. The hub scales three other things.

1. **Breadth** — more distinct things worth testing: a wider tradable universe, short legs through
   futures, data that unblocks cards.
2. **Triage** — killing weak ideas before they cost a trial: power estimates, prior-art lookup,
   lessons from past verdicts.
3. **Operations** — one record per test with every view generated from it, CI that lets safe PRs
   merge without the owner, and a paper loop that turns research into a track record.

The owner sets the agenda and approves promotions; nothing else should need the owner.

## 3. Owner decisions (2026-11-10)

| # | Topic | Decision | Notion |
|---|---|---|---|
| 1 | Hours, next three months | About 70% research factory including the paper loop, 20% knowledge studies that feed it, 10% dashboard fixes only; no new dashboard features until G5. *Amended by DX31 (§9): the paper-loop share goes to research until a strategy passes.* | DX21, DX31 |
| 2 | Reporting and record-keeping features | Frozen until a stream passes the gates unforced; bug fixes and the ledger consolidation allowed | DX21 |
| 3 | Gates | Unchanged. Trials go mainly to documented-tier premia (DSR bar 0.80) and to "does this improve the book" tests, with a power estimate before each trial | DX21 |
| 4 | Data budget | A cap of about $50 a month replaces $0; every purchase needs a written case. `factory_config.yaml` edited 0 → 50 on 2026-11-10 with the owner's approval | DX22 |
| 5 | Futures | Research now (engine economics, long-short screens on the frozen CME history); paper and live trading stay in Phase 6 | DX22 |
| 6 | Universe | Revise the core-pool rule once, re-run it to about 50–60 ETFs, commit with a tracker entry; no ad hoc additions | DX22 |
| 7 | Autopilot cadence | At most about 3 screens a week, each with a written prior; other runs do data, triage and replication | DX23 |
| 8 | Auto-merge | Once CI exists, PRs touching only record paths merge on green CI; code, gates, config and pool state need the owner | DX23 |
| 9 | Notion records | Experiments rows rendered from the git ledger; no per-screen SCREEN work items; RF-AUTO keeps one run log | DX23 |
| 10 | Paper loop | ~~Starts in December, right after Phase 0; the canary (D18) runs as soon as the loop is ready~~ Replaced on 2026-11-11 by DX31 (§9): no paper trading, and no canary, until a strategy is effective | DX24 → DX31 |
| 11 | Host | Repo moves out of the iCloud folder; the Mac stays the host; an always-on host is decided in Phase 4 | DX24 |

## 4. Plan

Dates assume the owner's 5–10 hours a week and small PRs (`EXECUTION_PLAN.md` §2 conventions apply).

### Phase 0 — Stabilise (to 2026-11-24)

| Item | Deliverable |
|---|---|
| owner | Merge the #106–#113 stack. From then on: one PR per run, no PR carries another. |
| `UP-1` | Research ledger as an append-only JSONL in git; SQLite ledgers rebuild from it with identical BH and `n_trials` results; `RESEARCH_INDEX.md` and Notion Experiments render from it. |
| `UP-2` | GitHub Actions: lint, unit suite, the integrity checks. Then record-only auto-merge (decision 8); the exact path list goes to the owner in the PR. |
| `UP-3` | Move the repo, lake and DBs to a non-synced folder; update scheduled tasks, launchd jobs and Claude project paths; prune merged worktrees and branches. Needs the owner present. |

### Phase 1 — Widen before testing more (to January 2027)

| Item | Deliverable |
|---|---|
| `UP-4` (first part) | **Done 2026-11-10** on the owner's go: the autopilot's scheduled prompt carries the weekly trial budget (3 screens a week, Monday to Sunday SGT), a written prior before any trial, and non-trial goals (data, triage, replication, cards). The week of 2026-11-09 already had 7 screens, so the next screen can run from 2026-11-16. |
| `UP-5` | Core-pool rule revision and re-selection to about 50–60 ETFs; ingest, verify, sign off. |
| `UP-6` | Futures economics in the native engine (multipliers, variation margin, rolls, integer contracts; dollar-exact tests for ES and CL); research-only manifests may trade futures; long-short trend and carry screens on the frozen CME history. Amends v2: WP-6.1's engine work moves from Phase 6 to now. |
| `UP-7` | Data purchase-case template; data requests ranked by cards unblocked; the `factory_config.yaml` budget edit (owner-approved). |

### Phase 2 — Triage, lanes and calibration (December 2026 to February 2027)

| Item | Deliverable |
|---|---|
| `UP-4` (rest) | A written triage before any trial: power estimate, one-sign check (VERDICT-014), prior-art lookup. A card that fails triage closes without a trial. |
| `UP-8` | Planted-signal harness: synthetic signals of known strength and pure noise through the screen and the formal review, outside the trial ledger; monthly recall and false-pass report. |
| `UP-9` | Agent lanes with separate prompts and permissions: librarian (reports and papers to cards), triage, screener, adversary (fresh context, never the author), data engineer. Lanes hand over through the ledger and card status. |

### Phase 3 — Paper loop (no date; starts after the first unforced pass — DX31, §9)

| Item | Deliverable |
|---|---|
| `UP-10` | ~~WP-5.2 to WP-5.5 start in December instead of February; the canary runs the dry-run loop as soon as WP-5.3 is ready; the 20-day unattended clock (G5) starts before March. Amends v2 §5 timeline.~~ **Dropped 2026-11-11 (DX31).** WP-5.2 to WP-5.5 keep their own work items and start when a strategy has passed the gates unforced and the owner promotes it to paper. |

### Phase 4 — Scale out (Q2 2027, only if Phase 1–2 produce an unforced pass)

An always-on host or scheduled cloud runs with a slim research lake; expression-based signal specs
(look-ahead-safe by construction, hashable); the ML `signal_fn` template of WP-2.7.

### Not in this plan

MLflow, a vector database, an agent framework, new report formats, new dashboards.

## 5. Targets

| Metric | 2026-11-10 | March 2027 | November 2027 |
|---|---|---|---|
| Streams passing the gates unforced | 0 | 1, or a written conclusion that this universe cannot | 2–3 |
| Unattended paper-trading days | 0 | none before a pass (DX31; was 20, G5) | continuous once a strategy has passed and the 20-day clock (G5) has run |
| Records written by the agent per test | about 10 | 1, rest generated | 1 |
| Research PRs open more than 24 hours | 8 | 0 | 0 |
| Trials per week | about 14 | 3 or fewer, each with a written prior | budgeted per quarter |
| Planted-signal recall at Sharpe 0.7 / null false-pass rate | not measured | measured | ≥ 80% / ≤ 5% |

## 6. Open owner actions

1. Merge the #106–#113 stack (RF-AUTO decision 1) and sign off the 2026-11-09 FRED re-ingest.
2. ~~Say whether the `research-autopilot` scheduled prompt may be changed to the weekly trial budget.~~
   Done 2026-11-10 (owner's go in chat).
3. ~~Approve the `factory_config.yaml` edit `data.budget_usd_month: 0 → 50` (`UP-7`).~~ Done 2026-11-10.
4. Accept or drop each of `UP-1`…`UP-10` in Notion (Proposed → Not started). `UP-10` was dropped
   on 2026-11-11 (DX31, §9).

## 7. Limits of the review

Read-only. The unit suite was not run. The dashboard, Flex and knowledge code were sized but not
read in depth. The 7% figure in §1 is an estimate from the plan's own DSR table, not a simulation;
`UP-8` replaces it with a measurement.

## 8. Additions of 2026-11-11 — five gaps the first plan did not cover

The owner named five gaps and answered 12 further choices (Notion `DX25`–`DX29`). Work packages
`UP-11`…`UP-15` are *Proposed*. Constraints kept: gates, kill thresholds and risk limits are
unchanged; the DX21 reporting freeze applies (`UP-12` reorders numbers the review already computes).

### 8.1 Owner decisions

| # | Topic | Decision | Notion |
|---|---|---|---|
| 12 | Programme review trigger | The earlier of 2027-06-30 or the 40th screen after the clock starts | DX25 |
| 13 | Universe for the rule | The clock starts only when the wider ETF pool (`UP-5`) and long-short futures research (`UP-6`) are both usable | DX25 |
| 14 | Success | Either one stream passes the candidate-to-paper gates unforced, or the whole book beats a vol-matched 60/40 after costs on a test written down in advance | DX25 |
| 15 | If the rule fires | The planted-signal harness (`UP-8`) decides: the funnel misses real edges → owner gate review; it detects them → conclude no edge here, alpha trials stop, the book runs as a risk-parity core with tested overlays | DX25 |
| 16 | Headline number | Book Sharpe minus the Sharpe of the tradable (trailing-vol) vol-matched 60/40, with the return and drawdown gaps beside it; the hindsight-scaled match is the second line; no new statistic | DX26 |
| 17 | "The book" until something is in paper | The allocator book over every non-retired pool entry, labelled "candidate book, not traded" | DX26 |
| 18 | Trials on inputs with no live source | Allowed, flagged: the written prior names each such input and the monthly cost of restoring it | DX27 |
| 19 | Where the live-source check blocks | Hard stop at promotion to paper (and live), like the tradability check; screens and reviews only show the status | DX27 |
| 20 | Untestable ideas at intake | Still carded, but the card names the exact dataset or instrument it waits for and stays out of the queue; cards the autopilot writes on its own must be testable now | DX28 |
| 21 | Existing unvalidated cards | One re-triage pass as a non-trial goal; no new card field beyond the blocker name | DX28 |
| 22 | Second, fresh-context check | A light check on every spec before its trial; a full check on every PASS before adversarial review | DX29 |
| 23 | Its authority | Hold, never rewrite: it can stop a trial from being spent or mark a PASS held for the owner; it never edits a spec, re-runs a test or changes a verdict | DX29 |
| 24 | Pass test of the book route (confirmed 2026-11-11) | On one final run of the candidate book (embargo included), against the tradable vol-matched 60/40 from the same native replay: Sharpe gap ≥ +0.10, maximum drawdown no worse, crisis-month mean better. Frozen from this date | DX25 |

### 8.2 `UP-11` Programme stop rule (DX25)

Strategies have kill thresholds; this gives the programme one.

- **Clock start.** The later of: the revised core pool signed off (`UP-5`), and the first long-short
  futures screen runnable (`UP-6`). Recorded as a dated tracker entry and a Notion decision. If the
  clock has not started by 2027-03-31, that delay goes to the owner as its own decision.
- **Fires** at the earlier of 2027-06-30 or the 40th screen recorded in the trial ledger after the
  clock start, unless a success has been recorded.
- **Success (either).**
  - *Stream:* a formal review returns PASS on the final run (embargo included), not FORCED.
  - *Book:* on one final run of the candidate book (embargo included), against the tradable
    vol-matched 60/40 from the same native replay: Sharpe gap ≥ +0.10, maximum drawdown no worse,
    crisis-month mean better. The +0.10 mirrors the tolerance pre-registered for
    `rp_trend_book_v1`. **The owner confirmed this test on 2026-11-11 (decision 24); it is frozen**
    and changes only by a new dated owner decision made before the final run. All three conditions
    must hold. It is a programme-level test: no strategy gate reads it.
  - A success sets a new review date six months later.
- **If it fires.** Read the harness (`UP-8`), which must have reported by 2027-04-30:
  - recall at a planted Sharpe of 0.7 below 80%, or false passes above 5% → the funnel cannot see
    what it is asked to find. The owner holds a gate review (owner-only), and one more window of the
    same length runs under whatever the owner decides.
  - otherwise → conclusion: no edge detectable at daily frequency on this universe under our gates.
    Alpha trials stop (autopilot trial budget 0). A programme-level verdict is written to
    `knowledge/brain/VERDICTS.md`. The book runs as the risk-parity core with the tested overlays,
    judged by the headline of §8.3. Research continues only on conditioners and risk for that book
    and on instrument classes the owner names. The hours split of DX21 is revisited.
- **Where it lives.** A `programme_review:` block in `factory_config.yaml` (owner-approved edit,
  with a tracker entry) so the dates and counts are numbers, not prose. The weekly review carries
  one line: clock started or not, screens used of 40, days left.

### 8.3 `UP-12` Book against a vol-matched 60/40 as the headline (DX26)

- **The number.** Book Sharpe minus the Sharpe of the tradable vol-matched 60/40 (scaled each
  rebalance by trailing 252-day vol), both from the native replay at design capital, after costs.
  Beside it: the CAGR gap and the maximum-drawdown gap. Second line: the same against the
  hindsight-scaled match. All of it is already in `benchmark_portfolio.json`
  (`streams.book`, `streams.mix_vol_matched_ex_ante`, `streams.mix_vol_matched_ex_post`).
- **Today's value** (run `d8cba4eb`, `rp_trend_book_v1`, candidate book, not traded): Sharpe 0.52
  against 0.54, a gap of −0.02; CAGR 2.9% against 3.1%; maximum drawdown −7.0% against −7.3%;
  crisis-month mean −0.2% against −1.0%. The book does not beat a vol-matched 60/40 on Sharpe; it
  is better in crisis months.
- **Where it goes first.** The summary of `02_BACKTEST_REPORT.md`, `03_PROFESSIONAL_REPORT.md` and
  the research-pack review report for any manifest that declares `benchmark_portfolio`; the
  formal-review rows of `RESEARCH_INDEX.md`; the first line of the weekly review and the weekly
  digest (`WP-2.5`).
- **Rules.** A book-level manifest (allocator entrypoint) must declare `benchmark_portfolio`.
  Presentation only: no gate reads the headline, and `rp_trend_book_v1` keeps the hindsight match as
  the reference for its pre-registered P1–P3. The weekly-review scheduled prompt changes only on the
  owner's go.

### 8.4 `UP-13` Live-source check before paper (DX27)

- **Status from the record, cost from a register.** A dataset is *live* when its ingest ran within
  its cadence, read from the data ledger (`docs/data/ledger.jsonl`); a frozen dataset is caught even
  if nobody flags it. A committed register (`config/data_live_sources.yaml`) adds, per lake dataset:
  source, cadence, publication lag, monthly cost, and for a frozen one the date and how to restore
  it. Initial entries: ETF bars, FRED, events, auctions and GDELT are live and free; the three CME
  datasets are frozen at 2026-10-23 with the restore cost to be set by a purchase case (`UP-7`).
- **Resolution.** A spec's or manifest's inputs `(kind, ids)` → the facade's datasets for that kind
  (`quant_data/research.py: KINDS`) → status. Derived kinds (`option_features`,
  `futures_range_vol`) inherit from the datasets they read.
- **Where it is used.**
  1. Written prior: each input with no live source is named with its monthly restore cost. The
     trial may run.
  2. Screen verdicts and review reports: one status line ("live inputs 2 of 3; frozen:
     futures_curve").
  3. `pool.set_state(…, "paper" | "live")`: a fail-closed check beside `_assert_tradable`. It
     refuses when any declared input is not live or the register is missing.
  4. Daily ops (`WP-5.3`): the same function as the pre-flight; a stale input puts the book in
     degraded mode (hold and alert).
- **Tests.** A synthetic register; an ETF-and-FRED manifest promotes; a manifest that reads
  `futures_curve` is refused.

### 8.5 `UP-14` Idea intake matched to what can be tested (DX28)

- **Blocker on the card.** A card whose data is `reachable` or `gap`, or that trades something
  outside the tradable set, adds `blocked by` to its `*card:*` line: the lake dataset slug or source
  it waits for, or the instrument class and the work package that would bring it (for example
  `instrument: country ETFs (UP-5)`, `instrument: index futures (UP-6)`). The integrity check
  requires it for every card that is not `in_lake`. This is the only new card field.
- **Ranked requests.** `python -m alpha_research.ideas blockers` lists blockers by the number of
  cards each one holds back, weighted by queue score. This is the ranked data-request list that
  `UP-7`'s purchase cases start from.
- **Intake.** Owner ideas (Inbox, chat) are always carded, with the blocker named. Cards the
  autopilot writes on its own must be testable now: data `in_lake`, tradable through the core pool.
  The `idea-card`, `read-industrial-report` and `read-to-learn` skills emit the blocker. The
  autopilot prompt changes only on the owner's go.
- **One re-triage pass.** A non-trial autopilot goal sorts the 43 unvalidated cards into: testable
  now, waiting on a named dataset, waiting on a named instrument, not testable (with the reason).
  No trials. When a blocker clears, its cards move to `in_lake` and enter the queue.

### 8.6 `UP-15` A second, fresh-context check (DX29)

Today one agent writes the card, the spec, the code and the verdict. Two checks by an agent that
sees only the files, never the author's reasoning.

- **Check A — every spec, before its trial.** Inputs: the card, the spec, the signal function, the
  written prior, the ledger. A fixed checklist:
  1. look-ahead: inputs are point-in-time, the truncation-invariance test covers the function,
     nothing is pre-shifted;
  2. `n_trials` counts the family's specs in the ledger, the variants the spec names, and forks;
  3. the test matches the thesis: horizon, time-series or cross-sectional, universe, baseline, and
     the one-sign check;
  4. the prior is stated with its source, and inputs with no live source are listed;
  5. the spec is committed and pushed.
  Output `precheck.json` beside the spec (spec hash, commit, checker session, `clear` or `hold`,
  findings). A recorded screen refuses to run without a `clear` precheck for the current spec hash.
  On `hold` the trial is not spent; a corrected spec is a new spec and the variant counts.
- **Check B — every PASS, before adversarial review.** The checker runs `research_pack check`
  itself, re-computes the scores for a sample of dates from the spec's description alone and
  compares them with the saved stage, audits the signal and any new feature code for look-ahead,
  survivorship and unit errors, and confirms the data status (provisional datasets, universe).
  Output `postcheck.json`. On `hold` the Experiments row is marked held, RF-AUTO lists it under
  "awaiting owner", and adversarial review does not start — the mechanism the autopilot already
  uses for a held re-run.
- **Authority.** Hold, never rewrite. It never edits a spec, re-runs a test or changes a verdict.
- **How.** Two skills (`spec-check`, `result-check`) run in a fresh subagent that receives file
  paths only. At 3 screens a week this is at most three short checks plus one per PASS. `UP-15` is
  the first lane of `UP-9`, delivered early and without waiting for `UP-1`.

### 8.7 Placement and targets

| Item | Phase | Why there |
|---|---|---|
| `UP-15` check A | Phase 1, before screens resume | Protects the 3 trials a week from avoidable waste |
| `UP-12` | Phase 1 | Small; makes every later book report answer the standing question first |
| `UP-14` | Phase 1, with `UP-7` | The ranked blockers are the input to purchase cases and to `UP-5` |
| `UP-13` | Phase 3 prerequisite | Must exist before anything is promoted to paper |
| `UP-11` | Config block before the clock starts (January 2027) | Needs `UP-5`, `UP-6`; `UP-8` must report by 2027-04-30 |
| `UP-15` check B | Phase 2 | Needed only when a PASS occurs |

| Metric | 2026-11-11 | March 2027 | 30 June 2027 |
|---|---|---|---|
| Book Sharpe minus tradable vol-matched 60/40 | −0.02 (candidate book) | reported first in every book report | ≥ +0.10 for the book route to success |
| Programme clock | not started | started, screens used of 40 shown weekly | success recorded, or the rule fires |
| Unvalidated cards with a named status | 0 of 43 | 43 of 43 | — |
| Specs run without a clear pre-check | all | 0 | 0 |
| Strategies promotable with a frozen input | not checked | refused at promotion | refused at promotion |

### 8.8 Open owner actions added

5. ~~Confirm the book route's criterion (§8.2: Sharpe gap ≥ +0.10, drawdown no worse, crisis months
   better) before the clock starts.~~ Done 2026-11-11: confirmed as proposed and frozen (decision 24).
6. Say when the autopilot prompt may take the intake rule (`UP-14`), and when the weekly-review
   prompt may lead with the headline (`UP-12`). The pre-check (`UP-15`, Check A) is done: built in
   PR #116 and added to the autopilot prompt on the owner's go on 2026-11-11.
7. Accept or drop each of `UP-11`…`UP-15` in Notion.

## 9. Amendment of 2026-11-11 — no paper trading until a strategy is effective (DX31)

Later on 2026-11-11 the owner decided that the paper loop does not run while no strategy is
effective, and that the ops-only canary goes too (Notion `DX31`; it replaces item 1 of `DX24` and
supersedes `D18` of `EXECUTION_PLAN.md` v2).

- **What "effective" means here.** A pool entry that passed the formal review gates without
  forcing. This is Claude's reading of the owner's words, recorded in `DX31` for the owner to
  correct.
- **What stops.** `UP-10` is dropped. `WP-5.2` to `WP-5.5` (execution session, daily ops,
  reconciliation, phase gate) have no calendar date: they start when a strategy has passed and the
  owner promotes it to paper. No risk-parity canary runs the loop before that, in December or in
  February 2027. The order and reconciliation flow is first exercised with the first effective
  strategy, so `G5` (20 unattended days) follows that strategy instead of March 2027.
- **What it frees.** The paper-loop share of the DX21 hours goes to research. Data that would be
  bought only to keep inputs live for paper trading (for example a CME top-up after the 2026-10-23
  session) is not needed until then; research needs history only.
- **What does not change.** Gates, kill thresholds and risk limits; the DX25 stop rule, its dates
  and the book-route test; `UP-13` (the live-source check must exist before anything is promoted to
  paper); the allocator (`WP-5.1`), which the candidate-book headline (`UP-12`) already uses; the
  repo move out of the iCloud folder (`DX24` item 2, `UP-3`).
- **Left as is, for the owner.** `factory_config.yaml` still carries `ops.canary_strategy`; nothing
  in the code reads it. Config edits are the owner's, so the line was not touched.
