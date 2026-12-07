# Verification — databento/futures_bars/ice/1d (2026-12-08)

**Status: WARN** · 40 raw files · 74,219 clean rows · 12 roots · sessions 2018-12-26 to 2026-12-04 · ingest 2026-12-07T18:27:38.583808+00:00

## FAIL
- none

## WARN
- L2 carry coverage under 0.90 (two distinct traded-cycle contracts with a close, every rank pulled): MFS 0.16 (c+v), MME 0.24 (c+v), R 0.48 (c+v), Z 0.72 (c+v). The rest of the days hold one traded contract with a close in every rank pulled
- L4 zero_price_field 244 bars, prices nulled: CC 43, CT 66, KC 47, MFS 10, MME 14, SB 64
- L4 price_scale 7 bars, prices nulled: I 3, MFS 2, MME 2
- L5 vendor marks dates degraded (of 2,490 calendar dates): IFEU 93, IFLL 171, IFUS 21; bars on those dates are kept, none is missing a key
- L6 CC vs CC=F: median gap 0.0042, daily-change correlation 0.857
- L6 no free independent source for MFS, MME, Z, R, I, SO3, G, C: unchecked against a second source
- Use: the close is the last exchange trade of the UTC day, not a settlement; carry from two traded-cycle contracts on the same date only; not for returns against settle-based series

## Information
- L1 the two pulls share 18,748 bars (same contract, same date; 37,496 rows); disagreeing rows 0
- L4 price_jump 3 bars kept (information): 2022-03-09 G c.0 1118.25; 2022-06-24 CT c.0 100.0; 2026-05-08 CC c.0 4225.0
- L4 dropped: off_market_trades 60195 (of which close <= 0: 11649), weekend_bar 2573

## By root

Rank columns: share of the root's trading days with a close at that rank (— = not pulled). Carry-ready: two distinct traded-cycle contracts with a close, from the calendar ranks only and from every rank.

| root | days | c.0 | c.1 | c.2 | v.0 | v.1 | traded cycle | carry-ready, calendar only | carry-ready, every rank |
|---|---|---|---|---|---|---|---|---|---|
| C | 2007 | 1.00 | 1.00 | 1.00 | — | — | HKNUZ | 1.00 | 1.00 |
| CC | 1998 | 0.04 | 0.67 | 0.37 | 1.00 | 1.00 | HKNUZ | 0.21 | 1.00 |
| CT | 1998 | 0.73 | 0.55 | 0.67 | 1.00 | 1.00 | HKNZ | 0.52 | 1.00 |
| G | 2052 | 1.00 | 1.00 | 1.00 | — | — | FGHJKMNQUVXZ | 1.00 | 1.00 |
| I | 2033 | 1.00 | 1.00 | 0.99 | — | — | FGHJKMNQUVXZ | 1.00 | 1.00 |
| KC | 1998 | 0.06 | 0.73 | 0.34 | 1.00 | 1.00 | HKNUZ | 0.19 | 1.00 |
| MFS | 2054 | 0.86 | 0.21 | 0.07 | 1.00 | 0.16 | HMUZ | 0.13 | 0.16 |
| MME | 2054 | 0.86 | 0.27 | 0.07 | 1.00 | 0.24 | HMUZ | 0.19 | 0.24 |
| R | 2006 | 0.15 | 0.54 | 0.26 | 1.00 | 0.46 | HMUZ | 0.01 | 0.48 |
| SB | 1998 | 0.49 | 0.26 | 0.37 | 1.00 | 1.00 | HKNV | 0.25 | 1.00 |
| SO3 | 2006 | 0.38 | 0.48 | 0.45 | 0.97 | 0.97 | HMUZ | 0.23 | 0.99 |
| Z | 2006 | 1.00 | 0.71 | 0.11 | 1.00 | 0.70 | HMUZ | 0.72 | 0.72 |

## Cross-check against Yahoo Finance (front-month settles)

| root | ticker | days | median abs log gap | within 1% | within 3% | daily-change corr (same contract) |
|---|---|---|---|---|---|---|
| SB | SB=F | 1996 | 0.0014 | 0.99 | 0.99 | 0.9511 |
| KC | KC=F | 1997 | 0.0032 | 0.85 | 0.97 | 0.9057 |
| CC | CC=F | 1997 | 0.0042 | 0.75 | 0.94 | 0.857 |
| CT | CT=F | 1998 | 0.0018 | 0.74 | 0.93 | 0.914 |

## Anomaly kinds

Rows count each rank a bar sits in; bars count each contract and date once.

| kind | rows | bars |
|---|---|---|
| off_market_trades | 60,195 | 46,053 |
| weekend_bar | 2,573 | 1,897 |
| zero_price_field | 395 | 244 |
| ohlc_inconsistent | 0 | 0 |
| unmapped_instrument | 0 | 0 |
| expiration_revised | 0 | 0 |
| rank_order | 0 | 0 |
| after_expiry | 0 | 0 |
| price_scale | 11 | 7 |
| price_jump | 3 | 3 |
| pull_disagreement | 0 | 0 |
