### 2026-12-21 — G231: IDEA-113 card and EDA plan: hold the S&P 500 only overnight (researcher session bond-state)
- New card IDEA-113 (B-14 of the G222 harvest; owner decision DX174 of 2026-12-21 allows close-to-open holding).
  SPY is bought in the closing auction and sold in the opening one, at the all-day hold's volatility (capped at 2x),
  judged against SPY held all day, net of two fills a day. Family `flow_positioning`, role `alpha`, data in the lake;
  ES is frozen, so the live form is SPY.
- Seen data disclosed: the best-book EDA and the flow-features exploration read ES's night and day over 2010-2021,
  so the look there is not fresh. SPY's opens of 1993-2009 have not been read here; that window takes the first look.
- Citations were checked against the papers: Lou, Polk & Skouras 2019, Boyarchenko, Larsen & Whelan (SR917) and their
  2026 Liberty Street note in full text; Berkman et al. 2012 and Kelly & Clark 2011 from the abstract. Cliff, Cooper &
  Gulen could not be read and supplies no number.
- The published record changed the logic: about 60% of the broad market's premium is overnight, not all of it; the
  futures drift was about zero over 2021-25 and the overnight ETFs closed. Durability is scored 2/5.
- Costs: 0.5 bp a side (auction fills) and the screen's 2 bp floor (about 10% a year for two fills a day). An edge
  that survives only below the floor is "narrow", the floor being the owner's.
- `blocked by:` a close fill in the review engine (`t+1_open`), for the spec stage only.
- Files: `knowledge/reports/IDEAS.md` (IDEA-113, its table row, edges on IDEA-076/077/095),
  `knowledge/studies/2026-12-21_eda_overnight-sp/` (eda_plan.md, study.yaml, scaffold), `knowledge/studies/INDEX.md`,
  `alpha_research/research/themes/harvest-premia/theme.yaml`.
- Status: COMPLETE (card and plan); the EDA follows after the lead's go

### 2026-12-22 — G231: IDEA-113 Chinese line for the research home page (researcher session bond-state)
- On the lead's request, ahead of #411's check that every card on main has a line: IDEA-113 added to
  `alpha_research/research/cards_zh.yaml` and stamped (`home stamp IDEA-113`); `home check` OK.
- Files: `alpha_research/research/cards_zh.yaml`
- Status: COMPLETE
