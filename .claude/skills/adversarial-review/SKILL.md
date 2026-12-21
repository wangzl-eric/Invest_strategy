---
name: adversarial-review
description: >
  Attack a quick-screen PASS before it becomes a proposal — hunt for contradicting evidence,
  assess the data, and write the one-page proposal input with a go / no-go recommendation. Use
  whenever the user says "adversarial review", "challenge this signal", "red-team <signal>",
  "is this PASS real", "write the proposal for IDEA-0NN", or a /quick-screen just passed. Reads the
  screen artifacts and the literature; writes `alpha_research/research/strategies/<name>/proposal.md`
  and moves the card to `proposal` only on a go. Never runs the formal review or the final run.
---

# /adversarial-review — try to kill the PASS

A quick-screen PASS clears one FDR-corrected statistical gate. That is weak evidence: many PASSes
are drift, a re-labelled baseline, one regime, or a data artefact. This step exists to find that
out **before** two formal-review runs and the one-time final run are spent (EXECUTION_PLAN v2 §3.5).
Argue against the signal; the burden of proof is on it.

## Inputs

- The card (`python -m alpha_research.ideas show IDEA-0NN`) and its `*screen:*` line.
- The screen artifacts: `data/signal_runs/<signal_id>/<spec_hash>/verdict.md` and
  `signal_eval.json` (horizons, folds, regime split, baselines, spanning, turnover, net books).
- The signal code and `signal.yaml`; `python -m alpha_research.signals ledger --family <family>`
  for every trial in the family.
- The research pack (WP-2.8): `alpha_research/research/signals/<signal_id>/report.md` and the replay
  `notebook.ipynb` beside it (`python -m alpha_research.research_pack build <signal.yaml>` if they
  are missing). Every intermediate is in the saved stages under the run dir.
- The **thesis** (DX16) on the card and in `signal.yaml`: economic rationale, what it earns
  (mispricing / risk premium / both), when it fails. Guide: `docs/guides/strategy_thesis.md`.
- The **native replay of the PASS** (DX14 item 7): `signal_eval.json` → `native_replay`, and the
  report's "Native replay" section — the signal book and the long-only book on the event-driven
  engine at $50k (whole shares, IBKR minimums, next-open fills, cash, the no-trade band).

## 1. Contradicting evidence (the core of the review)

Search — papers (`knowledge/papers/`, `knowledge/brain/VERDICTS.md`), the report library, the web
when available — for the strongest case **against**:
- published failures, post-publication decay (IDEA-010: the publication date ends the in-sample),
  crowding, capacity limits;
- a simpler explanation: is this a known factor (momentum, carry, low-vol, term premium) in
  disguise? Check the spanning regression and the correlation to the active pool;
- regime dependence: does the IC come from one window (2008, 2020, the 2022 rates shock)?

Write each as **claim → source → how much it hurts**. If you find nothing against it, say how hard
you looked.

## 1b. The thesis against the data (DX16)

Read the screen's `failtest.md` (the pack build ran it; re-run it with
`python -m alpha_research.signals failtest <signal.yaml>` — it reads the saved stages, no new trial)
and read each condition. If you correct the thesis, rebuild the pack (`research_pack build <spec>
--no-execute`) so the report and fail test match it — `check` refuses them otherwise:
- **fails there / weaker there** where the thesis predicted: the story and the data agree.
- **holds up there**: the predicted failure does not show. Either the thesis misjudged the
  risk, or the signal earns something else — a "risk premium" that survives the regime where
  its risk is realised is suspect (is it really drift or a known factor?); a "mispricing" that
  pays in one regime only is regime beta.
- Check the classification itself: does the evidence fit *mispricing* (who is wrong, why it
  persists) or *risk premium* (which risk, who pays)? If the screen says otherwise, say so and
  propose the corrected thesis — the card and spec are edited (outside the spec hash), never
  the recorded verdict.

## 2. Data assessment

- Verified datasets only (`docs/data/DATA_TRACKER.md` sign-offs); vendor anomalies, survivorship,
  ETF inception dates (the sample's real start), total-return vs price, PIT lags on macro inputs.
- Execution realism, from the native replay, not the vectorized book: the native Sharpe of the
  **long-only** book (the account trades ETFs long-only; a short leg needs futures) against the
  vectorized one, orders and commission per year at $50k, the mean cash weight, and the short
  weight the signal book needs. If the long-only book does not survive the native replay, say
  so plainly and weigh it in the recommendation (or name the futures leg the idea would need);
  it is evidence for the review, not a new gate.
- The ETFs' liquidity at the account size and the t+1 open fill assumption.

## 3. The one-page proposal input

`alpha_research/research/strategies/<name>/proposal.md` (dated header), one page. It opens with
the three DX16 answers as their own headed sections — **Economic rationale** · **What it earns**
(mispricing: which exposure is over/under-priced and by whom; or risk premium: which risk and who
pays) · **When it fails** with the fail-test table (`failtest.md`) — then: signal spec + spec hash · screen numbers (primary IC, NW t,
BH p, spanning α, net Sharpe) · native replay at $50k (long-only Sharpe, costs, cash) · contradicting evidence and how it is answered · data assessment ·
the construction it needs (vol target, risk parity, caps — WP-2.3 `construct` block) · the
manifest's pre-committed promotion rules and honest `n_trials` · **recommendation: go / no-go**.

## 4. Finish

- **Go** → `python -m alpha_research.ideas status IDEA-0NN proposal`; the next step is a v2
  manifest and at most two formal reviews (`python -m alpha_research.review run <manifest>`), owner
  in the loop.
- **No-go** → leave the card in `screened-pass` with the reason added to its *Evidence so far*, or
  `graveyard` if the review found it is a known artefact; tell the owner which.
- Before a no-go that sends the card to `graveyard`, and after a formal review that does not pass, do
  `/failure-review`: where it failed, why in the data, what to add.
- Log a dated entry in this PR's tracker entry file under `alpha_research/research/tracker/` (G220;
  `python -m alpha_research.research_tracker new <ITEM> --session <who> --title "..."`; the old `STRATEGY_TRACKER.md` is frozen). Never run the final (embargo-unlocking) review or promote
  — both are the owner's.
