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

### 2026-12-25 — G293: the lead's eight points and a usability test (researcher session strategy-basket)
- The lead's look at the first pictures: the chart says every line stands at 10% volatility; the basket's and the pool's
  number on a rail stand apart; a card opens by a labelled 说明 button; numbers carry a true minus sign; the list shows that
  it goes on; each comparison says from which month to which; a book held larger says what for.
- A fresh agent used the page without help. Repaired: a ticked book under 说明 is shown open; no advice to hold a book that
  cannot be held, and the long-only reason stays when two strategies are added at once; the Sharpe ratio on top says when it
  is the whole-share one; a knob off its rail carries an arrow; 恢复成现有池子 restores the way of sharing; saved baskets are
  linked; tables fit and keep their row names while numbers scroll; the small print defines 最多跌多少, t and 一份账.
- Left open, for the lead: 可以入池 beside 看不出有帮助 reads as a conflict to a new reader (kept, DX186); the long-short book
  sits under 说明; the shared chart's toolbar is in English and its curve names carry model ids (G146).
- The lead's three additions, from the owner using the page: the button says any number of baskets can be kept, and shows
  还没存 and 已存 N 个; a record (`home/basket_notes.yaml`) puts one line about the new base book under the base tier, with a
  link to IDEA-095; a kept line holds a mark of each curve, and the list says 存的时候用的是旧曲线 where a curve is another one
  now (lines of the page before this one say it where a corrected curve came in).
- One more row in the old-against-new table: M-010, 070 long only, 086, 051 long-short (算上相关性), 0.69 and −15.7% on the old
  page, 0.73 and −22.7% now; with the old 051 curve the new method would give −15.9%.
- Files: `alpha_research/research_pack/home/basket.py`, `home/basket_notes.yaml`, `alpha_research/portfolio/basket.py` (one help
  line), `tests/unit/test_basket_page.py`, `docs/guides/research_home_page.md`, this file. No run, trial, ledger row, gate or
  config value. Pictures with the books on exchange data covered are in the lead's plan folder, not in git.
- Not started, a follow-up after the merge: one row per ticked strategy, with the basket's numbers when it is taken out.
- Status: IN PROGRESS (draft PR; the lead's look and a second person's recomputation remain)

### 2026-12-25 — RF-TEAM G293: every line of the chart can be hidden (strategy-basket)
- Lead's message of 25 December, from the owner's use: a line of the chart could not be hidden. The shared chart makes the
  names of a compact chart into buttons (G301, PR 489); look B kept the names off wide screens, so it now shows them at
  every width, in dark ink on its white card too, with the colon beside the name.
- The page's own dressing of the chart (the end labels, the fill, the range) runs again after a name is clicked or another
  start month is picked, also when the market's line is the only one shown.
- Files: `alpha_research/research_pack/home/basket.py`, `tests/unit/test_basket_page.py`, `docs/guides/research_home_page.md`.
- PR 489 is on main and merged into this branch.
- Status: [COMPLETE]

### 2026-12-25 — RF-TEAM G293: the lead's look, three repairs and a second person's recomputation (research lead)
- Recomputed with code of my own (month-end sizes from the 36 months before, equal risk contribution, the two clocks, the
  fall and the regression against the pool): nine baskets, among them the old base book alone and with IDEA-001, 017, 049,
  070 and 086, and the owner's two kept baskets. Every Sharpe ratio, deepest fall, yearly gain beyond the pool and own
  Sharpe ratio agrees with the page to the digit shown; the t values differ by 0.01 at most.
- The saved books are the runs' files with the bill rate taken off at 1/252 a session (the runs took 1/360), so the page's
  daily lines differ from the files by at most 0.7 basis points a day.
- Repaired: with several newcomers the large sentence now answers for the basket as a whole; it used to list each one, over
  eight lines on a phone. An address that names a book of the closed list opens with that list open: the owner's basket of
  00:08 opened from its old address had lost two of its seven strategies. The words for a book that sells short speak of
  the book only.
- Files: `alpha_research/research_pack/home/basket.py`, `tests/unit/test_basket_page.py`, `docs/guides/research_home_page.md`.
- Status: [COMPLETE]
