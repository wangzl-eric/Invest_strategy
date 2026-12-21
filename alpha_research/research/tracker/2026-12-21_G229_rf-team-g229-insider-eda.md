### 2026-12-21 — G229: IDEA-112 EDA run: insider buying breadth, narrow recommended (researcher session bond-state)
- On the lead's go, ran the EDA by the plan committed in 23cca333 (PR #409). The Form 4 filters are IDEA-084's,
  imported unchanged. Filings read to 2025-09-30; every market return read ends by 2021-12-31.
- Chain: who and pressure hold (80% of purchase filings by officers or directors; breadth Spearman −0.68 with SPY's
  prior six months), the trace holds (score vs SPY's prior six months −0.53, not a price signal; not a filer count).
- Looks (signal ledger rows 88, 89, family value): P7-1 slope of SPY's next-252-session excess return on the score
  +0.027, NW t 1.35 (BH p 0.27); P7-2 the tilt's own return +0.129% a month net of 1x costs, t 1.04.
- Failure review: three months give 95% of the training gain (2020-04, 2020-03, 2015-10); without them t 0.08. The
  underweight side lost −10.4% in sum (rallies when insiders were quiet), the overweight side made +28.8%.
- Recommendation by the plan's §6 "otherwise" band (1.0 ≤ t < 1.65): narrow; the narrowing is a buy-side-only tilt,
  testable only on the unseen months. Lead decision pending.
- Also: IDEA-084's card named Jiang & Zaman's journal wrongly (Journal of Empirical Finance); corrected to the JBF.
- Files: `knowledge/studies/2026-12-21_eda_insider-market-tilt/` (insiderdata.py, checks.py, run_looks.py,
  run_panels.py, build_page.py, eda.md, eda_results.json, p7_looks.json, data/, insider_market_tilt_eda.html,
  study.yaml), `knowledge/reports/IDEAS.md` (IDEA-112 eda line, IDEA-084 journal), `knowledge/studies/INDEX.md`,
  `alpha_research/research/lineage/models.yaml` (M-195, M-196).
- Status: COMPLETE (EDA); lead decision pending

### 2026-12-22 — G229: IDEA-112 lead decision close recorded; Chinese card line (researcher session bond-state)
- The lead's decision (close, 2026-12-22, recomputed from data/monthly.csv.gz) written into eda.md §8 in the lead's
  words; the card's *eda:* line and study.yaml next_step say close; the breadth stays a research input (role
  conditioner, not traded). Card status unchanged (unvalidated), as for IDEA-108 and IDEA-109.
- IDEA-112 added to `alpha_research/research/cards_zh.yaml` and stamped, ahead of #411's check.
- Files: eda.md, study.yaml, knowledge/reports/IDEAS.md, alpha_research/research/cards_zh.yaml
- Status: COMPLETE
