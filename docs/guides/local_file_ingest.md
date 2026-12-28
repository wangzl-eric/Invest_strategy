# Local-folder ingest: hand-downloaded files (G106)

Created 2026-12-12 (G106, env-arm64 researcher). Some free long-history sources are downloaded by hand, not
through an API: pysystemtrade's futures CSVs, the Ken French data library, AQR's data sets and Cboe's volatility
index and VIX futures files. Their ingest code reads a local folder and has no network code path. A person
downloads the files, and only after the owner's yes; the code never downloads anything. The real Cboe files and the
VIX ETPs were added on 2026-12-13 (G117).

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
   A failed check stays failed: explain it in the report, do not move its threshold.
4. The first ingest of each dataset needs the owner's sign-off on the report (SOP, section 3). Record it with
   `python -m alpha_research.quant_data.tracker signoff <slug> --status PASS|WARN --by owner --report <report.json>`,
   with the owner's exact words in `--text`.
   A tradable product or futures root then also gets its row in `config/universe/signed_off_products.yaml`,
   with its daily `leverage` (1 = plain), which is what a new spec can name (G184, DX163).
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
| cboe | `VIX_History.csv`, `VIX9D_History.csv`, `VVIX_History.csv`, `SKEW_History.csv`; VIX futures as `VX_<expiry YYYY-MM-DD>.csv`, one per contract, with the 2013 archive `CFE_<month code><yy>_VX.csv`, Cboe's contract list `vx_list.json` and its daily totals `cfevoloi.csv` | `cboe/bars/vol_indices/1d` (`daily`, by symbol) and `cboe/futures_chain/vx/1d` (`settlements`, `exchange_totals`) | VIX close vs FRED VIXCLS in our lake, VIX record close 82.69 on 2020-03-16, every CFE session present, VX1 - VX2 vs VIX - VIX3M on five stress dates, convergence to VIX before expiry, contracts add up to CFE's totals, pysystemtrade's VIX prices (WARN at most) |

Files and folders a parser does not know are left out. French and AQR list the files and sheets they skip in the
manifest's `condition`, and refuse two downloads of one file (say `x.xlsx` and `x (1).xlsx`): keep one.

## VIX futures and VIX ETPs (G117)

**Where the files come from** (read 2026-12-12 with plain GET requests: no account, no bot check; if that changes,
stop and tell the owner). The contract list is `www-api.cboe.com/us/futures/market_statistics/historical_data/product/list/VX/`;
each entry's `path` is a file on `cdn.cboe.com`. The twelve 2013 archive files and `cfevoloi.csv` are linked from the
CFE historical-data page, the indices from `cdn-api.cboe.com/api/global/us_indices/daily_prices/<SYMBOL>_History.csv`.
Keep the download manifest (URL, sha256, size per file) with the raw copies in `raw/cboe/futures_chain/vx/1d/_downloads/`.

**Three things the VX files do not say**, all handled by the reader and counted in the manifest:

1. Zero means "none". A day without a trade has prices of 0, a day without a settlement a settle of 0.
2. The current files of the 2013 contracts have no settles at all. They come from the archive (`settle_source`).
3. On a day without a trade High and Low are quotes (a bid and an offer), not trades: they are dropped.

**Using the settles.** A settle is published after the session, so a signal may use it from T+1. Until late October 2020
it was struck at 15:15 Chicago, a quarter of an hour after the stock close; since then at 15:00. So before November 2020
never compare it with a stock or ETP close of the same day. `load_vx(monthly=True)` leaves out the weekly contracts,
which hold 0.03% of the volume; `vix_term.nth_contract` gives VX1, VX2, ... and `vix_term.index_returns` the S&P short-
and mid-term VIX futures index. Known gaps: `VX-KI-*` and `VOLIDX-KI-*` in the data tracker.

**The six ETPs** (VIXY, VIXM, VXX, VXZ, SVXY, UVXY) come from Yahoo like the other ETFs, but into their own dataset
`yfinance/bars/vix_etp/1d`, so that its sign-off is its own:

```bash
python -m alpha_research.quant_data.pipelines.ingest_etf_bars --universe vix_etp
python -m alpha_research.quant_data.verify_vix_etp     # needs the VX settles in the lake
```

Its second source is the index rebuilt from the VX settles: a wrong split or leverage date shows as a gap. SVXY and UVXY
are -1x and 2x until the close of 2018-02-27, then -0.5x and 1.5x. Known limits: `ETP-KI-*` in the tracker (VXZ did not
trade in most of 2018, UVXY has no usable volume before 2015-05-20, VXX left its index from March to September 2022).

**Reading them in research.** The owner signed all three datasets off at WARN on 2026-12-13, VXZ excluded. Research
reads them through `quant_data.research.load` (the loaders above do not check the sign-off):

| Kind | Ids | Fields | Usable from |
|---|---|---|---|
| `vix_futures` | `VX1` ... `VX9`, the n-th monthly contract | `settle`, `expiry_day`, `volume`, `open_interest` | the next CFE session |
| `vol_indices` | `VIX`, `VIX9D`, `VVIX`, `SKEW` | `close` | the next CFE session |
| `vix_etp_bars` | `VIXY`, `VIXM`, `VXX`, `SVXY`, `UVXY` | as `etf_bars` | the close of the day, as `etf_bars` |

- `vix_futures` starts on 2012-12-19. The files start in April 2012 but hold no 2012 contract, so before that day the
  nearest contract in them is not the front month.
- `VX1` is another contract after a roll. Take a settle change only between rows with the same `expiry_day`; it is not a
  return otherwise. A contract leaves the count on its expiry day.
- VXZ is refused, also with `allow_unverified=True`. VVIX starts on 2006-11-14, and UVXY's volume is empty before
  2015-05-20.

## QQQ and DIA: comparison lines on charts (G312)

Two funds drawn beside a book, not traded or tested (DX217). Like the VIX ETPs they come from Yahoo into a dataset of
their own, `yfinance/bars/benchmark_etf/1d`, so that `etf_us` and every strategy universe stay as they are:

```bash
python -m alpha_research.quant_data.pipelines.ingest_etf_bars --universe benchmark_etf
python -m alpha_research.quant_data.verify_benchmark_etf     # needs SPY of etf_us in the lake
```

The verifier compares the sessions with SPY's, rebuilds the total return, and compares calendar years with the funds'
own prospectuses, and dividends by fiscal year with the trusts' SEC filings. 2026-12-28: FAIL (four wrong vendor
dividend rows, used as they are for now; DIA 2000, a year-end close away from NAV); signed off by the owner as WARN
on 2026-12-28 for comparison lines only (DX221). Report: `docs/data/history/2026-12-28_benchmark_etf_verification.md`.

## Layouts that are assumed

No source page read on 2026-12-12 states these; the connector docstrings mark them ASSUMED and cite the pages
that were read. The first real drop confirms them or the parser refuses the file:

- AQR: one sheet per series group, a header row whose first cell is `DATE`, dates as Excel dates or text.
- Cboe: confirmed on the real files on 2026-12-12 (indices, SKEW link and VIX futures columns). That High and Low are a
  bid and an offer on a day without a trade is read from the data, not stated by Cboe.
- pysystemtrade: the data's origin and licence are not stated (the code is GPL-3.0).

## Ken French factors (G130)

The owner signed the data off at WARN on 2026-12-13, with the market from the 3-factor files only. Research reads it
through `quant_data.research.load`, which applies the first two rules below (`load_french` checks no sign-off):

```python
m = research.load("french_monthly", ["Mkt-RF", "RF"], "1970-01-01", "1992-12-31", research_clock="1993-03-31")
returns = m.pivot(index="reference_date", columns="id", values="value")
```

- Kinds `french_daily` and `french_monthly`; ids `Mkt-RF`, `SMB`, `HML`, `RF` (3-factor files), `RMW`, `CMA` (5-factor
  files), `Mom`; values are decimal returns.
- **Align returns on `reference_date`, the day they belong to.** `date` is when a value counts as known: the end of the
  second month after it. That lag is an assumption: the one release we hold printed October 2026 on 2026-12-08.
- **Pass `research_clock`.** It defaults to `end` and cuts by `date`, so without it the last two months are missing.
- `wide` and `load_wide` refuse `french_daily`: a month's days become known together, so they would keep one day a month.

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

## Country returns and the old dollar index (G297)

Three files for the second look of one test (IDEA-116, the dollar trend). **The test ended at its first look on 2026-12-24
and is closed: none of the files was downloaded, and the reader below stays in the repo unused.** The years are still
reserved (RES-001, RES-003). A person fetches the files only for a new card, with the lead's exception and the owner's yes.

| File | From | Lands in |
|---|---|---|
| `F-F_International_Countries.zip` (with dividends; not `_Wout_Div`) | Ken French data library, `ftp/` | `inbox/ken_french/`, then `ken_french/factors/countries/native`, table `monthly_local` (`AUS`, `CAN`, `DEU`, `FRA`, `GBR`) |
| `TWEX` (weekly, the G-10 dollar index) | FRED | `ingest_fred` |
| `TWEXMTHY` (the same index, monthly average; checks `TWEX`) | FRED | `ingest_fred` |

```bash
python -m alpha_research.quant_data.pipelines.ingest_ken_french_countries --headers   # header lines and dates only
python -m alpha_research.quant_data.pipelines.ingest_ken_french_countries
python -m alpha_research.quant_data.pipelines.ingest_fred --series TWEX,TWEXMTHY
python -m alpha_research.quant_data.verify_ken_french_countries
```

- **Kept:** the month's value-weighted market return in **local currency**, all firms with book-to-market data.
- **The layout of the country file is assumed** (the connector's docstring says how). The reader refuses anything it
  cannot read from the header lines; if it refuses the real file, look at `--headers` and correct the pattern before any
  value is read.
- **Release dates** (`quant_data.pit`): `TWEX` follows H.10 from its Wednesday (usable the next week, from Tuesday);
  `TWEXMTHY` 45 days after the month's first day. In the 1980s H.10 did not always come out on a Monday.
- **The verifier prints no return and no index level**, only counts, dates and yes / no. Its checks and thresholds are in
  its docstring.
- `ingest_fred` without `--series` leaves `TWEX` and `TWEXMTHY` out (`ONLY_BY_NAME`): they hold reserved years and come only
  when named. Both ended with 1998, so `verify_fred` would warn `stale_end` for them.

## Licences

- AQR's terms of use forbid copying or redistribution. Its files and values stay in the git-ignored lake; reports
  and the repo carry aggregate statistics only (a correlation, a Sharpe ratio), cited "AQR Capital Management, LLC".
- Ken French: copyright Eugene F. Fama and Kenneth R. French; cite the data library. The data may not be redistributed in
  any form (library page, read 2026-12-24): files and values stay in the git-ignored lake, the repository holds totals only.
- Cboe: one copy for personal, non-commercial use, no redistribution (https://www.cboe.com/terms/, as quoted in the
  team's data menu of 2026-12-11). Nothing from Cboe is committed or published, neither the files nor a series derived
  from them; reports hold counts, shares, dates and correlations.
- Databento / CME: the bought files are for internal use. Contract-level rows (strikes, settles, premiums, implied vols,
  open interest by contract or session) are not committed; reports hold statistics. Since 2026-12-22 (G236) the option
  tables of IDEA-079 to IDEA-082 are git-ignored and stay on the owner's Mac: in each study's `data/` folder of the main
  checkout, with a checksummed copy under `~/PA Investment/备份/2026-12-22_CME逐合约文件/`. A checkout without them cannot
  re-run those studies' `checks.py`, IDEA-108's `run_panels.py` or the option-structure `build_measures.py`; copy them in first.
- Nothing downloaded is ever committed. `data/verification/` reports hold counts and statistics, not the data.

## Code

| File | Role |
|---|---|
| `alpha_research/quant_data/connectors/local_files.py` | the kit: inbox, file listing, strict number and date parsing, the ingest run, table reads |
| `alpha_research/quant_data/verify_kit.py` | PASS / WARN / FAIL / SKIP checks, lineage (manifest + raw sha256), reports, tracker event |
| `connectors/{pysystemtrade_csv,ken_french,aqr_library,cboe_files}.py` | parsers, layouts with sources, licence notes |
| `pipelines/ingest_{pysystemtrade,ken_french,aqr,cboe}.py` | dataset ids, ingest and load functions, CLI |
| `verify_{pysystemtrade,ken_french,aqr,cboe}.py` | the checks per source, CLI (`--out`, `--no-record`) |
| `vix_term.py`, `verify_vix_etp.py` | VIX futures curve and index from settles; the VIX ETPs checked against it (G117) |
| `verify_benchmark_etf.py` | QQQ and DIA, the comparison lines on charts (G312), checked against their prospectuses |
| `tests/unit/test_{pysystemtrade,ken_french,aqr,cboe}_ingest.py`, `test_vix_term.py`, `test_verify_vix_etp.py` | made-up files in each layout; no network imports |
