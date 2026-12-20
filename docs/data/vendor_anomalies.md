# Vendor anomaly log

Suspected vendor-side data issues found by the Data Verification SOP
(`docs/guides/data_verification_sop.md`). One entry per issue: the raw evidence,
how our pipeline handles it, and the reporting status. Our handling must never
depend on the vendor fixing the issue.

---

## VA-001 — Settlement record with the wrong trading reference date (CLK0, 2020-04-20)

- Found: 2026-09-29 (SOP E1). Dataset GLBX.MDP3, schema `statistics`.
- Status: **ticket drafted, to be submitted by the user** (see draft below).

| field | value |
|---|---|
| instrument_id | 22770 (CLK0, WTI May 2020) |
| ts_recv | 2020-04-20 21:43:42.035255990 UTC |
| ts_event | 2020-04-20 21:43:42.030066527 UTC |
| ts_ref | **2020-04-17** (expected 2020-04-20) |
| stat_type / stat_flags | 3 (settlement price) / 3 (final, actual) |
| price | −37.63 |
| sequence / channel_id / publisher_id | 96747759 / 24 / 1 |

Context: session 2020-04-17's final settle 18.27 had already been published
(received 2020-04-19 16:23 UTC, ts_ref 2020-04-17). −37.63 is the well-known
2020-04-20 settlement; the 2020-04-20 preliminary records (14:33 and 14:53 ET)
carry the correct ts_ref. CLM0's records in the same window are all correct.

Our handling: `clean_statistics` excludes a settle whose session date is earlier
than one already received for the instrument AND contradicts that session's
final-actual settle (anomaly `ts_ref_regression`). Golden test:
`tests/unit/test_databento_futures_connector.py::TestGoldenCL202004`.

## VA-002 — Parent-symbology batch jobs include records of recycled instrument ids from periods outside the parent

- Found: 2026-09-29 (SOP E7/E9). Dataset GLBX.MDP3, schema `statistics`, parent `E1D.OPT`.
- Status: **ticket drafted (as a question), to be submitted by the user**.

| check (E1D.OPT, statistics, 2026-06-01 → 2026-09-01) | records |
|---|---|
| batch job GLBX-20260928-G8678QSNWJ `record_count` (= sum of its 3 files) | 5,172,750 |
| `metadata.get_record_count` same query | 4,842,328 |
| 2026-06-26 only: batch file / `timeseries.get_range` / `get_record_count` | 81,148 / 79,022 / 79,022 |

On 2026-06-26 the batch file contains 42 instrument ids that streaming does not.
Their definitions on 2026-06-26 are other products' user-defined spreads, e.g.
id 2527132 = `UD:1V: GN 2527132` (asset EW2, class T), id 2533926 = `UD:1V: VT
2533926` (asset EW). Separately, 842 ids had more than one raw_symbol inside the
job's own definition files, e.g. id 42993174 = `E1DN6 P6940` (expires 2026-07-02)
then `E1DV6 P7475` (activation 2026-08-21).

Our handling: terms are keyed on identity (instrument_id, raw_symbol,
expiration) with an [activation, expiration] validity interval; records outside
any valid identity are dropped (anomaly `unmapped_instrument`). L0.3 compares
with the batch job's own `record_count`, not `metadata.get_record_count`.

## VA-003 — No settlement statistics on vendor-degraded dates

- Found: 2026-09-29 (SOP E14). Dataset GLBX.MDP3, schema `statistics`.
- Status: **added to the ticket draft**.

| date | what Databento has (checked by streaming, CL/GC/ZN/ES `.c.0`) |
|---|---|
| 2014-06-12, 2014-09-23, 2014-09-24, 2014-09-25 | no statistics and no OHLCV at all |
| 2020-02-27, 2020-06-30 | trades exist (56 / 15 hourly bars) but no settlement records |

All six are listed as `degraded` by `metadata.get_dataset_condition`. Our handling:
the sessions are absent from the chain (reported as WARN by
`scripts/verify_futures_chain.py`); backtests must treat them as missing, not zero.

## VA-004 — Erroneous legacy Sunday settlement re-sends on 2016-12-04

- Found: 2026-09-29. Records without ts_ref received Sun 2016-12-04 ~12:05 ET,
  e.g. id 363272 437.50 and id 366000 447.25 vs the 2016-12-02 settles 337.50 /
  347.25 (+100), id 461443 (CLH7) 55.52 vs 53.52.
- Impact: none — settle records without ts_ref are dropped (`missing_ts_ref`);
  of 6,842 such re-sends 6,838 equal the prior settle within 0.02%.
- Status: informational (no ticket).

## VA-006 — Legacy Sunday re-sends that carry a Sunday trading reference date

- Found: 2026-09-30 while explaining NaN settles. Dataset GLBX.MDP3, schema `statistics`.
- GC 2011-08-07 and CL 2014-02-23 (both Sundays) appear as sessions: Friday's settles
  were re-sent on Sunday (~18:00–19:00 UTC) and some records carry the Sunday as
  ts_ref, e.g. CLJ4 102.21 on 2014-02-23 vs its Friday 2014-02-21 settle 102.20.
- Impact: 2 phantom sessions (8 NaN rows, 1 spurious settle). The verifier missed them
  because the calendar check only looked at NYSE-open days.
- Our handling: known issue FUT-KI-1 in `config/data_exceptions.yaml` — drop
  non-exchange sessions (fix pending).
- Status: informational (no ticket yet).

## VA-005 — Erroneous "final" option settlements on two event days (ES options)

- Found: 2026-09-29 (SOP E16). Dataset GLBX.MDP3, parent ES.OPT, schema `statistics`.
- 2016-08-22: 1,924 instruments got a final-actual settle of 0.05 at 19:19 ET, then the
  correct final (matching the day's preliminary) re-sent at 23:35 ET. Example id 213
  (ESZ6 C1930): prelim 261.00 at 17:41 ET, final 0.05 at 19:19 ET, final 261.00 at 23:35 ET.
- 2024-02-01: 284 instruments had the correct final at 19:03 ET (e.g. id 81376: 25.75,
  matching its preliminaries) and then a bogus final 0.02 on 2024-02-02 08:47 ET with
  ts_ref 2024-02-01.
- Our handling: conflicting finals resolved by corroboration with the session's
  preliminary settle (`final_conflict_resolved`); latest-wins would have kept 0.02.
- Status: **added to the ticket draft**.

## VA-007 — Doubled 1-minute bar volume on four days (fixed by the vendor)

- Found: 2026-10-27, comparing the 2026-10-02 `ohlcv-1m` job (GLBX-20261002-3SP47JRMNA) with
  the 2026-10-26 top-up job (GLBX-20261026-GXEU5UGFN4) month file by month file. Dataset
  GLBX.MDP3, schema `ohlcv-1m`, continuous c.0–c.2 of the 15 lake roots.
- 190 of 196 monthly files are byte-identical. Five changed hash with the same record count;
  in four of them **every** bar of one UTC day had exactly twice the re-published volume
  (OHLC unchanged): 2011-05-09 (18,201 bars), 2011-11-28 (20,802), 2013-05-07 (17,594),
  2013-06-04 (20,073); all roots on the day. 2011-12 changed hash with no change in any bar
  field. The re-published values are the correct ones (vendor re-processing).
- Impact: the bars ingested 2026-10-12 carried the doubled volumes on those days; nothing in
  research used 1-minute volume (WP-1.4 features not built). The settle chain is unaffected.
- Our handling: the 2026-10-26 re-ingest replaced them. Re-verify on every vendor revision
  (compare month-file hashes against the previous job before replacing the lake).
- Status: informational — fixed by the vendor (no ticket).

---

## VA-010 — A deep in-the-money Treasury option settled at zero (OZBU5 C0110, 2015-06-29)

- Found: 2026-12-08 (DATA-4, verification of `databento/options_chain/cme_ozb/1d`). Dataset
  GLBX.MDP3, parent OZB.OPT, schema `statistics`.
- Raw (re-pulled for the fixture): session 2015-06-29 has one settlement record for
  instrument_id 93333 (OZBU5 C0110, strike 110, underlying ZBU5): ts_recv 2015-06-29
  23:27:31.516 UTC, ts_ref 2015-06-29, stat_type 3, stat_flags 2 (legacy feed), price
  0.000000. No other settle follows. ZBU5 settled 150.90625 that day (intrinsic 40.90625);
  the call settled 40.84375 on 06-30 and 38.84375 on 07-01, and the put at the same strike
  0.015625 on all three days.
- Our handling: the pipeline keeps the session's only settle; `scripts/verify_option_chains.py`
  counts it as `zero_settle_in_the_money` (the only such row in 3,187,999). Research treats a
  settle below intrinsic as missing. Golden test `TestGoldenOZBU5ZeroSettle`
  (`tests/fixtures/databento/ozbu5_2015_06_*.csv`).
- Status: **open; to add to the ticket draft** (the user files tickets).

## VA-011 — No OZB option settlements on two sessions the vendor does not flag (2014-03-11, 2014-03-12)

- Found: 2026-12-08 (DATA-4). Dataset GLBX.MDP3, parent OZB.OPT, schema `statistics`.
- Raw (parent query, 2014-03-10 12:00 to 2014-03-14 06:00 UTC): settlement records exist for
  sessions 2014-03-10 (1,596) and 2014-03-13 (1,064), none for 03-11 or 03-12. The job's
  condition list marks both days available. ZB futures settled both days, and the ES option
  chains have full rows on both days, so the gap is specific to OZB.
- Our handling: the two sessions are absent from the chain (never filled). The verifier's
  calendar check does not see an absent session; it was found by comparing the chain's
  sessions with the ZB futures sessions.
- Status: **open; to add to the ticket draft**.

## VA-012 — ICE daily bars a tenth of their price on two days (IFUS MSCI minis, IFLL Euribor)

- Found: 2026-12-08 (DATA-4, goal G77), cleaning the ICE `ohlcv-1d` pull of 2026-12-07 (jobs
  IFUS-20261207-TN3U76X89C, IFLL-20261207-8TYW5A6AFX; continuous c.0–c.2).
- Every price of the bar is a tenth of the neighbouring days on the same contract, volume normal:
  2021-08-13 MFS c.0 (instrument 5886703: close 237.49, against 2362.10 the day before and 2362.80
  after) and c.1, MME c.0 and c.1; 2024-08-09 I c.0, c.1, c.2 (close 9.6465, against 96.46 and 96.47).
  Seven bars, exchange publisher only (the volume-rank re-pull of the same day carries the same seven bars).
- Our handling: kind `price_scale` in the clean layer; prices set to NaN, bar kept and logged, never
  rescaled. Golden test `test_price_scale_day_is_nulled_and_never_rescaled`.
- Status: **open** — not in the ticket draft yet; a ticket goes from the owner's account only on the
  owner's word.

## VA-013 — No 1-minute bars on three sessions the vendor does not flag (2012-09-12, 2014-10-03, 2014-12-31)

- Found: 2026-12-14 (G135, verification of `features/futures/flow_daily/cme/1d`). Dataset
  GLBX.MDP3, schema `ohlcv-1m`, job GLBX-20261026-GXEU5UGFN4, continuous c.0–c.2.
- Raw (bars per trade date in the month files): 2012-09-12 GC 0 (461 the day before, 663 after);
  2014-10-03 ZN, ZQ, ZC, ZS, ZW 0 (ZN 1,311 before, 1,145 after); 2014-12-31 ES, NQ, GC, SI, HG 0
  (ES 1,509 the day before). Other roots have full days on the same dates, and the settle chain
  has settlements for the missing ones. The job's condition list marks all three dates available.
- On flagged dates the same job is also cut short or empty: none at all for ES and NQ on
  2014-06-12/13, for the grains on 2014-06-11, for ES, NQ, CL, NG, GC, SI, HG on 2014-09-23..25;
  a part only on 2020-02-27, 2020-02-28 and 2020-06-30 for ZN, the grains, energy and metals.
- Our handling: the dates have no row in the daily flow table, the part days are blanked
  (`partial_day`), nothing is filled.
- Status: **open** — not in the ticket draft yet; a ticket goes from the owner's account only on the
  owner's word.

## Ticket draft (Databento support)

> **Subject:** GLBX.MDP3 statistics — (1) settlement record with wrong ts_ref for CLK0 on 2020-04-20; (2) question on parent-symbology batch semantics with recycled instrument ids
>
> Hello,
>
> **1. Wrong `ts_ref` on a final settlement record.** In GLBX.MDP3 `statistics`, instrument_id 22770 (CLK0), the record with ts_event 2020-04-20T21:43:42.030066527Z (ts_recv …42.035255990Z, sequence 96747759, channel_id 24) has stat_type 3, stat_flags 3, price −37.63 and **ts_ref 2020-04-17**. The price is the 2020-04-20 settlement, and the 2020-04-20 preliminary records for the same instrument carry ts_ref 2020-04-20. Session 2020-04-17's final (18.27) was already published on 2020-04-19. Could you confirm whether ts_ref here comes from tag 5796 TradingReferenceDate in CME's message or from normalization, and whether this is a known issue / will be corrected?
>
> **2. Parent symbology in batch vs streaming.** For `E1D.OPT` (stype_in=parent), statistics, 2026-06-01→2026-09-01, batch job GLBX-20260928-G8678QSNWJ reports record_count 5,172,750 (matching its files), while `metadata.get_record_count` for the same query returns 4,842,328. For 2026-06-26 alone the batch file has 81,148 records vs 79,022 from `timeseries.get_range` and `get_record_count`; the difference is 42 instrument ids whose definitions on that day are other products' user-defined spreads (e.g. 2527132 `UD:1V: GN 2527132`, asset EW2). It looks like the batch resolves the parent once over the whole range and then includes those ids' records from dates when they did not belong to the parent (CME recycles ids). Is that the intended behaviour, and which count should be used to verify batch completeness?
>
> **3. Missing settlements on degraded dates.** GLBX.MDP3 `statistics` has no settlement records for 2014-06-12, 2014-09-23/24/25 (no data at all for those dates) and for 2020-02-27 and 2020-06-30 (trades are present). All are flagged `degraded` in `get_dataset_condition`. Is a backfill planned for these dates?
>
> **4. Bogus final option settlements.** ES.OPT, stat_type 3, stat_flags 3: on 2016-08-22 about 1,924 instruments received a final of 0.05 at 23:19 UTC before the correct final was re-sent at 03:35 UTC (e.g. instrument_id 213); on 2024-02-02 12:47 UTC about 284 instruments received a final of 0.02 with ts_ref 2024-02-01 after their correct final at 00:03 UTC (e.g. instrument_id 81376: 25.75 → 0.02). Are these known, and are corrected records available?
>
> Thank you.
