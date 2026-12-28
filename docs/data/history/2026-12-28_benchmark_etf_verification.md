# Verification of `yfinance/bars/benchmark_etf/1d`: QQQ and DIA (G312, 2026-12-28)

**Result: FAIL** (PASS 16, WARN 3, FAIL 3, SKIP 1). Two different problems. **Signed off by the owner on
2026-12-28 as WARN** ("签收", DX221), for the comparison lines on charts and in tables only.

1. **Four dividend rows of the vendor are wrong.** The series is wrong in those four places.
2. DIA's return of 2000 is 1.19 points from its prospectus. That one comes from the last trade of the year standing
   away from the fund's value, not from a wrong row. The limit was not moved.

## Four wrong dividend rows

Found on 2026-12-28 by a review, after the first run had passed all four. The data are **used as the vendor gives
them**: nothing was patched. The owner signed the data off knowing the four rows and their size (DX221): no
strategy, test or gate reads them, and on a chart of twenty years they cannot be seen. Known issue `benchmark-dividends` in `docs/data/DATA_TRACKER.md`.

| Fund | Ex-date | Wrong row | Amount per share | Error of that calendar year |
|---|---|---|---|---|
| QQQ | 2010-06-25 | doubled (the same 0.089 as 2010-06-18) | 0.089 | 2010: +0.24 points |
| QQQ | 2011-12-27 | extra | 0.049 | 2011: +0.09 points |
| QQQ | 2020-09-21 | missing | 0.388 | 2020: -0.22 points |
| DIA | October 2014 | missing | about 0.144 | 2014: -0.10 points |

The error is ours minus the repaired series. The missing amounts are not in our data: they are what the filed fiscal
total leaves over, and the DIA effect uses 0.144 on 2014-10-17. QQQ 2020 shows how the price check missed it: -0.23
against the prospectus was inside the 0.25-point PASS band. With the row put back the year is 48.62 against 48.63.

Why the first run passed them: `total_return_rebuilt` and the Adj Close check both use the vendor's own dividend list,
and the calendar-year band is as wide as a payment. Two checks were added:

- `dividends_per_fiscal_year`: the ex-date amounts of each fiscal year (QQQ to 30 September, DIA to 31 October)
  against the distributions per unit in the trusts' SEC filings, FAIL above 0.015 a share. The addresses are in the
  verifier. It separates all four rows: QQQ fiscal 2010 (+0.084), 2012 (+0.046, the row of December 2011) and 2020
  (-0.385), DIA fiscal 2014 (-0.147).
- `dividend_schedule`: spacing and count of the ex-dates, a WARN list for review.

**Also off, before the chart window:** DIA fiscal 1998 (0.926 against 1.00) and 1999 (1.541 against 1.48). The two
years together differ by 0.013, so this looks like a payment on the other side of the year end; our data have no July
or October 1998 ex-date. Not resolved.

**Compared and equal (to 0.015):** QQQ fiscal 2004-2026 apart from the three years above; DIA fiscal 1998-2025 apart
from the three above. **Not compared:** QQQ fiscal 2027 (and 1999-2003, no payment in our data), DIA fiscal 2026 (not
filed yet) and 2027. The special payments QQQ 2023-12-27 and DIA 2004-11-15 are in the filed totals and pass.

**For review from the schedule check:** QQQ 2014-02-27 (an extra date; fiscal 2014 equals the filing) and DIA's gaps
of 2009-12-18 to 2010-02-19 and 2010-12-17 to 2010-12-29 (fiscal 2010 and 2011 equal the filing).

## What was fetched

The owner approved the daily prices of QQQ and DIA from Yahoo (free, each under 1 MB) on 2026-12-28, for two
comparison lines on charts (DX217). Display data only: no strategy universe, test or gate reads them.
`ingest_etf_bars --universe benchmark_etf`, a dataset of its own with its corporate actions. `etf_us` is unchanged.

| Fund | Sessions | First | Last | Action rows |
|---|---|---|---|---|
| QQQ (Nasdaq-100) | 6,993 | 1999-03-10 | 2026-12-24 | 92 (one split) |
| DIA (Dow Jones) | 7,279 | 1998-01-20 | 2026-12-24 | 343 |

## Checks

`python -m alpha_research.quant_data.verify_benchmark_etf`; full detail in
`data/verification/yfinance/bars/benchmark_etf/1d/2026-12-28/`.

| Check | Number | QQQ | DIA |
|---|---|---|---|
| Manifest, both funds present | 2 of 2 | PASS | PASS |
| ETF checks L0-L4, L7 (hashes, NYSE calendar, OHLC, total return against Adj Close) | no finding | PASS | PASS |
| Split golden value | 2-for-1 on 2000-03-20 | PASS | (none) |
| First trading day against the public record | 1999-03-10 / 1998-01-20 | PASS | PASS |
| List of splits | one / none | PASS | PASS |
| `ret_total` rebuilt from close, dividend and split | 6,992 and 7,278 days, 0 off | PASS | PASS |
| Same sessions as SPY of `etf_us`, to 2026-11-27 | 6,974 and 7,260 days, 0 missing, 0 extra | PASS | PASS |
| Ten largest daily moves beside SPY's | no move above 8% that SPY does not share | PASS | PASS |
| Dividends per fiscal year against the SEC filings | 23 and 28 years, 3 off each | **FAIL** | **FAIL** |
| Spacing and count of the ex-dates | odd gaps listed | **WARN** | **WARN** |
| Calendar-year total return against the prospectus, 10 years each | worst gap 0.82 / 1.19 points | **WARN** | **FAIL** |
| Funds not swapped (mean gap own / other fund's years) | 0.27 / 22.89 and 0.35 / 22.39 points | PASS | PASS |
| Second price vendor, day by day | not run | SKIP | SKIP |

## Published years

Limits, fixed before any published value was read: PASS up to 0.25 points, WARN up to 1.00, FAIL above. Published:
NAV basis, before taxes, from the funds' own prospectuses on sec.gov (the address of each value is in the verifier).
Ours: close to close, distributions reinvested at the ex-date close. Gap = ours - published, in points. The last
column puts both year-end closes on the level of the index (DJIA / 100; Nasdaq-100 / 40, / 20 before the split), which
is about the NAV. It was added after the first read and grades nothing.

| Fund | Year | Published % | Ours % | Gap | Grade | Gap on the index level |
|---|---|---|---|---|---|---|
| QQQ | 2000 | -36.93 | -36.11 | 0.82 | WARN | 0.09 |
| QQQ | 2001 | -32.78 | -33.34 | -0.56 | WARN | 0.13 |
| QQQ | 2002 | -37.66 | -37.37 | 0.29 | WARN | 0.08 |
| QQQ | 2003 | 49.17 | 49.67 | 0.50 | WARN | 0.01 |
| QQQ | 2008 | -41.68 | -41.73 | -0.05 | PASS | |
| QQQ | 2011 | 3.44 | 3.47 | 0.03 | PASS (extra dividend row) | |
| QQQ | 2018 | -0.13 | -0.12 | 0.01 | PASS | |
| QQQ | 2020 | 48.63 | 48.40 | -0.23 | PASS (dividend row missing) | |
| QQQ | 2022 | -32.51 | -32.58 | -0.07 | PASS | |
| QQQ | 2023 | 54.73 | 54.85 | 0.12 | PASS | |
| DIA | 1999 | 26.92 | 27.71 | 0.79 | WARN | 0.15 |
| DIA | 2000 | -4.85 | -6.04 | -1.19 | FAIL | -0.05 |
| DIA | 2001 | -5.53 | -4.96 | 0.57 | WARN | 0.00 |
| DIA | 2002 | -15.10 | -14.69 | 0.41 | WARN | -0.04 |
| DIA | 2008 | -31.92 | -32.16 | -0.24 | PASS | |
| DIA | 2012 | 9.99 | 9.94 | -0.05 | PASS | |
| DIA | 2018 | -3.60 | -3.74 | -0.14 | PASS | |
| DIA | 2020 | 9.65 | 9.61 | -0.04 | PASS | |
| DIA | 2022 | -6.98 | -7.01 | -0.03 | PASS | |
| DIA | 2023 | 15.96 | 16.03 | 0.07 | PASS | |

**Reading of the WARN and FAIL years of 1999-2003.** A year-end close that stands away from the NAV moves two years in opposite
directions. DIA's close of 2000-12-29 is 106.78 against a DJIA / 100 of 107.87, 1.0% under: 2000 reads low and 2001
high. With the closes on the index level, all eight early years are within 0.15 points of the prospectus. Both funds
then traded on the AMEX. Whether Yahoo's close of those days is the 16:00 or the 16:15 trade was not established.

**For the charts:** a line drawn from these closes is a market-price line. Its single years of 1999 to 2003 can differ
from the funds' NAV returns by up to 1.2 points; from 2008 on the compared years differ by at most 0.24. That agreement does not clear the dividends: the four wrong
rows above are inside the chart years, and QQQ 2010 is not in this table.

## Not checked

- No second price vendor day by day. Open, high, low and volume only for internal consistency.
- Years without a row above were not compared with a published return.
- Dividends were compared as fiscal-year totals, not one by one with the issuers' distribution history. Two errors
  that offset inside one fiscal year, or a wrong ex-date inside it, pass the total.
- No published market-price return was found for the early years, and no year-end NAV per share was read: the index
  level stands in for it.
- SPY ends 2026-11-27, so the last 19 sessions were compared with the NYSE calendar only.
- The published values were read through a page-reading tool that extracts text, not by eye on the filing. The QQQ
  bar chart of 2000-2002 carries no year labels in that text; its values are matched in chart order.
