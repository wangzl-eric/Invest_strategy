### 2026-12-22 — G245: credit exploration report (researcher session rf-team-g162-credit-hedge)
- The first stand-alone exploration report (探索分析报告, owner by voice 2026-12-22: data exploration apart from the
  card's exact backtest), on US high-yield credit and fallen angels, one page for IDEA-110 and IDEA-111. Sections:
  product, data, distribution, relation to stocks and rates, the Baa spread over the business cycle with NBER's
  turning points and announcement dates, inflation and policy, the card's own checks (moved word for word), and what
  was learned with three untested hypotheses. Description only: no state is paired with a later return of a traded
  asset, so no counted look was spent. Data to 2025-09-30.
- Panel plan committed before any panel was computed (`exploration_plan.md`, 4e8e7889); panels added later are listed
  in its section 9.
- Data: six FRED series ingested with PIT lags (BAA, AAA, GS10, FEDFUNDS 35 days; DRTSCILM 50; USREC 700). Verify run
  FAIL: DRTSCILM's value range (a net percentage down to -32.4 against the check's -20 floor; held out, waits for the
  lead) and the golden rows, which sit outside a partial manifest (as on 2026-12-21). Validation sent to the lead.
- Reserved windows: no Treasury-based series is read for 1970-1992 (RES-001); the long spread is Baa - Aaa, BAA10Y from
  1993. The rows are dropped as they are read; every saved number was the same before and after the guard.
- Findings (first look sent to the lead): at 10% volatility the high-yield funds' worst-1% monthly loss is about 11%
  against 7% for SPY; ANGL's monthly variance is 61% explained by SPY and IEF, nearly all SPY, with the IEF beta gone in
  stress months; the 12-month change in the Baa spread leads industrial production by 3-5 months; the spread's low
  comes 3 to 35 months before a recession; NBER announces a start 4-12 months late and an end 8-21 months late; since
  1993 the spread follows VIX and its relation to inflation changed sign around 1985.
- Shared, reusable parts: `knowledge/shared/eda/explore.py` (distribution, tails, worst periods, autocorrelation,
  drawdowns, Newey-West regression with variance shares, rolling betas, lead-lag, NBER cycles, recession alignment and
  table, widening episodes) with `nber_cycles.yaml` (copied from nber.org with links) and 11 unit tests.
- The page `fallen_angels.html` became `2026-12-22_IDEA-110_堕落天使债_数据探索.html` (git mv); `build_page.py`
  refuses to run (superseded); IDEA-111's page links to sections 1-6 at its top; walkthrough notebooks regenerated.
- Gilchrist-Zakrajšek spread: file and terms given to the lead, not downloaded.
- Files: alpha_research/quant_data/pit.py, tests/unit/test_pit.py, knowledge/shared/eda/explore.py,
  knowledge/shared/eda/nber_cycles.yaml, tests/unit/test_eda_explore.py, knowledge/studies/2026-12-21_eda_fallen-angels/
  (exploration_plan.md, exploration.py, build_exploration_page.py, results/exploration/, the renamed page, build_page.py,
  study.yaml, eda.md, eda.ipynb), knowledge/studies/2026-12-21_eda_credit-cycle/ (credit_cycle.html, build_page.py,
  eda.ipynb), knowledge/reports/IDEAS.md, knowledge/studies/INDEX.md, docs/data/ledger.jsonl and DATA_TRACKER.md (written
  by the ingest and verify runs), data/verification/fred/macro/global/2026-12-22/, this file.
- Status: COMPLETE (the lead box and the DRTSCILM decision are the lead's)

### 2026-12-22 — G245: lead's review applied (data checks, five readings, section 8 as findings) (rf-team-g162-credit-hedge)
- Data (lead's decisions): the FRED verifier lets a "Net Percentage" series run from -100 to 100 and reads golden and
  identity series outside a partial manifest from the lake (a check without a file is "not run", never passed); two
  DRTSCILM golden values (83.6, 71.2). Lags measured from ALFRED first releases and the Fed's survey archive: BAA/AAA 49,
  GS10/FEDFUNDS 44, DRTSCILM 55 (the 1997-2002 surveys came out up to 55 days after the quarter's first day), USREC
  700 kept. Six series ingested again; verify run 2 PASS (golden 5/5); run 1's FAIL row and report kept. Sign-off is
  the owner's (the plan said the lead's; corrected). Note: `docs/data/history/2026-12-22_g245_fred_credit_series/`.
- Readings corrected (the earlier entry's findings above are superseded where they differ):
  - Tails: without the 50 days 2020-02-20..04-30, ANGL's daily excess kurtosis is 7.0 (48 with them; SPY 7.6). At 10%
    volatility the 5% monthly shortfall on each fund's long sample is close to SPY's in the same months (HYG 6.6% vs
    6.2%, LQD 6.3% vs 6.5%, ANGL 6.0% vs 5.9% from 2012-05). The "11% against 7%" was a mean of two months.
  - Drawdowns: by day 2020 is deeper than 2022 (ANGL -29.3% vs -19.3%); only month-ends show the reverse.
  - The low before a recession, searched since the previous recession ended: 8 to 70 months (Baa-Aaa), 10 to 75
    (BAA10Y): no steady lead. The final widening starts 0 to 14 months before.
  - New first table of section 5: in five of six recessions since 1980 the spread had reached its in-recession widest
    by the month NBER announced the start (+1, -8, +3, +1, 0, +2).
  - Lead-lag: BAA10Y on industrial production peaks at +5 (-0.59) with 2008 and at +1 (-0.40) without 2007-06..2010-12.
  - Widenings on one scale (each series' top 10% of 12-month rises since 1993, chosen after the fact): 2011 and 2022
    pass only on Baa-Aaa and barely; both spreads have close to half their widenings without a recession. My own 2011
    story said BAA10Y widened less; it widened more (+0.83 vs +0.71); corrected.
- Section 8: five findings, each with a number, its place on the page, its driver and its timing against stress
  (DX179); three untested hypotheses (one replaced: the fund discount to NAV in a liquidity event).
- Shared: `recession_lead_table`, `nber_timing_table`, `widening_by_quantile` in `knowledge/shared/eda/explore.py`,
  14 unit tests.
- Files: alpha_research/quant_data/{verify_fred.py,pit.py}, tests/unit/{test_fred_lake.py,test_pit.py,test_eda_explore.py},
  knowledge/shared/eda/explore.py, docs/data/history/2026-12-22_g245_fred_credit_series/, data/verification/fred/macro/
  global/2026-12-22/, docs/data/ledger.jsonl and DATA_TRACKER.md (written by the runs and the tracker CLI), the IDEA-110
  folder (exploration.py, build_exploration_page.py, results/exploration/, the page, exploration_plan.md, study.yaml),
  knowledge/studies/INDEX.md, this file.
- Status: COMPLETE (the owner's sign-off of the six series is pending; the page does not go out before it)

### 2026-12-22 — G245: both credit pages named by the standard (DX177), waiver removed (rf-team-g162-credit-hedge)
- After main took PR 425 (lead): the pages are `2026-12-22_IDEA-110_高收益信用与堕落天使_数据探索.html` and
  `2026-12-22_IDEA-111_信用周期定信用仓位_数据探索.html` (git mv; study.yaml, eda.md, IDEAS.md, both builders and
  IDEA-111's link box follow). The old names `fallen_angels.html` and `credit_cycle.html` are in
  `alpha_research/research/report_names.yaml`, so old links still open. `PENDING_NAMES` and the `pending` rule are gone
  from `alpha_research/research_pack/home/reports.py`; its test now checks the two standard names and that an unnamed
  page in those folders is reported.
- Files: alpha_research/research_pack/home/reports.py, tests/unit/test_card_reports.py,
  alpha_research/research/report_names.yaml, both study folders, knowledge/reports/IDEAS.md, this file.
- Status: COMPLETE

### 2026-12-22 — G245: lead's second review — reading lines checked by script, panel 6d, phone view (rf-team-g162-credit-hedge)
- Four reading lines did not match their own charts (lead): figure 3.2 (63-day volatility peaks: HYG 50% 2008-12,
  ANGL 40% 2020-05), figure 4.1 (ANGL's SPY beta 0.55–0.59 only while March 2020 is in the window, then 0.33–0.43,
  0.24 in 2025-09; HYG 0.39–0.47, 0.34–0.39, 0.27), figure 4.2 (LQD's IEF beta 0.46–1.11, 0.69–0.84 in 2022),
  figure 6.1 (Baa − Aaa back to 0.90 by 2023-12 and 0.60 by 2024-12; BAA10Y 1.62 at the end of 2023). Rewritten from
  the saved results.
- `check_numbers.py` + `claims.py` in the study folder (machinery `knowledge/shared/eda/number_check.py`, unit tests):
  all 253 numbers of the top box, the "说明什么" lines of sections 1–6 and the findings have a key; the build fails on
  a mismatch. It found one more: table 3.1's monthly skew range is −1.0 to −1.2 (the page said −1.3).
- Table 5.5 and the top box give the counts: widenings without a recession BAA10Y 2 of 6, Baa − Aaa 3 of 6, 5 of 12.
  Table 6.1's "economy is good" reading is marked 推断.
- Panel 6d drawn (DRTSCILM passed run 2): bank tightening peaks in every recession (83.6 in 2008Q4) and in 2023 without
  one; its correlation with the spread's 12-month change is strongest at k = −1 quarter (BAA10Y 0.60, Baa − Aaa 0.47;
  without 2007Q2–2010Q4 0.55, 0.40): it moves with the spread, not ahead. Section 2 says run 1 failed on our own
  checker; the stale DRTSCILM lines are gone. The six series still wait for the owner's sign-off.
- Phone: the viewport line, the page CSS and responsive charts now come from `knowledge/shared/eda/explore.py`
  (`page_head`, `PAGE_CSS`, `PLOTLY_CONFIG`); wide tables scroll in their own box. Checked at 390 px: no sideways page
  scroll, 24 of 32 tables scroll, 16 charts 370 px wide.
- Files: knowledge/shared/eda/{explore.py,number_check.py}, tests/unit/{test_eda_explore.py,test_eda_number_check.py},
  knowledge/studies/2026-12-21_eda_fallen-angels/{exploration.py,build_exploration_page.py,check_numbers.py,claims.py,
  exploration_plan.md,results/exploration/section6.json,the page}, this file.
- Status: COMPLETE

### 2026-12-22 — G245: data owners — ICE line out, Moody's credit line (rf-team-g162-credit-hedge)
- The lead (the repo is public): figure 5.1 no longer draws ICE's high-yield spread; its comparison is one sentence of
  aggregates, saved alone in `results/exploration/hy_oas_aggregate.json` (correlation of monthly changes 2023-12 to
  2025-09, 21 months: 0.83 with BAA10Y, 0.56 with Baa − Aaa), keyed in claims.py. ICE monthly values are still in
  `results/exploration/section5.json` (series `hy_oas`) and the walkthrough `eda.ipynb` that prints it; both exist only on
  this branch, left as they are for the lead.
- Moody's Baa, Aaa and BAA10Y: spreads only, no raw yields in any table, hover or saved file; every table and chart of
  sections 5 and 6 carries 数据：穆迪 Baa、Aaa 收益率，经 FRED（圣路易斯联储）；版权归穆迪; the same line and the lead's
  cross-check against signed-off data are in `docs/data/history/2026-12-22_g245_fred_credit_series/README.md`.
  IDEA-111's page (on main) draws BAA10Y without the line; not rebuilt here.
- Files: exploration.py, build_exploration_page.py, claims.py, check_numbers.py, results/exploration/hy_oas_aggregate.json,
  the page, eda.ipynb, the data note, this file. No sign-off row written.
- Status: COMPLETE

### 2026-12-22 — G245: findings of IDEA-110 and IDEA-111, five each (rf-team-g162-credit-hedge)
- The lead: no finding deleted; two findings saying the same thing merged into one, exactly five per card. Each folder
  gets `findings.yaml` (format of PR 428's library): main's four, two of them merged, plus this exploration's
  (IDEA-110: the tail is the 50 days of March 2020, ANGL 48.5 → 7.0 against SPY 7.6; equity beta 0.58 in stress
  against 0.34 calm. IDEA-111: the spread at or past its widest when NBER announces, 5 of 6; no steady lead, and
  2 of 6 and 3 of 6 widenings without a recession).
- The page no longer adds the two spreads' widenings into "5 of 12": each spread is counted alone (the same
  sell-off, 2015–16, is in both). Number check rerun: 252 numbers in 47 lines.
- Checked with main's `knowledge/shared/findings.py` (`problems_in`, the branch does not have main merged yet) and
  `study_registry check`. Committed locally, not pushed (the lead's word).
- Status: COMPLETE

### 2026-12-23 — G245: the six FRED series signed off, both credit pages go live (research lead)
- The owner answered every decision waiting on the home page on 2026-12-22 at 23:30 SGT ("所有等待我的决定都按键一回复吧。", speech
  transcript, read as "answer each with the suggested reply"; for these series the suggested reply was "签收"). Asked once more in plain
  words whether to sign off the six series and upload the two pages to the public repository, they said "可以啊，" on 2026-12-23 at about
  01:28 SGT (voice, speech transcript). Two sign-off rows in the data ledger, PASS; the validation page is in
  `docs/data/history/2026-12-22_g245_fred_credit_series/`.
- Changed by the lead: the sentence about the pending sign-off, new lead boxes on both pages, `eda.md` of IDEA-110 (the close is the one lead
  decision, the narrow of the morning is named as the first decision of the day), one clause in IDEA-111's fourth finding.
- Main merged in up to PR #454 (G262, IDEA-067).
- Status: COMPLETE
