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
