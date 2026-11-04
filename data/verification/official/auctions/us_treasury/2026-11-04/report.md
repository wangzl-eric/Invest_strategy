# US Treasury auctions verification — 2026-11-04

**Status: WARN** — 11,154 auctions, 1979-10-31 to 2026-10-22; bidder breakdown and SOMA from 2008-04-07

- FAIL: `{}`
- WARN: `{"L1_known_source_errors": ["2009-01-26 912795L66: R_20090126_1: primary dealer + direct + indirect = $26,385,980,500, total competitive printed $26,395,980,500 ($10mn)"]}`
- Golden (results press releases): 7/7 pass
- Second source (TreasuryDirect): 120 auctions sampled, 336 values compared, 0 mismatches, 0 not found

| Tenor | Auctions |
|---|---|
| 10Y | 358 |
| 15Y | 4 |
| 20Y | 98 |
| 2Y | 561 |
| 30Y | 294 |
| 3Y | 304 |
| 4Y | 48 |
| 5Y | 435 |
| 7Y | 266 |
| BILL13W | 2,443 |
| BILL17W | 209 |
| BILL26W | 2,443 |
| BILL4W | 1,317 |
| BILL52W | 508 |
| BILL6W | 88 |
| BILL8W | 419 |
| CMB | 934 |
| FRN2Y | 155 |
| TIPS10Y | 140 |
| TIPS20Y | 11 |
| TIPS30Y | 48 |
| TIPS5Y | 71 |
