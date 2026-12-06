# Data Tracker

<!-- GENERATED from docs/data/ledger.jsonl by alpha_research/quant_data/tracker.py. Do not edit; add events with the CLI. -->

Every data-layer event: ingests and verifications (recorded automatically), sign-offs, known issues, vendor anomalies and notes. Procedure: `docs/guides/data_verification_sop.md`; exceptions: `config/data_exceptions.yaml`.

## Status by dataset

| Dataset | Last ingest | Last verification | Sign-off | Open issues |
|---|---|---|---|---|
| `databento/bars/cme_futures/1m` | success 2026-10-26 · rows 88,644,491, sessions 2010-06-06 → 2026-10-26 | WARN 2026-10-26 | WARN 2026-10-28 | BARS-KI-1, VA-007 |
| `databento/futures_chain/cme/1d` | success 2026-10-26 · rows 261,679, sessions 2010-06-07 → 2026-10-23 | WARN 2026-10-26 | WARN 2026-10-28 | FUT-KI-2, FUT-KI-3, FUT-KI-5, VA-001, VA-003 |
| `databento/futures_chain/cme_ext/1d` | success 2026-12-06 · rows 357,625, sessions 2010-06-07 → 2026-10-26 | WARN 2026-12-06 | — | FUT-KI-6, FUT-KI-7, VA-009 |
| `databento/futures_chain/cme_fx/1d` | success 2026-12-06 · rows 132,249, sessions 2010-06-07 → 2026-10-26 | WARN 2026-12-06 | — | FUT-KI-8 |
| `databento/options_chain/cme_e1a/1d` | success 2026-10-26 · rows 19,754, sessions 2026-09 → 2026-10 | PASS 2026-10-27 | WARN 2026-10-28 | — |
| `databento/options_chain/cme_e1b/1d` | success 2026-10-26 · rows 20,626, sessions 2026-09 → 2026-10 | PASS 2026-10-27 | WARN 2026-10-28 | — |
| `databento/options_chain/cme_e1c/1d` | success 2026-10-26 · rows 22,656, sessions 2026-09 → 2026-10 | PASS 2026-10-27 | WARN 2026-10-28 | — |
| `databento/options_chain/cme_e1d/1d` | success 2026-10-26 · rows 21,430, sessions 2026-09 → 2026-10 | PASS 2026-10-27 | WARN 2026-10-28 | — |
| `databento/options_chain/cme_e2a/1d` | success 2026-10-26 · rows 23,688, sessions 2026-09 → 2026-10 | PASS 2026-10-27 | WARN 2026-10-28 | — |
| `databento/options_chain/cme_e2b/1d` | success 2026-10-26 · rows 21,692, sessions 2026-09 → 2026-10 | PASS 2026-10-27 | WARN 2026-10-28 | — |
| `databento/options_chain/cme_e2c/1d` | success 2026-10-26 · rows 23,086, sessions 2026-09 → 2026-10 | PASS 2026-10-27 | WARN 2026-10-28 | — |
| `databento/options_chain/cme_e2d/1d` | success 2026-10-26 · rows 21,962, sessions 2026-09 → 2026-10 | PASS 2026-10-27 | WARN 2026-10-28 | — |
| `databento/options_chain/cme_e3a/1d` | success 2026-10-26 · rows 24,100, sessions 2026-09 → 2026-10 | PASS 2026-10-27 | WARN 2026-10-28 | — |
| `databento/options_chain/cme_e3b/1d` | success 2026-10-26 · rows 22,258, sessions 2026-09 → 2026-10 | PASS 2026-10-27 | WARN 2026-10-28 | — |
| `databento/options_chain/cme_e3c/1d` | success 2026-10-26 · rows 23,342, sessions 2026-09 → 2026-10 | PASS 2026-10-27 | WARN 2026-10-28 | — |
| `databento/options_chain/cme_e3d/1d` | success 2026-10-26 · rows 23,000, sessions 2026-09 → 2026-10 | PASS 2026-10-27 | WARN 2026-10-28 | — |
| `databento/options_chain/cme_e4a/1d` | success 2026-10-26 · rows 23,218, sessions 2026-09 → 2026-10 | PASS 2026-10-27 | WARN 2026-10-28 | — |
| `databento/options_chain/cme_e4b/1d` | success 2026-10-26 · rows 21,372, sessions 2026-09 → 2026-10 | PASS 2026-10-27 | WARN 2026-10-28 | — |
| `databento/options_chain/cme_e4c/1d` | success 2026-10-26 · rows 22,536, sessions 2026-09 → 2026-10 | FAIL 2026-10-27 | WARN 2026-10-28 | — |
| `databento/options_chain/cme_e4d/1d` | success 2026-10-26 · rows 22,824, sessions 2026-09 → 2026-10 | PASS 2026-10-27 | WARN 2026-10-28 | — |
| `databento/options_chain/cme_e5a/1d` | success 2026-10-26 · rows 0, sessions 2026-07 → 2026-07 | PASS 2026-10-27 | WARN 2026-10-28 | — |
| `databento/options_chain/cme_e5b/1d` | success 2026-10-26 · rows 11,068, sessions 2026-09 → 2026-10 | PASS 2026-10-27 | WARN 2026-10-28 | — |
| `databento/options_chain/cme_e5c/1d` | success 2026-10-26 · rows 0, sessions 2026-08 → 2026-08 | PASS 2026-10-27 | WARN 2026-10-28 | — |
| `databento/options_chain/cme_e5d/1d` | success 2026-10-26 · rows 9,926, sessions 2026-09 → 2026-10 | PASS 2026-10-27 | WARN 2026-10-28 | — |
| `databento/options_chain/cme_es/1d` | success 2026-10-26 · rows 115,558, sessions 2026-09 → 2026-10 | PASS 2026-10-27 | WARN 2026-10-28 | VA-002, VA-005 |
| `databento/options_chain/cme_ew/1d` | success 2026-10-26 · rows 115,706, sessions 2026-09 → 2026-10 | PASS 2026-10-27 | WARN 2026-10-28 | — |
| `databento/options_chain/cme_ew1/1d` | success 2026-10-26 · rows 27,904, sessions 2026-09 → 2026-10 | PASS 2026-10-27 | WARN 2026-10-28 | — |
| `databento/options_chain/cme_ew2/1d` | success 2026-10-26 · rows 28,340, sessions 2026-09 → 2026-10 | PASS 2026-10-27 | WARN 2026-10-28 | — |
| `databento/options_chain/cme_ew3/1d` | success 2026-10-26 · rows 204,758, sessions 2026-09 → 2026-10 | PASS 2026-10-27 | WARN 2026-10-28 | — |
| `databento/options_chain/cme_ew4/1d` | success 2026-10-26 · rows 29,714, sessions 2026-09 → 2026-10 | PASS 2026-10-27 | WARN 2026-10-28 | — |
| `eia/futures_chain/nymex_energy_nearby/1d` | success 2026-11-16 · rows 121,719, sessions 1980-01-02 → 2024-04-05 | WARN 2026-11-16 | WARN 2026-11-16 | — |
| `features/futures/range_vol/cme/1d` | success 2026-11-01 · feature build: rows 56,354, 15 roots, 2010-06-08 → 2026-10-23 | — | — | RANGE-KI-1 |
| `features/options/iv_cm/cme_es/1d` | success 2026-10-22 · feature build: rows 4,097, 2010-06-07 → 2026-09-25 | — | — | — |
| `features/options/iv_expiry/cme_es/1d` | success 2026-10-22 · feature build: rows 107,981, 2010-06-07 → 2026-09-25 | — | — | — |
| `fred/macro/global/native` | success 2026-11-29 · rows 212,499, sessions 1919-01-01 → 2026-11-30 | WARN 2026-11-29 | WARN 2026-12-01 | FRED-KI-1, FRED-KI-2 |
| `gdelt/news/gkg_finance/native` | success 2026-11-01 · rows 6,436, sessions 2026-10-31 → 2026-10-31 | — | — | — |
| `ibkr/account_data` | — | — | — | — |
| `official/auctions/us_treasury/native` | success 2026-11-03 · rows 11,154, sessions 1979-10-31 → 2026-10-22 | WARN 2026-11-03 | WARN 2026-11-04 | VA-008 |
| `official/events/us_macro/native` | success 2026-11-01 · rows 885 | WARN 2026-11-01 | WARN 2026-11-03 | — |
| `official/holdings/soma_treasury/native` | success 2026-11-11 · rows 359,507, sessions 2003-07-09 → 2026-11-04 | WARN 2026-11-11 | WARN 2026-11-17 | — |
| `yfinance/bars/etf_us/1d` | success 2026-11-29 · rows 616,324, sessions 1993-01-29 → 2026-11-27 | WARN 2026-11-29 | WARN 2026-11-18 | ETF-KI-2, ETF-KI-3 |
| `yfinance/corporate_actions/etf_us/1d` | success 2026-11-29 · rows 9,165 (dividends, capital gains, splits; 114 symbols) | — | WARN 2026-10-24 | — |

## Open known issues (19)

- **BARS-KI-1** (`databento/bars/cme_futures/1m`, issue, since 2026-10-27) — Last trade date 2026-10-26 is partial: the job ends 2026-10-26 00:00 UTC, so it holds only the first Sunday-evening Globex bars of the Monday session (grains/SDA end 2026-10-23). The lake's final complete trade date is 2026-10-23.
  - workaround: Treat trade dates after 2026-10-23 as incomplete; join bars to the settle chain (ends 2026-10-23).
  - fix: None planned: the CME plan has lapsed (DX5); trim if the bars are ever re-ingested.
- **VA-007** (`databento/bars/cme_futures/1m`, vendor, since 2026-10-27) — Doubled 1-minute bar volume on four UTC days (2011-05-09, 2011-11-28, 2013-05-07, 2013-06-04): every bar's volume was exactly 2x in the 2026-10-02 job; re-published correctly in the 2026-10-26 job (OHLC unchanged). 190/196 month files byte-identical; 2011-12 changed hash with no field change.
  - status note: fixed by the vendor (no ticket)
- **FUT-KI-2** (`databento/futures_chain/cme/1d`, issue, since 2026-09-30) — RTY sessions 2017-07-06/07 precede the CME launch (2017-07-10); no OI; cause of the RTY early-roll flag.
  - workaround: start RTY at 2017-07-10
  - fix: trim pre-launch sessions
- **FUT-KI-3** (`databento/futures_chain/cme/1d`, issue, since 2026-09-30) — 25 NaN settles on the expiring equity-index contract's expiry day (ES/NQ/RTY/SDA 2015-09 → 2019-03, NG 2010-11-24); cause unknown.
  - workaround: roll before expiry (rank 1 on expiry day)
  - fix: inspect raw statistics for those dates
- **FUT-KI-5** (`databento/futures_chain/cme/1d`, issue, since 2026-12-02) — futures_returns raises TypeError for 13 of the 15 roots a review accepts (GC, SI, HG, ZC, ZS, ZW, ES, NQ, RTY, SDA, ZN, ZQ, SR3): only CL, NG (and EIA-only HO, RB) work. For a root outside the EIA lists the EIA series is empty and splice() compares its empty index with the first CME date. research.py calls it for every root with no guard, so the futures screen path cannot load returns for most of the chain.
  - workaround: Build held-contract returns with continuous_returns(continuous(root)) from alpha_research/quant_data/futures/returns.py, as the IDEA-065 EDA did.
  - fix: Handle an empty EIA head in splice() and add a test on a non-EIA root; blast-radius check first (quant_data is shared code); goes to a temp, not this theme.
- **VA-001** (`databento/futures_chain/cme/1d`, vendor, since 2026-09-29) — Settle record with the wrong trading reference date: CLK0 −37.63 received 2020-04-20 carries ts_ref 2020-04-17.
  - status note: in ticket draft, user to submit
- **VA-003** (`databento/futures_chain/cme/1d`, vendor, since 2026-09-29) — No settlement statistics on 6 vendor-degraded dates (2014-06-12, 2014-09-23..25, 2020-02-27, 2020-06-30).
  - status note: in ticket draft, user to submit
- **FUT-KI-6** (`databento/futures_chain/cme_ext/1d`, issue, since 2026-12-06) — TN rows from 2010-10-04 to 2012-04 are another CBOT product filed under TN (Feb/May/Aug/Nov Wednesday expiries, mostly NaN settles, no OI); the Ultra 10-Year starts 2016-01-11, so TN has no rows 2012-05 to 2016-01
  - workaround: contracts.yaml TN data_start 2016-01-11: the platform (build_continuous, curve_features) drops the earlier rows
  - status note: open; found by the research lead in the G56 spec check (2026-12-07)
- **FUT-KI-7** (`databento/futures_chain/cme_ext/1d`, issue, since 2026-12-06) — Currency chains at depth c.0-c.2 hold one quarterly month only once CME lists serial months (6E 6J 6B 6A 6C from 2017; 6M always): carry from the front and next quarterly cannot be computed, and the held contract rolls through a serial month for one or two sessions each quarter
  - workaround: the six currencies are re-pulled at depth c.0-c.5 (6M c.0-c.7) as databento/futures_chain/cme_fx/1d and contracts.yaml routes them there; their cme_ext files stay in the lake, unused
  - status note: open until the owner signs off cme_fx (G56, 2026-12-07)
- **VA-009** (`databento/futures_chain/cme_ext/1d`, vendor, since 2026-12-06) — 6MF7 (MXN, January 2017 serial) final settle 0.004607 on session 2017-01-13 is a factor of ten below its prior settle (about 0.0460); every other move above 25 percent in the chain is a real March-April 2020 move (PA, RB). (Corrects the session date written in this item's first entry.)
  - workaround: 6M holds quarterly months only, so the held series never reads it; the verifier reports it as L3_moves_gt_25pct
  - status note: open; seen 2026-12-07 in the cme_ext verification
- **FUT-KI-8** (`databento/futures_chain/cme_fx/1d`, issue, since 2026-12-06) — The chain holds the five nearest contracts (c.0-c.4; 6M c.0-c.6). To 2025-09-30 that gives two quarterly months on every session except the serial month's last trading day (about 4 a year). In 2026 CME lists more serial months, so 6E 6J 6B 6A 6C hold one quarterly month on 0.76-0.78 of 2026 sessions (6E: 6 sessions in April, 18 from mid-June to mid-July, 25 from mid-September to 2026-10-19). Held-contract returns are unaffected (the platform rolls through the serial month); front-next carry is missing on those sessions.
  - workaround: History to the 2025-09-30 exploratory cutoff is unaffected. A run that reads FX carry after 2025-09-30 (the holdout) needs these five re-pulled from 2025-10 at depth 7, as 6M.
  - status note: open; found by the research lead in the G56 cme_fx check (2026-12-07)
- **VA-002** (`databento/options_chain/cme_es/1d`, vendor, since 2026-09-29) — Parent-symbology batch jobs include records of recycled instrument ids from periods outside the parent.
  - status note: in ticket draft, user to submit
- **VA-005** (`databento/options_chain/cme_es/1d`, vendor, since 2026-09-29) — Erroneous 'final' option settlements on 2016-08-22 (0.05) and 2024-02-01 (0.02); handled by preliminary corroboration.
  - status note: in ticket draft, user to submit
- **RANGE-KI-1** (`features/futures/range_vol/cme/1d`, issue, since 2026-11-01) — Held contract has no 1-minute bars on some sessions: the bars cover the three nearest expiries (c.0-c.2) and serial months can sit in front of the held active month (FUT-KI-4). Sessions without bars: GC 876, HG 1040, SI 1101, ZS 404, SR3 1235, ZQ 139, SDA 253 (others 0-7). Those rows are NaN. ZQ, SR3 and SDA are also too thin in the day session (under 60 traded minutes on most sessions).
  - workaround: Rows stay NaN, never filled from a thinner contract. Complete roots: CL, NG, ES, NQ, RTY, ZN, ZC, ZW. Check coverage before using GC, HG, SI, ZS; do not use ZQ, SR3, SDA. Cannot be re-pulled: the CME plan ended 2026-10-26.
- **FRED-KI-1** (`fred/macro/global/native`, issue, since 2026-10-18) — ICE BofA OAS series (BAMLH0A0HYM2 high yield, BAMLC0A0CM investment grade) are served on FRED as a rolling ~3-year window only (first observation 2023-10-17) under ICE licensing; history before that is not available from FRED. sector_rotation_v1 (retired) used BAMLH0A0HYM2.
  - workaround: no pre-2023 backtest may use these series; use an ETF-based credit proxy (HYG / LQD vs duration-matched Treasuries, total return) or another licensed source
  - fix: owner decision on a credit-spread source with full history
- **FRED-KI-2** (`fred/macro/global/native`, issue, since 2026-10-18) — October 2025 observation missing for CPIAUCSL, CPILFESL and UNRATE (federal shutdown: BLS did not publish it); the series jump from 2025-09-01 to 2025-11-01.
  - workaround: an as-of join carries September forward for one extra month; month-over-month changes across the gap span two months
  - fix: none (not published); keep the gap explicit, never interpolate
- **VA-008** (`official/auctions/us_treasury/native`, vendor, since 2026-11-03) — Treasury results press release R_20090126_1 (13-week bill 912795L66, auction 2009-01-26) does not add up: primary dealer + direct + indirect accepted = $26,385,980,500 but total competitive is printed $26,395,980,500 ($10mn). Fiscal Data reproduces the release as published; total-accepted identity and SOMA are intact.
  - workaround: listed in verify_treasury_auctions.KNOWN_SOURCE_ERRORS: reported as WARN, not FAIL; bidder-class splits of this one auction are off by $10mn
- **ETF-KI-2** (`yfinance/bars/etf_us/1d`, issue, since 2026-11-30) — CPER bad print 2014-12-04: close 13.05 (19.52 the day before, 19.56 the day after) on zero volume, so a -33% day then +50%; found by the IDEA-058 EDA (UP-21 pilot). Any 252-session moment of CPER (skew, kurtosis, vol) carries it until 2015-12; the EDA score jumped to 13 that day.
  - workaround: Treat CPER 2014-12-04 as missing (forward-fill the close) in research that uses higher moments; the pilot EDA reports it and does not patch the lake.
  - fix: Re-pull CPER from a second source (IBKR) for 2014-12 and replace the row, or add a zero-volume / reversal filter to QC preflight.
- **ETF-KI-3** (`yfinance/bars/etf_us/1d`, issue, since 2026-12-02) — Lake close is as traded and not split-adjusted (yfinance auto_adjust=False by design; returns come from ret_total): on 35 ETF-days across 31 of the theme pool's 77 equity ETFs the close moved by a factor outside [0.70, 1.40] of the day's total return, for example the iShares splits of 2005-06-09 and OIH's 1:20 reverse split in 2020. Price-level features (52-week high, moving averages, dollar volume) carry the split jumps.
  - workaround: Build price-level features from the total-return index (cumulated ret_total) or split-adjust close by the ratio of the day's close move to its total return, as the IDEA-064 EDA amendment does.
  - fix: Store a split factor or an adjusted close beside close in the ETF bars, or document the convention in the dataset card.
  - status note: open; found by researcher etf-theme-xs in the IDEA-064 EDA (2026-12-02)

## Log

### 2026-12-06

- `ingest success` `databento/futures_chain/cme_ext/1d` — rows 357,625, sessions 2010-06-07 → 2026-10-26 ([ref](../../data_lake/clean/databento/futures_chain/cme_ext/1d/_ingest_manifest.json))
- `verify WARN` `databento/futures_chain/cme_ext/1d` — rows 357,625; NaN settles 46; early rolls 0; ZQ identity 0/0; golden failures 0 ([ref](../../data/verification/databento/futures_chain/cme_ext/2026-12-07/report.json))
- `issue` `databento/futures_chain/cme_ext/1d` **FUT-KI-6** — TN rows from 2010-10-04 to 2012-04 are another CBOT product filed under TN (Feb/May/Aug/Nov Wednesday expiries, mostly NaN settles, no OI); the Ultra 10-Year starts 2016-01-11, so TN has no rows 2012-05 to 2016-01 ([ref](../../data/verification/databento/futures_chain/cme_ext/2026-12-07/report.json))
- `issue` `databento/futures_chain/cme_ext/1d` **FUT-KI-7** — Currency chains at depth c.0-c.2 hold one quarterly month only once CME lists serial months (6E 6J 6B 6A 6C from 2017; 6M always): carry from the front and next quarterly cannot be computed, and the held contract rolls through a serial month for one or two sessions each quarter ([ref](../../data/verification/databento/futures_chain/cme_ext/2026-12-07/report.json))
- `vendor` `databento/futures_chain/cme_ext/1d` **VA-009** — 6MF7 (MXN, January 2017 serial) final settle 0.004607 on 2026-01-13 is a factor of ten below its prior settle (about 0.0460); every other move above 25 percent in the chain is a real March-April 2020 move (PA, RB) ([ref](../../data/verification/databento/futures_chain/cme_ext/2026-12-07/report.json))
- `vendor` `databento/futures_chain/cme_ext/1d` **VA-009** — 6MF7 (MXN, January 2017 serial) final settle 0.004607 on session 2017-01-13 is a factor of ten below its prior settle (about 0.0460); every other move above 25 percent in the chain is a real March-April 2020 move (PA, RB). (Corrects the session date written in this item's first entry.) ([ref](../../data/verification/databento/futures_chain/cme_ext/2026-12-07/report.json))
- `ingest success` `databento/futures_chain/cme_fx/1d` — rows 132,249, sessions 2010-06-07 → 2026-10-26 ([ref](../../data_lake/clean/databento/futures_chain/cme_fx/1d/_ingest_manifest.json))
- `verify WARN` `databento/futures_chain/cme_fx/1d` — rows 132,249; NaN settles 2; early rolls 0; ZQ identity 0/0; golden failures 0 ([ref](../../data/verification/databento/futures_chain/cme_fx/2026-12-07/report.json))
- `issue` `databento/futures_chain/cme_fx/1d` **FUT-KI-8** — The chain holds the five nearest contracts (c.0-c.4; 6M c.0-c.6). To 2025-09-30 that gives two quarterly months on every session except the serial month's last trading day (about 4 a year). In 2026 CME lists more serial months, so 6E 6J 6B 6A 6C hold one quarterly month on 0.76-0.78 of 2026 sessions (6E: 6 sessions in April, 18 from mid-June to mid-July, 25 from mid-September to 2026-10-19). Held-contract returns are unaffected (the platform rolls through the serial month); front-next carry is missing on those sessions. ([ref](history/2026-12-07_cme_extension_verification.md))
- `note` `databento/futures_chain/cme_fx/1d` — 6MF7's final settle on session 2017-01-13 (0.004607, a tenth of its prior settle) is in this chain too: it is the one move above 25 percent the verifier counts, the same vendor error as VA-009 on cme_ext. 6M is held in quarterly months only, so the held series never reads it. ([ref](../../data/verification/databento/futures_chain/cme_fx/2026-12-07/report.json))
- `note` `databento/futures_chain/cme_ext/1d` — Correction to FUT-KI-7 (2026-12-07): a requested depth of N keeps N contracts (the download fetches one more for roll days and trims it). The currency chains here hold c.0-c.1, not c.0-c.2; the cme_fx re-pull holds c.0-c.4 (6M c.0-c.6), not c.0-c.5 (c.0-c.7) as the FUT-KI-7 workaround says. ([ref](history/2026-12-07_cme_extension_verification.md))

### 2026-12-02

- `issue` `databento/futures_chain/cme/1d` **FUT-KI-5** — futures_returns raises TypeError for 13 of the 15 roots a review accepts (GC, SI, HG, ZC, ZS, ZW, ES, NQ, RTY, SDA, ZN, ZQ, SR3): only CL, NG (and EIA-only HO, RB) work. For a root outside the EIA lists the EIA series is empty and splice() compares its empty index with the first CME date. research.py calls it for every root with no guard, so the futures screen path cannot load returns for most of the chain. ([ref](../../alpha_research/research/themes/futures-roots-xs/close_memo.md))
- `issue` `yfinance/bars/etf_us/1d` **ETF-KI-3** — Lake close is as traded and not split-adjusted (yfinance auto_adjust=False by design; returns come from ret_total): on 35 ETF-days across 31 of the theme pool's 77 equity ETFs the close moved by a factor outside [0.70, 1.40] of the day's total return, for example the iShares splits of 2005-06-09 and OIH's 1:20 reverse split in 2020. Price-level features (52-week high, moving averages, dollar volume) carry the split jumps. ([ref](../../knowledge/studies/2026-12-01_eda_idea064_52w_high/eda.md))

### 2026-12-01

- `signoff WARN` `fred/macro/global/native` — research-lead sign-off 2026-12-01 under DX44 (free source at WARN, no FAIL) of the 2026-11-30 re-ingest, 45 series incl. new DFII10 and EXPINF10YR; verify WARN with no FAIL, golden 3/3, T10YIE = DGS10 - DFII10 on 5,979 of 5,979 dates; WARNs are the known exceptions (FRED-KI-1, FRED-KI-2). Tests on DFII10/EXPINF10YR are no longer provisional on data. ([ref](../../data/verification/fred/macro/global/2026-11-30/report.json))
- `note` `databento/futures_chain/cme/1d` — 2026-12-02 (RF-TEAM G9): free live source check for the 8 commodity roots after 2026-10-23. No source qualifies: terms of CME's pages and Yahoo bar automated collection, CME public FTP files retired, EIA ends 2024-04-05, East Money and Sina terms bar copying; IBKR API needs the owner's account (not tried, not rated). No price fetched, nothing ingested, chain unchanged. Chain limit: SI and HG have no second active month in the 4-expiry chain from 2026-07-23 to 2026-10-23. ([ref](history/2026-12-02_futures_live_source_check.md))

### 2026-11-30

- `issue` `yfinance/bars/etf_us/1d` **ETF-KI-2** — CPER bad print 2014-12-04: close 13.05 (19.52 the day before, 19.56 the day after) on zero volume, so a -33% day then +50%; found by the IDEA-058 EDA (UP-21 pilot). Any 252-session moment of CPER (skew, kurtosis, vol) carries it until 2015-12; the EDA score jumped to 13 that day. ([ref](../../knowledge/studies/2026-11-30_eda_idea058_neg_skew/eda.md))

### 2026-11-29

- `ingest success` `yfinance/bars/etf_us/1d` — rows 616,324, sessions 1993-01-29 → 2026-11-27 ([ref](../../data_lake/clean/yfinance/bars/etf_us/1d/_ingest_manifest.json))
- `ingest success` `yfinance/corporate_actions/etf_us/1d` — rows 9,165 (dividends, capital gains, splits; 114 symbols) ([ref](../../data_lake/clean/yfinance/bars/etf_us/1d/_ingest_manifest.json))
- `verify WARN` `yfinance/bars/etf_us/1d` — sessions 616,324, 114 symbols; symbols with FAIL 0; golden 6/6; IBKR cross-check (L5.6) runs separately ([ref](../../data/verification/yfinance/bars/etf_us/2026-11-29/report.json))
- `note` `yfinance/bars/etf_us/1d` — 2026-11-29 full re-ingest (114 symbols, sessions to 2026-11-27): the 48 stale-ended symbols now end 2026-11-27; QUAL's 4-for-1 split (ex 2026-11-05) is in corporate actions, which clears the L5.6 QUAL FAIL cause. All 114 L7 revisions are the single session 2026-11-18: the bar captured intraday by the 2026-11-18 23:38 SGT attempt, now replaced by the final bar. Verify WARN, no FAIL, golden 6/6. ([ref](../../data/verification/yfinance/bars/etf_us/2026-11-29/report.md))
- `ingest success` `fred/macro/global/native` — rows 212,499, sessions 1919-01-01 → 2026-11-30 ([ref](../../data_lake/clean/fred/macro/global/native/_ingest_manifest.json))
- `verify WARN` `fred/macro/global/native` — observations 212,499, 45 series; T10Y2Y identity 0.9998; ZQ vs DFF within 0.5bp 1.0; golden 3/3 ([ref](../../data/verification/fred/macro/global/2026-11-30/report.json))
- `note` `fred/macro/global/native` — 2026-11-30 (research autopilot run 22 am, IDEA-063): added DFII10 (10y TIPS real yield, H.15 daily from 2003, lag 1d) and EXPINF10YR (Cleveland Fed model 10y expected inflation, monthly from 1982, lag 30d, conservative for a mid-month release); full re-ingest of 45 series; verify_fred WARN, no FAIL, both new series clean (no gap, staleness or range flag). Known-answer check: T10YIE = DGS10 - DFII10 within 0.011 on 5,979 of 5,979 common dates (max 0.000). EXPINF10YR is the latest model vintage, not real-time vintages (the model is re-estimated). Other WARNs are the known gaps/short-history exceptions of the 2026-11-09 sign-off. Awaiting owner sign-off; any test on them is PROVISIONAL. ([ref](../../data/verification/fred/macro/global/2026-11-30/report.md))

### 2026-11-18

- `note` `yfinance/bars/etf_us/1d` — L5.6 IBKR cross-check built (verify_etf --ibkr-crosscheck); not yet run: needs the owner's IB Gateway/TWS login. The 2026-11-16 WARN stays until it runs. ([ref](../guides/IBKR_SETUP_GUIDE.md))
- `verify FAIL` `yfinance/bars/etf_us/1d` — L5.6 IBKR cross-check: 114 symbols (40 PASS, 70 WARN, 4 FAIL); no IBKR bars 0; sample 60 + last 2y ([ref](../../data/verification/yfinance/bars/etf_us/2026-11-18/ibkr_crosscheck.json))
- `note` `yfinance/bars/etf_us/1d` — 2026-11-18 first live L5.6 run (TWS, read-only historical data): FAIL on 4 of 114 symbols, diagnosed. BIL: check artifact, return corr 0.65 on a T-bill ETF whose daily returns are near zero, while 100% of days are within 5bp; the corr rule needs a low-volatility exemption at calibration. QUAL: IBKR prices are exactly 1/4 of the lake on every day (ratio 4.0000), i.e. IBKR back-adjusts a 4-for-1 split dated after the lake last session 2026-10-23 (stale_end); lake history is consistent and returns match (corr 0.9999); the next ETF ingest must pick up the split. KIE: the +8.9% day sits on 2008-10-28 in the lake (the market-wide rally day) and on 2008-10-29 at IBKR on thin volume, plus a 0.7% gap on 2008-12-10; lake looks right. EWU: 2010-05-05 close 15.08 lake vs 15.19 IBKR (0.7%), other gaps 1997-2000. No lake error that changes research results found; 70 WARN are mostly old ex-dates missing on IBKR (53), a few close days (23), sessions absent on IBKR (9), return days (10). Awaiting owner sign-off decision. ([ref](../../data/verification/yfinance/bars/etf_us/2026-11-18/ibkr_crosscheck.md))
- `signoff WARN` `yfinance/bars/etf_us/1d` — owner sign-off 2026-11-18 ("Sign off WARN") after the first live L5.6 IBKR cross-check (114 symbols: 40 PASS, 70 WARN, 4 FAIL). The 4 FAILs are accepted as exceptions, none a lake error that changes research results: BIL (return-corr artifact on a near-zero-volatility T-bill ETF; 100% of days within 5bp), QUAL (IBKR back-adjusts a 4-for-1 split dated after the lake last QUAL session 2026-10-23; the next ETF ingest must record the split), KIE (2008-10-28 vs 2008-10-29 one-day shift at IBKR on thin volume; 0.7% on 2008-12-10), EWU (0.7% on 2010-05-05; old gaps 1997-2000). WARNs are mostly IBKR-side gaps (old ex-dates 53, sessions absent 9). Closes the "L5 IBKR cross-check pending" note on the 2026-11-16 sign-off. Follow-ups: catch the QUAL split at the next ingest; low-volatility exemption for the L5.6 return-corr rule at calibration. ([ref](../../data/verification/yfinance/bars/etf_us/2026-11-18/ibkr_crosscheck.json))
- `note` `yfinance/bars/etf_us/1d` — L5.6 thresholds calibrated on the 2026-11-18 run (IBKR's early history excluded; corr gate recent-window and vol-floored). Same cache rescored: 86 PASS / 27 WARN / 1 FAIL (QUAL: lake misses a 4:1 split after 2026-10-23). Rerun after merge for the official report. ([ref](../guides/data_verification_sop.md))

### 2026-11-17

- `signoff WARN` `fred/macro/global/native` — owner sign-off 2026-11-17 ("Sign off both") of the 2026-11-09 re-ingest, 43 series incl. new BAA10Y (Baa minus 10y Treasury, daily from 1986, lag 1d) and NCBEILQ027S (Z.1 nonfinancial corporate equities at market value, quarterly, lag 170d; latest vintage, not real-time); verify WARN with no FAIL, golden 3/3; WARNs are the known exceptions (FRED-KI-1, FRED-KI-2) plus the NCBEILQ027S annual pre-1952 gap. IDEA-017 screens on these series are no longer provisional on data. ([ref](../../data/verification/fred/macro/global/2026-11-09/report.json))
- `signoff WARN` `official/holdings/soma_treasury/native` — owner sign-off 2026-11-17 ("Sign off both") of the 2026-11-12 first ingest: 359,507 rows, 1,218 weekly as-of dates 2003-07-09 to 2026-11-04, 2,589 securities (NY Fed Markets Data API, free, live weekly source); verify WARN with no FAIL after the TIPS placeholder-zero cleaning; exceptions: 192 dates 2003-07 to 2007-03 not itemised for inflation compensation, 2 zero-par rows (2011), 6 rows with issue share above 70% or null, 4 dates in 2003 off the H.4.1 total by 0.05-0.08%; H.4.1 median gap 0.00001%, golden 3/3, API WAM 60/60. Availability stamp (next federal business day 17:00 ET) applies today's practice to all history. ([ref](../../data/verification/official/holdings/soma_treasury/2026-11-12/report.json))

### 2026-11-16

- `ingest success` `eia/futures_chain/nymex_energy_nearby/1d` — rows 121,719, sessions 1980-01-02 → 2024-04-05 ([ref](../../data_lake/clean/eia/futures_chain/nymex_energy_nearby/1d/_ingest_manifest.json))
- `verify WARN` `eia/futures_chain/nymex_energy_nearby/1d` — rows 121,719 in 16 series; known answers 5/5 ([ref](../../data/verification/eia/futures_chain/nymex_energy_nearby/1d/2026-11-16/report.json))
- `note` `eia/futures_chain/nymex_energy_nearby/1d` — 2026-11-16 (research autopilot run 17 pm, data goal for IDEA-060): first ingest of the EIA history of NYMEX energy futures settlements (free, keyless; crude, heating oil, RBOB, natural gas; contracts 1-4): 121,719 rows in 16 series, 1980-01-02 to 2024-04-05. Verification WARN, no FAIL, thresholds as fixed on 2026-11-15 before any ingest: known answers 5/5; against the signed CME chain 2010-06 to 2024-04 crude contract 1 within a cent on 99.94% of 3,466 sessions, the other crude and natural-gas series 100%; 16-24 EIA dates per series not in the chain, 21-28 chain sessions missing at EIA; 316 gaps over five days (261 in heating oil), 24 daily moves above 25%. Heating oil and RBOB have no second source. FROZEN source: EIA stopped publishing on 2024-04-05 (history only). Availability stamp is the settlement's (18:00 New York), not the EIA file's. Awaiting owner sign-off. ([ref](../../data/verification/eia/futures_chain/nymex_energy_nearby/1d/2026-11-16/report.md))
- `signoff WARN` `eia/futures_chain/nymex_energy_nearby/1d` — owner sign-off 2026-11-16 ("EIA 可以签收了") of the 2026-11-16 first ingest: 16 series (crude, heating oil, RBOB, natural gas; contracts 1-4), 121,719 rows, 1980-01-02 to 2024-04-05; verify WARN with no FAIL, known answers 5/5, CME-chain overlap 99.94-100%. Frozen at 2024-04-05 (DX27): history only, no update path; heating oil and RBOB have no second source. ([ref](../../data/verification/eia/futures_chain/nymex_energy_nearby/1d/2026-11-16/report.json))
- `ingest success` `yfinance/bars/etf_us/1d` — rows 614,688, sessions 1993-01-29 → 2026-11-13 ([ref](../../data_lake/clean/yfinance/bars/etf_us/1d/_ingest_manifest.json))
- `ingest success` `yfinance/corporate_actions/etf_us/1d` — rows 9,153 (dividends, capital gains, splits; 66 symbols) ([ref](../../data_lake/clean/yfinance/bars/etf_us/1d/_ingest_manifest.json))
- `verify WARN` `yfinance/bars/etf_us/1d` — sessions 614,688, 114 symbols; symbols with FAIL 0; golden 6/6; IBKR cross-check pending ([ref](../../data/verification/yfinance/bars/etf_us/2026-11-16/report.json))
- `note` `yfinance/bars/etf_us/1d` — 2026-11-16 (UP-5, DX38): 66 theme-pool ETFs ingested (--symbols run; the other 48 carried over, 114 in the manifest) and verified: WARN, no FAIL, golden 6/6. New symbols: 0 revisions, 0 deleted sessions, first session = inception for all; WARNs are stale-close runs (18 symbols, 5-11 sessions), 8 single big moves on known market dates (2008-10-13, 2008-11-21, 2020-03-09, 2020-03-12, 2022-03-16) and 1 total-return gap on an event day (EWI 2000-12-20). KSA has 60 zero-volume sessions before 2017-05 (masked, ETF-KI-1). The 48 carried-over symbols WARN stale_end (last refreshed 2026-10-23 / 2026-11-06) until the next full ingest. Owner sign-off pending. ([ref](../../data/verification/yfinance/bars/etf_us/2026-11-16/report.md))
- `signoff WARN` `yfinance/bars/etf_us/1d` — owner sign-off 2026-11-16 (answer: Sign off WARN) of the 66 theme-pool ETFs added under DX38 / UP-5: no FAIL, golden 6/6; WARNs noted (stale-close runs in 18 symbols, 8 big moves on known market dates, 1 TR gap on an event day, KSA zero-volume sessions before 2017-05, masked). Dataset WARN unchanged: L5 IBKR cross-check pending; the 48 earlier symbols as signed off before (stale_end until the next full ingest). ([ref](../../data/verification/yfinance/bars/etf_us/2026-11-16/report.json))

### 2026-11-11

- `ingest success` `official/holdings/soma_treasury/native` — rows 359,507, sessions 2003-07-09 → 2026-11-04 ([ref](../../data_lake/clean/official/holdings/soma_treasury/native/_ingest_manifest.json))
- `verify FAIL` `official/holdings/soma_treasury/native` — holdings rows 359,507 on 1,218 dates; golden 3/3 ([ref](../../data/verification/official/holdings/soma_treasury/2026-11-12/report.json))
- `ingest success` `official/holdings/soma_treasury/native` — rows 359,507, sessions 2003-07-09 → 2026-11-04 ([ref](../../data_lake/clean/official/holdings/soma_treasury/native/_ingest_manifest.json))
- `verify WARN` `official/holdings/soma_treasury/native` — holdings rows 359,507 on 1,218 dates; golden 3/3 ([ref](../../data/verification/official/holdings/soma_treasury/2026-11-12/report.json))
- `note` `official/holdings/soma_treasury/native` — 2026-11-12 (research autopilot run 10, data goal for IDEA-030): first ingest of NY Fed SOMA Treasury holdings (Markets Data API, free, keyless): 359,507 rows, 1,218 weekly as-of dates 2003-07-09 to 2026-11-04, 2,589 securities, plus the weekly summary by type. First verification FAILED the inflation-compensation identity on 192 dates (2003-07-09 to 2007-03-07): the API sends a placeholder 0 on every TIPS row there while its summary reports the true total. Cleaning now nulls those placeholders (verifier thresholds unchanged); re-verification WARN, no FAIL: 192 dates not itemised, 2 zero-par rows (2011), 6 rows with issue share above 70% or null, 4 dates in 2003 off the H.4.1 total by 0.05-0.08%. H.4.1 second source: median gap 0.00001%, golden 3/3, API WAM 60/60. Availability stamp (next federal business day 17:00 ET) is today's practice applied to all history. Awaiting owner sign-off; live source (weekly, free). ([ref](../../data/verification/official/holdings/soma_treasury/2026-11-12/report.md))

### 2026-11-09

- `ingest success` `fred/macro/global/native` — rows 205,708, sessions 1919-01-01 → 2026-11-09 ([ref](../../data_lake/clean/fred/macro/global/native/_ingest_manifest.json))
- `verify WARN` `fred/macro/global/native` — observations 205,708, 43 series; T10Y2Y identity 0.9998; ZQ vs DFF within 0.5bp 1.0; golden 3/3 ([ref](../../data/verification/fred/macro/global/2026-11-09/report.json))
- `note` `fred/macro/global/native` — 2026-11-09 (research autopilot, IDEA-017): added BAA10Y (Moody's Baa minus 10y Treasury, daily from 1986, lag 1d) and NCBEILQ027S (Z.1 nonfinancial corporate equities at market value, quarterly, lag 170d); full re-ingest 43 series; verify_fred WARN, no FAIL; BAA10Y clean, NCBEILQ027S gap WARN only on the annual pre-1952 history. Z.1 values are the latest vintage, not real-time vintages. Awaiting owner sign-off; quick screens on them are PROVISIONAL. ([ref](../../data/verification/fred/macro/global/2026-11-09/report.md))

### 2026-11-07

- `ingest success` `yfinance/bars/etf_us/1d` — rows 260,358, sessions 1993-01-29 → 2026-11-06 ([ref](../../data_lake/clean/yfinance/bars/etf_us/1d/_ingest_manifest.json))
- `ingest success` `yfinance/corporate_actions/etf_us/1d` — rows 4,321 (dividends, capital gains, splits; 11 symbols) ([ref](../../data_lake/clean/yfinance/bars/etf_us/1d/_ingest_manifest.json))
- `verify WARN` `yfinance/bars/etf_us/1d` — sessions 260,358, 48 symbols; symbols with FAIL 0; golden 6/6; IBKR cross-check pending ([ref](../../data/verification/yfinance/bars/etf_us/2026-11-07/report.json))
- `signoff WARN` `yfinance/bars/etf_us/1d` — owner sign-off 2026-11-07 ("签核，开始重跑") of the 11 sector SPDRs added for the re-test of the June reviews (XLB XLC XLE XLF XLI XLK XLP XLRE XLU XLV XLY: no FAIL, no WARN; golden 6/6). Dataset WARN unchanged: L5 IBKR cross-check pending; the other 37 symbols as signed off 2026-10-24. ([ref](../../data/verification/yfinance/bars/etf_us/2026-11-07/report.json))
- `resolve` `yfinance/bars/etf_us/1d` **ETF-KI-1** — 2026-11-07: fixed — a --symbols ingest now carries every other symbol of the last good manifest over (with its original snapshot); the 11-symbol sector ingest kept all 48 symbols in the manifest and verify_etf walked them all

### 2026-11-06

- `signoff WARN` `fred/macro/global/native` — owner sign-off 2026-11-06 of the 2026-11-06 re-ingest, 41 series incl. new WRESBAL (H.4.1 reserves, lag 2d) and TLAACBW027SBOG (H.8 bank assets, lag 10d; latest vintage, not real-time); verify WARN with no failures; WARNs are the known exceptions (FRED-KI-1 short OAS history, FRED-KI-2 shutdown gaps, DEXJPUS/RRPONTSYD gaps) ([ref](../../data/verification/fred/macro/global/2026-11-06/report.json))

### 2026-11-05

- `ingest success` `fred/macro/global/native` — rows 195,154, sessions 1919-01-01 → 2026-11-05 ([ref](../../data_lake/clean/fred/macro/global/native/_ingest_manifest.json))
- `verify WARN` `fred/macro/global/native` — observations 195,154, 41 series; T10Y2Y identity 0.9998; ZQ vs DFF within 0.5bp 1.0; golden 3/3 ([ref](../../data/verification/fred/macro/global/2026-11-06/report.json))
- `note` `fred/macro/global/native` — 2026-11-06 (research autopilot, IDEA-016): added WRESBAL (H.4.1 reserve balances, lag 2d) and TLAACBW027SBOG (H.8 all commercial banks total assets, lag 10d); full re-ingest 41 series; verify_fred WARN, no FAIL; both new series clean (no gap/stale/short-history WARN). H.8 values are the latest vintage, not real-time vintages. Awaiting owner sign-off; quick screens on them are PROVISIONAL. ([ref](../../data/verification/fred/macro/global/2026-11-06/report.md))

### 2026-11-04

- `signoff WARN` `official/auctions/us_treasury/native` — owner sign-off 2026-11-04 of the first ingest (SCREEN-005, PR #91): 11,154 auctions; exception VA-008 (R_20090126_1 bidder split off by $10mn); SOMA and bidder breakdown only from 2008-04-07 ([ref](../../data/verification/official/auctions/us_treasury/2026-11-04/report.json))
- `signoff WARN` `fred/macro/global/native` — owner sign-off 2026-11-04 incl. the 7 new H.4.1 maturity series (2-day lag), 39 series; verify WARN with no failures; same exceptions as 2026-10-24 ([ref](../../data/verification/fred/macro/global/2026-11-04/report.json))
- `note` `yfinance/bars/etf_us/1d` — ETF-KI-1 still open and now blocks formal reviews: QC extreme_returns fails any review that holds CPER (two zero-volume prints, 2014-12-04 and 2015-02-02). WP-5.1 ran rp_trend_book_v1 with --force (verdict FORCED, reason recorded). Measured impact: CPER mean weight 0.3%, Sharpe 1.006 vs 1.008 with zero-volume closes carried forward. Needs the WP-1.1b admission or zero-volume masking fix. ([ref](../../alpha_research/research/strategies/rp_trend_book_2026-11-04/results.md))

### 2026-11-03

- `signoff WARN` `official/events/us_macro/native` — signed off ([ref](../../data/verification/official/events/us_macro/2026-11-01/report.json))
- `ingest success` `official/auctions/us_treasury/native` — rows 11,154, sessions 1979-10-31 → 2026-10-22 ([ref](../../data_lake/clean/official/auctions/us_treasury/native/_ingest_manifest.json))
- `ingest success` `fred/macro/global/native` — rows 191,069, sessions 1919-01-01 → 2026-11-03 ([ref](../../data_lake/clean/fred/macro/global/native/_ingest_manifest.json))
- `verify WARN` `official/auctions/us_treasury/native` — auctions 11,154; golden 7/7 ([ref](../../data/verification/official/auctions/us_treasury/2026-11-04/report.json))
- `verify WARN` `fred/macro/global/native` — observations 191,069, 39 series; T10Y2Y identity 0.9998; ZQ vs DFF within 0.5bp 1.0; golden 3/3 ([ref](../../data/verification/fred/macro/global/2026-11-04/report.json))
- `vendor` `official/auctions/us_treasury/native` **VA-008** — Treasury results press release R_20090126_1 (13-week bill 912795L66, auction 2009-01-26) does not add up: primary dealer + direct + indirect accepted = $26,385,980,500 but total competitive is printed $26,395,980,500 ($10mn). Fiscal Data reproduces the release as published; total-accepted identity and SOMA are intact. ([ref](../../data/verification/official/auctions/us_treasury/2026-11-04/report.json))
- `note` `official/auctions/us_treasury/native` — First ingest (IDEA-005, SCREEN-005): 11,154 auctions 1979-10-31..2026-10-22 from Treasury Fiscal Data auctions_query. Verify WARN, no FAIL: golden 7/7 against results press-release PDFs, TreasuryDirect second source 120 auctions / 336 values / 0 mismatches, 2008+ accounting identities exact. Limitation: SOMA and bidder breakdown only from 2008-04-07; before that total_accepted includes Fed/foreign add-ons, use offering_amt. 12 $25mn small-value contingency-test auctions kept (2016-2025). Awaiting owner sign-off. ([ref](../../data/verification/official/auctions/us_treasury/2026-11-04/report.json))
- `note` `fred/macro/global/native` — Added H.4.1 Treasuries held outright by remaining maturity (TREAST, TREAS15, TREAS1590, TREAS911Y, TREAS1T5, TREAS5T10, TREAS10Y; weekly from 2002-12-18, 2-day PIT lag) for IDEA-005. Full re-ingest, 39 series; verify WARN with no FAIL; new L5 check: six buckets sum to TREAST within $5mn on 1,246/1,246 weeks (max $2mn). Awaiting owner sign-off. ([ref](../../data/verification/fred/macro/global/2026-11-04/report.json))

### 2026-11-01

- `ingest success` `features/futures/range_vol/cme/1d` — feature build: rows 56,354, 15 roots, 2010-06-08 → 2026-10-23 ([ref](../../data_lake/features/futures/range_vol/cme/1d/_build_manifest.json))
- `issue` `features/futures/range_vol/cme/1d` **RANGE-KI-1** — Held contract has no 1-minute bars on some sessions: the bars cover the three nearest expiries (c.0-c.2) and serial months can sit in front of the held active month (FUT-KI-4). Sessions without bars: GC 876, HG 1040, SI 1101, ZS 404, SR3 1235, ZQ 139, SDA 253 (others 0-7). Those rows are NaN. ZQ, SR3 and SDA are also too thin in the day session (under 60 traded minutes on most sessions).
- `note` `features/futures/range_vol/cme/1d` — Sanity check (WP-1.4), sessions 2010-06-08 to 2026-10-23: ES Yang-Zhang 21d vs trailing close-to-close vol: correlation 0.969, median ratio 1.015; vs ATM IV30 0.839. Median overnight variance share ES 36%, CL 43%, ZN 33%. Largest gaps fall on known events: ES 2020-03-18/16/09 (-7.6%/-7.3%/-7.3%), CL 2020-03-09 (-27%) and 2020-04-21 (-31%), ZN 2016-06-24 (+1.6%). Traded day-session minutes match the windows: ES 390, CL 330, ZN 400. Derived dataset: the research facade gates it on the bars and the settle chain, so it has no sign-off of its own.
- `ingest success` `official/events/us_macro/native` — rows 885 ([ref](../../data_lake/clean/official/events/us_macro/native/_ingest_manifest.json))
- `verify WARN` `official/events/us_macro/native` — events 885; golden 13/13 ([ref](../../data/verification/official/events/us_macro/2026-11-01/report.json))
- `ingest success` `gdelt/news/gkg_finance/native` — rows 6,436, sessions 2026-10-31 → 2026-10-31 ([ref](../../data_lake/clean/gdelt/news/gkg_finance/native/_manifests/2026-10-31.json))
- `note` `gdelt/news/gkg_finance/native` — Source chosen after a survey of GDELT and free news-API tiers: GDELT GKG 15-minute files (no key, no quota). DOC API returned 429 on every call. Forward archive only, keyed by receipt time; first day 2026-10-31. No sign-off on purpose: facade reads stay refused until history accrues (D17). Daily launchd job awaits install from the main checkout after merge. ([ref](history/2026-11-01_news_source_survey.md))
- `note` `official/events/us_macro/native` — Sources: Federal Reserve calendar pages for FOMC (FRED release 101 is dated almost daily, unusable) and FRED release calendar for CPI and NFP, headline dates only: FRED also lists CPI seasonal-factor revisions and NFP corrections. Rows 885 to the published schedule, 323 CPI, 323 NFP, 239 FOMC. Verification WARN: the three NFP outside_window dates are the real shutdown-delayed releases (2013-10-22, 2025-11-20, 2025-12-16). Awaiting owner sign-off. ([ref](../../data/verification/official/events/us_macro/2026-11-01/report.json))

### 2026-10-28

- `signoff WARN` `databento/futures_chain/cme/1d` — owner sign-off 2026-10-28 of the final CME top-up (DATA-1, PR #74), sessions to 2026-10-23; findings identical to the 2026-10-01 run (ZQ identity 107/107, golden 0 failures); history unchanged ([ref](../../data/verification/databento/futures_chain/cme/2026-10-26/report.json))
- `signoff WARN` `databento/bars/cme_futures/1m` — owner sign-off 2026-10-28 of the final CME top-up (DATA-1, PR #74); findings identical to the 2026-10-13 run; VA-007 doubled-volume days fixed by the vendor; BARS-KI-1 (trade date 2026-10-26 partial) open ([ref](../../data/verification/databento/bars/cme_futures/2026-10-27/report.json))
- `signoff WARN` `databento/options_chain/cme_e1a/1d` — owner sign-off 2026-10-28 of the final CME top-up (DATA-1, PR #74); findings identical to the 2026-10-01 run ([ref](../../data/verification/databento/options_chain/cme/2026-10-27/report.json))
- `signoff WARN` `databento/options_chain/cme_e1b/1d` — owner sign-off 2026-10-28 of the final CME top-up (DATA-1, PR #74); findings identical to the 2026-10-01 run ([ref](../../data/verification/databento/options_chain/cme/2026-10-27/report.json))
- `signoff WARN` `databento/options_chain/cme_e1c/1d` — owner sign-off 2026-10-28 of the final CME top-up (DATA-1, PR #74); findings identical to the 2026-10-01 run ([ref](../../data/verification/databento/options_chain/cme/2026-10-27/report.json))
- `signoff WARN` `databento/options_chain/cme_e1d/1d` — owner sign-off 2026-10-28 of the final CME top-up (DATA-1, PR #74); findings identical to the 2026-10-01 run ([ref](../../data/verification/databento/options_chain/cme/2026-10-27/report.json))
- `signoff WARN` `databento/options_chain/cme_e2a/1d` — owner sign-off 2026-10-28 of the final CME top-up (DATA-1, PR #74); findings identical to the 2026-10-01 run ([ref](../../data/verification/databento/options_chain/cme/2026-10-27/report.json))
- `signoff WARN` `databento/options_chain/cme_e2b/1d` — owner sign-off 2026-10-28 of the final CME top-up (DATA-1, PR #74); findings identical to the 2026-10-01 run ([ref](../../data/verification/databento/options_chain/cme/2026-10-27/report.json))
- `signoff WARN` `databento/options_chain/cme_e2c/1d` — owner sign-off 2026-10-28 of the final CME top-up (DATA-1, PR #74); findings identical to the 2026-10-01 run ([ref](../../data/verification/databento/options_chain/cme/2026-10-27/report.json))
- `signoff WARN` `databento/options_chain/cme_e2d/1d` — owner sign-off 2026-10-28 of the final CME top-up (DATA-1, PR #74); findings identical to the 2026-10-01 run ([ref](../../data/verification/databento/options_chain/cme/2026-10-27/report.json))
- `signoff WARN` `databento/options_chain/cme_e3a/1d` — owner sign-off 2026-10-28 of the final CME top-up (DATA-1, PR #74); findings identical to the 2026-10-01 run ([ref](../../data/verification/databento/options_chain/cme/2026-10-27/report.json))
- `signoff WARN` `databento/options_chain/cme_e3b/1d` — owner sign-off 2026-10-28 of the final CME top-up (DATA-1, PR #74); findings identical to the 2026-10-01 run ([ref](../../data/verification/databento/options_chain/cme/2026-10-27/report.json))
- `signoff WARN` `databento/options_chain/cme_e3c/1d` — owner sign-off 2026-10-28 of the final CME top-up (DATA-1, PR #74); findings identical to the 2026-10-01 run ([ref](../../data/verification/databento/options_chain/cme/2026-10-27/report.json))
- `signoff WARN` `databento/options_chain/cme_e3d/1d` — owner sign-off 2026-10-28 of the final CME top-up (DATA-1, PR #74); findings identical to the 2026-10-01 run ([ref](../../data/verification/databento/options_chain/cme/2026-10-27/report.json))
- `signoff WARN` `databento/options_chain/cme_e4a/1d` — owner sign-off 2026-10-28 of the final CME top-up (DATA-1, PR #74); findings identical to the 2026-10-01 run ([ref](../../data/verification/databento/options_chain/cme/2026-10-27/report.json))
- `signoff WARN` `databento/options_chain/cme_e4b/1d` — owner sign-off 2026-10-28 of the final CME top-up (DATA-1, PR #74); findings identical to the 2026-10-01 run ([ref](../../data/verification/databento/options_chain/cme/2026-10-27/report.json))
- `signoff WARN` `databento/options_chain/cme_e4c/1d` — owner sign-off 2026-10-28 of the final CME top-up (DATA-1, PR #74); findings identical to the 2026-10-01 run. Exception unchanged: E4CV5 C10100 2025-09-19 final conflict (0.05 vs 0.00, far OTM) kept at 0.00 ([ref](../../data/verification/databento/options_chain/cme/2026-10-27/report.json))
- `signoff WARN` `databento/options_chain/cme_e4d/1d` — owner sign-off 2026-10-28 of the final CME top-up (DATA-1, PR #74); findings identical to the 2026-10-01 run ([ref](../../data/verification/databento/options_chain/cme/2026-10-27/report.json))
- `signoff WARN` `databento/options_chain/cme_e5a/1d` — owner sign-off 2026-10-28 of the final CME top-up (DATA-1, PR #74); findings identical to the 2026-10-01 run ([ref](../../data/verification/databento/options_chain/cme/2026-10-27/report.json))
- `signoff WARN` `databento/options_chain/cme_e5b/1d` — owner sign-off 2026-10-28 of the final CME top-up (DATA-1, PR #74); findings identical to the 2026-10-01 run ([ref](../../data/verification/databento/options_chain/cme/2026-10-27/report.json))
- `signoff WARN` `databento/options_chain/cme_e5c/1d` — owner sign-off 2026-10-28 of the final CME top-up (DATA-1, PR #74); findings identical to the 2026-10-01 run ([ref](../../data/verification/databento/options_chain/cme/2026-10-27/report.json))
- `signoff WARN` `databento/options_chain/cme_e5d/1d` — owner sign-off 2026-10-28 of the final CME top-up (DATA-1, PR #74); findings identical to the 2026-10-01 run ([ref](../../data/verification/databento/options_chain/cme/2026-10-27/report.json))
- `signoff WARN` `databento/options_chain/cme_es/1d` — owner sign-off 2026-10-28 of the final CME top-up (DATA-1, PR #74); findings identical to the 2026-10-01 run ([ref](../../data/verification/databento/options_chain/cme/2026-10-27/report.json))
- `signoff WARN` `databento/options_chain/cme_ew/1d` — owner sign-off 2026-10-28 of the final CME top-up (DATA-1, PR #74); findings identical to the 2026-10-01 run ([ref](../../data/verification/databento/options_chain/cme/2026-10-27/report.json))
- `signoff WARN` `databento/options_chain/cme_ew1/1d` — owner sign-off 2026-10-28 of the final CME top-up (DATA-1, PR #74); findings identical to the 2026-10-01 run ([ref](../../data/verification/databento/options_chain/cme/2026-10-27/report.json))
- `signoff WARN` `databento/options_chain/cme_ew2/1d` — owner sign-off 2026-10-28 of the final CME top-up (DATA-1, PR #74); findings identical to the 2026-10-01 run ([ref](../../data/verification/databento/options_chain/cme/2026-10-27/report.json))
- `signoff WARN` `databento/options_chain/cme_ew3/1d` — owner sign-off 2026-10-28 of the final CME top-up (DATA-1, PR #74); findings identical to the 2026-10-01 run ([ref](../../data/verification/databento/options_chain/cme/2026-10-27/report.json))
- `signoff WARN` `databento/options_chain/cme_ew4/1d` — owner sign-off 2026-10-28 of the final CME top-up (DATA-1, PR #74); findings identical to the 2026-10-01 run ([ref](../../data/verification/databento/options_chain/cme/2026-10-27/report.json))

### 2026-10-27

- `note` `databento/futures_chain/cme/1d` — Top-up before the CME plan lapsed (owner, 2026-10-26; decision DX5): full re-pull 2010-06-06 → 2026-10-26 (jobs GLBX-20261026-86PPA5ESFG / -VWKTDFBBDJ), 20 new sessions 2026-09-28 → 2026-10-23. Diff against the old version rebuilt from its kept raw files: all 260,259 earlier rows identical (raw_symbol, settle, OI, volume); the only change is the 71 rows of 2026-09-25 gaining settle_final (late finals). Anomaly counts reproduce exactly on the old raw with current code; inferred_session 566,096 → 564,536 comes from vendor re-processing of the legacy feed (rows unchanged). New vendor-degraded dates 2022-11-06 (Sun) and 2026-10-24 (Sat), no sessions. The 7 non-final rows in the new sessions are all last-trading-day rows, never final in history since 2016. ([ref](../../data/verification/databento/futures_chain/cme/2026-10-26/report.json))
- `note` `databento/options_chain/cme_es/1d` — Top-up of all 26 ES-family option parents (owner, 2026-10-26; DX5): per parent the old job's last month (flagged last_month_may_lack_late_records; 2026-09 for 23 parents, E5A 2026-07, E5C 2026-08) was moved to raw/.../_superseded/2026-10-26-topup/ and rebuilt from new jobs ending 2026-10-26, with October written new; months before stay from the 2026-09-29 jobs. Each clean _ingest_manifest.json now describes the top-up run only — the full-history manifests are kept under raw/.../_manifests/. Diff of every rebuilt month vs the moved copy up to 2026-09-25: no missing or extra rows, no settle / OI / volume / strike / expiry change; settle_final changed only on 2026-09-25, all False → True (late finals). Record counts match each job exactly.
- `vendor` `databento/bars/cme_futures/1m` **VA-007** — Doubled 1-minute bar volume on four UTC days (2011-05-09, 2011-11-28, 2013-05-07, 2013-06-04): every bar's volume was exactly 2x in the 2026-10-02 job; re-published correctly in the 2026-10-26 job (OHLC unchanged). 190/196 month files byte-identical; 2011-12 changed hash with no field change. ([ref](vendor_anomalies.md))
- `issue` `databento/bars/cme_futures/1m` **BARS-KI-1** — Last trade date 2026-10-26 is partial: the job ends 2026-10-26 00:00 UTC, so it holds only the first Sunday-evening Globex bars of the Monday session (grains/SDA end 2026-10-23). The lake's final complete trade date is 2026-10-23.
- `note` `databento/futures_chain/cme/1d` — CME data frozen: the owner let the Databento CME plan lapse after this top-up (DX5, 2026-10-26). Futures settles, the 26 ES option chains and 1-minute bars end at the 2026-10-23 session; no further GLBX.MDP3 pulls until DX5 is revisited.
- `verify PASS` `databento/options_chain/cme_e1a/1d` — rows 1,061,368; no-arb violation rate 0.00%; lower-bound 0.00%; parity median 0.029 bp vs futures ([ref](../../data/verification/databento/options_chain/cme/2026-10-27/report.json))
- `verify PASS` `databento/options_chain/cme_e1b/1d` — rows 578,502; no-arb violation rate 0.00%; lower-bound 0.00%; parity median 0.018 bp vs futures ([ref](../../data/verification/databento/options_chain/cme/2026-10-27/report.json))
- `verify PASS` `databento/options_chain/cme_e1c/1d` — rows 1,146,912; no-arb violation rate 0.00%; lower-bound 0.02%; parity median 0.027 bp vs futures ([ref](../../data/verification/databento/options_chain/cme/2026-10-27/report.json))
- `verify PASS` `databento/options_chain/cme_e1d/1d` — rows 575,388; no-arb violation rate 0.00%; lower-bound 0.00%; parity median 0.019 bp vs futures ([ref](../../data/verification/databento/options_chain/cme/2026-10-27/report.json))
- `verify PASS` `databento/options_chain/cme_e2a/1d` — rows 1,165,838; no-arb violation rate 0.00%; lower-bound 0.00%; parity median 0.026 bp vs futures ([ref](../../data/verification/databento/options_chain/cme/2026-10-27/report.json))
- `verify PASS` `databento/options_chain/cme_e2b/1d` — rows 571,932; no-arb violation rate 0.00%; lower-bound 0.00%; parity median 0.018 bp vs futures ([ref](../../data/verification/databento/options_chain/cme/2026-10-27/report.json))
- `verify PASS` `databento/options_chain/cme_e2c/1d` — rows 1,159,777; no-arb violation rate 0.00%; lower-bound 0.02%; parity median 0.028 bp vs futures ([ref](../../data/verification/databento/options_chain/cme/2026-10-27/report.json))
- `verify PASS` `databento/options_chain/cme_e2d/1d` — rows 587,726; no-arb violation rate 0.00%; lower-bound 0.00%; parity median 0.019 bp vs futures ([ref](../../data/verification/databento/options_chain/cme/2026-10-27/report.json))
- `verify PASS` `databento/options_chain/cme_e3a/1d` — rows 1,014,320; no-arb violation rate 0.00%; lower-bound 0.01%; parity median 0.029 bp vs futures ([ref](../../data/verification/databento/options_chain/cme/2026-10-27/report.json))
- `verify PASS` `databento/options_chain/cme_e3b/1d` — rows 575,022; no-arb violation rate 0.00%; lower-bound 0.00%; parity median 0.018 bp vs futures ([ref](../../data/verification/databento/options_chain/cme/2026-10-27/report.json))
- `verify PASS` `databento/options_chain/cme_e3c/1d` — rows 1,135,807; no-arb violation rate 0.00%; lower-bound 0.03%; parity median 0.028 bp vs futures ([ref](../../data/verification/databento/options_chain/cme/2026-10-27/report.json))
- `verify PASS` `databento/options_chain/cme_e3d/1d` — rows 770,884; no-arb violation rate 0.00%; lower-bound 0.00%; parity median 0.018 bp vs futures ([ref](../../data/verification/databento/options_chain/cme/2026-10-27/report.json))
- `verify PASS` `databento/options_chain/cme_e4a/1d` — rows 1,077,014; no-arb violation rate 0.00%; lower-bound 0.01%; parity median 0.028 bp vs futures ([ref](../../data/verification/databento/options_chain/cme/2026-10-27/report.json))
- `verify PASS` `databento/options_chain/cme_e4b/1d` — rows 554,764; no-arb violation rate 0.00%; lower-bound 0.00%; parity median 0.018 bp vs futures ([ref](../../data/verification/databento/options_chain/cme/2026-10-27/report.json))
- `verify FAIL` `databento/options_chain/cme_e4c/1d` — rows 1,131,850; no-arb violation rate 0.00%; lower-bound 0.03%; parity median 0.028 bp vs futures ([ref](../../data/verification/databento/options_chain/cme/2026-10-27/report.json))
- `verify PASS` `databento/options_chain/cme_e4d/1d` — rows 524,970; no-arb violation rate 0.00%; lower-bound 0.00%; parity median 0.017 bp vs futures ([ref](../../data/verification/databento/options_chain/cme/2026-10-27/report.json))
- `verify PASS` `databento/options_chain/cme_e5a/1d` — rows 239,628; no-arb violation rate 0.00%; lower-bound 0.00%; parity median 0.026 bp vs futures ([ref](../../data/verification/databento/options_chain/cme/2026-10-27/report.json))
- `verify PASS` `databento/options_chain/cme_e5b/1d` — rows 109,598; no-arb violation rate 0.01%; lower-bound 0.00%; parity median 0.018 bp vs futures ([ref](../../data/verification/databento/options_chain/cme/2026-10-27/report.json))
- `verify PASS` `databento/options_chain/cme_e5c/1d` — rows 239,012; no-arb violation rate 0.00%; lower-bound 0.00%; parity median 0.026 bp vs futures ([ref](../../data/verification/databento/options_chain/cme/2026-10-27/report.json))
- `verify PASS` `databento/options_chain/cme_e5d/1d` — rows 129,860; no-arb violation rate 0.00%; lower-bound 0.00%; parity median 0.018 bp vs futures ([ref](../../data/verification/databento/options_chain/cme/2026-10-27/report.json))
- `verify PASS` `databento/options_chain/cme_es/1d` — rows 9,328,116; no-arb violation rate 0.03%; lower-bound 0.00%; parity median 0.082 bp vs futures ([ref](../../data/verification/databento/options_chain/cme/2026-10-27/report.json))
- `verify PASS` `databento/options_chain/cme_ew/1d` — rows 11,161,079; no-arb violation rate 0.01%; lower-bound 0.01%; parity median 0.11 bp vs futures ([ref](../../data/verification/databento/options_chain/cme/2026-10-27/report.json))
- `verify PASS` `databento/options_chain/cme_ew1/1d` — rows 2,505,852; no-arb violation rate 0.00%; lower-bound 0.03%; parity median 0.068 bp vs futures ([ref](../../data/verification/databento/options_chain/cme/2026-10-27/report.json))
- `verify PASS` `databento/options_chain/cme_ew2/1d` — rows 2,446,198; no-arb violation rate 0.00%; lower-bound 0.04%; parity median 0.062 bp vs futures ([ref](../../data/verification/databento/options_chain/cme/2026-10-27/report.json))
- `verify PASS` `databento/options_chain/cme_ew3/1d` — rows 7,200,049; no-arb violation rate 0.00%; lower-bound 0.01%; parity median 0.05 bp vs futures ([ref](../../data/verification/databento/options_chain/cme/2026-10-27/report.json))
- `verify PASS` `databento/options_chain/cme_ew4/1d` — rows 2,432,682; no-arb violation rate 0.00%; lower-bound 0.02%; parity median 0.064 bp vs futures ([ref](../../data/verification/databento/options_chain/cme/2026-10-27/report.json))

### 2026-10-26

- `ingest success` `databento/options_chain/cme_e1b/1d` — rows 20,626, sessions 2026-09 → 2026-10 ([ref](../../data_lake/clean/databento/options_chain/cme_e1b/1d/_ingest_manifest.json))
- `ingest success` `databento/options_chain/cme_e1a/1d` — rows 19,754, sessions 2026-09 → 2026-10 ([ref](../../data_lake/clean/databento/options_chain/cme_e1a/1d/_ingest_manifest.json))
- `ingest success` `databento/options_chain/cme_e1c/1d` — rows 22,656, sessions 2026-09 → 2026-10 ([ref](../../data_lake/clean/databento/options_chain/cme_e1c/1d/_ingest_manifest.json))
- `ingest success` `databento/options_chain/cme_e1d/1d` — rows 21,430, sessions 2026-09 → 2026-10 ([ref](../../data_lake/clean/databento/options_chain/cme_e1d/1d/_ingest_manifest.json))
- `ingest success` `databento/options_chain/cme_e2a/1d` — rows 23,688, sessions 2026-09 → 2026-10 ([ref](../../data_lake/clean/databento/options_chain/cme_e2a/1d/_ingest_manifest.json))
- `ingest success` `databento/options_chain/cme_e2b/1d` — rows 21,692, sessions 2026-09 → 2026-10 ([ref](../../data_lake/clean/databento/options_chain/cme_e2b/1d/_ingest_manifest.json))
- `ingest success` `databento/options_chain/cme_e2c/1d` — rows 23,086, sessions 2026-09 → 2026-10 ([ref](../../data_lake/clean/databento/options_chain/cme_e2c/1d/_ingest_manifest.json))
- `ingest success` `databento/options_chain/cme_e2d/1d` — rows 21,962, sessions 2026-09 → 2026-10 ([ref](../../data_lake/clean/databento/options_chain/cme_e2d/1d/_ingest_manifest.json))
- `ingest success` `databento/options_chain/cme_e3a/1d` — rows 24,100, sessions 2026-09 → 2026-10 ([ref](../../data_lake/clean/databento/options_chain/cme_e3a/1d/_ingest_manifest.json))
- `ingest success` `databento/options_chain/cme_e3b/1d` — rows 22,258, sessions 2026-09 → 2026-10 ([ref](../../data_lake/clean/databento/options_chain/cme_e3b/1d/_ingest_manifest.json))
- `ingest success` `databento/options_chain/cme_e3c/1d` — rows 23,342, sessions 2026-09 → 2026-10 ([ref](../../data_lake/clean/databento/options_chain/cme_e3c/1d/_ingest_manifest.json))
- `ingest success` `databento/options_chain/cme_e3d/1d` — rows 23,000, sessions 2026-09 → 2026-10 ([ref](../../data_lake/clean/databento/options_chain/cme_e3d/1d/_ingest_manifest.json))
- `ingest success` `databento/options_chain/cme_e4a/1d` — rows 23,218, sessions 2026-09 → 2026-10 ([ref](../../data_lake/clean/databento/options_chain/cme_e4a/1d/_ingest_manifest.json))
- `ingest success` `databento/options_chain/cme_e4b/1d` — rows 21,372, sessions 2026-09 → 2026-10 ([ref](../../data_lake/clean/databento/options_chain/cme_e4b/1d/_ingest_manifest.json))
- `ingest success` `databento/options_chain/cme_e4c/1d` — rows 22,536, sessions 2026-09 → 2026-10 ([ref](../../data_lake/clean/databento/options_chain/cme_e4c/1d/_ingest_manifest.json))
- `ingest success` `databento/options_chain/cme_e4d/1d` — rows 22,824, sessions 2026-09 → 2026-10 ([ref](../../data_lake/clean/databento/options_chain/cme_e4d/1d/_ingest_manifest.json))
- `ingest success` `databento/options_chain/cme_e5a/1d` — rows 0, sessions 2026-07 → 2026-07 ([ref](../../data_lake/clean/databento/options_chain/cme_e5a/1d/_ingest_manifest.json))
- `ingest success` `databento/options_chain/cme_e5b/1d` — rows 11,068, sessions 2026-09 → 2026-10 ([ref](../../data_lake/clean/databento/options_chain/cme_e5b/1d/_ingest_manifest.json))
- `ingest success` `databento/futures_chain/cme/1d` — rows 261,679, sessions 2010-06-07 → 2026-10-23 ([ref](../../data_lake/clean/databento/futures_chain/cme/1d/_ingest_manifest.json))
- `ingest success` `databento/options_chain/cme_e5c/1d` — rows 0, sessions 2026-08 → 2026-08 ([ref](../../data_lake/clean/databento/options_chain/cme_e5c/1d/_ingest_manifest.json))
- `ingest success` `databento/options_chain/cme_e5d/1d` — rows 9,926, sessions 2026-09 → 2026-10 ([ref](../../data_lake/clean/databento/options_chain/cme_e5d/1d/_ingest_manifest.json))
- `verify WARN` `databento/futures_chain/cme/1d` — rows 261,679; NaN settles 50; early rolls 2; ZQ identity 107/107; golden failures 0 ([ref](../../data/verification/databento/futures_chain/cme/2026-10-26/report.json))
- `ingest success` `databento/options_chain/cme_es/1d` — rows 115,558, sessions 2026-09 → 2026-10 ([ref](../../data_lake/clean/databento/options_chain/cme_es/1d/_ingest_manifest.json))
- `ingest success` `databento/options_chain/cme_ew/1d` — rows 115,706, sessions 2026-09 → 2026-10 ([ref](../../data_lake/clean/databento/options_chain/cme_ew/1d/_ingest_manifest.json))
- `ingest success` `databento/options_chain/cme_ew1/1d` — rows 27,904, sessions 2026-09 → 2026-10 ([ref](../../data_lake/clean/databento/options_chain/cme_ew1/1d/_ingest_manifest.json))
- `ingest success` `databento/bars/cme_futures/1m` — rows 88,644,491, sessions 2010-06-06 → 2026-10-26 ([ref](../../data_lake/clean/databento/bars/cme_futures/1m/_ingest_manifest.json))
- `verify WARN` `databento/bars/cme_futures/1m` — rows 88,644,491; L1 clean=True; weekend bars 0; golden True ([ref](../../data/verification/databento/bars/cme_futures/2026-10-27/report.json))
- `ingest success` `databento/options_chain/cme_ew2/1d` — rows 28,340, sessions 2026-09 → 2026-10 ([ref](../../data_lake/clean/databento/options_chain/cme_ew2/1d/_ingest_manifest.json))
- `ingest success` `databento/options_chain/cme_ew3/1d` — rows 204,758, sessions 2026-09 → 2026-10 ([ref](../../data_lake/clean/databento/options_chain/cme_ew3/1d/_ingest_manifest.json))
- `ingest success` `databento/options_chain/cme_ew4/1d` — rows 29,714, sessions 2026-09 → 2026-10 ([ref](../../data_lake/clean/databento/options_chain/cme_ew4/1d/_ingest_manifest.json))

### 2026-10-24

- `note` `features/options/iv_cm/cme_es/1d` — Sanity check (WP-1.2), data to 2025-03-25: 3,722 rows, all features on every session (rv_21/vrp from day 21). ATM IV30 6.5%–78.3% (min 2017-10-05, max 2020-03-16), median 13.8%; corr with FRED VIXCLS same session 0.988 (levels) / 0.964 (daily changes); VIX exceeds ATM IV30 by 2.8 vol pts on average (skew + variance-swap convexity), most on spike days. RR25 always negative (median -4.9 pts); term slope median +1.3 pts, inverted in stress. Availability lag 0d on 80% of rows, 2–3d on weekends/holidays. 12 sessions superseded on a shared availability date. ([ref](../../data_lake/features/options/_build_manifest.json))
- `note` `ibkr/account_data` — DASH-A8: Flex fetches now go through core/flex_fetch.py: one scheduled attempt each morning 08:30 HKT plus the manual button (10-minute gap), no retry loops; 1025 and 1001/1018 block automatic fetches until the next day; every attempt logged in flex_fetch_log and shown in the header and Data Health tab. ([ref](../guides/FLEX_QUERY_SETUP.md))
- `note` `ibkr/account_data` — DASH-A9: /performance and the performance export are computed on read from pnl_history (Flex EOD NAV) + external flows via the A2 returns engine (core/account_performance.py, cached by data fingerprint); the performance_metrics table is no longer written or read. ([ref](../plans/2026-10-17_dashboard_improvement_plan.md))
- `ingest success` `yfinance/bars/etf_us/1d` — rows 45,341, sessions 2000-05-26 → 2026-10-23 ([ref](../../data_lake/clean/yfinance/bars/etf_us/1d/_ingest_manifest.json))
- `ingest success` `yfinance/corporate_actions/etf_us/1d` — rows 826 (dividends, capital gains, splits; 9 symbols) ([ref](../../data_lake/clean/yfinance/bars/etf_us/1d/_ingest_manifest.json))
- `verify FAIL` `yfinance/bars/etf_us/1d` — sessions 45,341, 9 symbols; symbols with FAIL 0; golden 0/6; IBKR cross-check pending ([ref](../../data/verification/yfinance/bars/etf_us/2026-10-24/report.json))
- `ingest success` `yfinance/bars/etf_us/1d` — rows 192,354, sessions 1993-01-29 → 2026-10-23 ([ref](../../data_lake/clean/yfinance/bars/etf_us/1d/_ingest_manifest.json))
- `ingest success` `yfinance/corporate_actions/etf_us/1d` — rows 3,269 (dividends, capital gains, splits; 37 symbols) ([ref](../../data_lake/clean/yfinance/bars/etf_us/1d/_ingest_manifest.json))
- `verify WARN` `yfinance/bars/etf_us/1d` — sessions 192,354, 37 symbols; symbols with FAIL 0; golden 6/6; IBKR cross-check pending ([ref](../../data/verification/yfinance/bars/etf_us/2026-10-24/report.json))
- `issue` `yfinance/bars/etf_us/1d` **ETF-KI-1** — ingest_etf_bars --symbols rewrites _ingest_manifest.json with only the given symbols, so verify_etf (which walks the manifest) loses every other symbol and its golden checks fail with got=null; the bars themselves are untouched
- `note` `yfinance/bars/etf_us/1d` — WP-1.1b: 9 core-pool picks ingested (IEI, ZROZ, VGK, INDA, QUAL, USMV, IWD, IWN, IWO); full re-ingest 37 symbols, 8 revised sessions; verify 2026-10-24 WARN (L5 second source pending, as signed off 2026-10-18). Core-pool sign-off is the owner's. ([ref](../../data/verification/yfinance/bars/etf_us/2026-10-24/report.json))
- `signoff WARN` `yfinance/bars/etf_us/1d` — owner sign-off 2026-10-25 for the WP-1.1b core pool (37 symbols incl. the 9 new core picks); WARN = L5 IBKR second source still pending, as at the 2026-10-18 sign-off; 8 yfinance revisions logged ([ref](../../data/verification/yfinance/bars/etf_us/2026-10-24/report.json))
- `signoff WARN` `yfinance/corporate_actions/etf_us/1d` — corporate actions signed off with the ETF bars (WP-1.1b core pool) ([ref](../../data/verification/yfinance/bars/etf_us/2026-10-24/report.json))
- `ingest success` `fred/macro/global/native` — rows 182,236, sessions 1919-01-01 → 2026-10-26 ([ref](../../data_lake/clean/fred/macro/global/native/_ingest_manifest.json))
- `verify WARN` `fred/macro/global/native` — observations 182,236, 32 series; T10Y2Y identity 0.9998; ZQ vs DFF within 0.5bp 1.0; golden 3/3 ([ref](../../data/verification/fred/macro/global/2026-10-25/report.json))
- `signoff WARN` `fred/macro/global/native` — FRED macro signed off incl. the new VXVCLS (VIX3M, 2007-12-05 onward, 1-day PIT lag), 32 series; verify WARN with no failures. Same exceptions as the 2026-10-18 sign-off (FRED-KI-1/2 open); this ingest logged 3 revised and 10 deleted observations. ([ref](../../data/verification/fred/macro/global/2026-10-25/report.json))

### 2026-10-22

- `note` `ibkr/account_data` — DASH-A7: every Flex import now runs reconciliation checks (core/reconciliation.py) stored in reconciliation_results and shown on the Data Health tab: ChangeInNAV P&L vs DB NAV change minus flows, flows, statement trades vs DB, TWS vs Flex positions on the closing day. Also fixed: a same-day TWS position row kept the Flex row out of its batch in both import paths. ([ref](../plans/2026-10-17_dashboard_improvement_plan.md))
- `ingest success` `features/options/iv_expiry/cme_es/1d` — feature build: rows 107,981, 2010-06-07 → 2026-09-25 ([ref](../../data_lake/features/options/_build_manifest.json))
- `ingest success` `features/options/iv_cm/cme_es/1d` — feature build: rows 4,097, 2010-06-07 → 2026-09-25 ([ref](../../data_lake/features/options/_build_manifest.json))

### 2026-10-21

- `note` `ibkr/account_data` — Flex activity XML import extended: daily NAV (EquitySummaryByReportDateInBase) -> pnl_history + account_snapshots with flow-adjusted total_pnl; CashTransaction -> new cash_transactions table; MTMPerformanceSummaryInBase -> new mtm_performance_summary table (replaces the retired mark-to-market CSV path). Base currency read from the statement. Re-import is idempotent. ([ref](../guides/FLEX_QUERY_SETUP.md))

### 2026-10-18

- `resolve` `databento/futures_chain/cme/1d` **FUT-KI-4** — Resolved by the research API: quant_data/futures/continuous.py (WP-1.3a, PR #25) holds active months only with OI-crossover rolls, and curve_features.py (WP-1.3b, PR #26) builds legs from active months. Raw rank in lake.get_futures_chain still orders by expiry (documented in its docstring); use continuous()/futures_curve() for research series.
- `ingest success` `yfinance/bars/etf_us/1d` — rows 146,873, sessions 1993-01-29 → 2026-10-16 ([ref](../../data_lake/clean/yfinance/bars/etf_us/1d/_ingest_manifest.json))
- `ingest success` `yfinance/corporate_actions/etf_us/1d` — rows 2,443 (dividends, capital gains, splits; 28 symbols) ([ref](../../data_lake/clean/yfinance/bars/etf_us/1d/_ingest_manifest.json))
- `verify WARN` `yfinance/bars/etf_us/1d` — sessions 146,873, 28 symbols; symbols with FAIL 0; golden 6/6; IBKR cross-check pending ([ref](../../data/verification/yfinance/bars/etf_us/2026-10-18/report.json))
- `issue` `yfinance/bars/etf_us/1d` **ETF-KI-1** — Closes on zero-volume sessions are unreliable for thinly traded ETFs: CPER prints -33% / +50% round trips on 2014-12-04/05 and 2015-02-02/03 (volume 0 on the first day). Zero-volume sessions: CPER 329, BNO 27, SOYB 19, USL 11, WEAT 7, EMB 1. ([ref](../../data/verification/yfinance/bars/etf_us/2026-10-18/report.json))
- `ingest success` `fred/macro/global/native` — rows 177,410, sessions 1919-01-01 → 2026-10-19 ([ref](../../data_lake/clean/fred/macro/global/native/_ingest_manifest.json))
- `verify WARN` `fred/macro/global/native` — observations 177,410, 31 series; T10Y2Y identity 0.9998; ZQ vs DFF within 0.5bp 1.0; golden 3/3 ([ref](../../data/verification/fred/macro/global/2026-10-18/report.json))
- `verify WARN` `fred/macro/global/native` — observations 177,410, 31 series; T10Y2Y identity 0.9998; ZQ vs DFF within 0.5bp 1.0; golden 3/3 ([ref](../../data/verification/fred/macro/global/2026-10-18/report.json))
- `issue` `fred/macro/global/native` **FRED-KI-1** — ICE BofA OAS series (BAMLH0A0HYM2 high yield, BAMLC0A0CM investment grade) are served on FRED as a rolling ~3-year window only (first observation 2023-10-17) under ICE licensing; history before that is not available from FRED. sector_rotation_v1 (retired) used BAMLH0A0HYM2. ([ref](../../data/verification/fred/macro/global/2026-10-18/report.json))
- `issue` `fred/macro/global/native` **FRED-KI-2** — October 2025 observation missing for CPIAUCSL, CPILFESL and UNRATE (federal shutdown: BLS did not publish it); the series jump from 2025-09-01 to 2025-11-01. ([ref](../../data/verification/fred/macro/global/2026-10-18/report.json))
- `signoff WARN` `yfinance/bars/etf_us/1d` — ETF bars signed off (146,873 sessions, 28 ETFs). Exceptions: IBKR second source pending (PR 22), genuine big moves, flat T-bill closes; ETF-KI-1 open ([ref](../../data/verification/yfinance/bars/etf_us/2026-10-18/report.json))
- `signoff WARN` `yfinance/corporate_actions/etf_us/1d` — corporate actions signed off with the ETF bars (2,443 rows; golden split ratios 4/4) ([ref](../../data/verification/yfinance/bars/etf_us/2026-10-18/report.json))
- `signoff WARN` `fred/macro/global/native` — FRED macro signed off (177,410 observations, 31 series). Exceptions: unpublished observations, IORB future-dated; FRED-KI-1/2 open ([ref](../../data/verification/fred/macro/global/2026-10-18/report.json))

### 2026-10-17

- `note` `databento/futures_chain/cme/1d` — Research curve features (WP-1.3b): per availability date, front / next / third / far legs with annualised log carry, slope, curvature and realised roll yield; front = nearest eligible active month (FUT-KI-4), contracts past their roll deadline excluded (FUT-KI-3). Carry coverage 73% (ZN, 2-deep chain) to 100% (SR3); SI/HG 81% with serial-month fill-ins flagged; no curvature for the 2-deep chains or GC (4-deep). ([ref](../../alpha_research/quant_data/futures/curve_features.py))

### 2026-10-16

- `note` `databento/futures_chain/cme/1d` — Research continuous series (WP-1.3a): contract specs for the 15 roots + micros (expiry rules reproduce 1,829 of 1,833 lake expiries); OI-crossover rolls between active months with a deadline fallback, OI/volume used from their availability date; Panama / ratio / unadjusted series + roll table. FUT-KI-3 handled by never holding a contract on its last session, FUT-KI-4 by holding active months only — data unchanged, both stay open. Raw symbols recycle every decade (ESH7 = 2017 and 2027): key contracts by symbol + expiry. ([ref](../../alpha_research/quant_data/futures/continuous.py))

### 2026-10-13

- `signoff WARN` `databento/bars/cme_futures/1m` — 1-minute bars signed off (88,143,269 bars). Exceptions: vendor-degraded dates without settles; legacy ES/NQ volume ratio; revised settle-in-range gate (liquid contract-days). ([ref](../../data/verification/databento/bars/cme_futures/2026-10-13/report.json))
- `note` `databento/bars/cme_futures/1m` — Trade-date rule: Chicago time + 7 h; holiday Globex sessions roll to the next session (chain sessions ∪ traded vendor-degraded days — exchange_calendars counts holiday sessions as sessions, so it is not the reference). Settlement-minute discovery matched every root's official window. ([ref](../../config/data_exceptions.yaml))

### 2026-10-12

- `ingest success` `databento/bars/cme_futures/1m` — rows 88,143,269, sessions 2010-06-06 → 2026-09-27 ([ref](../../data_lake/clean/databento/bars/cme_futures/1m/_ingest_manifest.json))
- `verify FAIL` `databento/bars/cme_futures/1m` — rows 88,143,269; L1 clean=True; weekend bars 0; golden True ([ref](../../data/verification/databento/bars/cme_futures/2026-10-12/report.json))
- `ingest success` `databento/bars/cme_futures/1m` — rows 88,143,269, sessions 2010-06-06 → 2026-09-27 ([ref](../../data_lake/clean/databento/bars/cme_futures/1m/_ingest_manifest.json))
- `verify WARN` `databento/bars/cme_futures/1m` — rows 88,143,269; L1 clean=True; weekend bars 0; golden True ([ref](../../data/verification/databento/bars/cme_futures/2026-10-12/report.json))
- `ingest success` `databento/bars/cme_futures/1m` — rows 88,143,269, sessions 2010-06-06 → 2026-09-27 ([ref](../../data_lake/clean/databento/bars/cme_futures/1m/_ingest_manifest.json))
- `verify WARN` `databento/bars/cme_futures/1m` — rows 88,143,269; L1 clean=True; weekend bars 0; golden True ([ref](../../data/verification/databento/bars/cme_futures/2026-10-13/report.json))

### 2026-10-02

- `resolve` `databento/futures_chain/cme/1d` **FUT-KI-1** — Pipeline drops weekend trade dates (weekend_session); verifier fails on weekend sessions. Rebuilt chain has none.
- `signoff WARN` `databento/futures_chain/cme/1d` — Rebuild signed off (260,259 rows): 2 phantom Sunday sessions removed, GCZ1 2011-08-05 OI corrected; otherwise identical to the 2026-09-30 sign-off. FUT-KI-2..4 remain open. ([ref](../../data/verification/databento/futures_chain/cme/2026-10-01/report.json))
- `signoff WARN` `databento/options_chain/cme_es/1d` — Signed off after the point-in-time identity rebuild (SOP E20). ([ref](../../data/verification/databento/options_chain/cme/2026-10-01/report.json))
- `signoff WARN` `databento/options_chain/cme_ew/1d` — Signed off after the point-in-time identity rebuild (SOP E20). ([ref](../../data/verification/databento/options_chain/cme/2026-10-01/report.json))
- `signoff WARN` `databento/options_chain/cme_ew1/1d` — Signed off after the point-in-time identity rebuild (SOP E20). ([ref](../../data/verification/databento/options_chain/cme/2026-10-01/report.json))
- `signoff WARN` `databento/options_chain/cme_ew2/1d` — Signed off after the point-in-time identity rebuild (SOP E20). ([ref](../../data/verification/databento/options_chain/cme/2026-10-01/report.json))
- `signoff WARN` `databento/options_chain/cme_ew3/1d` — Signed off after the point-in-time identity rebuild (SOP E20). ([ref](../../data/verification/databento/options_chain/cme/2026-10-01/report.json))
- `signoff WARN` `databento/options_chain/cme_ew4/1d` — Signed off after the point-in-time identity rebuild (SOP E20). ([ref](../../data/verification/databento/options_chain/cme/2026-10-01/report.json))
- `signoff WARN` `databento/options_chain/cme_e1a/1d` — Signed off after the point-in-time identity rebuild (SOP E20). ([ref](../../data/verification/databento/options_chain/cme/2026-10-01/report.json))
- `signoff WARN` `databento/options_chain/cme_e2a/1d` — Signed off after the point-in-time identity rebuild (SOP E20). ([ref](../../data/verification/databento/options_chain/cme/2026-10-01/report.json))
- `signoff WARN` `databento/options_chain/cme_e3a/1d` — Signed off after the point-in-time identity rebuild (SOP E20). ([ref](../../data/verification/databento/options_chain/cme/2026-10-01/report.json))
- `signoff WARN` `databento/options_chain/cme_e4a/1d` — Signed off after the point-in-time identity rebuild (SOP E20). ([ref](../../data/verification/databento/options_chain/cme/2026-10-01/report.json))
- `signoff WARN` `databento/options_chain/cme_e5a/1d` — Signed off after the point-in-time identity rebuild (SOP E20). ([ref](../../data/verification/databento/options_chain/cme/2026-10-01/report.json))
- `signoff WARN` `databento/options_chain/cme_e1b/1d` — Signed off after the point-in-time identity rebuild (SOP E20). ([ref](../../data/verification/databento/options_chain/cme/2026-10-01/report.json))
- `signoff WARN` `databento/options_chain/cme_e2b/1d` — Signed off after the point-in-time identity rebuild (SOP E20). ([ref](../../data/verification/databento/options_chain/cme/2026-10-01/report.json))
- `signoff WARN` `databento/options_chain/cme_e3b/1d` — Signed off after the point-in-time identity rebuild (SOP E20). ([ref](../../data/verification/databento/options_chain/cme/2026-10-01/report.json))
- `signoff WARN` `databento/options_chain/cme_e4b/1d` — Signed off after the point-in-time identity rebuild (SOP E20). ([ref](../../data/verification/databento/options_chain/cme/2026-10-01/report.json))
- `signoff WARN` `databento/options_chain/cme_e5b/1d` — Signed off after the point-in-time identity rebuild (SOP E20). ([ref](../../data/verification/databento/options_chain/cme/2026-10-01/report.json))
- `signoff WARN` `databento/options_chain/cme_e1c/1d` — Signed off after the point-in-time identity rebuild (SOP E20). ([ref](../../data/verification/databento/options_chain/cme/2026-10-01/report.json))
- `signoff WARN` `databento/options_chain/cme_e2c/1d` — Signed off after the point-in-time identity rebuild (SOP E20). Exception: 39 E2CF5/E2DF5 twin-contract differences on 2024-12-30/31. ([ref](../../data/verification/databento/options_chain/cme/2026-10-01/report.json))
- `signoff WARN` `databento/options_chain/cme_e3c/1d` — Signed off after the point-in-time identity rebuild (SOP E20). ([ref](../../data/verification/databento/options_chain/cme/2026-10-01/report.json))
- `signoff WARN` `databento/options_chain/cme_e4c/1d` — Signed off after the point-in-time identity rebuild (SOP E20). Exception: E4CV5 C10100 2025-09-19 final conflict (0.05 vs 0.00, far OTM) kept at 0.00. ([ref](../../data/verification/databento/options_chain/cme/2026-10-01/report.json))
- `signoff WARN` `databento/options_chain/cme_e5c/1d` — Signed off after the point-in-time identity rebuild (SOP E20). ([ref](../../data/verification/databento/options_chain/cme/2026-10-01/report.json))
- `signoff WARN` `databento/options_chain/cme_e1d/1d` — Signed off after the point-in-time identity rebuild (SOP E20). ([ref](../../data/verification/databento/options_chain/cme/2026-10-01/report.json))
- `signoff WARN` `databento/options_chain/cme_e2d/1d` — Signed off after the point-in-time identity rebuild (SOP E20). Exception: 39 E2CF5/E2DF5 twin-contract differences on 2024-12-30/31. ([ref](../../data/verification/databento/options_chain/cme/2026-10-01/report.json))
- `signoff WARN` `databento/options_chain/cme_e3d/1d` — Signed off after the point-in-time identity rebuild (SOP E20). ([ref](../../data/verification/databento/options_chain/cme/2026-10-01/report.json))
- `signoff WARN` `databento/options_chain/cme_e4d/1d` — Signed off after the point-in-time identity rebuild (SOP E20). ([ref](../../data/verification/databento/options_chain/cme/2026-10-01/report.json))
- `signoff WARN` `databento/options_chain/cme_e5d/1d` — Signed off after the point-in-time identity rebuild (SOP E20). ([ref](../../data/verification/databento/options_chain/cme/2026-10-01/report.json))
- `note` `databento/options_chain/cme_es/1d` — Option chains (26 parents, 48,950,698 rows) verified: no duplicate contracts, no in-the-money zero settles, no-arbitrage violation rate ≤ 0.03%, parity-implied forward vs ES futures settle median 0.02–0.11 bp (100% within 10 bp). Research notes (identify by terms not id; PIT expiration; DF from parity; expiry-day fixing) in config/data_exceptions.yaml. ([ref](../../config/data_exceptions.yaml))
- `signoff PASS` `databento/options_chain/cme_es/1d` — Status corrected to PASS: this series has no exception (the WARN entry above applied the overall option status). ([ref](../../data/verification/databento/options_chain/cme/2026-10-01/report.json))
- `signoff PASS` `databento/options_chain/cme_ew/1d` — Status corrected to PASS: this series has no exception (the WARN entry above applied the overall option status). ([ref](../../data/verification/databento/options_chain/cme/2026-10-01/report.json))
- `signoff PASS` `databento/options_chain/cme_ew1/1d` — Status corrected to PASS: this series has no exception (the WARN entry above applied the overall option status). ([ref](../../data/verification/databento/options_chain/cme/2026-10-01/report.json))
- `signoff PASS` `databento/options_chain/cme_ew2/1d` — Status corrected to PASS: this series has no exception (the WARN entry above applied the overall option status). ([ref](../../data/verification/databento/options_chain/cme/2026-10-01/report.json))
- `signoff PASS` `databento/options_chain/cme_ew3/1d` — Status corrected to PASS: this series has no exception (the WARN entry above applied the overall option status). ([ref](../../data/verification/databento/options_chain/cme/2026-10-01/report.json))
- `signoff PASS` `databento/options_chain/cme_ew4/1d` — Status corrected to PASS: this series has no exception (the WARN entry above applied the overall option status). ([ref](../../data/verification/databento/options_chain/cme/2026-10-01/report.json))
- `signoff PASS` `databento/options_chain/cme_e1a/1d` — Status corrected to PASS: this series has no exception (the WARN entry above applied the overall option status). ([ref](../../data/verification/databento/options_chain/cme/2026-10-01/report.json))
- `signoff PASS` `databento/options_chain/cme_e2a/1d` — Status corrected to PASS: this series has no exception (the WARN entry above applied the overall option status). ([ref](../../data/verification/databento/options_chain/cme/2026-10-01/report.json))
- `signoff PASS` `databento/options_chain/cme_e3a/1d` — Status corrected to PASS: this series has no exception (the WARN entry above applied the overall option status). ([ref](../../data/verification/databento/options_chain/cme/2026-10-01/report.json))
- `signoff PASS` `databento/options_chain/cme_e4a/1d` — Status corrected to PASS: this series has no exception (the WARN entry above applied the overall option status). ([ref](../../data/verification/databento/options_chain/cme/2026-10-01/report.json))
- `signoff PASS` `databento/options_chain/cme_e5a/1d` — Status corrected to PASS: this series has no exception (the WARN entry above applied the overall option status). ([ref](../../data/verification/databento/options_chain/cme/2026-10-01/report.json))
- `signoff PASS` `databento/options_chain/cme_e1b/1d` — Status corrected to PASS: this series has no exception (the WARN entry above applied the overall option status). ([ref](../../data/verification/databento/options_chain/cme/2026-10-01/report.json))
- `signoff PASS` `databento/options_chain/cme_e2b/1d` — Status corrected to PASS: this series has no exception (the WARN entry above applied the overall option status). ([ref](../../data/verification/databento/options_chain/cme/2026-10-01/report.json))
- `signoff PASS` `databento/options_chain/cme_e3b/1d` — Status corrected to PASS: this series has no exception (the WARN entry above applied the overall option status). ([ref](../../data/verification/databento/options_chain/cme/2026-10-01/report.json))
- `signoff PASS` `databento/options_chain/cme_e4b/1d` — Status corrected to PASS: this series has no exception (the WARN entry above applied the overall option status). ([ref](../../data/verification/databento/options_chain/cme/2026-10-01/report.json))
- `signoff PASS` `databento/options_chain/cme_e5b/1d` — Status corrected to PASS: this series has no exception (the WARN entry above applied the overall option status). ([ref](../../data/verification/databento/options_chain/cme/2026-10-01/report.json))
- `signoff PASS` `databento/options_chain/cme_e1c/1d` — Status corrected to PASS: this series has no exception (the WARN entry above applied the overall option status). ([ref](../../data/verification/databento/options_chain/cme/2026-10-01/report.json))
- `signoff PASS` `databento/options_chain/cme_e3c/1d` — Status corrected to PASS: this series has no exception (the WARN entry above applied the overall option status). ([ref](../../data/verification/databento/options_chain/cme/2026-10-01/report.json))
- `signoff PASS` `databento/options_chain/cme_e5c/1d` — Status corrected to PASS: this series has no exception (the WARN entry above applied the overall option status). ([ref](../../data/verification/databento/options_chain/cme/2026-10-01/report.json))
- `signoff PASS` `databento/options_chain/cme_e1d/1d` — Status corrected to PASS: this series has no exception (the WARN entry above applied the overall option status). ([ref](../../data/verification/databento/options_chain/cme/2026-10-01/report.json))
- `signoff PASS` `databento/options_chain/cme_e3d/1d` — Status corrected to PASS: this series has no exception (the WARN entry above applied the overall option status). ([ref](../../data/verification/databento/options_chain/cme/2026-10-01/report.json))
- `signoff PASS` `databento/options_chain/cme_e4d/1d` — Status corrected to PASS: this series has no exception (the WARN entry above applied the overall option status). ([ref](../../data/verification/databento/options_chain/cme/2026-10-01/report.json))
- `signoff PASS` `databento/options_chain/cme_e5d/1d` — Status corrected to PASS: this series has no exception (the WARN entry above applied the overall option status). ([ref](../../data/verification/databento/options_chain/cme/2026-10-01/report.json))
- `resolve` `databento/futures_chain/cme/1d` **VA-006** — Handled in the pipeline: weekend trade dates are excluded and logged (futures 2 Sundays, ES options 2 Saturdays). Vendor behaviour unchanged; no ticket.

### 2026-10-01

- `ingest success` `databento/options_chain/cme_ew2/1d` — 392 files ([ref](../../data_lake/clean/databento/options_chain/cme_ew2/1d/_ingest_manifest.json))
- `ingest success` `databento/options_chain/cme_ew4/1d` — 390 files ([ref](../../data_lake/clean/databento/options_chain/cme_ew4/1d/_ingest_manifest.json))
- `ingest success` `databento/options_chain/cme_e1a/1d` — 230 files ([ref](../../data_lake/clean/databento/options_chain/cme_e1a/1d/_ingest_manifest.json))
- `ingest success` `databento/options_chain/cme_e2a/1d` — 228 files ([ref](../../data_lake/clean/databento/options_chain/cme_e2a/1d/_ingest_manifest.json))
- `ingest success` `databento/options_chain/cme_e3a/1d` — 224 files ([ref](../../data_lake/clean/databento/options_chain/cme_e3a/1d/_ingest_manifest.json))
- `ingest success` `databento/options_chain/cme_e4a/1d` — 228 files ([ref](../../data_lake/clean/databento/options_chain/cme_e4a/1d/_ingest_manifest.json))
- `ingest success` `databento/options_chain/cme_e5a/1d` — 105 files ([ref](../../data_lake/clean/databento/options_chain/cme_e5a/1d/_ingest_manifest.json))
- `ingest success` `databento/options_chain/cme_e1c/1d` — 242 files ([ref](../../data_lake/clean/databento/options_chain/cme_e1c/1d/_ingest_manifest.json))
- `ingest success` `databento/options_chain/cme_e2c/1d` — 242 files ([ref](../../data_lake/clean/databento/options_chain/cme_e2c/1d/_ingest_manifest.json))
- `ingest success` `databento/options_chain/cme_e3c/1d` — 242 files ([ref](../../data_lake/clean/databento/options_chain/cme_e3c/1d/_ingest_manifest.json))
- `ingest success` `databento/options_chain/cme_e4c/1d` — 240 files ([ref](../../data_lake/clean/databento/options_chain/cme_e4c/1d/_ingest_manifest.json))
- `ingest success` `databento/options_chain/cme_e5c/1d` — 102 files ([ref](../../data_lake/clean/databento/options_chain/cme_e5c/1d/_ingest_manifest.json))
- `ingest success` `databento/options_chain/cme_e1b/1d` — 108 files ([ref](../../data_lake/clean/databento/options_chain/cme_e1b/1d/_ingest_manifest.json))
- `ingest success` `databento/options_chain/cme_e2b/1d` — 108 files ([ref](../../data_lake/clean/databento/options_chain/cme_e2b/1d/_ingest_manifest.json))
- `ingest success` `databento/options_chain/cme_e3b/1d` — 108 files ([ref](../../data_lake/clean/databento/options_chain/cme_e3b/1d/_ingest_manifest.json))
- `ingest success` `databento/options_chain/cme_e4b/1d` — 108 files ([ref](../../data_lake/clean/databento/options_chain/cme_e4b/1d/_ingest_manifest.json))
- `ingest success` `databento/options_chain/cme_e5b/1d` — 60 files ([ref](../../data_lake/clean/databento/options_chain/cme_e5b/1d/_ingest_manifest.json))
- `ingest success` `databento/options_chain/cme_e1d/1d` — 108 files ([ref](../../data_lake/clean/databento/options_chain/cme_e1d/1d/_ingest_manifest.json))
- `ingest success` `databento/options_chain/cme_e2d/1d` — 108 files ([ref](../../data_lake/clean/databento/options_chain/cme_e2d/1d/_ingest_manifest.json))
- `ingest success` `databento/options_chain/cme_e3d/1d` — 108 files ([ref](../../data_lake/clean/databento/options_chain/cme_e3d/1d/_ingest_manifest.json))
- `ingest success` `databento/options_chain/cme_e4d/1d` — 106 files ([ref](../../data_lake/clean/databento/options_chain/cme_e4d/1d/_ingest_manifest.json))
- `ingest success` `databento/options_chain/cme_e5d/1d` — 60 files ([ref](../../data_lake/clean/databento/options_chain/cme_e5d/1d/_ingest_manifest.json))
- `ingest success` `databento/options_chain/cme_ew/1d` — 106 files ([ref](../../data_lake/clean/databento/options_chain/cme_ew/1d/_ingest_manifest.json))
- `ingest success` `databento/options_chain/cme_ew1/1d` — 286 files ([ref](../../data_lake/clean/databento/options_chain/cme_ew1/1d/_ingest_manifest.json))
- `verify PASS` `databento/options_chain/cme_e1a/1d` — rows 1,049,056; no-arb violation rate 0.00%; lower-bound 0.00%; parity median 0.029 bp vs futures ([ref](../../data/verification/databento/options_chain/cme/2026-10-01/report.json))
- `verify PASS` `databento/options_chain/cme_e1b/1d` — rows 565,636; no-arb violation rate 0.00%; lower-bound 0.00%; parity median 0.018 bp vs futures ([ref](../../data/verification/databento/options_chain/cme/2026-10-01/report.json))
- `verify PASS` `databento/options_chain/cme_e1c/1d` — rows 1,133,518; no-arb violation rate 0.00%; lower-bound 0.02%; parity median 0.027 bp vs futures ([ref](../../data/verification/databento/options_chain/cme/2026-10-01/report.json))
- `verify PASS` `databento/options_chain/cme_e1d/1d` — rows 564,894; no-arb violation rate 0.00%; lower-bound 0.00%; parity median 0.019 bp vs futures ([ref](../../data/verification/databento/options_chain/cme/2026-10-01/report.json))
- `verify PASS` `databento/options_chain/cme_e2a/1d` — rows 1,153,658; no-arb violation rate 0.00%; lower-bound 0.00%; parity median 0.026 bp vs futures ([ref](../../data/verification/databento/options_chain/cme/2026-10-01/report.json))
- `verify PASS` `databento/options_chain/cme_e2b/1d` — rows 559,240; no-arb violation rate 0.00%; lower-bound 0.00%; parity median 0.018 bp vs futures ([ref](../../data/verification/databento/options_chain/cme/2026-10-01/report.json))
- `verify PASS` `databento/options_chain/cme_e2c/1d` — rows 1,146,767; no-arb violation rate 0.00%; lower-bound 0.02%; parity median 0.028 bp vs futures ([ref](../../data/verification/databento/options_chain/cme/2026-10-01/report.json))
- `verify PASS` `databento/options_chain/cme_e2d/1d` — rows 577,232; no-arb violation rate 0.00%; lower-bound 0.00%; parity median 0.019 bp vs futures ([ref](../../data/verification/databento/options_chain/cme/2026-10-01/report.json))
- `verify PASS` `databento/options_chain/cme_e3a/1d` — rows 1,001,840; no-arb violation rate 0.00%; lower-bound 0.01%; parity median 0.029 bp vs futures ([ref](../../data/verification/databento/options_chain/cme/2026-10-01/report.json))
- `verify PASS` `databento/options_chain/cme_e3b/1d` — rows 562,014; no-arb violation rate 0.00%; lower-bound 0.00%; parity median 0.018 bp vs futures ([ref](../../data/verification/databento/options_chain/cme/2026-10-01/report.json))
- `verify PASS` `databento/options_chain/cme_e3c/1d` — rows 1,122,873; no-arb violation rate 0.00%; lower-bound 0.03%; parity median 0.028 bp vs futures ([ref](../../data/verification/databento/options_chain/cme/2026-10-01/report.json))
- `verify PASS` `databento/options_chain/cme_e3d/1d` — rows 759,916; no-arb violation rate 0.00%; lower-bound 0.00%; parity median 0.018 bp vs futures ([ref](../../data/verification/databento/options_chain/cme/2026-10-01/report.json))
- `verify PASS` `databento/options_chain/cme_e4a/1d` — rows 1,064,650; no-arb violation rate 0.00%; lower-bound 0.01%; parity median 0.028 bp vs futures ([ref](../../data/verification/databento/options_chain/cme/2026-10-01/report.json))
- `verify PASS` `databento/options_chain/cme_e4b/1d` — rows 543,358; no-arb violation rate 0.00%; lower-bound 0.00%; parity median 0.018 bp vs futures ([ref](../../data/verification/databento/options_chain/cme/2026-10-01/report.json))
- `verify FAIL` `databento/options_chain/cme_e4c/1d` — rows 1,120,766; no-arb violation rate 0.00%; lower-bound 0.03%; parity median 0.028 bp vs futures ([ref](../../data/verification/databento/options_chain/cme/2026-10-01/report.json))
- `verify PASS` `databento/options_chain/cme_e4d/1d` — rows 514,204; no-arb violation rate 0.00%; lower-bound 0.00%; parity median 0.018 bp vs futures ([ref](../../data/verification/databento/options_chain/cme/2026-10-01/report.json))
- `verify PASS` `databento/options_chain/cme_e5a/1d` — rows 239,628; no-arb violation rate 0.00%; lower-bound 0.00%; parity median 0.026 bp vs futures ([ref](../../data/verification/databento/options_chain/cme/2026-10-01/report.json))
- `verify PASS` `databento/options_chain/cme_e5b/1d` — rows 108,146; no-arb violation rate 0.01%; lower-bound 0.00%; parity median 0.018 bp vs futures ([ref](../../data/verification/databento/options_chain/cme/2026-10-01/report.json))
- `verify PASS` `databento/options_chain/cme_e5c/1d` — rows 239,012; no-arb violation rate 0.00%; lower-bound 0.00%; parity median 0.026 bp vs futures ([ref](../../data/verification/databento/options_chain/cme/2026-10-01/report.json))
- `verify PASS` `databento/options_chain/cme_e5d/1d` — rows 120,512; no-arb violation rate 0.00%; lower-bound 0.00%; parity median 0.018 bp vs futures ([ref](../../data/verification/databento/options_chain/cme/2026-10-01/report.json))
- `verify PASS` `databento/options_chain/cme_es/1d` — rows 9,270,572; no-arb violation rate 0.03%; lower-bound 0.00%; parity median 0.083 bp vs futures ([ref](../../data/verification/databento/options_chain/cme/2026-10-01/report.json))
- `verify PASS` `databento/options_chain/cme_ew/1d` — rows 11,100,131; no-arb violation rate 0.01%; lower-bound 0.01%; parity median 0.111 bp vs futures ([ref](../../data/verification/databento/options_chain/cme/2026-10-01/report.json))
- `verify PASS` `databento/options_chain/cme_ew1/1d` — rows 2,492,074; no-arb violation rate 0.00%; lower-bound 0.03%; parity median 0.07 bp vs futures ([ref](../../data/verification/databento/options_chain/cme/2026-10-01/report.json))
- `verify PASS` `databento/options_chain/cme_ew2/1d` — rows 2,431,854; no-arb violation rate 0.00%; lower-bound 0.04%; parity median 0.063 bp vs futures ([ref](../../data/verification/databento/options_chain/cme/2026-10-01/report.json))
- `verify PASS` `databento/options_chain/cme_ew3/1d` — rows 7,091,161; no-arb violation rate 0.00%; lower-bound 0.01%; parity median 0.051 bp vs futures ([ref](../../data/verification/databento/options_chain/cme/2026-10-01/report.json))
- `verify PASS` `databento/options_chain/cme_ew4/1d` — rows 2,417,986; no-arb violation rate 0.00%; lower-bound 0.02%; parity median 0.065 bp vs futures ([ref](../../data/verification/databento/options_chain/cme/2026-10-01/report.json))

### 2026-09-30

- `ingest success` `databento/options_chain/cme_ew1/1d` — rows 2,492,237, months 2010-06 → 2026-09 (196); record counts match job ([ref](../../data_lake/clean/databento/options_chain/cme_ew1/1d/_ingest_manifest.json))
- `verify WARN` `databento/futures_chain/cme/1d` — rows 260,269; NaN settles 58; early rolls 2; ZQ identity 107/107; golden failures 0 ([ref](../../data/verification/databento/futures_chain/cme/2026-09-30/report.json))
- `note` `ibkr/account_data` — Account data (.env with credentials, Flex reports, notebook NAV outputs, hardcoded account id) purged from git history; data/flex_reports/ and data/pa_reports/ now git-ignored. Credentials must be rotated.
- `ingest success` `databento/options_chain/cme_ew2/1d` — rows 2,432,417, months 2010-06 → 2026-09 (196); record counts match job ([ref](../../data_lake/clean/databento/options_chain/cme_ew2/1d/_ingest_manifest.json))
- `vendor` `databento/futures_chain/cme/1d` **VA-006** — Legacy Sunday re-sends with a Sunday ts_ref create phantom sessions GC 2011-08-07 and CL 2014-02-23. ([ref](vendor_anomalies.md))
- `issue` `databento/futures_chain/cme/1d` **FUT-KI-1** — Phantom Sunday sessions GC 2011-08-07 (3 NaN rows) and CL 2014-02-23 (5 NaN rows + 1 spurious settle); the calendar check missed them. ([ref](../../config/data_exceptions.yaml))
- `issue` `databento/futures_chain/cme/1d` **FUT-KI-2** — RTY sessions 2017-07-06/07 precede the CME launch (2017-07-10); no OI; cause of the RTY early-roll flag. ([ref](../../config/data_exceptions.yaml))
- `issue` `databento/futures_chain/cme/1d` **FUT-KI-3** — 25 NaN settles on the expiring equity-index contract's expiry day (ES/NQ/RTY/SDA 2015-09 → 2019-03, NG 2010-11-24); cause unknown. ([ref](../../config/data_exceptions.yaml))
- `issue` `databento/futures_chain/cme/1d` **FUT-KI-4** — Expiry ranking puts illiquid serial months at rank 0/2 (GC/SI serial months; SR3 serials from 2022-07-22, OI 15). ([ref](../../config/data_exceptions.yaml))
- `ingest success` `databento/options_chain/cme_e2a/1d` — rows 1,153,750, months 2017-04 → 2026-09 (114); record counts match job ([ref](../../data_lake/clean/databento/options_chain/cme_e2a/1d/_ingest_manifest.json))
- `signoff WARN` `databento/futures_chain/cme/1d` — Signed off with FUT-KI-1..4 open; exceptions in config/data_exceptions.yaml. ([ref](../../data/verification/databento/futures_chain/cme/2026-09-30/report.json))
- `ingest success` `databento/options_chain/cme_e4a/1d` — rows 1,064,921, months 2017-04 → 2026-09 (114); record counts match job ([ref](../../data_lake/clean/databento/options_chain/cme_e4a/1d/_ingest_manifest.json))
- `ingest success` `databento/options_chain/cme_e1c/1d` — rows 1,133,791, months 2016-09 → 2026-09 (121); record counts match job ([ref](../../data_lake/clean/databento/options_chain/cme_e1c/1d/_ingest_manifest.json))
- `ingest success` `databento/options_chain/cme_e2c/1d` — rows 1,146,993, months 2016-09 → 2026-09 (121); record counts match job ([ref](../../data_lake/clean/databento/options_chain/cme_e2c/1d/_ingest_manifest.json))
- `ingest success` `databento/options_chain/cme_e3c/1d` — rows 1,122,957, months 2016-09 → 2026-09 (121); record counts match job ([ref](../../data_lake/clean/databento/options_chain/cme_e3c/1d/_ingest_manifest.json))
- `ingest success` `databento/options_chain/cme_e1b/1d` — rows 565,947, months 2022-04 → 2026-09 (54); record counts match job ([ref](../../data_lake/clean/databento/options_chain/cme_e1b/1d/_ingest_manifest.json))
- `ingest success` `databento/options_chain/cme_e2b/1d` — rows 559,534, months 2022-04 → 2026-09 (54); record counts match job ([ref](../../data_lake/clean/databento/options_chain/cme_e2b/1d/_ingest_manifest.json))
- `ingest success` `databento/options_chain/cme_e3b/1d` — rows 562,174, months 2022-04 → 2026-09 (54); record counts match job ([ref](../../data_lake/clean/databento/options_chain/cme_e3b/1d/_ingest_manifest.json))
- `ingest success` `databento/options_chain/cme_e4b/1d` — rows 543,469, months 2022-04 → 2026-09 (54); record counts match job ([ref](../../data_lake/clean/databento/options_chain/cme_e4b/1d/_ingest_manifest.json))
- `ingest success` `databento/options_chain/cme_e1d/1d` — rows 564,906, months 2022-04 → 2026-09 (54); record counts match job ([ref](../../data_lake/clean/databento/options_chain/cme_e1d/1d/_ingest_manifest.json))
- `ingest success` `databento/options_chain/cme_e2d/1d` — rows 577,248, months 2022-04 → 2026-09 (54); record counts match job ([ref](../../data_lake/clean/databento/options_chain/cme_e2d/1d/_ingest_manifest.json))
- `ingest success` `databento/options_chain/cme_e3d/1d` — rows 759,936, months 2022-04 → 2026-09 (54); record counts match job ([ref](../../data_lake/clean/databento/options_chain/cme_e3d/1d/_ingest_manifest.json))
- `note` `databento/options_chain/cme_es/1d` — Coverage rule for weekly series: a month without statistics passes only if definitions prove no live call/put that month (E3A/E4C/E4D/E5x gaps = no 5th weekday or holiday expiry, confirmed by Databento symbol resolution failing for those months). 7 series failed the old strict rule; EW4/E1A failed on 504 timeouts; all 9 rerun.
- `ingest success` `databento/options_chain/cme_ew4/1d` — 384 files ([ref](../../data_lake/clean/databento/options_chain/cme_ew4/1d/_ingest_manifest.json))
- `ingest success` `databento/options_chain/cme_e1a/1d` — 218 files ([ref](../../data_lake/clean/databento/options_chain/cme_e1a/1d/_ingest_manifest.json))
- `ingest success` `databento/options_chain/cme_e3a/1d` — 224 files ([ref](../../data_lake/clean/databento/options_chain/cme_e3a/1d/_ingest_manifest.json))
- `note` `databento/futures_chain/cme/1d` — Research read path added (quant_data/lake.py): partition-pruned DuckDB scans over the Parquet lake, footer-only coverage(), PIT-by-default re-keying from session date to availability date. Storage unchanged — benchmarked DuckDB-as-store at 1.66x disk and a 7.6s load step for 2ms/query, so Parquet stays canonical and DuckDB is the engine. ([ref](../../alpha_research/quant_data/lake.py))
- `note` `databento/options_chain/cme_es/1d` — Readable from research via quant_data.lake.get_option_chain/get_option_surface; parents are discovered from the lake, so parents still landing from the backfill widen results automatically. ([ref](../../alpha_research/quant_data/lake.py))
- `ingest success` `databento/options_chain/cme_e4c/1d` — 240 files ([ref](../../data_lake/clean/databento/options_chain/cme_e4c/1d/_ingest_manifest.json))
- `ingest success` `databento/options_chain/cme_e4d/1d` — 106 files ([ref](../../data_lake/clean/databento/options_chain/cme_e4d/1d/_ingest_manifest.json))
- `ingest success` `databento/options_chain/cme_e5a/1d` — 105 files ([ref](../../data_lake/clean/databento/options_chain/cme_e5a/1d/_ingest_manifest.json))
- `ingest success` `databento/options_chain/cme_e5b/1d` — 60 files ([ref](../../data_lake/clean/databento/options_chain/cme_e5b/1d/_ingest_manifest.json))
- `ingest success` `databento/options_chain/cme_e5c/1d` — 102 files ([ref](../../data_lake/clean/databento/options_chain/cme_e5c/1d/_ingest_manifest.json))
- `ingest success` `databento/options_chain/cme_e5d/1d` — 60 files ([ref](../../data_lake/clean/databento/options_chain/cme_e5d/1d/_ingest_manifest.json))
- `note` `databento/options_chain/cme_e1a/1d` — Resumed run (first attempt hit 504 after 6 months): job-level L0.3 reconciled across both runs' manifests — statistics 110,097,865 and definition 5,102,633 records = job counts, 115/115 files.
- `note` `databento/options_chain/cme_ew4/1d` — Resumed run (first attempt hit 504 after 3 months): job-level L0.3 reconciled across both runs' manifests — statistics 222,562,734 and definition 9,060,139 records = job counts, 195/195 files.
- `note` `databento/options_chain/cme_es/1d` — First option verification (P3) FAILED all 26 series and found an identity bug (SOP E20): the E17 rename rule merged recycled ids whose series activation predates the id assignment — e.g. E1D 2024-03-01 E1DJ4 C6800 (0.05) labelled E1DK4 C4555. Fixed: point-in-time identity by definition first receipt; expiration revisions not retroactive. Old outputs moved to options_chain_pre_identity_fix_2026-09-30; all 26 series re-downloading. ([ref](../guides/data_verification_sop.md))
- `note` `databento/futures_chain/cme/1d` — Weekend trade dates now excluded in the pipeline (SOP E21); offline rebuild = signed-off chain minus the 2 phantom Sunday sessions (10 rows) plus one corrected OI (GCZ1 2011-08-05: 373,525 from the Monday publication, not the Sunday re-send). Identity rule change (E20) leaves futures identical. Re-ingest running.
- `ingest success` `databento/futures_chain/cme/1d` — rows 260,259, sessions 2010-06-07 → 2026-09-25 ([ref](../../data_lake/clean/databento/futures_chain/cme/1d/_ingest_manifest.json))
- `verify WARN` `databento/futures_chain/cme/1d` — rows 260,259; NaN settles 50; early rolls 2; ZQ identity 107/107; golden failures 0 ([ref](../../data/verification/databento/futures_chain/cme/2026-10-01/report.json))
- `ingest success` `databento/options_chain/cme_es/1d` — 392 files ([ref](../../data_lake/clean/databento/options_chain/cme_es/1d/_ingest_manifest.json))
- `ingest success` `databento/options_chain/cme_ew3/1d` — 256 files ([ref](../../data_lake/clean/databento/options_chain/cme_ew3/1d/_ingest_manifest.json))
- `ingest failed` `databento/options_chain/cme_ew/1d` — FAILED: 502 <empty message> ([ref](../../data_lake/clean/databento/options_chain/cme_ew/1d/_ingest_manifest.json))
- `ingest failed` `databento/options_chain/cme_ew1/1d` — FAILED: 504 The remote gateway timed out. ([ref](../../data_lake/clean/databento/options_chain/cme_ew1/1d/_ingest_manifest.json))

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
- `ingest success` `databento/options_chain/cme_es/1d` — rows 9,273,401, months 2010-06 → 2026-09 (196); record counts match job ([ref](../../data_lake/clean/databento/options_chain/cme_es/1d/_ingest_manifest.json))
- `ingest success` `databento/options_chain/cme_ew3/1d` — rows 7,091,185, months 2016-02 → 2026-09 (128); record counts match job ([ref](../../data_lake/clean/databento/options_chain/cme_ew3/1d/_ingest_manifest.json))
- `ingest success` `databento/options_chain/cme_ew/1d` — rows 11,102,214, months 2010-06 → 2026-09 (196); record counts match job ([ref](../../data_lake/clean/databento/options_chain/cme_ew/1d/_ingest_manifest.json))

### 2026-09-28

- `note` `databento/futures_chain/cme/1d` — Connector built: continuous symbology ROOT.c.N (outrights only); daily settle / OI / cleared volume with *_available_at for PIT lagging. GLBX ohlcv-1d rejected (UTC-day cut includes the evening session).
