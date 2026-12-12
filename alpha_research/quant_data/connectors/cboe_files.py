"""Cboe volatility index histories and VIX futures settlements, parsed from a local folder (G106).

This module has no network code.

Index files, one per index, named ``<SYMBOL>_History.csv``, from
https://cdn-api.cboe.com/api/global/us_indices/daily_prices/<SYMBOL>_History.csv. The VIX historical data page
(https://www.cboe.com/tradable_products/vix/vix_historical_data/, read 2026-12-12) links VIX, VIX9D and VVIX ("1990 to
present" for VIX); no page read shows a SKEW link, but the same address serves it. Drop VIX_History.csv too: the
verifier checks it against FRED's VIXCLS in our lake, and the VIX futures against it.
Layout, confirmed on the files of 2026-12-12: VIX and VIX9D have DATE, OPEN, HIGH, LOW, CLOSE; VVIX and SKEW have DATE
and one value column, read as the close; dates are ``MM/DD/YYYY``. The reader also takes a preamble above the header
and ``YYYY-MM-DD`` dates.

VIX futures, one file per contract, read on 2026-12-12 (G117) from the CFE historical data page
(https://www.cboe.com/markets/us/futures/market-statistics/historical-data/futures): its script lists every contract
at www-api.cboe.com/us/futures/market_statistics/historical_data/product/list/VX/ (JSON: expiry, M monthly or W
weekly, file path on cdn.cboe.com). Files ``VX_<expiry YYYY-MM-DD>.csv`` from January 2013 on, columns Trade Date,
Futures, Open, High, Low, Close, Settle, Change, Total Volume, EFP, Open Interest; on the expiry date Settle is the
final settlement value. Three facts of the real files that a reader must not miss:

* **Zero means "none".** A day without a trade has Open/High/Low/Close 0, and a day without a settlement has Settle 0.
  VIX futures do not trade at zero, so every zero price is read as missing (counted in the manifest).
* **On a day without a trade High and Low are quotes, not trades.** They look like the highest bid and the lowest
  offer (Cboe states it nowhere on the page): High is below Low on 3,549 of the 6,212 untraded rows that carry both,
  and on none of the 37,032 traded rows. Open, high, low and close are therefore missing here on a day with no
  volume (``untraded_rows_with_quotes`` in the manifest); the raw files keep the quotes.
* **The 2013 files carry no settles at all** (Settle 0 every day). The page's settlement archive
  (.../historical-data/settlement-archive) links the same twelve contracts as ``CFE_<month code><yy>_VX.csv`` with
  settles and with the 2012 sessions: a missing settle is taken from there (``settle_source = archive``), and rows the
  current file lacks are added. Where both carry a settle they must agree to half a tick, else the pair is counted.

``cfevoloi.csv`` (linked on the same page) holds CFE's own daily totals over all contracts of a product: the columns
VOLATILITY INDEX VOLUME and VOLATILITY INDEX OI become the table ``exchange_totals``, used only to check that no
contract file is missing.

Put the contract list into the drop as ``vx_list.json``: it gives each contract its type (``duration_type``) and the
archive files their expiry. Without it the type is missing and an archive file's expiry is its last trade date.

Terms (data menu of 2026-12-11, quoting https://www.cboe.com/terms/): one copy "for your personal non-commercial
use", no redistribution. Nothing from Cboe, raw or derived series, is committed or published: the files stay in the
git-ignored lake, and the verifier's committed report holds counts, shares and dates, not prices.
"""

from __future__ import annotations

import io
import json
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
VX_LIST_URL = "https://www-api.cboe.com/us/futures/market_statistics/historical_data/product/list/VX/"
VX_LIST = "vx_list.json"
TOTALS = "cfevoloi.csv"
TOTALS_COLUMNS = {
    "volatilityindexvolume": "volume",
    "volatilityindexoi": "open_interest",
}
MONTH_CODES = "FGHJKMNQUVXZ"
PRICES = ("open", "high", "low", "close", "settle")
HALF_TICK = 0.025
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


def archive_month(path: Path) -> pd.Period | None:
    """``CFE_H13_VX.csv`` -> 2013-03, the contract month of a settlement-archive file."""
    match = re.match(rf"CFE_([{MONTH_CODES}])(\d{{2}})_VX\.csv$", Path(path).name, re.I)
    if not match:
        return None
    month = MONTH_CODES.index(match.group(1).upper()) + 1
    return pd.Period(year=2000 + int(match.group(2)), month=month, freq="M")


def vx_contract_list(path: Path) -> pd.DataFrame:
    """Cboe's own contract list: one row per file with its expiry and type, ``M`` monthly or ``W`` weekly."""
    rows = [c for year in json.loads(Path(path).read_text()).values() for c in year]
    frame = pd.DataFrame(rows)
    missing = {"path", "expire_date", "duration_type"} - set(frame.columns)
    if missing:
        raise ValueError(
            f"{Path(path).name}: the contract list lacks {sorted(missing)}"
        )
    out = pd.DataFrame(
        {
            "file": frame["path"].str.rsplit("/", n=1).str[-1],
            "expiry": dates(frame["expire_date"], ("%Y-%m-%d",), Path(path).name),
            "duration_type": frame["duration_type"].str.strip(),
        }
    )
    if out["file"].duplicated().any():
        raise ValueError(f"{Path(path).name}: a contract file is listed twice")
    return out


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
    for col in PRICES:
        if col in out:
            out[col] = out[col].where(out[col] != 0)
    if "total_volume" in out:
        untraded = ~(out["total_volume"] > 0)
        ranges = [c for c in OHLC if c in out]
        out["quotes"] = untraded & out[ranges].notna().any(axis=1)
        out[ranges] = out[ranges].where(~untraded)
    else:
        out["quotes"] = False
    if "change" in out:
        out["change"] = out["change"].where(out["settle"].notna())
    expiry = vx_expiry(path)
    out.insert(0, "expiry", expiry if expiry is not None else out["trade_date"].max())
    out.insert(
        1, "expiry_source", "file_name" if expiry is not None else "last_trade_date"
    )
    out["source_file"] = path.name
    return out


def parse_totals(path: Path) -> pd.DataFrame:
    """CFE's daily volume and open interest summed over all VIX futures contracts (``trade_date, volume, open_interest``)."""
    raw = _from_header(path, "Date")
    by_key = {_key(c): c for c in raw.columns}
    missing = [k for k in TOTALS_COLUMNS if k not in by_key]
    if missing:
        raise ValueError(f"{path.name}: missing columns {missing}")
    raw = raw[raw[by_key["date"]].str.strip() != ""]
    out = pd.DataFrame(
        {"trade_date": dates(raw[by_key["date"]], DATE_FORMATS, path.name)}
    )
    for key, name in TOTALS_COLUMNS.items():
        out[name] = numbers(raw[by_key[key]], f"{path.name} {name}")
    return out.dropna(how="all", subset=list(TOTALS_COLUMNS.values())).reset_index(
        drop=True
    )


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


def _fill_from_archive(
    current: pd.DataFrame, archive: pd.DataFrame
) -> tuple[pd.DataFrame, dict[str, int]]:
    """Settles the current files lack, and rows they do not have, from the settlement archive."""
    key = ["expiry", "trade_date"]
    cur = current.set_index(key)
    arc = archive.set_index(key)
    both = cur.index.intersection(arc.index)
    ours, theirs = cur.loc[both, "settle"], arc.loc[both, "settle"]
    fill = ours.isna() & theirs.notna()
    conflict = ours.notna() & theirs.notna() & ((ours - theirs).abs() > HALF_TICK)
    cols = [c for c in ("settle", "change") if c in cur and c in arc]
    cur.loc[fill[fill].index, cols] = arc.loc[fill[fill].index, cols]
    cur.loc[fill[fill].index, "settle_source"] = "archive"
    added = arc[~arc.index.isin(cur.index) & arc["settle"].notna()]
    out = pd.concat([cur, added]).reset_index()
    return out, {
        "settles_from_archive": int(fill.sum()),
        "rows_added_from_archive": int(len(added)),
        "archive_settle_conflicts": int(conflict.sum()),
    }


def parse_vx(root: Path) -> ParsedDrop:
    """Every VX contract file, plus the settlement archive and Cboe's contract list when the drop holds them."""
    files: list[Path] = []
    lists = find_files(root, [VX_LIST])
    contracts = vx_contract_list(lists[-1]) if lists else None
    files += lists[-1:]
    kinds = (
        {}
        if contracts is None
        else dict(zip(contracts["file"], contracts["duration_type"]))
    )
    monthly = (
        {}
        if contracts is None
        else {
            e.to_period("M"): e
            for e in contracts.loc[contracts["duration_type"] == "M", "expiry"]
        }
    )
    frames, old, unlisted = [], [], 0
    for path in find_files(root, ["vx_*.csv"]):
        part = parse_vx_file(path)
        part["duration_type"] = kinds.get(path.name)
        unlisted += int(contracts is not None and path.name not in kinds)
        frames.append(part)
        files.append(path)
    for path in find_files(root, ["cfe_*_vx.csv"]):
        part = parse_vx_file(path)
        expiry = monthly.get(archive_month(path))
        if expiry is not None:
            part["expiry"], part["expiry_source"] = expiry, "contract_list"
            part["duration_type"] = "M"
        old.append(part)
        files.append(path)
    if not frames and not old:
        raise ValueError("no VX_<expiry>.csv or CFE_<month><yy>_VX.csv files")
    counts = {
        "settles_from_archive": 0,
        "rows_added_from_archive": 0,
        "archive_settle_conflicts": 0,
    }
    frame = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()
    dup = 0
    if len(frame):
        mask = frame.duplicated(["expiry", "trade_date"], keep="last")
        dup, frame = int(mask.sum()), frame[~mask]
        frame["settle_source"] = (
            frame["settle"].notna().map({True: "file", False: None})
        )
    if old:
        archive = pd.concat(old, ignore_index=True).drop_duplicates(
            ["expiry", "trade_date"], keep="last"
        )
        archive["settle_source"] = (
            archive["settle"].notna().map({True: "archive", False: None})
        )
        frame, counts = (
            _fill_from_archive(frame, archive) if len(frame) else (archive, counts)
        )
    frame = frame.sort_values(["expiry", "trade_date"]).reset_index(drop=True)
    quotes = int(frame.pop("quotes").sum())
    tables = {"settlements": frame}
    for path in find_files(root, [TOTALS])[-1:]:
        tables["exchange_totals"] = parse_totals(path)
        files.append(path)
    return ParsedDrop(
        tables=tables,
        files=files,
        time_col={"settlements": "trade_date"},
        anomalies={
            "duplicate_rows": dup,
            "rows_without_settle": int(frame["settle"].isna().sum()),
            "untraded_rows_with_quotes": quotes,
            "expiry_from_last_trade_date": int(
                frame.loc[
                    frame["expiry_source"] == "last_trade_date", "expiry"
                ].nunique()
            ),
            "files_not_in_contract_list": unlisted,
            **counts,
        },
        notes={
            "contracts": int(frame["expiry"].nunique()),
            "monthly": int(
                frame.loc[frame["duration_type"] == "M", "expiry"].nunique()
            ),
            "weekly": int(frame.loc[frame["duration_type"] == "W", "expiry"].nunique()),
        },
    )
