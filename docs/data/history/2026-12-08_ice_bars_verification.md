# 2026-12-08 — ICE daily bars: clean layer and verification, signed off (DATA-4, goal G77)

*Researcher `ml-lit-basis`. Signed off by the owner on 2026-12-08 ("都签收"), WARN with six exceptions in
`config/data_exceptions.yaml`. Dataset `databento/futures_bars/ice/1d`. First written for
the calendar-rank pull; rebuilt the same day after the lead's volume-rank re-pull.*

## What was bought and why

- **Why.** IDEA-067's EDA closed at a pass-probability read of 0.175, on the CME roots alone. These bars widen
  its cross-section with non-US futures.
- **Who and on what word.** The lead bought both pulls on 2026-12-07, on the owner's word ("你直接拉数据吧，
  用到50usd 停止"). The two ICE pulls cost 22.81 USD; the night's total, with the OZB options
  chain (DATA-4, #245), was 47.82 USD.

| pull | manifest | roots | ranks | cost |
|---|---|---|---|---|
| 1 | `_manifest_20261207T145416.json` | 12 | calendar c.0-c.2 | 12.27 USD |
| 2 | `_manifest_20261207T182208.json` | 9 (all but I, G, C) | volume v.0-v.1 | 10.54 USD |

- **What each pull holds.** Schemas `ohlcv-1d` and `definition`, 2018-12-23 to 2026-12-06, on three venues:
  - IFUS: MFS and MME (MSCI EAFE and EM minis); SB, KC, CC and CT (sugar, coffee, cocoa and cotton).
  - IFLL: Z (FTSE 100), R (Long Gilt), I (3-month Euribor) and SO3 (3-month SONIA).
  - IFEU: G (gasoil) and C (London cocoa).
- **Pull script.** `scripts/pull_ice_bars.py` takes the roots, roll family and ranks as arguments. It quotes
  first, aborts above a cap, checks sha256 against the vendor and reads the key from the environment. It is
  paid, so it runs only on the owner's go.
- **Pull 2 was bought to fix pull 1.** Pull 1's calendar ranks missed the traded months (below).

## Clean layer

- **Code.** `alpha_research/quant_data/pipelines/ingest_ice_bars.py` is a new module beside the existing
  pipelines. The only shared code it changes is one enum value, `MarketDataKind.FUTURES_BARS`.
- **What it reads.** Every pull manifest under the raw folder. The vendor names a job's file only by venue,
  window and schema, so two jobs share file names; record counts are therefore keyed by job and file.
- **Output.** `{lake}/clean/databento/futures_bars/ice/1d/root=<ROOT>/part-000.parquet`, plus
  `_anomalies.parquet` and `_ingest_manifest.json`. A copy of each run's manifest goes to
  `{lake}/raw/.../ice/1d/_manifests/`, which also keeps the first ingest's manifest.
- **The key is (date, root, roll, rank).** `roll` is `c` (calendar) or `v` (volume). One contract on one date
  can sit in both families, for example CC.c.1 and CC.v.0. Both rows are kept.
- **The two pulls agree.** They share 18,748 bars (37,496 rows), and every shared bar is identical in open,
  high, low, close and volume. A difference would be the anomaly `pull_disagreement`, and verification fails
  on any.
- **Counts.** 136,987 bar records read: 74,219 clean rows (42,542 calendar, 31,677 volume) and 62,768 dropped,
  each one logged.
- **Rows and bars.** In the table, rows count each rank a bar sits in. Bars count each contract and date once.

| kind | rows | bars | handling |
|---|---|---|---|
| `off_market_trades` | 60,195 | 46,053 | Dropped. See below. |
| `weekend_bar` | 2,573 | 1,897 | Dropped. These are Sunday-evening opens on G, MFS and MME, which belong to Monday's trade date. |
| `zero_price_field` | 395 | 244 | The field is set to NaN and the bar kept. |
| `price_scale` | 11 | 7 | Prices set to NaN and the bar kept, never rescaled. Vendor anomaly VA-012: 2021-08-13 on MFS and MME, 2024-08-09 on I. |
| `price_jump` | 3 | 3 | Kept as information: G 2022-03-09, CT 2022-06-24 in delivery, CC 2026-05-08. |
| `pull_disagreement`, `ohlc_inconsistent`, `unmapped_instrument`, `expiration_revised`, `rank_order`, `after_expiry` | 0 | 0 | — |

- **Off-market trades.** Publishers 84, 98 and 100 are each venue's "Off-Market Trades" feed in Databento's
  publisher list: blocks and EFPs (exchange-for-physical trades), not exchange prices. 11,649 of these rows
  have a close of 0 or less; these are the "zero closes of publisher 98".
- **Scale errors and jumps are read once per contract and date,** from the union of both families.
- **Five of the first ingest's eight jumps were not real moves.** They were moves across month-long gaps in a
  thin calendar-rank series. For example, CC May-2024 appeared at c.2 on 2024-01-31 and next on 2024-03-01.
  The volume ranks fill those series, and the day-to-day moves are under 25%.

## Ranks: calendar ranks include serial months; volume ranks fix five roots

- **The problem.** The lead's brief called it "thin calendar-roll c.0 for CC, SB, R". The cause is wider.
  Databento's `c.N` ranks every listed contract by expiration, serial months included, and those hardly trade.
  - On 2023-03-01 cocoa's c.0 was an April contract expiring 2023-03-03, ahead of March (c.1).
  - Serial months hold 0.00% of cocoa's exchange volume.
- **What each bar carries.** Its `month_code` and a `traded_cycle` flag. A month is in the traded cycle if it
  holds at least 1% of the root's exchange volume (each contract and date counted once). Read from the data:
  - quarterly H, M, U and Z for MFS, MME, Z, R and SO3;
  - H, K, N, U and Z for KC, CC and C;
  - H, K, N and V for SB;
  - H, K, N and Z for CT;
  - all twelve months for G;
  - all twelve for I, whose serial months hold 1.2-1.8% each.
- **One carry rule for all twelve roots.** A day is carry-ready when two distinct traded-cycle contracts have a
  close on it, from every rank pulled: calendar ranks for all twelve, volume ranks for the nine.
  - Databento's `v.N` ranks contracts by the previous day's volume, so v.0 and v.1 are the two most traded.
  - I, G and C were not re-pulled, because their calendar ranks already pair two traded months every day.

| root | C | G | I | CC | CT | KC | SB | SO3 | Z | R | MME | MFS |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| carry-ready, calendar ranks only | 1.00 | 1.00 | 1.00 | 0.21 | 0.52 | 0.19 | 0.25 | 0.23 | 0.72 | 0.01 | 0.19 | 0.13 |
| carry-ready, every rank pulled | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 0.99 | 0.72 | 0.48 | 0.24 | 0.16 |

The calendar-only row differs slightly from the first ingest. The traded-cycle rule now counts each bar once
over both pulls.

**Four roots stay short for a market reason (ICE-KI-3).**
- Outside the quarterly roll weeks, only the front contract of these index and bond futures trades.
- The two-contract days cluster in the roll months:
  - MFS: 80, 79, 74 and 75 days in March, June, September and December, against at most 8 in any other month;
  - MME: the same pattern;
  - R: February-March, May-June, August-September and November-December.
- The FTSE 100's deferred contract trades on 70% of days, but a median of 14 lots.
- On a short day the volume rank's second contract has no bar at all. No further pull would add a close.
- For research:
  - carry for these four can be read only on carry-ready days (the roll windows), or from a model outside this
    dataset (rates less dividends);
  - Z's deferred close is a thin last trade.

## Verification

- **Code and report.** `alpha_research/quant_data/verify_ice_bars.py` writes
  `data/verification/databento/futures_bars/ice/2026-12-08/report.md`.
- **Status: WARN, 0 FAIL, signed off by the owner 2026-12-08 ("都签收").** Each exception:
  1. L2 carry coverage under 0.90 for MFS 0.16, MME 0.24, R 0.48 and Z 0.72 (above). Fit for carry on every
     day: C, G, I, CC, CT, KC, SB and SO3.
  2. L4 zero price fields (244 bars) and price-scale days (7 bars), nulled.
  3. L5 vendor-degraded dates, out of 2,490 calendar dates: IFEU 93, IFLL 171, IFUS 21. Bars on those dates
     are kept.
  4. L6 cross-check against Yahoo Finance front-month settles. Yahoo is free and independent, and covers the
     four ICE US softs only. Our front is the nearest traded-cycle contract with a close.

     | root | median gap | days within 1% | daily-change correlation (same contract) |
     |---|---|---|---|
     | SB | 0.14% | 99% | 0.95 |
     | KC | 0.32% | 85% | 0.91 |
     | CC | 0.42% | 75% | 0.86, under the 0.9 line |
     | CT | 0.18% | 74% | 0.91 |

     - The gap is expected: ours is the last trade of the UTC day, Yahoo's is a settle, and the two series
       roll on different days.
     - The other eight roots have no free second source.
  5. Use. The close is the last exchange trade of the UTC day, not a settlement.
     - Fit for: carry from two traded-cycle contracts on the same date.
     - Not fit for: returns against settle-based series. A thin contract's last trade can be hours older than
       the next contract's.
- **Checks that pass.**
  - L0: all 40 raw files of both pulls have the right sha256 and size, and every record is accounted for.
  - L1: keys are unique, and the pulls agree on all 18,748 shared bars.
  - L3: ranks are in order, no bar comes after its contract's expiry, and no instrument is unmapped.
- **Golden tests.** `tests/unit/test_ice_bars.py` has 10 tests. Its fixtures are raw records cut from the
  pulls, under `tests/fixtures/databento/ice/`. The KC fixture of 2023-02-27 to 2023-03-01 shows the volume
  ranks pairing May and July on days when the calendar ranks hold only March.
- **Research read.** The owner signed off on 2026-12-08, so research may read these bars, for the uses in item 5
  only.
