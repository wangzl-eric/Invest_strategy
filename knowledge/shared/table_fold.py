"""A wide table on a report page, short first and whole behind a fold (G284, 2026-12-23).

The owner reads the reports on a phone as well. A table of nine columns answers one question with two of them, so the
page shows those and keeps the rest one click away. No number is dropped and none is computed: both tables are cut from
the same HTML.

    from knowledge.shared.table_fold import fold, short

    short(table_html, keep=[0, 2, 5])        # the name, two numbers; the whole table folded under it
    fold(table_html, "表 9　图 7 的数字")     # the whole table folded
"""

from __future__ import annotations

import re
from typing import Sequence

_TABLE = re.compile(r"<table\b[^>]*>.*?</table>", re.S)
_ROW = re.compile(r"(<tr\b[^>]*>)(.*?)(</tr>)", re.S)
_CELL = re.compile(r"<t([hd])\b[^>]*>.*?</t\1>", re.S)
_BOX = re.compile(r"<div\b[^>]*>$")
_SPAN = re.compile(r"\b(?:col|row)span\s*=", re.I)


def fold(html: str, label: str = "点开看全部数字") -> str:
    """``html`` behind one line the reader can open."""
    return f"<details><summary>{label}</summary>{html}</details>"


def short(html: str, keep: Sequence[int], label: str = "点开看全部各列") -> str:
    """The first table of ``html`` with the columns ``keep`` only, its note, then the whole table behind a fold.

    The caption and the note around the table are said once, outside the fold.

    A table with merged cells, or a row with fewer cells than ``keep`` needs, is refused: a cut there would put numbers
    under the wrong heading.
    """
    found = _TABLE.search(html)
    if not found:
        raise ValueError("no table to shorten")
    whole = found.group(0)
    if _SPAN.search(whole):
        raise ValueError("a table with merged cells is folded whole, not cut")

    def cut(row: "re.Match[str]") -> str:
        cells = [c.group(0) for c in _CELL.finditer(row.group(2))]
        if len(cells) <= max(keep):
            raise ValueError(f"a row of {len(cells)} cells, column {max(keep)} asked")
        return row.group(1) + "".join(cells[k] for k in keep) + row.group(3)

    few = _ROW.sub(cut, whole)
    before, after = html[: found.start()], html[found.end() :]
    box = _BOX.search(before)
    if box and after.startswith("</div>"):  # a scroll box around the table stays on it
        whole = f"{box.group(0)}{whole}</div>"
    return before + few + after + fold(whole, label)
