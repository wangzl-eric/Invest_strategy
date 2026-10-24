"""Unified public data interface for research, notebooks, and agents.

Usage::

    from alpha_research.quant_data.api import get_data
    df = get_data(["DGS10", "SPY"], start="2010-01-01")

Local Parquet lake is tried first; on a cache miss the appropriate API
connector is called, the result is written back to disk, and a warning
is emitted so callers know a network fetch occurred.
"""

from __future__ import annotations

import json
import logging
import sys
from datetime import date
from pathlib import Path
from typing import Optional, Union

import pandas as pd

# Ensure repo root is importable when running from notebooks
_REPO_ROOT = Path(__file__).resolve().parents[2]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from alpha_research.quant_data.analytics import (  # re-exported for convenience  # noqa: E402
    calculate_returns,
    calculate_volatility,
    compute_correlation_matrix,
    compute_drawdown,
    compute_rolling_sharpe,
)
from alpha_research.quant_data.pit import apply_publication_lag  # noqa: E402
from alpha_research.quant_data.ticker_map import (  # noqa: E402
    TickerInfo,
    resolve_strict,
)
from core.paths import shared_path  # noqa: E402

log = logging.getLogger(__name__)

_PRICES_DIR = (
    _REPO_ROOT / "data" / "market_data" / "prices"
)  # legacy bundles (read-only)
_FRED_DIR = _REPO_ROOT / "data" / "market_data" / "fred"  # legacy bundles (read-only)
_CATALOG_PATH = _REPO_ROOT / "data" / "market_data" / "catalog.json"
# Write-back cache: gitignored state of the main checkout, shared by all worktrees.
_CACHE_DIR = shared_path("data", "market_data", "cache")
_COVERAGE_PATH = _CACHE_DIR / "_coverage.json"


# ---------------------------------------------------------------------------
# Catalog helpers
# ---------------------------------------------------------------------------


def _load_catalog() -> dict:
    if _CATALOG_PATH.exists():
        try:
            return json.loads(_CATALOG_PATH.read_text())
        except Exception:
            pass
    return {}


def _catalog_coverage(ticker: str) -> Optional[tuple[str, str]]:
    """Return (start, end) from catalog if ticker is locally available."""
    catalog = _load_catalog()
    entry = catalog.get(ticker) or catalog.get(ticker.upper())
    if entry and isinstance(entry, dict):
        return entry.get("start"), entry.get("end")
    return None


# ---------------------------------------------------------------------------
# Local Parquet read
# ---------------------------------------------------------------------------


def _id_frame(df: pd.DataFrame, canonical_id: str) -> Optional[pd.DataFrame]:
    """Rows of *df* for one ticker/series, with a datetime ``date`` column."""
    id_col = next(
        (c for c in ("ticker", "symbol", "series_id") if c in df.columns), None
    )
    if id_col is None:
        return None
    sub = df[df[id_col].astype(str).str.upper() == canonical_id.upper()].copy()
    if sub.empty:
        return None
    date_col = "date" if "date" in sub.columns else "timestamp"
    sub["date"] = pd.to_datetime(sub[date_col])
    if date_col != "date":
        sub = sub.drop(columns=[date_col])
    return sub


def _cache_file(canonical_id: str) -> Path:
    return _CACHE_DIR / f"{canonical_id.replace('=', '_').replace('/', '_')}.parquet"


def _load_coverage() -> dict:
    try:
        return json.loads(_COVERAGE_PATH.read_text())
    except (OSError, ValueError):
        return {}


def _record_coverage(canonical_id: str, queried_from: str, first_date) -> None:
    cov = _load_coverage()
    prev = cov.get(canonical_id, {})
    queried = min(queried_from, prev.get("queried_from", queried_from))
    cov[canonical_id] = {
        "queried_from": queried,
        "first_date": str(pd.Timestamp(first_date).date()),
    }
    _CACHE_DIR.mkdir(parents=True, exist_ok=True)
    _COVERAGE_PATH.write_text(json.dumps(cov, indent=1, sort_keys=True))


def confirmed_inception(canonical_id: str) -> Optional[pd.Timestamp]:
    """First available date when the source was queried from before it.

    If the source was asked for data from ``queried_from`` and returned nothing
    before ``first_date``, a start-side gap down to ``first_date`` is genuine
    inception, not a truncated cache.
    """
    rec = _load_coverage().get(canonical_id)
    if not rec:
        return None
    if pd.Timestamp(rec["queried_from"]) <= pd.Timestamp(rec["first_date"]):
        return pd.Timestamp(rec["first_date"])
    return None


def _read_local(canonical_id: str, is_macro: bool) -> Optional[pd.DataFrame]:
    """Union of every local copy of one instrument (cache wins on duplicate dates).

    Reads the write-back cache plus the legacy bundle files (prices/ and fred/),
    so a short fragment can never mask a longer history held elsewhere.
    """
    frames = []
    cache = _cache_file(canonical_id)
    legacy = sorted(_PRICES_DIR.glob("*.parquet")) if _PRICES_DIR.exists() else []
    if is_macro and _FRED_DIR.exists():
        legacy += sorted(_FRED_DIR.glob("*.parquet"))
    for path in ([cache] if cache.exists() else []) + legacy:
        try:
            sub = _id_frame(pd.read_parquet(path), canonical_id)
        except Exception:
            continue
        if sub is not None:
            frames.append(sub)
    if not frames:
        return None
    merged = pd.concat(frames, ignore_index=True)
    merged = merged.drop_duplicates(subset="date", keep="first")
    return merged.sort_values("date").reset_index(drop=True)


def _window(df: pd.DataFrame, start: str, end: str) -> pd.DataFrame:
    return df[(df["date"] >= pd.Timestamp(start)) & (df["date"] <= pd.Timestamp(end))]


# ---------------------------------------------------------------------------
# API fetchers
# ---------------------------------------------------------------------------


def _fetch_yfinance(ticker: str, start: str, end: str) -> pd.DataFrame:
    import yfinance as yf

    raw = yf.download(ticker, start=start, end=end, auto_adjust=True, progress=False)
    if raw.empty:
        return pd.DataFrame(
            columns=["date", "ticker", "open", "high", "low", "close", "volume"]
        )
    raw = raw.reset_index()
    raw.columns = [
        c[0].lower() if isinstance(c, tuple) else c.lower() for c in raw.columns
    ]
    raw = raw.rename(columns={"date": "date", "index": "date"})
    raw["ticker"] = ticker
    for col in ["open", "high", "low", "close", "volume"]:
        if col not in raw.columns:
            raw[col] = float("nan")
    return raw[["date", "ticker", "open", "high", "low", "close", "volume"]]


def _fetch_fred(series_id: str, start: str, end: str) -> pd.DataFrame:
    import os

    try:
        import pandas_datareader.data as web
    except ImportError:
        return _fetch_fred_csv(series_id, start, end)

    api_key = os.getenv("FRED_API_KEY", "")
    kwargs = {"api_key": api_key} if api_key else {}
    raw = web.DataReader(series_id, "fred", start, end, **kwargs)
    raw = raw.reset_index()
    raw.columns = ["date", "value"]
    raw["series_id"] = series_id
    raw["date"] = pd.to_datetime(raw["date"])
    return raw[["date", "series_id", "value"]]


def _fetch_fred_csv(series_id: str, start: str, end: str) -> pd.DataFrame:
    """Keyless fallback: FRED's public fredgraph CSV endpoint."""
    import io

    import requests

    url = (
        "https://fred.stlouisfed.org/graph/fredgraph.csv"
        f"?id={series_id}&cosd={start}&coed={end}"
    )
    resp = requests.get(url, timeout=30)
    resp.raise_for_status()
    raw = pd.read_csv(io.StringIO(resp.text))
    date_col = "observation_date" if "observation_date" in raw.columns else "DATE"
    raw = raw.rename(columns={date_col: "date", series_id: "value"})
    raw["value"] = pd.to_numeric(raw["value"], errors="coerce")
    raw = raw.dropna(subset=["value"])
    raw["series_id"] = series_id
    raw["date"] = pd.to_datetime(raw["date"])
    return raw[["date", "series_id", "value"]]


def _fetch_akshare(
    symbol: str, start: str, end: str, dataset: str = "us_stock"
) -> pd.DataFrame:
    """Pull daily OHLCV from akshare and adapt to the (date, ticker, OHLCV) schema.

    *dataset* is an :data:`AKSHARE_BARS_DATASETS` key (us_stock, hk_stock,
    cn_stock, us_index, cn_index, forex).
    """
    from alpha_research.quant_data.connectors.akshare_global import AkShareConnector

    df = AkShareConnector().fetch_bars(dataset, symbol, start=start, end=end)
    if df.empty:
        return pd.DataFrame(
            columns=["date", "ticker", "open", "high", "low", "close", "volume"]
        )
    df = df.rename(columns={"timestamp": "date", "symbol": "ticker"})
    df["date"] = pd.to_datetime(df["date"]).dt.tz_localize(None)
    return df[["date", "ticker", "open", "high", "low", "close", "volume"]]


def _fetch_binance(symbol: str, start: str, end: str) -> pd.DataFrame:
    """Pull daily OHLCV from Binance public API."""
    try:
        from alpha_research.quant_data.connectors.binance_public import (
            BinancePublicConnector,  # type: ignore
        )

        connector = BinancePublicConnector()
        return connector.fetch_bars(symbol=symbol, start=start, end=end)
    except Exception:
        pass
    import time

    import requests

    start_ms = int(pd.Timestamp(start).timestamp() * 1000)
    end_ms = int(pd.Timestamp(end).timestamp() * 1000)
    url = "https://api.binance.com/api/v3/klines"
    rows, limit = [], 1000
    while start_ms < end_ms:
        resp = requests.get(
            url,
            params={
                "symbol": symbol,
                "interval": "1d",
                "startTime": start_ms,
                "endTime": end_ms,
                "limit": limit,
            },
            timeout=10,
        )
        resp.raise_for_status()
        data = resp.json()
        if not data:
            break
        rows.extend(data)
        start_ms = data[-1][0] + 86_400_000
        time.sleep(0.1)
    if not rows:
        return pd.DataFrame(
            columns=["date", "ticker", "open", "high", "low", "close", "volume"]
        )
    df = pd.DataFrame(
        rows,
        columns=[
            "open_time",
            "open",
            "high",
            "low",
            "close",
            "volume",
            "close_time",
            "quote_vol",
            "trades",
            "taker_buy_base",
            "taker_buy_quote",
            "ignore",
        ],
    )
    df["date"] = pd.to_datetime(df["open_time"], unit="ms").dt.normalize()
    df["ticker"] = symbol
    for c in ["open", "high", "low", "close", "volume"]:
        df[c] = df[c].astype(float)
    return df[["date", "ticker", "open", "high", "low", "close", "volume"]]


# ---------------------------------------------------------------------------
# Core get_data function
# ---------------------------------------------------------------------------


def _today() -> str:
    return date.today().isoformat()


SUPPORTED_SOURCES = ("yfinance", "fred", "binance", "akshare")


def _fetch_single(
    info: TickerInfo, start: str, end: str, source: Optional[str]
) -> pd.DataFrame:
    """Fetch one instrument for [start, end]: local first, then API.

    The local copy is used only if it covers BOTH ends of the window: the end
    within a staleness tolerance (prices 7 days, macro 75 days for monthly
    publication lags), and the start within 7 days — or back to a confirmed
    inception date. Otherwise the source is re-queried for the full range
    [min(start, cached start), end] and the cache is replaced by that fresh,
    single-vintage superset, so it never shrinks and never splices vintages.
    """
    effective_source = source or info.source
    if effective_source and effective_source.split(":", 1)[0] not in SUPPORTED_SOURCES:
        raise ValueError(
            f"source '{effective_source}' is not supported by get_data "
            f"(supported: {SUPPORTED_SOURCES})"
        )
    is_macro = effective_source == "fred"
    staleness_tolerance_days = 75 if is_macro else 7
    cid = info.canonical_id

    local = _read_local(cid, is_macro)
    if local is not None and not local.empty:
        cached_start, cached_end = local["date"].min(), local["date"].max()
        inception = confirmed_inception(cid)
        end_ok = cached_end >= pd.Timestamp(end) - pd.Timedelta(
            days=staleness_tolerance_days
        )
        start_ok = cached_start <= pd.Timestamp(start) + pd.Timedelta(days=7) or (
            inception is not None and cached_start <= inception
        )
        if end_ok and start_ok:
            return _window(local, start, end)
        log.warning(
            "local cache for %s covers %s → %s but %s → %s requested — refreshing from %s",
            cid,
            cached_start.date(),
            cached_end.date(),
            start,
            end,
            effective_source,
        )
        fetch_start = min(pd.Timestamp(start), cached_start).date().isoformat()
    else:
        log.warning("cache miss for %s — fetching from %s", cid, effective_source)
        fetch_start = start

    try:
        if is_macro:
            df = _fetch_fred(cid, fetch_start, end)
        elif effective_source == "binance":
            df = _fetch_binance(cid, fetch_start, end)
        elif effective_source and effective_source.startswith("akshare"):
            # "akshare" or "akshare:<dataset>" (default dataset: us_stock)
            dataset = (
                effective_source.split(":", 1)[1]
                if ":" in effective_source
                else "us_stock"
            )
            df = _fetch_akshare(cid, fetch_start, end, dataset)
        else:
            df = _fetch_yfinance(cid, fetch_start, end)
    except Exception as exc:
        if local is not None and not local.empty:
            log.warning(
                "API refresh for %s failed (%s) — using stale local cache",
                cid,
                exc,
            )
            return _window(local, start, end)
        raise

    if df.empty:
        if local is not None and not local.empty:
            log.warning(
                "API refresh for %s returned no rows — using stale local cache", cid
            )
            return _window(local, start, end)
        return df

    df = df.copy()
    df["date"] = pd.to_datetime(df["date"])
    fresh = df.sort_values("date").reset_index(drop=True)
    if local is not None and not local.empty:
        # keep only local rows the fresh pull cannot cover (outside its range)
        outside = local[
            (local["date"] < fresh["date"].min())
            | (local["date"] > fresh["date"].max())
        ]
        fresh = (
            pd.concat([fresh, outside[fresh.columns.intersection(outside.columns)]])
            .sort_values("date")
            .reset_index(drop=True)
        )
    _CACHE_DIR.mkdir(parents=True, exist_ok=True)
    fresh.to_parquet(_cache_file(cid), index=False)
    _record_coverage(cid, fetch_start, df["date"].min())
    return _window(fresh, start, end)


def get_data(
    tickers: Union[str, list[str]],
    start: str,
    end: Optional[str] = None,
    frequency: str = "1d",
    source: Optional[str] = None,
    pit: bool = True,
) -> pd.DataFrame:
    """Unified market data interface.

    Args:
        tickers:   Single ticker/alias or list. Natural language accepted
                   (e.g. '10-year yield', 'S&P 500', 'bitcoin').
        start:     ISO date string, e.g. '2010-01-01'.
        end:       ISO date string (default: today).
        frequency: '1d' (default), '1w', or '1m'. Only '1d' is currently
                   fetched from APIs; resampling applied for others.
        source:    Force a specific connector: 'yfinance' | 'fred' | 'binance' |
                   'akshare[:<dataset>]' (e.g. 'akshare:hk_stock'; default
                   dataset us_stock). Auto-detected if None. Any other source
                   raises ValueError (no silent fallback to yfinance).
        pit:       Point-in-time mode (default True). Macro/FRED results
                   have their dates shifted from reference date to a
                   conservative availability date (publication lag), with
                   the original kept in a ``reference_date`` column. Price
                   data is unaffected. Passing pit=False returns raw
                   reference-dated macro data and logs a look-ahead warning.

    Returns:
        DataFrame with columns (date, ticker, open, high, low, close, volume)
        for price data, or (date, series_id, value[, reference_date]) for
        macro/FRED data.
    """
    if isinstance(tickers, str):
        tickers = [tickers]
    end = end or _today()

    frames: list[pd.DataFrame] = []
    for query in tickers:
        info = resolve_strict(query)
        df = _fetch_single(info, start, end, source)
        if df.empty:
            continue
        if "series_id" in df.columns:
            if pit:
                df = apply_publication_lag(df)
                # Availability-dating can push observations past `end`;
                # keep the window the caller asked for.
                df = df[df["date"] <= pd.Timestamp(end)]
            else:
                log.warning(
                    "get_data(pit=False): macro series %s returned with raw "
                    "reference dates — look-ahead biased if used in a backtest.",
                    df["series_id"].iloc[0],
                )
        frames.append(df)

    if not frames:
        return pd.DataFrame()

    result = pd.concat(frames, ignore_index=True)

    # Resample if non-daily frequency requested
    if frequency in ("1w", "1m") and "date" in result.columns:
        result = _resample(result, frequency)

    return result


def _resample(df: pd.DataFrame, frequency: str) -> pd.DataFrame:
    """Resample a daily price or macro DataFrame to weekly or monthly."""
    # pandas renamed the month-end alias "M" -> "ME" in 2.2
    monthly = "ME" if pd.__version__ >= "2.2" else "M"
    freq_map = {"1w": "W-FRI", "1m": monthly}
    rule = freq_map.get(frequency, "W-FRI")

    out_frames = []
    id_col = "ticker" if "ticker" in df.columns else "series_id"
    for ident, grp in df.groupby(id_col):
        grp = grp.set_index("date").sort_index()
        if "close" in grp.columns:
            resampled = (
                grp[["open", "high", "low", "close", "volume"]]
                .resample(rule)
                .agg(
                    {
                        "open": "first",
                        "high": "max",
                        "low": "min",
                        "close": "last",
                        "volume": "sum",
                    }
                )
            )
        else:
            resampled = grp[["value"]].resample(rule).last()
        resampled = resampled.reset_index().rename(columns={"index": "date"})
        resampled[id_col] = ident
        out_frames.append(resampled)

    return pd.concat(out_frames, ignore_index=True) if out_frames else df


# ---------------------------------------------------------------------------
# Convenience aliases (backward-compat with data_helpers.py)
# ---------------------------------------------------------------------------


def get_prices(
    tickers: Union[str, list[str]],
    start: str,
    end: Optional[str] = None,
    **kwargs,
) -> pd.DataFrame:
    """Alias for get_data() targeting price/equity data."""
    return get_data(tickers, start=start, end=end, **kwargs)


def get_fred(
    series_ids: Union[str, list[str]],
    start: str,
    end: Optional[str] = None,
) -> pd.DataFrame:
    """Alias for get_data() targeting FRED macro series."""
    return get_data(series_ids, start=start, end=end, source="fred")


def get_vix(start: str, end: Optional[str] = None) -> pd.DataFrame:
    """Convenience: fetch VIX (VIXCLS) from FRED."""
    return get_data("VIXCLS", start=start, end=end, source="fred")


def get_spy(start: str, end: Optional[str] = None) -> pd.DataFrame:
    """Convenience: fetch SPY from yfinance."""
    return get_data("SPY", start=start, end=end, source="yfinance")


__all__ = [
    "get_data",
    "get_prices",
    "get_fred",
    "get_vix",
    "get_spy",
    "compute_rolling_sharpe",
    "compute_drawdown",
    "compute_correlation_matrix",
    "calculate_returns",
    "calculate_volatility",
]
