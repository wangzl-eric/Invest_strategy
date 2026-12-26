### 2026-12-24 — G272: Step 2 of the redesign, the home page turns light (researcher session page-design)
- The home page, card pages, 发现库 and 策略篮子 are light (white paper, thin rules, system font with PingFang SC). Colour now means only: amber what waits on the owner, green a passed gate, red a failed one; every other status is plain words. `/embed` (the frame inside the dashboard) stays dark, and a page opened inside the frame turns dark by one small script. The static copy and the friends' edition get no script.
- No cut sentences: the three line clamps are gone and the one English reason shown in a fold is whole. No scrolling inside the question panel or the board.
- A card page whose verdict sentence opens with 通过 or 没通过 no longer repeats the word in a pill above it (today only IDEA-070); the note on what a pass does not mean follows the sentence.
- No number, verdict, wording of a result or lead's box changed. The dark grounds are the dashboard's own (the plan said #12161d), so the frame does not show inside the app.
- Files: `alpha_research/research_pack/home/{page,basket,findings_view,friends}.py`, `tests/unit/test_research_home.py`, `docs/guides/research_home_page.md`
- Status: COMPLETE (step 2)
