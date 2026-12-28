# Research team (UP-28, owner decision DX53): design

2026-12-01. Amends the research-lead design (`2026-11-30_research_lead_design.md`, DX44) and decision D16
of EXECUTION_PLAN v2 (persona teams retired). Amended 2026-12-02 by owner decision DX54: what a researcher
hands over at each level and at the end of a theme (section 13).

**Amended 2026-12-21 by owner decision DX165:** no pass chance before a trial. Where this design asks for a pass
probability, a written prior, `lead power`, `prior.json` or powered trials (sections 6, 7, 12 and 13), read the
pre-check's `economic_case` instead; the trial cap, the EDA and the other items stand.

Status: the charters are on file, the old executor is paused, and the team goes live when the owner starts
the lead session. The two code checks in section 8 are not built yet.

## 1. Why

- Six weeks of the old setup produced 21 trials, none of them powered.
- The lead's first weekly plan held three research goals (a triage, a card, an EDA) and five build or fix
  goals, with a trial cap of 1. The owner: "研究主管好像没有安排很多研究任务".
- One generic executor cannot scale. It holds one goal at a time, runs twice a day, and forgets its topic
  between runs.
- The lead was a scheduled task that started fresh at every run. The owner could not talk to it, and
  nobody checked its plan.
- The owner asked for three things: a second agent that reviews and discusses the lead's work; a lead that
  hires researchers, each owning a research project; and a lead that exists over a long horizon. The model
  is the H1-2026 orchestration, with a lead who talks to front-line researchers and assigns their work.

## 2. What DX53 decided

1. **Lead.** A long-lived session the owner can talk to at any time, as close to a human team as the app
   allows. Its memory is its state folder. Timers wake it for each shift.
2. **Researchers.** One session per research theme (a group of related ideas). Each owns its theme from
   cards through the EDA to the screen. The lead may run up to 10 researcher sessions. Short jobs go to
   temporary subagents.
3. **Reviewer.** A fresh-context agent checks the lead's weekly plan, roster changes and stop-or-continue
   calls on themes. It can hold them. One round of discussion; what stays unresolved goes to the owner.
4. **Models.** Lead and reviewer on Fable; researchers on Sonnet or Opus by task. No spending. The first
   week measures how many researchers the allowance carries.
5. **Trials.** The weekly cap is unchanged (the lead sets 1 to 5, default 3), and so is the stop rule DX25.
   More researchers means more cards, EDAs and replications feeding the same number of trials.
6. **Reporting.** Researchers report to the lead. The lead sends the owner one digest a day in place of the
   per-run emails, with at most 3 questions a week.
7. **Now.** The build starts at once and the `research-autopilot` task is paused until the team replaces it.

Unchanged and owner-only: gates, kill thresholds, risk limits, n_trials rules and the embargo, spending,
promotion, quarterly direction.

Defaults the build set without asking (the owner may change any): start with 2 researchers; a reviewer's
hold stays in force while the owner is silent; the lead merges researcher PRs under the DX4 guard and a
researcher never merges its own; the digest goes out at 09:00 SGT; the four-week baseline before any
self-improvement restarts at go-live.

## 3. What the H1-2026 team taught

The H1 team (`docs/archive/agent_team/`) was retired on 2026-10-23 because the process was heavy and
throughput was zero: 3,133 lines of stage documents came before a 279-line backtest.

| Kept | Dropped |
|---|---|
| A lead who assigns work and talks to researchers directly | Stage documents and multi-round notebooks before any test |
| One researcher owning one project from start to end | Fixed personas per asset class (themes come and go) |
| A separate challenger with the right to stop | Every role on the top model |
| Hard stops before expensive steps | Gates judged by a model: the ledger, the pre-check, the rule sets and `plan-check` now do this in code |

## 4. Roles

```mermaid
flowchart TD
    O[Owner] -- "talks any time, hires with one click" --> L[Lead: long-lived session]
    L -- "assignment: theme file + one-line message" --> R1[Researcher: theme A]
    L --> R2[Researcher: theme B]
    L -.-> Rn[... up to 10]
    R1 -- "report: file + 3-line summary" --> L
    R2 --> L
    R1 -.-> T[Temps: scan, replication, pre-check]
    L -- "plan, roster change, theme stop" --> V[Reviewer: fresh context]
    V -- "clear or hold" --> L
    V -. "unresolved hold" .-> O
    L -- "one digest a day" --> O
```

| Role | Form | Model | Does |
|---|---|---|---|
| Lead | one long-lived session, started by the owner | Fable | plan, roster, assignments, trial slots, merges, digest |
| Researcher | one session per theme, at most 10, own worktree | Sonnet or Opus | cards, EDA, screens, proposals for its theme |
| Temp | a subagent | Haiku or Sonnet | literature scan, replication check, pre-check, a small fix |
| Reviewer | a fresh subagent each time | Fable | checks the lead's plan and roster calls; can hold |

The charters are prompts with local paths, so they live outside the repo in the lead's private folder
(`~/.claude/research-lead/`): `CHARTER.md`, `team/RESEARCHER.md`, `reviewer/PROMPT.md`, `team/roster.json`.
The old lead routine stays as the lead's base routine. The old executor prompt stays as the researchers'
rule book for how research is done; `RESEARCHER.md` says which parts apply.

## 5. How a day runs

- **Shifts (SGT):** 01:00 night shift, 13:00 day shift, 09:00 digest. Saturday 09:00 is weekly planning.
- **A shift:** read usage; read the researchers' reports; record goal results and trial-slot statuses; merge
  ready PRs one at a time; give every free researcher its next assignment; write the shift log.
- **An assignment** is a section of the researcher's theme file plus a one-line message. Messages point to
  files and carry no long text. Since DX54 it names a card and the next level (section 13); the level's fixed
  list replaces a hand-written "Done looks like", and the lead adds only what is particular to the card.
- **A report** is a file plus the same text as the researcher's final message. Its first three lines are a
  fixed summary under 400 characters, because that is what the app passes to the lead.
- **Researchers do research only.** Build and fix goals go to temps unless one blocks a researcher's own
  assignment. An idle researcher is logged as a planning failure.
- **Hiring.** The app lets a session start another session only in a turn the owner's own message started.
  On a timer turn the lead puts up a card, and the owner starts the researcher with one click.

What can wake the lead:

| Wake | Status |
|---|---|
| The owner writes | works |
| A researcher's turn ends (the app continues the lead once none of its sessions is working) | from the app's tool descriptions; many wakes in a row without the owner make the notes wait |
| A session timer | lives only while the app runs; unproven for an unattended, idle session |
| A durable scheduled task (the bell) that messages the lead | unproven |

The lead proves the last two on its first day in the real path and records the result. If neither wakes it,
the bell task runs a relief shift from the state files.

## 6. Trial slots

- The plan's `trial_cap` is the number of screen specs a week across the whole team.
- The lead gives each slot to a named researcher and spec. Before that: the card's EDA is done where DX42
  asks for one, the pre-check will judge its economic case (DX165, 2026-12-21; it replaced the 0.10 pass
  probability of DX130), and the week's ledger count plus open slots
  is under the cap.
- A pre-check hold returns the slot. Unused slots do not carry over.
- With one allocator there is no race between researchers who each count the budget on their own.

## 7. The reviewer

- **Scope:** every weekly plan before it takes force; a hire beyond the first two; a theme stop or a scope
  change; a mid-week change that adds or drops a trial goal.
- **Independence:** a fresh subagent each time. Its prompt is a fixed file plus the path of a request file.
  It gets no summary, no argument and no reassurance, and it checks the subject's hash.
- **Checklist:** research share of the plan; trial goals with an economic case (DX165) and within the cap; no repeat of a closed
  verdict; the allowance; owner-only items untouched; the scoreboard recounted from git and the ledger;
  themes (economic reason, breadth, tradability, stop conditions); honest process.
- **A hold** needs evidence and names what it blocks. Everything else goes ahead, so research never waits
  on a held build item.
- **Discussion:** the lead may reply once in writing; a second fresh reviewer decides. Still held: one
  question to the owner, with no default.

## 8. What enforces what

| Rule | Enforced by | Status |
|---|---|---|
| A screen needs a `clear` pre-check for its hash | code | existing (DX29) |
| EDA before a spec | code (pre-check item 7) | existing (DX42) |
| A recorded PASS is never screened again | code | existing (DX52) |
| Plan schema, trial cap 1 to 5, at most 3 questions | code (`plan-check`) | existing (DX44) |
| The lead starts a session only on the owner's turn | the app | existing |
| A plan takes force only after a `clear` review or the owner's word | charter | **code to follow** (`plan-check`) |
| The week's screens stay within the cap and each maps to a slot | charter | **code to follow** (audit check) |
| Each level's deliverable is complete before the lead merges it | code (`lead deliverable`) | new (DX54) |
| A theme holds at most 2 cards that wait for an EDA conclusion | code (card level; `lead team` exits 1) | new (DX54) |
| One EDA conclusion a week per researcher | `lead team` shows it; the Saturday digest explains a miss | new (DX54) |
| A theme ends in a close memo or a proposal, with a share report | code (`lead deliverable --level final`) | new (DX54) |
| At most 10 researcher sessions; a researcher never merges | charter | not enforced by a check |
| Timers wake the lead unattended | n/a | **unproven** until the first-day test |

## 9. Usage

- The team shares the owner's allowance. A busy shift can lock the owner out of their own chats, so the day
  shift stops giving out work earlier (60% of the 5-hour window) than the night shift (85%).
- The lead logs usage at the start and end of every shift. The first Saturday digest states what one
  researcher-shift costs and how many researchers the allowance carries.
- On 2026-12-01 the weekly Fable allowance was 81% used with nearly four days to the reset, so the lead may
  have to run on Opus in its first week.

## 10. Failure modes

| Failure | Guard |
|---|---|
| The lead session dies or the app restarts | all state is in files; a new session takes over with the same start line; the bell is durable |
| Timers do not wake an idle lead | the relief shift |
| Messages are held because permission modes differ | researchers start in the lead's mode; the lead creates the bell itself |
| Researchers collide on shared files | the lead reserves IDEA numbers and serialises ingests, screens and merges; append conflicts keep both sides |
| The team eats the allowance | the shift limits above; week 1 measures before any hire beyond 2 |
| The reviewer rubber-stamps or blocks everything | holds need evidence and name what they block; a calibration log records whether each hold was right |
| The same idea under two themes | reviewer check on repeats; the card's correlation family |
| The lead's context grows | messages are pointers to files; compaction loses nothing that is on file |

## 11. Not built here

- `plan-check` refusing a plan without a matching `clear` review.
- The audit check on trial slots and the roster.
- The first two themes are a proposal in the roster (the theme-pool ETF cross-section and the CME
  futures-root cross-section, matching plan goals G2 and G3). The lead writes the theme files.

## 12. How it is judged

Two and four weeks after go-live: cards, EDAs and powered trials per week, recounted from git and the
ledger, against the six weeks before (21 trials, none powered), and EDA conclusions per researcher a week
against the floor of one (DX54). If the team produces no more than the old
setup, the lead says so and says what to cut.

## 13. Deliverables (owner decision DX54)

The owner's answers of 2026-12-02: five fixed levels with a script check; the researcher recommends after an
EDA and the lead decides; at least one EDA conclusion a week per researcher; a theme ends in a proposal or a
close memo, and in both cases a share report of the research process.

### The five levels

The lead names a card and the next level. The researcher hands over that level's deliverable in one PR, and
the lead runs `python -m alpha_research.lead deliverable <card> --level <level>` before the merge. A missing
item goes back to the researcher; the lead does not fix it.

| Level | Deliverable | What the check reads |
|---|---|---|
| `card` | the IDEAS card and its EDA plan | thesis (IDEAS integrity), `*card:*` line, live-source status, "Not a repeat:", the card in `themes/<theme>/theme.yaml`, `eda_plan.md` committed, at most 2 cards of the theme waiting for an EDA |
| `eda` | the EDA conclusion | the EDA gate (`knowledge.shared.eda check`), `eda.md` section 8 with exactly one recommendation (spec / conditioner / narrow / close), a reason and a date, `study.yaml` complete, the card's `*eda:*` line stating the recommendation |
| `spec` | a spec ready to screen | the lead's decision in `eda.md` allows it (conditioner means a `condition.yaml`), `idea_ids`, `thesis:`, `gate_rules:`, the EDA gate with the spec, a `clear` pre-check for the spec as it is |
| `screen` | the recorded verdict | the ledger row, `research_pack check`, `failtest.json`, the card's `*screen:*` line and status |
| `proposal` | after a PASS: the adversarial review | a recorded PASS among the card's specs, `proposal.md` with a dated header and GO / NO-GO, the card's status after it |

A trial still needs a slot from the lead (section 6); the `spec` level does not give one.

### After the EDA

The researcher writes the recommendation and its reason in `eda.md` section 8. The lead writes the decision
at the next shift (`Lead decision: <one of the four> (lead, YYYY-MM-DD)`). A `close` or `conditioner`
decision goes in the daily digest, and the owner can overrule it.

### Pace

- At least one EDA conclusion per researcher per week. `python -m alpha_research.lead team` counts them from
  the dates in section 8; the Saturday digest names a miss and its reason.
- At most two cards of a theme wait for an EDA conclusion. The card-level check refuses a third, and
  `lead team` exits 1 while a theme is over the cap. Cards are not counted otherwise.
- Trials stay inside the weekly cap the lead sets (1 to 5).

### The theme's final deliverables

Each theme has a folder in the repo, `alpha_research/research/themes/<theme>/`, with `theme.yaml` (status,
outcome and every card the theme wrote; the researcher adds a card in the card's PR).

- **A proposal** (`proposal.md`, the adversarial review's go / no-go) when a card passes its screen.
- **A close memo** (`close_memo.md`, 结题书) when the theme stops: *Question and thesis*, *Cards* (each card,
  the last level it reached, its verdict), *What the data said* (each link of the chain supported, refuted or
  undecided), *What is kept* (conditioners, datasets, tools), *Next*.
- **A share report** (`share_report.md`, 研究过程分享报告) with every final deliverable: the research process
  told for a reader outside the team, in Chinese, sections 问题 / 走过的路 / 关键图 / 学到了什么 / 下一步,
  every card named, at least three figures saved in the folder and taken from the EDA panels and research
  packs, every number traceable to its file or ledger row. It is written from the saved artifacts; no new
  reporting code (DX21).

`python -m alpha_research.lead deliverable --theme <theme> --level final` checks the outcome, the memo or the
proposal, and the share report.

## 14. Decisions of 2026-12-05 (DX77 to DX85)
<!-- 2026-12-05: added by the research lead. -->
- **DX77.** Every researcher session runs on Opus 5.5 at max effort (amended by DX91 and DX94, section 16); zelin-mode reaches researchers through the
  `CLAUDE.md` import. This replaces "Sonnet or Opus per theme" in section 2.
- **DX79 and DX80.** ML studies follow one process (ML EDA, model validation, result evaluation) and hand over one
  results page. The text is in `docs/guides/ml_research_process.md` and in the researcher manual.
- **DX81.** A process change also updates the related guides, instructions, templates, indexes and trackers in the
  same piece of work (`CLAUDE.md`, "Workflow Changes: Keep Docs and Files in Step").
- **DX82.** A negative control's line applies to the metric within ETF and test year; a feature built from past labels
  is left out of the control's model and covered by a code check (process guide, B4).
- **DX83.** Idle researchers whose PRs are merged are archived; the checked literature basis of the ML process is in
  `docs/guides/ml_research_literature.md`.
- **DX84.** The B4 draw-count rule reads: each side of the band is at least 2.5 standard errors of the mean across
  draws (the first wording did not say full width or half-width).
- **DX85.** Every method, statistic or control comes with its intuition in plain words wherever it is reported; the
  standing list is the section 直觉理解 of `docs/guides/ml_research_literature.md`.

## 15. Decisions of 2026-12-06 (DX86, DX87)
<!-- 2026-12-06: added by the research lead. -->
- **DX86.** The research lead works around the clock; the bell also rings at 17:00 SGT (01, 05, 09, 13, 17, 21). The
  account usage limit stays the only stop (DX76).
- **DX87.** Whether an ML model can time is read on the book's timing term (Lo's split), with its interval. AUC is a
  description: within ETF and test year an earlier event's label window is a later event's feature window, so the
  statistic does not read 0.5 on random-walk prices (0.365 for a 63-day momentum score). It sits next to a
  random-price reference (the fitted model on sign-flip worlds). The 0.49 to 0.51 line stays the negative control's
  line. Process text: `docs/guides/ml_research_process.md` (results page item 1, B4, C1, C2).

## 16. Decisions of 2026-12-07 (DX88 to DX94)
<!-- 2026-12-07: added by the research lead. -->
- **DX88.** The lead may spend Databento's free credits on the data research needs most. It prepares and verifies
  the data, runs the EDA, and reports whether research improves. G56 bought `cme_ext` and `cme_fx`; the owner
  signed both off the same day.
- **DX89.** ML hyperparameters stay at G49's fixed settings by default. Tuning is allowed only when the capacity
  curve shows room, and only by nested walk-forward: an inner purged CV picks the setting on the label's log loss,
  the search space is fixed first, and every run counts as looks. G59's curve was flat, so G60 was dropped.
- **DX90.** For the week to the reset on 2026-12-12 18:59 SGT, the day line (DX55) is suspended. Only the weekly
  92% line and the 5-hour lines stop new assignments, and two or three researchers run at once.
- **DX91.** Researchers stay on Opus 5.5, at high effort to explore (cards, EDA plans and runs, data, diagnostics,
  studies) and max effort to finalize (a trial, a formal review, a final report or close memo). Amends DX77;
  superseded by DX94.
- **DX92.** Four directions from the week of 2026-12-07:
  - futures positioning (CFTC COT) applied to ETFs (G61, IDEA-073);
  - event and mechanical flows in ETFs (G62, IDEA-074);
  - ML features, not models (G63);
  - term structure on the 39 CME roots, EDA only until a free live source exists (G64, IDEA-067).
- **DX93.** Every strategy report opens with the strategy's raw Sharpe against cash (DTB3 / 252 per session), its
  return per year and its max drawdown, beside the same three numbers for a simple SPY hold with the same beta.
  The gates are unchanged and read none of it. Module `alpha_research/backtests/reporting/raw_sharpe.py`; the
  screen's own `/ 360` cash (G6, PR #199) never reaches this line.
- **DX94.** Every researcher runs on Opus 5.5 at high effort for all work, finalization included (a trial, a
  formal review, a final report or close memo). DX91's max tier is gone; a researcher runs at max only on the
  owner's word. Amends DX91 and DX77. The owner, word for word: "把研究员effort降到high".

## 17. Decisions of 2026-12-27 and 2026-12-28 on sessions, models and effort (DX209, DX215, DX220)

- **DX209.** A researcher whose work is finished is archived; a new task gets a new session.
- **DX215.** Model and effort are chosen by the kind of job and named for every helper, never inherited: a script where no
  judgement is needed; Sonnet at medium for searches, repairs of named sentences and page text from a finished table;
  Sonnet at high for programs, pages and a words-only second reading; Opus at high for an independent check of numbers,
  economic reading and research design.
- **DX220.** Only the lead session runs at max effort; every researcher session runs at high. Replaces the max settings
  given to single researchers since DX94. The owner, word for word, by voice: "只有你放到最高，然后其他的可以放高".
