### 2026-12-24 — G289: exploration of IDEA-115, profitable companies instead of the whole market (workflow agent, explore-115)
- New card IDEA-115 in `knowledge/reports/IDEAS.md` (the quality half of the "Quality + Safe-Haven" idea approved for research on
  2026-03-17), its Chinese line and reason, and the EDA plan with one declared look. The plan was committed before any data were read.
- Files: `knowledge/studies/2026-12-24_eda_profitable-companies/`, `knowledge/reports/IDEAS.md`, `alpha_research/research/cards_zh.yaml`,
  `alpha_research/research/card_reasons_zh.yaml`, `knowledge/studies/INDEX.md`
- Result: recommendation **close** (the lead decides; the card's status is unchanged). The profitability factor pays after the market is
  taken out (5.8% a year 1993-2025, 3.6% without 2000-2002, before costs), but QUAL is 97% market and holds 0.125 of the factor (line 0.15).
  Worth about 0.5 points a year on the stock money, about 0.01 in the base book, and it does not soften the book's worst months.
- Second reader, same day: recomputed the numbers from the raw files, then ran the one declared look once (signal ledger row 111): QUAL less SPY
  of the same beta, 2014-08 to 2021-12, +0.44 points a year before costs, t 0.50, negative without 2015. It supports nothing; close stands.
  Failure review in `eda.md` section 9.
- Repairs: the prize is 0.5 to 0.7 points (the factor after the market is the right average for a same-beta comparison); 2021 named as the
  factor's second episode; the look's yearly unit; `DGS10` no longer read before 1993 (RES-001 holds 1970 to 1992: the first version loaded
  1991 and 1992, one value entered one change, none was printed).
- Slip, corrected before any commit: a first run of the rising-rates check printed one calendar-year sum of QUAL over the market (2022), which
  the plan withholds; the number was removed from code and results.
- Lead decision, 2026-12-24: close. The fund that can be bought holds about an eighth of the factor (0.125), worth about 0.01 points a year
  in the base book; the one declared look (ledger row 111) supports nothing. No change to the base book, neither follow-up idea is carded.
- The lead's box stands on the page; a plain rebuild with `build_page.py` drops it.
- Status: [COMPLETE]
