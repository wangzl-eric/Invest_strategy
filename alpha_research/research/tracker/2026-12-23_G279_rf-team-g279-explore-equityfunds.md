### 2026-12-23 — G279: one exploration page for the six cards that rank or time equity funds (IDEA-006, 051, 054, 055, 056, 062) (researcher session explore-equityfunds)
- One descriptive page for IDEA-006, 051, 054, 055, 056 and 062: how alike the 31 equity funds are, the same-month spread
  between best and worst, the link to the dollar, inflation, rates and the Philadelphia Fed survey (no ISM in the lake),
  what the six saved signals looked like, and the recorded results as recorded (all FAIL). No counted look, no spec run
  again, no return after a score computed; data to 2025-09-30, saved scores and books to 2025-03-25.
- Main numbers: 72% of the monthly moves of the 13 oldest country funds are common; best third minus worst third fell from
  10.4 to 6.1 points; US large minus pool against the dollar +0.67 (+0.43 once the pool's own move is taken out); only three of the six cards rank funds and those
  rankings agree 49% to 53% of the time.
- Cards are linked through `reviews:` in study.yaml, so each card lists the page as a related page. Six lines in
  card_reports.yaml were tried and refused by `home check --reports` (6 problems) and taken out: `reports.py` reads a
  page's kind only from a name that holds a card number, and this page's name has none. Code left alone, for the lead.
- Second reader, same day: 16 blocks of numbers recomputed from the raw files with separate code; all reproduce under the page's own rules. Corrected: top
  and bottom third of unequal size (Brazil 42% to 40%, Vietnam in card 062's list 82% to 79%), the pool's return in the
  worked example (11.5% to 10.4%), the dollar relation read without the pool's own move, month-end drawdowns named as such,
  several titles and sentences.
- Files: knowledge/studies/2026-12-23_exploration_equity-funds-ranked/ (plan, exploration.py, results.json, build_page.py,
  page, explore_cells.py, eda.ipynb, findings.yaml, study.yaml), knowledge/studies/INDEX.md
- Docs updated: none needed, no process changed
- Status: COMPLETE (the choice of the page name waits for the lead)
