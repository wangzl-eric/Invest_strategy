### 2026-12-23 — G262: Currency carry (IDEA-067): one complete test, pre-registered (researcher session bond-state)
- The owner gave the go for one complete test of IDEA-067, one counted trial (DX182, 2026-12-22); the plan is the research lead's.
- Before the run: the card's exploration plan got its fifth failure condition (`zero_rates`); a screen folder marked
  `WITHHELD.md` now keeps its report and numbers out of git (numbers from CME settlements stay off the public repository).
- The spec, the currency book's signal function and the share-risk read were written and tested on made-up data.
- The first pre-check (2026-12-22) returned `hold`: `n_trials` was 12, the larger of two counts that had to be added. The
  lead set 14 (11 ledger rows of family `carry`, this run, the look of 2026-12-22, the carry-only variant of IDEA-102) and
  had the script compute the worst-share-day exposure itself. Rule, dates, costs and gates unchanged. A new pre-check follows.
- The new pre-check said `clear`; the one recorded run followed (2026-12-23, spec `ac91ec6be3b0`). Every screen gate passed
  and the ledger records PASS. The extra condition written in the spec header before the run (what is left after a share
  position with the same beta must be above zero with t at least 1.645) did not pass, so under the plan the card counts as
  FAIL; the research lead writes that line on the card. No parameter was changed and nothing was re-run.
- Failure review and the backtest page are on the owner's computer only (numbers computed from CME settlements). In words:
  the book made less than a share position of the same beta; its gain equals what a fixed position would have made, so it
  reads as a few currencies' long drifts rather than a payment renewed by the ranking. Suggested use: a risk input.
- After the run: the card's "To test later" rewritten, the study's findings corrected, four curves registered
  (M-217 to M-220), and `research_pack sync` fixed for a pack that stands outside the checkout.
- Files: `alpha_research/signals/library/carry.py`, `alpha_research/research/signals/currency_carry_xs_idea067/`,
  `alpha_research/research_pack/`, `knowledge/studies/2026-12-22_exploration_currency-carry/share_risk_read.py`,
  `docs/guides/research_pack.md`, tests
- Status: COMPLETE (awaiting the lead's review; the PR is not merged)
