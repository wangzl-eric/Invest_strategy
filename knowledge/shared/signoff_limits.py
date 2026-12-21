"""Sign-off limits (G198, 2026-12-21): the limits a data sign-off states, held where a study declares what it reads.

The register is ``knowledge/studies/SIGNOFF_LIMITS.yaml``; only the research lead edits it, and only from words already
recorded in a sign-off row of ``docs/data/ledger.jsonl`` (the ``quote`` of an entry must appear verbatim in that row;
:func:`ledger_errors` checks it). This module reads it and answers one question for the study registry check: does an
input a study declares go beyond what the dataset's sign-off allows?

A limit can state an allowed return ``frequency``, a first (``from``) and last (``to``) usable day, a ``series_allowed``
list, a ``series_excluded`` list and ``uses`` (words, never judged). A study dated ``CHECKED_FROM`` or later declares, for
each input on a limited dataset, ``frequency`` (one value or a list) beside the ``series``, ``read_from`` and ``read_to``
that :mod:`knowledge.shared.reservations` already asks for. The window ends at ``read_to``, else at ``data_cutoff``.

"Older" is a frozen list, not a date: the register's ``older_studies`` holds the study folders that existed when this check
started (main on 2026-12-21, plus PR #309's folder, which waits to merge). A folder is checked as new when it is dated
``CHECKED_FROM`` or later or is not on that list, so a back-dated folder name buys nothing.

An older study is not asked to declare after the fact and its ``study.yaml`` is not edited. It passes if what it already
states is inside the limit (``data_cutoff`` against ``to``, a declared ``series`` against the series lists); a frequency
limit cannot be read from an older study, so it needs a recorded waiver. A waiver is the lead's record of a study found
beyond a limit (or not yet judged); an exception is the lead's permission for a new study, which cites it as
``signoff_exception: SX-NNN``.

It is a check on what a study declares. It cannot see what the code really reads.
"""

from __future__ import annotations

import datetime as dt
import re
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

import yaml

from knowledge.shared.reservations import as_date

REGISTER = "SIGNOFF_LIMITS.yaml"
#: Study folders dated before this day are checked only against what they already state.
CHECKED_FROM = dt.date(2026, 12, 21)
SL_RE = re.compile(r"^SL-\d{3}$")
SX_RE = re.compile(r"^SX-\d{3}$")
WV_RE = re.compile(r"^WV-\d{3}$")
FREQUENCIES = ("intraday", "daily", "weekly", "monthly", "quarterly", "annual")
WAIVER_STATUS = ("beyond", "not-judged", "inside")
REQUIRED = ("id", "dataset", "signoff", "quote")
CHECKED = ("frequency", "from", "to", "series_allowed", "series_excluded")
OPTIONAL = (*CHECKED, "uses", "note", "series_from")
SIGNOFF_KEYS = ("ts", "by", "status")
EXCEPTION_KEYS = ("id", "study", "dataset", "date", "reason")
WAIVER_KEYS = ("id", "study", "dataset", "status", "found", "source")

Loaded = Tuple[List[dict], List[dict], List[dict], List[str], List[str]]


def _code(series: Any) -> str:
    """``Mkt-RF``, ``mkt_rf`` and ``MKT RF`` are one series."""
    return re.sub(r"[^A-Z0-9]", "", str(series).upper())


def load(path: Path) -> Loaded:
    """(limits, exceptions, waivers, problems, older). A broken entry is reported, never skipped silently."""
    if not path.exists():
        return (
            [],
            [],
            [],
            [f"{path.name}: missing; the sign-off limits cannot be checked"],
            [],
        )
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except yaml.YAMLError as e:
        return (
            [],
            [],
            [],
            [f"{path.name}: not valid YAML ({str(e).splitlines()[0]})"],
            [],
        )
    if not isinstance(data, dict):
        return [], [], [], [f"{path.name}: not a mapping"], []
    problems: List[str] = []
    limits, seen = [], set()
    entries = data.get("limits")
    if not isinstance(entries, list):
        problems.append(f"{path.name}: `limits` must be a list")
        entries = []
    for i, e in enumerate(entries):
        errs = _limit_errors(e, seen)
        tag = e.get("id") if isinstance(e, dict) and e.get("id") else f"entry {i}"
        problems += [f"{path.name}: {tag}: {p}" for p in errs]
        if not errs:
            limits.append(e)
    datasets = [e["dataset"] for e in limits]
    problems += [
        f"{path.name}: dataset `{d}` has more than one entry"
        for d in sorted({d for d in datasets if datasets.count(d) > 1})
    ]
    exceptions = _keyed(
        data, "exceptions", EXCEPTION_KEYS, SX_RE, "SX-NNN", seen, problems, path.name
    )
    waivers = _keyed(
        data, "waivers", WAIVER_KEYS, WV_RE, "WV-NNN", seen, problems, path.name
    )
    for w in waivers:
        if w["status"] not in WAIVER_STATUS:
            problems.append(
                f"{path.name}: {w['id']}: status `{w['status']}` is not one of {list(WAIVER_STATUS)}"
            )
    for x in [*exceptions, *waivers]:
        if x["dataset"] not in datasets:
            problems.append(
                f"{path.name}: {x['id']}: dataset `{x['dataset']}` has no limit entry"
            )
    for x in exceptions:
        if as_date(x["date"]) is None or not str(x["reason"] or "").strip():
            problems.append(
                f"{path.name}: {x['id']}: an exception needs a date and a reason"
            )
    older = data.get("older_studies")
    if not isinstance(older, list) or not all(isinstance(x, str) for x in older):
        problems.append(
            f"{path.name}: `older_studies` must list the study folders that are checked by what they state"
        )
        older = []
    for w in waivers:
        if w["study"] not in older:
            problems.append(
                f"{path.name}: {w['id']}: study `{w['study']}` is not on `older_studies`, so a waiver cannot apply to it"
            )
    return limits, exceptions, waivers, problems, list(older)


def _keyed(
    data: dict,
    key: str,
    keys: tuple,
    pattern: Any,
    shape: str,
    seen: set,
    out: List[str],
    name: str,
) -> List[dict]:
    items = data.get(key)
    if not isinstance(items, list):
        out.append(f"{name}: `{key}` must be a list (use [] for none)")
        return []
    good = []
    for x in items:
        if not isinstance(x, dict) or set(x) != set(keys):
            out.append(f"{name}: each of `{key}` needs exactly {list(keys)}")
            continue
        if not pattern.match(str(x["id"])):
            out.append(f"{name}: {key} id `{x['id']}` is not {shape}")
        elif x["id"] in seen:
            out.append(f"{name}: id {x['id']} is used twice")
        seen.add(x["id"])
        good.append(x)
    return good


def _limit_errors(e: Any, seen: set) -> List[str]:
    if not isinstance(e, dict):
        return ["not a mapping"]
    out = [f"missing `{k}`" for k in REQUIRED if k not in e]
    out += [f"unknown key `{k}`" for k in sorted(set(e) - {*REQUIRED, *OPTIONAL})]
    if out:
        return out
    if not SL_RE.match(str(e["id"])):
        out.append("id is not SL-NNN")
    if e["id"] in seen:
        out.append("id is used twice")
    seen.add(e["id"])
    so = e["signoff"]
    if not isinstance(so, dict) or set(so) != set(SIGNOFF_KEYS):
        out.append(
            f"`signoff` needs exactly {list(SIGNOFF_KEYS)} (the ledger row it comes from)"
        )
    quote = e["quote"]
    if (
        not isinstance(quote, list)
        or not quote
        or not all(isinstance(q, str) and q.strip() for q in quote)
    ):
        out.append("`quote` must list the exact words of the sign-off row")
    if not any(k in e for k in (*CHECKED, "uses")):
        out.append(
            "a limit states at least one of frequency, from, to, series_allowed, series_excluded, uses"
        )
    if "frequency" in e:
        f = e["frequency"]
        if not isinstance(f, list) or not f or any(x not in FREQUENCIES for x in f):
            out.append(f"`frequency` must list values from {list(FREQUENCIES)}")
    for k in ("from", "to"):
        if k in e and as_date(e[k]) is None:
            out.append(f"`{k}` must be a date")
    if (
        "from" in e
        and "to" in e
        and as_date(e["from"])
        and as_date(e["to"])
        and as_date(e["to"]) < as_date(e["from"])
    ):
        out.append("`to` is before `from`")
    for k in ("series_allowed", "series_excluded"):
        if k in e and (not isinstance(e[k], list) or not e[k]):
            out.append(f"`{k}` must be a non-empty list")
    if "series_from" in e and (
        not isinstance(e["series_from"], list) or not e["series_from"]
    ):
        out.append("`series_from` must list the repo files that name the series codes")
    return out


def ledger_errors(
    limits: Iterable[dict], events: Iterable[dict], register: str = REGISTER
) -> List[str]:
    """An entry whose row is missing, or whose quoted words are not verbatim in it. The register invents nothing."""
    rows: Dict[Tuple[str, str], str] = {}
    for e in events:
        if e.get("kind") == "signoff":
            rows[(e["dataset"], str(e["ts"]))] = str(e.get("summary") or "")
    out = []
    for lim in limits:
        ts = str(lim["signoff"]["ts"])
        summary = rows.get((lim["dataset"], ts))
        if summary is None:
            out.append(
                f"{register}: {lim['id']}: no sign-off row of `{lim['dataset']}` at {ts} in the data ledger"
            )
            continue
        for q in lim["quote"]:
            if q not in summary:
                out.append(
                    f"{register}: {lim['id']}: the quoted words {q[:60]!r} are not in that sign-off row"
                )
    return out


def datasets(limits: Iterable[dict]) -> set:
    return {lim["dataset"] for lim in limits}


def _cited(study: dict) -> List[str]:
    v = study.get("signoff_exception")
    return [] if v is None else [str(x) for x in (v if isinstance(v, list) else [v])]


def _declared_frequency(inp: dict) -> Optional[List[str]]:
    """The declared frequencies; ``None`` when nothing is declared (an empty list or an empty string is nothing)."""
    f = inp.get("frequency")
    if f is None:
        return None
    got = [str(x).strip().lower() for x in (f if isinstance(f, list) else [f])]
    got = [x for x in got if x]
    return got or None


def _beyond(lim: dict, inp: dict, cutoff: Optional[dt.date], new: bool) -> List[str]:
    """What the input declares (or, for an older study, already states) beyond the sign-off."""
    out: List[str] = []
    if "frequency" in lim:
        got = _declared_frequency(inp)
        if got is None:
            out.append(
                f"declares no `frequency`; the sign-off allows {', '.join(lim['frequency'])}"
                if new
                else f"states no `frequency` (the sign-off allows {', '.join(lim['frequency'])})"
            )
        else:
            bad = [f for f in got if f not in lim["frequency"]]
            if bad:
                out.append(
                    f"frequency {', '.join(bad)} (the sign-off allows {', '.join(lim['frequency'])})"
                )
    start = as_date(inp.get("read_from"))
    end = as_date(inp["read_to"]) if "read_to" in inp else cutoff
    last = as_date(lim["to"]) if "to" in lim else None
    first = as_date(lim["from"]) if "from" in lim else None
    if last and end and end > last:
        out.append(f"reads to {end}, after the last usable day {last}")
    if last and start and start > last:
        out.append(f"starts {start}, after the last usable day {last}")
    if first and start and start < first:
        out.append(f"reads from {start}, before the first usable day {first}")
    allowed, excluded = lim.get("series_allowed"), lim.get("series_excluded")
    if allowed or excluded:
        series = inp.get("series")
        if series == "all":
            out.append(
                "`series: all` where the sign-off names which series are covered; name the codes"
            )
        elif isinstance(series, list):
            if allowed:
                ok = {_code(s) for s in allowed}
                bad = [s for s in series if _code(s) not in ok]
                if bad:
                    out.append(
                        f"series {', '.join(map(str, bad[:5]))} are not among those signed off"
                    )
            if excluded:
                no = {_code(s) for s in excluded}
                bad = [s for s in series if _code(s) in no]
                if bad:
                    out.append(
                        f"series {', '.join(map(str, bad[:5]))} are excluded by the sign-off"
                    )
        elif new:
            out.append(
                "declares no `series`; the sign-off names which series are covered"
            )
    return out


def check_study(
    folder_name: str,
    study: dict,
    limits: List[dict],
    exceptions: List[dict],
    waivers: List[dict],
    older: Optional[Iterable[str]] = None,
) -> List[str]:
    """What is wrong with one study's inputs against the sign-off limits.

    ``older``: the frozen list of folders checked by what they state; a folder not on it is checked as new whatever its
    date. ``None`` (a unit test with no register) reads the folder date alone.
    """
    day = as_date(folder_name[:10])
    if day is None:
        return []
    new = day >= CHECKED_FROM or (older is not None and folder_name not in set(older))
    by_dataset = {lim["dataset"]: lim for lim in limits}
    cited, out = _cited(study), []
    known = {x["id"]: x for x in exceptions}
    for c in cited:
        if c not in known:
            out.append(
                f"signoff_exception `{c}` is not in {REGISTER}; only the research lead adds one"
            )
        elif known[c]["study"] != folder_name:
            out.append(
                f"signoff_exception `{c}` was given to {known[c]['study']}, not to this study"
            )
    cutoff = as_date(study.get("data_cutoff"))
    for i, inp in enumerate(study.get("inputs") or []):
        if not isinstance(inp, dict):
            continue
        if new and not inp.get("dataset"):
            named = sorted(d for d in by_dataset if d in str(inp.get("source") or ""))
            if named:
                out.append(
                    f"inputs[{i}]: `source` names `{named[0]}`, which has a sign-off limit. A limited dataset is "
                    "declared as `dataset` with its `frequency`, `series`, `read_from` and `read_to`, so that the limit is checked"
                )
        if inp.get("dataset") not in by_dataset:
            continue
        ds = inp["dataset"]
        lim = by_dataset[ds]
        found = _beyond(lim, inp, cutoff, new)
        if not found:
            continue
        if new and any(
            known.get(c, {}).get("study") == folder_name and known[c]["dataset"] == ds
            for c in cited
        ):
            continue
        if not new and any(
            w["study"] == folder_name and w["dataset"] == ds for w in waivers
        ):
            continue
        so = lim["signoff"]
        how = (
            f"Declare reads inside it, or ask the research lead for an exception in {REGISTER} and cite it as "
            "`signoff_exception: SX-NNN`"
            if new
            else f"An older study is waived only by a waiver the research lead records in {REGISTER}"
        )
        out.append(
            f"inputs[{i}] {ds}: {'; '.join(found)}. The sign-off of {str(so['ts'])[:10]} ({so['by']}, {so['status']}) "
            f"says: {lim['quote'][0]!r}. {how}"
        )
    return out


def waiver_warnings(waivers: Iterable[dict], folders: Iterable[str]) -> List[str]:
    """A waiver for a folder that is not on this checkout is a warning only (its PR may merge later)."""
    known = set(folders)
    return [
        f"{REGISTER}: {w['id']}: study `{w['study']}` is not a folder here (waived ahead of its merge?)"
        for w in waivers
        if w["study"] not in known
    ]


def source_errors(
    limits: Iterable[dict], repo: Path, register: str = REGISTER
) -> List[str]:
    """Every series code of an entry must be in the sign-off's quoted words or in a file the entry names (``series_from``).

    A sign-off row sometimes says "the 8 series of G160" without the codes; the codes may then be taken from the records
    that name them, never from memory.
    """
    out = []
    for lim in limits:
        text = " ".join(lim["quote"])
        for name in lim.get("series_from", []):
            path = repo / name
            if not path.exists():
                out.append(
                    f"{register}: {lim['id']}: series_from file `{name}` does not exist"
                )
                continue
            text += " " + path.read_text(encoding="utf-8", errors="replace")
        for key in ("series_allowed", "series_excluded"):
            missing = [s for s in lim.get(key, []) if str(s) not in text]
            if missing:
                out.append(
                    f"{register}: {lim['id']}: {key} {', '.join(map(str, missing[:4]))} is in neither the quoted words nor series_from"
                )
    return out


LIMIT_WORDS = re.compile(r"\b(only|not for|limited to|excluded)\b", re.I)


def unregistered_words(
    limits: Iterable[dict], events: Iterable[dict], register: str = REGISTER
) -> List[str]:
    """Warnings, never refusals: sign-off rows with limit words ("only", "not for", "limited to", "excluded") that no entry
    covers (no entry for the dataset, or the row is newer than the entry's). A human reads them and adds an entry or not.
    """
    seen = {lim["dataset"]: str(lim["signoff"]["ts"]) for lim in limits}
    out = []
    for e in events:
        if e.get("kind") != "signoff":
            continue
        summary = str(e.get("summary") or "")
        hits = list(LIMIT_WORDS.finditer(summary))
        if not hits or (e["dataset"] in seen and str(e["ts"]) <= seen[e["dataset"]]):
            continue
        shown = "; ".join(
            "…" + " ".join(summary[max(0, m.start() - 60) : m.end() + 60].split()) + "…"
            for m in hits[:2]
        )
        out.append(
            f"{register}: the sign-off of {str(e['ts'])[:10]} on `{e['dataset']}` says {shown} and no limit entry covers "
            "it; read it and add an entry if it states a limit"
        )
    return out
