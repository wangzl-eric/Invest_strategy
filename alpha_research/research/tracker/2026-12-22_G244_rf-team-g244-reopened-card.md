### 2026-12-22 — G244: the home page showed a reopened card as closed (research lead)
- IDEA-067 was reopened and narrowed to currencies in PR 442, and its page on the research home page still said "已关闭" with the
  close of 2026-12-08 and its pass-chance reason. The page read the lead's decision on the card's old EDA and did not know the
  card's `*reopened:*` line.
- Now a dated `*reopened:*` line that is newer than every close (an EDA's conclusion or the lead's decision on it, a dated
  `closed` on the card, the triage line, a failed run) puts the card back on the open list: "重新打开，还没检验", with the reason on
  that line, or the state of its spec once one is written. A newer close closes it again; on the same day the close stands.
- IDEA-058's Chinese reason quoted t 2.97 for its first look. The re-read of G238 gives 1.91 (adjusted p 0.254), so the line now says
  the ranking points the right way and is not significant. The other cards' lines were compared with G238's table: none else moves.
- No verdict, trial count, gate or research number changes. Of the 111 cards only IDEA-067 has such a line.
- Files: `alpha_research/research_pack/home/pipeline.py`, `alpha_research/research/card_reasons_zh.yaml`,
  `docs/guides/research_home_page.md`, `tests/unit/test_research_home.py`
- Status: COMPLETE
