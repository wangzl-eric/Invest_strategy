# G245: six FRED series for the credit exploration report (2026-12-22)

Series: BAA, AAA, GS10, FEDFUNDS, DRTSCILM, USREC, ingested through `ingest_fred` for the exploration report of
IDEA-110 and IDEA-111. Sign-off is the owner's; it is pending.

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
