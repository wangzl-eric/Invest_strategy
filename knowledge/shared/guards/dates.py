"""Checks about days and rows: E-01 which day is meant, E-02 later data, E-03 missing rows, E-04 closed years.

They read code and study texts only, so they run in CI without market data. What only data can show stays with the
checks that run where the data is: ``tests/unit/test_signals_truncation.py`` (cut the later data, no earlier score may
move), ``eda run`` (blank rows) and ``study_registry check`` (declared years against RESERVATIONS and SIGNOFF_LIMITS).
"""

from __future__ import annotations

import ast
import re
from functools import lru_cache
from typing import Dict, Iterable, Iterator, List, Optional, Set, Tuple

import yaml

from knowledge.shared.guards import Guard, Hit, Repo, day_of

# Study code written from this day on follows the whole rule; older code is judged only where the old mistake stood.
NEW_FROM = "2026-12-24"
CUTOFF = "2025-09-30"
STUDIES = "knowledge/studies/"

# ---------------------------------------------------------------------------------------------- reading code

_FILL = ("ffill", "bfill", "fillna")
_LOADERS = ("load_fred", "fred", "fred_obs")
_FRED_ID = re.compile(r"[A-Z][A-Z0-9]{2,}$")


@lru_cache(maxsize=4096)
def tree_of(source: str) -> Optional[ast.Module]:
    try:
        return ast.parse(source)
    except SyntaxError:  # black and flake8 name it; nothing to judge here
        return None


def name_of(node: ast.AST) -> str:
    """The last name of what is called or read: ``ctx.fred`` gives ``fred``."""
    if isinstance(node, ast.Attribute):
        return node.attr
    return node.id if isinstance(node, ast.Name) else ""


def calls(tree: ast.AST) -> Iterator[ast.Call]:
    return (n for n in ast.walk(tree) if isinstance(n, ast.Call))


def strings(node: ast.AST) -> List[str]:
    return [
        n.value
        for n in ast.walk(node)
        if isinstance(n, ast.Constant) and isinstance(n.value, str)
    ]


def assigned(tree: ast.AST) -> Dict[str, List[ast.AST]]:
    """{name: everything assigned to it in the file}, keyword arguments of a context object included."""
    out: Dict[str, List[ast.AST]] = {}
    for n in ast.walk(tree):
        if isinstance(n, ast.Call) and name_of(n.func) in ("SimpleNamespace", "dict"):
            for k in n.keywords:
                if k.arg:
                    out.setdefault(k.arg, []).append(k.value)
        if not isinstance(n, (ast.Assign, ast.AnnAssign)) or n.value is None:
            continue
        for target in n.targets if isinstance(n, ast.Assign) else [n.target]:
            if isinstance(target, ast.Name):
                out.setdefault(target.id, []).append(n.value)
    return out


def line_at(repo: Repo, path: str, lineno: int) -> str:
    rows = repo.text(path).splitlines()
    return rows[lineno - 1].strip() if 0 < lineno <= len(rows) else ""


def excused(repo: Repo, path: str, lineno: int, mark: str) -> bool:
    """A comment on the line, or on the one above, that starts with ``mark`` and gives a reason."""
    here = (line_at(repo, path, lineno), line_at(repo, path, lineno - 1))
    return any(re.search(rf"#\s*{mark}\s*[:：]\s*\S.{{11,}}", s) for s in here)


def study_folder(path: str) -> str:
    """``knowledge/studies/<folder>`` of a dated study's file, '' for anything else."""
    parts = path.split("/")
    dated = path.startswith(STUDIES) and len(parts) > 3 and day_of(parts[2])
    return "/".join(parts[:3]) if dated else ""


def is_new(path: str) -> bool:
    folder = study_folder(path)
    return bool(folder) and day_of(folder) >= NEW_FROM


def whole(repo: Repo) -> Repo:
    """The same repository without the limit to some files: a rule about a folder needs all of it."""
    return Repo(repo.root, _text=repo._text)


def by_folder(repo: Repo, *patterns: str) -> Dict[str, List[str]]:
    """{study folder: its files}, the whole folder even when only some files are being checked."""
    out: Dict[str, List[str]] = {}
    for p in whole(repo).files(*(patterns or ("*.py",))):
        folder = study_folder(p)
        if folder:
            out.setdefault(folder, []).append(p)
    if repo.only is not None:
        asked = {study_folder(p) for p in repo.only}
        out = {k: v for k, v in out.items() if k in asked}
    return out


# ---------------------------------------------------------------------------------------------- E-01

VIX_STATES = ("vol_spike", "high_vol", "low_vol")
_LOADS_STATES = re.compile(r"\b(load_regimes|regime_frame)\(")
_LOADS_FRED = re.compile(r"\b(load_fred|load_regimes|regime_frame|nb\.fred)\(")
WHICH_DAY = re.compile(r"(?:Which day|按哪一天)\W{0,4}[:：](.*)")
_SAYS_DAY = re.compile(r"\b(own|known) day\b|当天|知道的那天")
WEEKLY_DAILY = re.compile(
    r"(DEX[A-Z]{4}|DTWEX[A-Z]+)$"
)  # H.10: daily values, one release a week
WEEKLY = re.compile(
    r"(WALCL|WTREGEN|WRESBAL|TREAST|TREAS\d\w+|WSHO\w+)$"
)  # H.4.1: one value a week
NEXT_DAY = re.compile(  # one value a day, published the next day
    r"(DGS\d+(MO)?|DFII\d+|T\d+Y\w+|VIXCLS|VXVCLS|(BAA|AAA)10Y|BAML\w+|DCOIL\w+)$"
)
# a longer step, or a frame already on the series' own dates (``fred(k, end)`` of explore_nb)
_SLOWER = re.compile(
    r"month|groupby|resample|week|reference_date|described|own_day|by_day\(|on_sessions\(|obs_dated\(|\brate\(|\bfred\("
)
_WHICH_FIX = (
    "add one line to eda.md (or the study's text): 'Which day: {names} by the own day' for what happened that day, "
    "or 'by the known day' for a decision; right_way.by_day() moves the state"
)


def _which_day(repo: Repo, paths: Iterable[str]) -> str:
    """Everything the study says after 'Which day:', in its texts and its code."""
    found = [s for p in paths for s in WHICH_DAY.findall(repo.text(p))]
    return "\n".join(s for s in found if _SAYS_DAY.search(s))


def _undated(repo: Repo) -> Iterator[Hit]:
    """A study that reads a VIX state must say which day it means: the state comes one session after the close."""
    texts = by_folder(repo, "*.md", "*.py", "study.yaml")
    for folder, paths in by_folder(repo).items():
        used: Set[str] = set()
        for p in paths:
            text = repo.text(p)
            if _LOADS_STATES.search(text):
                used |= {s for s in VIX_STATES if re.search(rf"[\"']{s}[\"']", text)}
        new = day_of(folder) >= NEW_FROM
        if not used and not (
            new and any(_LOADS_FRED.search(repo.text(p)) for p in paths)
        ):
            continue
        said = _which_day(repo, texts[folder])
        missing = sorted(s for s in used if s not in said)
        text = f"{folder}/eda.md"
        path = text if (repo.root / text).is_file() else paths[0]
        if missing:
            what = f"{', '.join(missing)} used, the day is not stated"
            yield Hit(
                "E-01", path, 0, what, _WHICH_FIX.format(names=" and ".join(missing))
            )
        elif not said:
            yield Hit(
                "E-01",
                path,
                0,
                "FRED series used, the day is not stated",
                _WHICH_FIX.format(names="the series"),
            )
        elif new and re.search(r"own day|当天", said):
            code = "\n".join(repo.text(p) for p in paths)
            if used and not re.search(
                r"\bby_day\(|reference_date|get_publication_lag|nb\.fred\(", code
            ):
                yield Hit(
                    "E-01",
                    path,
                    0,
                    "says own day, but the code never moves the state back",
                    "call right_way.by_day(state, day='own') where the state is read",
                )


def _is_one(call: ast.Call) -> bool:
    """A change over one row (the default), or over fewer than five."""
    args = list(call.args) + [k.value for k in call.keywords if k.arg == "periods"]
    if not args:
        return True
    return (
        isinstance(args[0], ast.Constant)
        and isinstance(args[0].value, int)
        and abs(args[0].value) < 5
    )


def expanded(node: ast.AST, names: Dict[str, List[ast.AST]], depth: int = 3) -> str:
    """The source of an expression with the assignments behind its names, a few steps back."""
    out, todo, seen = [ast.unparse(node)], [node], set()
    for _ in range(depth):
        found: List[ast.AST] = []
        for part in todo:
            nodes = list(ast.walk(part))
            called = {id(n.func) for n in nodes if isinstance(n, ast.Call)}
            holders = (
                {  # ``d`` of ``d.px``: a bag of many things, not the series itself
                    id(n.value)
                    for n in nodes
                    if isinstance(n, ast.Attribute) and id(n) not in called
                }
            )
            for n in nodes:
                name = name_of(n)
                if id(n) in holders or (
                    isinstance(n, ast.Attribute) and name != "fred"
                ):
                    continue
                if name and name not in seen:
                    seen.add(name)
                    found += names.get(name, [])
        out += [ast.unparse(v) for v in found]
        todo = found
    return " ".join(out)


_IDS = re.compile(r"['\"]([A-Z][A-Z0-9]{3,})['\"]")


def _daily_change(repo: Repo) -> Iterator[Hit]:
    """A day-by-day change dated by the day of publication, beside returns dated by the day they were made."""
    for p in repo.files("*.py"):
        folder = study_folder(p)
        if not folder:
            continue
        text = repo.text(p)
        if not re.search(r"\.(diff|pct_change)\(", text) or not re.search(
            r"load_fred|\.fred\b|\[.fred.\]", text
        ):
            continue
        tree = tree_of(text)
        if tree is None:
            continue
        names = assigned(tree)
        for c in calls(tree):
            if name_of(c.func) not in ("diff", "pct_change") or not _is_one(c):
                continue
            base = c.func.value  # type: ignore[attr-defined]
            # the series named in the expression itself, or in what its own name was set to
            near = expanded(base, names, depth=1)
            ids = set(_IDS.findall(near))
            weekly = sorted(s for s in ids if WEEKLY_DAILY.match(s) or WEEKLY.match(s))
            daily = sorted(s for s in ids if NEXT_DAY.match(s))
            if not (weekly or daily) or _SLOWER.search(expanded(base, names)):
                continue
            if ".rolling(" in line_at(repo, p, c.end_lineno or c.lineno):
                continue  # the size of the moves over a month, not the move of one day
            if excused(repo, p, c.lineno, "(?:own|known) days?"):
                continue
            late = "once a week" if weekly else "the next day"
            yield Hit(
                "E-01",
                p,
                c.lineno,
                line_at(repo, p, c.lineno),
                f"{', '.join(weekly or daily)} is published {late}, so this change stands on the wrong day beside that "
                "day's returns: take it on the series' own dates (reference_date, explore_nb.fred), or, for a decision, "
                "write '# known days: why'",
            )


def which_day(repo: Repo) -> Iterable[Hit]:
    yield from _undated(repo)
    yield from _daily_change(repo)


# ---------------------------------------------------------------------------------------------- E-02

_SCORES = (
    "alpha_research/signals/features/",
    "alpha_research/signals/library/",
    "alpha_research/backtests/runners/",
)
_CUT_TEST = re.compile(
    r"truncat|look_?-?ahead|later_(?:data|bars)|future_(?:data|bars)", re.I
)


def _negative(node: ast.AST) -> bool:
    return isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub)


def _reads_ahead(c: ast.Call) -> str:
    """What in this call takes a value from a later row; '' when nothing does."""
    name = name_of(c.func)
    kw = {k.arg: k.value for k in c.keywords}
    across = ast.unparse(kw["axis"]) if "axis" in kw else ""
    if across in ("1", "'columns'"):
        return ""  # from another column of the same day
    if name == "bfill" or (
        isinstance(kw.get("method"), ast.Constant)
        and kw["method"].value in ("bfill", "backfill")  # type: ignore[attr-defined]
    ):
        return "fills a gap from a later day"
    if isinstance(kw.get("center"), ast.Constant) and kw["center"].value is True:  # type: ignore[attr-defined]
        return "a centred window reads later days"
    if name == "shift":
        step = c.args[0] if c.args else kw.get("periods")
        if step is not None and _negative(step):
            return "shift(-n) brings a later row back"
    if isinstance(kw.get("pit"), ast.Constant) and kw["pit"].value is False:  # type: ignore[attr-defined]
        return "pit=False shows a value before it was published"
    return ""


def later_data(repo: Repo) -> Iterable[Hit]:
    """Scores, books and new study code must not take a value from a later row."""
    for p in repo.files("*.py"):
        score, new = p.startswith(_SCORES), is_new(p)
        if not score and not new:
            continue
        tree = tree_of(repo.text(p))
        for c in calls(tree) if tree else ():
            why = _reads_ahead(c)
            if not why or (new and why.startswith("shift")):
                continue  # a study's label is a later return by its nature; its score is tested in signals/
            if new and excused(repo, p, c.lineno, "looks ahead"):
                continue
            yield Hit(
                "E-02",
                p,
                c.lineno,
                line_at(repo, p, c.lineno),
                f"{why}: use only rows up to the day of the score"
                + (", or write '# looks ahead: why that is right here'" if new else ""),
            )
    tests = [
        repo.text(t)
        for t in whole(repo).files("tests/unit/*.py")
        if _CUT_TEST.search(repo.text(t))
    ]
    for p in repo.files("alpha_research/backtests/runners/*.py"):
        module = p.rsplit("/", 1)[-1][:-3]
        if "def build_weights" in repo.text(p) and not any(
            re.search(rf"\b{module}\b", t) for t in tests
        ):
            yield Hit(
                "E-02",
                p,
                0,
                "no test cuts the later data for this book",
                f"add a test that drops the last year of data and asserts that {module}.build_weights gives the same earlier weights",
            )


# ---------------------------------------------------------------------------------------------- E-03

_FROM_FRED = re.compile(
    r"\bload_fred\(|\bctx\.fred\b|\bfred\[|\brf_raw\b|\btbill\b|VIXCLS|DTB3|DGS\d"
)
_REINDEX_FILL = re.compile(
    r"\.reindex\([^\n]*\)?[\s)]*\.(?:ffill|bfill|fillna)\(", re.S
)
# already safe: own dates, a loader that takes the days, an as-of step, a union or a fill inside the reindex
_SAFE = re.compile(
    r"\bfred\(|\bon=|load_cash\(|as_of\(|\.asof\(|\.union\(|method=|\bstates\("
)


_MERGE = ("join", "merge", "concat")


def _dropped_by_a_merge(repo: Repo, p: str, tree: ast.AST) -> Iterator[Hit]:
    """New study code that puts a FRED series beside prices with a join: only the days both have survive."""
    names = assigned(tree)
    for c in calls(tree):
        how = next(
            (ast.unparse(k.value) for k in c.keywords if k.arg in ("how", "join")), ""
        )
        name = name_of(c.func)
        if isinstance(c.func, ast.Attribute) and isinstance(c.func.value, ast.Constant):
            continue  # ", ".join(...) puts words together
        if (
            name not in _MERGE
            or (name == "concat" and "inner" not in how)
            or "outer" in how
        ):
            continue
        source = expanded(c, names, depth=2)
        if not _FROM_FRED.search(source) or _SAFE.search(source):
            continue
        if not excused(repo, p, c.lineno, "same days"):
            yield Hit(
                "E-03",
                p,
                c.lineno,
                line_at(repo, p, c.lineno),
                "a join keeps only the days both sides have, so a value published on a weekend is lost: use "
                "load_fred(ids, on=days) or pit.as_of(x, days) first, or write '# same days: why'",
            )


def missing_rows(repo: Repo) -> Iterable[Hit]:
    """``x.reindex(days).ffill()`` drops every value published on a day that is not in ``days``.

    A Friday close published on Saturday is gone, and Monday repeats Thursday. ``fillna(0)`` turns the gap into zero.
    ``knowledge/shared/eda/blank_rows.py`` catches the third form, ``reindex(days, method="ffill")`` on a wide frame.
    """
    for p in repo.files("*.py"):
        if p.startswith(("tests/", "dashboard/")):
            continue
        text = repo.text(p)
        if not _FROM_FRED.search(text):
            continue
        if is_new(p):
            whole_file = tree_of(text)
            if whole_file is not None:
                yield from _dropped_by_a_merge(repo, p, whole_file)
        if not _REINDEX_FILL.search(text):
            continue
        tree = tree_of(repo.text(p))
        if tree is None:
            continue
        names = assigned(tree)
        for c in calls(tree):
            inner = c.func.value if isinstance(c.func, ast.Attribute) else None
            if (
                name_of(c.func) not in _FILL
                or not isinstance(inner, ast.Call)
                or name_of(inner.func) != "reindex"
                or not inner.args
                or any(k.arg == "method" for k in inner.keywords)
            ):
                continue
            if name_of(c.func) == "fillna" and not (
                c.args
                and isinstance(c.args[0], ast.Constant)
                and c.args[0].value == 0
                and c.args[0].value is not False
            ):
                continue
            base = inner.func.value  # type: ignore[attr-defined]
            source = ast.unparse(base)
            for n in ast.walk(base):
                if isinstance(n, ast.Name):
                    source += " " + " ".join(
                        ast.unparse(v) for v in names.get(n.id, [])
                    )
            days = ast.unparse(inner.args[0])
            for n in ast.walk(inner.args[0]):
                if isinstance(n, ast.Name):
                    days += " " + " ".join(ast.unparse(v) for v in names.get(n.id, []))
            if not _FROM_FRED.search(source) or _SAFE.search(source):
                continue
            if ".union(" in days or excused(repo, p, c.lineno, "same days"):
                continue
            yield Hit(
                "E-03",
                p,
                c.lineno,
                line_at(repo, p, c.lineno),
                "values published on a day outside the new index are lost (Monday repeats Thursday): use load_fred(ids, "
                "on=days), load_cash(days) or pit.as_of(x, days)",
            )


# ---------------------------------------------------------------------------------------------- E-04

_ISO = re.compile(r"(?:19|20)\d\d-\d\d-\d\d$")
_READERS = (
    "load_fred",
    "fred",
    "load_cash",
    "load_regimes",
    "load_etf_panel",
    "load_bundle",
    "get_data",
)
_START, _END = ("start",), ("end", "clock", "research_clock")


def _declared(repo: Repo, folder: str) -> Tuple[Dict, str]:
    path = f"{folder}/study.yaml"
    if not (repo.root / path).is_file():
        return {}, path
    said = yaml.safe_load(repo.text(path))
    return (said if isinstance(said, dict) else {}), path


def closed_years(repo: Repo) -> Iterable[Hit]:
    """New study code may read only the FRED series and the years its study.yaml declares.

    ``study_registry check`` holds the declared years against the reserved and the signed-off ones, but it believes the
    declaration. This closes that gap for everything written out in the code.
    """
    for folder, paths in by_folder(repo).items():
        if day_of(folder) < NEW_FROM:
            continue
        said, path = _declared(repo, folder)
        inputs = [i for i in said.get("inputs") or [] if isinstance(i, dict)]
        fred = [i for i in inputs if str(i.get("dataset", "")).startswith("fred/")]
        codes = {
            str(s)
            for i in fred
            for s in (
                i.get("series")
                if isinstance(i.get("series"), list)
                else [i.get("series")]
            )
        }
        firsts = [
            str(i["read_from"])
            for i in inputs
            if _ISO.match(str(i.get("read_from", "")))
        ]
        last = str(said.get("data_cutoff") or CUTOFF)
        for p in paths:
            tree = tree_of(repo.text(p))
            names = assigned(tree) if tree else {}

            def written(node: ast.AST) -> List[str]:
                """The texts of an argument, also when it is a name set elsewhere in the file."""
                return strings(node) + [
                    s
                    for n in ast.walk(node)
                    if isinstance(n, ast.Name)
                    for v in names.get(n.id, [])
                    for s in strings(v)
                ]

            for c in calls(tree) if tree else ():
                name = name_of(c.func)
                if name not in _READERS:
                    continue
                kw = {k.arg: k.value for k in c.keywords}
                if name in ("load_fred", "fred") and c.args and "all" not in codes:
                    for s in written(c.args[0]):
                        if _FRED_ID.match(s) and s not in codes:
                            yield Hit(
                                "E-04",
                                p,
                                c.lineno,
                                f"{s} is read but not declared",
                                f"add {s} with its read_from to the inputs of {path}, then run study_registry check",
                            )
                for k in _START:
                    for s in written(kw[k]) if k in kw else ():
                        if _ISO.match(s) and firsts and s[:4] < min(firsts)[:4]:
                            yield Hit(
                                "E-04",
                                p,
                                c.lineno,
                                f"{name} reads from {s}, the study declares {min(firsts)}",
                                f"declare the earlier year in {path}, or start later; a reserved year needs an exception",
                            )
                for k in _END:
                    for s in written(kw[k]) if k in kw else ():
                        if _ISO.match(s) and s > last:
                            yield Hit(
                                "E-04",
                                p,
                                c.lineno,
                                f"{name} reads to {s}, the study stops at {last}",
                                "stop at the declared data_cutoff; later years are kept for the final test",
                            )


GUARDS: Dict[str, Guard] = {
    "E-01": which_day,
    "E-02": later_data,
    "E-03": missing_rows,
    "E-04": closed_years,
}
