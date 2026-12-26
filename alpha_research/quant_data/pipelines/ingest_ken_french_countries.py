"""Ken French's country market file (local folder) -> raw copy + one clean table (G297).

Reads ``F-F_International_Countries.zip`` from ``{lake}/inbox/ken_french/`` (or ``--src``); the factor files in the
same folder are left alone. No network code path. Layout assumptions and the licence are in
:mod:`alpha_research.quant_data.connectors.ken_french_countries`.

Layout:
  {lake}/raw/ken_french/factors/countries/native/{stamp}/...                 the zip as received
  {lake}/clean/ken_french/factors/countries/native/table=monthly_local/part-000.parquet

Schema: ``date`` (month end), ``series`` (``AUS``, ``CAN``, ``DEU``, ``FRA``, ``GBR``), ``value`` (the month's
value-weighted market return in local currency, decimal; missing codes -> NaN). Realised returns of the month, not
a signal: the library rebuilds its history at each release.

Usage:
  python -m alpha_research.quant_data.pipelines.ingest_ken_french_countries [--src FOLDER] [--headers]

``--headers`` writes nothing and prints each section's header lines, row count and first and last row date.
"""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Optional, Sequence

import pandas as pd

from alpha_research.quant_data.connectors import ken_french as kf
from alpha_research.quant_data.connectors import ken_french_countries as kfc
from alpha_research.quant_data.connectors.local_files import (
    inbox,
    read_table,
    run_local_ingest,
)
from alpha_research.quant_data.io.databento_batch import IngestManifest
from alpha_research.quant_data.qconfig import QuantDataSettings
from alpha_research.quant_data.spec import DatasetFrequency, DatasetId, MarketDataKind

SOURCE = "ken_french"
COUNTRIES_ID = DatasetId(
    SOURCE, MarketDataKind.FACTORS, "countries", DatasetFrequency.NATIVE
)


def ingest_ken_french_countries(
    src: Optional[Path] = None,
    *,
    settings: Optional[QuantDataSettings] = None,
    stamp: Optional[str] = None,
) -> IngestManifest:
    settings = settings or QuantDataSettings.from_env()
    return run_local_ingest(
        ds=COUNTRIES_ID,
        description="Ken French Data Library: country market returns in local currency, monthly, five countries",
        src=Path(src) if src else inbox(settings, SOURCE),
        parse=kfc.parse_folder,
        settings=settings,
        request={"source": kf.LIBRARY_URL},
        stamp=stamp,
    )


def load_countries(*, settings: Optional[QuantDataSettings] = None) -> pd.DataFrame:
    """``month end x country code`` local-currency returns (empty when not ingested)."""
    settings = settings or QuantDataSettings.from_env()
    frame = read_table(settings, COUNTRIES_ID, kfc.TABLE)
    if frame.empty:
        return frame
    return frame.pivot(index="date", columns="series", values="value").sort_index()


def header_lines(src: Path) -> list[str]:
    """What each country file says above its sections: header text, row counts and dates. No value."""
    texts, other = kfc.country_members(kfc.country_zip(src))
    out = []
    for code in sorted(texts):
        for block in kfc.split_blocks(texts[code], code):
            out.append(
                f"{code}: {len(block.rows)} rows {block.rows[0][0]}..{block.rows[-1][0]} "
                f"| {' | '.join(kfc.shown_header(block))}"
            )
    out.append(f"other files in the zip: {sorted(other)}")
    return out


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument(
        "--src",
        type=Path,
        default=None,
        help="folder with the zip (default: the lake inbox)",
    )
    ap.add_argument(
        "--headers",
        action="store_true",
        help="print header lines and row dates only; write nothing",
    )
    args = ap.parse_args(argv)
    if args.headers:
        src = args.src or inbox(QuantDataSettings.from_env(), SOURCE)
        print("\n".join(header_lines(src)))
        return 0
    manifest = ingest_ken_french_countries(args.src)
    entry = manifest.outputs[kfc.TABLE]
    print(
        f"{COUNTRIES_ID.slug()}: {manifest.status}, {entry['rows']:,} rows "
        f"{entry['sessions'][0]} -> {entry['sessions'][1]}; anomalies: {manifest.anomalies}"
    )
    print("Next: python -m alpha_research.quant_data.verify_ken_french_countries")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
