### 2026-12-24 — G293: 策略篮子页重做：一个办法、一个回答 (researcher session strategy-basket)
- Why: the owner, by voice, on the G278 page: the text piled up, it did not look modern, it was hard to use, and the four ways of
  splitting did not look rigorous. With two strategies ticked three of the four gave the same answer; equal money put most of the
  risk on the book that was saved larger; "most diversified" never asked whether a strategy earns; sizes and correlations came from
  the whole period and were shown on it. Brief: the lead's plan `2026-12-24_basket/PLAN.md`.
- The rule: one way, 风险平分, and from three strategies on the switch 算上相关性. At each month end every size comes only from what
  was known then (each strategy's own last 36 months; correlations from all months before), held for the next month; the same rule
  told the whole period is shown small beside it (事后定大小). 最分散 and 等本金 left the menu; kept baskets that used them open
  with 风险平分 and are marked 旧办法. The chart starts when 36 common months are there.
- The answer: what the newcomer still earns after the part that moves with the pool is taken out (monthly regression, Newey-West),
  read as 看得出有帮助 / 看得出有害 / 看不出来 (t 1.65), beside the simple hurdle in words. No resampling. The answer stands beside
  each strategy before anything is ticked. These are the page's words, not a gate.
- The page: the question as its title, one line a strategy, one sentence of answer, three large numbers against the pool, the
  chart, two share bars, everything else in one closed block. Own controls, changes in place, the chart library as its own cached
  file (`home/server.py`, small change).
- Lineage: the change lines of M-228 and M-229. Guide: the basket section of `docs/guides/research_home_page.md`.
- Files: `alpha_research/portfolio/basket.py`, `alpha_research/research_pack/home/{basket,server}.py`,
  `tests/unit/test_basket.py`, `tests/unit/test_basket_page.py`, `alpha_research/research/lineage/models.yaml`,
  `docs/guides/research_home_page.md`, this file.
- Not a trial: no run, no ledger row, no gate, no config value; every number is a description computed from saved daily series.
- Status: IN PROGRESS
