# G245: six FRED series for the credit exploration report (2026-12-22)

Series: BAA, AAA, GS10, FEDFUNDS, DRTSCILM, USREC, ingested through `ingest_fred` for the exploration report of
IDEA-110 and IDEA-111. Signed off PASS by the owner on 2026-12-23, about 01:28 SGT (the two rows and the exact words are in
`docs/data/ledger.jsonl`); the page they signed off on is [validation_report.html](validation_report.html).

## Runs

| run | what | verify |
|---|---|---|
| 1 | ingest with assumed lags (35, 50, 700) | FAIL: DRTSCILM value range (8 quarters below −20, lowest −32.4); golden 0/3 (the golden series were outside the partial manifest) — report kept as `data/verification/fred/macro/global/2026-12-22/report_run1_FAIL.*` and its ledger row |
| 2 | verifier fixed, lags measured, the six series ingested again | PASS: 5/5 golden values, T10Y2Y identity 0.99984 of 12,618 dates, ZQ against DFF 107 contracts within 0.5 bp, H.4.1 buckets 1,250 weeks |

## Verifier fixes (lead's decisions, 2026-12-22)

- **Net percentages.** A series whose FRED title starts with "Net Percentage" (share of banks tightening minus share
  easing) may run from −100 to 100. Every other Percent series keeps −20 to 100. DRTSCILM's −32.4 is net easing.
  Two known values added to the golden list, confirmed by the lead on the Fed's release: DRTSCILM 2008-10-01 = 83.6 and
  2020-07-01 = 71.2.
- **Partial ingests.** A `--series` ingest writes a manifest of those series only. L5 (identities, ZQ) and L6 (golden)
  now read a series outside the manifest from its clean file in the lake. A check whose series the lake does not hold is
  listed as not run, and a golden value not run never counts as passed. This was the third partial ingest with the false
  FAIL (2026-12-18, 2026-12-21, 2026-12-22).
- Unit tests: `tests/unit/test_fred_lake.py` (partial manifest reads the lake; golden without a file fails; net
  percentage range both ways).

## Lags (alpha_research/quant_data/pit.py)

Measured as G209 does: the largest delay since 2010 between the reference date and ALFRED's first publication day,
outside the three federal shutdowns. Numbers in `alfred_lags.json`.

| series | was (assumed) | now | basis |
|---|---|---|---|
| BAA, AAA | 35 | 49 | 2017-05 and 2017-02; median 32; 1996–2009 at most 38. One batch on 2017-03-22 published 2016-10 to 2017-01 at once (80 to 172 days); FRED gives no cause; covering it would hold every month back five months, so it stays uncovered, like a shutdown |
| GS10, FEDFUNDS | 35 | 44 | 2015-08; median 31; 1996–2009 at most 38 |
| DRTSCILM | 50 | 55 | ALFRED from 2010: at most 46. Before: the Fed's archive (federalreserve.gov/boarddocs/snloansurvey, read 2026-12-22): the 1997–2002 surveys ran in January, May, August and November, and came out as late as 2000-08-25 and 1998-05-26, 55 days after the quarter's first day. FRED's 1998-10-01 value (36.4) is the November survey, not the special one of September ("nearly a quarter" tightened). 1990–1996 is not in the archive: unmeasured, the same schedule assumed |
| USREC | 700 | 700 | not measurable in ALFRED (vintages start 2011-05). The longest NBER announcement delay since 1980, the 1991-03 trough announced 1992-12-22, is 662 days. The page reads the announcement dates themselves (`knowledge/shared/eda/nber_cycles.yaml`) |

The report reads every series on its reference month for description, so no number on the page changes with the lags.

## Cross-check against signed-off data (the lead, 2026-12-22)

The lead compared the six series with data already signed off:

- BAA − GS10 equals the monthly mean of BAA10Y within 0.014 points on 491 months.
- GS10 equals the monthly mean of DGS10 within 0.005 on 407 months (from 1993).
- FEDFUNDS equals the monthly mean of DFF within 0.005 on 869 months.
- USREC equals the NBER table on all 880 months from 1953-08.
- No missing month, duplicate or empty value in any of the six.
- AAA has no second source; DRTSCILM has the two golden values from the Fed's release (2008-10 83.6, 2020-07 71.2).

The sign-off itself is the owner's, given on 2026-12-23 (see the top of this note).

## Data owners

Moody's Baa and Aaa yields and BAA10Y are tagged "Copyrighted: Citation Required" on FRED, and Moody's notice asks for
its consent before its data are redistributed. Pages show spreads only (no table or hover text with the two yields), and
every chart or table built from them carries this line:

数据：穆迪 Baa、Aaa 收益率，经 FRED（圣路易斯联储）；版权归穆迪

ICE's high-yield spread (BAMLH0A0HYM2) is not redistributed either: the exploration page gives it only as aggregates
(`knowledge/studies/2026-12-21_eda_fallen-angels/results/exploration/hy_oas_aggregate.json`).
