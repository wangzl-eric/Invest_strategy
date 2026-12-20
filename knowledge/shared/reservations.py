"""Reserved windows (G175, 2026-12-20): the years of a market held unread for one future test.

The register is ``knowledge/studies/RESERVATIONS.yaml``; only the research lead edits it. This module reads it and
answers one question for the study registry check: do a study's declared inputs overlap an active reservation
(same dataset, same series, same years) without an exception the register lists for that study?

Each input of a study dated ``CHECKED_FROM`` or later declares ``series`` (a list of codes, or ``all``) and
``read_from`` (the first day the code reads, not the first day of the result). The window ends at the input's optional
``read_to``, or at the study's ``data_cutoff``. An input that is not a lake dataset (``source``) is matched by its
series codes alone; when it holds no market data it says ``read_from: none`` and needs no series.

It is a check on what a study declares. It cannot see what the code really reads.
"""

from __future__ import annotations

import datetime as dt
import re
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

import yaml

REGISTER = "RESERVATIONS.yaml"
#: Study folders dated before this day are neither backfilled nor checked.
CHECKED_FROM = dt.date(2026, 12, 20)
RES_RE = re.compile(r"^RES-\d{3}$")
EXC_RE = re.compile(r"^EXC-\d{3}$")
REQUIRED = (
    "id",
    "goal",
    "purpose",
    "reserved_by",
    "reserved_on",
    "from",
    "to",
    "until",
    "status",
    "markets",
    "exceptions",
)
OPTIONAL = ("note", "released_on")
EXCEPTION_KEYS = ("id", "study", "date", "reason", "from", "to")


def as_date(v: Any) -> Optional[dt.date]:
    if isinstance(v, dt.datetime):
        return v.date()
    if isinstance(v, dt.date):
        return v
    try:
        return dt.date.fromisoformat(str(v))
    except ValueError:
        return None


def _code(series: Any) -> str:
    """``Mkt-RF``, ``mkt_rf`` and ``MKT RF`` are one series."""
    return re.sub(r"[^A-Z0-9]", "", str(series).upper())


def load(path: Path) -> Tuple[List[dict], List[str]]:
    """The reservations and what is wrong with the file. A broken entry is reported, never skipped silently."""
    if not path.exists():
        return [], [f"{path.name}: missing; the reserved windows cannot be checked"]
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except yaml.YAMLError as e:
        return [], [f"{path.name}: not valid YAML ({str(e).splitlines()[0]})"]
    entries = data.get("reservations") if isinstance(data, dict) else None
    if not isinstance(entries, list):
        return [], [f"{path.name}: `reservations` must be a list"]
    good, errors, seen = [], [], set()
    for i, e in enumerate(entries):
        problems = _entry_errors(e, seen)
        tag = e.get("id") if isinstance(e, dict) and e.get("id") else f"entry {i}"
        errors += [f"{path.name}: {tag}: {p}" for p in problems]
        if not problems:
            good.append(e)
    return good, errors


def _window(d: dict) -> Optional[str]:
    start, end = as_date(d.get("from")), as_date(d.get("to"))
    if start is None or end is None:
        return "`from` and `to` must be dates"
    return "`to` is before `from`" if end < start else None


def _entry_errors(e: Any, seen: set) -> List[str]:
    if not isinstance(e, dict):
        return ["not a mapping"]
    out = [f"missing `{k}`" for k in REQUIRED if k not in e]
    out += [f"unknown key `{k}`" for k in sorted(set(e) - {*REQUIRED, *OPTIONAL})]
    if out:
        return out
    if not RES_RE.match(str(e["id"])):
        out.append("id is not RES-NNN")
    if e["id"] in seen:
        out.append("id is used twice")
    seen.add(e["id"])
    if _window(e):
        out.append(_window(e))
    if e["status"] not in ("active", "released"):
        out.append(f"status `{e['status']}` is not active or released")
    if e["status"] == "released" and as_date(e.get("released_on")) is None:
        out.append("a released reservation needs `released_on`")
    markets = e["markets"]
    if not isinstance(markets, dict) or not markets:
        out.append("`markets` must map a market to its datasets")
    else:
        for market, datasets in markets.items():
            if not isinstance(datasets, dict) or not datasets:
                out.append(f"market `{market}` names no dataset")
                continue
            for ds, series in datasets.items():
                if not isinstance(series, list) or not series:
                    out.append(f"market `{market}`: `{ds}` needs a list of series")
    if not isinstance(e["exceptions"], list):
        return out + ["`exceptions` must be a list (use [] for none)"]
    for x in e["exceptions"]:
        if not isinstance(x, dict) or set(x) != set(EXCEPTION_KEYS):
            out.append(f"an exception needs exactly {list(EXCEPTION_KEYS)}")
            continue
        if not EXC_RE.match(str(x["id"])):
            out.append(f"exception id `{x['id']}` is not EXC-NNN")
        if x["id"] in seen:
            out.append(f"exception id {x['id']} is used twice")
        seen.add(x["id"])
        if _window(x):
            out.append(f"exception {x['id']}: {_window(x)}")
        if as_date(x["date"]) is None or not str(x["reason"] or "").strip():
            out.append(f"exception {x['id']} needs a date and a reason")
    return out


def datasets(reservations: Iterable[dict]) -> set:
    """Every lake dataset the register names."""
    return {
        ds for r in reservations for market in r["markets"].values() for ds in market
    }


def _hits(res: dict, dataset: Optional[str], series: Any) -> List[str]:
    """The declared series that the reservation holds."""
    held: Dict[str, str] = {
        _code(s): str(s)
        for market in res["markets"].values()
        for ds, names in market.items()
        if dataset is None or ds == dataset
        for s in names
    }
    if series == "all":
        return ["all series"] if held else []
    return [held[_code(s)] for s in series if _code(s) in held]


def _cited(study: dict) -> List[str]:
    v = study.get("reservation_exception")
    return [] if v is None else [str(x) for x in (v if isinstance(v, list) else [v])]


def check_study(folder_name: str, study: dict, reservations: List[dict]) -> List[str]:
    """What is wrong with one study's declared reads. Empty for a folder dated before ``CHECKED_FROM``."""
    day = as_date(folder_name[:10])
    if day is None or day < CHECKED_FROM:
        return []
    out: List[str] = []
    cited = _cited(study)
    known = {
        x["id"]: (r["id"], x) for r in reservations for x in r["exceptions"]
    }  # exception id -> (reservation id, exception)
    for c in cited:
        if c not in known:
            out.append(
                f"reservation_exception `{c}` is not in {REGISTER}; only the research lead adds one"
            )
        elif known[c][1]["study"] != folder_name:
            out.append(
                f"reservation_exception `{c}` was given to {known[c][1]['study']}, not to this study"
            )
    cutoff = as_date(study.get("data_cutoff"))
    for i, inp in enumerate(study.get("inputs") or []):
        if not isinstance(inp, dict):
            continue  # the registry reports it
        tag, dataset = f"inputs[{i}]", inp.get("dataset")
        read_from, series = inp.get("read_from"), inp.get("series")
        if read_from == "none" and not dataset:
            continue  # says it holds no market data
        start = as_date(read_from)
        if start is None:
            out.append(
                f"{tag}: `read_from` must be the first day the code reads (YYYY-MM-DD)"
                + ("" if dataset else ", or `none` for a source with no market data")
            )
        series_ok = (series == "all" and bool(dataset)) or (
            isinstance(series, list)
            and bool(series)
            and all(
                isinstance(s, str) and s.strip() and not re.search(r"\s", s.strip())
                for s in series
            )
        )
        if not series_ok:
            out.append(
                f"{tag}: `series` must list the codes it reads, for example [DGS10, DTB3]"
                + (", or say `all`" if dataset else "")
            )
        end = cutoff
        if "read_to" in inp:
            end = as_date(inp["read_to"])
            if end is None:
                out.append(f"{tag}: `read_to` `{inp['read_to']}` is not a date")
            elif cutoff and end > cutoff:
                out.append(f"{tag}: `read_to` {end} is after data_cutoff {cutoff}")
        if start and end and end < start:
            out.append(f"{tag}: the window ends {end}, before `read_from` {start}")
            continue
        if not (start and end and series_ok):
            continue
        for res in reservations:
            if res["status"] != "active":
                continue
            lo, hi = max(start, as_date(res["from"])), min(end, as_date(res["to"]))
            hits = _hits(res, dataset, series) if lo <= hi else []
            if not hits or _excused(res, cited, folder_name, lo, hi):
                continue
            shown = ", ".join(hits[:4]) + (" ..." if len(hits) > 4 else "")
            out.append(
                f"{tag}: {shown} {lo} to {hi} is reserved by {res['id']} "
                f"({res['goal'] or 'no goal yet'}: {res['purpose']}) until {res['until']}. "
                f"Read other years, or ask the research lead for an exception in {REGISTER} "
                "and cite it as `reservation_exception: EXC-NNN`"
            )
    return out


def _excused(res: dict, cited: List[str], study: str, lo: dt.date, hi: dt.date) -> bool:
    """One cited exception, given to this study for this reservation, covers the whole overlap."""
    return any(
        x["id"] in cited
        and x["study"] == study
        and as_date(x["from"]) <= lo
        and hi <= as_date(x["to"])
        for x in res["exceptions"]
    )
