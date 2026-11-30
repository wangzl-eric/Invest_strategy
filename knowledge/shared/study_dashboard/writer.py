"""Write a study's report data in the shapes the study-dashboard skeleton reads.

A study dashboard (see ``TEMPLATE.md`` next to this file) draws every number from attached CSV
files. This module writes those files and refuses the two mistakes that are easy to make:

- **Embargo.** Exploratory work uses no data after ``EXPLORATORY_CUTOFF`` (the owner's rule DX42:
  2025-10-01 onward stays untouched for any strategy's final run). Any date column, or a date index,
  that runs past the cutoff raises. Calendar labels count too: a ``W-FRI`` or month-end resample
  labels the last bucket after the last observation, so clip the label (``clip_period_labels``).
- **Size.** The dashboard refuses an attached file over 8 MB.

Three shapes cover what the skeleton draws:

``facts``   long table ``table, key, field, value``. One row per figure quoted in the text, a
            tile or a small table; the page finds a value with ``data-where="table=..&key=..&field=.."``.
``series``  one row per date, one column per line on a chart (``date`` first).
``table``   any tidy frame: one row per thing, the key column first.

Each write is recorded in ``report_manifest.json`` (title, description, rows, sha256), which is what
you copy into the dashboard's dataset documents when you attach the files.

Example::

    from knowledge.shared.study_dashboard.writer import ReportWriter

    rw = ReportWriter(STUDY / "data" / "report")
    rw.facts("study_facts", {"headline": {"vix_median": {"value": 17.6}}}, title="Study statistics",
             description="Summary statistics from vix_study.py.")
    rw.series("weekly", weekly_frame, title="Weekly vol and correlations", description="...")
    rw.close()
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Iterable, Mapping

import numpy as np
import pandas as pd

EXPLORATORY_CUTOFF = pd.Timestamp("2025-09-30")  # DX42 fixed cutoff, live 2026-11-30
MAX_BYTES = 8 * 1024 * 1024
DATE_NAMES = {"date", "day", "week", "month", "session_date", "peak_date"}

Facts = Mapping[str, Mapping[str, Mapping[str, object]]]


def flatten_facts(nested: Facts) -> pd.DataFrame:
    """``{table: {key: {field: value}}}`` -> long ``table, key, field, value`` frame."""
    rows = [
        (t, str(k), str(f), v)
        for t, keys in nested.items()
        for k, fields in keys.items()
        for f, v in fields.items()
    ]
    return pd.DataFrame(rows, columns=["table", "key", "field", "value"])


def clip_period_labels(
    index: pd.DatetimeIndex, last_obs: pd.Timestamp
) -> pd.DatetimeIndex:
    """Replace period-end labels that fall after the last observation with that observation's date."""
    return pd.DatetimeIndex(np.where(index > last_obs, last_obs, index))


class EmbargoError(ValueError):
    """A report file would show dates after the exploratory cutoff."""


class ReportWriter:
    def __init__(
        self,
        out_dir: Path | str,
        cutoff: pd.Timestamp | str | None = EXPLORATORY_CUTOFF,
        digits: int = 4,
    ):
        self.out = Path(out_dir)
        self.out.mkdir(parents=True, exist_ok=True)
        self.cutoff = pd.Timestamp(cutoff) if cutoff is not None else None
        self.digits = digits
        self.manifest: dict[str, dict] = {}

    # -- shapes ---------------------------------------------------------------------------------
    def facts(
        self,
        name: str,
        facts: Facts | pd.DataFrame | Iterable[tuple],
        *,
        title: str,
        description: str,
    ) -> Path:
        if isinstance(facts, pd.DataFrame):
            frame = facts
        elif isinstance(facts, Mapping):
            frame = flatten_facts(facts)
        else:
            frame = pd.DataFrame(
                list(facts), columns=["table", "key", "field", "value"]
            )
        missing = {"table", "key", "field", "value"} - set(frame.columns)
        if missing:
            raise ValueError(
                f"facts need columns table, key, field, value; missing {sorted(missing)}"
            )
        dup = frame.duplicated(["table", "key", "field"])
        if dup.any():
            raise ValueError(
                f"duplicate facts: {frame.loc[dup, ['table', 'key', 'field']].values.tolist()[:5]}"
            )
        frame = frame.assign(value=[self._round(v) for v in frame["value"]])
        self._check_fact_dates(frame)
        return self._write(
            name, frame[["table", "key", "field", "value"]], title, description
        )

    def series(
        self,
        name: str,
        frame: pd.DataFrame,
        *,
        title: str,
        description: str,
        date_col: str = "date",
    ) -> Path:
        out = frame.copy()
        if isinstance(out.index, pd.DatetimeIndex):
            out = out.rename_axis(date_col).reset_index()
        if date_col not in out.columns:
            raise ValueError(
                f"series '{name}' needs a '{date_col}' column or a DatetimeIndex"
            )
        out[date_col] = pd.to_datetime(out[date_col])
        out = out.sort_values(date_col)
        return self._write(name, out, title, description)

    def table(
        self, name: str, frame: pd.DataFrame, *, title: str, description: str
    ) -> Path:
        return self._write(name, frame.reset_index(drop=True), title, description)

    def close(self) -> Path:
        path = self.out / "report_manifest.json"
        path.write_text(json.dumps(self.manifest, indent=1, sort_keys=True) + "\n")
        return path

    # -- checks and output ----------------------------------------------------------------------
    def _round(self, v):
        if isinstance(v, (float, np.floating)):
            return None if not np.isfinite(v) else round(float(v), self.digits)
        if isinstance(v, (np.integer,)):
            return int(v)
        return v

    def _check_dates(self, name: str, frame: pd.DataFrame) -> None:
        if self.cutoff is None:
            return
        for col in frame.columns:
            s = frame[col]
            if (
                pd.api.types.is_datetime64_any_dtype(s)
                or str(col).lower() in DATE_NAMES
            ):
                d = pd.to_datetime(s, errors="coerce")
                late = d > self.cutoff
                if late.any():
                    raise EmbargoError(
                        f"{name}.{col}: {int(late.sum())} date(s) after {self.cutoff.date()}, "
                        f"latest {d[late].max().date()}"
                    )

    def _check_fact_dates(self, frame: pd.DataFrame) -> None:
        if self.cutoff is None:
            return
        for col in ["key", "value"]:
            text = frame[col].astype(str)
            d = pd.to_datetime(
                text.where(text.str.fullmatch(r"\d{4}-\d{2}-\d{2}")), errors="coerce"
            )
            if (d > self.cutoff).any():
                raise EmbargoError(
                    f"facts.{col}: date {d[d > self.cutoff].max().date()} after {self.cutoff.date()}"
                )

    def _write(
        self, name: str, frame: pd.DataFrame, title: str, description: str
    ) -> Path:
        self._check_dates(name, frame)
        frame = frame.copy()
        for col in frame.columns:
            if pd.api.types.is_datetime64_any_dtype(frame[col]):
                frame[col] = frame[col].dt.strftime("%Y-%m-%d")
            elif pd.api.types.is_float_dtype(frame[col]):
                frame[col] = frame[col].round(self.digits)
        path = self.out / f"{name}.csv"
        frame.to_csv(path, index=False, lineterminator="\n")
        size = path.stat().st_size
        if size > MAX_BYTES:
            path.unlink()
            raise ValueError(
                f"{name}.csv is {size / 1e6:.1f} MB; the dashboard accepts at most 8 MB"
            )
        self.manifest[name] = {
            "file": path.name,
            "title": title,
            "description": description,
            "rows": len(frame),
            "columns": list(map(str, frame.columns)),
            "bytes": size,
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        }
        return path
