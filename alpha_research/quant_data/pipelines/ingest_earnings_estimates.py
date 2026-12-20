"""Snapshot today's analyst consensus for the earnings watch, once a day (DATA-5).

Yahoo gives today's consensus only, so a day without a snapshot is lost for good. The run therefore works hard to
get today (it waits and retries when the network or Yahoo refuses) and never touches another day:

- ``as_of`` is the UTC date at the start of the run, and ``fetched_at`` the instant of each answer. If UTC midnight
  passes while a company is still being retried, the run stops: the next day's answer is not filed under this one.
- Append-only. Each run writes new files and changes none. A company that already has rows for the day is skipped, so
  a rerun adds no duplicates and only picks up the companies that failed earlier **the same day**.
- A company that failed, and a day on which no run happened, is one line in ``_gaps.jsonl``. Gaps are never filled.

The companies come from ``config/universe/earnings_watch.yaml``.

Layout:
  {lake}/raw/yfinance/estimates/earnings_watch/1d/date={D}/{HHMMSS}.json.gz     the answers as received
  {lake}/clean/yfinance/estimates/earnings_watch/1d/date={D}/{HHMMSS}.parquet   one row per company, period, field
  {lake}/clean/yfinance/estimates/earnings_watch/1d/_manifests/{D}T{HHMMSS}.json
  {lake}/clean/yfinance/estimates/earnings_watch/1d/_gaps.jsonl

Exit code: 0 when every company has rows for the day, else 1.

Usage:
  python -m alpha_research.quant_data.pipelines.ingest_earnings_estimates
"""

from __future__ import annotations

import argparse
import fcntl
import gzip
import hashlib
import json
import logging
import sys
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Callable, Iterator, Optional, Sequence

import pandas as pd
import yaml

from alpha_research.quant_data.connectors import yahoo_estimates as ye
from alpha_research.quant_data.io.databento_batch import IngestManifest
from alpha_research.quant_data.paths import DataLakeConfig, dataset_root
from alpha_research.quant_data.qconfig import QuantDataSettings
from alpha_research.quant_data.spec import (
    DatasetFrequency,
    DatasetId,
    DatasetLayer,
    MarketDataKind,
)
from alpha_research.quant_data.tracker import record_safely

log = logging.getLogger(__name__)

ESTIMATES_ID = DatasetId(
    "yfinance", MarketDataKind.ESTIMATES, "earnings_watch", DatasetFrequency.DAY
)
UNIVERSE = (
    Path(__file__).resolve().parents[3] / "config" / "universe" / "earnings_watch.yaml"
)
GAPS = "_gaps.jsonl"
ALL = "*"  # a gap line for every company: no run that day
PAUSE = 0.5  # seconds between companies
#: seconds to wait before each round over the companies still missing. The long ones cover a laptop that has just
#: woken without a network, and throttling.
ROUND_WAITS = (0, 30, 120, 600)

Fetcher = Callable[[str], dict[str, Any]]
Clock = Callable[[], pd.Timestamp]


def utc_now() -> pd.Timestamp:
    return pd.Timestamp.now(tz="UTC")


def load_universe(path: Path = UNIVERSE) -> list[str]:
    companies = yaml.safe_load(Path(path).read_text())["companies"]
    tickers = [c["ticker"] for c in companies]
    if not tickers or len(set(tickers)) != len(tickers):
        raise ValueError(f"{path}: the list of companies is empty or has duplicates")
    return tickers


def roots(settings: QuantDataSettings) -> tuple[Path, Path]:
    """(raw root, clean root) of the dataset."""
    lake = DataLakeConfig(root=Path(settings.data_lake_root))
    return (
        dataset_root(lake, layer=DatasetLayer.RAW, dataset_id=ESTIMATES_ID),
        dataset_root(lake, layer=DatasetLayer.CLEAN, dataset_id=ESTIMATES_ID),
    )


def snapshot_days(clean_root: Path) -> list[str]:
    """Days with at least one stored file, oldest first."""
    return sorted(
        d.name.split("=", 1)[1]
        for d in clean_root.glob("date=*")
        if any(d.glob("*.parquet"))
    )


def read_day(clean_root: Path, day: str) -> pd.DataFrame:
    """Every row stored for one day (empty frame if none)."""
    files = sorted((clean_root / f"date={day}").glob("*.parquet"))
    if not files:
        return pd.DataFrame(columns=list(ye.COLUMNS))
    # partitioning=None: `date=` is the folder of `as_of`, not a column of its own
    parts = [pd.read_parquet(f, partitioning=None) for f in files]
    return pd.concat(parts, ignore_index=True)


def read_gaps(clean_root: Path) -> list[dict[str, Any]]:
    """Logged gaps, without the companies that a later run of the same day did get."""
    path = clean_root / GAPS
    if not path.exists():
        return []
    out, stored = [], {}
    for line in path.read_text().splitlines():
        gap = json.loads(line)
        day = gap["as_of"]
        if day not in stored:
            stored[day] = set(read_day(clean_root, day)["ticker"])
        if gap["ticker"] not in stored[day]:
            out.append(gap)
    return out


def missed_days(clean_root: Path, today: str) -> list[str]:
    """Days between the first snapshot and today that have neither rows nor a gap line."""
    days = snapshot_days(clean_root)
    if not days or days[0] >= today:
        return []
    known = set(days) | {g["as_of"] for g in read_gaps(clean_root)}
    span = pd.date_range(days[0], today, inclusive="left")
    return [d for d in span.strftime("%Y-%m-%d") if d not in known]


def _log_gaps(clean_root: Path, gaps: list[dict[str, str]]) -> None:
    if gaps:
        with (clean_root / GAPS).open("a") as f:
            f.writelines(json.dumps(g, sort_keys=True) + "\n" for g in gaps)


@contextmanager
def _single_run(clean_root: Path) -> Iterator[None]:
    """One run at a time: two at once could both store the same company."""
    clean_root.mkdir(parents=True, exist_ok=True)
    with (clean_root / ".lock").open("w") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        yield


def _write_new(path: Path, write: Callable[[Path], Any]) -> None:
    """Write a file that must not exist yet, whole or not at all."""
    if path.exists():
        raise FileExistsError(f"append-only: {path.name} is already there")
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    write(tmp)
    tmp.replace(path)


def collect(
    tickers: Sequence[str],
    as_of: str,
    *,
    fetch: Fetcher,
    now: Clock,
    sleep: Callable[[float], None],
    waits: Sequence[float] = ROUND_WAITS,
) -> tuple[dict[str, tuple[pd.Timestamp, dict[str, Any]]], dict[str, str]]:
    """({company: (fetched_at, answer)}, {company: why it failed}), retrying the missing ones round by round."""
    got: dict[str, tuple[pd.Timestamp, dict[str, Any]]] = {}
    failed: dict[str, str] = {t: "not tried" for t in tickers}
    gone: set[str] = set()
    for wait in waits:
        todo = [t for t in tickers if t in failed and t not in gone]
        if not todo:
            break
        if wait:
            log.warning("%d companies missing, next try in %ss", len(todo), wait)
            sleep(wait)
        for ticker in todo:
            if str(now().date()) != as_of:
                for t in todo:
                    if t in failed:
                        failed[t] += " (stopped: the UTC day ended)"
                return got, failed
            try:
                answer = fetch(ticker)
                fetched_at = now()
            except (
                Exception
            ) as e:  # noqa: BLE001 - one company must not stop the others
                failed[ticker] = f"{type(e).__name__}: {str(e)[:200]}"
                if isinstance(e, ye.NoEstimates):
                    gone.add(ticker)
            else:
                if str(fetched_at.date()) == as_of:
                    got[ticker] = (fetched_at, answer)
                    del failed[ticker]
            sleep(PAUSE)
    return got, failed


def snapshot(
    *,
    fetch: Fetcher = ye.fetch,
    tickers: Optional[Sequence[str]] = None,
    settings: Optional[QuantDataSettings] = None,
    now: Clock = utc_now,
    sleep: Callable[[float], None] = time.sleep,
) -> IngestManifest:
    """Store today's consensus for every company that has none yet today."""
    settings = settings or QuantDataSettings.from_env()
    tickers = list(tickers) if tickers is not None else load_universe()
    raw_root, clean_root = roots(settings)
    with _single_run(clean_root):
        started = now()
        as_of, stamp = str(started.date()), started.strftime("%H%M%S")
        stored = set(read_day(clean_root, as_of)["ticker"])
        todo = [t for t in tickers if t not in stored]
        manifest = IngestManifest(
            dataset=ESTIMATES_ID.slug(),
            request={"as_of": as_of, "universe": tickers, "asked": todo},
        )
        if not todo:
            manifest.status = "skipped"
            return manifest

        path = clean_root / "_manifests" / f"{as_of}T{stamp}.json"
        missed = missed_days(clean_root, as_of)
        failed: dict[str, str] = {}
        rows = 0
        try:
            got, failed = collect(todo, as_of, fetch=fetch, now=now, sleep=sleep)
            if got:
                blob = json.dumps(
                    {
                        t: {"fetched_at": ts.isoformat(), "modules": answer}
                        for t, (ts, answer) in got.items()
                    },
                    sort_keys=True,
                ).encode()
                raw = raw_root / f"date={as_of}" / f"{stamp}.json.gz"
                _write_new(raw, lambda p: p.write_bytes(gzip.compress(blob, mtime=0)))
                manifest.files.append(
                    {
                        "raw": str(raw.relative_to(raw_root)),
                        "sha256": hashlib.sha256(blob).hexdigest(),
                    }
                )
            parts = []
            for ticker, (fetched_at, answer) in got.items():
                try:
                    parts.append(
                        ye.parse(
                            ticker,
                            answer,
                            as_of=pd.Timestamp(as_of),
                            fetched_at=fetched_at,
                        )
                    )
                except Exception as e:  # noqa: BLE001 - the answer is kept in raw
                    failed[ticker] = f"not parsed, {type(e).__name__}: {str(e)[:200]}"
            if parts:
                frame = pd.concat(parts, ignore_index=True)
                if frame.duplicated(ye.KEY).any():
                    raise ValueError("duplicate keys in one snapshot")
                target = clean_root / f"date={as_of}" / f"{stamp}.parquet"
                _write_new(target, lambda p: frame.to_parquet(p, index=False))
                rows = len(frame)
            manifest.status = (
                "success" if not failed else "partial" if rows else "failed"
            )
        except Exception as e:
            manifest.status, manifest.error = "failed", f"{type(e).__name__}: {e}"
            failed = {t: failed.get(t, "run failed") for t in todo}
            raise
        finally:
            logged_at = now().isoformat()
            _log_gaps(
                clean_root,
                [
                    {
                        "as_of": d,
                        "ticker": ALL,
                        "reason": "no run",
                        "logged_at": logged_at,
                    }
                    for d in missed
                ]
                + [
                    {"as_of": as_of, "ticker": t, "reason": r, "logged_at": logged_at}
                    for t, r in failed.items()
                ],
            )
            manifest.outputs = {
                "rows": rows,
                "companies": len(todo) - len(failed),
                "sessions": [as_of, as_of],
                "failed": failed,
                "missed_days": missed,
            }
            manifest.anomalies = {
                "failed_companies": len(failed),
                "missed_days": len(missed),
            }
            manifest.write(path)
            record_safely(
                "ingest",
                ESTIMATES_ID.slug(),
                _summary(manifest),
                status=manifest.status,
                ref=str(path),
                details={"anomalies": manifest.anomalies},
            )
    return manifest


def _summary(manifest: IngestManifest) -> str:
    out = manifest.outputs
    text = f"rows {out['rows']:,}, {out['companies']} companies, as of {manifest.request['as_of']}"
    if out["failed"]:
        text += f"; GAP for {', '.join(out['failed'])}"
    if out["missed_days"]:
        text += f"; days without a run: {', '.join(out['missed_days'])}"
    return text


def main() -> int:
    argparse.ArgumentParser(description=__doc__.split("\n\n")[0]).parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    m = snapshot()
    if m.status == "skipped":
        print(f"skipped: every company already has rows for {m.request['as_of']}")
        return 0
    print(f"{m.status}: {_summary(m)}")
    for ticker, reason in m.outputs["failed"].items():
        print(f"  gap {ticker}: {reason}")
    return 0 if m.status == "success" else 1


if __name__ == "__main__":
    sys.exit(main())
