# Daily flow features from CME 1-minute bars: verification for the owner's sign-off (G135, 2026-12-14)

**Verdict: WARN. PASS 27, WARN 11, FAIL 0. Signed off by the owner on 2026-12-14 ("签收", DX139): 12 roots at WARN; ZQ, SR3 and SDA not signed off.** No study may read the table before the
owner's sign-off. Recommended sign-off: 12 roots (ES NQ RTY ZN CL NG GC SI HG ZC ZS ZW); ZQ, SR3 and SDA
stay excluded. Nothing here reads a feature against a return.

The three points that matter:

1. **Gold, silver, copper and soybeans have the same hole every year.** The bars hold the three nearest
   expiries only. Gold trades its December contract in August and September, and December is not among them.
   Those rows keep their prices and have NaN features; nothing is filled in from a thinner contract.
2. **Buying and selling are estimated from prices.** The bars carry no quote and no trade side, so there is
   nothing to measure the estimate against.
3. **A row is complete at 17:00 New York, after the 16:00 cash close.** It can not be used to trade that close.

| What | Kind | Made on (SGT) | Data to |
|---|---|---|---|
| `databento/bars/cme_futures/1m`, 88,644,491 rows | signed-off input (WARN, 2026-10-28), read only | 2026-10-27 | 2026-10-23 |
| `features/futures/flow_daily/cme/1d`, 56,368 rows | new build, code `278e1bfb` | 2026-12-14 22:02 | 2026-10-23 |
| the checks below | new run | 2026-12-14 22:02 | 2026-10-23 |

- Table: `data_lake/features/futures/flow_daily/cme/1d/root=<ROOT>/part-000.parquet` + `_build_manifest.json`
  (git-ignored, 8.5 MB; the manifest has rows, dates and the full sha256 per root).
- Checks: `data/verification/features/futures/flow_daily/cme/1d/2026-12-14/report.{md,json}`.
- Owner page (Chinese): `docs/data/history/2026-12-14_cme_daily_flow/report.html`, built by `build_page.py` beside it.
- Code: `alpha_research/quant_data/futures/flow_features.py` (builder), `alpha_research/quant_data/verify_futures_flow.py`
  (checks), `tests/unit/test_flow_features.py` (22 tests, one with a known answer worked out apart from the code).

```
python -m alpha_research.quant_data.futures.flow_features build
python -m alpha_research.quant_data.verify_futures_flow
```

## Rows per root

| Root | Rows | From | With features | Front not in the bars | Partial days | sha256 (first 16) | Coverage |
|---|---|---|---|---|---|---|---|
| ES | 4,124 | 2010-06-07 | 100.0% | 0 | 1 | `53cfca5c4ab97cb3` | PASS |
| NQ | 4,124 | 2010-06-07 | 100.0% | 0 | 1 | `23adbc959e0c8a32` | PASS |
| RTY | 2,340 | 2017-07-10 | 100.0% | 0 | 0 | `c4d661e4d78fafac` | PASS |
| SDA | 0 | NaT | nan% | 267 | 21 | `3aa9b61486dfae90` | WARN |
| ZN | 4,130 | 2010-06-07 | 99.9% | 0 | 4 | `311c6e1952b01fa5` | PASS |
| ZQ | 0 | NaT | nan% | 1,630 | 13 | `4c92e1c1f6c66b2b` | WARN |
| SR3 | 0 | NaT | nan% | 1,862 | 8 | `0b1d27c33c02a410` | WARN |
| CL | 4,124 | 2010-06-07 | 99.8% | 5 | 5 | `e01354bd6dfaf8c4` | PASS |
| NG | 4,124 | 2010-06-07 | 99.7% | 5 | 6 | `4fdd77258510f71c` | PASS |
| GC | 4,122 | 2010-06-07 | 80.3% | 806 | 6 | `0848b8c74504faf6` | WARN |
| SI | 4,123 | 2010-06-07 | 81.2% | 770 | 12 | `170d8463ae24d851` | WARN |
| HG | 4,123 | 2010-06-07 | 81.1% | 777 | 13 | `4f9fd1a0fb238133` | WARN |
| ZC | 4,124 | 2010-06-07 | 99.6% | 6 | 9 | `5ec24db27ddcd811` | PASS |
| ZS | 4,124 | 2010-06-07 | 93.3% | 271 | 8 | `b7367a95e8801515` | WARN |
| ZW | 4,124 | 2010-06-07 | 99.7% | 5 | 9 | `aa58d4f68bb7ed1d` | PASS |

All end on 2026-10-23. Coverage line: PASS from 98%, WARN from 75%, FAIL below. **ZQ, SR3 and SDA would FAIL
that line.** They are held at WARN only because `read_table` refuses them unless the caller passes
`allow_thin=True`.

## Conventions

- **Trade date.** The bars' CME trade date: Chicago time + 7 hours, not the UTC date. Trade date *t* runs from
  18:00 New York the evening before to 17:00 on *t*. Holiday Globex sessions go to the next session.
- **Front contract.** The contract with the largest volume on *t* itself, only ever rolling forward. Choosing on
  the previous day's volume was tried first and dropped: on a roll day it keeps the dying contract (GC
  2018-01-30: 4% of the volume).
- **Features are NaN** when the real front has no bars (`front_ok` False) or when the vendor marks the date as
  degraded and under 90% of the usual minutes are there (`partial_day` True).
- **When a row is known.** `last_bar_end` is 17:00 New York since 2016, 17:15 or 17:30 before, 14:15 to 14:20 for
  grains, never after 18:00. Use row *t* from the 18:00 reopening or at the next session.
- **Day session (New York).** ES NQ RTY 09:30-16:00; ZN 08:20-15:00; CL NG 09:00-14:30; GC 08:20-13:30;
  SI 08:25-13:25; HG 08:10-13:00; ZC ZS ZW 09:30-14:15.

## Columns

| Column | Definition |
|---|---|
| `date`, `root`, `contract` | CME trade date, root, front contract |
| `rolled` | the front differs from the previous row's |
| `open` `high` `low` `close` `volume` | the front contract over the whole trade date |
| `n_bars`, `n_day_bars` | traded minutes, whole date and day session |
| `day_open`, `day_close` | first and last trade of the day session |
| `volume_share` | front volume over the volume of all contracts in the bars |
| `leader` | the settle chain's volume leader of the previous session |
| `front_ok`, `vendor_degraded`, `partial_day` | quality marks, see above |
| `last_bar_end` | end of the last minute used (UTC) |
| `signed_volume` | sum over minutes of volume x (2 x Phi(price change / its daily standard deviation) - 1) (bulk volume classification, AFML ch. 19) |
| `ofi` | `signed_volume` / `volume`, between -1 and 1 |
| `vpin` | mean of abs(buy - sell) / bucket size over the last 50 full volume buckets |
| `vpin_bucket`, `n_buckets` | bucket size = 1/50 of the mean front volume of the previous 20 covered dates; full buckets on *t* |
| `down_up_volume` | volume of falling minutes over volume of rising minutes |
| `vwap_gap` | (day-session VWAP - `day_close`) / `day_close`: both from the day session, not the whole-date `close` |
| `last_hour_return` | log return of the 60 minutes before settlement |
| `last_hour_volume_share` | those 60 minutes' share of day-session volume |
| `overnight_return` | log(day open / previous day-session close), same contract |
| `day_return` | log(day close / day open) |
| `realized_vol` | sqrt(252 x sum of squared 5-minute log returns), day session |
| `realized_vol_ratio` | `realized_vol` over its mean on the previous 20 covered dates |

`signed_volume`, `ofi`, `vpin` and `down_up_volume` use the whole trade date; the rest use the day session.

## Checks

| Level | Check | Result |
|---|---|---|
| L0 | input is the signed-off build; 15 files match their sha256 | PASS |
| L1 | columns; one row per date and root; value ranges; the partial 2026-10-26 dropped | PASS |
| L2 | rows on dates that are no session: none | PASS |
| L2 | sessions without a row: 9 dates, all with no bars in the raw files either | WARN |
| L2 | partial days: 74 rows on 24 dates blanked | WARN |
| L2 | short days on dates without a vendor mark: 9, kept | WARN |
| L2 | share of rows with features, 15 roots | 8 PASS, 7 WARN |
| L2 | ES and ZN roll four times in every whole year | PASS |
| L3 | VA-007: the four once-doubled days, front over cleared volume | PASS, largest 1.003 |
| L3 | front over cleared volume above 1.5 anywhere: NG 2017-08-31 (1.76) | WARN |
| L4 | no row ends after 18:00 New York; 99.98% end by 17:01 since 2016 | PASS |
| L4 | ES and GC rebuilt on data cut at 2015-06-30: 1,274 and 1,273 rows identical | PASS |
| L5 | day close against the exchange settle, median gap in bp: CL 3.5, ES 3.07, GC 0.84, HG 1.88, NG 5.85, NQ 3.53, RTY 2.32, SI 2.44, ZC 5.78, ZN 1.12, ZS 2.84, ZW 5.32 (line 10) | PASS |
| L6 | six days by hand from the raw vendor files, 17 values each, largest relative gap about 1e-13 | PASS |

The by-hand days are ES 2020-03-12, ES 2011-08-08, ZN 2023-03-13, GC 2013-04-15, CL 2020-03-09 and ZC 2023-06-30.
"By hand" means plain loops over the raw DBN files that share no code with the builder.

**What changed while the checks were written.** The verifier's lines were written after a trial build, not before
any output was seen. Its first dry run was a FAIL on three checks, and two things followed before any recorded run:

- The line on sessions without a row asked for the vendor's degraded mark. Three real gaps carry no mark, so it
  now asks whether the raw files hold bars. This is a changed line, and the owner should know it.
- The hand check lacked two of the builder's rules (the roll only goes forward; a date without the real front is
  blanked), and holidays that the settle chain lists as sessions are no longer counted as missing.

## Gaps

Sessions with no bars at all. They have no row, and the next day's overnight return is NaN.

| Date | Roots | Vendor mark |
|---|---|---|
| 2012-09-12 | GC | no (VA-013) |
| 2014-06-11 | ZC, ZS, ZW | yes |
| 2014-06-12 | ES, NQ | yes |
| 2014-06-13 | ES, NQ | yes |
| 2014-09-23 | ES, NQ, CL, NG, GC, SI, HG | yes |
| 2014-09-24 | ES, NQ, CL, NG, GC, SI, HG | yes |
| 2014-09-25 | ES, NQ, CL, NG, GC, SI, HG | yes |
| 2014-10-03 | ZN, ZC, ZS, ZW | no (VA-013) |
| 2014-12-31 | ES, NQ, GC, SI, HG | no (VA-013) |

Partial days, features NaN. On 2020-02-27 and 2020-02-28 the index futures (ES, NQ, RTY) are complete.

| Date | Roots |
|---|---|
| 2014-06-13 | CL, GC, HG, NG, SI |
| 2014-06-16 | ZW |
| 2014-09-22 | GC, HG, NG |
| 2014-09-23 | ZC, ZN, ZS, ZW |
| 2014-09-25 | ZS |
| 2014-09-26 | CL, ES, GC, HG, NG, NQ, SI |
| 2017-11-14 | ZC, ZW |
| 2019-01-15 | ZC, ZW |
| 2019-03-26 | ZC |
| 2019-03-27 | ZW |
| 2020-02-27 | CL, GC, HG, NG, SI, ZC, ZN, ZS, ZW |
| 2020-02-28 | CL, GC, HG, NG, SI, ZC, ZN, ZS, ZW |
| 2020-06-30 | CL, GC, HG, NG, SI, ZC, ZN, ZS, ZW |
| 2020-07-01 | ZS |
| 2020-07-02 | ZC, ZS |
| 2021-12-06 | HG, SI |
| 2024-09-18 | HG, SI |
| 2024-09-19 | HG |
| 2025-09-17 | HG |
| 2025-09-18 | HG, SI |
| 2025-09-24 | SI |
| 2025-09-25 | SI |
| 2025-11-28 | HG, SI, ZC, ZS, ZW |
| 2026-08-31 | HG, SI |

Short days kept as they are: 2010-12-31, 2011-07-27, 2014-07-07, 2017-07-10 (RTY's first day), 2020-03-09,
2020-03-16, 2020-03-17, 2020-03-18, 2022-03-04. I read them as trading halts, limit days and holiday trading; they
were not checked one by one against the exchange's notices.

## ES roll dates

| Year | Roll date and new front |
|---|---|
| 2010 | 06-11 ESU2010, 09-10 ESZ2010, 12-10 ESH2011 |
| 2011 | 03-11 ESM2011, 06-10 ESU2011, 09-09 ESZ2011, 12-09 ESH2012 |
| 2012 | 03-09 ESM2012, 06-08 ESU2012, 09-14 ESZ2012, 12-14 ESH2013 |
| 2013 | 03-08 ESM2013, 06-14 ESU2013, 09-13 ESZ2013, 12-13 ESH2014 |
| 2014 | 03-14 ESM2014, 06-16 ESU2014, 09-12 ESZ2014, 12-12 ESH2015 |
| 2015 | 03-13 ESM2015, 06-12 ESU2015, 09-11 ESZ2015, 12-11 ESH2016 |
| 2016 | 03-11 ESM2016, 06-10 ESU2016, 09-09 ESZ2016, 12-09 ESH2017 |
| 2017 | 03-10 ESM2017, 06-09 ESU2017, 09-08 ESZ2017, 12-08 ESH2018 |
| 2018 | 03-12 ESM2018, 06-11 ESU2018, 09-14 ESZ2018, 12-14 ESH2019 |
| 2019 | 03-08 ESM2019, 06-14 ESU2019, 09-13 ESZ2019, 12-13 ESH2020 |
| 2020 | 03-16 ESM2020, 06-15 ESU2020, 09-11 ESZ2020, 12-11 ESH2021 |
| 2021 | 03-12 ESM2021, 06-11 ESU2021, 09-10 ESZ2021, 12-10 ESH2022 |
| 2022 | 03-11 ESM2022, 06-13 ESU2022, 09-12 ESZ2022, 12-12 ESH2023 |
| 2023 | 03-13 ESM2023, 06-12 ESU2023, 09-11 ESZ2023, 12-11 ESH2024 |
| 2024 | 03-11 ESM2024, 06-17 ESU2024, 09-16 ESZ2024, 12-16 ESH2025 |
| 2025 | 03-17 ESM2025, 06-16 ESU2025, 09-15 ESZ2025, 12-15 ESH2026 |
| 2026 | 03-16 ESM2026, 06-15 ESU2026, 09-14 ESZ2026 |

## What is weak

- On a roll day the volume is split over two contracts: the new ES front holds 52% to 83% of it.
- The first minute after a halt takes the whole jump (ES 2020-03-12 09:30: -41.25 points, 23,399 contracts, nearly
  all classed as selling). One closing minute can decide a day (15:59 that day: 63% of the day's net selling).
- After a yearly hole the "previous 20 covered dates" reach back over it: gold's hole is up to 65 calendar days.
- `last_hour_return` and `last_hour_volume_share` are NaN on early closes.
- NG 2017-08-31 has 1.76 times the cleared volume. Its minutes are not uniformly doubled; the cause was not found.
- The input stops at 2026-10-23 and is not refreshed.

## Tracker events and open items

- Ingest and verify events, VA-013 (three dates with no bars and no vendor mark) and FLOW-KI-1 (the yearly holes)
  are in the data tracker.
- **Owner:** sign off WARN for the 12 roots, with ZQ, SR3 and SDA excluded.
- **Owner, can wait:** whether to buy minute bars for the missing main months (GC December; SI and HG December and
  March; ZS November). No price was looked up.
- **Follow-up, not fixed here:** `features/futures/range_vol/cme/1d` (2026-11-01) has overnight gaps that span missing
  sessions (ES 2014-06-16, 2014-09-26, 2015-01-02) and computes on partial days (ZN 2020-02-27).
