---
name: idea-card
description: >
  Draft a new IDEAS card or upgrade an existing one so the idea funnel can queue it — the
  `*card:*` (tradable via, evidence tier, correlation family, data) and `*sketch:*` lines, the
  lifecycle status, and, for a new idea, the full entry (mechanism, scores, edges). Use whenever
  the user says "make a card for <idea>", "add this to the idea pool", "card this", "upgrade
  IDEA-0NN", "set the evidence tier", "select IDEA-0NN for screening", or "what's in the idea
  queue". Writes only `knowledge/reports/IDEAS.md` and always ends on a green integrity check.
  Does not screen or backtest — that is /quick-screen.
---

# /idea-card — put an idea into the funnel

The pool `knowledge/reports/IDEAS.md` is **stage 1** of the research flow (EXECUTION_PLAN v2 §3.5):

```
IDEAS card (owner picks) → /quick-screen (≤ 1 day, queue ≤ 3) → PASS → /adversarial-review
  → proposal → ≤ 2 formal reviews → final run → owner promotes
```

A card is what lets an idea move. Read the legend first: IDEAS.md → **"Card fields and lifecycle"**.

## Two jobs

### A. Upgrade an existing entry (most common)

1. `python -m alpha_research.ideas show IDEA-0NN` — current card, status and screens.
2. Re-read the entry's Statement, Mechanism and *To test later*. Fix the card lines if they are
   wrong — they sit right after the edge block, before `**Statement.**`:
   ```
   *card:* tradable via `etf` · evidence `novel` · family `macro_regime` · data `in_lake`
   *sketch:* one line — inputs → score → what it trades, specific enough to code
   ```
3. Field rules — be honest, a wrong card mis-ranks the whole queue:
   - **tradable via** — how it would trade *today*: `etf` (the exempt ETF list,
     `config/local/tradable_instruments.yaml`), `futures` / `options` (blocked until IBKR
     derivatives permissions — Phase 6), `signal_only` (an input to other strategies, e.g. FX or
     non-US rates), `process` (a method that changes research or sizing; never queued; its family
     is `process`).
   - **evidence** — `documented` only when the owner agrees the effect is published and
     replicated (it relaxes the DSR gate); otherwise `novel`. The signal ledger fixes the tier on the
     first screen, so change it **before** screening, never after.
   - **family** — the *predicted correlation family*: the stream it would co-move with in the pool
     (`ts_momentum`, `xs_momentum`, `carry`, `value`, `defensive_vol`, `macro_regime`,
     `flow_positioning`, `rates_curve`, `credit`). Screens are FDR-corrected per family, so picking
     a fresh family to dodge the correction is the failure mode — pick by economics.
   - **data** — follows Testability: 5–4 `in_lake`, 3 `reachable`, 2–1 `gap`. If the data moved
     (a new dataset was verified), re-score Testability first; the checker rejects a mismatch.
   - **sketch** — the signal you would hand to `/quick-screen`: inputs, transform, horizon, what it
     trades. If you cannot write one line, the idea is not ready to screen.

### B. A new idea

Follow `/read-industrial-report` step 7 (type, mechanism, scores, merge check, next unused ID,
**never renumber**), then add the card lines as above. A study or a conversation can be the source
— link it on `*source:*` (see IDEA-047 for a study-sourced entry).

## Moving a card

- Owner picks one to screen: `python -m alpha_research.ideas status IDEA-0NN selected`.
  At most **three** cards may be `selected` + `screening`; the checker refuses a fourth.
- `screening` when `/quick-screen` starts; `screened-pass` / `screened-fail` are written by the
  screen itself (with a `*screen:*` line) — don't set them by hand.
- `proposal`, `formal-review`, `pooled`, `graveyard` follow the formal path; `graveyard` is a KILL.

`python -m alpha_research.ideas queue` shows the ranked, dispatchable cards (→ marks the ones
that clear `queue_scoring.dispatch_threshold` with data not a gap and a free slot). The score is a
sorting aid for the owner's pick, not a decision.

## Finish

1. `python3 scripts/check_ideas_integrity.py` — must print `OK`.
2. `python3 -m alpha_research.kb_index.index --build` — the brain index must stay in sync.
3. If the change came from research work, log it in `alpha_research/research/STRATEGY_TRACKER.md`.
