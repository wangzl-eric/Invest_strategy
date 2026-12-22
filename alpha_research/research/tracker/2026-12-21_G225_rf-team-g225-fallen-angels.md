### 2026-12-21 — G225: IDEA-110 fallen angels: card, citations checked, EDA plan before any data; six credit ETFs ingested and verified for the owner's sign-off (researcher session rf-team-g162-credit-hedge)
- From the idea harvest G222 (candidate A-01), judged well argued by the lead; the owner asked on 2026-12-21 for such ideas to go to cards, EDA and the test (DX165).
- Card IDEA-110 (family `credit`, role `alpha`, 10/15): ANGL (or FALN) instead of HYG in the credit sleeve. Every citation was checked against the paper or issuer document (`knowledge/studies/2026-12-21_eda_fallen-angels/citations.md`). The check changed the case: Ambrose, Cai and Helwege (2012) find no recovery where the downgrade carried no news; most repricing now comes before the cut (ECB 2020, FTSE 2025); the funds keep old fallen angels with no time limit; and the Ba bucket has the highest alpha of the rating buckets (Frazzini-Pedersen 2014), so a BB tilt is the rival explanation. Ben Dor and Xu (2011) could not be read.
- EDA plan committed before any data: the test splits the forced-sale claim (excess concentrated in the 24 months after the downgrade waves of 2015-12 and 2020-02) from the BB-tilt claim (steady excess); three P7 looks in family `credit`, train only.
- Data: ANGL, FALN, HYBB, SHYG, VCSH, IGSB ingested into `yfinance/bars/etf_us/1d` (`config/universe/etf_lake.yaml` group `credit_ladder`) and verified: no FAIL, no WARN for the six; report `docs/data/history/2026-12-21_credit_ladder_etf_verification.md` waits for the owner's sign-off; nothing read for research.
- Owner page (Chinese HTML, the card's one report): `knowledge/studies/2026-12-21_eda_fallen-angels/fallen_angels.html`.
- New theme `credit-sleeve` (IDEA-110; G226 adds its card).
- Files: knowledge/reports/IDEAS.md, knowledge/studies/2026-12-21_eda_fallen-angels/ (eda_plan.md, study.yaml, checks.py, citations.md, eda.md, eda.ipynb), alpha_research/research/themes/credit-sleeve/theme.yaml, config/universe/etf_lake.yaml, docs/data/{ledger.jsonl,DATA_TRACKER.md,history/2026-12-21_credit_ladder_etf_verification.md}, data/verification/yfinance/bars/etf_us/2026-12-21/, this file.
- Status: COMPLETE for the first deliverable (card + plan + data for sign-off); the EDA waits for the owner's sign-off. PR not merged by the researcher.

### 2026-12-22 — G225: IDEA-110 EDA run after the owner's sign-off; recommendation narrow (researcher session rf-team-g162-credit-hedge)
- Owner's sign-off of the six credit ETFs (WARN, 2026-12-22 about 07:53 SGT, relayed by the lead) recorded in the data ledger with its use limits; origin/main merged (cards, zh lines and ledger events of both sides kept).
- EDA run as planned: monthly data to 2025-09-30, 10 implication rows, three P7 looks in family `credit` (signal-ledger rows 92-94, t 2.43 / 2.03 / 2.59, clock 2021-12-31). Returns link holds (residual +0.35% a month higher after waves, t 2.52); pressure and trace refuted on the plan's dates (the fall came before each wave); W2's excess sits in the Fed's months; 2022-01 to 2025-09 residual -3.3% a year (t -4.22); BB-tilt rival undecided (vs HYBB t 1.13).
- Recommendation: narrow (ANGL in place of HYG only after a wave dated by a free real-time signal); lead decision pending. Owner page fallen_angels.html (Chinese, one report).
- Lineage M-203 to M-206 added (renumbered from M-200 to M-203 on 2026-12-22: #416 took M-200 to M-202) for the page's curves.
- Files: knowledge/studies/2026-12-21_eda_fallen-angels/ (state.py, checks.py, p7_looks.py, build_page.py, eda.md, eda_results.json, p7_looks.json, results/, fallen_angels.html, study.yaml), knowledge/reports/IDEAS.md, alpha_research/research/lineage/models.yaml, docs/data/ledger.jsonl and DATA_TRACKER.md (sign-off), this file.
- Status: COMPLETE for the EDA; lead decision pending; PR not merged by the researcher.

### 2026-12-22 — G225: IDEA-110 residual reading corrected after the lead's review (researcher session rf-team-g162-credit-hedge)
- The plan's residual has the training average alpha taken out, so a zero residual means "as good as the training average". Added the level beyond the controls (residual + alpha, same betas, NW lag 3) wherever a level is read: page tables 3 and 5, figures 2 to 4, sections 1, 2, 8; eda.md sections 1, 2, 3, 4, 6, 8, 9; card and study.yaml. New script beyond_controls.py writes results/beyond_controls.json; a second reading made after the results.
- Withdrawn: "worse than no excess", "ANGL did worse than its controls", "strongly negative, not zero" after 2021 (beyond the controls -0.63% a year, t -0.80); the without-Fed line restated (+1.80% a year, t 1.27); the pre-wave fall restated (-0.62%, -0.49% beyond the controls; the residual's -1.96%, -1.83% is mostly alpha taken out).
- Recorded verdicts kept (the plan fixed the residual with alpha); the second reading leaves wave_drawdown and wave_v_shape refuted. The three looks stand. Recommendation still narrow, reason rewritten; next step to judge a wave signal against published yearly fallen-angel volumes (2001-02, 2005, 2008-09, 2015-16, 2020), not started.
- Files: knowledge/studies/2026-12-21_eda_fallen-angels/ (beyond_controls.py, build_page.py, eda.md, fallen_angels.html, study.yaml, results/), knowledge/reports/IDEAS.md, this file.
- Status: COMPLETE; lead decision pending.

### 2026-12-22 — G225: IDEA-110 looks' t at the right Newey-West lag (researcher session rf-team-g162-credit-hedge)
- run_look passes the horizon in sessions (21) as the NW lag in rows; with month-end scores a row is a month, so the right lag is 1. right_lag.py reproduces the recorded t at lag 21 from the same inputs and cut, then reads lag 1: P7-1 1.69, P7-2 1.81, P7-3 1.10 (recorded 2.43, 2.03, 2.59). Ledger rows unchanged; the tool fix is G238 (not touched here).
- Page table 4 and conclusion, eda.md section 7 and reason, card and study.yaml now rest on the right-lag numbers. Recommendation still narrow.
- Files: knowledge/studies/2026-12-21_eda_fallen-angels/ (right_lag.py, results/right_lag.json, build_page.py, fallen_angels.html, eda.md, study.yaml), knowledge/reports/IDEAS.md, this file.
- Status: COMPLETE; lead decision pending.

### 2026-12-22 — G225: IDEA-110 lead decision narrow; sign-off limit SL-010 (research lead)
- Decision: narrow. ANGL replaces HYG only after a downgrade wave dated by a free real-time signal; no screen before that signal is checked against published yearly fallen-angel volumes without reading ANGL's returns; if none is found the card closes. The lead re-ran `right_lag.py` from the lake: t 1.69, 1.81, 1.10.
- SIGNOFF_LIMITS.yaml SL-010 records the owner's use limits for the six credit ETFs in words (per symbol and period, so the tool does not check it).
- Files: knowledge/studies/2026-12-21_eda_fallen-angels/{eda.md,study.yaml,fallen_angels.html}, knowledge/reports/IDEAS.md, knowledge/studies/SIGNOFF_LIMITS.yaml, this file.
- Status: COMPLETE.
