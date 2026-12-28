### 2026-12-28 — G316: the dollar as the safe part (IDEA-119), card and plan (researcher session base-book, G307)
- Why: shares and Treasuries fell together in 36 months of 2006-02 to 2025-09, and the broad dollar index rose in 28 of them.
  The owner's direction: the dollar counts as an asset and needs a signal too. The lead asked for a card and a plan, text only.
- The card: when shares and Treasuries move together, the safe part of the book is held in dollars and not in Treasuries.
- The plan: first the plain fact on 1993-02 to 2005-12 (does the dollar-index future earn in the joint falls), then the switch, only
  if the fact holds, against 60/40, 60/20/20 with the dollar held all the time, and the same switch into cash. Every line is fixed before any number.
- Counted with shares and Treasuries only: 21 joint falls in the test stretch, 16 with the state on before. In 2006-02 to 2025-09
  the state was on before only 11 of 35, which speaks against the switch; the plan says so.
- A second reader rebuilt the counts with a program of their own; all agree. Their findings changed the plan: the switch must also
  beat itself into cash and hold without 1995 to 1997; two lines that could not fail became display only; one error formula was wrong.
- No dollar price of the reserved window RES-003 has been read. The run waits for the lead's written release.
- Files: `knowledge/studies/2026-12-28_eda_dollar-safe-asset/`, `knowledge/reports/IDEAS.md`, `knowledge/studies/INDEX.md`,
  `alpha_research/research/cards_zh.yaml`, `alpha_research/research/card_reasons_zh.yaml`
- Status: COMPLETE (closed the same day, next entry)

### 2026-12-28 — G316: IDEA-119 closed before the reserved years were opened (researcher session base-book, G307)
- The lead read the plan and stopped the card the same day. One form is closed: a switch set at
  the month's end and held for a month. With a state read once a month, joint falls are not told beforehand: 2006 to 2021 12.5% of
  the months with it on and 10.8% off, since 2022 32% and 30%. In a rough sum over two spans gain and loss about cancel.
- RES-003 was not opened and the switch was not computed. No predictive look, no trial.
- Recomputed with a second program (`seen_years.py`): nine warnings against the dates of the joint falls, and a fixed 20% in dollars
  on the seen years. It agrees with the lead's program, apart from one month in one row (Treasuries below cash over 12 months).
- The failure review is in `eda.md` section 9. Next, the owner's direction of the same day: a state updated on
  every close, with fast and slow signals from many assets, on a new card. It was not tested here.
- Files: `tests/unit/test_eda_idea119.py`, `knowledge/studies/2026-12-28_eda_dollar-safe-asset/`, `knowledge/reports/IDEAS.md`, `knowledge/studies/INDEX.md`,
  `alpha_research/research/card_reasons_zh.yaml`
- Status: COMPLETE
