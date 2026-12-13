"""pysystemtrade futures CSVs (local folder) -> raw copies + clean ``futures_chain`` tables (G106).

Reads the files the owner or the lead copied from the pysystemtrade repository's ``data/futures/`` folder into
``{lake}/inbox/pysystemtrade/`` (or ``--src``). No network code path: this pipeline never downloads anything. Layouts,
assumptions and the licence note are in :mod:`alpha_research.quant_data.connectors.pysystemtrade_csv`.

Layout:
  {lake}/raw/pysystemtrade/futures_chain/pst/native/{stamp}/...      the files as received
  {lake}/clean/pysystemtrade/futures_chain/pst/native/table={adjusted|multiple|roll_calendar|fx}/
        instrument={CODE}/part-000.parquet
  {lake}/clean/pysystemtrade/futures_chain/pst/native/_ingest_manifest.json

Schema (``instrument`` is the partition folder, put back by :func:`load_pysystemtrade`):
  adjusted       ts, session_date, price                        (Panama back-adjusted; can be negative)
  multiple       ts, session_date, price, carry, forward, price_contract, carry_contract, forward_contract
  roll_calendar  ts, session_date, current_contract, next_contract, carry_contract
  fx             ts, session_date, price
``ts`` is the timestamp as written (naive); ``session_date`` its calendar date; contracts are ``yyyymmdd`` text.
A price at ``session_date`` is that day's close as pysystemtrade records it; no publication lag is modelled.

Usage:
  python -m alpha_research.quant_data.pipelines.ingest_pysystemtrade [--src FOLDER]
"""

from __future__ import annotations

import argparse
import logging
from pathlib import Path
from typing import Optional, Sequence

import pandas as pd

from alpha_research.quant_data.connectors import pysystemtrade_csv as pst
from alpha_research.quant_data.connectors.local_files import (
    inbox,
    read_table,
    run_local_ingest,
)
from alpha_research.quant_data.io.databento_batch import IngestManifest
from alpha_research.quant_data.qconfig import QuantDataSettings
from alpha_research.quant_data.spec import DatasetFrequency, DatasetId, MarketDataKind

log = logging.getLogger(__name__)

SOURCE = "pysystemtrade"
PST_ID = DatasetId(SOURCE, MarketDataKind.FUTURES_CHAIN, "pst", DatasetFrequency.NATIVE)


def ingest_pysystemtrade(
    src: Optional[Path] = None,
    *,
    settings: Optional[QuantDataSettings] = None,
    stamp: Optional[str] = None,
) -> IngestManifest:
    settings = settings or QuantDataSettings.from_env()
    return run_local_ingest(
        ds=PST_ID,
        description="pysystemtrade futures CSVs: adjusted (Panama), multiple prices, roll calendars, FX",
        src=Path(src) if src else inbox(settings, SOURCE),
        parse=pst.parse_folder,
        settings=settings,
        request={
            "source": pst.REPO_URL,
            "folders": [f for f, _, _ in pst.TABLES.values()],
        },
        stamp=stamp,
    )


def load_pysystemtrade(
    table: str,
    instruments: Optional[Sequence[str]] = None,
    *,
    daily: bool = False,
    settings: Optional[QuantDataSettings] = None,
) -> pd.DataFrame:
    """One clean table, optionally for some instruments; ``daily=True`` keeps the last row of each date."""
    if table not in pst.TABLES:
        raise ValueError(f"table must be one of {list(pst.TABLES)}")
    settings = settings or QuantDataSettings.from_env()
    frame = read_table(settings, PST_ID, table, key="instrument", values=instruments)
    if daily and not frame.empty:
        frame = (
            frame.sort_values(["instrument", "ts"])
            .groupby(["instrument", "session_date"], as_index=False)
            .tail(1)
            .reset_index(drop=True)
        )
    return frame


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument(
        "--src",
        type=Path,
        default=None,
        help="folder with the CSVs (default: the lake inbox)",
    )
    args = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    manifest = ingest_pysystemtrade(args.src)
    out = manifest.outputs
    print(
        f"{PST_ID.slug()}: {manifest.status}, {out['rows']:,} rows, "
        f"{len(manifest.files)} files, sessions {out['sessions'][0]} -> {out['sessions'][1]}"
    )
    for table in pst.TABLES:
        if table in out:
            print(
                f"  {table:<14} {out[table]['rows']:>10,} rows  {out[table].get('instruments', 0):>4} instruments"
            )
    print(f"  anomalies: {manifest.anomalies}")
    print("Next: python -m alpha_research.quant_data.verify_pysystemtrade")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
