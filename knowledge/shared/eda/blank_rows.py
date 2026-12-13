"""Find scripts that copy the blank rows of a several-series FRED frame onto trading days (G129).

``load_fred(["DTB3", "VIXCLS"])`` has a row for every date either series has, and the other
one is blank there. ``fred["DTB3"].reindex(days, method="ffill")`` looks rows up by date, so
it copies the blank, and the ``.fillna(0)`` that follows pays no interest that day.
``load_cash(days)``, ``load_fred(..., on=days)`` and ``pit.as_of`` give the last published
value instead.

``python -m knowledge.shared.eda run`` refuses a folder with such a line, and
``tests/unit/test_eda_toolkit.py`` scans the repo. A frame of one series has no blank rows
and passes; so does a column whose blanks were dropped or filled first.
"""

from __future__ import annotations

import ast
import re
from pathlib import Path
from typing import Dict, Iterable, List

#: the names such a frame goes by here: ``fred``, ``ctx.fred``, ``macro``, ``bundle.macro()``
FRAME = r"\w*(?:fred|macro)\w*"
NO_BLANKS_LEFT = re.compile(r"\.(?:dropna|ffill)\(|\bas_of")


def _no_blank_rows(load: ast.Call) -> bool:
    """``load_fred(["DTB3"])`` or ``load_fred(ids, on=days)``."""
    ids = load.args[0] if load.args else None
    one = isinstance(ids, (ast.List, ast.Tuple)) and len(ids.elts) == 1
    return one or any(k.arg == "on" for k in load.keywords)


def blank_row_lines(source: str) -> List[int]:
    """The lines of ``source`` that copy blank rows of a several-series FRED frame."""
    if "method=" not in source:
        return []
    nodes = list(ast.walk(ast.parse(source)))
    calls = [n for n in nodes if isinstance(n, ast.Call)]
    loads = [c for c in calls if ast.unparse(c.func).endswith("load_fred")]
    if loads and all(_no_blank_rows(c) for c in loads):
        return []
    named = [  # bills = load_fred(["DTB3", "VIXCLS"])["DTB3"]
        target.id
        for n in nodes
        if isinstance(n, ast.Assign) and "load_fred(" in ast.unparse(n.value)
        for target in n.targets
        if isinstance(target, ast.Name)
        and not NO_BLANKS_LEFT.search(ast.unparse(n.value))
    ]
    reads_frame = re.compile(rf"\b(?:{'|'.join([FRAME, *named])})\b")
    lines = []
    for c in calls:
        fill = [k.value for k in c.keywords if k.arg == "method"]
        if (
            isinstance(c.func, ast.Attribute)
            and c.func.attr == "reindex"
            and any(getattr(v, "value", None) in ("ffill", "pad") for v in fill)
        ):
            read = ast.unparse(c.func.value)
            if reads_frame.search(read) and not NO_BLANKS_LEFT.search(read):
                lines.append(c.lineno)
    return sorted(lines)


def scan(paths: Iterable[Path]) -> Dict[Path, List[int]]:
    """The files among ``paths`` that copy blank rows, with their lines."""
    found = {p: blank_row_lines(p.read_text()) for p in paths}
    return {p: lines for p, lines in found.items() if lines}


__all__ = ["blank_row_lines", "scan"]
