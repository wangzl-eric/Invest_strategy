<!-- 2026-12-01: created by Claude (UP-28 follow-up, owner decision DX54). -->
# Research themes

One folder per researcher theme of the research team (DX53). Each holds:

- `theme.yaml`: the theme, its researcher, when it opened, `status` (open / closed),
  `outcome` (proposal / closed, set with the final deliverable) and `cards`, every IDEAS card
  the theme wrote. The researcher adds a new card here in the card's PR.
- `close_memo.md` (结题书), when the theme stops: sections *Question and thesis*, *Cards*
  (each card with the last level it reached and its verdict), *What the data said* (each link of
  the economic chain supported, refuted or undecided), *What is kept* (conditioners, datasets,
  tools), *Next*.
- `share_report.md` (研究过程分享报告), with every final deliverable (a proposal or the close
  memo): the research process told for a reader outside the team, in Chinese, sections 问题 /
  走过的路 / 关键图 / 学到了什么 / 下一步, every card named, at least three figures saved in
  the folder (taken from the EDA panels and research packs), every number traceable to its file
  or ledger row.

The levels a card climbs (card → eda → spec → screen → proposal) and the final check:

    python -m alpha_research.lead deliverable IDEA-0NN --level card|eda|proposal
    python -m alpha_research.lead deliverable IDEA-0NN --level spec|screen --spec <signal.yaml|condition.yaml>
    python -m alpha_research.lead deliverable --theme <name> --level final
    python -m alpha_research.lead team

Design: `docs/plans/2026-12-01_research_team_design.md`, section "Deliverables".
