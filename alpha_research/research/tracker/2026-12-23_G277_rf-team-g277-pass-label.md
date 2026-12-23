### 2026-12-23 — G277: 通过 means the card may go into the strategy pool (DX186) (research lead)
- The owner, on the home page's green 通过 over closed cards: "我们应该是把所有的 candidate 就可以考虑加入实盘或者是 paper trading 的，或者是到我们的
  那个因子或者策略池的那个策略都显示通过", and on IDEA-070: "是通过是可以放的意思". So the word is now said of the card as a whole
  (`pipeline.Row.outcome`): a book in the pool, or a dated `*pool pick:*` line with the owner's word. What one run's own test said is 过线 or
  没过线. A PASS nobody has decided on reads 检验过线，等主管决定能不能入池.
- Today: 通过 = IDEA-037 (its book is a candidate in the pool) and IDEA-070 (pool pick). 没通过 = the other 23 cards with a recorded trial that are
  finished, IDEA-049 (no-go review) and IDEA-067 (closed on a condition written before the run) among them. IDEA-096 stays open.
- IDEA-070: status graveyard -> screened-pass, with the line `*pool pick:*`; the lead's close of the same morning stays on the card as history. Its
  two pages, `eda.md`, `study.yaml` and notebook say the same. No number, ledger row, gate or verdict changes, and it is no promotion.
- `scripts/check_ideas_integrity.py` checks the new line (a PASS on a `*screen:*` line, a card that was not turned down since, once per card).
- Files: `alpha_research/research_pack/home/{pipeline,page,threads}.py`, `scripts/check_ideas_integrity.py`, `knowledge/reports/IDEAS.md`,
  `alpha_research/research/card_reasons_zh.yaml`, `knowledge/studies/2026-12-02_eda_idea070_factor_momentum_gate/`,
  `docs/guides/research_home_page.md`, `tests/unit/{test_research_home,test_idea_funnel}.py`
- Status: COMPLETE
