---
name: data_fetcher
description: >
  Unified market data interface — NL ticker resolution, local-first Parquet
  lookup with API fallback, and code generation. Use whenever a researcher,
  agent, or user says "pull data for X", "get prices for Y", or "fetch macro
  series Z", or whenever querying prices, macro series, FX, crypto, or any
  market data in research or knowledge-study notebooks. Owns the documentation
  and Python scripts for the data layer. (Replaces the retired
  /get-market-data skill.)
---

# data_fetcher Skill

## Purpose

This skill is the single entry point for all market data work:
1. **Resolve** natural-language queries → canonical ticker IDs
2. **Generate** ready-to-run `get_data()` code cells
3. **Detect gaps** — report local vs API coverage from `data/market_data/catalog.json`
4. **Maintain** the Python scripts and their inline documentation

---

## Managed Python Scripts

| Script | Purpose | Owner |
|--------|---------|-------|
| `alpha_research/quant_data/api.py` | Public `get_data()` interface, local-first + API fallback | data_fetcher |
| `alpha_research/quant_data/ticker_map.py` | Ticker registry, NL alias resolver, `auto_detect_source()` | data_fetcher |
| `alpha_research/quant_data/analytics.py` | `compute_rolling_sharpe`, `compute_drawdown`, `compute_correlation_matrix` | data_fetcher |

> Always import by the full component-qualified path — `from alpha_research.quant_data.api import get_data`.
> There is no top-level `quant_data` module and no `data_helpers.py` shim.

When **adding a new ticker or series**: edit `ticker_map.py` `_FRED_ENTRIES` /
`_ETF_ENTRIES` / `_FX_ENTRIES` / `_CRYPTO_ENTRIES` and add aliases.

When **adding a new connector**: add a `_fetch_<source>()` function in `api.py`
and register the source string in `auto_detect_source()` in `ticker_map.py`.

---

## Step 1 — Resolve Tickers

Use `resolve_strict(query)` from `alpha_research/quant_data/ticker_map.py`.

### Built-in alias table

| Natural language | Canonical ID | Source | Class |
|-----------------|--------------|--------|-------|
| "10-year yield", "treasury yield", "10y yield" | `DGS10` | fred | macro |
| "2-year yield", "2y yield" | `DGS2` | fred | macro |
| "yield curve", "inversion", "2s10s" | `T10Y2Y` | fred | macro |
| "S&P 500", "SPX", "s&p" | `SPY` | yfinance | etf |
| "nasdaq", "nasdaq 100" | `QQQ` | yfinance | etf |
| "high yield spread", "HY OAS", "junk bond spread" | `BAMLH0A0HYM2` | fred | macro |
| "investment grade spread", "IG OAS" | `BAMLC0A0CM` | fred | macro |
| "fed funds", "policy rate", "ffr" | `DFF` | fred | macro |
| "VIX", "fear index", "volatility index" | `VIXCLS` | fred | macro |
| "long bond", "TLT", "20-year treasury" | `TLT` | yfinance | etf |
| "gold", "GLD" | `GLD` | yfinance | etf |
| "oil", "USO" | `USO` | yfinance | etf |
| "bitcoin", "BTC" | `BTCUSDT` | binance | crypto |
| "ethereum", "ETH" | `ETHUSDT` | binance | crypto |
| "euro", "EUR/USD", "EURUSD" | `EURUSD=X` | yfinance | fx |
| "sterling", "cable", "GBP/USD" | `GBPUSD=X` | yfinance | fx |
| "breakeven inflation", "TIPS spread" | `T10YIE` | fred | macro |
| "fed balance sheet", "QE" | `WALCL` | fred | macro |

For **unrecognised terms**, `resolve_strict()` raises `ValueError` whose message
carries up to 5 suggestions — surface them to the user rather than guessing.
Lookup is an exact, case-insensitive match on the canonical ID or an alias.

---

## Step 2 — Check Local Coverage (gap detection)

Report local vs API coverage from `data/market_data/catalog.json` (auto-updated
on every pull — never edit it by hand). The catalog is keyed by **dataset**
(`equities`, `fx`, `commodities`, `rates_yf`, `treasury_yields`,
`macro_indicators`, `fed_liquidity`, `ibkr_*`), not by ticker; each entry holds
`source`, `start_date`, `end_date`, `tickers`, `row_count`, `last_updated`.

```python
import json
from pathlib import Path

catalog_path = Path("data/market_data/catalog.json")
catalog = json.loads(catalog_path.read_text()) if catalog_path.exists() else {}

def local_coverage(canonical_id: str):
    """(dataset, start_date, end_date) if the ticker is cached locally, else None."""
    for dataset, entry in catalog.items():
        if canonical_id in entry.get("tickers", []):
            return dataset, entry["start_date"], entry["end_date"]
    return None

local_coverage("WALCL")  # → ("fed_liquidity", "2024-02-26", "2026-02-27")
```

Caveats: the date range is per **dataset**, so an individual ticker may start
later than `start_date`; and the catalog stores the source's own symbol, which
can differ from the canonical ID (e.g. yfinance `^VIX` vs FRED `VIXCLS`, IBKR
`EURUSD` vs `EURUSD=X`) — a miss on the canonical ID means "will fetch", not
"doesn't exist". Do not rely on `api._catalog_coverage()`; it looks tickers up
as top-level keys and never matches the dataset-keyed catalog.

Report format:
```
[TICKER RESOLUTION]
Input: "fed balance sheet, S&P 500"
Resolved: WALCL (fred, macro), SPY (yfinance, etf)
Local coverage: WALCL ✓ fed_liquidity (2024-02-26 – 2026-02-27)  |  SPY ✗ (not cached — will fetch from yfinance)
```

---

## Step 3 — Generate Code

Always use `alpha_research.quant_data.api.get_data()` as the canonical call:

```python
from alpha_research.quant_data.api import get_data

# Single series (NL alias or canonical ID both work)
df = get_data("10-year yield", start="2010-01-01")
df = get_data("DGS10", start="2010-01-01")           # equivalent

# Multiple tickers / mixed asset classes
df = get_data(["DGS10", "SPY", "BTCUSDT"], start="2010-01-01")

# Explicit source override
df = get_data("DGS10", start="2000-01-01", source="fred")

# Weekly / monthly resampling
df = get_data("SPY", start="2020-01-01", frequency="1w")
df = get_data("SPY", start="2020-01-01", frequency="1m")

# Convenience aliases (backward-compat)
from alpha_research.quant_data.api import get_vix, get_spy, get_fred
vix = get_vix(start="2010-01-01")
spy = get_spy(start="2010-01-01")
yields = get_fred(["DGS10", "DGS2"], start="2000-01-01")
```

**Return schemas:**
- Price data → `(date, ticker, open, high, low, close, volume)`
- Macro/FRED data → `(date, series_id, value)`

On a cache miss `get_data()` emits `logger.warning("cache miss for %s — fetching from %s", ...)`
and writes the result to the write-back cache `data/market_data/cache/` (gitignored, in the
main checkout, shared by all worktrees). Since 2026-10-01 (WP-0.2) the cache is checked at
**both** ends of the window: if it starts later than requested (and the gap is not a confirmed
inception date, recorded in `cache/_coverage.json`), the full range is re-pulled and the cache
replaced by that superset — it never shrinks and never splices adjustment vintages. Legacy
bundle files under `prices/` and `fred/` are read and merged, never written.

---

## Source Reference

| source= | Asset classes | API key |
|---------|--------------|--------|
| `yfinance` | equities, ETFs, FX (`=X`), commodities | None |
| `fred` | macro, treasury yields, credit spreads | `FRED_API_KEY` (env) |
| `binance` | crypto OHLCV (`*USDT`) | None |
| `akshare[:<dataset>]` | CN/HK/US equities + indices, FX (`akshare:hk_stock`, …) | None |

Any other `source=` (e.g. `stooq`, `ecb`, `polygon`, `ibkr`) raises `ValueError` — there is no
silent fallback to yfinance any more.

### Futures & options chains (Databento, not via `get_data`)

Daily CME term structures and option surfaces are read straight from the lake —
they are ingested and verified with the `data-verify` skill, never fetched ad hoc.

| Dataset | Path (`data_lake/clean/databento/…/1d/`) | Grain |
|---|---|---|
| CME futures chain | `futures_chain/cme/root=<ROOT>/part-000.parquet` | (session_date, root, rank) |
| ES options chain | `options_chain/cme_es/year=YYYY/month=MM/part-000.parquet` | (session_date, instrument_id) |

```python
import pandas as pd
cl = pd.read_parquet("data_lake/clean/databento/futures_chain/cme/1d/root=CL")
curve = cl.pivot(index="session_date", columns="rank", values="settle")
```

Rules for these datasets:
- Price = `settle` (CME settlement). A row with NaN `settle` is a real gap, not a
  rank shift; `settle_final == False` means preliminary; `settle_conflict == True`
  must not be used until reviewed.
- Point in time: every value has `*_available_at` (UTC receipt time). OI / volume
  for session t arrive the next day — lag by `available_at`, not by `session_date`.
- Only use a version whose `_ingest_manifest.json` has `status: success` and whose
  verification report the user signed off (docs/guides/data_verification_sop.md).

---

## Maintaining This Skill

When the data layer changes, update **both** this SKILL.md **and** the
corresponding Python script:

- New alias → `ticker_map.py` `_FRED_ENTRIES` / `_ETF_ENTRIES` / etc. + alias table above
- New connector → `api.py` `_fetch_<source>()` + Source Reference table above
- New analytics helper → `analytics.py` + re-export in `api.py` `__all__`

Run verification after any change:
```bash
python -c "from alpha_research.quant_data.api import get_data; print('api ok')"
python -c "from alpha_research.quant_data.ticker_map import resolve_strict; print(resolve_strict('10-year yield'))"
python -c "from alpha_research.quant_data.analytics import compute_rolling_sharpe; print('analytics ok')"
```
