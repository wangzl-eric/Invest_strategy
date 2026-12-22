### 2026-12-23 — G270: IDEA-070 momentum pauses after a losing month: exploration run to the end (researcher session rf-team-g160-bond-state)
- The EDA committed on 2026-12-02 and held under the lead's old power rule was run on the lead's word (DX165). The plan was
  amended, committed and pushed before any data run. Eight rows, two P7 looks on the training period (ledger rows 106, 107).
- Result: over 77 equity ETFs the 12-1 rank's rank IC with next month's return is +0.075 (t 3.00, 134 month-ends) after a
  month the momentum spread gained and -0.027 (t -0.86, 116) after a month it lost; difference 0.102 (t 2.52). Not a second
  piece of evidence beside the spread's autocorrelation of 0.14 already on the card.
- A losing month is not simply a turn of the market: after an up year the spread is unrelated to SPY's month; after a down
  year the winners are defensive (beta 0.82 against 1.02) and lose on rebounds. The winners' dollar volume did not fall.
- Researcher recommends one condition test (a further counted trial). No spec, no backtest, no curve.
- Lead decision (2026-12-23): spec, one counted screen of the ranking itself, held only while the momentum spread of the past
  21 sessions is positive (goal G274, n_trials 12). Not a condition test: it counts a paused month as zero and nets out the
  good months, so it would measure only the losing months. Both looks recomputed from the raw fund files, they agree.
- Files: `knowledge/studies/2026-12-02_eda_idea070_factor_momentum_gate/`, `knowledge/reports/IDEAS.md` (IDEA-070 eda line),
  `alpha_research/research/card_reasons_zh.yaml`, `knowledge/studies/INDEX.md` (the two looks' signal ledger rows are outside git).
- Docs updated: none needed, no process changed.
- Status: COMPLETE
