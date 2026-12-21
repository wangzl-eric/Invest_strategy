"""G210: verify_fred's L4 (value_available_at = date + registered lag), read-only, on a COPY of the FRED lake.

Usage, from a checkout whose pit.py you want to test (main, or PR 391's head):
    python docs/plans/2026-12-21_g210_check/l4_readonly.py <copy of the lake root>

The copy needs clean/fred/macro/global/native and raw/fred/macro/global/native. Nothing is written: no report, no
tracker event, no lake file. Part 1 checks every clean series file; part 2 runs ``verify_fred.verify`` itself, which
checks only the series in the last ingest's manifest.
"""

import sys
from pathlib import Path

import pandas as pd

from alpha_research.quant_data import verify_fred as vf
from alpha_research.quant_data.connectors import fred_series as fs
from alpha_research.quant_data.qconfig import QuantDataSettings


def main(root: Path) -> None:
    clean_root = root / "clean/fred/macro/global/native"
    mismatch, unregistered, n = [], [], 0
    for part in sorted(clean_root.glob("series_id=*")):
        sid = part.name.split("=", 1)[1]
        clean = pd.read_parquet(part / "part-000.parquet")
        try:
            expected = fs.with_availability(clean[["date", "value"]], sid)[
                "value_available_at"
            ]
        except KeyError:
            unregistered.append(sid)
            continue
        n += 1
        if (clean["value_available_at"].reset_index(drop=True) != expected).any():
            first = (
                clean["value_available_at"]
                .iloc[0]
                .tz_convert(fs.ET)
                .tz_localize(None)
                .normalize()
            )
            mismatch.append(
                f"{sid}: stored {(first - clean['date'].iloc[0]).days}d, registered {fs.lag_days(sid)}d"
            )
    print(
        f"part 1: {n} registered series checked, {len(mismatch)} with stored lag != registered lag"
    )
    for line in mismatch:
        print("  ", line)
    print(
        f"part 1: {len(unregistered)} clean series with no registered lag: {', '.join(unregistered)}"
    )

    settings = QuantDataSettings(
        data_lake_root=root, meta_db_url="sqlite://", duckdb_path=root / "unused.duckdb"
    )
    try:
        report = vf.verify(settings=settings, today="2026-12-21")
    except KeyError as e:
        print(f"part 2: verify_fred.verify stops before L4: KeyError {e}")
        return
    fails = [
        k for k, r in report["per_series"].items() if r["fail"].get("availability")
    ]
    print(
        f"part 2: verify status {report['status']}, {len(report['per_series'])} series in the manifest, L4 fails {fails}"
    )


if __name__ == "__main__":
    main(Path(sys.argv[1]))
