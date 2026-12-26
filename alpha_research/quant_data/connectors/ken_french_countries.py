"""Ken French's country market file, read from a local folder (G297). This module has no network code.

File: ``ftp/F-F_International_Countries.zip`` of the data library (the version *with* dividends; the
``_Wout_Div`` file is refused). Kept: the monthly value-weighted market return (column ``Mkt``) in **local
currency** of Australia, Canada, Germany, France and the UK, from the section that holds all firms with
book-to-market data (not the one that requires all four ratios). Stored as decimals; -99.99 and -999 are missing.

**The layout is ASSUMED: no copy of the file has been opened.** Assumed: one text file per country inside the zip
(``Austrlia.Dat``, ``Canada.Dat``, ``France.Dat``, ``Germany.Dat``, ``UK.Dat``); sections of text lines followed by
rows ``YYYYMM value value ...``; the text above a section says the currency, the weighting and the data
requirement; the first value column is headed ``Mkt``. Nothing is guessed: the reader refuses a file in which no
section, or more than one, says all of this in its own header lines. ``ingest_ken_french_countries --headers``
prints the header lines and row dates (never a value), so that the patterns below can be corrected before any
value is read.

Licence: copyright Eugene F. Fama and Kenneth R. French; the data may not be redistributed in any form. The file
and its values stay in the git-ignored lake; the repository holds aggregate numbers only.
"""

from __future__ import annotations

import re
import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

import numpy as np
import pandas as pd

from alpha_research.quant_data.connectors.ken_french import SENTINELS
from alpha_research.quant_data.connectors.local_files import (
    ParsedDrop,
    find_files,
    normalised_stem,
)

ZIP_STEM = "ffinternationalcountries"
TABLE = "monthly_local"
#: country code -> normalised stems of its file inside the zip
COUNTRIES = {
    "AUS": ("austrlia", "australia"),
    "CAN": ("canada",),
    "DEU": ("germany",),
    "FRA": ("france",),
    "GBR": ("uk", "unitedkingdom"),
}

_MONTH = re.compile(r"(19|20)\d\d(0[1-9]|1[0-2])")
_YEAR = re.compile(r"(19|20)\d\d")
_CURRENCY = re.compile(r"\b(local|dollars?|usd)\b", re.I)
_WEIGHT = re.compile(r"\b(value|equal)[- ]?w(eigh)?te?d?\b|\bvw\b|\bew\b", re.I)
_BOOK_ONLY = re.compile(
    r"not\s+re?q(ui?re)?d|firms\s+with\s+(positive\s+)?(book[- ]to[- ]market|b/m|be/me)",
    re.I,
)
_ALL_FOUR = re.compile(r"(data\s+items?|ratios|variables)\s+re?q(ui?re)?d", re.I)
_REQUIREMENT = re.compile(f"{_BOOK_ONLY.pattern}|{_ALL_FOUR.pattern}", re.I)
_NO_DIVIDENDS = re.compile(r"\b(without|excluding|excludes|excl\.?|ex)[\s-]+div", re.I)
_DIVIDENDS = re.compile(r"\b(with|including|includes|incl\.?)[\s-]+div", re.I)


@dataclass
class Block:
    """A run of data rows and the text lines above it."""

    header: list[str]
    rows: list[tuple[str, list[str]]] = field(default_factory=list)

    @property
    def monthly(self) -> bool:
        return bool(self.rows) and len(self.rows[0][0]) == 6

    def _last(self, pattern: re.Pattern) -> Optional[str]:
        hits = [line for line in self.header if pattern.search(line)]
        return hits[-1] if hits else None

    @property
    def currency(self) -> Optional[str]:
        """``local`` or ``dollar`` from the last header line that names one; None when unsaid or both."""
        line = self._last(_CURRENCY)
        if line is None:
            return None
        words = {w.lower() for w in _CURRENCY.findall(line)}
        if words == {"local"}:
            return "local"
        return None if "local" in words else "dollar"

    @property
    def weighting(self) -> Optional[str]:
        line = self._last(_WEIGHT)
        if line is None:
            return None
        words = {m.group(0).lower()[0] for m in _WEIGHT.finditer(line)}
        return {"v": "value", "e": "equal"}[words.pop()] if len(words) == 1 else None

    @property
    def population(self) -> Optional[str]:
        """``book`` (all firms with book-to-market data) or ``all_four`` (all four ratios required)."""
        line = self._last(_REQUIREMENT)
        if line is None:
            return None
        return "book" if _BOOK_ONLY.search(line) else "all_four"

    @property
    def market_first(self) -> bool:
        for line in self.header:
            words = [w.lower() for w in line.replace(",", " ").split()]
            if words and words[0] in ("date", "yyyymm"):
                words = words[1:]
            if words and words[0] in ("mkt", "market"):
                return True
        return False


def shown_header(block: Block) -> list[str]:
    """The header lines with any decimal number blanked: safe to print."""
    return [re.sub(r"-?\d*\.\d+", "#", " ".join(line.split())) for line in block.header]


def _is_number(text: str) -> bool:
    try:
        float(text)
    except ValueError:
        return False
    return True


def split_blocks(text: str, where: str) -> list[Block]:
    """Data rows with the header lines above them. No error message quotes a cell."""
    blocks: list[Block] = []
    header: list[str] = []
    for number, line in enumerate(text.splitlines(), 1):
        # two fixed-width cells can touch: "12.34-99.99"
        cells = [c for c in re.split(r"[\s,]+", re.sub(r"(?<=\d)-", " -", line)) if c]
        if not cells:
            continue
        monthly = len(cells) > 1 and _MONTH.fullmatch(cells[0])
        numeric = len(cells) > 1 and all(_is_number(c) for c in cells[1:])
        if monthly and not numeric:
            raise ValueError(
                f"{where} line {number}: a month row with a cell that is not a number"
            )
        if monthly or (numeric and _YEAR.fullmatch(cells[0])):
            if header or not blocks:
                blocks.append(Block(header))
                header = []
            rows = blocks[-1].rows
            if rows and (
                len(rows[0][0]) != len(cells[0]) or len(rows[0][1]) != len(cells) - 1
            ):
                raise ValueError(
                    f"{where} line {number}: a block mixes date or row widths"
                )
            rows.append((cells[0], cells[1:]))
        else:
            header.append(line.strip())
    if not blocks:
        raise ValueError(f"{where}: no data rows found")
    return blocks


def local_block(blocks: list[Block], where: str) -> Block:
    """The one monthly, value-weighted, local-currency section with all firms that have book-to-market data."""
    monthly = [b for b in blocks if b.monthly]
    seen = " || ".join(" | ".join(shown_header(b)) for b in monthly)
    local = [b for b in monthly if b.currency == "local"]
    if not local:
        raise ValueError(
            f"{where}: no monthly section says local currency in its header; headers: {seen}"
        )
    found = [
        b
        for b in local
        if b.weighting == "value" and b.population == "book" and b.market_first
    ]
    if len(found) != 1:
        raise ValueError(
            f"{where}: {len(found)} local-currency sections say value-weighted, all firms with book-to-market "
            f"data, first column Mkt (need exactly one); headers: {seen}"
        )
    return found[0]


def market_returns(text: str, where: str) -> tuple[pd.Series, dict]:
    """Monthly local-currency market return (decimal, month-end) and what the header said."""
    blocks = split_blocks(text, where)
    lines = [line for b in blocks for line in b.header]
    if any(_NO_DIVIDENDS.search(line) for line in lines):
        raise ValueError(f"{where}: the header says the returns are without dividends")
    block = local_block(blocks, where)
    months = pd.to_datetime([r[0] for r in block.rows], format="%Y%m")
    if not months.is_monotonic_increasing or months.has_duplicates:
        raise ValueError(f"{where}: months repeat or are out of order")
    values = np.array([float(r[1][0]) for r in block.rows])
    missing = np.isin(values, SENTINELS)
    values = np.where(missing, np.nan, values / 100.0)
    said = {
        "currency": "local",
        "weighting": "value",
        "population": "book",
        "dividends": "stated"
        if any(_DIVIDENDS.search(line) for line in lines)
        else "not stated",
        "missing": int(missing.sum()),
        "header": shown_header(block),
    }
    return pd.Series(values, index=months + pd.offsets.MonthEnd(0)), said


def country_members(path: Path) -> tuple[dict[str, str], list[str]]:
    """``{country code: text}`` for the five countries, and the names of the other members."""
    texts: dict[str, str] = {}
    other: list[str] = []
    codes = {alias: code for code, aliases in COUNTRIES.items() for alias in aliases}
    with zipfile.ZipFile(path) as z:
        for name in z.namelist():
            code = codes.get(normalised_stem(Path(name)))
            if code is None or name.startswith("__MACOSX"):
                other.append(name)
                continue
            if code in texts:
                raise ValueError(f"{path.name}: two files for {code}")
            texts[code] = z.read(name).decode("latin-1")
    lacking = sorted(set(COUNTRIES) - set(texts))
    if lacking:
        raise ValueError(
            f"{path.name}: no file for {lacking}; other files: {sorted(other)}"
        )
    return texts, other


def country_zip(root: Path) -> Path:
    zips = find_files(root, ["*.zip"])
    found = [p for p in zips if normalised_stem(p) == ZIP_STEM]
    if len(found) != 1:
        raise ValueError(
            f"need exactly one F-F_International_Countries.zip (with dividends), found {[p.name for p in found]}"
        )
    return found[0]


def parse_folder(root: Path) -> ParsedDrop:
    path = country_zip(root)
    texts, other = country_members(path)
    frames, headers, anomalies = [], {}, {}
    for code in sorted(texts):
        series, said = market_returns(texts[code], code)
        frames.append(
            pd.DataFrame(
                {"date": series.index, "series": code, "value": series.to_numpy()}
            )
        )
        headers[code] = said
        anomalies[f"{code}_missing_sentinels"] = said["missing"]
    return ParsedDrop(
        tables={TABLE: pd.concat(frames, ignore_index=True)},
        files=[path],
        time_col={TABLE: "date"},
        anomalies=anomalies,
        notes={"headers": headers, "skipped_members": sorted(other)},
    )
