### 2026-12-21 — G226: IDEA-111 one credit-cycle rule: card, citations checked, EDA plan before data (researcher session rf-team-g162-credit-hedge)
- The lead's first batch from the idea harvest G222: the five credit-sleeve candidates (B-02 spread level, B-04 forced-seller exit, B-06/IDEA-094 VIX-curve switch, B-11 deep-discount entry, IDEA-090 stress-volatility sizing) and A-04 (safe rungs of the credit ladder) folded into one card and one trial family, `credit` (with IDEA-100 and IDEA-110).
- Every citation checked against the paper (`knowledge/studies/2026-12-21_eda_credit-cycle/citations.md`). What the check changed:
  - Aramonte and Avalos is BIS Bulletin No 6, not the Quarterly Review.
  - In 2020 the recovery came from the Fed's announcements (IG about +7% on 23 March), not from the selling running out.
  - The high-yield ETF showed no large discount in 2020, while LQD's was about 5%.
  - Funds sold $236bn of Treasuries in 2020Q1, so the exit goes to bills.
  - Harvey and others (2018) found volatility targeting slightly improved hedged credit, so the harvest's volatility argument is dropped.
  - Greenwood and Hanson (2013): poor issuer quality lowers returns at any spread; recorded as a failure condition that cannot be measured.
  - Asvanunt and Richardson, and Giesecke and others: abstract only.
- EDA plan committed before any data. It has three parts:
  - A: spread level, can run now.
  - B: run trace; needs ICI weekly flows and iShares NAV, which both refuse scripts, so they need hand downloads on the owner's yes.
  - C: safe rungs; waits for the G225 sign-off.
  - At most three P7 looks, family `credit`; the third runs only if part B's data arrive.
- Card IDEA-111 added to theme `credit-sleeve`; owner page `credit_cycle.html` (Chinese).
- Files: knowledge/reports/IDEAS.md (IDEA-111 + reciprocal edges on 090, 094, 096, 100, 110), knowledge/studies/2026-12-21_eda_credit-cycle/, alpha_research/research/themes/credit-sleeve/theme.yaml, knowledge/studies/INDEX.md, this file.
- Status: COMPLETE for the first deliverable (card + plan); the EDA's part A waits for the lead's go; PR not merged by the researcher.

### 2026-12-22 — G226: IDEA-111 EDA run (parts A and C); recommendation narrow (researcher session rf-team-g162-credit-hedge)
- Lead's go 2026-12-22 after the owner's sign-off of the six credit ETFs; BAA10Y read from 1993 only (lead decision, plan amended first). VIX3M (VXVCLS) declared in study.yaml before any read, for the plan's P8 panel.
- Two P7 looks in family `credit`, clock 2021-12-31 (signal-ledger rows 95, 96): spread percentile on next-quarter duration-hedged LQD t 3.09, HYG t 1.90. P7-3 (run trace) not run, not counted: ICI flows and iShares NAV not in the lake.
- 13 implication rows: spread state audit, wide-spreads-pay, tight-spreads-widen (t 2.37), Treasuries-sold hold; safe-rung tilt refuted; pressure undecided (62%); the four run-trace rows blocked; the default-wave failure undecided by the plan's split, though in 2008 the spread was wide three months before the worst quarter. The card's five failure conditions are tabled one by one against the plan's rows (owner page table 1, eda.md section 4).
- Recommendation: narrow (spread level alone, sizing the base book's hedged credit, exit to bills); lead decision pending. Owner page credit_cycle.html rebuilt as the card's one report, the pre-data page kept as its appendix.
- Files: knowledge/studies/2026-12-21_eda_credit-cycle/ (state.py, checks.py, p7_looks.py, build_page.py, eda.md, eda_results.json, p7_looks.json, results/, credit_cycle.html, study.yaml), knowledge/reports/IDEAS.md, this file.
- Status: COMPLETE for parts A and C; part B blocked on data; PR not merged by the researcher.

### 2026-12-22 — G226: IDEA-111 looks at the right Newey-West lag; how few months carry them (researcher session rf-team-g162-credit-hedge)
- After the lead's review: run_look used the 63-session horizon as a 63-row NW lag on month-end rows; right_lag.py reproduces the recorded t, then reads lag 3: P7-1 1.64, P7-2 1.15 (recorded 3.09, 1.90). Ledger rows unchanged; tool fix is G238.
- Description of the recorded looks (not counted), monthly, training, lag 3: without 2009-01..06 and 2020-03 LQD t 1.21, HYG t 0.35; without 2008-07..2009-06 and 2020-03 t 1.92, 1.89; same-quarter SPY held fixed t 2.31, 2.13. Matches the lead's numbers. The earlier "slope unchanged without 2008-07..2009-03" withdrawn as a robustness claim.
- Short window: 1998-01..2002-12 percentiles on 60-119 month-ends; 5 of LQD's 47 wide training months (2002-08..12) rest on it.
- Page (tables 3, 3b, conclusion, sections 2 and 8), eda.md (1, 2, 6, 7, 8), card, study.yaml rewritten on the right-lag numbers. Recommendation still narrow, reason rewritten. IDEA-111 levels have no fitted constant taken out, so the IDEA-110 alpha question does not arise.
- Files: knowledge/studies/2026-12-21_eda_credit-cycle/ (right_lag.py, results/right_lag.json, build_page.py, credit_cycle.html, eda.md, study.yaml), knowledge/reports/IDEAS.md, this file.
- Status: COMPLETE; lead decision pending.

### 2026-12-22 — G226: IDEA-111 lead decision narrow (research lead)
- Decision: narrow to the spread level as a sizing input for the base book's hedged credit; safe-rung tilt dropped; no trial until the pace of adding when wide is fixed; the run-trace half waits for a hand download of ICI flows and iShares NAV. The lead re-ran `right_lag.py`: t 1.64 (LQD), 1.15 (HYG).
- Files: knowledge/studies/2026-12-21_eda_credit-cycle/{eda.md,study.yaml,credit_cycle.html}, knowledge/reports/IDEAS.md, knowledge/studies/INDEX.md, this file.
- Status: COMPLETE.
