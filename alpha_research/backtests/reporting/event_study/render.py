"""Two renderings of a :class:`.panels.Study` (G116): an interactive page, and pictures for an email body.

Both draw the same lines in the owner's format (2026-12-12): a calendar axis, a dot only on a trading day,
closed days blank behind a white band with a grey label, the line broken across them, a weekly series as dots.
"""

from __future__ import annotations

import base64
import gzip
import html
import json
import textwrap
from pathlib import Path
from typing import Dict, Iterator, List, Sequence, Tuple

import matplotlib
import numpy as np
import pandas as pd
import plotly.graph_objects as go
from matplotlib import font_manager
from matplotlib.figure import Figure
from plotly.offline import get_plotlyjs

from .panels import SHADES, Panel, Section, Study, missing

STATIC = Path(__file__).parent / "static"
DISCOVERY = (
    "An episode is discovery data. A change it suggests is a hypothesis: write its mechanism on a card, test it "
    "on the other episodes, and count a trial if it changes a spec."
)
HOW = (
    "Drag across a chart to zoom every chart to those days; double-click to go back. Hover for the values of a "
    "day. Click a name above a chart to hide or show its line."
)
PLOT, WIDE_PLOT = 300, 430  # px, with the axes
BELOW, ABOVE = 78, 40  # px around the plot: date labels, names
LABEL, LETTER = 13.0, 6.3  # px: height of an end label, width of a letter
PADDED = (
    1.1  # both libraries leave 5% of the data's span free at each end of the y axis
)
EVERY_DAY = 62  # date labels of a picture: every day up to this many, else as many Mondays at most
#: matplotlib takes a letter the first one lacks from the next: phase labels may be in Chinese
FONTS = ["DejaVu Sans", "Arial Unicode MS", "Noto Sans CJK SC"]


def spread(values: Sequence[float], gap: float) -> List[float]:
    """The end labels' heights, moved as little as possible until neighbours stand ``gap`` apart."""
    order = np.argsort(values, kind="stable")
    blocks: List[Tuple[float, int]] = []  # (mean of value - rank * gap, size)
    for rank, at in enumerate(order):
        mean, size = values[at] - rank * gap, 1
        while blocks and blocks[-1][0] > mean:
            before, n = blocks.pop()
            mean, size = (before * n + mean * size) / (n + size), n + size
        blocks.append((mean, size))
    flat = [mean for mean, size in blocks for _ in range(size)]
    out = np.empty(len(order))
    out[order] = [m + rank * gap for rank, m in enumerate(flat)]
    return out.tolist()


def _ends(panel: Panel, plot_px: float) -> Iterator[Tuple]:
    """(line, its last day, label height in data units, label text) for every line of a panel."""
    if not panel.lines:
        return
    last = [line.values.last_valid_index() for line in panel.lines]
    values = [line.values[d] for line, d in zip(panel.lines, last)]
    everything = pd.concat([line.values for line in panel.lines])
    span = (everything.max() - everything.min()) or 1.0
    heights = spread(values, span * PADDED * LABEL / plot_px)
    for line, d, value, height in zip(panel.lines, last, values, heights):
        number = f"{value:,.{panel.digits}f}".replace("-", "−")
        yield line, d, height, f"{line.label} {number}{panel.suffix}"


def _closed_bands(study: Study) -> Iterator[Tuple[pd.Timestamp, pd.Timestamp]]:
    """First and last day of every run of closed days."""
    closed = study.window.closed.to_series()
    for _, run in closed.groupby((closed.diff() != pd.Timedelta(days=1)).cumsum()):
        yield run.iloc[0], run.iloc[-1]


# ---------------------------------------------------------------------------
# Interactive page
# ---------------------------------------------------------------------------


def _iso(ts: pd.Timestamp, half_days: int = 0) -> str:
    return f"{ts + pd.Timedelta(hours=12 * half_days):%Y-%m-%d %H:%M}"


def figure(panel: Panel, study: Study, height: int = PLOT) -> go.Figure:
    """One panel as a Plotly figure. Each line's end label is a trace of its own, so it hides with the line."""
    days = study.window.calendar
    x = [f"{d:%Y-%m-%d}" for d in days]
    fig = go.Figure()
    for line in panel.lines:
        fig.add_trace(
            go.Scatter(
                x=x,
                y=[None if pd.isna(v) else float(v) for v in line.values],
                name=line.label,
                legendgroup=line.label,
                mode="lines+markers" if line.joined else "markers",
                connectgaps=False,
                line=dict(color=line.color, width=2),
                marker=dict(color=line.color, size=6 if line.joined else 9),
            )
        )
    widest = 0
    for line, last, at, text in _ends(panel, height - BELOW - ABOVE):
        widest = max(widest, len(text))
        fig.add_trace(
            go.Scatter(
                x=[f"{last:%Y-%m-%d}"],
                y=[at],
                text=[
                    f"\u00a0\u00a0{text}"
                ],  # SVG would drop an ordinary leading space
                mode="text",
                textposition="middle right",
                textfont=dict(color=line.color, size=11),
                legendgroup=line.label,
                showlegend=False,
                hoverinfo="skip",
                cliponaxis=False,
                meta="label",
            )
        )
    names = ABOVE + (18 if len(panel.lines) > 4 else 0)  # px: a second row of names
    dates = max(BELOW, 6 * max(map(len, study.window.labels())))  # px: with a year
    band = dict(type="rect", yref="paper", y0=0, y1=1, line_width=0, layer="below")
    shapes = [
        dict(band, x0=_iso(p.start), x1=_iso(p.end), fillcolor=SHADES[p.shade])
        for p in study.phases
    ] + [
        dict(band, x0=_iso(a, -1), x1=_iso(b, 1), fillcolor="#ffffff")
        for a, b in _closed_bands(study)
    ]
    dotted = dict(type="line", yref="paper", y0=0, y1=1, layer="below")
    shapes += [
        dict(dotted, x0=_iso(m.at), x1=_iso(m.at), line=dict(color="#666", dash="dot"))
        for m in study.marks
    ]
    fig.update_layout(
        template="none",
        height=height + names - ABOVE + dates - BELOW,
        margin=dict(l=62, r=int(widest * LETTER) + 14, t=names, b=dates),
        font=dict(
            family='system-ui,-apple-system,"PingFang SC",sans-serif',
            size=12,
            color="#374151",
        ),
        hovermode="x unified",
        hoverlabel_namelength=-1,
        showlegend=len(panel.lines) > 1,
        legend=dict(orientation="h", x=0, y=1.0, yanchor="bottom", font_size=11),
        shapes=shapes,
        annotations=[
            dict(
                x=_iso(m.at),
                y=1,
                yref="paper",
                xanchor="left",
                yanchor="top",
                text=html.escape(m.label),
                showarrow=False,
                font=dict(size=10, color="#666"),
                bgcolor="rgba(255,255,255,0.7)",
            )
            for m in study.marks
        ],
        xaxis=dict(
            type="date",
            range=[_iso(days[0], -1), _iso(days[-1], 1)],
            tickangle=-90,
            tickfont_size=9,
            showgrid=False,
            hoverformat="%a %-d %b %Y",
            linecolor="#9ca3af",
            ticks="outside",
        ),
        yaxis=dict(
            title=dict(text=panel.unit, font_size=10),
            fixedrange=True,
            gridcolor="#e7e7e7",
            zeroline=False,
            hoverformat=f",.{panel.digits}f",
            ticksuffix=panel.suffix,
        ),
    )
    return fig


def _rows(frame: pd.DataFrame, digits: int = 2) -> str:
    """An HTML table: text to the left, numbers with a true minus sign, blanks blank."""

    def cell(value) -> str:
        if isinstance(value, str):
            return f"<td>{html.escape(value)}</td>"
        text = "" if pd.isna(value) else f"{value:,.{digits}f}".replace("-", "−")
        return f'<td class="n">{text}</td>'

    head = "".join(f"<th>{html.escape(str(c))}</th>" for c in frame.columns)
    body = "".join(
        f"<tr>{''.join(cell(v) for v in row)}</tr>"
        for row in frame.itertuples(index=False)
    )
    return f'<div class="scroll"><table><tr>{head}</tr>{body}</table></div>'


def page(study: Study) -> str:
    """The whole episode on one self-contained page: no network, charts in reading order."""
    figures: List[str] = []
    body: List[str] = []
    for number, section in enumerate(study.sections, 1):
        alone = len(section.panels) == 1
        body.append(
            f"<h2>{number}. {html.escape(section.title)}</h2>"
            f'<p class="reads">{html.escape(section.reads)}</p>'
            f'<div class="{"one" if alone else "grid"}">'
        )
        for panel in section.panels:
            body.append(f"<figure><figcaption>{html.escape(panel.title)}</figcaption>")
            if panel.lines:
                body.append('<div class="plot"></div>')
                figures.append(
                    figure(panel, study, WIDE_PLOT if alone else PLOT).to_json()
                )
            else:
                body.append(f'<p class="gap">{html.escape(panel.note)}</p>')
            body.append("</figure>")
        body.append("</div>")
        if section.table is not None:
            body.append(_rows(section.table))
        said = [*section.notes, missing(section, study.window)]
        body.append(f'<p class="notes">{html.escape(" ".join(said))}</p>')
    window = study.window
    closed = set(window.closed)
    days = [
        [f"{d:%Y-%m-%d}", label, int(d in closed), d.weekday()]
        for d, label in zip(window.calendar, window.labels())
    ]
    title = f"Event study: {study.book.name}, {window.span()}"
    about = (
        f"<p><b>The book, in its manifest's words.</b> {html.escape(study.book.about)}</p>"
        if study.book.about
        else ""
    )
    packed = base64.b64encode(gzip.compress(get_plotlyjs().encode(), 9, mtime=0))
    data = f"[{','.join(figures)}]".replace("</", "<\\/")
    return (
        '<!doctype html><html lang="en"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        f"<title>{html.escape(title)}</title>"
        f"<style>{(STATIC / 'page.css').read_text(encoding='utf-8')}</style></head><body><main>"
        f"<h1>{html.escape(title)}</h1>"
        f'<p class="count">{html.escape(window.headline())}</p>'
        f"<p>{html.escape(study.key())}</p>"
        f"{_rows(pd.DataFrame(study.provenance()))}"
        f"<p><b>Assumptions.</b> {html.escape(study.assumptions())}</p>{about}"
        f'<p class="guard">{html.escape(DISCOVERY)}</p><p class="reads">{html.escape(HOW)}</p>'
        f'{"".join(body)}<footer>{html.escape(study.origin(study.sections))}</footer></main>'
        f'<script>const FIGURES={data};const DAYS={json.dumps(days)};const PLOTLY="{packed.decode()}";'
        f"{(STATIC / 'page.js').read_text(encoding='utf-8')}</script></body></html>\n"
    )


# ---------------------------------------------------------------------------
# Pictures
# ---------------------------------------------------------------------------


def _draw(ax, panel: Panel, study: Study, plot_px: float) -> None:
    ax.set_title("\n".join(textwrap.wrap(panel.title, 88)), loc="left", fontsize=10.5)
    ax.spines[["top", "right"]].set_visible(False)
    if not panel.lines:
        note = "\n".join(textwrap.wrap(panel.note, 62))
        ax.text(0.5, 0.5, note, transform=ax.transAxes, ha="center", va="center")
        ax.set_yticks([])
        return
    at = {d: i for i, d in enumerate(study.window.calendar)}
    for p in study.phases:
        ax.axvspan(at[p.start], at[p.end], color=SHADES[p.shade], zorder=0)
    for a, b in _closed_bands(study):
        ax.axvspan(at[a] - 0.5, at[b] + 0.5, color="white", zorder=1)
    for m in study.marks:
        ax.axvline(at[m.at], color="#666", ls=":", lw=1, zorder=2)
    ax.set_ylabel(panel.unit, fontsize=8.5)
    ax.grid(axis="y", color="#e6e6e6", lw=0.6)
    for line in panel.lines:
        ax.plot(
            range(len(at)),
            line.values.to_numpy(dtype=float),
            color=line.color,
            lw=1.6 if line.joined else 0,
            marker="o",
            ms=3.2 if line.joined else 5,
            zorder=3,
        )
    for line, last, height, text in _ends(panel, plot_px):
        ax.annotate(
            text,
            (at[last], height),
            xytext=(6, 0),
            textcoords="offset points",
            va="center",
            color=line.color,
            fontsize=8.5,
            annotation_clip=False,
        )


def picture(study: Study, section: Section) -> Figure:
    """One panel set as a static picture that carries its own title, notes and footer."""
    window = study.window
    m, closed = len(window.calendar), set(window.closed)
    columns = min(2, len(section.panels))
    rows = -(-len(section.panels) // columns)
    width = min(26.0, max(14.0, 0.36 * m + 1))
    tall = 3.5 if columns == 2 else 5.2  # inches per row
    said = [
        section.reads,
        *section.notes,
        missing(section, window),
        study.assumptions(),
        study.origin([section]),
    ]
    foot = textwrap.wrap(" ".join(said), int(width * 12.5))
    head = textwrap.wrap(window.headline(), int(width * 11.5))
    head += textwrap.wrap(study.key(), int(width * 11.5))
    top, bottom = 0.2 * len(head) + 0.5, 0.17 * len(foot) + 0.95
    height = rows * tall + top + bottom
    have = {f.name for f in font_manager.fontManager.ttflist}
    with matplotlib.rc_context({"font.family": [f for f in FONTS if f in have]}):
        fig = Figure(figsize=(width, height), dpi=125)
        axes = fig.subplots(rows, columns, squeeze=False, sharex=True).ravel()
        gap = 0.62  # inches between rows, for the next row's title
        each = width / columns
        longest = max(
            (len(text) for p in section.panels for *_, text in _ends(p, 200)), default=0
        )
        margin = longest * 0.078 + 0.12  # inches right of the last day, for the labels
        fig.subplots_adjust(
            left=0.75 / width,
            right=1 - margin / width,
            top=1 - top / height,
            bottom=bottom / height,
            hspace=gap / (tall - gap),
            wspace=(margin + 0.75) / (each - margin - 0.75),
        )
        for ax, panel in zip(axes, section.panels):
            _draw(ax, panel, study, (tall - gap) * 72)
        step = 1 if m <= EVERY_DAY else 7 * -(-m // (7 * EVERY_DAY))
        monday = next(i for i, d in enumerate(window.calendar) if d.weekday() == 0)
        ticks = list(range(0 if step == 1 else monday, m, step))
        axes[0].set_xlim(-0.8, m - 0.2)
        labels = window.labels()
        for i, ax in enumerate(axes):
            if i >= len(section.panels):
                ax.set_visible(False)
                continue
            last_row = i + columns >= len(section.panels)
            ax.tick_params(labelbottom=last_row)
            days = [window.calendar[t] for t in ticks]
            ax.set_xticks(
                ticks,
                [labels[t] for t in ticks],
                rotation=90,
                fontsize=6.2,
            )
            for tick, d in zip(ax.get_xticklabels(), days):
                tick.set_color("#b0b0b0" if d in closed else "#222")
        fig.text(0.012, 1 - 0.14 / height, "\n".join(head), va="top", fontsize=10.5)
        fig.text(0.012, 0.1 / height, "\n".join(foot), fontsize=8, color="#555")
    return fig


def write(study: Study, out: str | Path, pictures: bool = True) -> Dict[str, Path]:
    """Save the page and one picture per panel set under ``out``; returns name -> path."""
    folder = Path(out)
    folder.mkdir(parents=True, exist_ok=True)
    first, last = study.window.calendar[0], study.window.calendar[-1]
    stem = f"{study.book.run or 'book'}_{first:%Y-%m-%d}_{last:%Y-%m-%d}"
    done = {"page": folder / f"{stem}.html"}
    done["page"].write_text(page(study), encoding="utf-8")
    for number, section in enumerate(study.sections if pictures else (), 1):
        done[section.key] = folder / f"{stem}_{number}_{section.key}.png"
        picture(study, section).savefig(done[section.key])
    return done
