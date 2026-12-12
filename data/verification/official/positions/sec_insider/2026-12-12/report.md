# Verification — official/positions/sec_insider/native (2026-12-12)

**Status: WARN** · 83 quarterly files · ingest 2026-12-11T16:11:18.550405+00:00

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

## Numbers

| item | value |
|---|---|
| rows | {"submission": 4496561, "reportingowner": 4874337, "nonderiv_trans": 7353719} |
| quarters | ["2006q1", "2026q3", 83] |
| trans_rows_per_quarter | {"min": 52857, "median": 74002, "max": 185865} |
| document_types | {"4": 3968344, "3": 335127, "4/A": 100031, "5": 74689, "3/A": 15919, "5/A": 2451} |
| purchase_rows | 867331 |
| sale_rows | 2666067 |
| l3 | {"P marked disposed": 4350, "S marked acquired": 5317, "no price or price <= 0": 27985, "price over 100,000": 1305, "shares <= 0 or missing": 5861} |
| filing_outside_quarter | 0 |
| form4_filing_lag_days | {"median": 2.0, "p90": 4.0, "share_over_4_calendar_days": 0.09433835004604675} |
| readback | {"readback_checked": 63, "readback_mismatched": 0, "readback_unreadable": 0} |
| issuers | 20899 |
| issuers_not_found | 0 |
| issuers_without_sic | 2068 |
| purchase_accessions_with_sic | 0.9159799874921826 |
| trans_codes | {"S": 2666067, "A": 1265020, "M": 972902, "P": 867331, "F": 831902, "J": 261937, "G": 190299, "D": 147711, "C": 80768, "L": 20754, "X": 19798, "I": 12490, "U": 11654, "W": 2866, "Z": 1610, "O": 475, "H": 66, "E": 57, "": 12} |
