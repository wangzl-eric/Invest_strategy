# Data Tracker

<!-- GENERATED from docs/data/ledger.jsonl by alpha_research/quant_data/tracker.py. Do not edit; add events with the CLI. -->

Every data-layer event: ingests and verifications (recorded automatically), sign-offs, known issues, vendor anomalies and notes. Procedure: `docs/guides/data_verification_sop.md`; exceptions: `config/data_exceptions.yaml`.

## Status by dataset

| Dataset | Last ingest | Last verification | Sign-off | Open issues |
|---|---|---|---|---|
| `databento/futures_chain/cme/1d` | success 2026-09-29 · rows 260,269, sessions 2010-06-07 → 2026-09-25 | WARN 2026-09-30 | WARN 2026-09-30 | FUT-KI-1, FUT-KI-2, FUT-KI-3, FUT-KI-4, VA-001, VA-003, VA-006 |
| `databento/options_chain/cme_es/1d` | — | — | — | VA-002, VA-005 |
| `ibkr/account_data` | — | — | — | — |

## Open known issues (9)

- **FUT-KI-1** (`databento/futures_chain/cme/1d`, issue, since 2026-09-30) — Phantom Sunday sessions GC 2011-08-07 (3 NaN rows) and CL 2014-02-23 (5 NaN rows + 1 spurious settle); the calendar check missed them.
  - workaround: drop sessions that are not exchange trading days
  - fix: drop in pipeline; verifier FAILs on sessions outside the exchange calendar
- **FUT-KI-2** (`databento/futures_chain/cme/1d`, issue, since 2026-09-30) — RTY sessions 2017-07-06/07 precede the CME launch (2017-07-10); no OI; cause of the RTY early-roll flag.
  - workaround: start RTY at 2017-07-10
  - fix: trim pre-launch sessions
- **FUT-KI-3** (`databento/futures_chain/cme/1d`, issue, since 2026-09-30) — 25 NaN settles on the expiring equity-index contract's expiry day (ES/NQ/RTY/SDA 2015-09 → 2019-03, NG 2010-11-24); cause unknown.
  - workaround: roll before expiry (rank 1 on expiry day)
  - fix: inspect raw statistics for those dates
- **FUT-KI-4** (`databento/futures_chain/cme/1d`, issue, since 2026-09-30) — Expiry ranking puts illiquid serial months at rank 0/2 (GC/SI serial months; SR3 serials from 2022-07-22, OI 15).
  - workaround: use active months or pick by OI for continuous research series
  - fix: active-month / OI-based continuous series in the research API
- **VA-001** (`databento/futures_chain/cme/1d`, vendor, since 2026-09-29) — Settle record with the wrong trading reference date: CLK0 −37.63 received 2020-04-20 carries ts_ref 2020-04-17.
  - status note: in ticket draft, user to submit
- **VA-003** (`databento/futures_chain/cme/1d`, vendor, since 2026-09-29) — No settlement statistics on 6 vendor-degraded dates (2014-06-12, 2014-09-23..25, 2020-02-27, 2020-06-30).
  - status note: in ticket draft, user to submit
- **VA-006** (`databento/futures_chain/cme/1d`, vendor, since 2026-09-30) — Legacy Sunday re-sends with a Sunday ts_ref create phantom sessions GC 2011-08-07 and CL 2014-02-23.
  - status note: informational, no ticket yet
- **VA-002** (`databento/options_chain/cme_es/1d`, vendor, since 2026-09-29) — Parent-symbology batch jobs include records of recycled instrument ids from periods outside the parent.
  - status note: in ticket draft, user to submit
- **VA-005** (`databento/options_chain/cme_es/1d`, vendor, since 2026-09-29) — Erroneous 'final' option settlements on 2016-08-22 (0.05) and 2024-02-01 (0.02); handled by preliminary corroboration.
  - status note: in ticket draft, user to submit

## Log

### 2026-09-30

- `verify WARN` `databento/futures_chain/cme/1d` — rows 260,269; NaN settles 58; early rolls 2; ZQ identity 107/107; golden failures 0 ([ref](../../data/verification/databento/futures_chain/cme/2026-09-30/report.json))
- `vendor` `databento/futures_chain/cme/1d` **VA-006** — Legacy Sunday re-sends with a Sunday ts_ref create phantom sessions GC 2011-08-07 and CL 2014-02-23. ([ref](vendor_anomalies.md))
- `issue` `databento/futures_chain/cme/1d` **FUT-KI-1** — Phantom Sunday sessions GC 2011-08-07 (3 NaN rows) and CL 2014-02-23 (5 NaN rows + 1 spurious settle); the calendar check missed them. ([ref](../../config/data_exceptions.yaml))
- `issue` `databento/futures_chain/cme/1d` **FUT-KI-2** — RTY sessions 2017-07-06/07 precede the CME launch (2017-07-10); no OI; cause of the RTY early-roll flag. ([ref](../../config/data_exceptions.yaml))
- `issue` `databento/futures_chain/cme/1d` **FUT-KI-3** — 25 NaN settles on the expiring equity-index contract's expiry day (ES/NQ/RTY/SDA 2015-09 → 2019-03, NG 2010-11-24); cause unknown. ([ref](../../config/data_exceptions.yaml))
- `issue` `databento/futures_chain/cme/1d` **FUT-KI-4** — Expiry ranking puts illiquid serial months at rank 0/2 (GC/SI serial months; SR3 serials from 2022-07-22, OI 15). ([ref](../../config/data_exceptions.yaml))
- `signoff WARN` `databento/futures_chain/cme/1d` — Signed off with FUT-KI-1..4 open; exceptions in config/data_exceptions.yaml. ([ref](../../data/verification/databento/futures_chain/cme/2026-09-30/report.json))
- `note` `ibkr/account_data` — Account data (.env with credentials, Flex reports, notebook NAV outputs, hardcoded account id) purged from git history; data/flex_reports/ and data/pa_reports/ now git-ignored. Credentials must be rotated.

### 2026-09-29

- `note` `databento/futures_chain/cme/1d` — Data verification SOP (L0–L7) written and approved; P0 implemented: independent sha256 + record counts, ts_ref-regression exclusion, deletes applied, final-conflict corroboration, definition-based ranks, ingest manifest. ([ref](../guides/data_verification_sop.md))
- `vendor` `databento/futures_chain/cme/1d` **VA-001** — Settle record with the wrong trading reference date: CLK0 −37.63 received 2020-04-20 carries ts_ref 2020-04-17. ([ref](vendor_anomalies.md))
- `vendor` `databento/options_chain/cme_es/1d` **VA-002** — Parent-symbology batch jobs include records of recycled instrument ids from periods outside the parent. ([ref](vendor_anomalies.md))
- `vendor` `databento/futures_chain/cme/1d` **VA-003** — No settlement statistics on 6 vendor-degraded dates (2014-06-12, 2014-09-23..25, 2020-02-27, 2020-06-30). ([ref](vendor_anomalies.md))
- `vendor` `databento/futures_chain/cme/1d` **VA-004** — Legacy Sunday settlement re-sends on 2016-12-04 (some +100 off). ([ref](vendor_anomalies.md))
- `resolve` `databento/futures_chain/cme/1d` **VA-004** — No impact: settle records without ts_ref are dropped (missing_ts_ref).
- `vendor` `databento/options_chain/cme_es/1d` **VA-005** — Erroneous 'final' option settlements on 2016-08-22 (0.05) and 2024-02-01 (0.02); handled by preliminary corroboration. ([ref](vendor_anomalies.md))
- `note` `databento/options_chain/cme_es/1d` — ES option family backfill launched: 26 parents (ES quarterly, EW, EW1–4, E1A–E5D), 52 batch jobs, month-by-month verified ingest; first ES build (old rules) withdrawn and rebuilding.
- `ingest success` `databento/futures_chain/cme/1d` — rows 260,269, sessions 2010-06-07 → 2026-09-25 ([ref](../../data_lake/clean/databento/futures_chain/cme/1d/_ingest_manifest.json))
- `note` `databento/futures_chain/cme/1d` — Detailed setup narrative (defects E1–E18, fixes, verification rounds) moved from the strategy tracker. ([ref](history/2026-09_databento_cme_setup.md))

### 2026-09-28

- `note` `databento/futures_chain/cme/1d` — Connector built: continuous symbology ROOT.c.N (outrights only); daily settle / OI / cleared volume with *_available_at for PIT lagging. GLBX ohlcv-1d rejected (UTC-day cut includes the evening session).
