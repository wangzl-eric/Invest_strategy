"""Render report/index.html (Plotly, CDN script) from results.json and report_assets/.

    PYTHONPATH=. python knowledge/studies/2026-12-07_cme_ext_breadth/report_page.py
"""

from __future__ import annotations

import html
import json
from pathlib import Path

import plotly.graph_objects as go
import plotly.io as pio
from plotly.offline import get_plotlyjs_version

HERE = Path(__file__).parent
OUT = HERE / "report" / "index.html"
#: the plotly.js build the figure JSON is written for (the one bundled with the Python package)
PLOTLY_JS = f"https://cdn.plot.ly/plotly-{get_plotlyjs_version()}.min.js"
INK, MUTED, GRID = "#1f2328", "#57606a", "#d0d7de"
#: fixed categorical order (series colour follows the entity, never its rank)
CLASS_COLOURS = {
    "energy": "#b35806", "metals": "#7f7f7f", "agriculture": "#1b7837",
    "livestock": "#8c510a", "fx": "#2166ac", "rates": "#762a83", "equity": "#c51b7d",
}  # fmt: skip
SET_LABELS = {
    "a_idea065_8": "IDEA-065's 8 commodity roots",
    "b_cme15": "Signed-off chain (full history)",
    "c_commodities": "All commodity roots",
    "d_all": "All roots (full history)",
}
STUDIED = {"track_a": 4.96, "equity12": 5.14, "theme104": 10.49}
#: line labels sit right of the plot; the two low lines are 0.18 apart and share one label
LINE_LABEL = {
    "track_a": "",
    "equity12": "equity12 5.14<br>track_a 4.96",
    "theme104": "theme104 10.49",
}


def _layout(fig: go.Figure, title: str, height: int = 420) -> go.Figure:
    fig.update_layout(
        title={"text": title, "font": {"size": 15, "color": INK}},
        height=height,
        margin={"l": 60, "r": 20, "t": 50, "b": 50},
        paper_bgcolor="white",
        plot_bgcolor="white",
        font={"family": "-apple-system, Segoe UI, Helvetica, Arial", "color": INK},
        hoverlabel={"bgcolor": "white"},
    )
    fig.update_xaxes(gridcolor=GRID, zeroline=False)
    fig.update_yaxes(gridcolor=GRID, zeroline=False)
    return fig


def bets_figure(res: dict) -> go.Figure:
    r2 = res["R2_bets"]
    names = [k for k in ("a_idea065_8", "b_cme15", "c_commodities", "d_all") if k in r2]
    labels = [f"{SET_LABELS[k]} ({r2[k]['weekly']['roots']})" for k in names]
    fig = go.Figure()
    fig.add_bar(
        x=labels,
        y=[r2[k]["weekly"]["bets_xs"] for k in names],
        name="Cross-sectional bets (weekly)",
        marker_color="#2166ac",
        hovertemplate="%{x}<br>%{y:.2f} bets<extra></extra>",
    )
    fig.add_scatter(
        x=labels,
        y=[r2[k]["weekly"]["yardstick_xs"] for k in names],
        mode="markers",
        name="If every root were independent (shuffle yardstick)",
        marker={
            "symbol": "line-ew-open",
            "size": 28,
            "color": MUTED,
            "line": {"width": 2},
        },
        hovertemplate="%{x}<br>yardstick %{y:.2f}<extra></extra>",
    )
    for u, b in STUDIED.items():
        fig.add_hline(
            y=b,
            line={"dash": "dot", "color": MUTED, "width": 1},
            annotation_text=LINE_LABEL[u],
            annotation_position="right",
            annotation_font_color=MUTED,
        )
    fig.update_yaxes(title_text="effective independent bets")
    fig.update_layout(legend={"orientation": "h", "y": -0.25})
    fig = _layout(
        fig, "How many independent bets each set holds (sessions to 2021-12-31)", 460
    )
    fig.update_layout(margin={"r": 140})
    return fig


def class_figure(res: dict) -> go.Figure:
    r2 = res["R2_bets"]
    cls = sorted(k for k in r2 if k.startswith("e_"))
    fig = go.Figure()
    fig.add_bar(
        x=[f"{k[2:]} ({r2[k]['weekly']['roots']})" for k in cls],
        y=[r2[k]["weekly"]["bets_raw"] for k in cls],
        marker_color=[CLASS_COLOURS.get(k[2:], MUTED) for k in cls],
        hovertemplate="%{x}<br>%{y:.2f} bets (raw, weekly)<extra></extra>",
        showlegend=False,
    )
    fig.update_yaxes(title_text="effective bets inside the class")
    return _layout(
        fig, "Inside each asset class: how many bets the roots really are", 380
    )


def corr_figure() -> go.Figure:
    a = json.loads((HERE / "report_assets" / "corr_weekly_train.json").read_text())
    labels = [f"{r} · {c}" for r, c in zip(a["roots"], a["classes"])]
    fig = go.Figure(
        go.Heatmap(
            z=a["matrix"],
            x=labels,
            y=labels,
            zmin=-1,
            zmax=1,
            colorscale=[[0, "#2166ac"], [0.5, "#f7f7f7"], [1, "#b2182b"]],
            hovertemplate="%{y}<br>%{x}<br>corr %{z:.2f}<extra></extra>",
            colorbar={"title": "corr"},
        )
    )
    fig.update_yaxes(autorange="reversed", tickfont={"size": 9})
    fig.update_xaxes(tickfont={"size": 9})
    return _layout(
        fig,
        "Weekly return correlation, roots ordered by asset class (to 2021-12-31)",
        720,
    )


def carry_figure() -> go.Figure:
    a = json.loads((HERE / "report_assets" / "carry_xs_sd.json").read_text())
    fig = go.Figure()
    for key, colour in (("b_cme15", MUTED), ("d_all", "#2166ac")):
        if key in a:
            fig.add_scatter(
                x=a["dates"],
                y=a[key],
                mode="lines",
                name=SET_LABELS[key],
                line={"color": colour, "width": 2},
                hovertemplate="%{x}<br>%{y:.3f}<extra>" + SET_LABELS[key] + "</extra>",
            )
    fig.update_yaxes(title_text="cross-sectional s.d. of annual carry")
    fig.update_layout(legend={"orientation": "h", "y": -0.2})
    return _layout(
        fig, "How far apart the roots' carry is each month-end (to 2021-12-31)"
    )


def table(rows: list[dict], cols: list[tuple[str, str]]) -> str:
    head = "".join(f"<th>{html.escape(t)}</th>" for _, t in cols)
    body = "".join(
        "<tr>"
        + "".join(
            f"<td>{html.escape('' if r.get(k) is None else str(r.get(k)))}</td>"
            for k, _ in cols
        )
        + "</tr>"
        for r in rows
    )
    return f"<table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>"


def main() -> None:
    res = json.loads((HERE / "results.json").read_text())
    summary = (
        (HERE / "report_summary.html").read_text()
        if (HERE / "report_summary.html").exists()
        else ""
    )
    figs = [bets_figure(res), class_figure(res), corr_figure(), carry_figure()]
    charts = "".join(
        pio.to_html(
            f,
            include_plotlyjs=False,
            full_html=False,
            config={"displaylogo": False},
            div_id=f"g56-fig-{i}",  # fixed ids: the same inputs build the same page
        )
        for i, f in enumerate(figs)
    )
    r4 = res["R4_power"]
    power_rows = [
        {
            "set": SET_LABELS[k],
            "names": r4[k]["names"],
            "bets": r4[k]["xs_bets_weekly"],
            "by_names": f"{r4[k]['by_names']['universe']} {r4[k]['by_names']['power']:.3f}",
            "by_bets": f"{r4[k]['by_bets']['universe']} {r4[k]['by_bets']['power']:.3f}",
            "how": r4[k]["by_bets"]["how"],
        }
        for k in ("a_idea065_8", "b_cme15", "c_commodities", "d_all")
    ]
    cov_rows = [
        {
            **c,
            "median_held_oi": None
            if c.get("median_held_oi") is None
            else f"{c['median_held_oi']:,.0f}",
        }
        for c in res["R1_coverage"]
    ]
    cov = table(
        cov_rows,
        [
            ("root", "Root"), ("asset_class", "Class"), ("chain", "Chain"),
            ("first_return", "First return"), ("sessions_to_cutoff", "Sessions to 2025-09-30"),
            ("carry_share", "Carry computable"), ("median_held_oi", "Median OI held"),
            ("rolls_per_year", "Rolls / year"), ("late_starter", "Late starter"),
        ],
    )  # fmt: skip
    pw = table(
        power_rows,
        [
            ("set", "Set"), ("names", "Names"), ("bets", "Cross-sectional bets (weekly)"),
            ("by_names", "Read by raw names"), ("by_bets", "Read by bets (decision)"), ("how", "How"),
        ],
    )  # fmt: skip
    page = f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>G56: CME extension, breadth and power</title>
<script src="{PLOTLY_JS}"></script>
<style>
body {{ font-family: -apple-system, Segoe UI, Helvetica, Arial, sans-serif; color: {INK};
       max-width: 1100px; margin: 24px auto; padding: 0 16px; line-height: 1.5; }}
h1 {{ font-size: 22px; margin-bottom: 4px; }} h2 {{ font-size: 17px; margin-top: 28px; }}
.banner {{ background: #fff8c5; border: 1px solid #d4a72c; padding: 8px 12px; border-radius: 6px; }}
table {{ border-collapse: collapse; font-size: 13px; width: 100%; margin: 8px 0 16px; }}
th, td {{ border-bottom: 1px solid {GRID}; padding: 4px 8px; text-align: left; }}
th {{ color: {MUTED}; font-weight: 600; }} .muted {{ color: {MUTED}; font-size: 13px; }}
</style></head><body>
<h1>G56 · CME extension: does more breadth lift cross-sectional futures research?</h1>
<p class="banner">数据未签收 · The 29 extension roots come from two chains the owner has not signed off yet
(databento/futures_chain/cme_ext/1d; six currencies from databento/futures_chain/cme_fx/1d).
Descriptive only: 0 predictive looks; nothing here is a trial. Backtest research, not holdings, not advice.</p>
{summary}
{charts}
<h2>Power read (IDEA-067 prior: IC 0.020, 9 trials, gate rule set 2)</h2>
{pw}
<h2>Coverage per root (data to 2025-09-30)</h2>
{cov}
<p class="muted">Plan written before the data: plan.md (commits bbc0424 → 5e96fce). Numbers: results.json.
Made by breadth.py and report_page.py in knowledge/studies/2026-12-07_cme_ext_breadth/.</p>
</body></html>
"""
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(page)
    print("wrote", OUT, f"{OUT.stat().st_size / 1024:.0f} KB")


if __name__ == "__main__":
    main()
