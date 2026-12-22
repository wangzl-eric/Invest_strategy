### 2026-12-23 — G272: plan for the research pages: one light look, a band that names the kind, seven steps (page-design)
- The plan for the home page and the reports: one light look (dark only inside `/embed`), seven kinds of page each with its own band (数据探索 light with dots, 回测 solid dark with one line), five entries on the home page instead of nine, seven steps with files, tests and size. It names six conflicts with the draft reporting charter (PR #375) and decides none of them.
- A Chinese page for the owner: what is wrong now in pictures, light beside dark, the seven kinds, the path before and after, and four samples with real content (home, card IDEA-103, its 数据探索, its 回测) that open and can be clicked at desktop and phone width.
- Measured on the live site on 2026-12-22: 29 of 136 report pages name their kind at the top, 74 do not fit a phone, a card's reports start 2.6 phone screens down, no list of new pages exists.
- Step 1 (the server adds the band when it sends an old page, no file changes) was tried on copies of all 136 pages: the words of the page stay equal on 136 of 136, all fit a phone afterwards, about 10 ms per page.
- Nothing on the live site and nothing in a page builder changed. No trial, no look at data, no new number: the samples repeat saved results.
- Files: `docs/plans/2026-12-23_research_pages_redesign.md`, `docs/plans/2026-12-23_research_pages_redesign/` (owner page, `look.py`, `layer.py`, `page_kinds.yaml`, `samples.py`, `build_page.py`, `measure.py`)
- Status: COMPLETE (the plan; the seven steps are not started)
