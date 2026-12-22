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
import re
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

MAX_ROWS = 60
MAX_FRAMES = 40  # tables of one file; a file with more says so, and ``show_file(..., everything=True)`` shows them all
MAX_CHARTS = (
    10  # of each kind per notebook: the saved page stays small enough to keep in git
)
MAX_POINTS = 600  # per line
COLORS = ["#1f77b4", "#d95f02", "#1b9e77", "#7570b3", "#a6761d", "#666666"]
_drawn = {"line": 0, "bar": 0}


def start(folder: Optional[str] = None) -> Path:
    """The EDA folder (the notebook's own folder unless told), and charts saved as their data.

    JupyterLab draws such a chart at once. A chart saved as a script stays blank there until its cell is run, because
    JupyterLab runs no script of a notebook that was made elsewhere (G254). The home page draws it in ``outputs.serve``.
    """
    import plotly.io as pio

    pio.renderers.default = "plotly_mimetype"
    here = Path(folder) if folder else Path.cwd()
    # a market exploration has its cells and no eda.md (G260)
    if not any(
        (here / n).exists() for n in ("eda.md", "eda_plan.md", "explore_cells.py")
    ):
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
    """A CSV cell as a number where it is one; an empty cell is no value."""
    if isinstance(x, str):
        try:
            return float(x) if x.strip() else None
        except ValueError:
            return x
    return x


def _leaves(obj: Any, at: str = "") -> List[Tuple[str, Any]]:
    """``[(place in the file, value)]`` of every single value."""
    if isinstance(obj, dict):
        inside = [(f"{at} / {k}" if at else str(k), v) for k, v in obj.items()]
    elif isinstance(obj, list):
        inside = [(f"{at}[{i}]", v) for i, v in enumerate(obj)]
    else:
        return [(at, obj)]
    return [leaf for k, v in inside for leaf in _leaves(v, k)]


def frames(obj: Any, name: str = "", depth: int = 0) -> List[Tuple[str, Any]]:
    """Turn nested saved data into ``[(title, DataFrame)]``: a list of records is one table, a dict of numbers is a
    two-column table, a dict of dicts of numbers is a table with one row per key, anything deeper is split by key.
    What fits none of these is one table of place and value, so no value of the file is left out (G254).
    """
    import pandas as pd

    def places(o: Any) -> List[Tuple[str, Any]]:
        found = _leaves(o)
        return (
            [(name, pd.DataFrame(found, columns=["place", "value"]))] if found else []
        )

    out: List[Tuple[str, Any]] = []
    if isinstance(obj, list):
        if obj and all(isinstance(r, dict) for r in obj):
            df = pd.DataFrame(obj).apply(
                lambda c: c if pd.api.types.is_numeric_dtype(c) else c.map(_number)
            )  # not "dtype == object": pandas 3 reads text as its own type, and no CSV got a chart (G254)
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
        else:
            out += places(obj)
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
    if depth >= 3:
        return out + places(rest)
    for k, v in rest.items():
        out += frames(v, f"{name} / {k}" if name else str(k), depth + 1)
    return out


_DAY = re.compile(r"^\d{4}-\d\d(-\d\d)?")


def _dates(df) -> Optional[Any]:
    """The table's dates: the index or one of the first two columns, whatever its name, or None. Years count as dates."""
    import pandas as pd

    for cand in [df.index, *(df[c] for c in df.columns[:2])]:
        name = str(getattr(cand, "name", "")).lower()
        text = pd.Series([str(v) for v in cand])
        if not len(text) or not (
            text.str.match(_DAY).mean() > 0.9
            or name in ("date", "day", "month", "week", "time")
            or cand is df.index
            and text.str.match(r"^(19|20)\d\d").all()
        ):
            continue
        d = pd.to_datetime(text, errors="coerce", format="mixed")
        if d.notna().mean() > 0.9:
            return d
    return None


def _daily_changes(y) -> bool:
    """Daily returns, as against a level or a weight: small, of both signs, and today says little about tomorrow. Days out
    of the market (zeros) do not count."""
    y = y.dropna()
    z = y[y != 0]
    return bool(
        len(z) >= 250
        and (z > 0).mean() > 0.3
        and (z < 0).mean() > 0.3
        and z.abs().median() < 0.03
        and abs(y.autocorr()) < 0.3
    )


def chart(df, title: str) -> None:
    """A line chart when the table runs over dates, a bar chart for a short table of numbers; nothing otherwise.

    A long table is drawn on ``MAX_POINTS`` evenly spaced dates, so the saved notebook stays small. Daily returns are
    added up first (as a daily line they are only noise), and the title says so."""
    import plotly.graph_objects as go

    num = df.select_dtypes("number")
    if num.empty or len(df) < 3:
        return
    x = _dates(df)
    if x is not None and x.dropna().duplicated().any():
        return  # several rows a day (one per ticker or book): one line through them would mean nothing
    kind = "line" if x is not None and len(df) >= 6 else "bar"
    if (
        _drawn[kind] >= MAX_CHARTS
    ):  # counted apart: small tables never use up the curves
        return
    fig = go.Figure()
    if kind == "line":
        every = num.shape[1]
        returns = [c for c in num.columns if _daily_changes(num[c])]
        if 2 * len(returns) >= every:  # one kind per chart, the one most columns are
            num = num[returns].fillna(0.0).cumsum()
            title += "：每日收益逐日相加（不复利）"
        else:
            num = num.drop(columns=returns)
        num = num[list(num.columns)[:6]]
        if num.shape[1] < every:
            title += f"（画了 {every} 列里的 {num.shape[1]} 列）"
        if len(num) > MAX_POINTS:
            keep = sorted(
                {
                    round(i * (len(num) - 1) / (MAX_POINTS - 1))
                    for i in range(MAX_POINTS)
                }
            )
            num, x = num.iloc[keep], x.iloc[keep]
        for c in num.columns:
            fig.add_scatter(x=x, y=num[c].round(5), mode="lines", name=str(c))
    elif len(df) <= 40:
        for c in list(num.columns)[:4]:
            fig.add_bar(x=[str(i) for i in df.index], y=num[c], name=str(c))
    else:
        return
    axis = dict(gridcolor="#e6e6e6", zerolinecolor="#9a9a9a")
    fig.update_layout(
        title=title,
        height=340,
        margin=dict(l=50, r=20, t=50, b=40),
        template="none",  # a named template is written out in full with every chart, 7 KB each
        colorway=COLORS,
        xaxis=axis,
        yaxis=axis,
    )
    fig.show()
    _drawn[kind] += 1


def show(
    frame_list: Iterable[Tuple[str, Any]],
    charts: bool = True,
    everything: bool = False,
) -> None:
    import pandas as pd
    from IPython.display import HTML, display

    for title, df in frame_list:
        shown = df if everything else df.head(MAX_ROWS)
        more = (
            f" (first {len(shown)} of {len(df)} rows)" if len(shown) < len(df) else ""
        )
        display(HTML(f"<b>{title or 'table'}</b>{more}"))
        with pd.option_context("display.max_columns", None, "display.max_rows", None):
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
    for col in rows[0] if rows else []:
        vals = [str(r[col]) for r in rows if r.get(col)]
        if vals and sum(bool(_DAY.match(v)) for v in vals) >= 0.9 * len(vals):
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


def show_file(path: Path, everything: bool = False) -> None:
    """One saved data file as tables (and charts where it runs over dates). A file on the withheld list shows only its
    stored summary in the public build, and also when the file is not on this machine and stays on the owner's Mac
    (``withheld.py``); run on this Mac by a person, it shows the rows. ``everything``: no limit on tables and rows.
    """
    import os

    from knowledge.shared.eda import withheld

    rule = withheld.rule_for(Path(path).resolve())
    if rule and (
        os.environ.get(withheld.PUBLIC_BUILD) == "1"
        or (rule.local_only and not Path(path).exists())
    ):
        withheld_summary(path, rule)
        return
    obj = load(Path(path))
    if obj is None:
        return
    found = frames(obj, Path(path).name)
    log = Path(path).name == "sandbox_log.jsonl"  # what was run, in words: no curve
    show(
        found if everything else found[:MAX_FRAMES],
        charts=not log,
        everything=everything,
    )
    if len(found) > MAX_FRAMES and not everything:
        print(
            f"{MAX_FRAMES} of the {len(found)} tables in this file. All of them: "
            f"W.show_file(HERE / '...', everything=True)"
        )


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
