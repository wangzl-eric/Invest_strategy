"""yfinance ETF daily history -> raw snapshots + clean bars / actions (SOP L0, L7).

Every run fetches each symbol's full history, keeps the as-received frame as a
dated raw snapshot (content sha256 in the manifest), diffs it against the
previous snapshot (vendor revisions, SOP L7.3), and rebuilds the clean layer:
bars as traded with a forward total-return index, and corporate actions. All
symbols are fetched before anything is written: one failed symbol fails the run
and leaves the clean layer untouched.

Layout:
  {lake}/raw/yfinance/bars/etf_us/1d/ingest={YYYY-MM-DD}/{SYMBOL}.parquet
  {lake}/clean/yfinance/bars/etf_us/1d/symbol={SYMBOL}/part-000.parquet
  {lake}/clean/yfinance/corporate_actions/etf_us/1d/symbol={SYMBOL}/part-000.parquet
  {lake}/clean/yfinance/bars/etf_us/1d/_ingest_manifest.json

Usage:
  python -m alpha_research.quant_data.pipelines.ingest_etf_bars
  python -m alpha_research.quant_data.pipelines.ingest_etf_bars --symbols SPY,TLT
  python -m alpha_research.quant_data.pipelines.ingest_etf_bars --universe vix_etp   # G117: VIX futures ETPs
"""

from __future__ import annotations

import argparse
import json
import logging
import time
from datetime import date
from pathlib import Path
from typing import Any, Callable, Optional

import pandas as pd
import yaml

from alpha_research.quant_data import dividend_calendar
from alpha_research.quant_data.connectors import yfinance_etf as yfe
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
from alpha_research.quant_data.tracker import record_ingest, record_safely

log = logging.getLogger(__name__)

UNIVERSE = "etf_us"
UNIVERSE_FILE = Path(__file__).resolve().parents[3] / "config/universe/etf_lake.yaml"
BARS_ID = DatasetId("yfinance", MarketDataKind.BARS, UNIVERSE, DatasetFrequency.DAY)
ACTIONS_ID = DatasetId(
    "yfinance", MarketDataKind.CORPORATE_ACTIONS, UNIVERSE, DatasetFrequency.DAY
)

Fetcher = Callable[[str], tuple[pd.DataFrame, dict[str, Any]]]


#: VIX futures ETPs (G117): a dataset of their own (``yfinance/bars/vix_etp/1d``), so they carry their own
#: verification and owner sign-off and are never read as part of ``etf_us``.
VIX_UNIVERSE = "vix_etp"
VIX_ETPS = ("VIXY", "VIXM", "VXX", "VXZ", "SVXY", "UVXY")

#: Funds drawn as comparison lines on charts only (G312, DX217): QQQ for the Nasdaq-100, DIA for the Dow Jones.
#: A dataset of their own (``yfinance/bars/benchmark_etf/1d``) with its own verification and owner sign-off, so
#: that no strategy universe and no signed-off dataset changes because a line was added to a chart.
BENCHMARK_UNIVERSE = "benchmark_etf"
BENCHMARK_ETFS = ("QQQ", "DIA")

#: Universes with a fixed list; ``etf_us`` reads ``UNIVERSE_FILE``.
FIXED_UNIVERSES = {VIX_UNIVERSE: VIX_ETPS, BENCHMARK_UNIVERSE: BENCHMARK_ETFS}


def dataset_ids(universe: str = UNIVERSE) -> tuple[DatasetId, DatasetId]:
    """(bars, corporate actions) dataset ids of one universe."""
    return (
        DatasetId("yfinance", MarketDataKind.BARS, universe, DatasetFrequency.DAY),
        DatasetId(
            "yfinance",
            MarketDataKind.CORPORATE_ACTIONS,
            universe,
            DatasetFrequency.DAY,
        ),
    )


def load_universe(path: Path = UNIVERSE_FILE) -> list[str]:
    """Every ticker in the (arbitrarily nested) universe file, in file order."""

    def walk(node: Any) -> list[str]:
        if isinstance(node, dict):
            return [t for v in node.values() for t in walk(v)]
        if isinstance(node, list):
            return [str(t).upper() for t in node]
        return []

    tickers = walk(yaml.safe_load(Path(path).read_text()))
    return list(dict.fromkeys(tickers))


def previous_snapshot(raw_root: Path, symbol: str, today: str) -> Optional[Path]:
    """Latest snapshot of ``symbol`` from an ingest day before ``today``."""
    days = sorted(
        d
        for d in raw_root.glob("ingest=*")
        if d.name.split("=", 1)[1] < today and (d / f"{symbol}.parquet").exists()
    )
    return days[-1] / f"{symbol}.parquet" if days else None


def _write(df: pd.DataFrame, root: Path, symbol: str) -> None:
    out = root / f"symbol={symbol}"
    out.mkdir(parents=True, exist_ok=True)
    # hive-partitioned: `symbol` lives in the path, not in the file
    df.to_parquet(out / "part-000.parquet", index=False)


def _carry_over(manifest: IngestManifest, bars_root: Path, fetched: set) -> None:
    """ETF-KI-1: a ``--symbols`` run keeps every other symbol of the last good manifest.

    The clean layer is per symbol and a subset run rewrites only its own symbols, so the
    manifest must still list the others (with their original snapshots), or
    ``verify_etf`` — which walks the manifest — loses them.
    """
    path = bars_root / "_ingest_manifest.json"
    if not path.exists():
        return
    prior = json.loads(path.read_text())
    if prior.get("status") != "success":
        return
    kept = [f for f in prior.get("files", []) if f.get("symbol") not in fetched]
    if kept:
        manifest.files = kept + manifest.files
        manifest.request["carried_over"] = {
            "from_manifest": prior.get("started_at"),
            "symbols": [f["symbol"] for f in kept],
        }


def _totals(files: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "rows": sum(int(f["rows"]) for f in files),
        "symbols": len(files),
        "action_rows": sum(int(f.get("actions", 0)) for f in files),
        "sessions": [
            min(f["first_session"] for f in files),
            max(f["last_session"] for f in files),
        ],
    }


def new_dividend_gaps(
    universe: str,
    funds: list[str],
    bars_root: Path,
    actions_root: Path,
) -> str:
    """Print the dividend gaps of the ``funds`` just written that the known list does not hold (G313).

    Returns the words for the ledger event. It informs only: the lake is written by now, and a fault in here is
    printed and said in the event, never raised.
    """
    try:

        def read(root: Path) -> dict[str, pd.DataFrame]:
            return {
                f: pd.read_parquet(root / f"symbol={f}" / "part-000.parquet")
                for f in funds
            }

        actions = read(actions_root)
        found, too_short = dividend_calendar.dataset_gaps(actions, read(bars_root))
        listed = dividend_calendar.load_known(universe)
        new = dividend_calendar.compare(found, listed, actions)[1]
        unlisted = []  # funds too short to judge that the list does not say are
        for row in new.itertuples():
            if row.kind == "short":
                unlisted.append(row.fund)
                print(
                    f"NEW dividend gap: {row.fund} has too few payments to judge and is not listed as such"
                )
                continue
            print(
                f"NEW dividend gap: {row.fund} {row.kind} {row.date.date()} ({row.pct:.2f}% of price)"
            )
        names = f"; too short and not listed: {', '.join(unlisted)}" if unlisted else ""
        return f"new dividend gaps {len(new)} ({len(too_short)} funds too short to judge{names})"
    except Exception as e:  # noqa: BLE001 - a check must never break an ingest
        print(f"dividend gap check failed: {type(e).__name__}: {e}")
        return f"dividend gap check FAILED: {type(e).__name__}: {str(e)[:120]}"


def ingest_etf_bars(
    symbols: list[str],
    *,
    fetch: Fetcher = yfe.fetch_history,
    pause: float = 0.5,
    settings: Optional[QuantDataSettings] = None,
    today: Optional[str] = None,
    universe: str = UNIVERSE,
) -> IngestManifest:
    bars_id, actions_id = dataset_ids(universe)
    settings = settings or QuantDataSettings.from_env()
    today = today or date.today().isoformat()
    lake = DataLakeConfig(root=settings.data_lake_root)
    raw_root = dataset_root(lake, layer=DatasetLayer.RAW, dataset_id=bars_id)
    bars_root = dataset_root(lake, layer=DatasetLayer.CLEAN, dataset_id=bars_id)
    actions_root = dataset_root(lake, layer=DatasetLayer.CLEAN, dataset_id=actions_id)
    manifest = IngestManifest(
        dataset=bars_id.slug(),
        request={"source": "yfinance", "symbols": symbols, "ingest_date": today},
    )

    init_meta_db(settings)
    with get_meta_db_context(settings) as db:
        reg = register_dataset_version(
            db, ds=bars_id, description="yfinance ETF daily bars (as traded) + TR"
        )
        run = start_ingestion_run(
            db, dataset_version_id=reg.dataset_version_id, parameters=manifest.request
        )
        try:
            fetched: dict[str, tuple[pd.DataFrame, dict[str, Any]]] = {}
            errors: dict[str, str] = {}
            for i, sym in enumerate(symbols):
                try:
                    fetched[sym] = fetch(sym)
                    if fetched[sym][0].empty:
                        errors[sym] = "empty history"
                except Exception as e:  # noqa: BLE001 - collected, run fails below
                    errors[sym] = f"{type(e).__name__}: {e}"
                if pause and i < len(symbols) - 1:
                    time.sleep(pause)
            if errors:
                raise RuntimeError(f"fetch failed for {sorted(errors)}: {errors}")

            n_rows = n_actions = n_revised = n_deleted = n_start = 0
            sessions: list[pd.Timestamp] = []
            snap_dir = raw_root / f"ingest={today}"
            snap_dir.mkdir(parents=True, exist_ok=True)
            for sym, (snap, info) in fetched.items():
                prev_path = previous_snapshot(raw_root, sym, today)
                rev = (
                    yfe.revisions(pd.read_parquet(prev_path), snap)
                    if prev_path
                    else pd.DataFrame(columns=["session_date", "fields"])
                )
                snap_path = snap_dir / f"{sym}.parquet"
                snap.to_parquet(snap_path, index=False)
                bars, actions = yfe.build_clean(snap)
                _write(bars, bars_root, sym)
                _write(actions, actions_root, sym)

                first = str(bars["session_date"].iloc[0].date())
                start_ok = info.get("first_trade_date") in (None, first)
                deleted = int((rev["fields"] == "deleted").sum())
                manifest.files.append(
                    {
                        "symbol": sym,
                        "snapshot": f"ingest={today}/{sym}.parquet",
                        "sha256": yfe.snapshot_sha256(snap),
                        "rows": len(bars),
                        "first_session": first,
                        "last_session": str(bars["session_date"].iloc[-1].date()),
                        "inception": info.get("first_trade_date"),
                        "actions": len(actions),
                        "revised_sessions": len(rev) - deleted,
                        "deleted_sessions": deleted,
                        "revision_sample": rev.head(20).astype(str).to_dict("records"),
                        "previous_snapshot": prev_path.parent.name if prev_path else "",
                        **{k: v for k, v in info.items() if k != "first_trade_date"},
                    }
                )
                n_rows += len(bars)
                n_actions += len(actions)
                n_revised += len(rev) - deleted
                n_deleted += deleted
                n_start += 0 if start_ok else 1
                sessions += [bars["session_date"].min(), bars["session_date"].max()]

            this_run = {
                "rows": n_rows,
                "symbols": len(fetched),
                "action_rows": n_actions,
                "sessions": [str(min(sessions).date()), str(max(sessions).date())],
            }
            _carry_over(manifest, bars_root, set(fetched))
            manifest.outputs = {**_totals(manifest.files), "this_run": this_run}
            manifest.anomalies = {
                "revised_sessions": n_revised,
                "deleted_sessions": n_deleted,
                "start_not_inception": n_start,
            }
            manifest.status = "success"
            finish_ingestion_run(db, run_id=run.id, status="success")
        except Exception as e:
            manifest.status, manifest.error = "failed", str(e)
            finish_ingestion_run(db, run_id=run.id, status="failed", error=str(e))
            raise
        finally:
            manifest.write(bars_root / "_ingest_manifest.json")
            stamp = manifest.started_at.replace(":", "").replace("+", "_")
            manifest.write(raw_root / "_manifests" / f"{stamp}.json")
            record_ingest(bars_id.slug(), manifest, bars_root / "_ingest_manifest.json")
            if manifest.status == "success":
                gap_words = ""
                if universe in dividend_calendar.CHECKED_UNIVERSES:
                    gap_words = "; " + new_dividend_gaps(
                        universe,
                        list(fetched),
                        bars_root,
                        actions_root,
                    )
                record_safely(
                    "ingest",
                    actions_id.slug(),
                    f"rows {manifest.outputs['action_rows']:,} "
                    f"(dividends, capital gains, splits; {len(fetched)} symbols){gap_words}",
                    status="success",
                    ref=str(bars_root / "_ingest_manifest.json"),
                )
    return manifest


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("--symbols", help="comma-separated; default: the universe file")
    p.add_argument(
        "--universe",
        default=UNIVERSE,
        choices=(UNIVERSE, *FIXED_UNIVERSES),
        help="etf_us (default), vix_etp or benchmark_etf, each its own dataset",
    )
    args = p.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    symbols = (
        [s.strip().upper() for s in args.symbols.split(",") if s.strip()]
        if args.symbols
        else list(FIXED_UNIVERSES[args.universe])
        if args.universe in FIXED_UNIVERSES
        else load_universe()
    )
    m = ingest_etf_bars(symbols, universe=args.universe)
    print(f"{m.status}: {m.outputs} anomalies={m.anomalies}")


if __name__ == "__main__":
    main()
