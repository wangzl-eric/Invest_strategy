"""Runtime helpers of the EDA walkthrough notebook (G232): show the saved outputs of one EDA as tables and charts.

``python -m knowledge.shared.eda notebook <folder>`` writes ``eda.ipynb`` whose cells call these helpers. **Everything here
only reads** saved files in the EDA folder (``eda_results.json``, ``p7_looks.json``, ``data/*``). Nothing runs a predictive
look, calls an ``eda_check``, or writes the signal ledger, a trial or the lake. A file that is not on this machine
(git-ignored inputs, vendor-derived series) is named in one line and skipped.
"""

from __future__ import annotations

import csv
import gzip
import json
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

MAX_ROWS = 60
MAX_FRAMES = 12
MAX_CHARTS = 10  # per notebook: the saved page stays small enough to keep in git
_drawn = [0]


def start(folder: Optional[str] = None) -> Path:
    """The EDA folder (the notebook's own folder unless told), and plotly drawing inside the page."""
    import plotly.io as pio

    pio.renderers.default = "notebook_connected"
    here = Path(folder) if folder else Path.cwd()
    if not (here / "eda.md").exists() and not (here / "eda_plan.md").exists():
        print(f"note: {here} has no eda.md; run this notebook from its own folder")
    return here


def load(path: Path) -> Any:
    """A saved JSON / JSONL / CSV / CSV.GZ file as Python data, or None (with a one-line note) when it is not here."""
    path = Path(path)
    if not path.exists():
        print(
            f"not on this machine: {path.name} (a git-ignored or vendor-derived input); skipped"
        )
        return None
    name = path.name
    if name.endswith(".csv.gz"):
        with gzip.open(path, "rt", encoding="utf-8", newline="") as f:
            return list(csv.DictReader(f))
    if name.endswith(".csv"):
        with open(path, encoding="utf-8", newline="") as f:
            return list(csv.DictReader(f))
    if name.endswith(".jsonl"):
        return [
            json.loads(line) for line in path.read_text().splitlines() if line.strip()
        ]
    return json.loads(path.read_text())


def _number(x: Any) -> Any:
    if isinstance(x, str):
        try:
            return float(x)
        except ValueError:
            return x
    return x


def frames(obj: Any, name: str = "", depth: int = 0) -> List[Tuple[str, Any]]:
    """Turn nested saved data into ``[(title, DataFrame)]``: a list of records is one table, a dict of numbers is a
    two-column table, a dict of dicts of numbers is a table with one row per key, anything deeper is split by key.
    """
    import pandas as pd

    out: List[Tuple[str, Any]] = []
    if isinstance(obj, list):
        if obj and all(isinstance(r, dict) for r in obj):
            df = pd.DataFrame(obj).apply(
                lambda c: c.map(_number) if c.dtype == object else c
            )
            out.append(
                (
                    name,
                    df.map(
                        lambda v: json.dumps(v) if isinstance(v, (dict, list)) else v
                    ),
                )
            )
        elif obj and all(not isinstance(r, (dict, list)) for r in obj):
            out.append((name, pd.DataFrame({"value": obj})))
        return out
    if not isinstance(obj, dict):
        return [(name, pd.DataFrame({"value": [obj]}))] if obj is not None else out
    scalars = {k: v for k, v in obj.items() if not isinstance(v, (dict, list))}
    if scalars:
        out.append((name, pd.DataFrame({"value": pd.Series(scalars)})))
    rest = {k: v for k, v in obj.items() if isinstance(v, (dict, list))}
    flat = {
        k: v
        for k, v in rest.items()
        if isinstance(v, dict)
        and v
        and all(not isinstance(x, (dict, list)) for x in v.values())
    }
    if len(flat) >= 2 and len(flat) == len(rest):
        out.append((name, pd.DataFrame(flat).T))
        return out
    series = {
        k: v
        for k, v in rest.items()
        if isinstance(v, list) and v and all(not isinstance(x, (dict, list)) for x in v)
    }
    if (
        len(series) >= 2
        and len({len(v) for v in series.values()}) == 1
        and len(series) == len(rest)
    ):
        out.append((name, pd.DataFrame(series)))
        return out
    for k, v in rest.items():
        if depth >= 3 or len(out) >= MAX_FRAMES:
            break
        out += frames(v, f"{name} / {k}" if name else str(k), depth + 1)
    return out[:MAX_FRAMES]


def _dates(df) -> Optional[Any]:
    import pandas as pd

    for col in [None, *df.columns[:2]]:
        cand = df.index if col is None else df[col]
        if (
            str(getattr(cand, "name", "")).lower()
            in ("date", "day", "month", "week", "time")
            or col is not None
            and str(col).lower() in ("date", "day", "month", "week", "time")
        ):
            try:
                d = pd.to_datetime(cand, errors="coerce")
            except (TypeError, ValueError):
                continue
            if d.notna().mean() > 0.9:
                return d
    if len(df.index) and str(df.index[0])[:2] in ("19", "20"):
        d = pd.to_datetime(df.index.astype(str), errors="coerce")
        if d.notna().mean() > 0.9:
            return d
    return None


def chart(df, title: str) -> None:
    """A line chart when the table runs over dates, a bar chart for a short table of numbers; nothing otherwise."""
    import plotly.graph_objects as go

    num = df.select_dtypes("number")
    if num.empty or len(df) < 3 or _drawn[0] >= MAX_CHARTS:
        return
    x = _dates(df)
    fig = go.Figure()
    if x is not None and len(df) >= 6:
        for c in list(num.columns)[:6]:
            fig.add_scatter(x=x, y=num[c], mode="lines", name=str(c))
    elif len(df) <= 40:
        for c in list(num.columns)[:4]:
            fig.add_bar(x=[str(i) for i in df.index], y=num[c], name=str(c))
    else:
        return
    fig.update_layout(
        title=title,
        height=340,
        margin=dict(l=40, r=20, t=50, b=40),
        template="plotly_white",
    )
    fig.show()
    _drawn[0] += 1


def show(frame_list: Iterable[Tuple[str, Any]], charts: bool = True) -> None:
    from IPython.display import HTML, display

    for title, df in frame_list:
        shown = df.head(MAX_ROWS)
        more = f" (first {MAX_ROWS} of {len(df)} rows)" if len(df) > MAX_ROWS else ""
        display(HTML(f"<b>{title or 'table'}</b>{more}"))
        display(shown)
        try:
            if charts:
                chart(df, title or "chart")
        except (
            Exception
        ) as exc:  # noqa: BLE001 — a chart that cannot be drawn must not stop the walkthrough
            print(f"(no chart: {type(exc).__name__})")


def _date_range(rows: List[Dict[str, Any]]) -> str:
    """First and last value of the first column that holds dates, or ''."""
    import re

    pat = re.compile(r"^\d{4}-\d\d(-\d\d)?")
    for col in rows[0] if rows else []:
        vals = [str(r[col]) for r in rows if r.get(col)]
        if vals and sum(bool(pat.match(v)) for v in vals) >= 0.9 * len(vals):
            return f"{min(vals)[:10]} 到 {max(vals)[:10]}（列 {col}）"
    return ""


def describe(path: Path) -> Tuple[int, Tuple[str, ...], str]:
    """Row count, column names and date range of a saved table (what ``withheld_meta.py`` stores)."""
    rows = load(Path(path)) or []
    return len(rows), tuple(rows[0]) if rows else (), _date_range(rows)


def withheld_summary(path: Path, rule: Any) -> None:
    """What the saved output of a withheld file says, from the stored description (the file need not be here): name, row
    count, columns, date range, and why there are no rows."""
    from knowledge.shared.eda import withheld

    print(f"{Path(path).name}：{rule.rows} 行")
    print("列：" + (", ".join(c or "(index)" for c in rule.columns) or "(没有列)"))
    print("日期范围：" + (rule.dates.replace("（列 ）", "（第一列）") or "没有日期列"))
    print(withheld.summary_line(rule))


def show_file(path: Path) -> None:
    """One saved data file as tables (and charts where it runs over dates). A file on the withheld list shows only its
    stored summary in the public build, and also when the file is not on this machine and stays on the owner's Mac
    (``withheld.py``); run on this Mac by a person, it shows the rows."""
    import os

    from knowledge.shared.eda import withheld

    rule = withheld.match(withheld.repo_relative(path))
    if rule and (
        os.environ.get(withheld.PUBLIC_BUILD) == "1"
        or (rule.local_only and not Path(path).exists())
    ):
        withheld_summary(path, rule)
        return
    obj = load(Path(path))
    if obj is None:
        return
    show(frames(obj, Path(path).name))


def results_table(folder: Path) -> None:
    """Section 2: one row per implication check, with its status and the sentence that would refute it."""
    import pandas as pd
    from IPython.display import display

    rows = load(folder / "eda_results.json")
    if not rows:
        return
    df = pd.DataFrame(
        [
            {
                k: r.get(k)
                for k in (
                    "check",
                    "link",
                    "tier",
                    "status",
                    "implication",
                    "refuted_if",
                    "post_hoc",
                )
            }
            for r in rows
        ]
    )
    display(df)
    for r in rows:
        nums = r.get("numbers")
        if nums:
            print(f"\n{r.get('check')}: numbers saved with the result")
            show(frames(nums, str(r.get("check"))), charts=False)


def looks_table(folder: Path) -> None:
    """Section 7: each counted predictive look as the ledger recorded it (a table; the question in full below it)."""
    import pandas as pd
    from IPython.display import display

    rows = load(folder / "p7_looks.json")
    if not rows:
        return
    cols = [
        "look_id",
        "sample",
        "research_clock",
        "n",
        "mean",
        "t",
        "p_value",
        "bh_adjusted_p",
        "recorded",
    ]
    df = pd.DataFrame([{c: r.get(c) for c in cols} for r in rows])
    display(df)
    for r in rows:
        print(f"{r.get('look_id')}: {r.get('question')}")


def image(path: Path) -> None:
    from IPython.display import Image, display

    path = Path(path)
    if path.exists():
        display(Image(filename=str(path)))
    else:
        print(f"not on this machine: {path.name}; skipped")
