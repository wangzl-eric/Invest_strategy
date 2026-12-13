# Local-folder ingest: hand-downloaded files (G106)

Created 2026-12-12 (G106, env-arm64 researcher). Some free long-history sources are downloaded by hand, not
through an API: pysystemtrade's futures CSVs, the Ken French data library, AQR's data sets and Cboe's volatility
index and VIX futures files. Their ingest code reads a local folder and has no network code path. A person
downloads the files, and only after the owner's yes; the code never downloads anything.

## The convention

1. Files go in `data_lake/inbox/<source>/` (git-ignored with the rest of `data_lake/`), or in any folder passed
   with `--src`. Sources: `pysystemtrade`, `ken_french`, `aqr`, `cboe`.
2. `python -m alpha_research.quant_data.pipelines.ingest_<source>` parses every file first. If any file is broken,
   no data is written: the run's manifest (status `failed`) and a tracker event record the error, which names the
   file. When all files parse, it writes:
   - raw copies under `raw/<slug>/<stamp>/` with their sha256 in the manifest,
   - the clean tables under `clean/<slug>/table=<name>/`; a table it replaces moves to
     `clean/<slug>/_superseded/<stamp>/` (nothing is deleted),
   - `clean/<slug>/_ingest_manifest.json` (success only) and `raw/<slug>/_manifests/<stamp>.json` (every run),
   - a tracker event (`record_ingest`) and the run in the meta DB (`qdata_ingestion_runs`, with the dataset version).
3. `python -m alpha_research.quant_data.verify_<source>` prints one line per check, PASS / WARN / FAIL / SKIP (a
   SKIP counts as WARN), writes `data/verification/<slug>/<date>/report.{json,md}` and a tracker `verify` event.
   It exits 1 on a FAIL. Thresholds were fixed before any real file was seen; each verifier's docstring lists them.
4. The first ingest of each dataset needs the owner's sign-off on the report (SOP, section 3). Record it with
   `python -m alpha_research.quant_data.tracker signoff <slug> --status PASS|WARN --by owner --report <report.json>`,
   with the owner's exact words in `--text`.
5. The lake has one writer at a time: an ingest into the shared lake needs the research lead's go. Run it from a
   fresh worktree on `origin/main` with `DATA_LAKE_ROOT=<main checkout>/data_lake` and
   `QDATA_META_DB_URL=sqlite:///<main checkout>/quant_data_meta.db`. The tracker events and the verification
   reports then land in the worktree, and a PR commits them.

## The four sources

| Source | Put in `inbox/<source>/` | Dataset slug and tables | Known-answer checks |
|---|---|---|---|
| pysystemtrade | the `adjusted_prices_csv`, `multiple_prices_csv`, `roll_calendars_csv` and `fx_prices_csv` folders from `data/futures/` of github.com/pst-group/pysystemtrade (branch `develop`) | `pysystemtrade/futures_chain/pst/native`: `adjusted`, `multiple`, `roll_calendar`, `fx` (by instrument) | Panama stitch identity, roll calendar vs the multiple prices' contract switches, US10 vs our CME ZN settles from 2010-06 (other roots' mapping assumed, WARN at most) |
| ken_french | `F-F_Research_Data_Factors[_daily]_CSV.zip`, `F-F_Research_Data_5_Factors_2x3[_daily]_CSV.zip`, `F-F_Momentum_Factor[_daily]_CSV.zip` (zip or the CSV inside, not both) | `ken_french/factors/us/native`: `ff3_daily`, `ff3_monthly`, `ff3_annual`, `ff5_*`, `mom_*` (by series) | stated start dates, every weekday against the NYSE calendar, daily compounds to monthly, monthly to annual (WARN at most), 3-factor vs 5-factor market, worst day 1987-10-19, Mkt-RF vs SPY total return and S&P 500 futures, RF vs FRED's 3-month bill |
| aqr | the xlsx files: `Time-Series-Momentum-Factors-Monthly`, `Century-of-Factor-Premia-Monthly`, `Value-and-Momentum-Everywhere-Factors-Monthly`, `Betting-Against-Beta-Equity-Factors-Monthly` / `-Daily`, `Quality-Minus-Junk-Factors-Monthly` | `aqr/factors/library/native`: `tsmom_monthly`, `century_monthly`, `vme_monthly`, `bab_monthly`, `bab_daily`, `qmj_monthly` (by sheet and series) | TSMOM 1985-2009 vs Moskowitz, Ooi and Pedersen (2012): volatility near 12% a year, Sharpe above 1 (WARN at most); AQR's US market, SMB, HML and UMD vs French's |
| cboe | `VIX_History.csv`, `VIX9D_History.csv`, `VVIX_History.csv`, `SKEW_History.csv`; VIX futures as `VX_<expiry YYYY-MM-DD>.csv`, one per contract | `cboe/bars/vol_indices/1d` (`daily`, by symbol) and `cboe/futures_chain/vx/1d` (`settlements`) | VIX close vs FRED VIXCLS in our lake, VIX record close 82.69 on 2020-03-16, expiries on Wednesdays, final settle vs VIX open (WARN at most) |

Files and folders a parser does not know are left out. French and AQR list the files and sheets they skip in the
manifest's `condition`, and refuse two downloads of one file (say `x.xlsx` and `x (1).xlsx`): keep one.

## Layouts that are assumed

No source page read on 2026-12-12 states these; the connector docstrings mark them ASSUMED and cite the pages
that were read. The first real drop confirms them or the parser refuses the file:

- AQR: one sheet per series group, a header row whose first cell is `DATE`, dates as Excel dates or text.
- Cboe indices: a `DATE` header row, then `OPEN, HIGH, LOW, CLOSE` or one value column. The SKEW link is not
  confirmed.
- Cboe VIX futures: the file names and the columns (Trade Date, Futures, Open, High, Low, Close, Settle, Change,
  Total Volume, EFP, Open Interest) come from the team's data menu, not from a Cboe page.
- pysystemtrade: the data's origin and licence are not stated (the code is GPL-3.0).

## Ken French factors (G130)

First ingest 2026-12-13, which confirmed the layout. The six links are in the connector's docstring: no account, no
terms to accept. Three rules for using the tables:

1. **Take the market from the 3-factor tables** (`load_french("ff3_daily", wide=True)` or `"ff3_monthly"`). The
   5-factor daily file has the same market to the last digit; the 5-factor monthly file differs in 168 of 760 months,
   by 0.07 percentage points at most. We do not know why. Where they differ by 0.02 or more (32 months), the 3-factor
   file is the one closer to the daily data in 22. This is the report's one FAIL, and it stays one.
2. **Take the daily bill rate from `load_daily_rf()`**, not from the `RF` column of a daily table. The files print it
   to 0.01% a day: added up over a year that is wrong by 0.26 percentage points on average and by 1.11 in 1949. The
   function applies the definition in the file's own preamble to the monthly rate.
3. **These are realised returns, not signals.** The library rebuilds its whole history at each release.

Known gaps: `FF-KI-*` in the data tracker.

## Licences

- AQR's terms of use forbid copying or redistribution. Its files and values stay in the git-ignored lake; reports
  and the repo carry aggregate statistics only (a correlation, a Sharpe ratio), cited "AQR Capital Management, LLC".
- Ken French: copyright Eugene F. Fama and Kenneth R. French; cite the data library.
- Cboe: the data are furnished without responsibility for accuracy; the use terms were not read, so the files are
  treated as not for redistribution.
- Nothing downloaded is ever committed. `data/verification/` reports hold counts and statistics, not the data.

## Code

| File | Role |
|---|---|
| `alpha_research/quant_data/connectors/local_files.py` | the kit: inbox, file listing, strict number and date parsing, the ingest run, table reads |
| `alpha_research/quant_data/verify_kit.py` | PASS / WARN / FAIL / SKIP checks, lineage (manifest + raw sha256), reports, tracker event |
| `connectors/{pysystemtrade_csv,ken_french,aqr_library,cboe_files}.py` | parsers, layouts with sources, licence notes |
| `pipelines/ingest_{pysystemtrade,ken_french,aqr,cboe}.py` | dataset ids, ingest and load functions, CLI |
| `verify_{pysystemtrade,ken_french,aqr,cboe}.py` | the checks per source, CLI (`--out`, `--no-record`) |
| `tests/unit/test_{pysystemtrade,ken_french,aqr,cboe}_ingest.py` | made-up files in each layout; no network imports |
