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
- **Second error on the covers, corrected here too (the lead's addition):** a card with several runs of one kind drew the
  newest. IDEA-047's cover showed the realised-volatility comparator, recorded three seconds after the card's own VIX
  gate; IDEA-001's showed a later gate on the bond leg, while its report is about the screen. After a PASS, the run
  whose folder holds the card's backtest page now comes first (`curves.choose`); no other card's cover changes.
- IDEA-047's VIX gate, far from the line (t 0.48) and so not on the list, ends 15.9 log points ahead: +10.3 from March
  2020, +0.1 from its other four months in cash, +5.5 from the months in the market. The book reads the alarm at
  month-ends only and an alarm lasts six sessions on average, so it left after 5 of 209 month-ends. Verdict unchanged.
- Ten other recorded runs trail their plain alternative. Only an FOMC-only IDEA-075 spec looks worth a new counted
  trial; not started.
- Small code change: `study.yaml` takes `reviews:` (cards looked at again without editing them), so each card's home
  page lists the study's page. Docs updated: `knowledge/studies/TEMPLATE.md`, `docs/guides/research_home_page.md`
  (`reviews:`, and what the grey line of a card is).
- `models.yaml`: M-190's name said both legs of the 60/40 carry the gate; the recorded run gates SPY only and holds
  IEF static. Name corrected (the lead's addition to the plan). M-213 to M-216 are new: IDEA-047's VIX gate, IDEA-001's
  screen and their comparisons.
- Files: `alpha_research/research/lineage/models.yaml`, `knowledge/studies/2026-12-22_near-miss-review/`, `knowledge/shared/study_registry.py`,
  `alpha_research/research_pack/home/{reports,curves,state}.py`, `tests/unit/{test_card_reports,test_research_home}.py`
- Status: COMPLETE
