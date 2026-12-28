### 2026-12-28 — G319: IDEA-092 study brought into main: exchange-made numbers taken out, Chinese front and pages added (researcher session rf-team)
- Why: the study of IDEA-092 (sell the bond funds after the real yield has jumped), finished and closed on 2026-12-13, was not on main.
  Its old branch also held numbers from exchange option data, which may not enter the public repo. It is brought in as one clean
  commit; the old history stays out, so the commit hashes `eda.md` cites for "plan committed before data" are not in main's history. Nothing was computed again: no look, screen, review or trial, no data fetched.
- Taken out: the implied volatility of a Treasury bond option and the two signs built on option prices (tables, saved result files,
  the three daily columns, two chart panels, one notebook row, the code of one check), and the payoff split by a spike of the VIX,
  one side of which holds two round trips. No conclusion changed. A whole copy of the original files is kept outside the repo.
- Added: Chinese card line and reason, the Chinese front of the exploration, the findings file, a read-only walkthrough notebook,
  symbol tables on both pages, page names by the naming rule, the card moved to its place with its inspired-by line, one dated note
  on the card that its pass-chance numbers are abolished, and two lines and one code comment the repository's checks asked for.
- After an independent check the same day: the Chinese front, the card's reason and two findings now say that the 1963-2002 test
  read the ordinary yield; the front gives both causes, shows the Chinese charts, explains its terms and calls the sizing idea
  untested; `episodes.py` no longer loads or writes the two option signs.
- After a second independent check the same day: the front states four failure conditions, names the two books apart (the one without a
  trend rule and the recorded one), gives both t values of each look, says why the rule paid too little (the rise goes on no longer than
  chance) and names both untested ideas. One median over the few jumps that began with a high VIX is given in words only.
- Files: `knowledge/studies/2026-12-13_eda_real_yield_gate/`, `knowledge/studies/2026-12-13_rate_shock_episodes/`,
  `alpha_research/research/themes/rate-shock/`, `knowledge/reports/IDEAS.md`, `knowledge/studies/INDEX.md`,
  `alpha_research/research/cards_zh.yaml`, `alpha_research/research/card_reasons_zh.yaml`, `knowledge/shared/guards/headline_numbers.yaml`
- A second reader who had written none of it checked both pages and the findings file against their sources: no number differed; one sentence was wrong (the early winning trips were large, not many) and seven were made clearer. No number changed.
- Status: COMPLETE
