"""Research read path for the Parquet lake — the bridge from ingest to research.

``{DATA_LAKE_ROOT}/clean/`` is the source of truth; DuckDB is used as a *query
engine over the Parquet files*, never as a second copy of them. Measured on
``cme_es`` (9.3M rows, 156 MB): importing into a DuckDB table costs 1.66x the
disk and a 7.6 s load step to save 2 ms per query, so the files stay canonical
and every read is a pruned scan.

Two rules make this scale:

1. **Push the partition keys into the predicate.** Datasets are hive-partitioned
   (``year=``/``month=`` for option chains, ``root=`` for futures chains) and the
   readers translate a date range into those keys, so DuckDB opens the files it
   needs rather than the lake. Measured: 0.0102 s for one session of ``cme_es``
   with pruning against 1.57 s for the equivalent pandas scan.
2. **Never read data to answer a metadata question.** :func:`datasets` and
   :func:`coverage` use Parquet footers only — 0.04 s versus 1.57 s for a
   pandas pass over the same parent.

Point-in-time is the default. Chain settlements are published *after* the
session they describe (settle ~T+1, open interest often later still), so a frame
keyed on ``session_date`` is look-ahead biased. With ``pit=True`` (the default)
the returned ``date`` is the date each row's settle became **known**, the session
it describes is kept in ``reference_date``, and any value that had not arrived by
then is masked — the same contract
:func:`alpha_research.quant_data.pit.apply_publication_lag` gives macro data.

``start``/``end`` always bound the **session** (reference) date, so in PIT mode
the returned ``date`` may extend past ``end`` by a day or two. That is the
availability tail, not a bug.

Usage::

    from alpha_research.quant_data.lake import (
        coverage, get_futures_chain, get_option_chain, get_option_surface,
    )

    coverage()                                          # what is in the lake
    get_futures_chain(["ZQ"], "2024-01-01", "2024-06-30", rank=0)
    get_option_chain(["EW1"], "2024-03-01", "2024-03-31", option_type="C")
    get_option_surface("2024-03-28", parents=["EW1"])
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import date as _date
from pathlib import Path
from typing import Any, Iterable, Optional, Sequence

import duckdb
import pandas as pd
import pyarrow.parquet as pq

from alpha_research.quant_data.connectors.databento_futures import SETTLE_TZ
from alpha_research.quant_data.duck import fetch_frame
from alpha_research.quant_data.pit import hold_until_release
from alpha_research.quant_data.qconfig import QuantDataSettings
from alpha_research.quant_data.spec import DatasetLayer

log = logging.getLogger(__name__)

AVAIL_SUFFIX = "_available_at"

#: Time column, in preference order, used for date filtering and PIT re-keying.
_TIME_COLUMNS = ("session_date", "date", "timestamp")

#: Value column whose availability dates the PIT re-keying is anchored on.
_PRIMARY_VALUE = "settle"


# ---------------------------------------------------------------------------
# Dataset discovery (footers and directory names only — never row data)
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class LakeDataset:
    """A dataset directory in the lake, with its partition layout."""

    provider: str
    kind: str
    universe: str
    frequency: str
    root: Path
    partition_keys: tuple[str, ...]

    def slug(self) -> str:
        return f"{self.provider}/{self.kind}/{self.universe}/{self.frequency}"

    def glob(self) -> str:
        """Parquet glob for this dataset, one ``*`` per partition level.

        Built from the real key names so sibling bookkeeping directories
        (``_anomalies/``) and files (``_ingest_manifest.json``) cannot match.
        """
        parts = [f"{key}=*" for key in self.partition_keys]
        return str(self.root.joinpath(*parts, "*.parquet"))

    def files(self) -> list[Path]:
        pattern = "/".join(f"{key}=*" for key in self.partition_keys)
        pattern = f"{pattern}/*.parquet" if pattern else "*.parquet"
        return sorted(self.root.glob(pattern))


def _lake_root(settings: QuantDataSettings | None = None) -> Path:
    s = settings or QuantDataSettings.from_env()
    return s.data_lake_root / DatasetLayer.CLEAN.value


def _partition_keys(root: Path) -> tuple[str, ...]:
    """Infer hive partition keys by descending the first ``key=value`` chain."""
    keys: list[str] = []
    current = root
    while True:
        subdirs = [
            d
            for d in sorted(current.iterdir())
            if d.is_dir() and "=" in d.name and not d.name.startswith("_")
        ]
        if not subdirs:
            return tuple(keys)
        keys.append(subdirs[0].name.split("=", 1)[0])
        current = subdirs[0]


def datasets(
    *,
    kind: Optional[str] = None,
    universe: Optional[str] = None,
    provider: Optional[str] = None,
    settings: QuantDataSettings | None = None,
) -> list[LakeDataset]:
    """Discover datasets under ``clean/`` — no hardcoded list.

    A dataset is any ``{provider}/{kind}/{universe}/{frequency}/`` directory that
    holds at least one partition. New datasets appear here the moment a pipeline
    writes them, including while a backfill is still running.
    """
    root = _lake_root(settings)
    if not root.exists():
        return []

    found: list[LakeDataset] = []
    for freq_dir in sorted(root.glob("*/*/*/*")):
        if not freq_dir.is_dir():
            continue
        prov, knd, uni, freq = freq_dir.relative_to(root).parts
        if provider and prov != provider:
            continue
        if kind and knd != kind:
            continue
        if universe and uni != universe:
            continue
        keys = _partition_keys(freq_dir)
        if not keys:
            continue
        found.append(
            LakeDataset(
                provider=prov,
                kind=knd,
                universe=uni,
                frequency=freq,
                root=freq_dir,
                partition_keys=keys,
            )
        )
    return found


def _footer_summary(path: Path, time_col: Optional[str]) -> tuple[int, Any, Any]:
    """Rows and min/max of ``time_col`` from the Parquet footer only."""
    md = pq.ParquetFile(path).metadata
    lo = hi = None
    if time_col:
        for i in range(md.num_row_groups):
            rg = md.row_group(i)
            for j in range(rg.num_columns):
                col = rg.column(j)
                if col.path_in_schema != time_col or col.statistics is None:
                    continue
                cmin, cmax = col.statistics.min, col.statistics.max
                lo = cmin if lo is None or (cmin is not None and cmin < lo) else lo
                hi = cmax if hi is None or (cmax is not None and cmax > hi) else hi
    return md.num_rows, lo, hi


def _time_column(names: Iterable[str]) -> Optional[str]:
    present = set(names)
    return next((c for c in _TIME_COLUMNS if c in present), None)


def coverage(
    *,
    kind: Optional[str] = None,
    universe: Optional[str] = None,
    provider: Optional[str] = None,
    settings: QuantDataSettings | None = None,
) -> pd.DataFrame:
    """What the lake holds, read from Parquet footers (no row data touched).

    Returns one row per dataset with ``files``, ``rows``, ``mb``, ``start``,
    ``end`` and ``partitions``. This is the cheap answer to "what do I have?" —
    the alternative (a pandas pass over every file) is ~40x slower and grows
    with the data instead of with the file count.
    """
    rows: list[dict[str, Any]] = []
    for ds in datasets(
        kind=kind, universe=universe, provider=provider, settings=settings
    ):
        files = ds.files()
        if not files:
            continue
        time_col = _time_column(pq.ParquetFile(files[0]).schema_arrow.names)
        n_rows = 0
        lo = hi = None
        size = 0
        for path in files:
            fr, flo, fhi = _footer_summary(path, time_col)
            n_rows += fr
            size += path.stat().st_size
            lo = flo if lo is None or (flo is not None and flo < lo) else lo
            hi = fhi if hi is None or (fhi is not None and fhi > hi) else hi
        rows.append(
            {
                "slug": ds.slug(),
                "files": len(files),
                "rows": n_rows,
                "mb": round(size / 1e6, 1),
                "start": pd.Timestamp(lo).date() if lo is not None else None,
                "end": pd.Timestamp(hi).date() if hi is not None else None,
                "partitions": "/".join(ds.partition_keys),
            }
        )
    out = pd.DataFrame(
        rows,
        columns=["slug", "files", "rows", "mb", "start", "end", "partitions"],
    )
    return out.sort_values("slug").reset_index(drop=True)


# ---------------------------------------------------------------------------
# Point-in-time re-keying
# ---------------------------------------------------------------------------


def _availability_pairs(columns: Sequence[str]) -> dict[str, str]:
    """Map each value column to its ``*_available_at`` companion."""
    cols = set(columns)
    return {
        c: f"{c}{AVAIL_SUFFIX}"
        for c in cols
        if not c.endswith(AVAIL_SUFFIX) and f"{c}{AVAIL_SUFFIX}" in cols
    }


def _local_date(series: pd.Series) -> pd.Series:
    """Exchange-local calendar date of a UTC availability timestamp."""
    return series.dt.tz_convert(SETTLE_TZ).dt.tz_localize(None).dt.normalize()


def apply_availability(
    df: pd.DataFrame,
    *,
    time_col: str = "session_date",
    anchor: str = _PRIMARY_VALUE,
) -> pd.DataFrame:
    """Re-key a chain frame from session date to availability date.

    ``date`` becomes the exchange-local date on which the row's *anchor* value
    (``settle`` by default) became known; the session it describes is preserved
    in ``reference_date``. Any other value that did not arrive until a **later
    date** is set to null — it was not knowable on ``date``.

    The comparison is by date, not by instant, because these frames are consumed
    by daily joins: a value that landed four hours after the settle on the same
    exchange day is knowable to an end-of-day strategy and is kept.

    Open interest and cleared volume genuinely publish a day behind the settle,
    so they are null in the default (settle-anchored) view. That is the honest
    answer, not a gap — to study OI, anchor on it instead::

        get_futures_chain(["ZQ"], ..., pit_anchor="open_interest")

    Rows whose values never arrived (a theoretical-only settle with no OI and no
    volume) have no availability date and are dropped, with the count logged.
    """
    pairs = _availability_pairs(df.columns)
    if not pairs or time_col not in df.columns:
        return df

    if anchor not in pairs:
        anchor = _PRIMARY_VALUE if _PRIMARY_VALUE in pairs else sorted(pairs)[0]
    out = df.copy()

    # Anchor availability, falling back to the earliest companion when the
    # anchor value never arrived (settle NaN on a theoretical-only strike).
    avail = out[pairs[anchor]]
    if len(pairs) > 1:
        others = out[[pairs[c] for c in pairs if c != anchor]].min(axis=1)
        # an anchor that never arrived may be tz-naive NaT: take the companions whole
        avail = others if avail.isna().all() else avail.fillna(others)

    missing = int(avail.isna().sum())
    if missing:
        log.info(
            "PIT: dropped %d row(s) with no availability timestamp on any value",
            missing,
        )
        keep = avail.notna()
        out, avail = out[keep].copy(), avail[keep]

    anchor_date = _local_date(avail)
    for col, avail_col in pairs.items():
        if col == anchor:
            continue
        # ``mask`` keeps the column numeric (a plain int column widens to
        # float64); assigning ``pd.NA`` instead would upcast it to object and
        # break every downstream arithmetic op.
        out[col] = out[col].mask(_local_date(out[avail_col]) > anchor_date)

    reference = pd.to_datetime(out[time_col])
    out = out.drop(columns=[time_col])  # before writing `date`: time_col may be "date"
    out["reference_date"] = reference
    out["date"] = anchor_date

    lead = ["date", "reference_date"]
    ordered = lead + [c for c in out.columns if c not in lead]
    sort_keys = [k for k in ("asset", "root", "raw_symbol") if k in out.columns]
    return out[ordered].sort_values(["date", *sort_keys]).reset_index(drop=True)


# ---------------------------------------------------------------------------
# Query building
# ---------------------------------------------------------------------------


def _as_date(value: str | _date | pd.Timestamp) -> _date:
    return pd.Timestamp(value).date()


def _month_predicate(start: _date, end: _date) -> tuple[str, list[Any]]:
    """Prune ``year=``/``month=`` partitions to the requested span."""
    return (
        "((year > ? OR (year = ? AND month >= ?)) "
        "AND (year < ? OR (year = ? AND month <= ?)))",
        [start.year, start.year, start.month, end.year, end.year, end.month],
    )


def _in_predicate(column: str, values: Sequence[Any]) -> tuple[str, list[Any]]:
    marks = ", ".join("?" for _ in values)
    return f"{column} IN ({marks})", list(values)


def _select_columns(
    available: Sequence[str], requested: Optional[Sequence[str]], pit: bool
) -> str:
    """Column list, widened with what PIT re-keying needs to stay correct."""
    if not requested:
        return "*"
    keep: list[str] = list(dict.fromkeys(requested))
    time_col = _time_column(available)
    if time_col and time_col not in keep:
        keep.append(time_col)
    if pit:
        pairs = _availability_pairs(available)
        for col in list(keep):
            companion = pairs.get(col)
            if companion and companion not in keep:
                keep.append(companion)
        anchor = f"{_PRIMARY_VALUE}{AVAIL_SUFFIX}"
        if anchor in available and anchor not in keep:
            keep.append(anchor)
    unknown = [c for c in keep if c not in set(available)]
    if unknown:
        raise ValueError(f"unknown column(s) {unknown}; available: {sorted(available)}")
    return ", ".join(f'"{c}"' for c in keep)


#: Hive partition keys that are numeric. DuckDB reads partition values as
#: VARCHAR unless told otherwise, which makes ``year = 2024`` a binder error and
#: ``year > '2024'`` a lexicographic comparison — both silently wrong at scale.
_NUMERIC_PARTITION_KEYS = frozenset({"year", "month", "day"})


def _hive_types(partition_keys: Sequence[str]) -> str:
    typed = {key: "INTEGER" for key in partition_keys if key in _NUMERIC_PARTITION_KEYS}
    if not typed:
        return ""
    pairs = ", ".join(f"'{k}': '{v}'" for k, v in typed.items())
    return f", hive_types={{{pairs}}}"


def _scan(
    globs: Sequence[str],
    *,
    columns: str,
    where: Sequence[str],
    params: Sequence[Any],
    partition_keys: Sequence[str] = (),
) -> pd.DataFrame:
    if not globs:
        return pd.DataFrame()
    listed = ", ".join(f"'{g}'" for g in globs)
    sql = (
        f"SELECT {columns} FROM read_parquet([{listed}], "  # noqa: S608 - globs are lake paths
        f"hive_partitioning=true, union_by_name=true{_hive_types(partition_keys)})"
    )
    if where:
        sql += " WHERE " + " AND ".join(where)
    con = duckdb.connect()
    try:
        # The lake stores every timestamp in UTC. Without this DuckDB renders
        # them in the host's local zone, so the same query would return
        # differently-labelled frames on a laptop and on a server.
        con.execute("SET TimeZone='UTC'")
        return fetch_frame(con.execute(sql, list(params)))
    finally:
        con.close()


def _schema_names(ds: LakeDataset) -> list[str]:
    files = ds.files()
    if not files:
        return []
    return list(pq.ParquetFile(files[0]).schema_arrow.names)


def _finalize(
    df: pd.DataFrame,
    *,
    pit: bool,
    time_col: Optional[str],
    anchor: str = _PRIMARY_VALUE,
) -> pd.DataFrame:
    if df.empty or not time_col:
        return df
    if pit:
        return apply_availability(df, time_col=time_col, anchor=anchor)
    log.warning(
        "pit=False: %s is the session the values describe, not when they were "
        "known (settle publishes ~T+1). Never use this in a backtest.",
        time_col,
    )
    return df.sort_values(time_col).reset_index(drop=True)


# ---------------------------------------------------------------------------
# Readers
# ---------------------------------------------------------------------------


def scan(
    *,
    kind: str,
    universe: Optional[str] = None,
    start: str | _date | pd.Timestamp,
    end: Optional[str | _date | pd.Timestamp] = None,
    columns: Optional[Sequence[str]] = None,
    filters: Optional[dict[str, Any]] = None,
    pit: bool = True,
    pit_anchor: str = _PRIMARY_VALUE,
    provider: str = "databento",
    settings: QuantDataSettings | None = None,
) -> pd.DataFrame:
    """Generic pruned scan over one ``kind`` of dataset — the escape hatch.

    ``filters`` maps a column to a scalar or a sequence (rendered as ``IN``).
    Prefer :func:`get_futures_chain` / :func:`get_option_chain`, which add the
    partition pruning specific to each layout.

    FRED series of a weekly release (H.10, H.4.1) come back dated by the later of the
    stored availability and the release rule (:func:`~alpha_research.quant_data.pit.hold_until_release`).
    """
    start_d = _as_date(start)
    end_d = _as_date(end) if end is not None else pd.Timestamp.today().date()
    found = datasets(kind=kind, universe=universe, provider=provider, settings=settings)
    if not found:
        return pd.DataFrame()

    names = _schema_names(found[0])
    time_col = _time_column(names)
    where: list[str] = []
    params: list[Any] = []

    if {"year", "month"}.issubset(set(found[0].partition_keys)):
        clause, vals = _month_predicate(start_d, end_d)
        where.append(clause)
        params.extend(vals)
    if time_col:
        where.append(f'"{time_col}" BETWEEN ? AND ?')
        params.extend([start_d, end_d])
    for column, value in (filters or {}).items():
        if isinstance(value, (list, tuple, set)):
            clause, vals = _in_predicate(f'"{column}"', sorted(value))
            where.append(clause)
            params.extend(vals)
        else:
            where.append(f'"{column}" = ?')
            params.append(value)

    # A stored availability can predate a release rule in ``pit.py``: read the later of the two dates
    # (G286). ``alfred_us`` stores real publication days and is left alone.
    hold = (
        pit and kind == "macro" and provider == "fred" and universe in (None, "global")
    )
    selected = _select_columns(names, columns, pit)
    if hold and selected != "*":
        selected += ', "series_id"'  # the rule goes by series

    df = _scan(
        [ds.glob() for ds in found],
        columns=selected,
        where=where,
        params=params,
        partition_keys=found[0].partition_keys,
    )
    df = _finalize(df, pit=pit, time_col=time_col, anchor=pit_anchor)
    if hold and {"series_id", "reference_date"} <= set(df.columns):
        df = hold_until_release(df)
    return df


def get_futures_chain(
    roots: str | Sequence[str],
    start: str | _date | pd.Timestamp,
    end: Optional[str | _date | pd.Timestamp] = None,
    *,
    rank: Optional[int | Sequence[int]] = None,
    columns: Optional[Sequence[str]] = None,
    pit: bool = True,
    pit_anchor: str = _PRIMARY_VALUE,
    universe: str = "cme",
    provider: str = "databento",
    settings: QuantDataSettings | None = None,
) -> pd.DataFrame:
    """Daily futures settles / OI / volume for one or more roots.

    ``rank`` selects position on the expiry curve (0 = nearest). Note
    ``FUT-KI-4`` in ``docs/data/DATA_TRACKER.md``: ranking is by expiry, so
    illiquid serial months can occupy rank 0 — filter on ``open_interest`` for a
    continuous series rather than trusting rank alone.

    This dataset is partitioned by ``root=`` only, so a date range prunes no
    files; the whole history of each requested root is opened. Cheap today
    (901 KB per root) and the reason ``root=``/``year=`` is the layout to move
    to before per-root history grows.
    """
    wanted = [roots] if isinstance(roots, str) else list(roots)
    start_d = _as_date(start)
    end_d = _as_date(end) if end is not None else pd.Timestamp.today().date()

    found = [
        ds
        for ds in datasets(
            kind="futures_chain",
            universe=universe,
            provider=provider,
            settings=settings,
        )
    ]
    if not found:
        return pd.DataFrame()
    ds = found[0]
    names = _schema_names(ds)
    time_col = _time_column(names) or "session_date"

    where = [f'"{time_col}" BETWEEN ? AND ?']
    params: list[Any] = [start_d, end_d]
    if wanted:
        clause, vals = _in_predicate("root", wanted)
        where.append(clause)
        params.extend(vals)
    if rank is not None:
        ranks = [rank] if isinstance(rank, int) else list(rank)
        clause, vals = _in_predicate('"rank"', ranks)
        where.append(clause)
        params.extend(vals)

    df = _scan(
        [ds.glob()],
        columns=_select_columns([*names, "root"], columns, pit),
        where=where,
        params=params,
        partition_keys=ds.partition_keys,
    )
    return _finalize(df, pit=pit, time_col=time_col, anchor=pit_anchor)


def get_futures_bars(
    roots: str | Sequence[str],
    start: str | _date | pd.Timestamp = "2010-01-01",
    end: Optional[str | _date | pd.Timestamp] = None,
    *,
    columns: Optional[Sequence[str]] = None,
    universe: str = "cme_futures",
    settings: QuantDataSettings | None = None,
) -> pd.DataFrame:
    """CME futures 1-minute bars, per contract, for one or more roots.

    ``start``/``end`` bound ``trade_date``. A bar is known when it closes, so
    there is no PIT re-keying. ``ts_event`` is the bar's open (UTC) and a missing
    minute means no trade. Prefer a narrow ``columns``: one root is up to 14M rows.
    """
    wanted = [roots] if isinstance(roots, str) else list(roots)
    start_d = _as_date(start)
    end_d = _as_date(end) if end is not None else pd.Timestamp.today().date()
    found = datasets(
        kind="bars", universe=universe, provider="databento", settings=settings
    )
    if not found:
        return pd.DataFrame()
    ds = found[0]
    names = [*_schema_names(ds), "root", "year"]
    clause, vals = _in_predicate("root", wanted)
    where = [
        clause,
        "year BETWEEN ? AND ?",
        '"trade_date" BETWEEN ? AND ?',
    ]
    return _scan(
        [ds.glob()],
        columns=_select_columns(names, columns, pit=False),
        where=where,
        params=[*vals, start_d.year, end_d.year, start_d, end_d],
        partition_keys=ds.partition_keys,
    )


def get_option_chain(
    parents: Optional[str | Sequence[str]] = None,
    start: str | _date | pd.Timestamp = "2010-01-01",
    end: Optional[str | _date | pd.Timestamp] = None,
    *,
    option_type: Optional[str] = None,
    strikes: Optional[tuple[float, float]] = None,
    expirations: Optional[Sequence[str | _date | pd.Timestamp]] = None,
    columns: Optional[Sequence[str]] = None,
    pit: bool = True,
    pit_anchor: str = _PRIMARY_VALUE,
    provider: str = "databento",
    settings: QuantDataSettings | None = None,
) -> pd.DataFrame:
    """Daily option settles / OI / volume per strike, across option parents.

    ``parents`` are product roots (``"ES"``, ``"EW1"``, ``"E1C"``, …); each maps
    to the ``cme_<parent>`` universe. ``None`` reads every option parent present
    in the lake, so a running backfill widens the result as parents land.

    ``year=``/``month=`` partitions are pruned from the date range, and
    ``option_type`` / ``strikes`` / ``expirations`` are pushed into the scan
    rather than filtered in pandas.
    """
    start_d = _as_date(start)
    end_d = _as_date(end) if end is not None else pd.Timestamp.today().date()

    universes: Optional[set[str]] = None
    if parents is not None:
        listed = [parents] if isinstance(parents, str) else list(parents)
        universes = {f"cme_{p.lower()}" for p in listed}

    found = [
        ds
        for ds in datasets(kind="options_chain", provider=provider, settings=settings)
        if universes is None or ds.universe in universes
    ]
    if not found:
        return pd.DataFrame()

    names = _schema_names(found[0])
    time_col = _time_column(names) or "session_date"

    clause, params = _month_predicate(start_d, end_d)
    where = [clause, f'"{time_col}" BETWEEN ? AND ?']
    params = list(params) + [start_d, end_d]

    if option_type:
        where.append('"option_type" = ?')
        params.append(option_type.upper())
    if strikes:
        where.append('"strike" BETWEEN ? AND ?')
        params.extend([float(strikes[0]), float(strikes[1])])
    if expirations:
        stamps = [pd.Timestamp(e).date() for e in expirations]
        where.append(
            f'CAST("expiration" AS DATE) IN ({", ".join("?" for _ in stamps)})'
        )
        params.extend(stamps)

    df = _scan(
        [ds.glob() for ds in found],
        columns=_select_columns(names, columns, pit),
        where=where,
        params=params,
        partition_keys=found[0].partition_keys,
    )
    return _finalize(df, pit=pit, time_col=time_col, anchor=pit_anchor)


def get_option_surface(
    session: str | _date | pd.Timestamp,
    *,
    parents: Optional[str | Sequence[str]] = None,
    option_type: Optional[str] = None,
    pit: bool = True,
    pit_anchor: str = _PRIMARY_VALUE,
    settings: QuantDataSettings | None = None,
) -> pd.DataFrame:
    """Every listed strike for one session — a full settlement surface.

    CME settles every strike carrying OI or volume, so one session's rows across
    the option parents are the whole surface for that underlying.
    """
    day = _as_date(session)
    return get_option_chain(
        parents,
        day,
        day,
        option_type=option_type,
        pit=pit,
        pit_anchor=pit_anchor,
        settings=settings,
    )


__all__ = [
    "AVAIL_SUFFIX",
    "LakeDataset",
    "apply_availability",
    "coverage",
    "datasets",
    "get_futures_chain",
    "get_option_chain",
    "get_option_surface",
    "scan",
]
