### 2026-12-24 — G289: exploration of IDEA-115, profitable companies instead of the whole market (workflow agent, explore-115)
- New card IDEA-115 in `knowledge/reports/IDEAS.md` (the quality half of the "Quality + Safe-Haven" idea approved for research on
  2026-03-17), its Chinese line and reason, and the EDA plan with one declared look. The plan was committed before any data were read.
- Files: `knowledge/studies/2026-12-24_eda_profitable-companies/`, `knowledge/reports/IDEAS.md`, `alpha_research/research/cards_zh.yaml`,
  `alpha_research/research/card_reasons_zh.yaml`, `knowledge/studies/INDEX.md`
- Result: recommendation **close** (the lead decides; the card's status is unchanged). The profitability factor pays after the market is
  taken out (5.8% a year 1993-2025, 3.6% without 2000-2002, before costs), but QUAL is 97% market and holds 0.125 of the factor (line 0.15).
  Worth about 0.5 points a year on the stock money, about 0.01 in the base book, and it does not soften the book's worst months.
- The declared look (QUAL against SPY of the same beta) was not run. No look, no trial. Failure review in `eda.md` section 9.
- Slip, corrected before any commit: a first run of the rising-rates check printed one calendar-year sum of QUAL over the market (2022), which
  the plan withholds; the number was removed from code and results.
- Status: [COMPLETE]
