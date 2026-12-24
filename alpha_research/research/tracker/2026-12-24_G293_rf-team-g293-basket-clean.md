### 2026-12-24 — G293: 策略篮子页重做：一个办法、一个回答 (researcher session strategy-basket)
- Why: the owner, by voice, on the G278 page: the text piled up, it did not look modern, it was hard to use, and the four ways of
  splitting did not look rigorous. With two strategies ticked three of the four gave the same answer; equal money put most of the
  risk on the book that was saved larger; "most diversified" never asked whether a strategy earns; sizes and correlations came from
  the whole period and were shown on it. Brief: the lead's plan `2026-12-24_basket/PLAN.md`; the look: the owner, "用 B"
  (24 December, 22:38), order of work in `BUILD_B.md`.
- The rule: one way, 风险平分, and from three strategies on the switch 算上相关性. At each month end every size comes only from what
  was known then (each strategy's own last 36 months; correlations from all months before), held for the next month; the same rule
  told the whole period is kept in the closed block (事后定大小). 最分散 and 等本金 left the menu; kept baskets that used them open
  with 风险平分 and are marked 旧办法. The chart starts when 36 common months are there.
- The answer: what the newcomer still earns after the part that moves with the pool is taken out (monthly regression, Newey-West),
  read as 看得出有帮助 / 看得出有害 / 看不出有帮助 (t 1.65); the headline and the label are the same words. No resampling. The
  simple hurdle is in the closed block. These are the page's words, not a gate.
- The group 没通过，但能帮池子分散: three ticks (moves differently, the deepest fall no deeper, not less per unit of risk), the
  pool's own correlation limit read from the config, the whole-share replay where one is saved; the line under it says it was picked
  by the same history and that a card has not passed by it.
- Look B: the desk with one white sheet, the shelf of strategies on the left, the answer with three rails on the right, bigger
  text, two closed blocks; colours and sizes once in `knowledge/shared/page_look.py`. On a phone the answer comes first.
- IDEA-051 is back with its corrected curve (the recorded FAIL stands); the fault table can point at a study's corrected curves.
- Speed: the page is built once in the background after each new commit (`home/server.py`); the chart library is its own cached
  file. Warm: about 0.3 s a visit (was 2 s), 0.34 s for the first visit after a restart once the background build ran (was 7.4 s).
- Numbers that moved (old whole-period sizes from 2005-09, new month-end sizes from 2008-09): the table is in the guide.
- Lineage: the change lines of M-228 and M-229. Guide: the basket section of `docs/guides/research_home_page.md`.
- Files: `alpha_research/portfolio/basket.py`, `alpha_research/research_pack/home/{basket,server}.py`,
  `alpha_research/research_pack/home/basket_faults.yaml`, `knowledge/shared/page_look.py`, `tests/unit/test_basket.py`,
  `tests/unit/test_basket_page.py`, `alpha_research/research/lineage/models.yaml`, `docs/guides/research_home_page.md`, this file.
- Not a trial: no run, no ledger row, no gate, no config value; every number is a description computed from saved daily series.
- Status: IN PROGRESS
