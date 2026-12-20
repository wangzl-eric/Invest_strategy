# Futures data inventory for the CTA line (G151, step 1)

*Owner, 2026-12-16 evening: one vendor per test, no splicing (DX146); the CTA line uses CME settles only (DX147). pysystemtrade stays as a data-quality check only.*

*2026-12-16 · researcher session spare-4 (lead goal G151). Coverage and metadata only: first and last session per root,
columns and config files. No price was analysed and no new data was pulled. Sources: `docs/data/DATA_TRACKER.md`, the lake's
parquet files (min/max of the session column), `alpha_research/quant_data/futures/` and the pysystemtrade config in
`data_lake/inbox/pysystemtrade/csvconfig/`.*

## Gaps, biggest first

1. **No live source for any futures root after 2026-10.**
   - The CME chains are frozen at the 2026-10-23 session (cme) and 2026-10-26 (cme_ext, cme_fx), since the CME plan was
     dropped (2026-10-26).
   - The ICE pull was a one-off to 2026-12-04.
   - pysystemtrade ends 2024-03-29.
   - Running a CTA needs a daily settle feed for every root it trades, for example IBKR market data on the existing
     account (futures permissions since DX7) or a Databento subscription. Buying one is the owner's decision.
2. **Before 2010 only pysystemtrade covers the asset classes, and it ends 2024-03-29.** It is signed off WARN by the lead
   (DX120).
   - Its prices are daily closes from its own vendors, not exchange settles.
   - Its back-adjustment and roll calendar are pysystemtrade's, not ours.
   - The 2022-2025 holdout is covered by CME (2010-2026) for US roots, and by pysystemtrade only to 2024-03 for non-US
     roots: Bund, gilt, JGB and the European, Asian and other indices.
3. **No research reader for pysystemtrade.**
   - `ingest_pysystemtrade.py` writes four tables (adjusted, multiple, roll_calendar, fx), but no signal or EDA code
     reads them.
   - `futures_returns` reads CME, plus EIA for CL, NG, HO and RB, only.
   - A small reader is needed (code, not data): returns from `adjusted`, carry from `multiple`'s price and carry
     contracts.
4. **ICE is closes of the last trade, not settles (ICE-KI-2), from 2018-12 only, and there is no continuous builder for
   it.** Brent trades at CME as BZ. Eurex, OSE, Montreal and KRX roots are in the lake only through pysystemtrade.
5. **Costs are known for CME roots only.**
   - `contracts.yaml` gives tick and multiplier for 51 CME roots, micros included. `backtests.native.futures.FuturesTerms`
     charges the IBKR per-contract fee plus 1 tick of slippage.
   - For ICE and non-US roots we have no tick, multiplier or commission. pysystemtrade's `spreadcosts.csv` (slippage in
     price points per instrument) and `instrumentconfig.csv` (point size, currency, cost columns) are its estimates, not
     ours.
   - No exchange or regulatory fees, and margin is the default rate.

## 1. Signed-off futures datasets

| dataset | roots | sessions | price | sign-off | continuous series |
|---|---|---|---|---|---|
| `databento/futures_chain/cme/1d` | 15 | 2010-06-07 → 2026-10-23 | settle | WARN 2026-10-28 | built: `continuous.py` (roll on open-interest crossover, `roll_days` before last trade or first notice; Panama back-adjusted levels, returns of the held contract) and `returns.futures_returns` |
| `databento/futures_chain/cme_ext/1d` | 29 | 2010-06-07 → 2026-10-26 | settle | WARN 2026-12-07 (DX88) | built, same code |
| `databento/futures_chain/cme_fx/1d` | 6 (also in cme_ext) | 2010-06-07 → 2026-10-26 | settle | WARN 2026-12-07 | built, same code |
| `databento/futures_bars/ice/1d` | 12 | 2018-12-26 → 2026-12-04 | last-trade close (ICE-KI-2) | WARN 2026-12-08 (DX96) | **needed**; only the front contract trades outside roll weeks for MFS, MME, R, Z (ICE-KI-3) |
| `eia/futures_chain/nymex_energy_nearby/1d` | CL, NG, HO, RB (contracts 1-4) | 1980-01-02 → 2024-04-05 | settle | WARN 2026-11-16 | built: held contract 2, spliced before CME in `futures_returns` |
| `pysystemtrade/futures_chain/pst/native` | 252 | 1969-12-01 → 2024-03-29 (all end there) | close, back-adjusted by pysystemtrade | WARN 2026-12-12 (lead, DX120) | delivered: `adjusted` (back-adjusted) and `multiple` (price, carry and forward contracts); **a reader is needed** |
| `cboe/futures_chain/vx/1d` | VX | see DX135 | settle | WARN 2026-12-13 (DX135) | not a CTA input here |
| `databento/options_chain/cme_ozb/1d` | options on ZB | 2010-06 → 2026-12 | — | WARN 2026-12-08 | options, not futures |

## 2. Roots by asset class

**CME (settles, 2010-06 on unless noted; specs in `contracts.yaml`)**

| class | roots |
|---|---|
| equity index | ES, NQ, RTY (2017-07), YM, EMD, NKD; SDA (S&P dividends, 2015-11) |
| rates | ZT, ZF, ZN, TN (2010-10), ZB, UB; ZQ, SR3 (2018-05) |
| FX | 6A, 6B, 6C, 6E, 6J, 6M, 6N, 6S |
| energy | CL, NG, HO, RB, BZ |
| metals | GC, SI, HG, PL, PA |
| grains and softs | ZC, ZS, ZW, KE (2013-12), ZM, ZL, ZO, ZR |
| livestock | LE, HE, GF |

For 2010-06 to 2021-12 that is 43 roots in six classes (44 with SDA), 11.5 training years. *(Corrected 2026-12-16 evening: the first version said 45.)*

**ICE (closes, 2018-12 → 2026-12-04):**
- C (London cocoa), CC (cocoa), CT (cotton), KC (coffee), SB (sugar);
- G (gasoil);
- I (Euribor), SO3 (SONIA), R (long gilt);
- Z (FTSE 100), MFS and MME (MSCI minis).

Three years of training data only.

**pysystemtrade (252 instruments, all to 2024-03-29), by its `AssetClass`:**

| class | instruments | starting by 2000 | by 1990 |
|---|---|---|---|
| Ags | 36 | 25 | 20 |
| Bond (incl. short rates) | 34 | 12 | 8 |
| Equity | 57 | 11 | 4 |
| FX | 43 | 20 | 11 |
| Metals | 21 | 9 | 6 |
| OilGas | 20 | 10 | 10 |
| Sector, Vol, Housing, Other | 41 | 0 | 0 |

- The list includes micro and mini duplicates of the same underlying, for example CRUDE_W, CRUDE_W_mini and
  CRUDE_W_micro.
- The `multiple` table carries the carry contract on most days: the median share of days without one is 4.6%.
- The 109 instruments that start by 2005 give about 17 or more training years each.

## 3. Settle against close

| source | price | consequence |
|---|---|---|
| CME | exchange settlement price, with its availability time | point in time |
| EIA | NYMEX settles | point in time |
| ICE | the last trade of the UTC day | can be stale on a thin contract (ICE-KI-2) |
| pysystemtrade | vendor closes | the session's close, not a settle; its date convention must be checked against CME on the overlap (2010-2024) before use |

## 4. Live source after 2026-10

None for any root. The cheapest paths, none bought:
- IBKR historical and daily data on the owner's account (futures permissions since DX7);
- Databento live CME (usage-based credits; the CME plan was dropped 2026-10-26);
- for ICE and Eurex, a vendor not yet named.

Until one exists, a CTA can be researched on the training years and the 2022-2024 holdout, but not run.
