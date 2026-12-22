### 2026-12-22 — G265: every card's reason on the home page in Chinese, and a check that keeps it so (research lead)
- Why: IDEA-090 went live as closed with an English reason. Its Chinese line in `card_reasons_zh.yaml` carried the
  fingerprint of the researcher's recommendation, and the page rightly dropped it when the lead's decision replaced that text.
  Nine more stopped or narrowed cards showed English too: 093 and 096 for the same reason; 106 and 108 to 113 never had a
  line. The file's header said `home check` lists the lines that no longer match; it only checked their form.
- What: Chinese lines for these ten cards and for 24 method and not-started cards, so that every card's reason reads in
  Chinese. `home check --reports` (pre-commit) now compares the line of each stopped, narrowed or open card with the record of
  the working tree, refuses a missing or outdated one and prints the fingerprint to set. Reasons read from the shared
  database are left out. A failed run without a `*screen:*` line on its card is now labelled 账本, where it was read.
- Seen, not changed: IDEA-110's `eda.md` still gives the lead's first decision (narrow); the close of 2026-12-22 (after G240)
  stands on the card only. The Chinese line says closed. PR 427 edits that folder and can carry the correction.
- The hook runs when IDEAS.md, a study or a spec changes, which is where a reason changes. An edit of `card_reasons_zh.yaml`
  alone does not start it: that needs one more path in `.pre-commit-config.yaml`, left to the owner.
- The lines of IDEA-108 and IDEA-109 carry no figures (futures data, vendor terms).
- No verdict, number, gate or card text changed.
- Files modified: `alpha_research/research/card_reasons_zh.yaml`, `alpha_research/research_pack/home/{charter,cli,pipeline}.py`,
  `tests/unit/test_research_home.py`, `docs/guides/research_home_page.md`
- Status: [COMPLETE]
