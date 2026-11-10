# Research Hub Uplift Plan — from a research factory to an AI-scalable research hub

*Created 2026-11-10 by Claude from a read-only review of the repo (`alpha_research/`, the gate
config, the signal and experiment ledgers, the open PRs) and the Notion Project Hub, followed by an
owner Q&A of 12 choices in the same session. Work item `UP-0`; decisions `DX21`–`DX24` in Notion.*

**Status: direction decided by the owner on 2026-11-10; the work packages below (`UP-1`…`UP-10`) are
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
| 1 | Hours, next three months | About 70% research factory including the paper loop, 20% knowledge studies that feed it, 10% dashboard fixes only; no new dashboard features until G5 | DX21 |
| 2 | Reporting and record-keeping features | Frozen until a stream passes the gates unforced; bug fixes and the ledger consolidation allowed | DX21 |
| 3 | Gates | Unchanged. Trials go mainly to documented-tier premia (DSR bar 0.80) and to "does this improve the book" tests, with a power estimate before each trial | DX21 |
| 4 | Data budget | A cap of about $50 a month replaces $0; every purchase needs a written case. `factory_config.yaml` edited 0 → 50 on 2026-11-10 with the owner's approval | DX22 |
| 5 | Futures | Research now (engine economics, long-short screens on the frozen CME history); paper and live trading stay in Phase 6 | DX22 |
| 6 | Universe | Revise the core-pool rule once, re-run it to about 50–60 ETFs, commit with a tracker entry; no ad hoc additions | DX22 |
| 7 | Autopilot cadence | At most about 3 screens a week, each with a written prior; other runs do data, triage and replication | DX23 |
| 8 | Auto-merge | Once CI exists, PRs touching only record paths merge on green CI; code, gates, config and pool state need the owner | DX23 |
| 9 | Notion records | Experiments rows rendered from the git ledger; no per-screen SCREEN work items; RF-AUTO keeps one run log | DX23 |
| 10 | Paper loop | Starts in December, right after Phase 0; the canary (D18) runs as soon as the loop is ready | DX24 |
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

### Phase 3 — Paper loop (December 2026 to March 2027)

| Item | Deliverable |
|---|---|
| `UP-10` | WP-5.2 to WP-5.5 start in December instead of February; the canary runs the dry-run loop as soon as WP-5.3 is ready; the 20-day unattended clock (G5) starts before March. Amends v2 §5 timeline. |

### Phase 4 — Scale out (Q2 2027, only if Phase 1–2 produce an unforced pass)

An always-on host or scheduled cloud runs with a slim research lake; expression-based signal specs
(look-ahead-safe by construction, hashable); the ML `signal_fn` template of WP-2.7.

### Not in this plan

MLflow, a vector database, an agent framework, new report formats, new dashboards.

## 5. Targets

| Metric | 2026-11-10 | March 2027 | November 2027 |
|---|---|---|---|
| Streams passing the gates unforced | 0 | 1, or a written conclusion that this universe cannot | 2–3 |
| Unattended paper-trading days | 0 | 20 (G5) | continuous |
| Records written by the agent per test | about 10 | 1, rest generated | 1 |
| Research PRs open more than 24 hours | 8 | 0 | 0 |
| Trials per week | about 14 | 3 or fewer, each with a written prior | budgeted per quarter |
| Planted-signal recall at Sharpe 0.7 / null false-pass rate | not measured | measured | ≥ 80% / ≤ 5% |

## 6. Open owner actions

1. Merge the #106–#113 stack (RF-AUTO decision 1) and sign off the 2026-11-09 FRED re-ingest.
2. ~~Say whether the `research-autopilot` scheduled prompt may be changed to the weekly trial budget.~~
   Done 2026-11-10 (owner's go in chat).
3. ~~Approve the `factory_config.yaml` edit `data.budget_usd_month: 0 → 50` (`UP-7`).~~ Done 2026-11-10.
4. Accept or drop each of `UP-1`…`UP-10` in Notion (Proposed → Not started).

## 7. Limits of the review

Read-only. The unit suite was not run. The dashboard, Flex and knowledge code were sized but not
read in depth. The 7% figure in §1 is an estimate from the plan's own DSR table, not a simulation;
`UP-8` replaces it with a measurement.
