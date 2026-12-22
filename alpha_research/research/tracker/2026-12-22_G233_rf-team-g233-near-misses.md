### 2026-12-22 — G233: the cards that nearly passed, looked at again (researcher session bond-state)
- The owner asked for IDEA-086 and the other borderline fails to be reviewed with today's way of judging. Recorded
  results only: no screen, no spec, no counted look, no card edit. Each recorded book is compared with its plain
  alternative at the same volatility.
- IDEA-086: +1.9 log points over a matched 60/40 in 22.4 years; +17.7 of it in 2007-10 to 2009-03, −15.7 in all
  other years (the lead's numbers, reproduced). Across nine SPY falls since 2003 it was ahead on the way down in seven
  (+35.1) and behind on the way back in eight (−41.4). At the same volatility the fixed position gives +6.5 and the
  timing −4.6.
- **Error found by the lead's check, corrected in this PR:** since G213 (2026-12-21) the home page's cover of a condition
  card drew the ungated book at `k` times its return and left out the bill rate on the idle `1 - k`, which the recorded
  test pays (`signals/condition.py`, `vol_match`). The grey line stood too low: IDEA-086 looked 22 log points ahead
  (1.9 recorded), IDEA-048 7.0 (−2.1), IDEA-047 4.2 (3.4), IDEA-036 2.0 (−0.1), IDEA-001 −3.6 (−3.8). Verdicts, gates and
  the research packs' tables used the recorded numbers and are unaffected. The rebuilt line gives the recorded CAGR,
  volatility and drawdown of all seven saved condition runs. The note under a screen card's grey line now says that
  it holds only the ETFs with a score that day.
- Ten other recorded runs trail their plain alternative. Only an FOMC-only IDEA-075 spec looks worth a new counted
  trial; not started.
- Small code change: `study.yaml` takes `reviews:` (cards looked at again without editing them), so each card's home
  page lists the study's page. Docs updated: `knowledge/studies/TEMPLATE.md`, `docs/guides/research_home_page.md`
  (`reviews:`, and what the grey line of a card is).
- `models.yaml`: M-190's name said both legs of the 60/40 carry the gate; the recorded run gates SPY only and holds
  IEF static. Name corrected (the lead's addition to the plan).
- Files: `alpha_research/research/lineage/models.yaml`, `knowledge/studies/2026-12-22_near-miss-review/`, `knowledge/shared/study_registry.py`,
  `alpha_research/research_pack/home/{reports,curves}.py`, `tests/unit/{test_card_reports,test_research_home}.py`
- Status: COMPLETE
