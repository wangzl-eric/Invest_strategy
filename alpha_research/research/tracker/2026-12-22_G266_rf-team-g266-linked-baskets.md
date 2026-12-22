### 2026-12-22 — G266: IDEA-068 linked baskets, exploration run in full (researcher session rf-team-g160-bond-state)
- The EDA plan of 2026-12-02 had never run because it waited for a pass chance, abolished by DX165. The plan was amended and
  pushed before any data, then run: nine same-window rows, two P7 looks (ledger rows 99 and 100, training to 2021-12-31),
  and a descriptive part. No screen, no backtest, no spec.
- Result: a fund and its five most co-moving funds move on the same day (5-session correlation 0.009 above the daily one,
  line 0.02; US funds 0.002). The gap was there in 2001-2007, mostly in thin country funds, and not since 2008. Rank IC
  +0.022 (t 1.66); less-traded half +0.010 (t 0.65). Researcher recommended close.
- Lead decision (2026-12-22): close. Checked with separate code from the raw ETF files. The recorded P7-1 series split by years (a
  re-reading, not a new look) does not follow the delay: 0.025 in 2001-2007, 0.045 in 2008-2012, 0.007 in 2013-2021. No screen. Fifth
  finding added (a wide gap in a panic is not late news); five sentences of the page corrected.
- Deviations from the plan: how long a gap lasts was not measured (it needs a later return); declared in the amendment.
  The amendment's guess that same-window link choice would hide a gap was not borne out.
- Files: `knowledge/studies/2026-12-02_eda_idea068_linked_baskets/` (eda_plan.md, linked.py, checks.py, run_looks.py,
  survey.py, eda.md, eda.ipynb, findings.yaml, build_page.py, the Chinese page), `knowledge/studies/INDEX.md`, the card's
  `*eda:*` line, `alpha_research/research/card_reasons_zh.yaml`.
- `tests/unit/test_research_home.py`: IDEA-068 leaves the list of cards marked as only mentioning the abolished line, since its
  new reason does not.
- Status: COMPLETE
