# 2026-12-08 — ICE daily bars: clean layer and verification (DATA-4, goal G77)

*Researcher `ml-lit-basis`, for the owner's sign-off. Dataset `databento/futures_bars/ice/1d`.*

## What was bought and why

- The lead bought the bars on 2026-12-07, on the owner's word ("你直接拉数据吧，用到50usd 停止"), to widen
  IDEA-067's cross-section with non-US futures after its EDA closed at a pass-probability read of 0.175.
- What came in: `ohlcv-1d` and `definition`, continuous ranks c.0 to c.2, 2018-12-23 to 2026-12-06. 12 roots:
  - IFUS: MFS, MME (MSCI EAFE and EM minis), SB, KC, CC, CT (sugar, coffee, cocoa, cotton);
  - IFLL: Z (FTSE 100), R (Long Gilt), I (3-month Euribor), SO3 (3-month SONIA);
  - IFEU: G (gasoil), C (London cocoa).
- Pull script: `scripts/pull_ice_bars.py`. It quotes first, has a cap, checks sha256 against the vendor, and
  reads the key from the environment.
- Pull manifest: `{lake}/raw/databento/futures_bars/ice/1d/_manifest_20261207T145416.json`.

## Clean layer

- Code: `alpha_research/quant_data/pipelines/ingest_ice_bars.py`, a new module beside the existing pipelines;
  nothing shared was changed except one enum value, `MarketDataKind.FUTURES_BARS`.
- Output: `{lake}/clean/databento/futures_bars/ice/1d/root=<ROOT>/part-000.parquet`, plus `_anomalies.parquet`
  and `_ingest_manifest.json`.
- Counts: 78,875 bar records read; 42,542 clean rows; 36,333 dropped (each one logged).

| kind | bars | handling |
|---|---|---|
| `off_market_trades` | 34,448 | dropped. Publishers 84, 98, 100 are each venue's "Off-Market Trades" feed (Databento's publisher list): blocks and EFPs, not exchange prices. 4,508 of them have a close of 0 or less. These are the "zero closes of publisher 98". |
| `weekend_bar` | 1,885 | dropped. These are Sunday-evening opens on G, MFS and MME. The UTC-day cut dates them Sunday, but they belong to Monday's trade date. |
| `zero_price_field` | 166 | the field is set to NaN and the bar kept (CC 26, CT 53, KC 25, MFS 8, MME 11, SB 43) |
| `price_scale` | 7 | prices set to NaN, the bar kept, never rescaled (vendor anomaly VA-010) |
| `price_jump` | 8 | kept as information, e.g. G 2022-03-09 and CT July-2022 in delivery |
| `ohlc_inconsistent`, `unmapped_instrument`, `expiration_revised`, `rank_order`, `after_expiry` | 0 | — |

## The main exception: the ranks are calendar ranks, and they include serial months

The lead's brief called this "thin calendar-roll c.0 for CC, SB, R". The cause is wider than that.

- Databento's `c.N` ranks every listed contract by expiration. That includes serial months that almost never
  trade. Example: on 2023-03-01, cocoa's c.0 was an April contract expiring 2023-03-03, before the March
  contract (which was c.1). The serial months hold 0.00% of cocoa's exchange volume.
- Each bar now carries its `month_code` and a `traded_cycle` flag. The rule is read from the data: a month is
  in the traded cycle if it holds at least 1% of the root's exchange volume. The result:
  - quarterly H, M, U, Z for MFS, MME, Z, R and SO3;
  - H, K, N, U, Z for KC, CC and C;
  - H, K, N, V for SB;
  - H, K, N, Z for CT;
  - all twelve months for G;
  - all twelve for I, whose serial months hold 1.2-1.8% each.
- Carry needs two traded-cycle contracts with a close on the same date. Among three calendar ranks that holds
  on this share of each root's trading days:

| root | C | G | I | Z | CT | SB | CC | SO3 | KC | MME | MFS | R |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| carry-ready | 1.00 | 1.00 | 1.00 | 0.72 | 0.52 | 0.29 | 0.23 | 0.23 | 0.19 | 0.19 | 0.13 | 0.01 |

- **What would fix it (quotes only, nothing bought).** Volume ranks v.0-v.1 for the nine short roots: $10.54.
  Volume ranks v.0-v.2 for all twelve roots: $19.03. Calendar ranks c.3-c.5 for all twelve: $13.16. The lead
  holds the $50 line ($37.28 spent, $12.72 left), so the $10.54 option fits. Whether to buy is the lead's and
  the owner's call.

## Verification

- Code: `alpha_research/quant_data/verify_ice_bars.py`.
- Report: `data/verification/databento/futures_bars/ice/2026-12-08/report.md`.
- Proposed status: **WARN**, 0 FAIL. Each exception:
  1. L2 carry coverage under 0.90 for nine roots (above). Usable for carry as delivered: C, G and I; Z partly.
  2. L4 zero price fields (166) and price-scale days (7), nulled.
  3. L5 vendor-degraded dates (of 2,490 calendar dates): IFEU 93, IFLL 171, IFUS 21. Bars on those dates are
     kept.
  4. L6 cross-check against Yahoo Finance front-month settles. Yahoo is free and independent, and covers the
     four ICE US softs only:

     | root | median gap | days within 1% | daily-change correlation (same contract) |
     |---|---|---|---|
     | SB | 0.14% | 99% | 0.96 |
     | KC | 0.30% | 88% | 0.91 |
     | CC | 0.35% | 83% | 0.86, under the 0.9 line |
     | CT | 0.14% | 80% | 0.91 |

     The gap is expected. Ours is the last trade of the UTC day, Yahoo's is a settle, and the two series roll
     on different days. The other eight roots have no free second source.
  5. Use. The close is the last exchange trade of the UTC day, not a settlement. It is fit for carry from two
     traded-cycle contracts on the same date. It is not fit for returns against settle-based series. A thin
     contract's last trade can be hours older than the next contract's.
- Golden tests: `tests/unit/test_ice_bars.py` (8). The fixtures are raw records cut from the pull, under
  `tests/fixtures/databento/ice/`.
- Research may not read these bars before the owner signs off.
