---
name: quick-screen
description: >
  Turn a selected IDEAS card into a signal and run the quick screen — write the `@signal`
  function, the `signal.yaml`, run `python -m alpha_research.signals screen`, and record the
  verdict on the card and in the signal ledger. Use whenever the user says "screen IDEA-0NN",
  "quick-screen <idea>", "test this idea", "does <signal> have an edge", or picks the next card from
  the idea queue. One screen per spec, honest n_trials, embargo intact. A PASS hands over to
  /adversarial-review; it is never a backtest or a promotion.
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
- `alpha_research/research/signals/<signal_id>/signal.yaml` with a dated header comment:
  `signal_id`, `family` (= the card's family), `idea_ids: [IDEA-0NN]`, `evidence_tier`
  (= the card's), `kind`, `scope` (time_series | cross_sectional), **`primary_horizon`** ∈
  {1, 5, 21, 63} chosen from the mechanism's own clock, `rebalance_days`, inputs, target universe
  (tradable ETFs only), params, `start`.
- **`n_trials`** = every spec of this idea you have considered or will consider, including ones
  you discarded without running. Under-declaring it is the one way to cheat this gate.
- Decide params from the source or the mechanism, not from data. Write the reason in the yaml.

## 2. Run

```bash
python -m alpha_research.signals screen alpha_research/research/signals/<signal_id>/signal.yaml
```

- The research clock defaults to today minus the 18-month embargo; never pass a later `--clock`.
- The CLI writes `signal_eval.json` + `verdict.md` under `data/signal_runs/<id>/<spec_hash>/`,
  a `signal_ledger` row, and — for PASS or FAIL — a `*screen:*` line plus the
  `screened-pass` / `screened-fail` status on every card in `idea_ids`. `--no-ledger` is a dry run
  (verdict PROVISIONAL, nothing recorded); use it only to debug the function.
- PASS = BH-adjusted p ≤ `quick_screen.bh_adjusted_p_max` **and** beats every baseline in
  `must_beat_baselines` (higher primary IC and positive spanning α) **and** IC half-life ≥ rebalance.

## 3. Read the verdict honestly

Open `verdict.md`. Before writing anything, answer in the PR / tracker:
- Is the IC from **timing or from drift**? Compare to the equal-weight baseline and the rank IC
  (IDEA-037 passed the FDR alone but its edge was the asset drift — a FAIL).
- Is it **stable** — folds, first vs second half, regime split?
- Does it **span** the baselines (joint spanning α and its t), or is it a re-labelled momentum /
  inverse-vol book?

A FAIL is a result: record it, keep the card in `screened-fail`, and do **not** re-run a tweaked
spec to rescue it. A genuinely different mechanism is a new card.

## 4. Finish

1. Pre-commit green (`check_ideas_integrity.py`, `kb_index` in sync, flake8/black/isort).
2. `alpha_research/research/STRATEGY_TRACKER.md`: dated entry with spec hash, verdict, the numbers
   above, and the trial count.
3. PASS → `/adversarial-review`. FAIL → the owner picks the next card from
   `python -m alpha_research.ideas queue`.
