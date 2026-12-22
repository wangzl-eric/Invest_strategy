"""Files whose rows a saved walkthrough notebook must not carry (G232, lead's rule of 2026-12-22).

The repository is public. A vendor's data terms can limit third-party data to internal use, derived information included
(Databento's user agreement; Cboe's terms are a standing rule). A walkthrough notebook is committed with its outputs, so
a table of contract-level or per-session vendor values shown in it would be another public copy.

**One list**, used by the build (``walkthrough.show_file``) and by the check (``notebook.problems``). For a listed file the
SAVED output shows only its name, row count, column names, date range and one Chinese line; the rows appear when someone
runs the cell on this Mac (the build sets ``PUBLIC_BUILD`` for its kernel; a person's own session does not).
Summary statistics and per-episode results are not listed. A new EDA whose data file holds vendor rows adds a line here.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Optional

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


def _r(folder: str, name: str, vendor: str, reason: str) -> Rule:
    return Rule(
        rf"^knowledge/studies/{re.escape(folder)}/{re.escape(name)}$", vendor, reason
    )


WITHHELD = (
    # contract-level CME option values (settles, implied vols, premiums, open interest, volume)
    _r("2026-12-08_eda_idea079_iv_carry", "data/straddles.csv", CME, _DATABENTO),
    _r("2026-12-08_eda_idea080_treasury_vrp", "data/cycles.csv", CME, _DATABENTO),
    _r("2026-12-08_eda_idea080_treasury_vrp", "data/daily_vol.csv", CME, _DATABENTO),
    _r(
        "2026-12-08_eda_idea080_treasury_vrp", "data/open_interest.csv", CME, _DATABENTO
    ),
    _r("2026-12-08_eda_idea081_iv_calendar", "data/calendars.csv", CME, _DATABENTO),
    _r(
        "2026-12-08_eda_idea082_event_straddle",
        "data/event_straddles.csv",
        CME,
        _DATABENTO,
    ),
    _r("2026-12-12_eda_option_structure", "data/chain_es.csv", CME, _DATABENTO),
    _r("2026-12-12_eda_option_structure", "data/chain_ozb.csv", CME, _DATABENTO),
    _r("2026-12-12_eda_option_structure", "data/excluded_volume.csv", CME, _DATABENTO),
    # daily values built from CME options and Cboe's VIX family
    _r(
        "2026-12-12_eda_option_structure",
        "data/measures.csv",
        CME + " 和 " + CBOE,
        _DATABENTO + "；" + _CBOE,
    ),
    # per-session returns of CME futures, and the daily book built on them (derived information)
    _r("2026-12-21_eda_overnight-sp", "data/night_day.csv.gz", CME, _DATABENTO),
    _r("2026-12-21_eda_overnight-sp", "data/book_daily.csv.gz", CME, _DATABENTO),
    _r("2026-12-21_eda_treasury-butterfly", "data/book_daily.csv.gz", CME, _DATABENTO),
)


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


def summary_line(rule: Rule) -> str:
    return (
        f"{MARK}这个文件的行不保存在公开副本里：{rule.reason}（来源：{rule.vendor}）。"
        "在这台 Mac 上运行这个单元格就能看到这些行。"
    )
