# UP-8 — Can our screen see a real edge? (planted-signal study)

> **SIMULATED DATA.** Every number here comes from simulated markets with signals we planted
> ourselves. None of it is a research result, a trial, a ledger row or a pool entry, and this file
> is outside the research index. Study `up8_v2`, run 2026-11-17. Full tables:
> [UP-8_planted_signal_results.md](UP-8_planted_signal_results.md). Harness: `alpha_research/planted/`.

## The question

Every recent quick screen has failed. Either the ideas were weak, or our tests cannot see an edge
of realistic size. To tell the two apart, we built markets where we know the answer. We planted
signals of known strength, ran them through the real quick screen, the conditional test and the
formal review, and counted how often each one passed. We changed no gate or threshold.

## How it was done (short)

- **Markets.** We simulated price panels shaped like three universes: the 18-ETF Track A set, the
  12 core equity ETFs and the 104-theme pool. Each ETF's volatility, fat tails, volatility
  clustering, overnight gaps, drift, listing date and cross-correlation are fitted to the lake up to
  the embargo cutoff. Only these summary moments leave the lake; no real return series enters a
  simulated path or a signal. Each panel spans the same research window as the real screens, with
  the research clock and embargo unchanged.
- **Signals.** We planted a known expected-return tilt, worth an information coefficient (IC) of
  0.02, 0.03, 0.05 or 0.08 at the 21-day horizon. It comes in two forms: *time-series* (when to hold
  each ETF) and *cross-sectional* (which ETFs to rank above others). Each signal decays with a
  63-day half-life. We also ran pure-noise signals (IC 0) to measure false passes.
- **Runs.** We ran 40 markets per strength and 100 per null. Each run went through the real
  `screen`, the real `condition` test (the same edge, active only in a planted regime) and, for 12
  markets per strength, the real `review run` with its integer-share replay and reconciliation.
  Everything ran in a sandbox with `n_trials` = 1, the honest count for one planted idea; the
  results also show 3 and 7.

## Answer in one paragraph

On cross-sectional signals the quick screen works about as designed. It catches an IC of 0.05 on
Track A and on the theme pool, and an IC of 0.08 on the 12 equity ETFs, 80–100% of the time, and it
passes noise only 1–3% of the time. **On time-series (timing) signals the screen is close to blind:**
even an IC of 0.08 passes only 22–37% of the time, because a timing signal has to beat the
equal-weight book's IC, and that IC comes from the assets' drift (0.10–0.13). The formal review
almost never passes anything (0–75% at IC 0.08). On equity books, its −30% drawdown kill fires on
nearly every long-only book whatever its signal. The engine itself is sound: it books the right P&L
to machine precision, and the replay and reconciliation agree. So the run of FAILs says little about
the timing ideas, and on the 12-ETF equity set it rules out only large edges.

## 1. Smallest edge each test detects at least 80% of the time

The table shows the IC needed for 80% power. "never" means no IC up to 0.08 reached 80%; the share in
brackets is the power at IC 0.08. "False pass" is the share of noise signals that passed.

| Universe | Screen, cross-sectional | Screen, time-series | Condition test (in-regime IC) | Review |
|---|---|---|---|---|
| 12 equity ETFs | **0.08** (false pass 3%) | never (22%; false pass 0%) | 0.08 cross-sectional / 0.05 time-series (false pass 11%) | never (0–17%) |
| Track A, 18 ETFs | **0.05** (false pass 2%) | never (38%; false pass 0%) | 0.05 / 0.05 (false pass 7–9%) | never (58–75%) |
| Theme pool, 104 | **0.05** (false pass 1%) | never (30%; false pass 0%) | 0.03 / 0.03 (false pass 8–9%) | never (33%) |

What these ICs mean as returns: the long-short portfolio the screen builds from a cross-sectional
signal has a net Sharpe of roughly 0.67 at IC 0.08 on the equity set, 0.47 at IC 0.05 on Track A,
and 1.2 at IC 0.05 on the theme pool. More names make the same IC worth more.

**Against the UP-8 acceptance targets** (recall at least 80% at a planted Sharpe of 0.7, false
passes at most 5%):
- The cross-sectional quick screen roughly meets both on the equity set and Track A. On the theme
  pool it reaches 65% at a Sharpe of 0.75 and 90% at 1.2.
- The time-series screen misses badly: 2–10% at IC 0.05 (planted Sharpe 0.5–1.4), and 22–37% at IC
  0.08 (planted Sharpe 0.9–2.2).
- The review misses everywhere.
- The condition test's false-pass rate (7–11%) is above the 5% target, and above its own nominal
  6.7%.

## 2. Why each test behaves the way it does

**Timing signals lose to drift.** The quick screen asks a time-series signal to have a higher IC
than three baselines. For equal-weight and inverse-vol books that IC is 0.10–0.13, earned only
because the assets drift upward. A pure timing edge carries none of that drift, so it fails
the comparison 62–100% of the time even when it is real and strong. The spanning-alpha test alone
would pass it. With baselines judged by spanning alpha only (a what-if; no gate was changed),
time-series power at IC 0.05 rises from 2–10% to 83–100%. This is exactly the pattern of
VERDICT-014, where five timing screens lost to equal-weight's IC. The study shows that pattern is
structural: those FAILs could not have come out otherwise unless the edge was very large.

**On the 12 equity ETFs the cross-section is thin.** Twelve names, seven of them US equity styles
that move together, give little dispersion to rank. The screen needs an IC of 0.08 there, but only
0.05 on Track A or the theme pool. IDEA-056 measured a rank IC of 0.016 and IDEA-055 measured −0.013.
At those values the screen had about a 20% chance of passing even if the effect were real at 0.02.
These FAILs do rule out a large edge: a true IC of 0.08 would have shown as about 0.086 ± 0.019.
They do not rule out a small one. VERDICT-016's advice to test cross-sectional ideas on broader,
more varied sets is confirmed.

**The significance test on its own is too generous; the baselines rescue it.** On noise, the
Newey-West t at lag 21 plus the BH step passes 8–21% of signals against a nominal 6.7%. The worst
case is time-series on the theme pool, at 21%. The cause is that our planted scores, like most real
slow signals, persist for months. Lag 21 then understates the variance of the overlapping 21-day IC.
The baseline check removes nearly all of these false passes, so the screen's overall false-pass
rate stays at 0–3%. The **conditional test** has no baseline check, so its 7–11% false-pass rate
goes straight through.

**The half-life check filters little.** Noise passes it 31–42% of the time, and it costs real signals
power at low IC on small sets. For example, only 55% of IC-0.02 cross-sectional signals pass it on the
equity set.

**The review is dominated by the long-only book, not the signal.** The review backtests a long-only
book, the same way Track A runs. Its drawdowns are set by the market:
- **On the equity set,** the median maximum drawdown is −39% to −45% at every planted strength, so
  the −30% drawdown kill ends 83–100% of the reviews.
- **On the theme pool,** the drawdown kill ends 67–83% of reviews even when the signal behind them
  has a Sharpe of 2.
- **On Track A,** with its bonds and commodities, the review does best: 75% power at IC 0.08
  cross-sectional, 58% time-series.

Two other review results:
- **PSR passes many noise books (42–67%),** because the equity premium alone gives a long-only book
  a positive Sharpe.
- **The DSR at an honest family count (10 or 30 trials)** removes most planted signals as well.
  This is the price of the trial count, not a defect.

**Honest `n_trials` costs little at the screen.** Raising it from 1 to 3 or 7 lowers power by at
most about 8 points.

## 3. Does the engine book the right P&L?

Yes. Over 360 runs:
- The engine's held weights match an independent rebuild in every case.
- Its daily returns match an independent sum to about 4×10⁻¹⁶.
- Realised minus expected P&L, averaged per simulated market, has t = −1.7 (p = 0.10, 36 markets),
  which is not a significant bias.
- The integer-share replay tracks the vectorized backtest within 0.03 Sharpe.
- The event-driven reconciliation passed in all 360 runs.

Two defects turned up along the way. Neither affects real results:
- **Simulator (fixed here).** The first run (`up8_v1`) let GARCH volatility run away on a few paths,
  up to 90× its normal level, with one simulated ETF falling to almost zero. No lake ETF has done
  this: its fitted GARCH volatility peaks at 2.5–8× normal. Conditional volatility is now capped at 8×
  and the study was rerun as `up8_v2`. The headline numbers moved by a few points at most.
- **Native engine (not fixed; follow-up).** On such a path the integer-share replay's equity fell
  below zero, and `_headline_metrics` (`alpha_research/backtests/native/engine.py:385`) raised a
  `TypeError` on a complex annualised return instead of reporting a −100% loss. A long-only book on
  real data cannot reach this, but the function should guard `total_return <= −1`.

## 4. What this means for the 0-PASS record

- **Timing screens on long-only books (VERDICT-014):** mostly uninformative. The screen could not
  pass a pure timing edge below an IC of about 0.08. The exceptions are the wrong-signed results
  (IDEA-040, IDEA-051), which are real evidence against those ideas.
- **Cross-sectional screens on the 12 equity ETFs (VERDICT-016):** they rule out large edges
  (IC ≥ 0.06 or so) but are blind to the 0.02–0.03 range where most published ETF-level effects sit.
- **Cross-sectional screens on Track A or the theme pool:** these are the screens with real power
  (IC 0.03–0.05 and up). A FAIL there is real evidence against an idea.
- **The review as it stands** would reject nearly every long-only equity strategy on drawdown
  alone, before the signal matters. A PASS at the screen is therefore unlikely to survive review
  unless the book is diversified (like Track A) or not long-only.

## 5. What to take from it (no settings changed)

1. **Test where the screen can see.** Prefer cross-sectional forms on broad, mixed sets (Track A,
   the theme pool) over the 12 equity ETFs. Test a timing idea as a gate on a book (`condition`),
   or in a market-neutral form, not as a stand-alone long-only state.
2. **Write the power next to the prior.** A card's written prior can quote this table: for example,
   "expected IC 0.03 on the equity set, power about 35%". Then a FAIL is read for what it is worth.
3. **Read a time-series FAIL by its spanning alpha**, not only by the IC comparison. The screen
   already reports it.

## 6. Settings the owner might reconsider (owner-only; nothing was changed)

| Setting (factory_config / screen) | What the study shows | Options |
|---|---|---|
| Time-series screen must beat the baselines' **IC** | A pure timing edge of IC 0.05 passes 2–10%; drift gives the baselines 0.10–0.13 for free | Judge time-series baselines by spanning alpha (power 83–100% at IC 0.05, false pass 7–16%), or by incremental IC; pair either with a stricter p to hold the false-pass rate near 5% |
| `ic_tstat_method: newey_west_lag_h` | Noise passes the significance step 8–21% against a nominal 6.7%, because scores persist past lag 21 | Lag tied to the score's own persistence, or make the existing non-overlapping subsample check part of the gate |
| Conditional test: BH p ≤ 0.067, no baseline | False pass 7–11% | Stricter p, or a non-overlapping check, for `condition` |
| `min_ic_half_life: rebalance_period` | Weak filter (noise passes 31–42%) that costs power at low IC | Report it without gating on it |
| Review kill `max_drawdown_limit: −0.30` on long-only books | Kills 83–100% of equity books whatever their signal | Judge drawdown relative to the book's benchmark or the 60/40 headline book, or after vol targeting |

## Limits

- The simulated drifts are constant, and the planted signals are clean: a fixed decay and a known
  sign. Real signals are noisier and their strength drifts over time, so real power is likely
  somewhat lower than shown.
- The review was run on 12 markets per strength, so its power numbers carry ±25-point
  uncertainty. Use them for direction, not precision.
- The review ran in sweep mode with QC forced past the simulated fat tails. Its verdict still comes
  from the gate table unchanged.

## How to rerun

```bash
python -m alpha_research.planted run --name up8_v2 --workers 7     # about 50 minutes; resumes
python -m alpha_research.planted report --name up8_v2 --out docs/calibration/UP-8_planted_signal_results.md
```

Outputs go to `data/planted_runs/<name>/` beside `SIMULATED.txt`. Ids starting `sim_` / `SIM_` are
refused by the signal ledger, the trial ledger and the pool.
