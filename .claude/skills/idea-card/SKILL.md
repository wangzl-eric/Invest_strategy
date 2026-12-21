---
name: idea-card
description: >
  Draft a new IDEAS card or upgrade an existing one so the idea funnel can queue it — the `*card:*`
  (tradable via, evidence tier, correlation family, data, role) and `*sketch:*` lines, the
  lifecycle status, the `*role:*` note that keeps a screened-out factor as a research input, and,
  for a new idea, the full entry (mechanism, scores, edges). Use whenever the user says "make a
  card for <idea>", "add this to the idea pool", "card this", "upgrade IDEA-0NN", "set the evidence
  tier", "select IDEA-0NN for screening", "keep IDEA-0NN as a conditioner", "what are our research
  inputs", or "what's in the idea queue". Writes only `knowledge/reports/IDEAS.md` and always ends
  on a green integrity check. Does not screen or backtest — that is /quick-screen.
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
   *card:* tradable via `etf` · evidence `novel` · family `macro_regime` · data `in_lake` · role `alpha`
   *sketch:* one line — inputs → score → what it trades, specific enough to code
   ```
3. Field rules — be honest, a wrong card mis-ranks the whole queue:
   - **tradable via** — how it would trade *today*: `etf` (the committed core pool,
     `config/universe/core_etfs.yaml`, or a product with signed-off data in
     `config/universe/signed_off_products.yaml` that the spec names; G184, DX163), `futures` /
     `options` (the roots listed there; research books only, no orders before Phase 6), `signal_only` (an input to other strategies),
     `process` (a method that changes research or sizing; never queued; its family is `process`).
   - **evidence** — `documented` only when the owner agrees the effect is published and
     replicated (it relaxes the DSR gate); otherwise `novel`. The signal ledger fixes the tier on the
     first screen, so change it **before** screening, never after.
   - **family** — the *predicted correlation family*: the stream it would co-move with in the pool
     (`ts_momentum`, `xs_momentum`, `carry`, `value`, `defensive_vol`, `macro_regime`,
     `flow_positioning`, `rates_curve`, `credit`, `mean_reversion` — the last one added by the owner
     on 2026-11-30 (DX45) for candidates from a discovery scan). Screens are FDR-corrected per family, so picking
     a fresh family to dodge the correction is the failure mode — pick by economics.
   - **data** — follows Testability: 5–4 `in_lake`, 3 `reachable`, 2–1 `gap`. If the data moved
     (a new dataset was verified), re-score Testability first; the checker rejects a mismatch.
   - **role** — what the idea is *for*: `alpha` (a standalone return stream — the only role the
     queue ranks), `conditioner` (a state variable or gate that improves another signal or
     strategy), `risk` (sizing, hedging, drawdown control), `method` (a process). `method` only on
     `tradable via process`; a `process` card is never `alpha` (it may be `risk` or `conditioner`,
     e.g. IDEA-009, IDEA-048). Read it off the sketch: if the output is a position, `alpha`; if it
     gates, scales or hedges something else, `conditioner` / `risk`.
   - **sketch** — the signal you would hand to `/quick-screen`: inputs, transform, horizon, what it
     trades. If you cannot write one line, the idea is not ready to screen.
4. **Thesis (DX16, required for roles `alpha` / `conditioner` / `risk`)** — right after the
   `**Statement.**` paragraph, the owner's three questions in the block the checker reads
   (grammar and proxies: `docs/guides/strategy_thesis.md`, and "Thesis (DX16)" at the top of
   IDEAS.md):
   ```
   **Thesis.**
   - *Economic rationale:* why it should predict returns — who must trade, who is forced, who is paid
   - *What it earns:* **risk premium** — which risk the holder bears and who pays to shed it
   - *When it fails:*
     - a condition under which it should stop working · proxy `rates_rising`
     - a condition no proxy measures · not measurable: why
   ```
   *What it earns* is exactly one of **mispricing** (name the exposure that is over- or
   under-priced, by whom, and why arbitrage leaves it), **risk premium** (name the risk and the
   payer) or **both** (say which part is which). Failure conditions follow from it: a premium
   fails when its risk is realised; a mispricing fails when the mispricers stop, the constraint
   lifts or capital crowds in. Use a proxy from `alpha_research/signals/regimes.py` wherever one
   fits; add a proxy there (round, conventional threshold) rather than leaving a measurable
   condition unmeasured.

### B. A new idea

Follow `/read-industrial-report` step 7 (type, mechanism, scores, merge check, next unused ID,
**never renumber**), then add the card lines as above. A study or a conversation can be the source
— link it on `*source:*` (see IDEA-047 for a study-sourced entry).
Right under `*source:*` add the `*inspired by:*` line (G146): the cards it grew from as anchor links,
the registry models (`M-0NN` from `alpha_research/research/lineage/models.yaml`) it grew from, and the kind of
outside source (`来源：论文` / `报告摘要` / `负责人的方向` / `研究简报` / `平台研究` / `研究计划`), separated by ` · `;
`来源：卡片没有写明` only when nothing is known. No `（补记）` on a new card: it is written with the card.

## Moving a card

- Owner picks one to screen: `python -m alpha_research.ideas status IDEA-0NN selected`.
  At most **three** cards may be `selected` + `screening`; the checker refuses a fourth.
- `screening` when `/quick-screen` starts; `screened-pass` / `screened-fail` are written by the
  screen itself (with a `*screen:*` line) — don't set them by hand.
- `proposal`, `formal-review`, `pooled`, `graveyard` follow the formal path; `graveyard` is a KILL.

## Keeping a failed factor as an input

A factor that fails as standalone alpha can still help research indirectly — as a conditioner, a
risk input, or replicated in another market. Status stays what the screen said (`screened-fail`);
the **role** records the new use, and a `*role:*` line right under `*card:*` carries the evidence (required on a
`screened-fail` / `graveyard` card with a non-alpha role, or it reads as dead):

```
python -m alpha_research.ideas role IDEA-037 conditioner --date 2026-10-24 \
  --note "crisis-month benefit survived risk-matching (−0.17% vs −0.75%) — see <results path>"
python -m alpha_research.ideas inputs     # every conditioner / risk card with its evidence
```

Cite numbers and a path; a role without evidence is a hope. Prefer a backticked repo path to a
markdown link when the target is not merged yet — the checker fails on dead links.

`python -m alpha_research.ideas queue` shows the ranked, dispatchable cards (→ marks the ones
that clear `queue_scoring.dispatch_threshold` with data not a gap and a free slot). The score is a
sorting aid for the owner's pick, not a decision.

## Finish

1. `python3 scripts/check_ideas_integrity.py` — must print `OK`.
2. `python3 -m alpha_research.kb_index.index --build` — the brain index must stay in sync.
3. If the change came from research work, log it in this PR's tracker entry file under
   `alpha_research/research/tracker/` (G220; `python -m alpha_research.research_tracker new <ITEM> --session <who> --title "..."`). The old
   `STRATEGY_TRACKER.md` is frozen.
