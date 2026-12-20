# Plan: one bench for "what the base book should do when the alarm rings" (training period only)

*Written 2026-12-13 by researcher base-book-components (lead goal G134), before any curve was made.
Rows fixed 2026-12-14, when the lead named the candidates; still no curve.*

**Owner, by voice, 2026-12-13:** "重新跑一遍回测，然后看这个回测是不是有改善，相比之前的旧底仓，或者新底仓…把它放到同一个水平线上去比。"

**Status.** A sandbox (DX136): no trial, no ledger row, no pool entry, no review. Data to **2021-12-31** only. Whatever looks
good here is a hypothesis; only one frozen design, run once on 2022 onward with the owner's yes, can confirm it. That run is
not part of this folder.

## 1. What is compared

- **Baselines.** `trend`: the recorded trend book (`rp_trend_book_v1`, run `d8cba4eb`: five sleeves, trend gate, drawdown
  tiers). `core`: the same five sleeves with no timing at all (G120's "none"). Beside them 60/40 and SPY, at the same costs.
- **A candidate** = an alarm (which sessions it is on) + an action (what to hold while it is on, for how long) + costs. Each
  one is run on both baselines and compared with the baseline it was built on.
- **Checks before anything is read:** `trend` equals the recorded run day by day; `core`, `trend` and the trend book with
  G120's stress gate equal G120's saved curves.

## 2. Fixed definitions

- **Timing.** The alarm at session *t* uses what was public at that close. The trade is at the next open. FRED's VIX close
  of day *t* is public for us on *t*+1, as in G120. An alarm given as code is recomputed on shortened data; if an old value
  changes, the run is refused.
- **Costs.** As the baselines: IBKR Tiered at $100,000 plus 5 bp a side. A VIX product pays its own spread instead of the
  5 bp. No measured spread for VIXY or VIXM is in the lake: 10 and 20 bp are assumptions until somebody measures them.
  Every candidate is also shown at three times the cost on the days it trades.
- **A hedge is bought and then held in shares**, so its weight drifts. The ETFs keep the engine's constant weights, as in the
  recorded run. Before its first price (VIXY: 2011-01-04) a hedge is not bought, and the page says how many alarms that is.
- **Two yardsticks.** Every curve scaled after the fact to 10% volatility, and to a 10% deepest fall.
- **Numbers:** Sharpe, excess return a year, deepest fall, Calmar, worst month, monthly skew, beta to SPY, mean return in
  crisis months (the worst tenth of 60/40's months, the definition in `signals/condition.py`).
- **Candidate minus baseline** with a 95% interval: 2,000 paths drawn from blocks of three whole calendar months, the same
  months for both curves, everything (also the scaling) computed again on each path.

## 3. Rules the code enforces

1. The clock is `knowledge.shared.eda.data.train_end()`. There is no argument to move it, and a later row stops the run.
2. Every candidate run writes a line to `sandbox_log.jsonl`. A name cannot be reused for another definition.
3. The page lists every candidate in the log. It is not built if a logged candidate has no curve.

## 4. The rows (fixed 2026-12-14, before the first run)

| row | alarm | while it is on | from | standing |
|---|---|---|---|---|
| `A` | VIX at or above VIX3M and a fast dollar rise arm it; on at the first 21-session low of a stand-in mix within ten sessions; 20 sessions | sell LQD, HYG, EMB; buy IEF with the 63-session volatility of what was sold, sized once at the alarm | etf-pairs-rv, pull request 307 (`73353e6f`), `candidate.json` | candidate; missed its own line (luck 10.2% against 10%) |
| `B` | two closes with VIX above VIX3M; off after five below (G120's stress gate) | book untouched; VIXY for 1% of NAV, then held in shares, outside the drawdown tiers | drawdown-leaders, pull request 309 (`e16aa10e`), `candidate.py` | candidate; its selection rule was written after the returns were seen |
| `two_steps` | as `B` | keep half of LQD, HYG, EMB, TIP; nothing once VIX / VIX3M has reached 1.10 | pull request 309, `ACTIONS["two_steps"]` | reference, cannot be picked |
| `deep` | ratio at or above 1; acts at the first close at 1.10 within ten sessions; 20 sessions | as `A` | pull request 310 (`2ed10429`), `deep_rule` | reference, cannot be picked; 1.10 was chosen having seen these years |

Each on `trend` and on `core`: eight runs, eight lines in the log. No other setting is tried in this study.

**Their dates are checked, not trusted:** `B`, `two_steps` and `deep` are computed here and must give the authors' dates; `A`'s dates
come from its file, and the author's code is run once more to see that it gives them.

**Without the big events.** Every row again with calendar 2020 taken out, with autumn 2008 (September to November) taken out, and with
both out. The days are cut from all curves and the rest joined; the yardsticks are set again on what is left.

**How I will read it.** "Better" needs the interval of the difference in excess return to lie above 0 at equal volatility, in the
whole period, and the difference to stay above 0 with 2020 out and with autumn 2008 out. Anything less is "not shown".
With one or two events carrying a result, I expect intervals that hold 0.
