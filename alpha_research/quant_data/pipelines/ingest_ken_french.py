"""Ken French factor files (local folder) -> raw copies + clean ``factors`` tables (G106).

Reads the zips (or the CSVs inside them) the owner or the lead downloaded into ``{lake}/inbox/ken_french/`` (or
``--src``). No network code path. Files, layout, assumptions and the licence note are in
:mod:`alpha_research.quant_data.connectors.ken_french`.

Layout:
  {lake}/raw/ken_french/factors/us/native/{stamp}/...                  the files as received
  {lake}/clean/ken_french/factors/us/native/table={set}_{freq}/part-000.parquet
        sets ff3, ff5, mom; freq daily, monthly, annual
  {lake}/clean/ken_french/factors/us/native/_ingest_manifest.json

Schema: ``date`` (the day; month-end for monthly; 31 December for annual), ``series`` (``Mkt-RF``, ``SMB``, ``HML``,
``RMW``, ``CMA``, ``RF``, ``Mom``, as in the file), ``value`` (decimal return; the files' percent / 100; missing
sentinels -> NaN).

Not point in time: the library rebuilds its history at each release (CIZ since 2025-01). Use these as realised
returns of the period, never as a signal dated before the release that published them.

For the daily bill rate call :func:`load_daily_rf`, not the ``RF`` column of a daily table: the files print it to
0.01% a day. For the market use the 3-factor tables: the monthly 5-factor file prints a slightly different Mkt-RF.

Usage:
  python -m alpha_research.quant_data.pipelines.ingest_ken_french [--src FOLDER]
"""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Optional, Sequence

import pandas as pd

from alpha_research.quant_data.connectors import ken_french as kf
from alpha_research.quant_data.connectors.local_files import (
    inbox,
    read_table,
    run_local_ingest,
)
from alpha_research.quant_data.io.databento_batch import IngestManifest
from alpha_research.quant_data.qconfig import QuantDataSettings
from alpha_research.quant_data.spec import DatasetFrequency, DatasetId, MarketDataKind

SOURCE = "ken_french"
FRENCH_ID = DatasetId(SOURCE, MarketDataKind.FACTORS, "us", DatasetFrequency.NATIVE)


def ingest_ken_french(
    src: Optional[Path] = None,
    *,
    settings: Optional[QuantDataSettings] = None,
    stamp: Optional[str] = None,
) -> IngestManifest:
    settings = settings or QuantDataSettings.from_env()
    return run_local_ingest(
        ds=FRENCH_ID,
        description="Ken French Data Library: 3 factors, 5 factors (2x3), momentum; daily, monthly, annual",
        src=Path(src) if src else inbox(settings, SOURCE),
        parse=kf.parse_folder,
        settings=settings,
        request={"source": kf.LIBRARY_URL},
        stamp=stamp,
    )


def load_french(
    table: str,
    *,
    wide: bool = False,
    settings: Optional[QuantDataSettings] = None,
) -> pd.DataFrame:
    """One clean table (e.g. ``ff3_monthly``); ``wide=True`` gives ``date x series``."""
    settings = settings or QuantDataSettings.from_env()
    frame = read_table(settings, FRENCH_ID, table)
    if wide and not frame.empty:
        return frame.pivot(index="date", columns="series", values="value").sort_index()
    return frame


def daily_rate_from_monthly(rf: pd.Series, sessions: pd.DatetimeIndex) -> pd.Series:
    """A month's bill return spread over its sessions: ``(1 + RF of the month) ** (1 / sessions) - 1`` each day.

    ``sessions`` must hold whole months, as the library's daily files do.
    """
    month = sessions.to_period("M")
    count = pd.Series(1, index=sessions).groupby(month).transform("size").to_numpy()
    of_month = rf.set_axis(rf.index.to_period("M")).reindex(month).to_numpy()
    return pd.Series((1 + of_month) ** (1 / count) - 1, index=sessions, name="RF")


def load_daily_rf(*, settings: Optional[QuantDataSettings] = None) -> pd.Series:
    """The daily bill return, rebuilt from the monthly 3-factor file on the daily file's sessions.

    The daily file prints it to 0.01% a day; summed over a year that is off by 0.26 percentage points on average and
    by 1.11 in the worst year (1949, files of 2026-12-08). The monthly file prints 0.01% a month.
    """
    daily = load_french("ff3_daily", wide=True, settings=settings)
    monthly = load_french("ff3_monthly", wide=True, settings=settings)
    return daily_rate_from_monthly(monthly["RF"], daily.index)


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument(
        "--src",
        type=Path,
        default=None,
        help="folder with the zips or CSVs (default: the lake inbox)",
    )
    args = ap.parse_args(argv)
    manifest = ingest_ken_french(args.src)
    out = manifest.outputs
    print(
        f"{FRENCH_ID.slug()}: {manifest.status}, {out['rows']:,} rows from {len(manifest.files)} files"
    )
    for name, entry in out.items():
        if isinstance(entry, dict):
            print(
                f"  {name:<12} {entry['rows']:>8,} rows  {entry['sessions'][0]} -> {entry['sessions'][1]}"
            )
    print(
        f"  skipped: {manifest.condition.get('skipped_files')}  anomalies: {manifest.anomalies}"
    )
    print("Next: python -m alpha_research.quant_data.verify_ken_french")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
