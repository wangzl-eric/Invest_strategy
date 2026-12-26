# Research methodology

<!-- G180 (DX157). The ten principles were accepted by the owner on 2026-12-20 (DX158). In force since 2026-12-20 (DX164).
     Checked by scripts/check_methodology.py, which is not wired into pre-commit yet. -->

**In force since 2026-12-20 (DX164).** The owner accepted the ten principles (DX158) and asked for the switch. Where an older rule file says otherwise, this file holds; a line marked `open:` keeps what was in force before, until the owner answers that question.

Decide a new case from the principles. Write a new rule only when no principle decides it, and then replace or merge an old one. The glossary defines each term once. A stage page lists only what a principle cannot give: a named procedure, or who decides. Each line ends with the decision it came from and the check that enforces it, or **no check**. Where a glossary or stage line is looser or narrower than a principle, the line holds until the owner changes it.

- `[cfg: key]` points to a value in `alpha_research/research/factory/factory_config.yaml`. No value is written here.
- `[no key: name]` marks a value that has no config key yet. Today's values are listed in `docs/plans/2026-12-20_methodology_reading.md`.
- `open: O1` marks a line that stays as it is in force today until the owner answers that question in the same page.

## Principles

**P1. Say who pays and when it stops, before you look at returns.**
*Why:* A pattern with no payer has no reason to last. And once returns are seen a story can be fitted to any of them, so the chain and its failure conditions are written first and checked link by link.
*Case:* IDEA-097 said the yield-curve slope trends for months. Its predictive looks were good (t 3.2), but the trend link was not in the data (variance ratio 0.93). The card was closed on the link, and no trial was spent.

**P2. Fix the question, the rule and the pass line before you see the answer, and do not move them after.**
*Why:* Once the result is known, every choice leans towards it. A line that moves after the fact measures nothing.
*Case:* IDEA-104's plan said, before its counted looks, that a t-value from 1.0 up to 1.65 means narrow and no spec. The look came in at t 1.03. No spec was written.

**P3. Data that suggested an idea cannot prove it; unread data can prove it once.**
*Why:* Reading data uses it up, whoever read it and for whatever reason. Only unread data can still say no, so it is kept for a named test and opened one time.
*Case:* The 1970 to 1992 test was frozen on years nobody here had read. Nine later studies then read the Treasury in those years, and the test could no longer claim unread data. Held-back years now stand in a register, and a study that plans to read them is refused.

**P4. Count every try, and trust a plateau, not a peak.**
*Why:* The best of many tries looks good by luck alone. A real effect survives a small change of its settings, in sample and out of sample; an overfit one does not.
*Case:* Steepener momentum was scanned over seven lookback windows. The 63-session window gave a Sharpe of 0.51 on the long history; on futures after 2010 it gave 0.40, and every window from 126 sessions up gave about zero. A peak: it was recorded as a negative.

**P5. Evidence is what happened in a market: a decision uses what could be known that day, a description the day it happened, and a wrong idea must be able to fail.**
*Why:* A made-up market shows only what was built into it. A resampled history is one that never took place.
*Case:* The 1970 to 1992 test had a pass chance of 12.3%, read from made-up markets: not evidence. The run is on hold.

**P6. Judge a result by what it adds to the simplest alternative, both at the same volatility, above cash and with their stock-market risk stated: return, drawdown and tail together.**
*Why:* A good number alone may be market exposure, leverage or one quiet period. Only the difference from something anyone could hold shows what the work is worth; a Sharpe alone hides how losses come.
*Case:* IDEA-100's hedged credit premium was real, but inside the book it added 0.10 of Sharpe against a line of 0.30 written first. The card was closed.

**P7. Count only what this account could really have traded.**
*Why:* An edge reaches the account only through real fills, costs, size and a live data source. A backtest that skips one of them reports money nobody could have made.
*Case:* Screens once charged every ETF the same 5 bp, so a thinly traded fund looked as cheap as SPY. Since screen rule set 3 each ETF pays its own measured cost.

**P8. When something fails, find the link that broke before deciding what to do next.**
*Why:* "It failed" teaches nothing, and it closes good ideas together with bad ones. The link that broke, and the cases where it broke, are the next idea or the reason to stop.
*Case:* A switch for bond insurance missed one of its three lines by 0.3 points of drawdown. The review traced the loss to the premium paid in 2000 to 2007, not to the 2008 crash. That became the narrower question of IDEA-104.

**P9. What can lose money, change what a result means, or cannot be undone is the owner's call; the team decides the rest and reports it.**
*Why:* The person who carries the loss decides what can cause it. Everything else must not wait for an answer, or research stops.
*Case:* The daily futures flow features passed their checks, with warnings, for 12 roots and not for three. The owner signed off the 12, and the code refuses the other three.

**P10. A script can rebuild every number from scratch, and each rule has one source; when either changes, every place resting on it is corrected or reread that day; programs check the calculations and rules that matter; each past miscalculation leaves an automatic test.**
*Why:* A number nobody can rebuild cannot be checked; two copies of a rule drift apart. First scripts and tests, then an AI reader, never instead of them.
*Case:* One instruction file gave new specs review rule set 2; the config's current set was 4.

## Glossary

- **GL-1 Chain.** The economic story of an idea, link by link: who must act, under what pressure, what trace that leaves in the data, and what return follows. *Example:* IDEA-097's chain needed the yield-curve slope to trend; that link read 0.93 on the variance ratio, so the chain broke there. *(no decision row · **no check**)*
- **GL-2 Spec.** The pushed file that fixes one test before it runs: `signal.yaml`, `condition.yaml` or a pool `manifest.yaml`. The pushed commit is the pre-registration, and any edit makes a new spec. *Example:* `auction_cycle_ts_idea074_rs3` is the same idea as `auction_cycle_ts_idea074` under screen rule set 3: a new spec and a new trial. *(DX18, DX29 · check: the pre-check needs a pushed spec and lapses on any edit)*
- **GL-3 Trial.** One recorded run of one spec. It stays in the ledger for good. The count behind every deflated statistic is the larger of the number the spec declares and the ledger's, plus the screened specs of each signal family used [cfg: rigor.n_trials_rule]. A recorded pass is not run again; `clock-rerun` shows it at a later date as a diagnostic, outside every count. *Example:* the screen of IDEA-070 is one trial; it cleared the statistical bar, which is not a place in the pool. *(D9, DX52 · check: the review takes the larger count; the screen refuses a recorded pass)*
- **GL-4 Family.** The group of ideas that would move together. Tests are corrected within it, so it is chosen by the economics and never to start a fresh count. *Example:* IDEA-105's rule was to be judged inside `ts_momentum`, with every earlier trend test. *(no decision row · **no check**)*
- **GL-5 Evidence tier.** `documented` or `novel` [cfg: rigor.evidence_tiers], fixed before the first run. It sets how strict the deflated-Sharpe gate is. *Example:* IDEA-063 (TIPS liquidity premium) is carded `documented`. *(D10, DX131 · check: the signal ledger refuses a changed tier; nothing checks that the studies exist)*
- **GL-6 Rule set.** A numbered, frozen list of the conditions, costs and lines that judge a screen or a review [cfg: quick_screen; gates; gate_rules]. A spec declares the current set [cfg: gate_rules.screen.current; gate_rules.review.current] and keeps it for life. A change is a new set, on the owner's word. *Example:* Screen set 3 kept set 2's conditions and changed how books are costed; specs recorded under set 2 keep set 2. *(DX50, DX51, DX95, DX131 · check: screen and review refuse another value; `tests/unit/test_up26_gate_rules.py` pins each set)*
- **GL-7 Training years, validation years, research cutoff.** The training years end at [no key: split.train_end]. The validation years run from there to the research cutoff [cfg: rigor.exploratory_cutoff], where every study, EDA, screen and non-final review stops. Results are shown for both side by side; a change of sign is flagged, not judged. Descriptive EDA panels may read to the cutoff. *Example:* IDEA-097's EDA read nothing after the training years. *(DX42, DX43, DX52 · check: screen, review, EDA loader and study registry refuse later dates · open: O2)*
- **GL-8 Look.** A predictive read inside an EDA: anything that pairs a candidate signal with later returns. It is declared in the plan, reads the training years only, is never repeated, counts as a test, and is capped per card [no key: eda.max_predictive_looks]. *Example:* IDEA-097 used its three looks (signal ledger rows 59 to 61). *(DX42, DX52 · check: `predictive.run_look` and the EDA check · open: O1)*
- **GL-9 Train sandbox.** Fitting and re-trying an idea on the training years, without limit and without counting, with every run logged and shown. A card that used it is judged only on its holdout. Outside the sandbox an idea's own return curve comes only from a recorded test. *Example:* The steepener window scan logged three sandbox runs and counted none. *(DX113, DX136 · **no check** · open: O1)*
- **GL-10 Holdout.** The years after the training years, kept to confirm an idea fitted in the sandbox: one frozen design, one run. They open once per family. *Example:* IDEA-105's holdout design is written and not run, so those years stay closed for that card. *(DX136, DX165 · **no check** · open: O2)*
- **GL-11 Final run.** The one review run that reads past the research cutoff. It happens once and must keep the sign of the result before it [cfg: gates.candidate_to_paper.embargo_sign_consistent]. *Example:* No final run has happened yet. *(D10, DX42, DX43 · check: `review run --final` tests the sign; a second final run is not refused · open: O4)*
- **GL-12 Reserved window.** Years of one market that nobody reads until the named test they are held for has run. They are listed in `knowledge/studies/RESERVATIONS.yaml`, which only the lead edits. *Example:* RES-001 holds 1970 to 1992 for the base book's one run. *(no decision row · check: `python -m knowledge.shared.study_registry check`, on what a plan declares; specs are not covered)*
- **GL-13 Economic case.** The answer to one question before a trial: is there someone with a reason to keep paying for this? It stands when the thesis is specific enough to be wrong, the chain is written, and an informed sceptic would call it supported. It is a judgement in words, and no chance to pass is computed. *Example:* IDEA-075 names its payer: whoever holds the market into a scheduled announcement bears the risk and is paid for it. Whether the pay covers the costs is for the test to say. *(DX16, DX165 · check: the pre-check's `economic_case` in `alpha_research/signals/precheck.py`)*
- **GL-14 Real data.** What a market did, dated when it could be known. A simulated market and a resampled history are not real data; a result from either enters no ledger. A history spliced from two vendors is also a series nobody observed: a test uses one vendor, and a second serves only as a separate data check. Made-up data with a known answer may check code, and nothing else. Real history re-split into in-sample and out-of-sample parts is real data. *Example:* The 1970 to 1992 test's 12.3% pass chance came from made-up markets: not evidence. *(DX146, DX155, DX156 · check: both ledgers refuse a simulated row; nothing else)*
- **GL-15 Costs and fills.** A book decides after the close and fills at the next open [cfg: execution.convention]; a futures book decides on one settle and fills at the next. Returns are measured above cash, with financing and commissions as the config sets them [cfg: costs]. A change smaller than the band is not traded [cfg: execution.no_trade_band_weight]. *Example:* Screens once charged every ETF 5 bp; since screen set 3 each ETF pays its measured cost. *(D11, D13, D20, DX12, DX40 · check: review engine and replay)*
- **GL-16 Replay.** The whole-share run on the native engine, with real fees, at design and first-live capital [cfg: capital.design; capital.first_live]. Promotion numbers come from it [cfg: rigor.promotion_metric_source] and are also shown at the report levels [cfg: capital.report_levels]; the fast backtest only screens. A wide gap between the two makes the verdict provisional [cfg: rigor.replay_vs_vectorized_max_dsharpe; rigor.replay_capital_gap_flag_dsharpe]. *Example:* In the engine check the replay stayed within 0.03 Sharpe of the fast backtest. *(D7, D14 · check: the review)*
- **GL-17 Base book.** The book of documented premia with fixed textbook parameters. It is the main line, and a new signal is judged by what it adds to it. *Example:* IDEA-100 added 0.10 of Sharpe to it, against a line of 0.30. *(DX107 · **no check**)*
- **GL-18 Tradable universe.** The universe as DX144 decided it: the committed ETF pool [cfg: universe.core_pool], long only, nothing faster than daily; any other product may be used in research when a spec names it, leveraged and inverse ones with their frictions modelled. New specs only; a recorded spec keeps its universe. A product is usable once its data is signed off and listed in `config/universe/signed_off_products.yaml`. *Example:* A spec that names UVXY states how its daily reset, fee, financing and spread are counted, or it is refused. *(D3, DX38, DX125, DX143, DX144, DX159, DX163 · check: the universe check in screen, condition and review)*

## Idea and thesis (ID)

- **ID-1** The card and every spec carry the thesis block: the economic reason, what it earns (a mispricing, a risk premium or both) and when it fails. Each failure condition names a regime measure from `alpha_research/signals/regimes.py`, or says why none exists. *(DX16 · check: `scripts/check_strategy_thesis.py`; screen and review refuse a spec without it)*

## EDA (ED)

- **ED-1** From IDEA-063 on, an alpha, conditioner or risk card gets an EDA before any spec. Its plan is committed before any data is loaded: one testable implication per link of the chain and per failure condition, and the three standard panels (inputs, events and regimes, overlap with known factors). *(DX42, DX106 · check: `python -m knowledge.shared.eda check`, which the pre-check requires)*
- **ED-2** The EDA ends in one recommendation (spec, conditioner, narrow or close) with its reason. The lead decides, and a spec waits for that decision. *(DX54 · check: `python -m alpha_research.lead deliverable`; the screen does not read it)*
- **ED-3** Before any close, at any stage, do the failure review (`.claude/skills/failure-review/SKILL.md`): which link failed and by what number, why case by case, how the choices fixed by assumption compare on the same events, and what refined idea follows. *(DX136, DX137 · check: the EDA check, from IDEA-094; nothing after a screen or a review)*

## Spec and pre-trial (SP)

- **SP-1** Before a trial there is an economic analysis and no number. An idea that makes economic sense goes straight to its EDA and its test; without economic support no work is done on it. The pre-check answers in one line, and a no is a hold. *(DX165 · check: screen and condition refuse to record on a hold; `python -m alpha_research.lead prior` refuses)*
- **SP-2** Before a recorded trial a second agent with a fresh context runs the pre-check (`.claude/skills/spec-check/SKILL.md`) on the pushed spec. It may hold, never rewrite. *(DX29 · check: screen and condition refuse to record without a `clear` for the spec's hash)*
- **SP-3** A recorded trial runs only on a slot the lead wrote for that spec, within the weekly number [no key: trials.per_week]. *(DX49, DX53, DX130 · check: the plan's schema bounds the number; the screen does not count)*

## Trial and verdict (TR)

- **TR-1** After the run, `python -m alpha_research.research_pack build` saves a replayable notebook and report and runs the thesis fail test. Numbers move only through a logged re-run, and a verdict that flips waits for the owner. *(DX14, DX16 · check: `python -m alpha_research.research_pack check`, at pre-commit only)*
- **TR-2** Every backtest gets the episode review: its three worst stretches read day by day (prices, positions, loss by holding) with `python -m alpha_research.backtests.reporting.event_study`. *(DX122 · **no check**)*
- **TR-3** After a pass, a fresh agent audits the code and reproduces the headline number. Then the adversarial review (`.claude/skills/adversarial-review/SKILL.md`) looks for evidence against the result and ends in go or no-go. *(D16, DX29, DX41 · check: `python -m alpha_research.lead deliverable` asks only for the proposal file)*
- **TR-4** An ML study follows `docs/guides/ml_research_process.md`: look at the data, validate the model, read the result once. *(D17, DX80 · **no check**)*
- **TR-5** Controls built on made-up or resampled data stay as they run today until the owner rules: the noise world, the planted signal and the shuffled labels of an ML study, its random-price reference and resampled importance interval, the same-side random gate, the shifted-signal control and its companion diagnostics (shown, never counted), the review's bootstrap interval, and the trial of new gate values on simulated markets. *(DX43, DX50, DX78, DX79, DX80, DX82, DX84, DX87, DX98 · check: the tools exist; nothing requires or forbids their use · open: O4)*

## Review and gates (GA)

- **GA-1** A strategy enters the pool only through `python -m alpha_research.review run`. Its verdict is its rule set's: every gate passed and no kill line crossed. *(no decision row · check: the review writes the pool entry)*
- **GA-2** A hypothesis version gets a limited number of formal reviews [cfg: rigor.iteration_cap_formal_runs]. *(no decision row · check: the review refuses one more without a written override · open: O7)*
- **GA-3** Alpha trials stop at the programme's date or trial count, whichever comes first, unless something has passed [no key: programme.stop]. The owner then reviews the gates; today that review would read the planted-signal tests. *(DX25 · **no check** · open: O4)*

## Book (BK)

- **BK-1** Risk targets. Two, side by side: the portfolio's volatility [cfg: objective.target_portfolio_vol], which sizes the book inside the gross limit [cfg: risk_limits.max_gross_leverage], and the book's maximum drawdown [no key: book.max_drawdown], reported in every book result. The drawdown tiers [cfg: risk_limits.drawdown_tiers] cut size when crossed. Whether both targets can hold, and what the drawdown line should do, is not settled. *(D12, DX108, DX159, DX160 · check: the allocator uses the volatility and the gross limit · open: O5)*
- **BK-2** Overlays. An overlay (a hedge, a timing switch) is judged on Sharpe, drawdown and tail together, against holding less at the same risk. The Sharpe-gain line [no key: book.overlay_min_sharpe_gain] no longer decides alone. The lines for drawdown and tail are not set; until the owner sets them, an overlay is reported on all three and enters the book only on the owner's word. Recorded verdicts stay. *(DX159 · **no check**)*
- **BK-3** Signals are combined simply inside a strategy (equal weight, or shrunk to it) and by equal risk with a shrunk covariance across strategies, inside the risk limits [cfg: risk_limits]. Mean-variance is a challenger, never the default. *(D12, D13, DX142 · check: allocator and portfolio code; the review of a losing strategy has none)*

## Promotion and live (LV)

- **LV-1** Only the owner promotes, with `python -m alpha_research.pool promote` and a reason, and only after a pass that nothing forced. A strategy moves candidate, paper, live, retired; it may step back, and retired is final. *(D1, D8, DX11, DX31 · check: the pool refuses an illegal step and asks for a reason; it cannot tell who runs it)*
- **LV-2** Paper trading tests operations, not performance. It ends on the operational lines [cfg: gates.paper_to_live], and live capital then goes in by steps [cfg: risk_limits.capital_ramp]. *(no decision row · **no check**)*

## Data (DA)

- **DA-1** Research reads only data with a PASS or WARN sign-off in the data ledger, after the checks of `docs/guides/data_verification_sop.md`. The owner signs; the lead may sign free data that shows warnings and no failure. *(DX44, DX104 · check: the research loader refuses unsigned data; the ledger records who signed · open: O10)*
- **DA-2** Every ingest, check, sign-off and known problem is recorded with `python -m alpha_research.quant_data.tracker`, never by hand. *(no decision row · check: the tracker check, at pre-commit only)*
- **DA-3** The owner buys data, within the monthly cap [cfg: data.budget_usd_month]. The team says what is needed and checks what arrives. *(DX22, DX30 · **no check**)*

## Reporting (RE)

- **RE-1** Every number says its kind (recorded run, re-read, new run, or design not run), when it was made and how far its data goes. *(DX122 · **no check**)*

## Team process (TE)

- **TE-1** Owner-only, and silence is never a yes: gates, kill lines, risk limits, trial counting, the research cutoff, spending, data purchases, promotion and deletion. On anything else, when the owner has not answered in time [no key: team.owner_silence_hours], the lead acts on its recommendation and reports it. *(DX32, DX44, DX104 · **no check** · open: O10)*
- **TE-2** One lead plans the week, assigns cards and trial slots, and decides after each EDA; the owner can overturn it. A fresh reviewer checks the weekly plan and can hold it. Only the lead or the owner merges. *(DX4, DX44, DX53, DX104 · check: the plan's schema; nothing else)*
- **TE-3** A new rule replaces or merges an old one: this file stays inside the limits of `scripts/check_methodology.py`, and only the owner changes those limits. *(DX157 · check: `scripts/check_methodology.py` (not wired into pre-commit yet))*

## Not in this file

- How-to steps live in the guides and skills, which point back here and state no rule of their own.
- Report format (language, numbering, chart layout) belongs in a report-style guide. It serves the reader and changes no result.
- Team routine (sessions, effort, usage, hand-over) belongs in a team handbook. It changes with the tools, not with the research.
