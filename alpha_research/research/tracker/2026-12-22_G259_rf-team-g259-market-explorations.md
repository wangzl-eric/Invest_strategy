### 2026-12-22 — RF-TEAM G259: market explorations are listed on the home page (research lead)
- Why: the Treasury exploration (G252, PR #430) belongs to no card, so the only way to it on the home page was a link behind one of its findings. The owner asked that every result can be found on the home page.
- What: one line above the strategy cards and a block at the top of `/findings` list every whole-market exploration page (`日期_短名_数据探索.html` without a card number), committed or kept only in the owner's reports folder (marked so). The findings page no longer counts "market" as a card.
- A study whose page stays on the owner's computer names it in `findings.yaml` (`page:`), so its findings open that page and not a Markdown file that does not exist (needed by G251, PR #433).
- Files: `alpha_research/research_pack/home/{findings_view,page}.py`, `knowledge/shared/findings.py`, `docs/guides/research_home_page.md`, `tests/unit/test_findings_library.py`
- No research number, card, gate or recorded result changes.
- Status: [COMPLETE]
