"""Cboe volatility index histories and VIX futures settlements, parsed from a local folder (G106).

This module has no network code.

Index files, one per index, named ``<SYMBOL>_History.csv``. The VIX historical data page
(https://www.cboe.com/tradable_products/vix/vix_historical_data/, read 2026-12-12) links
https://cdn-api.cboe.com/api/global/us_indices/daily_prices/{VIX,VIX9D,VVIX}_History.csv ("1990 to present" for
VIX). No page read shows the SKEW link: ASSUMED to follow the same pattern, find it on Cboe's SKEW page. Drop
VIX_History.csv too: the verifier checks it against FRED's VIXCLS in our lake, and the VIX futures against it.
Layout: not stated on any page read. ASSUMED: a header row starting with ``DATE`` (searched for, so a preamble is
fine), then either OPEN, HIGH, LOW, CLOSE or a single value column (read as the close); dates ``MM/DD/YYYY`` or
``YYYY-MM-DD``.

VIX futures, one file per contract. The CFE historical data page
(https://www.cboe.com/markets/us/futures/market-statistics/historical-data/) offers "VX+VXT", "2013 to Current",
through a script, so neither the link pattern nor the columns are stated in its HTML. ASSUMED (from the team's data
menu of 2026-12-11, not a Cboe page): files named ``VX_<expiry YYYY-MM-DD>.csv`` with the columns Trade Date,
Futures, Open, High, Low, Close, Settle, Change, Total Volume, EFP, Open Interest. Columns are matched by name; only
Trade Date and Settle are required. When the name carries no date, the last trade date is taken as the expiry
(``expiry_source = last_trade_date``) and the verifier's expiry check will show it.

Terms: the VIX page says the data are furnished without responsibility for accuracy; Cboe's use-of-content terms
were not read (UNVERIFIED). Treated as no redistribution: the files stay in the git-ignored lake.
"""

from __future__ import annotations

import io
import re
from pathlib import Path

import pandas as pd

from alpha_research.quant_data.connectors.local_files import (
    ParsedDrop,
    dates,
    find_files,
    numbers,
)

INDEX_URL = (
    "https://cdn-api.cboe.com/api/global/us_indices/daily_prices/{symbol}_History.csv"
)
VX_PAGE = "https://www.cboe.com/markets/us/futures/market-statistics/historical-data/"
DATE_FORMATS = ("%m/%d/%Y", "%Y-%m-%d")
OHLC = ("open", "high", "low", "close")
VX_COLUMNS = {
    "tradedate": "trade_date",
    "futures": "futures",
    "open": "open",
    "high": "high",
    "low": "low",
    "close": "close",
    "settle": "settle",
    "change": "change",
    "totalvolume": "total_volume",
    "efp": "efp",
    "openinterest": "open_interest",
}


def _key(text: str) -> str:
    return re.sub(r"[^a-z0-9]", "", str(text).lower())


def _from_header(path: Path, first_cell: str) -> pd.DataFrame:
    """The CSV from the first line whose first cell is ``first_cell`` (case and spaces ignored)."""
    lines = path.read_bytes().decode("utf-8-sig", errors="replace").splitlines()
    for i, line in enumerate(lines):
        if _key(line.split(",")[0]) == _key(first_cell):
            return pd.read_csv(
                io.StringIO("\n".join(lines[i:])), dtype=str, keep_default_na=False
            )
    raise ValueError(f"{path.name}: no header row starting with {first_cell!r}")


def index_symbol(path: Path) -> str | None:
    match = re.fullmatch(r"(.+)_history", Path(path).stem.strip(), flags=re.IGNORECASE)
    return match.group(1).upper() if match else None


def parse_index_file(path: Path) -> pd.DataFrame:
    """``session_date, open, high, low, close`` (open/high/low missing for a one-value file)."""
    raw = _from_header(path, "DATE")
    by_key = {_key(c): c for c in raw.columns}
    out = pd.DataFrame(
        {"session_date": dates(raw[by_key["date"]], DATE_FORMATS, path.name)}
    )
    if "close" in by_key:
        for col in OHLC:
            out[col] = (
                numbers(raw[by_key[col]], f"{path.name} {col}")
                if col in by_key
                else float("nan")
            )
    else:
        others = [c for c in raw.columns if _key(c) != "date"]
        if len(others) != 1:
            raise ValueError(
                f"{path.name}: no CLOSE column and not one value column: {others}"
            )
        for col in OHLC[:3]:
            out[col] = float("nan")
        out["close"] = numbers(raw[others[0]], f"{path.name} {others[0]}")
    return out


def vx_expiry(path: Path) -> pd.Timestamp | None:
    match = re.search(r"(\d{4}-\d{2}-\d{2})", Path(path).name)
    return pd.Timestamp(match.group(1)) if match else None


def parse_vx_file(path: Path) -> pd.DataFrame:
    """One contract's daily rows with its expiry."""
    raw = _from_header(path, "Trade Date")
    by_key = {_key(c): c for c in raw.columns}
    missing = [k for k in ("tradedate", "settle") if k not in by_key]
    if missing:
        raise ValueError(
            f"{path.name}: missing columns {missing}, got {list(raw.columns)}"
        )
    out = pd.DataFrame(
        {"trade_date": dates(raw[by_key["tradedate"]], DATE_FORMATS, path.name)}
    )
    for key, name in VX_COLUMNS.items():
        if key == "tradedate" or key not in by_key:
            continue
        out[name] = (
            raw[by_key[key]].str.strip()
            if key == "futures"
            else numbers(raw[by_key[key]], f"{path.name} {name}")
        )
    expiry = vx_expiry(path)
    out.insert(0, "expiry", expiry if expiry is not None else out["trade_date"].max())
    out.insert(
        1, "expiry_source", "file_name" if expiry is not None else "last_trade_date"
    )
    out["source_file"] = path.name
    return out


def parse_indices(root: Path) -> ParsedDrop:
    files, frames = [], []
    for path in find_files(root, ["*_history.csv"]):
        symbol = index_symbol(path)
        part = parse_index_file(path)
        part.insert(0, "symbol", symbol)
        frames.append(part)
        files.append(path)
    if not frames:
        raise ValueError("no <SYMBOL>_History.csv files")
    frame = pd.concat(frames, ignore_index=True)
    dup = frame.duplicated(["symbol", "session_date"], keep="last")
    frame = frame[~dup].sort_values(["symbol", "session_date"]).reset_index(drop=True)
    return ParsedDrop(
        tables={"daily": frame},
        files=files,
        partition={"daily": "symbol"},
        time_col={"daily": "session_date"},
        anomalies={"duplicate_rows": int(dup.sum())},
        notes={"symbols": sorted(frame["symbol"].unique().tolist())},
    )


def parse_vx(root: Path) -> ParsedDrop:
    files, frames = [], []
    for path in find_files(root, ["vx_*.csv"]):
        frames.append(parse_vx_file(path))
        files.append(path)
    if not frames:
        raise ValueError("no VX_<expiry>.csv files")
    frame = pd.concat(frames, ignore_index=True)
    dup = frame.duplicated(["expiry", "trade_date"], keep="last")
    frame = frame[~dup].sort_values(["expiry", "trade_date"]).reset_index(drop=True)
    return ParsedDrop(
        tables={"settlements": frame},
        files=files,
        time_col={"settlements": "trade_date"},
        anomalies={
            "duplicate_rows": int(dup.sum()),
            "expiry_from_last_trade_date": int(
                frame.loc[frame["expiry_source"] != "file_name", "expiry"].nunique()
            ),
        },
        notes={"contracts": int(frame["expiry"].nunique())},
    )
