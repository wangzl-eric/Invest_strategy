"""ALFRED vintages of FRED series -> raw snapshots + clean real-time observations (G206, IDEA-106).

FRED keeps one value per reference period, the latest revision. ALFRED keeps every value a series has
had, each with the day it was published (``realtime_start``). This pipeline stores all of them, so a
study can read each month as it was first published, on the day it was published, instead of a revised
value at a guessed lag (the residual look-ahead named in ``connectors/fred_series.py``).

What a row means: observation ``date`` (FRED's reference date, the month start) had ``value`` from
``realtime_start`` on, until the next row of the same date. The first row of a date is its first
publication only from the series' first vintage on; observations older than that first vintage all carry
the first vintage's date and are not real-time (the verifier reports where real time starts).

A row with an empty ``value`` (NaN) is kept: ALFRED's '.' means the observation had no value in that
vintage (withdrawn, as DGORDER's 1958-1991 history in 2001). Dropping those rows made withdrawn values look
live, and a value that came back unchanged look like a revision (found by the first verification run,
2026-12-21, and fixed before any sign-off).

Series: the soft (survey) and hard (activity) sides of IDEA-106. Full history per run, dated raw snapshot
with content sha256, all-or-nothing writes, an ingest event in the data tracker.

Layout:
  {lake}/raw/fred/macro/alfred_us/native/ingest={YYYY-MM-DD}/{SERIES}.parquet
  {lake}/clean/fred/macro/alfred_us/native/series_id={SERIES}/part-000.parquet
  {lake}/clean/fred/macro/alfred_us/native/_ingest_manifest.json

Usage:
  python -m alpha_research.quant_data.pipelines.ingest_alfred [--series UMCSENT,PAYEMS]
"""

from __future__ import annotations

import argparse
import hashlib
import logging
import os
import time
from datetime import date
from typing import Any, Callable, Optional

import pandas as pd

from alpha_research.quant_data.io.databento_batch import IngestManifest
from alpha_research.quant_data.meta_db import get_meta_db_context, init_meta_db
from alpha_research.quant_data.paths import DataLakeConfig, dataset_root
from alpha_research.quant_data.qconfig import QuantDataSettings
from alpha_research.quant_data.registry import (
    finish_ingestion_run,
    register_dataset_version,
    start_ingestion_run,
)
from alpha_research.quant_data.spec import (
    DatasetFrequency,
    DatasetId,
    DatasetLayer,
    MarketDataKind,
)
from alpha_research.quant_data.tracker import record_ingest

log = logging.getLogger(__name__)

ALFRED_ID = DatasetId(
    "fred", MarketDataKind.MACRO, "alfred_us", DatasetFrequency.NATIVE
)
COLUMNS = ("date", "realtime_start", "value")
_INFO_FIELDS = ("title", "frequency", "units", "seasonal_adjustment", "last_updated")

#: side and what each series is: IDEA-106's data table (2026-12-20), plus five unadjusted survey versions
SERIES: dict[str, tuple[str, str]] = {
    "UMCSENT": ("soft", "Michigan consumer sentiment, index"),
    "GACDFSA066MSFRBPHI": (
        "soft",
        "Philadelphia Fed manufacturing, current general activity, diffusion",
    ),
    "NOCDFSA066MSFRBPHI": (
        "soft",
        "Philadelphia Fed manufacturing, current new orders, diffusion",
    ),
    "GACDISA066MSFRBNY": (
        "soft",
        "New York Fed Empire State, current general business conditions, diffusion",
    ),
    "NOCDISA066MSFRBNY": (
        "soft",
        "New York Fed Empire State, current new orders, diffusion",
    ),
    "BACTSAMFRBDAL": (
        "soft",
        "Dallas Fed Texas manufacturing, current general business activity, diffusion",
    ),
    # not seasonally adjusted versions, added after the second verification run (2026-12-21): the seasonally
    # adjusted surveys are re-estimated every year, so their history is revised almost as much as the
    # activity data; a 12-month change needs no seasonal adjustment
    "GACDFNA066MNFRBPHI": (
        "soft",
        "Philadelphia Fed, current general activity, diffusion, not seasonally adjusted",
    ),
    "NOCDFNA066MNFRBPHI": (
        "soft",
        "Philadelphia Fed, current new orders, diffusion, not seasonally adjusted",
    ),
    "GACDINA066MNFRBNY": (
        "soft",
        "New York Fed, current general business conditions, diffusion, not seasonally adjusted",
    ),
    "NOCDINA066MNFRBNY": (
        "soft",
        "New York Fed, current new orders, diffusion, not seasonally adjusted",
    ),
    "BACTUAMFRBDAL": (
        "soft",
        "Dallas Fed, current general business activity, diffusion, not seasonally adjusted",
    ),
    "PAYEMS": ("hard", "nonfarm payrolls, thousands"),
    "INDPRO": ("hard", "industrial production, index"),
    "RSAFS": ("hard", "retail and food services sales, millions of dollars"),
    "HOUST": ("hard", "housing starts, thousands, annual rate"),
    "DGORDER": ("hard", "durable goods new orders, millions of dollars"),
}

Fetcher = Callable[[str], tuple[pd.DataFrame, dict[str, Any]]]


def fetch_all_releases(
    series_id: str, api_key: Optional[str] = None
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Every published value of one series with its publication day, as received ('.' kept as NaN)."""
    from fredapi import Fred

    if api_key is None:
        from core.config import settings

        api_key = settings.market_data.fred_api_key or os.getenv("FRED_API_KEY", "")
    fred = Fred(api_key=api_key)
    raw = fred.get_series_all_releases(series_id)
    info = fred.get_series_info(series_id)
    obs = pd.DataFrame(
        {
            "date": pd.to_datetime(raw["date"]),
            "realtime_start": pd.to_datetime(raw["realtime_start"]),
            "value": pd.to_numeric(raw["value"], errors="coerce"),
        }
    )
    meta = {k: str(info.get(k, "")) for k in _INFO_FIELDS}
    meta["observation_start"] = str(pd.Timestamp(info["observation_start"]).date())
    meta["withdrawn_rows"] = int(obs["value"].isna().sum())
    obs = obs.sort_values(["date", "realtime_start"]).reset_index(drop=True)
    return obs, meta


def snapshot_sha256(obs: pd.DataFrame) -> str:
    payload = obs[list(COLUMNS)].to_csv(
        index=False, float_format="%.12g", date_format="%Y-%m-%d"
    )
    return hashlib.sha256(payload.encode()).hexdigest()


def first_release(obs: pd.DataFrame) -> pd.DataFrame:
    """Each observation's first published value and its publication day (rows without a value skipped)."""
    live = obs.dropna(subset=["value"]).sort_values(["date", "realtime_start"])
    return live.groupby("date", as_index=False).head(1).reset_index(drop=True)


def as_of(obs: pd.DataFrame, when) -> pd.Series:
    """The series as published on ``when`` (date -> value): each date's last row with realtime_start <= when.

    A month whose last row by then is empty was withdrawn (or not yet filled) in that vintage and is left out.
    ``groupby().last()`` would skip the empty row and bring the withdrawn value back (G207, 2026-12-21).
    """
    v = obs[obs["realtime_start"] <= pd.Timestamp(when)]
    last = v.sort_values(["date", "realtime_start"]).groupby("date").tail(1)
    return last.set_index("date")["value"].dropna()


def latest(obs: pd.DataFrame) -> pd.DataFrame:
    """Each observation's latest value (what FRED shows today); withdrawn observations left out."""
    last = obs.sort_values(["date", "realtime_start"]).groupby("date").tail(1)
    return last.dropna(subset=["value"]).reset_index(drop=True)


def ingest_alfred(
    series: list[str],
    *,
    fetch: Fetcher = fetch_all_releases,
    pause: float = 0.5,
    settings: Optional[QuantDataSettings] = None,
    today: Optional[str] = None,
) -> IngestManifest:
    settings = settings or QuantDataSettings.from_env()
    today = today or date.today().isoformat()
    lake = DataLakeConfig(root=settings.data_lake_root)
    raw_root = dataset_root(lake, layer=DatasetLayer.RAW, dataset_id=ALFRED_ID)
    clean_root = dataset_root(lake, layer=DatasetLayer.CLEAN, dataset_id=ALFRED_ID)
    manifest = IngestManifest(
        dataset=ALFRED_ID.slug(),
        request={"source": "alfred", "series": series, "ingest_date": today},
    )
    init_meta_db(settings)
    with get_meta_db_context(settings) as db:
        reg = register_dataset_version(
            db, ds=ALFRED_ID, description="ALFRED vintages, real-time values"
        )
        run = start_ingestion_run(
            db, dataset_version_id=reg.dataset_version_id, parameters=manifest.request
        )
        try:
            fetched: dict[str, tuple[pd.DataFrame, dict[str, Any]]] = {}
            errors: dict[str, str] = {}
            for i, sid in enumerate(series):
                try:
                    if sid not in SERIES:
                        raise KeyError(f"{sid} is not in ingest_alfred.SERIES")
                    fetched[sid] = fetch(sid)
                    if fetched[sid][0].empty:
                        errors[sid] = "empty series"
                except Exception as e:  # noqa: BLE001 - collected, run fails below
                    errors[sid] = f"{type(e).__name__}: {e}"
                if pause and i < len(series) - 1:
                    time.sleep(pause)
            if errors:
                raise RuntimeError(f"fetch failed for {sorted(errors)}: {errors}")

            snap_dir = raw_root / f"ingest={today}"
            snap_dir.mkdir(parents=True, exist_ok=True)
            n_rows, dates = 0, []
            for sid, (obs, info) in fetched.items():
                obs.to_parquet(snap_dir / f"{sid}.parquet", index=False)
                out = clean_root / f"series_id={sid}"
                out.mkdir(parents=True, exist_ok=True)
                obs[list(COLUMNS)].to_parquet(out / "part-000.parquet", index=False)
                first = first_release(obs)
                manifest.files.append(
                    {
                        "series_id": sid,
                        "side": SERIES[sid][0],
                        "snapshot": f"ingest={today}/{sid}.parquet",
                        "sha256": snapshot_sha256(obs),
                        "rows": len(obs),
                        "observations": int(obs["date"].nunique()),
                        "first": str(latest(obs)["date"].min().date()),
                        "withdrawn_rows": int(obs["value"].isna().sum()),
                        "last": str(obs["date"].max().date()),
                        "first_vintage": str(obs["realtime_start"].min().date()),
                        "last_vintage": str(obs["realtime_start"].max().date()),
                        "vintages": int(obs["realtime_start"].nunique()),
                        "revised_observations": int(
                            (
                                obs.dropna(subset=["value"]).groupby("date").size() > 1
                            ).sum()
                        ),
                        "first_release_rows": len(first),
                        **info,
                    }
                )
                n_rows += len(obs)
                dates += [obs["date"].min(), obs["date"].max()]
            manifest.outputs = {
                "rows": n_rows,
                "series": len(fetched),
                "sessions": [str(min(dates).date()), str(max(dates).date())],
            }
            manifest.status = "success"
            finish_ingestion_run(db, run_id=run.id, status="success")
        except Exception as e:
            manifest.status, manifest.error = "failed", str(e)
            finish_ingestion_run(db, run_id=run.id, status="failed", error=str(e))
            raise
        finally:
            manifest.write(clean_root / "_ingest_manifest.json")
            stamp = manifest.started_at.replace(":", "").replace("+", "_")
            manifest.write(raw_root / "_manifests" / f"{stamp}.json")
            record_ingest(
                ALFRED_ID.slug(), manifest, clean_root / "_ingest_manifest.json"
            )
    return manifest


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("--series", help="comma-separated; default: every series in SERIES")
    args = p.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    series = (
        [s.strip().upper() for s in args.series.split(",") if s.strip()]
        if args.series
        else list(SERIES)
    )
    m = ingest_alfred(series)
    print(f"{m.status}: {m.outputs}")


if __name__ == "__main__":
    main()
