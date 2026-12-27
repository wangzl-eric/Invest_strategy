---
name: quick-screen
description: >
  Turn a selected IDEAS card into a signal and run the quick screen — write the `@signal`
  function, the `signal.yaml`, run `python -m alpha_research.signals screen`, and record the
  verdict on the card and in the signal ledger. Use whenever the user says "screen IDEA-0NN",
  "quick-screen <idea>", "test this idea", "does <signal> have an edge", or picks the next card from
  the idea queue. Also the conditional mode — "does X improve Y as a gate", "use <factor> as a
  conditioner / filter on <signal or book>", "conditional screen" — via
  `python -m alpha_research.signals condition`. One screen per spec, honest n_trials, embargo
  intact. A PASS hands over to /adversarial-review; it is never a backtest or a promotion.
---

# /quick-screen — card → signal → verdict (≤ 1 day)

The quick screen is the gate between an idea and any proposal (EXECUTION_PLAN v2 §3.4–3.5). It is
cheap on purpose: one pre-declared spec, one primary horizon, a fixed battery. Its value comes
from **not iterating** — every re-run of a tweaked spec is another trial in the family's FDR.

## 0. Preconditions

- The card is `selected` (owner's pick) — `python -m alpha_research.ideas show IDEA-0NN`.
  Set it to `screening`: `python -m alpha_research.ideas status IDEA-0NN screening`.
- Card `data` is `in_lake` (or the dataset is verified now). No unverified data in a screen.
- Read the card's *sketch*, Mechanism and *To test later*, plus `alpha_research/signals/spec.py`
  (the manifest fields) and one existing signal (`alpha_research/signals/library/momentum.py`,
  `alpha_research/research/signals/tsmom_12_1_track_a/signal.yaml`).

## 1. Write the signal — before looking at any result

- A pure function in `alpha_research/signals/library/<family_or_topic>.py`, registered with
  `@signal`, built from registered `@feature`s where they exist
  (`python -m alpha_research.signals list`). Output: an **unshifted** `date × instrument` score
  that uses only data available at each date — the bundle is truncated at the research clock and
  `tests/unit/test_signals_truncation.py` truncation-tests every registered signal automatically.
  It also checks that a value dated on a closed day (a Friday FRED close is dated Saturday)
  reaches the next session: fill over the union of dates, then take the sessions (G123).
- `alpha_research/research/signals/<signal_id>/signal.yaml` with a dated header comment:
  `signal_id`, `family` (= the card's family), `idea_ids: [IDEA-0NN]`, `evidence_tier`
  (= the card's), `kind`, `scope` (time_series | cross_sectional), **`primary_horizon`** ∈
  {1, 5, 21, 63} chosen from the mechanism's own clock, `rebalance_days`, inputs, target universe
  (tradable ETFs only), params, `start`.
- **`universe_rules: 2`** in the yaml (and in a `condition.yaml`): the tradable universe the spec is
  checked against, kept for life (G184; DX144, DX159, DX163). It must be the config's current version
  (`factory_config.yaml` → `universe_rules.current`); a recorded run refuses another
  one, or an instrument outside it. Part of the spec hash. Never add it to a spec with a recorded run.
  A leveraged or inverse product also needs its `friction` entry (grammar:
  `docs/guides/strategy_pool_workflow.md`, "Universe versions").
- **`gate_rules: 4`** in the yaml: the rule set the spec is judged under, kept for life (UP-26,
  UP-29, G300; owner decisions DX50, DX51, DX95, DX195, DX212). It must be the config's current screen set
  (`factory_config.yaml` → `gate_rules.screen.current`, 4 since the G300 PR; 3 from the DX95 config PR; 2 from
  2026-12-01): a recorded screen refuses any other value before a trial is spent. It is
  part of the spec hash. Never add it to a spec that already has a recorded run: that run stays
  under its rule set and is only replayed there. Screening an earlier idea again under rule set 4
  is a **new** spec (a new folder and `signal_id`, its own pre-check) and a new counted
  trial. Do it only for a card the research lead's plan names; the earlier screen is a spec of the
  same idea, so the `n_trials` rule below counts it.
- **`n_trials`** = every spec of this idea you have considered or will consider, including ones
  you discarded without running. Under-declaring it is the one way to cheat this gate.
- Decide params from the source or the mechanism, not from data. Write the reason in the yaml.
- **`thesis:` (DX16)** — copy the card's Thesis into the yaml (`rationale`, `earns.source` ∈
  mispricing | risk_premium | both + `earns.detail`, `fails_when` with a `proxy` or `unmeasured`
  each) and sharpen it for this expression. It is outside the spec hash; a recorded screen refuses
  a spec without one. Guide: `docs/guides/strategy_thesis.md`.

## 2. Run

**Pre-check first (UP-15 Check A):** commit and push the spec, then have a fresh subagent run
`/spec-check` on it (file paths only); a recorded `screen` or `condition` refuses to run without a
`clear` `precheck.json` for the spec's current hash, and on `hold` no trial is spent.

```bash
python -m alpha_research.signals screen alpha_research/research/signals/<signal_id>/signal.yaml
```

- The research clock defaults to today minus the 18-month embargo; never pass a later `--clock`.
- A spec with a recorded PASS is never screened again as a trial (owner decision DX52): `screen`
  and `condition` refuse it before the thesis check, the pre-check and the ledger, and its row and
  p-value stay as recorded. To see how it holds at a later clock run the diagnostic, which is
  never a trial: `python -m alpha_research.signals clock-rerun <spec>` (one `signal_diagnostics`
  row; a re-run that would not pass changes no verdict and is the owner's to weigh).
- The CLI writes `signal_eval.json` + `verdict.md` under `data/signal_runs/<id>/<spec_hash>/`,
  a `signal_ledger` row, and — for PASS or FAIL — a `*screen:*` line on every card in `idea_ids`.
  `--no-ledger` is a dry run (verdict PROVISIONAL, nothing recorded); use it only to debug the
  function. A dry run of a spec that already has a recorded run writes under
  `data/signal_runs/_dry/<id>/<spec_hash>/` and says so: the recorded run's saved files are
  what its research pack and the audit replay, and they are never overwritten.
- The verdict moves a card's status only forward: a PASS sets `screened-pass` (also from
  `screened-fail`), a FAIL sets `screened-fail` unless the card is already `screened-pass`, so a
  card with several specs keeps its PASS. A card at `proposal` or later, or in `graveyard`, keeps
  its status and only gains the line.
- PASS under **rule set 2** (and rule sets 3 and 4; a new spec declares 4) = all four:
  - BH-adjusted p ≤ `quick_screen.bh_adjusted_p_max`, the IC t-stat on a Newey-West lag that
    follows the IC's own persistence (Andrews), never below the horizon;
  - the baselines in `must_beat_baselines` are beaten. A **time-series** spec: one regression of
    its book on the baseline books together, spanning α with t > 1.645 (every baseline is beaten
    or none is; the raw IC is not compared). A **cross-sectional** spec: a higher primary IC and
    a positive spanning α against each baseline, as under rule set 1;
  - IC half-life ≥ rebalance;
  - the plain t on the non-overlapping subsample ≥ 1.282.

  The values are in `factory_config.yaml` (`gate_rules.screen.sets.2`); `verdict.md` says how the
  baselines were judged (a `Baseline rule` row). Rule set 1 (specs recorded before 2026-12-01,
  replays only) = the first three, with the lag at the horizon and every baseline judged on a
  higher IC and a positive spanning α; the non-overlapping t is shown, not a condition.

  **Rule set 3** (UP-29, owner decision DX95; specs from 2026-12-07 to the G300 PR): the same four
  conditions, but the books
  are costed differently. Every costed book trades inside a no-trade band of 25% of an equal slot
  (to the band's edge, starting flat), each ETF pays its measured one-way cost from the dated
  table (`alpha_research/backtests/costs/tables/`, floor 2 bp, 5 bp for an ETF the table lacks,
  listed in `verdict.md`; a futures spec keeps 5 bp), and `verdict.md` shows the net results at
  2× the charged cost beside the 1× line. The 2× line is never a gate. Guide:
  `docs/guides/strategy_pool_workflow.md` ("Gate rule sets").

  **Rule set 4** (G300, owner decisions DX195 and DX212; what a new spec declares): set 3 plus four
  rules. (1) Cash is charged in full, DTB3 / 252 a session. (2) An old method plus a switch must beat
  itself without the switch: one joint spanning α beyond all its controls, t > 1.645; for such a spec
  this replaces "a higher primary IC and a positive spanning α against each baseline". (3) On a
  rebalance day a target of zero is sold in full, not to the band's edge. (4) Every earlier look and
  test that names the same card counts in the family with p = 1, so it can never lower the bar; a spec
  whose `idea_ids` is empty or not spelled `IDEA-NNN` is refused.

  **`switch:` in the yaml** (rule set 4): declare it when the score is an older method plus a gate, a
  stop or a state that empties the book: `ungated: {fn, params}` is the method without the switch and
  `why` says in prose what the switch is. The screen builds that score and its book itself. A
  cross-sectional spec whose whole target book is empty on days when its inputs exist is refused
  without the block, before anything is recorded. Never declare a switch that does not exist, and
  never change a correct score to get past the refusal: a day on which every fund honestly scores
  zero is a case for the owner.

## 3. Read the verdict honestly

Open `verdict.md`. Before writing anything, answer in the PR / tracker:
- Is the IC from **timing or from drift**? Compare to the equal-weight baseline and the rank IC
  (IDEA-037 passed the FDR alone but its edge was the asset drift — a FAIL).
- Is it **stable** — folds, first vs second half, regime split?
- Does it **span** the baselines (joint spanning α and its t), or is it a re-labelled momentum /
  inverse-vol book?

A FAIL is a result: record it, leave the card's status as the CLI set it, and do **not** re-run a
tweaked spec to rescue it. A genuinely different mechanism is a new card.
A FAIL is also where the work starts: do `/failure-review` (where it failed, why in the data, what to
add) before recommending that the card be closed.

## 4. Finish

1. **Research pack (WP-2.8, DX14):** the screen saved its stages (and, for a PASS, the $50k native
   replay in `05b_native`); build the replayable notebook and the report beside the spec, and check:
   ```bash
   python -m alpha_research.research_pack build alpha_research/research/signals/<signal_id>/signal.yaml
   python -m alpha_research.research_pack check alpha_research/research/signals/<signal_id>/signal.yaml
   ```
   The build also runs the thesis fail test (DX16) and links it from the report. Commit
   `notebook.ipynb`, `report.md`, `report_assets/`, `failtest.md` and `failtest.json`. Link the report
   and the notebook from the Experiments row. If you later sharpen the thesis, rebuild
   (`build <spec> --no-execute`): `check` fails a pack built from an older thesis.
2. Pre-commit green (`check_ideas_integrity.py`, `kb_index` in sync, flake8/black/isort, the
   research-pack guard).
3. This PR's tracker entry file under `alpha_research/research/tracker/` (G220; start it with
   `python -m alpha_research.research_tracker new <ITEM> --session <who> --title "..."`): dated entry with spec hash, verdict, the numbers above, and the trial count.
   Never edit the frozen `STRATEGY_TRACKER.md`.
4. PASS → `/adversarial-review` (it reads the native replay). FAIL → `/failure-review` first, then the owner picks the next card
   from `python -m alpha_research.ideas queue`.

Later changes never rewrite the record: exploration goes into the notebook's Exploration section
(cells tagged `report` reach the report's post-hoc addendum on save, `make lab`, or
`python -m alpha_research.research_pack sync <notebook>`); numbers move only through
`python -m alpha_research.research_pack rerun <spec>` (a new `report.vN.md`; a verdict flip is a
trial and waits for the owner's `signoff`); a related idea starts with
`python -m alpha_research.ideas fork <card> --from <spec> --stage <stage>/<name> …`.

## 5. Conditional mode — X as a gate on Y (WP-2.2c)

A factor that fails as standalone alpha may still help as a **gate or conditioner** (owner decision
2026-10-24; Track A: trend failed the IC screen but cut crisis-month losses at matched vol). The
question changes from "does X predict returns?" to "does Y get better when X gates it?".

1. **Spec, before any run:** `alpha_research/research/conditions/<condition_id>/condition.yaml`
   (schema: `alpha_research/signals/condition.py:ConditionSpec`) with a dated header and a
   `preregistration.md` beside it.
   - `condition_id` starts `cond_`; `idea_ids` = **X's** cards.
   - `base`: `kind: signal` + `manifest: <Y's signal.yaml>`, or `kind: book` + `family`, `universe`,
     a composite `construct` block, `cash_instruments`, `crisis_benchmark` (default 60/40 SPY/IEF).
   - `conditioner`: registered `signals` (+ params), `combine` (`ew_z` | `raw`), optional `inputs`
     and `broadcast` (one X column gates every instrument), and the `rule` — `scale`
     (`clip(x, floor, cap)` rescaled to [0, 1]) or `threshold` (`level`, `direction`,
     `when_true`, `when_false`).
   - `primary_metric`, declared up front: `delta_ic` for signals (gated − ungated daily IC at Y's
     primary horizon, same dates, NW t); `crisis_month_mean` or `sharpe` for books, **at matched
     vol** (the riskier book de-levered into cash). Max drawdown is always reported, never primary.
   - `n_trials`: every variant of X on Y you have considered, including ones run elsewhere (the
     Track A overlay counts for the trend gate) and ones you will not run.
   - `thesis` (DX16): what the gate adds to Y — why X should improve Y, what it earns for the book
     (avoided losses from a realised risk = risk timing of a premium; a mispricing Y's holders
     ignore), and when the gate should fail (each with a proxy or `unmeasured`).
2. **Commit the spec** (and Y's `signal.yaml`). A recorded run refuses an uncommitted or modified spec
   and stores its commit and sha256.
3. **Run:** `python -m alpha_research.signals condition <condition.yaml>` — one row in the signal ledger
   under **Y's** family (BH counts it beside Y's own screens), `condition_eval.json` + `verdict.md`
   under `data/signal_runs/<condition_id>/<spec_hash>/`. PASS = BH-adjusted p ≤
   `quick_screen.bh_adjusted_p_max` and a positive primary delta. A missing input (e.g. `^VIX3M`)
   stops the run (`MissingData`): record the skip, never fetch unverified data into a screen.
4. **Read it honestly:** for books, compare the **vol-matched** rows — a raw drawdown cut from a gate
   that holds 40% of the risk is just cash. Count crisis *episodes*, not months.
5. **Research pack:** the run saved its stages (with the native diagnostic of both books in
   `05b_native`); `python -m alpha_research.research_pack build <condition.yaml>` and `check`, then
   commit the notebook, report, assets and the fail test (`failtest.md` / `.json`, run by the build)
   beside the spec.
6. **Write-back:** off by default. `--writeback` records a `PROVISIONAL` `*screen:*` line on X's cards
   (status untouched, conditional verdict in the summary) until the card grammar gets a conditional
   line type; otherwise record the result in `results.md` and the tracker.

Example: `alpha_research/research/conditions/cond_trend_gate_equity_rp/` (trend gate on an equity
risk-parity book, PASS at matched vol).
