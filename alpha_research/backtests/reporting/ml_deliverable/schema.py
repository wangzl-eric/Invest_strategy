"""The saved outputs a deliverable page is built from: run-folder schema ``ml_deliverable/1``, loaded and checked.

A deliverable folder holds ``deliverable.json`` (the page), ``events.json`` (DX69 key events, from SPY alone) and one
run folder per primary or label. A run folder holds ``run.json`` (the book table), ``daily.csv.gz`` (every book's and
both benchmarks' daily series at actual positions), ``assets.csv``, one weights file per strategy book and, for an ML
page, the per-asset returns and the model outputs. Units: simple daily returns as decimals, weights as fractions of
NAV, ISO dates. The full table of files and columns is in ``docs/guides/ml_deliverable_builder.md``.

:func:`load_deliverable` reads everything and raises :class:`SchemaError` naming the file and the rule at the first
violation. Nothing is fitted or recomputed from market data.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd

SCHEMA = "ml_deliverable/1"
KINDS = ("pack", "ml")
BENCHMARKS = ("spy", "equal_weight")
DAILY_NAMES = ("daily.csv.gz", "daily_actual.csv.gz")
SERIES_FIELDS = ("total", "gross", "net")
EVENT_KEYS = (
    "id",
    "name",
    "peak",
    "trough",
    "open",
    "spy_return",
    "sessions",
    "window_start",
    "window_end",
    "clipped_start",
    "clipped_end",
)
POSITION_FIELDS = ("target_weight", "direction", "p_m1", "q", "size", "sigma", "trade")
TOL = 1e-6
EVENT_TOL = 2e-6


class SchemaError(ValueError):
    """A saved output does not follow ``ml_deliverable/1``; the message names the file and the rule."""


@dataclass
class Book:
    id: str
    name: str
    reference: str = "equal_weight"
    color: Optional[str] = None
    visible: bool = True


@dataclass
class Run:
    """One run folder, loaded and checked."""

    folder: Path
    meta: Dict[str, Any]
    daily: pd.DataFrame
    assets: pd.DataFrame
    books: List[Book]
    benchmarks: List[Dict[str, str]]
    weights: Dict[str, pd.DataFrame]
    asset_returns: Optional[pd.DataFrame] = None
    contrib: Dict[str, pd.DataFrame] = field(default_factory=dict)
    ml: Dict[str, Any] = field(default_factory=dict)

    @property
    def run_id(self) -> str:
        return str(self.meta["run_id"])

    @property
    def series(self) -> List[str]:
        """Every series in ``daily``: the strategy books, then the two benchmarks."""
        return [b.id for b in self.books] + [b["id"] for b in self.benchmarks]

    @property
    def names(self) -> Dict[str, str]:
        out = {b.id: b.name for b in self.books}
        out.update({b["id"]: b["name"] for b in self.benchmarks})
        return out

    @property
    def closes(self) -> List[str]:
        """The close before the first return, then the close each return ends at."""
        return [self.daily["position_date"].iloc[0]] + list(self.daily["date"])


@dataclass
class Deliverable:
    folder: Path
    config: Dict[str, Any]
    events: Dict[str, Any]
    runs: List[Run]

    @property
    def kind(self) -> str:
        return str(self.config["kind"])


def _fail(path: Path, rule: str) -> None:
    raise SchemaError(f"{path}: {rule}")


def _json(path: Path) -> Dict[str, Any]:
    if not path.exists():
        _fail(path, "file is missing")
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        _fail(path, f"not valid JSON ({exc})")
    return {}  # unreachable


def _table(path: Path) -> pd.DataFrame:
    if path.suffix == ".parquet":
        return pd.read_parquet(path)
    return pd.read_csv(path)


def _require(frame: pd.DataFrame, path: Path, columns, what: str = "column") -> None:
    missing = [c for c in columns if c not in frame.columns]
    if missing:
        _fail(path, f"missing {what}(s): {', '.join(missing)}")
    bad = [c for c in columns if frame[c].isna().any()]
    if bad:
        _fail(path, f"empty values in required {what}(s): {', '.join(bad)}")


def _resolve(run_dir: Path, meta: Dict[str, Any], key: str, default: str) -> Path:
    """A file of the run: ``run.json`` ``files`` may point at a study's own name (paths relative to the run)."""
    name = (meta.get("files") or {}).get(key)
    if name:
        return (run_dir / name).resolve()
    stem = run_dir / default
    if stem.suffix in (".parquet", ".csv", ".gz", ".json"):
        return stem
    for ext in (".parquet", ".csv.gz", ".csv"):
        if stem.with_name(stem.name + ext).exists():
            return stem.with_name(stem.name + ext)
    return stem.with_name(stem.name + ".parquet")


def _dates(frame: pd.DataFrame, column: str = "date") -> pd.DataFrame:
    """ISO date strings; each distinct value is parsed once (weights files repeat every date many times)."""
    frame = frame.copy()
    values = frame[column].astype(str)
    unique = values.unique()
    iso = pd.to_datetime(unique).strftime("%Y-%m-%d")
    frame[column] = values.map(dict(zip(unique, iso)))
    return frame


# ---------------------------------------------------------------------------
# Pieces
# ---------------------------------------------------------------------------


def load_events(path: Path) -> Dict[str, Any]:
    events = _json(path)
    if not isinstance(events.get("events"), list):
        _fail(path, "needs an 'events' list (DX69 key events from SPY alone)")
    for e in events["events"]:
        missing = [k for k in EVENT_KEYS if k not in e]
        if missing:
            _fail(path, f"event {e.get('id', '?')} lacks {', '.join(missing)}")
    return events


def _books(path: Path, meta: Dict[str, Any]) -> List[Book]:
    raw = meta.get("books")
    if not raw:
        _fail(path, "needs a non-empty 'books' table")
    books, seen = [], set()
    for b in raw:
        if "id" not in b or "name" not in b:
            _fail(path, f"every book needs 'id' and 'name' ({b})")
        if b["id"] in seen or b["id"] in BENCHMARKS or "__" in b["id"]:
            _fail(
                path,
                f"book id '{b['id']}' is repeated, a benchmark id or contains '__'",
            )
        seen.add(b["id"])
        books.append(
            Book(
                id=b["id"],
                name=b["name"],
                reference=b.get("reference", "equal_weight"),
                color=b.get("color"),
                visible=bool(b.get("visible", True)),
            )
        )
    ids = seen | set(BENCHMARKS)
    for b in books:
        if b.reference not in ids or b.reference == b.id:
            _fail(
                path,
                f"book '{b.id}': reference '{b.reference}' is not another book or a benchmark",
            )
    return books


def _benchmarks(path: Path, meta: Dict[str, Any]) -> List[Dict[str, str]]:
    raw = meta.get("benchmarks") or []
    ids = [b.get("id") for b in raw]
    if sorted(ids) != sorted(BENCHMARKS) or any("name" not in b for b in raw):
        _fail(
            path,
            "benchmarks must be exactly 'spy' and 'equal_weight', each with a name (DX69)",
        )
    return [{"id": b["id"], "name": b["name"]} for b in raw]


def _daily(run_dir: Path, meta: Dict[str, Any], series: List[str]) -> pd.DataFrame:
    path = None
    if (meta.get("files") or {}).get("daily"):
        path = _resolve(run_dir, meta, "daily", "daily.csv.gz")
    else:
        for name in DAILY_NAMES:
            if (run_dir / name).exists():
                path = run_dir / name
                break
    if path is None or not path.exists():
        _fail(run_dir / DAILY_NAMES[0], "file is missing")
    daily = pd.read_csv(path)
    cols = ["date", "position_date", "rf"] + [
        f"{s}__{f}" for s in series for f in SERIES_FIELDS
    ]
    _require(daily, path, cols)
    daily = _dates(_dates(daily, "date"), "position_date")
    if not daily["date"].is_monotonic_increasing or daily["date"].duplicated().any():
        _fail(path, "dates must be ascending and unique")
    if (daily["position_date"] >= daily["date"]).any():
        _fail(path, "every position_date must be earlier than its return date")
    for s in series:
        g, n = daily[f"{s}__gross"].to_numpy(float), daily[f"{s}__net"].to_numpy(float)
        if (g < np.abs(n) - TOL).any():
            _fail(path, f"{s}: gross exposure below the absolute net exposure")
        if not np.isfinite(daily[f"{s}__total"].to_numpy(float)).all():
            _fail(path, f"{s}__total has non-finite values")
    for b in BENCHMARKS:
        for f in ("gross", "net"):
            if not np.allclose(daily[f"{b}__{f}"].to_numpy(float), 1.0, atol=TOL):
                _fail(path, f"benchmark {b}: {f} exposure must be 1 every day")
    return daily


def _assets(run_dir: Path, meta: Dict[str, Any]) -> pd.DataFrame:
    path = _resolve(run_dir, meta, "assets", "assets.csv")
    if not path.exists():
        _fail(path, "file is missing")
    assets = pd.read_csv(path)
    _require(assets, path, ["asset", "name", "class", "class_order"])
    if assets["asset"].duplicated().any():
        _fail(path, "an asset is listed twice")
    assets["asset"] = assets["asset"].astype(str)
    return assets


def _weights(
    run_dir: Path, meta: Dict[str, Any], book: Book, daily: pd.DataFrame, assets: set
) -> pd.DataFrame:
    path = _resolve(run_dir, meta, f"weights/{book.id}", f"weights_{book.id}")
    if not path.exists():
        _fail(path, f"weights of book '{book.id}' are missing")
    w = _table(path)
    _require(w, path, ["date", "asset", "weight"])
    w = _dates(w)
    w["asset"] = w["asset"].astype(str)
    unknown = set(w["asset"]) - assets
    if unknown:
        _fail(path, f"assets not in assets.csv: {', '.join(sorted(unknown)[:5])}")
    pos = set(daily["position_date"])
    stray = set(w["date"]) - pos
    if stray:
        _fail(path, f"dates that are no position_date: {', '.join(sorted(stray)[:3])}")
    if w.duplicated(["date", "asset"]).any():
        _fail(path, "a (date, asset) pair is repeated")
    tol = float(meta.get("weights_rounding", TOL))
    sums = (
        w.assign(gross=w["weight"].abs(), net=w["weight"])
        .groupby("date")[["gross", "net"]]
        .sum()
    )
    frame = daily.set_index("position_date")
    for f in ("gross", "net"):
        got = sums[f].reindex(frame.index, fill_value=0.0).to_numpy(float)
        want = frame[f"{book.id}__{f}"].to_numpy(float)
        gap = float(np.abs(got - want).max())
        if gap > tol:
            _fail(
                path,
                f"weights do not add up to the daily {f} exposure (max gap {gap:.2e} > {tol:g})",
            )
    return w


def _contrib(path: Path, book: Book, daily: pd.DataFrame) -> pd.DataFrame:
    c = _dates(_table(path))
    _require(c, path, ["date", "asset", "contribution"])
    c["asset"] = c["asset"].astype(str)
    total = c.groupby("date")["contribution"].sum()
    frame = daily.set_index("date")
    got = total.reindex(frame.index, fill_value=0.0).to_numpy(float) + frame[
        "rf"
    ].to_numpy(float)
    gap = float(np.abs(got - frame[f"{book.id}__total"].to_numpy(float)).max())
    if gap > TOL:
        _fail(
            path,
            f"contributions plus rf do not add up to {book.id}__total (max gap {gap:.2e})",
        )
    return c


def _ml(run_dir: Path, meta: Dict[str, Any]) -> Dict[str, Any]:
    models = meta.get("models") or []
    classes = meta.get("classes") or []
    if not models or not classes:
        _fail(run_dir / "run.json", "an ML page needs 'models' and 'classes'")
    out: Dict[str, Any] = {"m1": {}, "m2": {}}
    for m in models:
        path = _resolve(run_dir, meta, f"oos_m1/{m['id']}", f"oos_m1_{m['id']}")
        if not path.exists():
            _fail(path, f"model-one predictions of '{m['id']}' are missing")
        frame = _dates(_table(path))
        _require(
            frame,
            path,
            ["date", "asset", "y", "weight", "test_year"]
            + [f"p__{c}" for c in classes],
        )
        bad = set(frame["y"].unique()) - set(classes)
        if bad:
            _fail(path, f"labels outside 'classes': {sorted(bad)}")
        out["m1"][m["id"]] = frame
        path = _resolve(run_dir, meta, f"oos_m2/{m['id']}", f"oos_m2_{m['id']}")
        if path.exists():
            frame = _dates(_table(path))
            _require(frame, path, ["date", "asset", "y", "q", "weight", "test_year"])
            out["m2"][m["id"]] = frame
    for key, default, cols in (
        ("references", "references.csv", ["model", "metric", "reference", "value"]),
        (
            "importance",
            "importance.csv",
            ["model", "level", "name", "value", "lo", "hi", "below_power"],
        ),
    ):
        path = _resolve(run_dir, meta, key, default)
        if not path.exists():
            _fail(path, "file is missing (an ML page needs it)")
        frame = _table(path)
        _require(frame, path, cols)
        out[key] = frame
    path = _resolve(run_dir, meta, "derivation", "derivation.json")
    deriv = _json(path)
    for key in ("timing", "steps", "example"):
        if key not in deriv:
            _fail(path, f"needs '{key}' (DX79 section 2)")
    for s in deriv["steps"]:
        if not s.get("latex") or not s.get("name"):
            _fail(path, "every step needs a 'name' and its formula in 'latex'")
    out["derivation"] = deriv
    return out


# ---------------------------------------------------------------------------
# Folders
# ---------------------------------------------------------------------------


def load_run(run_dir: Path, kind: str = "pack") -> Run:
    run_dir = Path(run_dir)
    meta_path = run_dir / "run.json"
    meta = _json(meta_path)
    for key in ("run_id", "title"):
        if not meta.get(key):
            _fail(meta_path, f"needs '{key}'")
    books = _books(meta_path, meta)
    benchmarks = _benchmarks(meta_path, meta)
    series = [b.id for b in books] + [b["id"] for b in benchmarks]
    daily = _daily(run_dir, meta, series)
    assets = _assets(run_dir, meta)
    names = set(assets["asset"])
    weights = {b.id: _weights(run_dir, meta, b, daily, names) for b in books}
    run = Run(run_dir, meta, daily, assets, books, benchmarks, weights)
    path = _resolve(run_dir, meta, "asset_returns", "asset_returns")
    if path.exists():
        r = _dates(_table(path))
        _require(r, path, ["date", "asset", "ret"])
        r["asset"] = r["asset"].astype(str)
        unknown = set(r["asset"]) - names
        if unknown:
            _fail(path, f"assets not in assets.csv: {', '.join(sorted(unknown)[:5])}")
        stray = set(r["date"]) - set(daily["date"])
        if stray:
            _fail(
                path, f"dates that are no return date: {', '.join(sorted(stray)[:3])}"
            )
        run.asset_returns = r
    elif kind == "ml":
        _fail(
            path,
            "per-asset returns are required for an ML page (the per-underlying view)",
        )
    for b in books:
        path = _resolve(run_dir, meta, f"contrib/{b.id}", f"contrib_{b.id}")
        if path.exists():
            run.contrib[b.id] = _contrib(path, b, daily)
    if meta.get("heat_scale", "max") == "slot" and "n_eligible" not in daily.columns:
        _fail(
            run_dir / "daily.csv.gz", "heat_scale 'slot' needs an 'n_eligible' column"
        )
    if kind == "ml":
        run.ml = _ml(run_dir, meta)
    return run


def check_events(run: Run, events: Dict[str, Any], path: Path) -> None:
    """Each event lies inside the run and its SPY return matches the run's SPY series."""
    closes = run.closes
    where = {c: k for k, c in enumerate(closes)}
    path_spy = np.concatenate(
        [[1.0], np.cumprod(1 + run.daily["spy__total"].to_numpy(float))]
    )
    for e in events["events"]:
        for key in ("peak", "trough", "window_start", "window_end"):
            if e[key] not in where:
                _fail(
                    path,
                    f"event {e['id']}: {key} {e[key]} is not a close of run '{run.run_id}'",
                )
        i, j = where[e["peak"]], where[e["trough"]]
        got = path_spy[j] / path_spy[i] - 1
        if abs(got - e["spy_return"]) > EVENT_TOL:
            _fail(
                path,
                f"event {e['id']}: SPY return {got:.6f} in run '{run.run_id}' != {e['spy_return']}",
            )


def load_deliverable(folder: Path) -> Deliverable:
    folder = Path(folder)
    cfg_path = folder / "deliverable.json"
    cfg = _json(cfg_path)
    if cfg.get("schema") != SCHEMA:
        _fail(cfg_path, f"schema must be '{SCHEMA}'")
    if cfg.get("kind") not in KINDS:
        _fail(cfg_path, f"kind must be one of {', '.join(KINDS)}")
    if not cfg.get("title") or not cfg.get("runs"):
        _fail(cfg_path, "needs 'title' and a non-empty 'runs' list")
    events_path = folder / cfg.get("events", "events.json")
    events = load_events(events_path)
    runs = []
    for name in cfg["runs"]:
        run = load_run(folder / name, cfg["kind"])
        check_events(run, events, events_path)
        runs.append(run)
    return Deliverable(folder, cfg, events, runs)


__all__ = [
    "BENCHMARKS",
    "Book",
    "Deliverable",
    "KINDS",
    "POSITION_FIELDS",
    "Run",
    "SCHEMA",
    "SchemaError",
    "check_events",
    "load_deliverable",
    "load_events",
    "load_run",
]
