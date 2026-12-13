"""AQR Data Library workbooks (local folder) -> raw copies + clean ``factors`` tables (G106).

Reads the .xlsx files the owner or the lead downloaded into ``{lake}/inbox/aqr/`` (or ``--src``). No network code
path. Files, layout, assumptions, the revision policy and the licence (no redistribution: the files and their values
stay in the git-ignored lake) are in :mod:`alpha_research.quant_data.connectors.aqr_library`.

Layout:
  {lake}/raw/aqr/factors/library/native/{stamp}/...                     the workbooks as received
  {lake}/clean/aqr/factors/library/native/table={dataset}/part-000.parquet
        tsmom_monthly, century_monthly, vme_monthly, bab_monthly, bab_daily, qmj_monthly
  {lake}/clean/aqr/factors/library/native/_ingest_manifest.json

Schema: ``date`` (as in the file), ``sheet`` (workbook sheet), ``series`` (column header, e.g. a country or a factor),
``value`` (return as in the file, ASSUMED decimal). Blank cells are left out.

Not point in time (AQR revises the whole history each month). Cite "AQR Capital Management, LLC" in any result.

Usage:
  python -m alpha_research.quant_data.pipelines.ingest_aqr [--src FOLDER]
"""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Optional, Sequence

import pandas as pd

from alpha_research.quant_data.connectors import aqr_library as aqr
from alpha_research.quant_data.connectors.local_files import (
    inbox,
    read_table,
    run_local_ingest,
)
from alpha_research.quant_data.io.databento_batch import IngestManifest
from alpha_research.quant_data.qconfig import QuantDataSettings
from alpha_research.quant_data.spec import DatasetFrequency, DatasetId, MarketDataKind

SOURCE = "aqr"
AQR_ID = DatasetId(SOURCE, MarketDataKind.FACTORS, "library", DatasetFrequency.NATIVE)


def ingest_aqr(
    src: Optional[Path] = None,
    *,
    settings: Optional[QuantDataSettings] = None,
    stamp: Optional[str] = None,
) -> IngestManifest:
    settings = settings or QuantDataSettings.from_env()
    return run_local_ingest(
        ds=AQR_ID,
        description="AQR Data Library: TSMOM, Century of Factor Premia, VME, BAB, QMJ (licence: no redistribution)",
        src=Path(src) if src else inbox(settings, SOURCE),
        parse=aqr.parse_folder,
        settings=settings,
        request={"source": aqr.DATASETS_URL},
        stamp=stamp,
    )


def load_aqr(
    table: str,
    *,
    sheet: Optional[str] = None,
    settings: Optional[QuantDataSettings] = None,
) -> pd.DataFrame:
    """One clean table (e.g. ``tsmom_monthly``), optionally one sheet. Licence: never commit or share its rows."""
    settings = settings or QuantDataSettings.from_env()
    frame = read_table(settings, AQR_ID, table)
    if sheet is not None and not frame.empty:
        frame = frame[frame["sheet"] == sheet].reset_index(drop=True)
    return frame


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument(
        "--src",
        type=Path,
        default=None,
        help="folder with the workbooks (default: the lake inbox)",
    )
    args = ap.parse_args(argv)
    manifest = ingest_aqr(args.src)
    out = manifest.outputs
    print(
        f"{AQR_ID.slug()}: {manifest.status}, {out['rows']:,} values from {len(manifest.files)} workbooks"
    )
    for name, entry in out.items():
        if isinstance(entry, dict):
            print(
                f"  {name:<16} {entry['rows']:>9,} values  {entry['sessions'][0]} -> {entry['sessions'][1]}"
            )
    print(f"  skipped files: {manifest.condition.get('skipped_files')}")
    print(f"  skipped sheets: {manifest.condition.get('skipped_sheets')}")
    print("Next: python -m alpha_research.quant_data.verify_aqr")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
