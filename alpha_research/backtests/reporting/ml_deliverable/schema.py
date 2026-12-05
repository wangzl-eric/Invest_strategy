"""The saved outputs a deliverable page is built from: run-folder schema ``ml_deliverable/1``, loaded and checked.

A deliverable folder holds ``deliverable.json`` (the page), ``events.json`` (DX69 key events, from SPY alone) and one
run folder per primary or label. A run folder holds ``run.json`` (the book table), ``daily.csv.gz`` (every book's and
both benchmarks' daily series at actual positions), ``assets.csv``, one weights file per strategy book and, for an ML
page, the per-asset returns and the model outputs. Units: simple daily returns as decimals, weights as fractions of
NAV, ISO dates. The full table of files and columns is in ``docs/guides/ml_deliverable_builder.md``.

:func:`load_deliverable` reads everything and raises :class:`SchemaError` naming the file and the rule at the first
violation. Nothing is fitted or recomputed from market data.

Large inputs stay out of git (G51b): a run may name ``inputs_dir`` in ``run.json``, a repo-relative folder under the
git-ignored ``data/ml_deliverables/``. A file is looked up in the run folder first, then in that folder of this
checkout, then of the main checkout (:func:`input_roots`). :mod:`.inputs` writes the manifest of those files.
"""

from __future__ import annotations

import gzip
import hashlib
import json
import os
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath
from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd

from core.paths import repo_root, shared_root

SCHEMA = "ml_deliverable/1"
KINDS = ("pack", "ml")
BENCHMARKS = ("spy", "equal_weight")
DAILY_NAMES = ("daily.csv.gz", "daily_actual.csv.gz")
#: gzip with no time in its header (PP-126): the same table written twice has the same bytes, so the input hash
#: moves only when the data do
GZIP = {"method": "gzip", "mtime": 0}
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
#: the model outputs the per-underlying view can draw, each on the axis of its scale (page.UNDER_PANEL, G51d)
POSITION_FIELDS = ("target_weight", "direction", "p_m1", "q", "size", "sigma", "trade")
FORMATS = ("num", "num3", "pct", "pct2", "int")
INPUTS_PREFIX = "data/ml_deliverables/"
TOL = 1e-6
EVENT_TOL = 2e-6
#: A reference predictor ``ref_base__<class>`` may not move inside an AUC stratum by more than this.
REF_TOL = 1e-12


class SchemaError(ValueError):
    """A saved output does not follow ``ml_deliverable/1``; the message names the file and the rule."""


def input_roots() -> List[Path]:
    """Checkouts searched for a run's ``inputs_dir``: this one, then the main checkout (shared, git-ignored state)."""
    out: List[Path] = []
    for root in (repo_root(), shared_root()):
        if root not in out:
            out.append(root)
    return out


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
    controls: Optional[pd.DataFrame] = None

    @property
    def run_id(self) -> str:
        return str(self.meta["run_id"])

    def find(self, name: str) -> Path:
        """A file of the run by name: the run folder first, then its ``inputs_dir``."""
        return _first(_roots(self.folder, self.meta), [name])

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
    compare: Optional[pd.DataFrame] = None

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


def inputs_dir(run_dir: Path, meta: Dict[str, Any]) -> Optional[str]:
    """The run's ``inputs_dir`` as written, after checking it is a repo-relative folder under ``data/ml_deliverables/``."""
    raw = meta.get("inputs_dir")
    if not raw:
        return None
    p = PurePosixPath(str(raw))
    if (
        p.is_absolute()
        or ".." in p.parts
        or "\\" in str(raw)
        or not str(p).startswith(INPUTS_PREFIX)
        or len(p.parts) < 3
    ):
        _fail(
            run_dir / "run.json",
            f"inputs_dir must be a repo-relative folder under {INPUTS_PREFIX} (git-ignored), not '{raw}'",
        )
    return str(p)


def _roots(run_dir: Path, meta: Dict[str, Any]) -> List[Path]:
    """Where the run's files are looked up, in order: the run folder, then ``inputs_dir`` in each checkout."""
    roots = [run_dir]
    rel = inputs_dir(run_dir, meta)
    if rel:
        roots += [root.joinpath(*PurePosixPath(rel).parts) for root in input_roots()]
    return roots


def _first(roots: List[Path], names: List[str]) -> Path:
    for root in roots:
        for name in names:
            if (root / name).exists():
                return root / name
    return roots[0] / names[0]  # the path a missing file is reported under


def _resolve(run_dir: Path, meta: Dict[str, Any], key: str, default: str) -> Path:
    """A file of the run: ``run.json`` ``files`` may point at a study's own name (paths relative to the run)."""
    roots = _roots(run_dir, meta)
    name = (meta.get("files") or {}).get(key)
    if name:
        return _first(roots, [name])
    if Path(default).suffix in (".parquet", ".csv", ".gz", ".json"):
        return _first(roots, [default])
    return _first(roots, [default + ext for ext in (".parquet", ".csv.gz", ".csv")])


def _missing(path: Path, meta: Dict[str, Any], what: str = "file is missing") -> None:
    rel = meta.get("inputs_dir")
    hint = (
        f" (looked in the run folder and in {rel} of this checkout and of the main checkout; "
        "inputs_manifest.json lists the large inputs)"
        if rel
        else ""
    )
    _fail(path, what + hint)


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
    if (meta.get("files") or {}).get("daily"):
        path = _resolve(run_dir, meta, "daily", "daily.csv.gz")
    else:
        path = _first(_roots(run_dir, meta), list(DAILY_NAMES))
    if not path.exists():
        _missing(path, meta)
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
        _missing(path, meta)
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
        _missing(path, meta, f"weights of book '{book.id}' are missing")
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


def _reference_fixed(frame: pd.DataFrame, path: Path, classes: list) -> None:
    """``ref_base__<class>`` covers every class and is constant inside each AUC stratum (asset × test year).

    The reference is the class share among labels that ended before the test year starts (DX82), fixed for the
    year. A running share of past labels moves inside the stratum against the labels still to come there, so its
    within-stratum AUC reads below 0.5 by construction (0.22 and 0.21 on G55's synthetic random walks).
    """
    have = [c for c in frame.columns if str(c).startswith("ref_base__")]
    if not have:
        return
    want = [f"ref_base__{c}" for c in classes]
    lacking = [c for c in want if c not in frame.columns]
    if lacking:
        _fail(
            path,
            f"ref_base__ columns must cover every class: missing {', '.join(lacking)}",
        )
    if frame[want].isna().any().any():
        _fail(path, "empty values in ref_base__ columns")
    g = frame.groupby(["asset", "test_year"])[want]
    spread = g.max() - g.min()
    worst = spread.max()
    col = str(worst.idxmax())
    if worst[col] > REF_TOL:
        asset, year = spread[col].idxmax()
        _fail(
            path,
            f"{col} varies inside the AUC stratum (asset {asset}, test year {year}) by {worst[col]:.3g}: "
            "the reference must be fixed within every stratum, the class share among labels that ended "
            "before the test year starts (DX82); a running share of past labels reads below 0.5 by construction",
        )


def _noise(path: Path, imp: pd.DataFrame) -> pd.DataFrame:
    """Raw shuffled-label draws (B5) behind the noise band; the band in importance.csv must be their median and
    95% point (numpy's linear rule). Where importance.csv leaves the band empty, it is filled from the draws.
    """
    keys = ["model", "level", "name"]
    noise = _table(path)
    _require(noise, path, keys + ["draw", "value"])
    for k in keys:
        noise[k] = noise[k].astype(str)
    if noise.duplicated(keys + ["draw"]).any():
        _fail(path, "a (model, level, name, draw) row is repeated")
    known = set(zip(*(imp[k].astype(str) for k in keys)))
    stray = sorted(set(zip(*(noise[k] for k in keys))) - known)
    if stray:
        _fail(path, f"draws for rows that are not in importance.csv: {stray[:3]}")
    g = noise.groupby(keys)["value"]
    band = pd.DataFrame(
        {"noise_median": g.median(), "noise_p95": g.quantile(0.95), "noise_n": g.size()}
    )
    for col in ("noise_median", "noise_p95"):
        if col not in imp.columns:
            imp[col] = np.nan
    imp["noise_n"] = np.nan
    for i, r in imp.iterrows():
        key = (str(r["model"]), str(r["level"]), str(r["name"]))
        if key not in band.index:
            continue
        for col in ("noise_median", "noise_p95"):
            want, got = float(band.loc[key, col]), r[col]
            if pd.isna(got):
                imp.at[i, col] = want
            elif abs(float(got) - want) > max(1e-9, 1e-6 * abs(want)):
                _fail(
                    path,
                    f"importance.csv {col} of {' · '.join(key)} is {float(got):.6g}, but its draws give {want:.6g} "
                    "(median and numpy's linear 95% point)",
                )
        imp.at[i, "noise_n"] = int(band.loc[key, "noise_n"])
    return noise


def _flag(value: Any) -> Optional[bool]:
    if value is None or (isinstance(value, float) and np.isnan(value)):
        return None
    text = str(value).strip().lower()
    if text in ("true", "1", "yes", "pass"):
        return True
    if text in ("false", "0", "no", "fail"):
        return False
    return None


def _controls(path: Path) -> pd.DataFrame:
    """Portfolio-level control values: ``name, value`` and optional ``line, pass_if, draws, note, format, pass``.

    With a line, ``pass_if`` says which side passes (``below``: value < line; ``above``: value > line) and the
    builder decides the pass; a ``pass`` column, if given, must agree. Without a line the row is a reference only.
    """
    c = _table(path)
    _require(c, path, ["name", "value"])
    for col in ("line", "pass_if", "draws", "note", "format", "pass"):
        if col not in c.columns:
            c[col] = np.nan
    passed = []
    for r in c.to_dict("records"):
        if pd.notna(r["format"]) and r["format"] not in FORMATS:
            _fail(
                path,
                f"control '{r['name']}': format must be one of {', '.join(FORMATS)}",
            )
        line, side = r["line"], r["pass_if"]
        if pd.isna(line):
            passed.append(None)
            continue
        if side not in ("below", "above"):
            _fail(
                path,
                f"control '{r['name']}' has a line, so pass_if must be 'below' or 'above'",
            )
        ok = (
            float(r["value"]) < float(line)
            if side == "below"
            else float(r["value"]) > float(line)
        )
        said = _flag(r["pass"])
        if said is not None and said != ok:
            _fail(
                path,
                f"control '{r['name']}': the pass column says {said}, the value against the line says {ok}",
            )
        passed.append(ok)
    c["passed"] = passed
    return c


def _compare(path: Path, runs: List["Run"]) -> pd.DataFrame:
    """The cross-run table: ``section, metric, run`` and either ``value`` or ``book`` + ``stat`` (the builder fills
    that value from its own statistics table), with optional ``format`` and ``note``."""
    cmp = pd.read_csv(path)
    _require(cmp, path, ["section", "metric", "run"])
    for col in ("value", "format", "note", "book", "stat"):
        if col not in cmp.columns:
            cmp[col] = np.nan
    cmp["run"] = cmp["run"].astype(str)
    by_id = {r.run_id: r for r in runs}
    unknown = sorted(set(cmp["run"]) - set(by_id))
    if unknown:
        _fail(
            path,
            f"runs that are not on this page: {', '.join(unknown)} (use run.json run_id)",
        )
    if cmp.duplicated(["section", "metric", "run"]).any():
        _fail(path, "a (section, metric, run) row is repeated")
    for r in cmp.to_dict("records"):
        where = f"{r['section']} · {r['metric']} · {r['run']}"
        if pd.notna(r["stat"]):
            if pd.notna(r["value"]):
                _fail(
                    path,
                    f"{where}: give value or book + stat, not both (the builder fills a stat)",
                )
            if r["book"] not in by_id[r["run"]].series:
                _fail(
                    path,
                    f"{where}: book '{r['book']}' is not a book or benchmark of that run",
                )
        elif pd.isna(r["value"]):
            _fail(path, f"{where}: needs a value, or book + stat")
        if pd.notna(r["format"]) and r["format"] not in FORMATS:
            _fail(path, f"{where}: format must be one of {', '.join(FORMATS)}")
    return cmp


def _ml(run_dir: Path, meta: Dict[str, Any]) -> Dict[str, Any]:
    models = meta.get("models") or []
    classes = meta.get("classes") or []
    if not models or not classes:
        _fail(run_dir / "run.json", "an ML page needs 'models' and 'classes'")
    out: Dict[str, Any] = {"m1": {}, "m2": {}}
    for m in models:
        path = _resolve(run_dir, meta, f"oos_m1/{m['id']}", f"oos_m1_{m['id']}")
        if not path.exists():
            _missing(path, meta, f"model-one predictions of '{m['id']}' are missing")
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
        _reference_fixed(frame, path, classes)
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
            _missing(path, meta, "file is missing (an ML page needs it)")
        frame = _table(path)
        _require(frame, path, cols)
        out[key] = frame
    path = _resolve(run_dir, meta, "importance_noise", "importance_noise.csv")
    if path.exists():
        out["noise"] = _noise(path, out["importance"])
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
    for f in meta.get("position_fields") or []:
        # the page draws each field on the axis of its scale, with that panel's intuition line (G51d, DX85)
        if f not in POSITION_FIELDS:
            _fail(
                meta_path,
                f"position field '{f}' has no panel on the page (known: {', '.join(POSITION_FIELDS)}); a new one "
                "needs its scale in page.UNDER_PANEL and an intuition line",
            )
        if not any(f in w.columns for w in weights.values()):
            _fail(meta_path, f"position field '{f}' is in no book's weights file")
    run = Run(run_dir, meta, daily, assets, books, benchmarks, weights)
    path = _resolve(run_dir, meta, "controls", "controls.csv")
    if path.exists():
        run.controls = _controls(path)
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
        _missing(
            path,
            meta,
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


def read_config(folder: Path) -> Dict[str, Any]:
    """``deliverable.json`` alone, checked: what can be read without the run folders' tables."""
    cfg_path = Path(folder) / "deliverable.json"
    cfg = _json(cfg_path)
    if cfg.get("schema") != SCHEMA:
        _fail(cfg_path, f"schema must be '{SCHEMA}'")
    if cfg.get("kind") not in KINDS:
        _fail(cfg_path, f"kind must be one of {', '.join(KINDS)}")
    if not cfg.get("title") or not cfg.get("runs"):
        _fail(cfg_path, "needs 'title' and a non-empty 'runs' list")
    return cfg


def run_metas(folder: Path, cfg: Dict[str, Any]) -> Dict[str, Dict[str, Any]]:
    """Run folder name -> its ``run.json`` (books, benchmarks and ``inputs_dir`` checked), without any table."""
    out = {}
    for name in cfg["runs"]:
        meta_path = Path(folder) / name / "run.json"
        meta = _json(meta_path)
        _books(meta_path, meta)
        _benchmarks(meta_path, meta)
        inputs_dir(meta_path.parent, meta)
        out[name] = meta
    return out


def load_deliverable(folder: Path) -> Deliverable:
    folder = Path(folder)
    cfg = read_config(folder)
    events_path = folder / cfg.get("events", "events.json")
    events = load_events(events_path)
    runs = []
    for name in cfg["runs"]:
        run = load_run(folder / name, cfg["kind"])
        check_events(run, events, events_path)
        runs.append(run)
    dlv = Deliverable(folder, cfg, events, runs)
    path = folder / cfg.get("compare", "compare.csv")
    if path.exists():
        dlv.compare = _compare(path, runs)
    elif cfg.get("compare"):
        _fail(path, "file is missing (deliverable.json names it in 'compare')")
    return dlv


# ---------------------------------------------------------------------------
# Inputs outside git (G51b): the manifest and the page's input hash
# ---------------------------------------------------------------------------

MANIFEST = "inputs_manifest.json"
_SKIP = {MANIFEST, ".DS_Store"}


@dataclass
class InputsCheck:
    """The saved outputs as they are on this machine, against ``inputs_manifest.json``."""

    stamp: str
    listed: int = 0
    keys: List[str] = field(default_factory=list)
    missing: List[str] = field(default_factory=list)
    differ: List[str] = field(default_factory=list)
    unlisted: List[str] = field(default_factory=list)
    dirs: List[str] = field(default_factory=list)

    @property
    def full(self) -> bool:
        """Every large input is on this machine (the check read the files, not only the manifest)."""
        return not self.missing

    @property
    def ok(self) -> bool:
        return not self.differ and not self.unlisted


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _rows(path: Path) -> Optional[int]:
    name = path.name
    if name.endswith(".parquet"):
        import pyarrow.parquet as pq

        return int(pq.ParquetFile(path).metadata.num_rows)
    if name.endswith(".csv") or name.endswith(".csv.gz"):
        opener = gzip.open if name.endswith(".gz") else open
        with opener(path, "rb") as fh:
            return max(sum(1 for _ in fh) - 1, 0)
    return None


def _in_git(folder: Path) -> Dict[str, Path]:
    """Every file of the deliverable folder except the page and the manifest, keyed by its path in the folder."""
    out = {}
    for p in sorted(Path(folder).rglob("*")):
        if (
            p.is_file()
            and p.suffix != ".html"
            and p.name not in _SKIP
            and "__pycache__" not in p.parts
        ):
            out[p.relative_to(folder).as_posix()] = p
    return out


def _outside(folder: Path, metas: Dict[str, Dict[str, Any]]) -> Dict[str, tuple]:
    """Files under each run's ``inputs_dir`` on this machine: key ``<run folder>/<path>`` -> (path, run, dir)."""
    out: Dict[str, tuple] = {}
    for name, meta in metas.items():
        rel = inputs_dir(Path(folder) / name, meta)
        if not rel:
            continue
        for root in input_roots():
            base = root.joinpath(*PurePosixPath(rel).parts)
            if not base.is_dir():
                continue
            for p in sorted(base.rglob("*")):
                key = f"{name}/{p.relative_to(base).as_posix()}"
                if p.is_file() and p.name not in _SKIP and key not in out:
                    out[key] = (p, name, rel)
    return out


def _stamp(shas: Dict[str, str]) -> str:
    """sha256 over every input's key and content hash, in key order (checkable from the manifest alone)."""
    h = hashlib.sha256()
    for key in sorted(shas):
        h.update(f"{key}\0{shas[key]}\n".encode())
    return h.hexdigest()


def _collect(folder: Path) -> tuple:
    folder = Path(folder)
    metas = run_metas(folder, read_config(folder))
    local = _in_git(folder)
    outside = _outside(folder, metas)
    both = sorted(set(local) & set(outside))
    if both:
        _fail(
            folder / both[0],
            "is both in the run folder and in inputs_dir: keep one copy",
        )
    # a files-map entry outside the folder and inputs_dir is hashed too
    for name, meta in metas.items():
        for value in (meta.get("files") or {}).values():
            p = Path(folder) / name / value
            key = os.path.normpath(f"{name}/{value}").replace(os.sep, "/")
            if p.exists() and key not in local and key not in outside:
                local[key] = p
    return metas, local, outside


def run_has(
    folder: Path, name: str, meta: Dict[str, Any], key: str, default: str, listed=()
) -> bool:
    """Whether a run has an optional file: on this machine (run folder or inputs_dir) or listed in the manifest."""
    path = _resolve(Path(folder) / name, meta, key, default)
    return path.exists() or f"{name}/{path.name}" in set(listed)


def write_manifest(folder: Path) -> tuple:
    """Hash every input; write ``inputs_manifest.json`` (file, rows, bytes, sha256 of each large input) when a run
    keeps inputs outside git. Returns (input hash, manifest path or None)."""
    folder = Path(folder)
    metas, local, outside = _collect(folder)
    shas = {k: _sha256(p) for k, p in local.items()}
    entries = []
    for key, (p, name, rel) in sorted(outside.items()):
        shas[key] = _sha256(p)
        file = key.split("/", 1)[1]
        entries.append(
            {
                "key": key,
                "run": name,
                "inputs_dir": rel,
                "file": file,
                "rows": _rows(p),
                "bytes": p.stat().st_size,
                "sha256": shas[key],
            }
        )
    path = None
    if any(m.get("inputs_dir") for m in metas.values()):
        path = folder / MANIFEST
        body = {
            "schema": SCHEMA,
            "about": "Large inputs kept outside git under each run's inputs_dir (G51b); "
            "the page was built from exactly these files.",
            "inputs": entries,
        }
        path.write_text(
            json.dumps(body, ensure_ascii=False, indent=1) + "\n", encoding="utf-8"
        )
    return _stamp(shas), path


def verify_inputs(folder: Path) -> InputsCheck:
    """Recompute the page's input hash: from the files where they are on this machine, from the manifest where not.

    Files in git are always read. A large input listed in the manifest is read when it is here, under its
    ``inputs_dir`` or moved into the run folder, and must match its sha256; when it is not, its manifest hash stands
    in and the check says so (``full`` is False).
    """
    folder = Path(folder)
    metas, local, outside = _collect(folder)
    shas = {k: _sha256(p) for k, p in local.items()}
    dirs = sorted({m["inputs_dir"] for m in metas.values() if m.get("inputs_dir")})
    if not dirs:
        return InputsCheck(_stamp(shas))
    path = folder / MANIFEST
    if not path.exists():
        _fail(
            path,
            "file is missing: a run keeps inputs outside git, so the build writes this manifest",
        )
    listed = {e["key"]: e for e in _json(path).get("inputs", [])}
    check = InputsCheck("", listed=len(listed), keys=sorted(listed), dirs=dirs)
    for key, e in listed.items():
        # here under inputs_dir, or moved into the run folder (then already hashed in shas)
        if key in outside or key in local:
            if key in outside:
                shas[key] = _sha256(outside[key][0])
            if shas[key] != e["sha256"]:
                check.differ.append(key)
        else:
            shas[key] = e["sha256"]
            check.missing.append(key)
    for key in sorted(set(outside) - set(listed)):
        shas[key] = _sha256(outside[key][0])
        check.unlisted.append(key)
    check.stamp = _stamp(shas)
    return check


__all__ = [
    "BENCHMARKS",
    "Book",
    "Deliverable",
    "FORMATS",
    "GZIP",
    "INPUTS_PREFIX",
    "InputsCheck",
    "KINDS",
    "MANIFEST",
    "POSITION_FIELDS",
    "Run",
    "SCHEMA",
    "SchemaError",
    "check_events",
    "input_roots",
    "inputs_dir",
    "load_deliverable",
    "load_events",
    "load_run",
    "read_config",
    "run_has",
    "run_metas",
    "verify_inputs",
    "write_manifest",
]
