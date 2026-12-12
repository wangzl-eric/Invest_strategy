# SEC insider transactions — data verification (2026-12-12)

`[DATA VERIFICATION] official/positions/sec_insider/native   status: WARN`

## Conclusion

The SEC insider data is complete and agrees with the original filings. I recommend the owner sign it off for
IDEA-084's EDA. All 83 quarterly files (2006 Q1 to 2026 Q3, 7.35 million transaction rows) are in the lake with
matching hashes and row counts. 63 of 63 randomly sampled filings match the EDGAR originals to the cent. The status
is **WARN**, not PASS: nine kinds of irregularity are counted, each under 1% of purchase and sale rows. None changes
what the card's score counts; the rows involved are ones its fixed definitions already drop, or fields it does not
read.

## Key evidence

| check | result | compared with |
|---|---|---|
| quarters present | 83 of 83 | every quarter since the data sets start (2006 Q1) |
| duplicate keys, orphan rows | 0 and 0 | the unique keys the SEC states for each table |
| filings outside their posted quarter | 0 of 4,496,561 | the SEC's posting rule (a filing after 17:30 ET on a quarter's last day goes to the next quarter) |
| read-back against the original filings | 63 of 63 match | 3 Form 4 filings a year, fixed seed; dates, codes, shares and prices |
| Form 4 purchase rows that map to a sector ETF | 90.7% | the plan's fixed `sic_map.yaml`; 7.6% have no SIC code, 1.7% fall outside the map or in its excluded codes |
| issuers with an open-market purchase, a full year | 2,420 to 4,789 | the breadth score's numerator, so the total is not thin |

The read-back in plain words: we pick filings at random and read them again from the document the company filed.
If the SEC's flattened tables had rounded, dropped or shifted anything, this would show it.

![issuers with a purchase or a sale per year](2026-12-12_sec_insider_verification/issuers_p_s_per_year.png)

## What we learned

- The data can carry the card as planned. The breadth score needs, per industry and filing date, the issuers with
  an officer or director purchase and the issuers with any Form 4. Every field it reads is present, typed and
  checked.
- The card's planned-trade failure condition cannot be tested on the training period, as the card said. The
  10b5-1 flag starts in April 2023 (68.6% of Form 4 filings carry it that year, 100% from 2024).
- Two quirks would have bitten the EDA silently and are now golden tests:
  - The files write a company's CIK with leading zeros in some quarters and without in others (21,004 spellings of
    20,899 issuers), so joins must use the integer.
  - The files round prices to the cent with the usual half-up rule (an original's 7.1750 becomes 7.18).
- The SIC code is today's, not a dated history, as the plan assumed. The share of purchasing issuers without one
  grows from 5.8% (2006) to 14.6% (2024).

## Other patterns seen in the data (observed, not tested)

Each is a hypothesis for a later plan, not a finding. None changes this card's fixed settings.

- **2008 buying spike.** Form 4 purchase rows doubled from 52,538 in 2006 to 110,058 in 2008, and issuers with a
  purchase peaked at 4,789. Sale rows fell by three quarters, from 434,353 in 2007 to 102,050 in 2009. Buying
  breadth looks crisis-sensitive in a way a monthly score would see.
- **Fewer buyers over time.** The count of issuers with a purchase drifts down, from 4,083 to 4,789 a year in
  2006-08 to 2,420 to 2,506 in 2024-25. A breadth ratio (purchasing issuers over active issuers) carries this; a raw
  count would trend. Why it falls is not checked.
- **2021 selling.** Sale rows reached 132,977 in 2021, the most since 2008.
- **Financials buy often.** XLF holds 22.8% of purchase rows from 14.4% of purchasing issuers, so its insiders buy
  in more, smaller lots.
- **Plan trades.** From 2023, 51.0% of sale rows are flagged as 10b5-1 plan trades and only 5.5% of purchase rows.
  This fits the plan's premise that buying is deliberate and selling often routine.
- **Excluded codes.** 3.0% of purchasing issuers fall in the map's excluded codes (blank-check companies,
  asset-backed issuers, non-operating shells).

## What I would do next

On the owner's sign-off, start G90, the EDA:
1. P1 first: issuers per group per month, and the effective number of independent bets.
2. Then the power read with `lead power`.
3. The three P7 looks only if power reaches 0.20.

Needs: the owner's sign-off of this data. No trial slot: the EDA is not a trial.

# Detail

Dataset: the SEC's Insider Transactions Data Sets (Forms 3, 4 and 5 as filed, flattened by the SEC, one zip a quarter) and each issuer's SIC code from EDGAR's submissions API. Quarters 2006q1 to 2026q3 (83 files). For card IDEA-084 (G89); the EDA (G90) reads nothing before the owner signs this off.

## Checks in numbers

- **Files (L0):** 83 quarterly zips, each sha256 recomputed equal to the manifest; clean rows equal the manifest: 4,496,561 filings, 4,874,337 owner rows, 7,353,719 Table I transaction rows. Each file's rows were also checked against its own line count on the first download (2026q3: equal in all three tables).
- **Read-back (L5):** 63 Form 4 filings sampled (3 a year, fixed seed) and compared with the original in the EDGAR archive: 0 differ, 0 unreadable.
- **Purchases and sales:** 867,331 P rows and 2,666,067 S rows (all document types).
- **SIC map:** 90.7% of Form 4 purchase rows map to a sector ETF through `sic_map.yaml`, 44.5% also to an industry ETF; 7.6% have no SIC code.

## FAIL
- none

## WARN
- L1 12 transaction rows with a code outside the readme list ({'': 12})
- L3 4,350 P/S rows: P marked disposed (0.123% of P/S rows)
- L3 5,317 P/S rows: S marked acquired (0.150% of P/S rows)
- L3 27,985 P/S rows: no price or price <= 0 (0.792% of P/S rows)
- L3 1,305 P/S rows: price over 100,000 (0.037% of P/S rows)
- L3 5,861 P/S rows: shares <= 0 or missing (0.166% of P/S rows)
- L4 1,673 transactions dated after their filing
- L6 2,068 issuers without a SIC code
- L7 no golden values typed by hand; the L5 read-back of the original filings stands in

## 1. Purchases (P) and sales (S) per filing year

Form 4 originals. "Officer or director" is the EDA plan's buyer: at least one reporting owner on the filing is an officer or a director. 2026 holds three quarters (to 2026-09-30).

![issuers per year](2026-12-12_sec_insider_verification/issuers_p_s_per_year.png)

| year | P rows | P filings | P issuers | P issuers, officer or director | S rows | S filings | S issuers |
|---|---|---|---|---|---|---|---|
| 2006 | 52,538 | 23,052 | 4,083 | 3,663 | 330,638 | 60,347 | 4,667 |
| 2007 | 72,576 | 29,024 | 4,505 | 4,013 | 434,353 | 59,976 | 4,564 |
| 2008 | 110,058 | 39,662 | 4,789 | 4,360 | 248,883 | 38,072 | 3,902 |
| 2009 | 51,159 | 25,948 | 3,785 | 3,396 | 102,050 | 33,358 | 3,752 |
| 2010 | 36,091 | 20,058 | 3,356 | 3,044 | 116,589 | 44,057 | 3,774 |
| 2011 | 42,846 | 21,814 | 3,624 | 3,236 | 95,991 | 39,489 | 3,715 |
| 2012 | 36,741 | 18,607 | 3,176 | 2,868 | 101,275 | 43,285 | 3,491 |
| 2013 | 27,490 | 15,984 | 2,954 | 2,658 | 100,742 | 49,148 | 3,527 |
| 2014 | 32,261 | 17,528 | 3,059 | 2,791 | 93,813 | 45,447 | 3,632 |
| 2015 | 39,489 | 20,416 | 3,217 | 2,946 | 79,437 | 39,941 | 3,473 |
| 2016 | 34,072 | 17,544 | 2,957 | 2,674 | 68,948 | 36,198 | 3,304 |
| 2017 | 27,606 | 15,051 | 2,683 | 2,427 | 76,763 | 40,342 | 3,378 |
| 2018 | 44,819 | 19,058 | 2,882 | 2,616 | 74,542 | 36,814 | 3,251 |
| 2019 | 38,645 | 17,209 | 2,730 | 2,513 | 73,046 | 35,789 | 3,119 |
| 2020 | 30,476 | 18,435 | 3,041 | 2,779 | 91,844 | 38,806 | 3,115 |
| 2021 | 25,622 | 14,416 | 2,788 | 2,541 | 132,977 | 48,900 | 3,564 |
| 2022 | 33,331 | 16,982 | 2,931 | 2,684 | 71,933 | 32,566 | 3,229 |
| 2023 | 27,946 | 15,286 | 2,642 | 2,381 | 69,519 | 35,938 | 3,217 |
| 2024 | 21,934 | 12,141 | 2,420 | 2,142 | 91,817 | 40,334 | 3,215 |
| 2025 | 21,580 | 12,187 | 2,506 | 2,242 | 82,783 | 35,919 | 3,125 |
| 2026 | 15,086 | 9,348 | 2,301 | 2,052 | 74,934 | 30,233 | 3,115 |

## 2. Lag from transaction to filing

Since August 2002 a Form 4 is due within two business days of the trade. The EDA dates each purchase by its filing date, so the lag only says how stale the news is when the score can use it.

![filing lag](2026-12-12_sec_insider_verification/filing_lag.png)

| year | median | p90 | share over 2 business days | share over 10 |
|---|---|---|---|---|
| 2006 | 2.0 | 2.0 | 8.4% | 2.4% |
| 2007 | 2.0 | 2.0 | 8.8% | 2.8% |
| 2008 | 2.0 | 2.0 | 7.2% | 2.1% |
| 2009 | 1.0 | 3.0 | 11.9% | 5.1% |
| 2010 | 1.0 | 2.0 | 10.0% | 3.8% |
| 2011 | 1.0 | 3.0 | 10.9% | 5.4% |
| 2012 | 1.0 | 3.0 | 10.8% | 3.2% |
| 2013 | 1.0 | 2.0 | 8.4% | 3.0% |
| 2014 | 1.0 | 2.0 | 9.6% | 4.4% |
| 2015 | 1.0 | 2.0 | 9.2% | 3.6% |
| 2016 | 1.0 | 2.0 | 9.4% | 3.6% |
| 2017 | 1.0 | 2.0 | 9.1% | 2.8% |
| 2018 | 1.0 | 2.0 | 9.2% | 2.5% |
| 2019 | 1.0 | 2.0 | 8.4% | 3.0% |
| 2020 | 2.0 | 2.0 | 7.5% | 2.1% |
| 2021 | 2.0 | 2.0 | 7.3% | 2.4% |
| 2022 | 1.0 | 2.0 | 8.0% | 2.9% |
| 2023 | 1.0 | 3.0 | 10.0% | 4.8% |
| 2024 | 1.0 | 2.0 | 7.9% | 3.1% |
| 2025 | 1.0 | 2.0 | 6.7% | 2.2% |
| 2026 | 2.0 | 2.0 | 7.0% | 2.1% |

Rows with a transaction date after the filing date: 682; rows with no transaction date: 0.

## 3. SIC codes through `sic_map.yaml`

Issuers with a SIC lookup: 20,899; not known to the submissions API: 0; known but without a SIC code: 2,068. The code is today's, not a dated history (the map's known limit).

| group | share of P rows | share of P issuers |
|---|---|---|
| XLF | 22.8% | 14.4% |
| XLI | 14.0% | 13.7% |
| XLV | 13.8% | 15.4% |
| XLY | 9.1% | 8.3% |
| XLK | 7.8% | 11.6% |
| no SIC | 7.6% | 9.2% |
| IYR | 5.9% | 4.5% |
| XLE | 5.5% | 5.4% |
| XLB | 4.2% | 5.5% |
| VOX | 3.7% | 2.9% |
| XLP | 2.4% | 3.1% |
| XLU | 1.5% | 1.4% |
| unmapped | 1.4% | 1.5% |
| exclude | 0.3% | 3.0% |

## 4. Amendments and duplicates

- Form 4/A per year below. Purchase rows on 4/A filings: 25,400, against 822,366 on originals.
- **Handling (fixed in the EDA plan before any data):** the score reads Form 4 originals only. An amendment corrects a filing already counted; counting both would count a purchase twice, and an amendment filed weeks later carries a later filing date. Amendments stay in the lake, unchanged.
- Duplicate keys, all three tables: 0 inside a quarter, 0 posted in two quarters; child rows without a filing: 0. The clean tables keep every row as posted.

| year | Form 4 | Form 4/A | 4/A per 100 Form 4 |
|---|---|---|---|
| 2006 | 227,994 | 9,349 | 4.1 |
| 2007 | 234,776 | 8,725 | 3.7 |
| 2008 | 217,751 | 7,696 | 3.5 |
| 2009 | 185,988 | 5,989 | 3.2 |
| 2010 | 194,888 | 5,629 | 2.9 |
| 2011 | 190,117 | 5,349 | 2.8 |
| 2012 | 192,604 | 5,095 | 2.6 |
| 2013 | 193,175 | 4,799 | 2.5 |
| 2014 | 193,757 | 4,835 | 2.5 |
| 2015 | 191,908 | 5,026 | 2.6 |
| 2016 | 182,192 | 4,389 | 2.4 |
| 2017 | 180,801 | 3,891 | 2.2 |
| 2018 | 180,460 | 3,673 | 2.0 |
| 2019 | 175,430 | 3,748 | 2.1 |
| 2020 | 180,626 | 3,695 | 2.0 |
| 2021 | 194,453 | 3,672 | 1.9 |
| 2022 | 182,314 | 3,455 | 1.9 |
| 2023 | 181,387 | 3,354 | 1.8 |
| 2024 | 177,980 | 2,863 | 1.6 |
| 2025 | 169,537 | 2,555 | 1.5 |
| 2026 | 140,206 | 2,244 | 1.6 |

## 5. 10b5-1 flag coverage

Form 4 gained a box for trades under a Rule 10b5-1 plan in April 2023; the SEC files carry it as AFF10B5ONE (published as 1/0 and as true/false, normalised to 1/0). Before 2023 the column is empty, so the card's planned-trade failure condition cannot be measured on the training period.

| year | Form 4 filings | flag filled | flag = yes |
|---|---|---|---|
| 2021 | 194,453 | 0.0% | 0.0% |
| 2022 | 182,314 | 0.0% | 0.0% |
| 2023 | 181,387 | 68.6% | 5.9% |
| 2024 | 177,980 | 100.0% | 10.4% |
| 2025 | 169,537 | 100.0% | 10.8% |
| 2026 | 140,206 | 100.0% | 10.7% |

Share of 2023+ Form 4 rows flagged as plan trades: P 5.5%, S 51.0%.

## Open items and proposed resolutions

1. **L1: 12 transaction rows with an empty code.** Not P or S, so outside the score. No action.
2. **L3: purchases marked disposed (4,350 rows) and sales marked acquired (5,317).** The plan counts P with A and S
   with D only, so its fixed definitions drop these rows. No action; P1 reports the count.
3. **L3: P or S rows with no price or a price of 0 or less (27,985 rows, 0.79%).** The plan requires shares and
   price above 0, so these rows are dropped. Items 2, 3 and 5 together drop 2.6% of purchase rows (22,657 of
   867,331). No action.
4. **L3: prices over 100,000 a share (1,305 rows, 400 issuers).**
   - Real for Berkshire Hathaway class A (136 rows).
   - Elsewhere mostly unlisted funds and partnerships quoting unit values, plus some entry errors.

   The breadth score uses price only as "above 0", so none of these rows changes a count. No action. A
   dollar-weighted variant, if one is ever proposed, must first check prices against the issuer's market price.
5. **L3: shares of 0 or less, or missing (5,861 rows).** Dropped by the plan's definitions (item 3). No action.
6. **L4: 1,673 transactions dated after their filing (682 of them on Form 4 P or S rows).** These are entry errors in
   the transaction date. The score dates everything by the filing date, which is clean (0 filings outside their
   quarter). No action.
7. **L6: 2,068 issuers without a SIC code (9.9% of issuers; 7.6% of Form 4 purchase rows).** Mostly EDGAR entity
   type "other". The plan leaves them unmapped, outside every group. Proposed: accept. P1 reports the share by year,
   since it rises from 5.8% to 14.6% of purchasing issuers.
8. **L7: no golden values typed by hand.** The read-back of 63 original filings stands in, and the two quirks this
   ingest found are now golden tests (CIK spellings; half-up cents). Proposed: accept.
9. **SIC is today's code** (a limit, not a check). Fixed in the plan as a known limit.

   The SEC's Financial Statement Data Sets list each 10-K and 10-Q with the filer's SIC code at filing (from 2009),
   which would give a dated code. That is another download and a change to the fixed map, so it is a proposal for a
   later card, not this one.
10. **Unlisted issuers.** 3.1% of purchasing issuer-years carry no trading symbol (3.8% in 2006, 5.3% in 2026). They
    stay in the fixed score.

    Proposed: P1 reports their share per group. If one group carries far more than the others, `eda.md` shows the
    result without them as a post-hoc check, not as a change of the score.
11. **Ingest history, for the record.** Both earlier events stay in the data ledger.
    - The first ingest's read-back flagged 1 of 63 filings: 7.18 against the original's 7.1750. My comparison
      rounded with binary floats, which take 7.175 down to 7.17. I changed it to the SEC's half-up rounding and
      reran from the raw layer: 63 of 63 match.
    - The first verifier run graded FAIL on "105 issuers have no SIC lookup". It had counted CIK spellings, not
      issuers. Fixed and rerun.
12. **2026 Q4 is not posted yet** (the quarter ends 2026-12-31). The EDA's exploratory window ends 2025-09-30, so
    nothing it needs is missing.
13. **The SEC contact.** The owner's User-Agent (`SEC_USER_AGENT` in `.env`) went into the request header only. It
    appears in no file, log, manifest, ledger event or commit.

Sign-off is the owner's.

Machine report: `data/verification/official/positions/sec_insider/2026-12-12/report.json`.
