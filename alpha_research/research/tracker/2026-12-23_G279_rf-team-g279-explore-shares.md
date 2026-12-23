### 2026-12-23 — G279: exploration page: US stocks, when to hold less (cards 001, 008, 036, 037, 040, 047, 048, 052) (researcher session explore-shares)
- One page for eight screened cards: when nine switches were on, how often they agree, how late they came in the 14 falls
  of 10% or more since 1993, how much stock the recorded books held, then US stocks themselves (days, months, volatility
  memory, falls, recessions, CPI, Fed, decades, other assets). Plan committed before any data was loaded (a3949fc0).
- Description only: no return after a gauge, no counted look, no recorded test run again. Recorded results are quoted from
  the cards; saved weights and returns of the recorded runs are redrawn at the same 10% volatility. Data to 2025-09-30.
- Main numbers: the VIX spike came on a median 9 sessions after the high (3.8% lost, 13 of 14 falls), the one-year trend at
  11.5% lost (8 of 14); the trend gate cut average stock from 63% to 27% with Sharpe 0.27 against 0.28; the inverted VIX
  curve touched 20 months and was still on at 5 month ends.
- Second check by another session (2026-12-23): 20 page numbers recomputed from the raw files with an own script, all agree. Three
  conclusions were wrong or too strong and are rewritten: the trend gauge does not hold less stock at equal volatility (58%
  against 56% on average, 26% against 50% in the worst tenth of stock months); the fall of Treasuries in bad stock months
  since 2020 is 2022 alone (the other four months average +1.0%); gold's rise there is one month, March 2025. The scores of the
  cards were called rank correlations and only IDEA-008 is one. The four-month table of 2020 became one day. The finished tests
  now stand after the exploration of the product.
- Open: the page has no card number in its name, so `card_reports.yaml` cannot name it as the cards' exploration page
  (`reports.py`: the kind of a page is read from a name with `_IDEA-NNN_`). Tried, `home check --reports` failed for all
  eight, lines taken out, code left alone. The cards list the page as a related page through `study.yaml`.
- Slips: the first version of one worked example printed same-month returns beside month-end switches for January to July
  2020 in the terminal (removed); a data check printed a few lowest saved VIX values in the terminal, undated.
- Files: `knowledge/studies/2026-12-23_exploration_when-to-hold-less-stock/`, `knowledge/reports/IDEAS.md` (study links of the
  eight cards), `knowledge/studies/INDEX.md`
- Status: COMPLETE
