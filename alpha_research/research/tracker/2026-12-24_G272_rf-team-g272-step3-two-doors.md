### 2026-12-24 — G272: Step 3: a card page opens with its two report doors, each with the page's own answer (researcher session page-design)
- Step 3 of the redesign plan (`docs/plans/2026-12-23_research_pages_redesign.md`, section 11). Under a card's name and
  verdict stand 探索分析报告 and 回测报告 as two doors (one column on a phone), each with the mark of its page's kind, its day,
  the 中文 / English switch when both exist, and the page's own answer quoted word for word: the lead's 一句话 line, else
  the first 结论 paragraph (its 结果 sentence when there is one). A missing page is a dashed door that says why. The side
  column keeps only 相关页面 and 试验明细; the tiles carry the same small marks. No number and no verdict changed.
- The card's history shows its latest three events; the older ones fold into 更早的 N 条 (plan section 5).
- Differs from the plan's wording: the lead's box 一句话 comes before the first 结论 line, because on the card pages
  read it is the shorter and newer answer. A page with neither shows no sentence.
- Files: `alpha_research/research_pack/home/{reports,page,server}.py`, `tests/unit/{test_card_reports,test_research_home}.py`,
  `docs/guides/research_home_page.md`.
- Status: COMPLETE
