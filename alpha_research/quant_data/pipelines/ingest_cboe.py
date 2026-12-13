"""Cboe index histories and VIX futures settlements (local folder) -> raw copies + clean tables (G106).

Reads the files the owner or the lead downloaded into ``{lake}/inbox/cboe/`` (or ``--src``): ``<SYMBOL>_History.csv``
for the indices (VIX, VIX9D, VVIX, SKEW, any other), and for the futures ``VX_<expiry>.csv``, the 2013 settlement
archive ``CFE_<month><yy>_VX.csv``, Cboe's contract list ``vx_list.json`` and its daily totals ``cfevoloi.csv``. No
network code path.
Links, layouts, assumptions and terms are in :mod:`alpha_research.quant_data.connectors.cboe_files`.

Two datasets, each with its own manifest and tracker event:
  {lake}/clean/cboe/bars/vol_indices/1d/table=daily/symbol={SYMBOL}/part-000.parquet
        session_date, open, high, low, close      (an index close is known at that day's close)
  {lake}/clean/cboe/futures_chain/vx/1d/table=settlements/part-000.parquet
        expiry, expiry_source, duration_type (M monthly, W weekly), trade_date, futures, open, high, low, close,
        settle, settle_source, change, total_volume, efp, open_interest, source_file
        (a price Cboe gives as 0 means "none" and is NaN here, and so are open, high, low and close on a day
        without volume, when the file holds quotes; a settle is published after the session: use it from T+1)
  .../table=exchange_totals/part-000.parquet   trade_date, volume, open_interest over all VX contracts (a check only)
  raw copies under {lake}/raw/cboe/.../{stamp}/

Usage:
  python -m alpha_research.quant_data.pipelines.ingest_cboe [--src FOLDER]
"""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Optional, Sequence

import pandas as pd

from alpha_research.quant_data.connectors import cboe_files as cboe
from alpha_research.quant_data.connectors.local_files import (
    find_files,
    inbox,
    read_table,
    run_local_ingest,
)
from alpha_research.quant_data.io.databento_batch import IngestManifest
from alpha_research.quant_data.qconfig import QuantDataSettings
from alpha_research.quant_data.spec import DatasetFrequency, DatasetId, MarketDataKind

SOURCE = "cboe"
INDEX_ID = DatasetId(SOURCE, MarketDataKind.BARS, "vol_indices", DatasetFrequency.DAY)
VX_ID = DatasetId(SOURCE, MarketDataKind.FUTURES_CHAIN, "vx", DatasetFrequency.DAY)


def ingest_cboe(
    src: Optional[Path] = None,
    *,
    settings: Optional[QuantDataSettings] = None,
    stamp: Optional[str] = None,
) -> dict[str, IngestManifest]:
    """Ingest whichever of the two kinds of file the folder holds; raise when it holds neither."""
    settings = settings or QuantDataSettings.from_env()
    src = Path(src) if src else inbox(settings, SOURCE)
    out: dict[str, IngestManifest] = {}
    if find_files(src, ["*_history.csv"]):
        out["indices"] = run_local_ingest(
            ds=INDEX_ID,
            description="Cboe index histories (VIX, VIX9D, VVIX, SKEW, ...), daily",
            src=src,
            parse=cboe.parse_indices,
            settings=settings,
            request={"source": cboe.INDEX_URL},
            stamp=stamp,
        )
    if find_files(src, ["vx_*.csv", "cfe_*_vx.csv"]):
        out["vx"] = run_local_ingest(
            ds=VX_ID,
            description="Cboe CFE VIX futures daily settlements, one file per contract",
            src=src,
            parse=cboe.parse_vx,
            settings=settings,
            request={"source": cboe.VX_PAGE, "contract_list": cboe.VX_LIST_URL},
            stamp=stamp,
        )
    if not out:
        raise FileNotFoundError(
            "no <SYMBOL>_History.csv or VX_<expiry>.csv files to read"
        )
    return out


def load_cboe_index(
    symbols: Optional[Sequence[str]] = None,
    *,
    settings: Optional[QuantDataSettings] = None,
) -> pd.DataFrame:
    settings = settings or QuantDataSettings.from_env()
    return read_table(settings, INDEX_ID, "daily", key="symbol", values=symbols)


def load_vx(
    settings: Optional[QuantDataSettings] = None, *, monthly: bool = False
) -> pd.DataFrame:
    """Daily rows per VX contract (a missing price is NaN, never 0); ``monthly=True`` drops the weekly contracts."""
    settings = settings or QuantDataSettings.from_env()
    frame = read_table(settings, VX_ID, "settlements")
    return (
        frame[frame["duration_type"] == "M"].reset_index(drop=True)
        if monthly
        else frame
    )


def load_vx_totals(settings: Optional[QuantDataSettings] = None) -> pd.DataFrame:
    """CFE's own daily totals over all VX contracts; empty when the drop had no ``cfevoloi.csv``."""
    return read_table(
        settings or QuantDataSettings.from_env(), VX_ID, "exchange_totals"
    )


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument(
        "--src",
        type=Path,
        default=None,
        help="folder with the CSVs (default: the lake inbox)",
    )
    args = ap.parse_args(argv)
    for kind, manifest in ingest_cboe(args.src).items():
        out = manifest.outputs
        print(
            f"{manifest.dataset}: {manifest.status}, {out['rows']:,} rows from {len(manifest.files)} files, "
            f"{out['sessions'][0]} -> {out['sessions'][1]}; {manifest.condition}; anomalies {manifest.anomalies}"
        )
    print("Next: python -m alpha_research.quant_data.verify_cboe")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
