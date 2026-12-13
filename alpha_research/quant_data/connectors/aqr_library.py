"""AQR Data Library workbooks, parsed from a local folder (G106). This module has no network code.

Files: the Excel download on each dataset page https://www.aqr.com/Insights/Datasets/<name> (read 2026-12-12), at
https://www.aqr.com/-/media/AQR/Documents/Insights/Data-Sets/<name>.xlsx:

  Time-Series-Momentum-Factors-Monthly            -> tsmom_monthly    (from January 1985; 58 instruments)
  Century-of-Factor-Premia-Monthly                -> century_monthly
  Value-and-Momentum-Everywhere-Factors-Monthly   -> vme_monthly      (from January 1972)
  Betting-Against-Beta-Equity-Factors-Monthly     -> bab_monthly
  Betting-Against-Beta-Equity-Factors-Daily       -> bab_daily
  Quality-Minus-Junk-Factors-Monthly              -> qmj_monthly

No page states the sheet or column names. Layout: ASSUMED. Each data sheet has description rows, then a header row
whose first filled cell is ``DATE``, then one row per period with the date in that column and one return per series
column, until the first row without a date. Returns are ASSUMED to be decimals (0.0123 = 1.23%); the verifier checks
the scale. Sheets without a DATE row (sources, disclosures) are skipped and listed in the manifest. A cell that is
neither blank nor a number makes the parse fail.

Revisions: AQR recomputes the whole history at each monthly update (about two months' lag); only the "original
paper" files are static (https://www.aqr.com/Insights/Datasets/About-the-AQR-Data-Library). These series are not
point in time: use them as realised factor returns, never as a signal dated before its release. Every ingest keeps
its files in raw under a new stamp, so vintages can be compared.

Licence: AQR asks users to cite "AQR Capital Management, LLC." Its Terms of Use (https://www.aqr.com/Terms-of-Use,
December 2023) forbid copying, distributing or republishing site content without AQR's prior written consent. So
the files, and every value in them, stay in the git-ignored lake: never commit them, never paste their rows into a
report or a message (aggregate statistics only), and cite AQR wherever a result uses them.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

import pandas as pd

from alpha_research.quant_data.connectors.local_files import (
    ParsedDrop,
    dates,
    find_files,
    normalised_stem,
    numbers,
)

DATASETS_URL = "https://www.aqr.com/Insights/Datasets/"
FILE_URL = "https://www.aqr.com/-/media/AQR/Documents/Insights/Data-Sets/{name}.xlsx"
#: normalised file stem -> table
FILES = {
    "timeseriesmomentumfactorsmonthly": "tsmom_monthly",
    "centuryoffactorpremiamonthly": "century_monthly",
    "valueandmomentumeverywherefactorsmonthly": "vme_monthly",
    "bettingagainstbetaequityfactorsmonthly": "bab_monthly",
    "bettingagainstbetaequityfactorsdaily": "bab_daily",
    "qualityminusjunkfactorsmonthly": "qmj_monthly",
}
DATE_FORMATS = ("%m/%d/%Y", "%Y-%m-%d", "%Y-%m-%d %H:%M:%S")


def table_for(path: Path) -> str | None:
    return FILES.get(normalised_stem(path))


def _header_row(raw: pd.DataFrame) -> tuple[int, int] | None:
    """(row, column) of the first cell reading DATE, looking only at each row's first filled cell."""
    for i in range(len(raw)):
        filled = raw.iloc[i].dropna()
        if len(filled) and str(filled.iloc[0]).strip().upper() == "DATE":
            return i, raw.columns.get_loc(filled.index[0])
    return None


def _as_dates(cells: pd.Series, where: str) -> pd.Series:
    """Excel date cells come back as datetimes, a bare Excel serial number as a number (days from 1899-12-30);
    text cells are read with :data:`DATE_FORMATS`."""
    is_dt = cells.map(lambda v: isinstance(v, (datetime, pd.Timestamp)))
    is_num = cells.map(
        lambda v: isinstance(v, (int, float)) and not isinstance(v, bool)
    )
    is_text = ~is_dt & ~is_num
    out = pd.Series(pd.NaT, index=cells.index, dtype="datetime64[ns]")
    if is_dt.any():
        out[is_dt] = pd.to_datetime(cells[is_dt].tolist())
    if is_num.any():
        out[is_num] = pd.to_datetime(
            cells[is_num].astype(float), unit="D", origin="1899-12-30"
        )
    if is_text.any():
        out[is_text] = dates(cells[is_text].astype(str), DATE_FORMATS, where)
    return out


def parse_sheet(raw: pd.DataFrame, where: str) -> pd.DataFrame | None:
    """One sheet read with ``header=None`` -> long ``date, series, value``; None when it has no DATE row."""
    found = _header_row(raw)
    if found is None:
        return None
    row, col = found
    header = raw.iloc[row]
    body = raw.iloc[row + 1 :]
    no_date = body.iloc[:, col].isna()
    if no_date.any():
        body = body.iloc[: int(no_date.to_numpy().argmax())]
    if body.empty:
        return None
    when = _as_dates(body.iloc[:, col], where)
    frames = []
    for j in range(raw.shape[1]):
        name = header.iloc[j]
        if j == col or pd.isna(name) or not str(name).strip():
            continue
        values = numbers(
            body.iloc[:, j].astype("string"), f"{where} {str(name).strip()!r}"
        )
        frames.append(
            pd.DataFrame(
                {
                    "date": when.to_numpy(),
                    "series": str(name).strip(),
                    "value": values.to_numpy(),
                }
            )
        )
    if not frames:
        return None
    long = pd.concat(frames, ignore_index=True).dropna(subset=["value"])
    dup = long.duplicated(["date", "series"])
    if dup.any():
        raise ValueError(
            f"{where}: {int(dup.sum())} repeated date/series pairs (two columns with one name?)"
        )
    return long


def parse_workbook(path: Path) -> tuple[pd.DataFrame, list[str]]:
    """Every data sheet of one workbook -> long ``date, sheet, series, value``, plus the skipped sheet names."""
    book = pd.read_excel(path, sheet_name=None, header=None, engine="openpyxl")
    parts, skipped = [], []
    for sheet, raw in book.items():
        long = parse_sheet(raw, f"{path.name} [{sheet}]")
        if long is None:
            skipped.append(sheet)
            continue
        long.insert(1, "sheet", sheet)
        parts.append(long)
    if not parts:
        raise ValueError(f"{path.name}: no sheet has a DATE header row")
    return pd.concat(parts, ignore_index=True), skipped


def parse_folder(root: Path) -> ParsedDrop:
    """Every known AQR workbook under ``root``; other files are listed and skipped."""
    tables: dict[str, pd.DataFrame] = {}
    files: list[Path] = []
    notes: dict[str, object] = {"skipped_files": [], "skipped_sheets": {}}
    for path in find_files(root, ["*"]):
        table = table_for(path) if path.suffix.lower() == ".xlsx" else None
        if table is None:
            notes["skipped_files"].append(path.name)
            continue
        if table in tables:
            raise ValueError(
                f"two files give {table}: keep one download of each dataset"
            )
        long, skipped = parse_workbook(path)
        tables[table] = long.sort_values(["sheet", "series", "date"]).reset_index(
            drop=True
        )
        notes["skipped_sheets"][table] = skipped
        files.append(path)
    if not tables:
        raise ValueError(
            "no AQR workbooks found (see the file list in the connector docstring)"
        )
    return ParsedDrop(
        tables=tables,
        files=files,
        time_col={t: "date" for t in tables},
        notes={
            **notes,
            "series_per_table": {
                t: int(f[["sheet", "series"]].drop_duplicates().shape[0])
                for t, f in tables.items()
            },
        },
    )
