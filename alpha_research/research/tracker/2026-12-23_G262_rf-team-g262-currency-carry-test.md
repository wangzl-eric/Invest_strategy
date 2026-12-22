### 2026-12-23 — G262: Currency carry (IDEA-067): one complete test, pre-registered (researcher session bond-state)
- The owner gave the go for one complete test of IDEA-067, one counted trial (DX182, 2026-12-22); the plan is the research lead's.
- Before the run: the card's exploration plan got its fifth failure condition (`zero_rates`); a screen folder marked
  `WITHHELD.md` now keeps its report and numbers out of git (numbers from CME settlements stay off the public repository).
- The spec, the currency book's signal function and the share-risk read were written and tested on made-up data.
- The first pre-check (2026-12-22) returned `hold`: `n_trials` was 12, the larger of two counts that had to be added. The
  lead set 14 (11 ledger rows of family `carry`, this run, the look of 2026-12-22, the carry-only variant of IDEA-102) and
  had the script compute the worst-share-day exposure itself. Rule, dates, costs and gates unchanged. A new pre-check follows.
- Files: `alpha_research/signals/library/carry.py`, `alpha_research/research/signals/currency_carry_xs_idea067/`,
  `alpha_research/research_pack/`, `knowledge/studies/2026-12-22_exploration_currency-carry/share_risk_read.py`,
  `docs/guides/research_pack.md`, tests
- Status: IN PROGRESS
