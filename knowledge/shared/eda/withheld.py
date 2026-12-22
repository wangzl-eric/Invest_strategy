"""Files whose rows a saved walkthrough notebook must not carry (G232, lead's rule of 2026-12-22).

The repository is public. A vendor's data terms can limit third-party data to internal use, derived information included
(Databento's user agreement; Cboe's terms are a standing rule). A walkthrough notebook is committed with its outputs, so
a table of contract-level or per-session vendor values shown in it would be another public copy.

**One list**, used by the build (``walkthrough.show_file``) and by the check (``notebook.problems``). For a listed file the
SAVED output shows only its name, row count, column names, date range and one Chinese line; the rows appear when someone
runs the cell on this Mac (the build sets ``PUBLIC_BUILD`` for its kernel; a person's own session does not).
Summary statistics and per-episode results are not listed. A new EDA whose data file holds vendor rows adds a line here.

**And one automatic rule (G254).** The files under ``data/`` were read one by one for the list. A table saved anywhere else
in a study folder (``results/`` and others, shown since G254) follows the study's own record: when an input in
``study.yaml`` comes from Databento or Cboe, the saved output holds the table's summary and not its rows, even where the
table itself would be harmless. JSON files hold results, not rows, and are shown.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Optional, Tuple

from knowledge.shared.eda.withheld_meta import META

PUBLIC_BUILD = "EDA_WALKTHROUGH_PUBLIC"  # set to "1" in the kernel of the build: rows of a listed file are not shown
MARK = "【不在公开副本里】"  # in the saved output of every listed file; the check looks for it

CME = "CME 的期权和期货数据（Databento）"
CBOE = "Cboe 的指数和期货数据"
_DATABENTO = "Databento 的用户协议把第三方数据（包括由它派生的信息）限制为内部使用，所以逐合约、逐日的值不放进公开仓库"
_CBOE = "Cboe 的条款把它的数据限制为内部使用，所以由它派生的逐日序列不放进公开仓库"


@dataclass(frozen=True)
class Rule:
    pattern: str  # a regular expression on the path from the repository root, e.g. knowledge/studies/<folder>/data/x.csv
    vendor: str
    reason: str
    rows: int = 0  # what the file holds, stored (withheld_meta.py), so the build and the check do not need the file
    columns: Tuple[str, ...] = ()
    dates: str = ""
    local_only: bool = False  # git-ignored (G236): absent in CI, a fresh clone, the jobs clone and the reading clone


def _r(
    folder: str, name: str, vendor: str, reason: str, local_only: bool = False
) -> Rule:
    rows, columns, dates = META[f"{folder}/{name}"]
    pattern = rf"^knowledge/studies/{re.escape(folder)}/{re.escape(name)}$"
    return Rule(pattern, vendor, reason, rows, columns, dates, local_only)


_OPT = "2026-12-12_eda_option_structure"
_OVN = "2026-12-21_eda_overnight-sp"
WITHHELD = (
    # contract-level CME option values (settles, implied vols, premiums, open interest, volume). The first six are
    # git-ignored (G236, owner 2026-12-22): they stay on the owner's Mac, absent from CI and every other clone.
    _r("2026-12-08_eda_idea079_iv_carry", "data/straddles.csv", CME, _DATABENTO, True),
    _r("2026-12-08_eda_idea080_treasury_vrp", "data/cycles.csv", CME, _DATABENTO, True),
    _r(
        "2026-12-08_eda_idea080_treasury_vrp",
        "data/daily_vol.csv",
        CME,
        _DATABENTO,
        True,
    ),
    _r(
        "2026-12-08_eda_idea080_treasury_vrp",
        "data/open_interest.csv",
        CME,
        _DATABENTO,
        True,
    ),
    _r(
        "2026-12-08_eda_idea081_iv_calendar",
        "data/calendars.csv",
        CME,
        _DATABENTO,
        True,
    ),
    _r(
        "2026-12-08_eda_idea082_event_straddle",
        "data/event_straddles.csv",
        CME,
        _DATABENTO,
        True,
    ),
    _r(_OPT, "data/chain_es.csv", CME, _DATABENTO),
    _r(_OPT, "data/chain_ozb.csv", CME, _DATABENTO),
    _r(_OPT, "data/excluded_volume.csv", CME, _DATABENTO),
    # daily values built from CME options and Cboe's VIX family
    _r(_OPT, "data/measures.csv", CME + " 和 " + CBOE, _DATABENTO + "；" + _CBOE),
    # per-session returns of CME futures, and the daily book built on them (derived information)
    _r(_OVN, "data/night_day.csv.gz", CME, _DATABENTO),
    _r(_OVN, "data/book_daily.csv.gz", CME, _DATABENTO),
    _r("2026-12-21_eda_treasury-butterfly", "data/book_daily.csv.gz", CME, _DATABENTO),
)


#: first part of an input's dataset name in ``study.yaml`` -> whose data it is
_INPUTS = (
    ("databento/", CME, _DATABENTO),
    ("features/futures/", CME, _DATABENTO),
    ("features/options/", CME, _DATABENTO),
    ("cboe/", CBOE, _CBOE),
)
_ROWS = (".csv", ".csv.gz", ".jsonl")
_LOG = "sandbox_log.jsonl"  # what was run and read, in words: no vendor rows


def _study_vendor(folder: Path) -> Optional[Tuple[str, str]]:
    import yaml

    record = folder / "study.yaml"
    if not record.exists():
        return None
    inputs = (yaml.safe_load(record.read_text(encoding="utf-8")) or {}).get("inputs")
    text = "\n".join(str(i) for i in inputs or [])
    for start, vendor, reason in _INPUTS:
        if start in text:
            return vendor, reason
    return None


def rule_for(path: Path) -> Optional[Rule]:
    """The rule for one file of a study: the list above, else the automatic rule for a table outside ``data/``."""
    path = Path(path)
    rel = repo_relative(path.as_posix())
    listed = match(rel)
    parts = rel.split("/")  # knowledge / studies / <folder> / ...
    if listed or not rel.startswith("knowledge/studies/") or len(parts) < 4:
        return listed
    if parts[3] == "data" or not path.name.endswith(_ROWS) or path.name == _LOG:
        return None
    if not path.exists():
        return None
    vendor = _study_vendor(path.parents[len(parts) - 4])
    if vendor is None:
        return None
    from knowledge.shared.eda.walkthrough import describe

    rows, columns, dates = describe(path)
    return Rule(rf"^{re.escape(rel)}$", *vendor, rows, columns, dates)


def match(repo_path: str) -> Optional[Rule]:
    """The rule that lists this file (path from the repository root, ``/``-separated), or None."""
    for rule in WITHHELD:
        if re.search(rule.pattern, repo_path):
            return rule
    return None


def repo_relative(path: str) -> str:
    """``.../knowledge/studies/x/y`` -> ``knowledge/studies/x/y`` (the part of a path the rules are written for)."""
    p = str(path).replace("\\", "/")
    i = p.find("knowledge/studies/")
    return p[i:] if i >= 0 else p


def for_folder(folder: str) -> list:
    """Paths (relative to the EDA folder) of the listed files of one study folder, present or not."""
    pre = f"knowledge/studies/{folder}/"
    out = []
    for r in WITHHELD:
        path = r.pattern.strip("^$").replace("\\", "")
        if path.startswith(pre):
            out.append(path[len(pre) :])
    return out


def summary_line(rule: Rule) -> str:
    if rule.local_only:
        return (
            f"{MARK}这个文件只留在所有者的 Mac 上，公开仓库、CI 和别的副本里都没有：{rule.reason}（来源：{rule.vendor}）。"
            "在所有者的 Mac 上运行这个单元格才显示行；这里的行数、列名和日期范围是当时存下来的。"
        )
    return (
        f"{MARK}这个文件的行不保存在公开副本里：{rule.reason}（来源：{rule.vendor}）。"
        "在这台 Mac 上运行这个单元格就能看到这些行。"
    )
