"""Ken French Data Library factor files, parsed from a local folder (G106). This module has no network code.

Files (links on https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/data_library.html, read 2026-12-12; relative
to https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/):

  ftp/F-F_Research_Data_Factors_CSV.zip              -> ff3_monthly + ff3_annual
  ftp/F-F_Research_Data_Factors_daily_CSV.zip        -> ff3_daily
  ftp/F-F_Research_Data_5_Factors_2x3_CSV.zip        -> ff5_monthly + ff5_annual
  ftp/F-F_Research_Data_5_Factors_2x3_daily_CSV.zip  -> ff5_daily
  ftp/F-F_Momentum_Factor_CSV.zip                    -> mom_monthly + mom_annual
  ftp/F-F_Momentum_Factor_daily_CSV.zip              -> mom_daily

The zip or the CSV inside it may be dropped. Stated on the pages: missing data are -99.99 or -999 (data_library.html);
Rm-Rf is the CRSP value-weight market return minus the one-month Treasury bill rate (Ibbotson to May 2024, the ICE
BofA US 1-Month Treasury Bill Index from June 2024; Data_Library/f-f_factors.html); 3 factors monthly from July 1926
and daily from 1 July 1926; 5 factors monthly from July 1963; momentum monthly from January 1927. From the January
2025 release the library uses CRSP's CIZ files, so monthly returns compound daily returns and the history before
2025 changed with it: keep each download's raw copy.

Layout (confirmed on the real files, 2026-12-13): a text preamble, then blocks: a header line whose first cell is empty
and the others are factor names (``,Mkt-RF,SMB,HML,RF``), then rows whose first cell is the date: ``YYYYMMDD`` (daily),
``YYYYMM`` (monthly) or ``YYYY`` (the annual block after "Annual Factors: January-December"). Values are percent with
two decimals, stored as decimals (/100); the verifier checks the scale. The parser refuses a block with a row of the
wrong width or a mixed date width, and a file with two blocks of one frequency.

Two decimals are fine for a factor return and coarse for the daily bill rate: RF is rounded to 0.01% a day, so it can
be off by 0.005% a day. The daily file's preamble defines that rate as the simple daily rate that compounds to the
month's bill return over its trading days; :func:`..pipelines.ingest_ken_french.load_daily_rf` rebuilds it from the
monthly file.

Licence: the pages carry "Copyright Eugene F. Fama and Kenneth R. French" and, as read on 2026-12-24, do not allow
redistribution in any form (on 2026-12-12 no terms were found). The files stay in the git-ignored lake and nothing
downloaded is committed.
"""

from __future__ import annotations

import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

from alpha_research.quant_data.connectors.local_files import (
    ParsedDrop,
    find_files,
    normalised_stem,
)

LIBRARY_URL = "https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/"
#: normalised file stem (``_CSV`` dropped) -> factor set
FILES = {
    "ffresearchdatafactors": "ff3",
    "ffresearchdatafactorsdaily": "ff3",
    "ffresearchdata5factors2x3": "ff5",
    "ffresearchdata5factors2x3daily": "ff5",
    "ffmomentumfactor": "mom",
    "ffmomentumfactordaily": "mom",
}
SENTINELS = (-99.99, -999.0)
FREQ_BY_WIDTH = {8: "daily", 6: "monthly", 4: "annual"}


def factor_set(path: Path) -> str | None:
    stem = normalised_stem(path)
    if stem.endswith("csv"):
        stem = stem[: -len("csv")]
    return FILES.get(stem)


def read_text(path: Path) -> str:
    """The CSV text, from the CSV itself or the one CSV inside a zip."""
    if path.suffix.lower() == ".zip":
        with zipfile.ZipFile(path) as z:
            members = [
                n
                for n in z.namelist()
                if n.lower().endswith(".csv") and not n.startswith("__MACOSX")
            ]
            if len(members) != 1:
                raise ValueError(
                    f"{path.name}: expected one CSV inside, found {members}"
                )
            raw = z.read(members[0])
    else:
        raw = path.read_bytes()
    return raw.decode("latin-1")


def _cells(line: str) -> list[str]:
    cells = [c.strip() for c in line.split(",")]
    while len(cells) > 1 and cells[-1] == "":  # a trailing comma
        cells.pop()
    return cells


def _is_number(text: str) -> bool:
    try:
        float(text)
    except ValueError:
        return False
    return True


def parse_blocks(text: str, where: str) -> dict[str, pd.DataFrame]:
    """frequency -> long frame ``date, series, value`` (decimal), one block per frequency."""
    lines = text.splitlines()
    blocks: dict[str, pd.DataFrame] = {}
    i = 0
    while i < len(lines):
        cells = _cells(lines[i])
        is_header = (
            len(cells) >= 2
            and cells[0] == ""
            and all(cells[1:])
            and not any(_is_number(c) for c in cells[1:])
        )
        if not is_header:
            i += 1
            continue
        header, rows, j = cells[1:], [], i + 1
        while j < len(lines):
            row = _cells(lines[j])
            if not row[0].isdigit():
                break
            rows.append(row)
            j += 1
        i = j
        if not rows:
            continue
        widths = {len(r[0]) for r in rows}
        if len(widths) != 1 or next(iter(widths)) not in FREQ_BY_WIDTH:
            raise ValueError(
                f"{where}: a block mixes or misses date widths {sorted(widths)}"
            )
        freq = FREQ_BY_WIDTH[widths.pop()]
        if freq in blocks:
            raise ValueError(f"{where}: two {freq} blocks")
        short = [r[0] for r in rows if len(r) != len(header) + 1]
        if short:
            raise ValueError(
                f"{where}: {len(short)} {freq} rows do not have {len(header)} values, first {short[0]}"
            )
        stamps = pd.Series([r[0] for r in rows])
        if freq == "daily":
            when = pd.to_datetime(stamps, format="%Y%m%d")
        elif freq == "monthly":
            when = pd.to_datetime(stamps, format="%Y%m") + pd.offsets.MonthEnd(0)
        else:
            when = pd.to_datetime(stamps, format="%Y") + pd.offsets.YearEnd(0)
        values = np.array([[float(x) for x in r[1:]] for r in rows], dtype="float64")
        wide = pd.DataFrame(values, columns=header)
        wide.insert(0, "date", when.to_numpy())
        long = wide.melt(id_vars="date", var_name="series", value_name="value")
        blocks[freq] = long
    if not blocks:
        raise ValueError(f"{where}: no factor block found")
    return blocks


def parse_folder(root: Path) -> ParsedDrop:
    """Every factor file under ``root`` (zip or CSV); unknown files are listed and skipped."""
    tables: dict[str, pd.DataFrame] = {}
    files: list[Path] = []
    skipped: list[str] = []
    anomalies: dict[str, int] = {}
    for path in find_files(root, ["*.zip", "*.csv"]):
        kind = factor_set(path)
        if kind is None:
            skipped.append(path.name)
            continue
        for freq, long in parse_blocks(read_text(path), path.name).items():
            name = f"{kind}_{freq}"
            if name in tables:
                raise ValueError(
                    f"two files give {name}: drop either the zip or the CSV, not both"
                )
            sentinel = long["value"].isin(SENTINELS)
            anomalies[f"{name}_missing_sentinels"] = int(sentinel.sum())
            long.loc[sentinel, "value"] = np.nan
            long["value"] = long["value"] / 100.0
            tables[name] = long.sort_values(["series", "date"]).reset_index(drop=True)
        files.append(path)
    if not tables:
        raise ValueError(
            "no Fama/French factor files found (see the file list in the connector docstring)"
        )
    return ParsedDrop(
        tables=tables,
        files=files,
        time_col={t: "date" for t in tables},
        anomalies=anomalies,
        notes={"skipped_files": skipped},
    )
