"""pysystemtrade futures CSVs, parsed from a local folder (G106). This module has no network code.

Source: the pysystemtrade repository, https://github.com/pst-group/pysystemtrade (branch ``develop``), folder
``data/futures/``. The layouts below were read from the repository's own reader and writer code on 2026-12-12
(paths relative to the repository root). What that code does not state is marked ASSUMED; the parser refuses a file
that breaks a stated rule rather than guessing.

  adjusted_prices_csv/<CODE>.csv   index ``DATETIME``, one column ``price``        (sysdata/csv/csv_adjusted_prices.py)
  multiple_prices_csv/<CODE>.csv   index ``DATETIME``; PRICE, CARRY, FORWARD, PRICE_CONTRACT, CARRY_CONTRACT,
                                   FORWARD_CONTRACT (sysdata/csv/csv_multiple_prices.py, sysobjects/multiple_prices.py;
                                   the written column order is not stated, so columns are matched by name)
  roll_calendars_csv/<CODE>.csv    index ``DATE_TIME``; current_contract, next_contract, carry_contract
                                   (sysdata/csv/csv_roll_calendars.py, sysobjects/roll_calendars.py)
  fx_prices_csv/<PAIR>.csv         index ``DATETIME`` and one price column: ASSUMED (the FX reader was not read)

One file per instrument, named ``<instrument code>.csv``.

Timestamps: the repository's reader takes the first 19 characters as ``%Y-%m-%d %H:%M:%S``, falling back to
``%Y-%m-%d`` (syscore/pandas/pdutils.py); the writers use pandas' default format. Whether daily rows carry a time
such as 23:00:00, and whether a file mixes daily and intraday rows, is not stated: every row is kept with its own
timestamp (``ts``, naive, as written) and ``session_date`` is its calendar date. The loader's ``daily=True`` keeps
the last row of each date.

Contracts are ``yyyymmdd`` strings (docstrings; read with ``str_of_int``). A day of ``00`` for a monthly contract is
ASSUMED possible; only the first six digits (year, month) are used to match our own contracts.

Adjusted prices are a Panama stitch of the multiple prices (sysobjects/adjusted_prices.py): when PRICE_CONTRACT
changes, every earlier adjusted value moves by the previous row's FORWARD minus its PRICE. On a row without a roll the
adjusted price therefore moves exactly as PRICE does, which the verifier checks.

Licence: the repository's code is GPL-3.0. Where the price data come from and on what terms is not stated on the
pages read (UNVERIFIED). The files live only in the git-ignored lake; nothing downloaded is ever committed.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from alpha_research.quant_data.connectors.local_files import (
    MISSING_TEXT,
    ParsedDrop,
    dates,
    numbers,
)

REPO_URL = "https://github.com/pst-group/pysystemtrade"
TIME_FORMATS = ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d")

#: table -> (folder in data/futures, index column, value columns; None = exactly one price column)
TABLES: dict[str, tuple[str, str, tuple[str, ...] | None]] = {
    "adjusted": ("adjusted_prices_csv", "DATETIME", ("price",)),
    "multiple": (
        "multiple_prices_csv",
        "DATETIME",
        (
            "PRICE",
            "CARRY",
            "FORWARD",
            "PRICE_CONTRACT",
            "CARRY_CONTRACT",
            "FORWARD_CONTRACT",
        ),
    ),
    "roll_calendar": (
        "roll_calendars_csv",
        "DATE_TIME",
        ("current_contract", "next_contract", "carry_contract"),
    ),
    "fx": ("fx_prices_csv", "DATETIME", None),
}
CONTRACT_COLUMNS = {
    "price_contract",
    "carry_contract",
    "forward_contract",
    "current_contract",
    "next_contract",
}


def contracts(text: pd.Series, where: str) -> pd.Series:
    """``20100900`` / ``"20100900"`` / ``"20100900.0"`` -> ``"20100900"``; blank -> missing.

    Anything that is not eight digits with a month 01-12 raises.
    """
    txt = text.astype("string").str.strip()
    empty = txt.isna() | txt.isin(MISSING_TEXT)
    txt = txt.str.replace(r"\.0+$", "", regex=True)
    shape_ok = txt.str.fullmatch(r"\d{8}").fillna(False)
    month = pd.to_numeric(txt.str.slice(4, 6), errors="coerce")
    ok = empty | (shape_ok & month.between(1, 12))
    if not ok.all():
        raise ValueError(
            f"{where}: {int((~ok).sum())} contracts are not yyyymmdd, first {txt[~ok].iloc[0]!r}"
        )
    return txt.where(~empty).astype(object).where(~empty, None)


def parse_file(path: Path, table: str) -> pd.DataFrame:
    """One instrument's file -> ``ts, session_date`` + the table's value columns (lower case)."""
    _, index_col, columns = TABLES[table]
    raw = pd.read_csv(path, dtype=str, keep_default_na=False)
    by_name = {c.strip().upper(): c for c in raw.columns}
    if index_col not in by_name:
        raise ValueError(f"{path.name}: no {index_col} column, got {list(raw.columns)}")
    if columns is None:
        others = [c for c in raw.columns if c.strip().upper() != index_col]
        if len(others) != 1:
            raise ValueError(f"{path.name}: expected one price column, got {others}")
        wanted = {others[0]: "price"}
    else:
        missing = [c for c in columns if c.upper() not in by_name]
        if missing:
            raise ValueError(
                f"{path.name}: missing columns {missing}, got {list(raw.columns)}"
            )
        wanted = {by_name[c.upper()]: c.lower() for c in columns}

    stamp = raw[by_name[index_col]].astype("string").str.strip().str.slice(0, 19)
    out = pd.DataFrame({"ts": dates(stamp, TIME_FORMATS, path.name)})
    out["session_date"] = out["ts"].dt.normalize()
    for source, name in wanted.items():
        where = f"{path.name} {source}"
        if name in CONTRACT_COLUMNS:
            out[name] = contracts(raw[source], where)
        else:
            out[name] = numbers(raw[source], where)
    return out


def parse_folder(root: Path) -> ParsedDrop:
    """Every ``<folder>/<CODE>.csv`` under ``root`` (any depth: the whole ``data/futures`` tree or just the folders)."""
    root = Path(root)
    if not root.is_dir():
        raise FileNotFoundError(
            f"no folder {root.name!r} to read: put the files in it first"
        )
    tables: dict[str, pd.DataFrame] = {}
    files: list[Path] = []
    anomalies: dict[str, int] = {}
    notes: dict[str, object] = {}
    for table, (folder, _, _) in TABLES.items():
        paths = sorted(
            p
            for p in root.rglob("*")
            if p.is_file() and p.suffix.lower() == ".csv" and p.parent.name == folder
        )
        notes[f"{table}_files"] = len(paths)
        if not paths:
            continue
        frames = []
        for path in paths:
            part = parse_file(path, table)
            part.insert(0, "instrument", path.stem)
            frames.append(part)
            files.append(path)
        frame = pd.concat(frames, ignore_index=True)
        dup = frame.duplicated(["instrument", "ts"], keep="last")
        anomalies[f"{table}_duplicate_rows"] = int(dup.sum())
        frame = frame[~dup].sort_values(["instrument", "ts"]).reset_index(drop=True)
        several = frame.groupby(["instrument", "session_date"]).size()
        anomalies[f"{table}_dates_with_several_rows"] = int((several > 1).sum())
        tables[table] = frame
    if "adjusted" not in tables and "multiple" not in tables:
        raise ValueError(
            "no adjusted_prices_csv or multiple_prices_csv files: copy data/futures/ from the repository"
        )
    if "multiple" in tables:
        m = tables["multiple"]
        anomalies["multiple_price_missing"] = int(m["price"].isna().sum())
        anomalies["multiple_price_not_positive"] = int((m["price"] <= 0).sum())
    if "adjusted" in tables and "multiple" in tables:
        lonely = set(tables["adjusted"]["instrument"]) - set(
            tables["multiple"]["instrument"]
        )
        anomalies["adjusted_without_multiple"] = len(lonely)
    return ParsedDrop(
        tables=tables,
        files=files,
        partition={t: "instrument" for t in tables},
        time_col={t: "session_date" for t in tables},
        anomalies=anomalies,
        notes=notes,
    )
