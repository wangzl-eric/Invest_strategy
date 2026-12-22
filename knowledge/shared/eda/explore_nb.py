"""What an exploration notebook's own cells use: two readers of the lake, one table, a few charts (G257, 2026-12-22).

A study folder may hold ``explore_cells.py``: its exploration as a script in cells (``# %%``). ``eda notebook`` puts those
cells at the top of the study's notebook, run and with their outputs (``notebook.py``). The pandas that makes the numbers
stays in the cells, where the reader can change it; what is here only draws, or reads one series.

Description only: nothing here runs a counted look, writes the ledger, or draws a made-up number. The two readers stop at
the exploratory cutoff and refuse a date before 1993, where part of the lake is kept for a last check
(``knowledge/studies/RESERVATIONS.yaml``).

One reading rule for every chart: a module keeps its colour and its name in all of them (``names``).
"""

from __future__ import annotations

import math
import re
from typing import Dict, Iterable, List, Mapping, Optional, Sequence, Tuple

import numpy as np
import pandas as pd

FIRST = "1993-01-01"  # before it, part of the lake is reserved
SLOTS = [
    "#257de0",
    "#f47230",
    "#00b894",
    "#f2a600",
    "#ee7fac",
    "#008a17",
    "#6a4ce2",
    "#ec4647",
]  # checked for colour blindness, in this order
STEPS = ["#1f3f77", "#6f97d8", "#c5d5f0"]  # one hue, dark to light: ordered cases
INK, SOFT, GRID, GREY = "#2b2b2b", "#6b6b6b", "#ececec", "#8a8a8a"
SHADE = "rgba(120,120,120,0.16)"  # NBER recessions
FONT = "-apple-system, 'PingFang SC', 'Microsoft YaHei', sans-serif"
_names: Dict[str, str] = {}
_colors: Dict[str, str] = {}


# ------------------------------------------------------------------------------------------------- names and tables
def names(labels: Mapping[str, str], colors: Mapping[str, str] = {}) -> None:
    """The reader's name of every column, in a fixed order: the order gives the colour, in every chart after this.
    Beyond the eighth a column is grey; ``colors`` sets one by hand, as dark ink for a book beside its modules.
    """
    _names.clear()
    _colors.clear()
    for i, (code, label) in enumerate(labels.items()):
        _names[code] = label
        _colors[code] = SLOTS[i] if i < len(SLOTS) else GREY
    _colors.update(colors)


def name(code) -> str:
    return _names.get(code, str(code))


def _num(v: float, digits: int) -> str:
    """``-0.004`` at two decimals is 0.00, not -0.00."""
    text = f"{v:,.{digits}f}"
    return text[1:] if text.startswith("-") and not text.strip("-0.,") else text


def _two_lines(label: str) -> str:
    """A long name under a bar, on two lines instead of tilted and cut off."""
    label = re.sub(r"^(M-\d{3}) ", r"\1<br>", label)
    return re.sub(r"(?<=.)（", "<br>（", label)


def table(df: pd.DataFrame, digits=1, caption: str = "") -> None:
    """The table with the reader's names. ``digits``: decimals, one number for all or ``{column: decimals}``."""
    from IPython.display import HTML, display

    def cell(v, d: int) -> str:
        if isinstance(v, (int, np.integer)) and not isinstance(v, bool):
            return f"{v:,}"
        if isinstance(v, (float, np.floating)):
            return "" if math.isnan(v) else _num(v, d)
        if isinstance(v, (pd.Timestamp, pd.Period)):
            return str(v)[:10]
        return "" if v is None or v is pd.NaT else str(v)

    show = pd.DataFrame(index=[cell(name(i), 0) for i in df.index])
    for c in df.columns:
        d = digits.get(c, 1) if isinstance(digits, dict) else digits
        show[name(c)] = [cell(v, d) for v in df[c]]
    if caption:
        display(HTML(f"<b>{caption}</b>"))
    with pd.option_context(
        "display.max_rows",
        None,
        "display.max_columns",
        None,
        "display.max_colwidth",
        None,
    ):
        display(show)


# ------------------------------------------------------------------------------------------------- readers
def _when(end: Optional[str]) -> pd.Timestamp:
    from knowledge.shared.eda import data as D

    return D.check_clock(end or D.train_end())


def fred(series: str, start: str = FIRST, end: Optional[str] = None) -> pd.Series:
    """One FRED series on its own dates (the day or month it is ABOUT), for description.

    A strategy must not read it this way: a month's CPI is out in the middle of the next month. For a signal use
    ``data.load_fred``, which moves every value to the day it was known."""
    from core.paths import shared_path

    if pd.Timestamp(start) < pd.Timestamp(FIRST):
        raise ValueError(
            f"fred({series!r}): 1993 年以前有一部分数据留给最后的检验（RESERVATIONS.yaml），这里从 {FIRST} 起读"
        )
    last = _when(end)  # refuses a later date before the file is opened
    path = shared_path(
        "data_lake/clean/fred/macro/global/native", f"series_id={series}"
    )
    df = pd.read_parquet(path / "part-000.parquet")
    s = pd.Series(
        df["value"].astype(float).to_numpy(), index=pd.to_datetime(df["date"])
    ).sort_index()
    return s.loc[start:last].dropna().rename(series)


def monthly(s: pd.Series) -> pd.Series:
    """The last value of each calendar month."""
    return s.groupby(s.index.to_period("M")).last()


def etf_returns(
    tickers: Sequence[str], start: str = FIRST, end: Optional[str] = None
) -> pd.DataFrame:
    """Daily total returns of ETFs, date by ticker."""
    from knowledge.shared.eda import data as D

    got = D.load_etf_panel(list(tickers), start=max(start, FIRST), clock=_when(end))
    return got["ret"].loc[start:]


# ------------------------------------------------------------------------------------------------- charts
def _style(fig, title: str, height: int, unit: str = "", legend: bool = True):
    fig.update_layout(
        title=dict(
            text=f"<b>{title}</b>",
            x=0,
            xref="paper",
            xanchor="left",
            y=1,
            yref="container",
            yanchor="top",
            pad=dict(t=12),
            font=dict(size=15, color=INK),
        ),
        template="none",
        height=height,
        margin=dict(l=62, r=18, t=84 if legend else 58, b=44),
        font=dict(family=FONT, size=12, color=SOFT),
        paper_bgcolor="#ffffff",
        plot_bgcolor="#ffffff",
        showlegend=legend,
        legend=dict(orientation="h", x=0, y=1.0, yanchor="bottom", font=dict(size=12)),
        hoverlabel=dict(font=dict(family=FONT, size=12)),
    )
    fig.update_xaxes(gridcolor=GRID, zeroline=False, linecolor="#cfcfcf")
    fig.update_yaxes(
        gridcolor=GRID, zerolinecolor="#a8a8a8", zerolinewidth=1, linecolor="#cfcfcf"
    )
    if unit:
        first = (
            {"col": 1} if fig._has_subplots() else {}
        )  # in a grid, the left column only
        fig.update_yaxes(title=dict(text=unit, font=dict(size=12)), **first)
    return fig


def _show(fig) -> None:
    fig.show(config={"displaylogo": False, "responsive": True})


def _recessions(fig, first, last, **where) -> None:
    from knowledge.shared.eda import explore as X

    for _, c in X.nber_cycles().iterrows():
        a, b = c["peak"].to_timestamp(how="end"), c["trough"].to_timestamp(how="end")
        if b >= first and a <= last:
            fig.add_vrect(
                x0=max(a, first),
                x1=min(b, last),
                fillcolor=SHADE,
                line_width=0,
                layer="below",
                **where,
            )


def thin(df: pd.DataFrame, points: int = 700) -> pd.DataFrame:
    """At most ``points`` evenly spaced rows (the last one kept): the picture is the same and the file stays small."""
    if len(df) <= points:
        return df
    keep = np.unique(np.linspace(0, len(df) - 1, points).round().astype(int))
    return df.iloc[keep]


def lines(
    df: pd.DataFrame, title: str, unit: str = "", height: int = 380, digits: int = 2
) -> None:
    """Lines over dates, recessions shaded."""
    import plotly.graph_objects as go

    d = thin(df)
    fig = go.Figure()
    for i, c in enumerate(d.columns):
        fig.add_scatter(
            x=d.index,
            y=d[c].round(digits + 2),
            mode="lines",
            name=name(c),
            line=dict(width=2, color=_colors.get(c, SLOTS[i % len(SLOTS)])),
            hovertemplate=f"%{{y:.{digits}f}}",
        )
    _style(fig, title, height, unit, legend=len(d.columns) > 1)
    fig.update_layout(hovermode="x unified")
    _recessions(fig, d.index[0], d.index[-1])
    _show(fig)


def panels(
    df: pd.DataFrame, title: str, unit: str = "", columns: int = 3, digits: int = 1
) -> None:
    """One small chart per column on a common scale, recessions shaded."""
    from plotly.subplots import make_subplots

    d = thin(df, 420)
    rows = math.ceil(d.shape[1] / columns)
    fig = make_subplots(
        rows,
        columns,
        subplot_titles=[name(c) for c in d.columns],
        shared_yaxes=True,
        shared_xaxes=True,
        horizontal_spacing=0.03,
        vertical_spacing=0.12,
    )
    for i, c in enumerate(d.columns):
        at = dict(row=i // columns + 1, col=i % columns + 1)
        fig.add_scatter(
            x=d.index,
            y=d[c].round(digits + 2),
            mode="lines",
            name=name(c),
            line=dict(width=1.6, color=_colors.get(c, SLOTS[0])),
            hovertemplate=f"%{{x|%Y-%m-%d}}：%{{y:.{digits}f}}<extra></extra>",
            **at,
        )
        _recessions(fig, d.index[0], d.index[-1], **at)
    _style(fig, title, 200 * rows + 90, unit, legend=False)
    fig.update_annotations(font=dict(size=13, color=INK))
    fig.update_layout(margin=dict(t=80))
    _show(fig)


def histograms(
    df: pd.DataFrame,
    title: str,
    width: float = 0.5,
    span: float = 12,
    columns: int = 4,
) -> None:
    """Days by the size of their return in standard deviations, on a log scale, against what a normal curve expects.

    On a log scale the normal curve is a hill that falls off a cliff at about 4; whatever sticks out beyond is the fat
    tail. A return beyond ``span`` is counted in the last bar."""
    from plotly.subplots import make_subplots

    edges = np.arange(-span, span + width / 2, width)
    mid = (edges[:-1] + edges[1:]) / 2
    cdf = np.array([0.5 * (1 + math.erf(e / math.sqrt(2))) for e in edges])
    rows = math.ceil(df.shape[1] / columns)
    fig = make_subplots(
        rows,
        columns,
        subplot_titles=[f"{name(c)}（超额峰度 {df[c].kurt():.1f}）" for c in df.columns],
        shared_yaxes=True,
        shared_xaxes=True,
        horizontal_spacing=0.03,
        vertical_spacing=0.14,
    )
    for i, c in enumerate(df.columns):
        at = dict(row=i // columns + 1, col=i % columns + 1)
        x = df[c].dropna()
        z = ((x - x.mean()) / x.std()).clip(-span + 1e-9, span - 1e-9)
        seen, _ = np.histogram(z, bins=edges)
        fig.add_bar(
            x=mid,
            y=[v if v else None for v in seen.tolist()],
            marker_color=_colors.get(c, SLOTS[0]),
            name=name(c),
            showlegend=False,
            hovertemplate="%{x:.2f} 个标准差附近：%{y} 天<extra></extra>",
            **at,
        )
        want = len(x) * np.diff(cdf)
        fig.add_scatter(
            x=mid,
            y=[round(float(v), 4) if v > 0.3 else None for v in want],
            mode="lines",
            line=dict(color=INK, width=1.6),
            name="正态分布应该有的天数",
            showlegend=i == 0,
            hoverinfo="skip",
            **at,
        )
    _style(fig, title, 215 * rows + 100, "天数（对数刻度）")
    fig.update_yaxes(
        type="log",
        range=[-0.35, math.log10(len(df) / 3)],
        tickvals=[1, 10, 100, 1000],
        ticktext=["1", "10", "100", "1000"],
    )
    fig.update_annotations(font=dict(size=12, color=INK))
    fig.update_layout(bargap=0.08, legend=dict(y=1.07), margin=dict(t=100))
    _show(fig)


def bars(
    df: pd.DataFrame,
    title: str,
    unit: str = "",
    digits: int = 1,
    height: int = 360,
    labels: bool = True,
) -> None:
    """Groups of bars: one group per row, one shade per column (ordered cases, one hue from dark to light)."""
    import plotly.graph_objects as go

    fig = go.Figure()
    shades = STEPS if df.shape[1] > 1 else [SLOTS[0]]
    for i, c in enumerate(df.columns):
        fig.add_bar(
            x=[name(r) for r in df.index],
            y=df[c].round(digits + 2),
            name=name(c),
            marker_color=shades[i % len(shades)],
            text=["" if v != v else _num(v, digits) for v in df[c]] if labels else None,
            textposition="outside",
            textfont=dict(size=11, color=SOFT),
            cliponaxis=False,
            hovertemplate=f"%{{x}}：%{{y:.{digits}f}}",
        )
    _style(fig, title, height, unit, legend=df.shape[1] > 1)
    fig.update_layout(barmode="group", bargap=0.3, bargroupgap=0.06)
    at = [name(r) for r in df.index]
    fig.update_xaxes(tickvals=at, ticktext=[_two_lines(x) for x in at], tickangle=0)
    _show(fig)


def stack(
    df: pd.DataFrame, title: str, unit: str = "", digits: int = 1, height: int = 400
) -> None:
    """Stacked bars, one bar per row; the parts keep their own colour and add up to the dark mark."""
    import plotly.graph_objects as go

    x = [str(i)[:10] for i in df.index]
    fig = go.Figure()
    for c in df.columns:
        fig.add_bar(
            x=x,
            y=df[c].round(digits + 2),
            name=name(c),
            marker=dict(
                color=_colors.get(c, GREY),
                line=dict(color="#ffffff", width=1.5),
            ),
            hovertemplate=f"%{{y:.{digits}f}}",
        )
    fig.add_scatter(
        x=x,
        y=df.sum(axis=1).round(digits + 2),
        mode="markers",
        name="合计",
        marker=dict(
            symbol="diamond", size=10, color=INK, line=dict(color="#ffffff", width=2)
        ),
        hovertemplate=f"%{{y:.{digits}f}}",
    )
    _style(fig, title, height, unit)
    fig.update_layout(barmode="relative", bargap=0.35, hovermode="x unified")
    fig.update_xaxes(type="category")
    _show(fig)


def heat(
    frames: pd.DataFrame | List[Tuple[str, pd.DataFrame]],
    title: str,
    digits: int = 1,
    limit: Optional[float] = None,
    height: Optional[int] = None,
) -> None:
    """A table coloured by its values: blue above zero, red below, grey at zero, the number in every cell. Several tables
    stand side by side on one scale."""
    from plotly.subplots import make_subplots

    many = frames if isinstance(frames, list) else [("", frames)]
    top = limit or max(float(np.nanmax(np.abs(f.to_numpy(float)))) for _, f in many)
    fig = make_subplots(
        1,
        len(many),
        subplot_titles=[t for t, _ in many] if len(many) > 1 else None,
        horizontal_spacing=0.12 if len(many) > 1 else 0.02,
    )
    for i, (_, f) in enumerate(many):
        fig.add_heatmap(
            z=f.to_numpy(float).round(digits + 2),
            x=[name(c) for c in f.columns],
            y=[name(r) for r in f.index],
            text=[
                ["" if v != v else _num(v, digits) for v in row]
                for row in f.to_numpy(float)
            ],
            texttemplate="%{text}",
            textfont=dict(size=12),
            zmin=-top,
            zmax=top,
            colorscale=[
                [0, "#c8323a"],
                [0.25, "#f0a3a0"],
                [0.5, "#efefef"],
                [0.75, "#9cc0ee"],
                [1, "#1f66c1"],
            ],
            showscale=False,
            xgap=2,
            ygap=2,
            hovertemplate="%{y} · %{x}：%{text}<extra></extra>",
            row=1,
            col=i + 1,
        )
    rows = max(len(f) for _, f in many)
    _style(fig, title, height or 34 * rows + 130, legend=False)
    fig.update_xaxes(side="bottom", showgrid=False)
    fig.update_yaxes(autorange="reversed", showgrid=False, type="category")
    fig.update_annotations(font=dict(size=13, color=INK))
    fig.update_layout(margin=dict(l=110, t=84 if len(many) > 1 else 58))
    _show(fig)


__all__: Iterable[str] = [
    "bars",
    "etf_returns",
    "fred",
    "heat",
    "histograms",
    "lines",
    "monthly",
    "name",
    "names",
    "panels",
    "stack",
    "table",
    "thin",
]
