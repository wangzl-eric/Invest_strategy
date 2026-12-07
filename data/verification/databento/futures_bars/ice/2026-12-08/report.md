# Verification — databento/futures_bars/ice/1d (2026-12-08)

**Status: WARN** · 24 raw files · 42,542 clean rows · 12 roots · sessions 2018-12-26 to 2026-12-04 · ingest 2026-12-07T17:47:21.960487+00:00

## FAIL
- none

## WARN
- L2 carry coverage under 0.90 (two traded-cycle contracts with a close among c.0-c.2): R 0.01, MFS 0.13, KC 0.19, MME 0.19, SO3 0.23, CC 0.23, SB 0.29, CT 0.52, Z 0.72. Cause: the calendar ranks include serial months that hardly trade, so three ranks often hold one traded contract. Fix needs a re-pull (volume ranks or deeper calendar ranks): a paid pull, the lead's and owner's call
- L4 zero_price_field 166 bars, prices nulled: CC 26, CT 53, KC 25, MFS 8, MME 11, SB 43
- L4 price_scale 7 bars, prices nulled: I 3, MFS 2, MME 2
- L5 vendor marks dates degraded (of 2,490 calendar dates): IFEU 93, IFLL 171, IFUS 21; bars on those dates are kept, none is missing a key
- L6 CC vs CC=F: median gap 0.0035, daily-change correlation 0.86
- L6 no free independent source for MFS, MME, Z, R, I, SO3, G, C: unchecked against a second source
- Use: the close is the last exchange trade of the UTC day, not a settlement; carry from two traded-cycle contracts on the same date only; not for returns against settle-based series

## Information
- L4 price_jump 8 bars kept (information): 2022-03-09 G c.0 1118.25; 2022-06-24 CT c.0 100.0; 2024-03-01 CC c.2 6297.0; 2025-03-07 CC c.2 8266.0; 2026-03-13 CC c.2 3298.0; 2026-05-08 CC c.0 4225.0; 2026-07-10 CC c.2 5973.0; 2026-07-10 KC c.2 337.75
- L4 dropped: off_market_trades 34448 (of which close <= 0: 4508), weekend_bar 1885

## By root

| root | days | c.0 | c.1 | c.2 | traded cycle | carry-ready share |
|---|---|---|---|---|---|---|
| C | 2007 | 1.00 | 1.00 | 1.00 | HKNUZ | 1.00 |
| CC | 1789 | 0.05 | 0.75 | 0.41 | HKNUZ | 0.23 |
| CT | 1997 | 0.73 | 0.55 | 0.67 | HKNZ | 0.52 |
| G | 2052 | 1.00 | 1.00 | 1.00 | FGHJKMNQUVXZ | 1.00 |
| I | 2033 | 1.00 | 1.00 | 0.99 | FGHJKMNQUVXZ | 1.00 |
| KC | 1945 | 0.06 | 0.75 | 0.35 | HKNUZ | 0.19 |
| MFS | 2053 | 0.86 | 0.21 | 0.07 | HMUZ | 0.13 |
| MME | 2053 | 0.86 | 0.27 | 0.07 | HMUZ | 0.19 |
| R | 1899 | 0.16 | 0.57 | 0.27 | HMUZ | 0.01 |
| SB | 1733 | 0.57 | 0.29 | 0.42 | HKNV | 0.29 |
| SO3 | 1989 | 0.38 | 0.49 | 0.46 | HMUZ | 0.23 |
| Z | 2006 | 1.00 | 0.71 | 0.11 | HMUZ | 0.72 |

## Cross-check against Yahoo Finance (front-month settles)

| root | ticker | days | median abs log gap | within 1% | within 3% | daily-change corr (same contract) |
|---|---|---|---|---|---|---|
| SB | SB=F | 1731 | 0.0014 | 0.99 | 1.00 | 0.9565 |
| KC | KC=F | 1891 | 0.0030 | 0.88 | 0.98 | 0.9062 |
| CC | CC=F | 1751 | 0.0035 | 0.83 | 0.96 | 0.86 |
| CT | CT=F | 1721 | 0.0014 | 0.80 | 0.95 | 0.909 |

## Anomaly kinds

| kind | bars |
|---|---|
| off_market_trades | 34,448 |
| weekend_bar | 1,885 |
| zero_price_field | 166 |
| ohlc_inconsistent | 0 |
| unmapped_instrument | 0 |
| expiration_revised | 0 |
| rank_order | 0 |
| after_expiry | 0 |
| price_scale | 7 |
| price_jump | 8 |
